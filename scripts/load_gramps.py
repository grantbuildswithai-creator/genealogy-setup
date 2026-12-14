#!/usr/bin/env python3
"""Deterministically parse a gzipped or plain Gramps XML (.gramps) file and load
it into BigQuery, scoped cleanly by `tree_id`.

Never touches `place_normalizations` or other `tree_id` rows.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from dotenv import load_dotenv
from google.api_core.exceptions import NotFound
from google.cloud import bigquery

YEAR_RE = re.compile(r"\b(\d{4})\b")
LIVING_CUTOFF_YEAR = 1916


def open_gramps_xml(path: Path) -> ET.Element:
    with path.open("rb") as f:
        magic = f.read(2)
    if magic == b"\x1f\x8b":
        with gzip.open(path, "rb") as gz:
            return ET.parse(gz).getroot()
    return ET.parse(path).getroot()


def get_ns(root: ET.Element) -> str:
    if root.tag.startswith("{") and "}" in root.tag:
        return root.tag.split("}", 1)[0] + "}"
    return ""


def parse_date(el: ET.Element, ns: str) -> tuple[str | None, int | None]:
    date_text: str | None = None
    dv = el.find(f"{ns}dateval")
    if dv is not None:
        val = dv.attrib.get("val", "").strip()
        dtype = dv.attrib.get("type", "").strip()
        date_text = f"{dtype} {val}".strip() if dtype else val
    else:
        ds = el.find(f"{ns}datestr")
        if ds is not None:
            date_text = ds.attrib.get("val", "").strip()
        else:
            dr = el.find(f"{ns}daterange") or el.find(f"{ns}datespan")
            if dr is not None:
                start = dr.attrib.get("start", "").strip()
                stop = dr.attrib.get("stop", "").strip()
                date_text = f"{start} - {stop}".strip(" -")

    if not date_text:
        return None, None
    m = YEAR_RE.search(date_text)
    year = int(m.group(1)) if m else None
    return date_text, year


def text_of(el: ET.Element | None) -> str | None:
    if el is None or el.text is None:
        return None
    t = el.text.strip()
    return t if t else None


def parse_gramps(path: Path, tree_id: str) -> dict[str, list[dict]]:
    root = open_gramps_xml(path)
    ns = get_ns(root)

    def section(name: str, item: str) -> list[ET.Element]:
        sec = root.find(f"{ns}{name}")
        return sec.findall(f"{ns}{item}") if sec is not None else []

    # 1. Places (build parent lookup first for full_place_path)
    raw_places: dict[str, dict] = {}
    for pl in section("places", "placeobj"):
        handle = pl.attrib.get("handle", "")
        gramps_id = pl.attrib.get("id")
        place_type = pl.attrib.get("type")
        ptitle = text_of(pl.find(f"{ns}ptitle"))
        pname_el = pl.find(f"{ns}pname")
        pname = pname_el.attrib.get("value", "").strip() if pname_el is not None else None
        name = pname or ptitle
        pref = pl.find(f"{ns}placeref")
        parent_handle = pref.attrib.get("hlink") if pref is not None else None
        coord = pl.find(f"{ns}coord")
        lat = None
        lon = None
        if coord is not None:
            try:
                lat = float(coord.attrib.get("lat", ""))
                lon = float(coord.attrib.get("long", ""))
            except ValueError:
                lat, lon = None, None
        raw_places[handle] = {
            "handle": handle,
            "gramps_id": gramps_id,
            "name": name,
            "ptitle": ptitle,
            "place_type": place_type,
            "parent_handle": parent_handle,
            "latitude": lat,
            "longitude": lon,
        }

    places_rows: list[dict] = []
    for handle, info in raw_places.items():
        parts: list[str] = []
        seen: set[str] = set()
        cur: str | None = handle
        while cur and cur not in seen and len(parts) < 20:
            seen.add(cur)
            p_info = raw_places.get(cur)
            if not p_info:
                break
            if p_info["name"]:
                parts.append(p_info["name"])
            cur = p_info["parent_handle"]
        full_path = ", ".join(parts) if parts else info["ptitle"]
        places_rows.append({
            "tree_id": tree_id,
            "handle": handle,
            "gramps_id": info["gramps_id"],
            "name": info["name"],
            "place_type": info["place_type"],
            "parent_handle": info["parent_handle"],
            "full_place_path": full_path,
            "latitude": info["latitude"],
            "longitude": info["longitude"],
        })

    # 2. Events
    events_by_handle: dict[str, dict] = {}
    events_rows: list[dict] = []
    note_refs_rows: list[dict] = []
    citation_refs_rows: list[dict] = []
    media_refs_rows: list[dict] = []

    def collect_refs(el: ET.Element, owner_type: str, owner_handle: str) -> None:
        for nr in el.findall(f"{ns}noteref"):
            nh = nr.attrib.get("hlink")
            if nh:
                note_refs_rows.append({
                    "tree_id": tree_id,
                    "note_handle": nh,
                    "owner_type": owner_type,
                    "owner_handle": owner_handle,
                })
        for cr in el.findall(f"{ns}citationref"):
            ch = cr.attrib.get("hlink")
            if ch:
                citation_refs_rows.append({
                    "tree_id": tree_id,
                    "citation_handle": ch,
                    "owner_type": owner_type,
                    "owner_handle": owner_handle,
                })
        for seq, mr in enumerate(el.findall(f"{ns}objref")):
            mh = mr.attrib.get("hlink")
            if mh:
                media_refs_rows.append({
                    "tree_id": tree_id,
                    "media_handle": mh,
                    "owner_type": owner_type,
                    "owner_handle": owner_handle,
                    "seq": seq,
                })

    for ev in section("events", "event"):
        handle = ev.attrib.get("handle", "")
        gramps_id = ev.attrib.get("id")
        event_type = text_of(ev.find(f"{ns}type"))
        date_text, year = parse_date(ev, ns)
        place_el = ev.find(f"{ns}place")
        place_handle = place_el.attrib.get("hlink") if place_el is not None else None
        description = text_of(ev.find(f"{ns}description"))
        row = {
            "tree_id": tree_id,
            "handle": handle,
            "gramps_id": gramps_id,
            "event_type": event_type,
            "date_text": date_text,
            "year": year,
            "place_handle": place_handle,
            "description": description,
        }
        events_rows.append(row)
        events_by_handle[handle] = row
        collect_refs(ev, "event", handle)

    # 3. People + person event_refs
    people_rows: list[dict] = []
    event_refs_rows: list[dict] = []
    for p in section("people", "person"):
        handle = p.attrib.get("handle", "")
        gramps_id = p.attrib.get("id")
        is_private = p.attrib.get("priv") == "1"
        gender = text_of(p.find(f"{ns}gender"))

        names = p.findall(f"{ns}name")
        primary_name = None
        for n in names:
            if n.attrib.get("alt") != "1":
                primary_name = n
                break
        if primary_name is None and names:
            primary_name = names[0]

        given_name = text_of(primary_name.find(f"{ns}first")) if primary_name is not None else None
        surnames = [text_of(s) for s in primary_name.findall(f"{ns}surname")] if primary_name is not None else []
        surnames = [s for s in surnames if s]
        surname = " ".join(surnames) if surnames else None
        full_name = " ".join(part for part in (given_name, surname) if part) or None

        birth_date_text = None
        birth_year = None
        birth_place_handle = None
        death_date_text = None
        death_year = None
        death_place_handle = None
        has_death_event = False

        for er in p.findall(f"{ns}eventref"):
            eh = er.attrib.get("hlink")
            role = er.attrib.get("role")
            if not eh:
                continue
            event_refs_rows.append({
                "tree_id": tree_id,
                "event_handle": eh,
                "owner_type": "person",
                "owner_handle": handle,
                "role": role,
            })
            ev_info = events_by_handle.get(eh)
            if ev_info and (role in (None, "", "Primary")):
                etype = (ev_info["event_type"] or "").lower()
                if etype == "birth" and birth_date_text is None and birth_place_handle is None:
                    birth_date_text = ev_info["date_text"]
                    birth_year = ev_info["year"]
                    birth_place_handle = ev_info["place_handle"]
                elif etype in ("death", "burial", "cremation"):
                    if etype == "death" or not has_death_event:
                        has_death_event = True
                        if etype == "death" or death_date_text is None:
                            death_date_text = ev_info["date_text"]
                            death_year = ev_info["year"]
                            death_place_handle = ev_info["place_handle"]

        is_living = bool(
            is_private
            or (not has_death_event and (birth_year is None or birth_year >= LIVING_CUTOFF_YEAR))
        )

        people_rows.append({
            "tree_id": tree_id,
            "handle": handle,
            "gramps_id": gramps_id,
            "given_name": given_name,
            "surname": surname,
            "full_name": full_name,
            "gender": gender,
            "birth_date_text": birth_date_text,
            "birth_year": birth_year,
            "birth_place_handle": birth_place_handle,
            "death_date_text": death_date_text,
            "death_year": death_year,
            "death_place_handle": death_place_handle,
            "is_private": is_private,
            "is_living": is_living,
        })
        collect_refs(p, "person", handle)

    # 4. Families + family_children + family event_refs
    families_rows: list[dict] = []
    family_children_rows: list[dict] = []
    for fam in section("families", "family"):
        handle = fam.attrib.get("handle", "")
        gramps_id = fam.attrib.get("id")
        rel_el = fam.find(f"{ns}rel")
        rel_type = rel_el.attrib.get("type") if rel_el is not None else None
        father_el = fam.find(f"{ns}father")
        mother_el = fam.find(f"{ns}mother")
        father_handle = father_el.attrib.get("hlink") if father_el is not None else None
        mother_handle = mother_el.attrib.get("hlink") if mother_el is not None else None

        marriage_date_text = None
        marriage_year = None
        marriage_place_handle = None

        for er in fam.findall(f"{ns}eventref"):
            eh = er.attrib.get("hlink")
            role = er.attrib.get("role")
            if not eh:
                continue
            event_refs_rows.append({
                "tree_id": tree_id,
                "event_handle": eh,
                "owner_type": "family",
                "owner_handle": handle,
                "role": role,
            })
            ev_info = events_by_handle.get(eh)
            if ev_info and (ev_info["event_type"] or "").lower() == "marriage":
                if marriage_date_text is None and marriage_place_handle is None:
                    marriage_date_text = ev_info["date_text"]
                    marriage_year = ev_info["year"]
                    marriage_place_handle = ev_info["place_handle"]

        for ch in fam.findall(f"{ns}childref"):
            ch_handle = ch.attrib.get("hlink")
            if ch_handle:
                family_children_rows.append({
                    "tree_id": tree_id,
                    "family_handle": handle,
                    "child_handle": ch_handle,
                })

        families_rows.append({
            "tree_id": tree_id,
            "handle": handle,
            "gramps_id": gramps_id,
            "rel_type": rel_type,
            "father_handle": father_handle,
            "mother_handle": mother_handle,
            "marriage_date_text": marriage_date_text,
            "marriage_year": marriage_year,
            "marriage_place_handle": marriage_place_handle,
        })
        collect_refs(fam, "family", handle)

    # 5. Notes
    notes_rows: list[dict] = []
    for n in section("notes", "note"):
        notes_rows.append({
            "tree_id": tree_id,
            "handle": n.attrib.get("handle", ""),
            "gramps_id": n.attrib.get("id"),
            "note_type": n.attrib.get("type"),
            "text": text_of(n.find(f"{ns}text")),
        })

    # 6. Sources
    sources_rows: list[dict] = []
    for s in section("sources", "source"):
        handle = s.attrib.get("handle", "")
        sources_rows.append({
            "tree_id": tree_id,
            "handle": handle,
            "gramps_id": s.attrib.get("id"),
            "title": text_of(s.find(f"{ns}stitle")),
            "author": text_of(s.find(f"{ns}sauthor")),
            "pubinfo": text_of(s.find(f"{ns}spubinfo")),
            "abbrev": text_of(s.find(f"{ns}sabbrev")),
        })
        collect_refs(s, "source", handle)

    # 7. Citations
    citations_rows: list[dict] = []
    for c in section("citations", "citation"):
        handle = c.attrib.get("handle", "")
        sref = c.find(f"{ns}sourceref")
        source_handle = sref.attrib.get("hlink") if sref is not None else None
        date_text, year = parse_date(c, ns)
        conf_text = text_of(c.find(f"{ns}confidence"))
        confidence = int(conf_text) if conf_text and conf_text.isdigit() else None
        citations_rows.append({
            "tree_id": tree_id,
            "handle": handle,
            "gramps_id": c.attrib.get("id"),
            "source_handle": source_handle,
            "page": text_of(c.find(f"{ns}page")),
            "date_text": date_text,
            "year": year,
            "confidence": confidence,
        })
        collect_refs(c, "citation", handle)

    # 8. Media metadata
    media_rows: list[dict] = []
    for m in section("objects", "object"):
        f_el = m.find(f"{ns}file")
        media_rows.append({
            "tree_id": tree_id,
            "handle": m.attrib.get("handle", ""),
            "gramps_id": m.attrib.get("id"),
            "src": f_el.attrib.get("src") if f_el is not None else None,
            "mime": f_el.attrib.get("mime") if f_el is not None else None,
            "description": f_el.attrib.get("description") if f_el is not None else None,
        })

    return {
        "people": people_rows,
        "families": families_rows,
        "family_children": family_children_rows,
        "events": events_rows,
        "event_refs": event_refs_rows,
        "places": places_rows,
        "notes": notes_rows,
        "note_refs": note_refs_rows,
        "sources": sources_rows,
        "citations": citations_rows,
        "citation_refs": citation_refs_rows,
        "media": media_rows,
        "media_refs": media_refs_rows,
    }


SCHEMAS: dict[str, list[bigquery.SchemaField]] = {
    "people": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("gramps_id", "STRING"),
        bigquery.SchemaField("given_name", "STRING"),
        bigquery.SchemaField("surname", "STRING"),
        bigquery.SchemaField("full_name", "STRING"),
        bigquery.SchemaField("gender", "STRING"),
        bigquery.SchemaField("birth_date_text", "STRING"),
        bigquery.SchemaField("birth_year", "INT64"),
        bigquery.SchemaField("birth_place_handle", "STRING"),
        bigquery.SchemaField("death_date_text", "STRING"),
        bigquery.SchemaField("death_year", "INT64"),
        bigquery.SchemaField("death_place_handle", "STRING"),
        bigquery.SchemaField("is_private", "BOOL"),
        bigquery.SchemaField("is_living", "BOOL"),
    ],
    "families": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("gramps_id", "STRING"),
        bigquery.SchemaField("rel_type", "STRING"),
        bigquery.SchemaField("father_handle", "STRING"),
        bigquery.SchemaField("mother_handle", "STRING"),
        bigquery.SchemaField("marriage_date_text", "STRING"),
        bigquery.SchemaField("marriage_year", "INT64"),
        bigquery.SchemaField("marriage_place_handle", "STRING"),
    ],
    "family_children": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("family_handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("child_handle", "STRING", mode="REQUIRED"),
    ],
    "events": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("gramps_id", "STRING"),
        bigquery.SchemaField("event_type", "STRING"),
        bigquery.SchemaField("date_text", "STRING"),
        bigquery.SchemaField("year", "INT64"),
        bigquery.SchemaField("place_handle", "STRING"),
        bigquery.SchemaField("description", "STRING"),
    ],
    "event_refs": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("event_handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("owner_type", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("owner_handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("role", "STRING"),
    ],
    "places": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("gramps_id", "STRING"),
        bigquery.SchemaField("name", "STRING"),
        bigquery.SchemaField("place_type", "STRING"),
        bigquery.SchemaField("parent_handle", "STRING"),
        bigquery.SchemaField("full_place_path", "STRING"),
        bigquery.SchemaField("latitude", "FLOAT64"),
        bigquery.SchemaField("longitude", "FLOAT64"),
    ],
    "notes": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("gramps_id", "STRING"),
        bigquery.SchemaField("note_type", "STRING"),
        bigquery.SchemaField("text", "STRING"),
    ],
    "note_refs": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("note_handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("owner_type", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("owner_handle", "STRING", mode="REQUIRED"),
    ],
    "sources": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("gramps_id", "STRING"),
        bigquery.SchemaField("title", "STRING"),
        bigquery.SchemaField("author", "STRING"),
        bigquery.SchemaField("pubinfo", "STRING"),
        bigquery.SchemaField("abbrev", "STRING"),
    ],
    "citations": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("gramps_id", "STRING"),
        bigquery.SchemaField("source_handle", "STRING"),
        bigquery.SchemaField("page", "STRING"),
        bigquery.SchemaField("date_text", "STRING"),
        bigquery.SchemaField("year", "INT64"),
        bigquery.SchemaField("confidence", "INT64"),
    ],
    "citation_refs": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("citation_handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("owner_type", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("owner_handle", "STRING", mode="REQUIRED"),
    ],
    "media": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("gramps_id", "STRING"),
        bigquery.SchemaField("src", "STRING"),
        bigquery.SchemaField("mime", "STRING"),
        bigquery.SchemaField("description", "STRING"),
    ],
    "media_refs": [
        bigquery.SchemaField("tree_id", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("media_handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("owner_type", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("owner_handle", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("seq", "INT64"),
    ],
}


def load_table_for_tree(
    client: bigquery.Client,
    project_id: str,
    dataset_id: str,
    table_name: str,
    tree_id: str,
    rows: list[dict],
) -> None:
    table_id = f"{project_id}.{dataset_id}.{table_name}"
    schema = SCHEMAS[table_name]

    table_exists = True
    try:
        client.get_table(table_id)
    except NotFound:
        table_exists = False
        tbl = bigquery.Table(table_id, schema=schema)
        client.create_table(tbl)

    if table_exists:
        del_cfg = bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("tree_id", "STRING", tree_id)]
        )
        client.query(f"DELETE FROM `{table_id}` WHERE tree_id = @tree_id", job_config=del_cfg).result()

    if not rows:
        print(f"  [OK] {table_name:<16} 0 rows loaded for {tree_id}")
        return

    job_config = bigquery.LoadJobConfig(
        schema=schema,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
    )
    job = client.load_table_from_json(rows, table_id, job_config=job_config)
    job.result()
    print(f"  [OK] {table_name:<16} {len(rows):>8,} rows loaded for {tree_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Load a .gramps XML file into BigQuery.")
    parser.add_argument("gramps_file", type=Path, help="Path to .gramps file")
    parser.add_argument("--tree-id", required=True, help="Logical tree identifier (e.g. tree-1)")
    args = parser.parse_args()

    load_dotenv()
    project_id = os.environ["GCP_PROJECT_ID"]
    dataset_id = os.environ.get("BQ_DATASET", "genealogy")

    t0 = datetime.now(timezone.utc)
    print(f"=== Parsing {args.gramps_file.name} (tree_id={args.tree_id}) ===")
    tables = parse_gramps(args.gramps_file, args.tree_id)
    print(f"=== Loading into {project_id}.{dataset_id} ===")
    client = bigquery.Client(project=project_id)
    for table_name, rows in tables.items():
        load_table_for_tree(client, project_id, dataset_id, table_name, args.tree_id, rows)

    elapsed = (datetime.now(timezone.utc) - t0).total_seconds()
    print(f"=== Done ({args.tree_id}) in {elapsed:.1f}s ===")


if __name__ == "__main__":
    main()
