#!/usr/bin/env python3
"""Read-only, privacy-safe inspector for gzipped or plain Gramps XML (.gramps) files.

Prints only aggregate counts, XML schema version, and structural statistics
(zero personal names or living-relative PII).
"""

from __future__ import annotations

import argparse
from collections import Counter
import gzip
from pathlib import Path
import xml.etree.ElementTree as ET


def open_gramps_xml(path: Path) -> ET.Element:
    with path.open("rb") as f:
        magic = f.read(2)
    if magic == b"\x1f\x8b":
        with gzip.open(path, "rb") as gz:
            return ET.parse(gz).getroot()
    return ET.parse(path).getroot()


def split_ns(tag: str) -> tuple[str, str]:
    if tag.startswith("{") and "}" in tag:
        ns, local = tag[1:].split("}", 1)
        return ns, local
    return "", tag


def inspect_file(path: Path) -> None:
    root = open_gramps_xml(path)
    ns_uri, root_local = split_ns(root.tag)
    ns = f"{{{ns_uri}}}" if ns_uri else ""

    def findall(section: str, item: str) -> list[ET.Element]:
        sec = root.find(f"{ns}{section}")
        if sec is None:
            return []
        return sec.findall(f"{ns}{item}")

    people = findall("people", "person")
    families = findall("families", "family")
    events = findall("events", "event")
    places = findall("places", "placeobj")
    notes = findall("notes", "note")
    sources = findall("sources", "source")
    citations = findall("citations", "citation")
    media_objs = findall("objects", "object")

    family_children = 0
    family_event_refs = 0
    for fam in families:
        family_children += len(fam.findall(f"{ns}childref"))
        family_event_refs += len(fam.findall(f"{ns}eventref"))

    person_event_refs = 0
    event_roles = Counter()
    private_people = 0
    for p in people:
        if p.attrib.get("priv") == "1":
            private_people += 1
        for er in p.findall(f"{ns}eventref"):
            person_event_refs += 1
            event_roles[er.attrib.get("role", "(none)")] += 1
    for fam in families:
        for er in fam.findall(f"{ns}eventref"):
            event_roles[er.attrib.get("role", "(none)")] += 1

    event_types = Counter()
    date_tags = Counter()
    for ev in events:
        t_el = ev.find(f"{ns}type")
        event_types[(t_el.text or "").strip() if t_el is not None else "(none)"] += 1
        for dtag in ("dateval", "daterange", "datespan", "datestr"):
            if ev.find(f"{ns}{dtag}") is not None:
                date_tags[dtag] += 1

    place_types = Counter()
    parent_map: dict[str, str | None] = {}
    for pl in places:
        h = pl.attrib.get("handle", "")
        place_types[pl.attrib.get("type", "(none)")] += 1
        pref = pl.find(f"{ns}placeref")
        parent_map[h] = pref.attrib.get("hlink") if pref is not None else None

    max_depth = 0
    for h in parent_map:
        depth = 0
        seen = set()
        cur = h
        while cur and cur not in seen and depth < 30:
            seen.add(cur)
            cur = parent_map.get(cur)
            if cur:
                depth += 1
        if depth > max_depth:
            max_depth = depth

    print(f"=== {path.name} ({path.stat().st_size / (1024 * 1024):.2f} MB) ===")
    print(f"Root tag:        {root_local}")
    print(f"XML namespace:   {ns_uri or '(none)'}")
    print(f"People:          {len(people):,} (priv=1: {private_people:,})")
    print(f"Families:        {len(families):,}")
    print(f"Family children: {family_children:,}")
    print(f"Events:          {len(events):,}")
    print(f"Event refs:      {person_event_refs + family_event_refs:,} (person: {person_event_refs:,}, family: {family_event_refs:,})")
    print(f"Places:          {len(places):,} (max parent depth: {max_depth})")
    print(f"Notes:           {len(notes):,}")
    print(f"Sources:         {len(sources):,}")
    print(f"Citations:       {len(citations):,}")
    print(f"Media objects:   {len(media_objs):,}")
    print(f"Date tag counts: {dict(date_tags)}")
    print(f"Top event roles: {event_roles.most_common(6)}")
    print(f"Top event types: {event_types.most_common(10)}")
    print(f"Top place types: {place_types.most_common(8)}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect .gramps XML structure (privacy-safe).")
    parser.add_argument("files", nargs="+", type=Path, help="Path(s) to .gramps file(s)")
    args = parser.parse_args()
    for p in args.files:
        inspect_file(p)


if __name__ == "__main__":
    main()
