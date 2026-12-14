#!/usr/bin/env python3
"""Deploy analytical BigQuery views for Genealogy Intelligence.

Deploys tree-wide views always, plus `v_direct_ancestors`,
`v_direct_ancestors_distinct` and `v_direct_ancestors_merged` when a root person
is set in `.env`:
  - `ROOT_PERSONS=tree-1:<handle>,tree-2:<handle>` follows the same person in
    several trees (preferred), or
  - `ROOT_TREE_ID` + `ROOT_PERSON_HANDLE` for a single tree
    (or `--root-tree-id` / `--root-person-handle` on the command line).
"""

from __future__ import annotations

import argparse
import os
from dotenv import load_dotenv
from google.cloud import bigquery


def build_tree_wide_views(project_id: str, dataset_id: str) -> dict[str, str]:
    ds = f"`{project_id}.{dataset_id}`"
    return {
        "v_places_enriched": f"""
            CREATE OR REPLACE VIEW {ds}.v_places_enriched AS
            SELECT
                p.tree_id,
                p.handle,
                p.gramps_id,
                p.name,
                p.place_type,
                p.parent_handle,
                p.full_place_path,
                p.latitude,
                p.longitude,
                COALESCE(pn.normalized_country, 'Unclassified') AS normalized_country,
                COALESCE(pn.normalized_region, 'Unclassified') AS normalized_region
            FROM {ds}.places p
            LEFT JOIN {ds}.place_normalizations pn
              ON p.full_place_path = pn.full_place_path
        """,
        "v_people_enriched": f"""
            CREATE OR REPLACE VIEW {ds}.v_people_enriched AS
            SELECT
                p.tree_id,
                p.handle,
                p.gramps_id,
                p.given_name,
                p.surname,
                p.full_name,
                p.gender,
                p.birth_date_text,
                p.birth_year,
                CASE
                    WHEN p.birth_year IS NOT NULL THEN CAST(FLOOR((p.birth_year - 1) / 100) + 1 AS INT64)
                    ELSE NULL
                END AS birth_century,
                bp.full_place_path AS birth_place,
                bp.normalized_country AS birth_country,
                bp.normalized_region AS birth_region,
                p.death_date_text,
                p.death_year,
                dp.full_place_path AS death_place,
                dp.normalized_country AS death_country,
                dp.normalized_region AS death_region,
                p.is_private,
                p.is_living
            FROM {ds}.people p
            LEFT JOIN {ds}.v_places_enriched bp
              ON p.tree_id = bp.tree_id AND p.birth_place_handle = bp.handle
            LEFT JOIN {ds}.v_places_enriched dp
              ON p.tree_id = dp.tree_id AND p.death_place_handle = dp.handle
        """,
        "v_common_names": f"""
            CREATE OR REPLACE VIEW {ds}.v_common_names AS
            SELECT
                tree_id,
                'given_name' AS name_type,
                given_name AS name_value,
                birth_century,
                COUNT(DISTINCT handle) AS person_count
            FROM {ds}.v_people_enriched
            WHERE given_name IS NOT NULL AND TRIM(given_name) != ''
            GROUP BY tree_id, name_type, name_value, birth_century
            UNION ALL
            SELECT
                tree_id,
                'surname' AS name_type,
                surname AS name_value,
                birth_century,
                COUNT(DISTINCT handle) AS person_count
            FROM {ds}.v_people_enriched
            WHERE surname IS NOT NULL AND TRIM(surname) != ''
            GROUP BY tree_id, name_type, name_value, birth_century
        """,
        "v_birthplaces_summary": f"""
            CREATE OR REPLACE VIEW {ds}.v_birthplaces_summary AS
            SELECT
                tree_id,
                COALESCE(birth_country, 'Unknown') AS normalized_country,
                COALESCE(birth_region, 'Unknown') AS normalized_region,
                COUNT(DISTINCT handle) AS person_count,
                MIN(birth_year) AS earliest_birth_year,
                MAX(birth_year) AS latest_birth_year
            FROM {ds}.v_people_enriched
            WHERE birth_place IS NOT NULL
            GROUP BY tree_id, normalized_country, normalized_region
        """,
        "v_migration_timeline": f"""
            CREATE OR REPLACE VIEW {ds}.v_migration_timeline AS
            SELECT
                e.tree_id,
                CAST(FLOOR((e.year - 1) / 100) + 1 AS INT64) AS century,
                e.event_type,
                COALESCE(pl.normalized_country, 'Unknown') AS normalized_country,
                COALESCE(pl.normalized_region, 'Unknown') AS normalized_region,
                COUNT(DISTINCT e.handle) AS event_count
            FROM {ds}.events e
            LEFT JOIN {ds}.v_places_enriched pl
              ON e.tree_id = pl.tree_id AND e.place_handle = pl.handle
            WHERE e.year IS NOT NULL
              AND e.place_handle IS NOT NULL
              AND e.event_type IN ('Birth', 'Death', 'Marriage', 'Residence', 'Arrival', 'Departure', 'Burial')
            GROUP BY e.tree_id, century, e.event_type, normalized_country, normalized_region
        """,
    }


def parse_root_persons(value: str) -> list[tuple[str, str]]:
    """Parse `tree-1:<handle>,tree-2:<handle>` into [(tree_id, handle), ...].

    The same real person usually has a different handle in each tree, so one
    root per tree lets the direct line follow both trees.
    """
    roots: list[tuple[str, str]] = []
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        tree_id, sep, handle = item.partition(":")
        if not sep or not tree_id.strip() or not handle.strip():
            raise ValueError(f"ROOT_PERSONS entry must look like tree-id:handle, got {item!r}")
        roots.append((tree_id.strip(), handle.strip()))
    return roots


def build_direct_ancestor_views(
    project_id: str,
    dataset_id: str,
    roots: list[tuple[str, str]],
) -> dict[str, str]:
    ds = f"`{project_id}.{dataset_id}`"

    def esc(s: str) -> str:
        # Escape single quotes defensively
        return s.replace("'", "\\'")

    root_filter = " OR ".join(
        f"(tree_id = '{esc(t)}' AND handle = '{esc(h)}')" for t, h in roots
    )
    return {
        "v_direct_ancestors": f"""
            CREATE OR REPLACE VIEW {ds}.v_direct_ancestors AS
            WITH RECURSIVE lineage AS (
                SELECT
                    tree_id,
                    handle AS person_handle,
                    0 AS generation,
                    'Root' AS lineage_path
                FROM {ds}.people
                WHERE {root_filter}

                UNION ALL

                SELECT
                    f.tree_id,
                    parent.parent_handle AS person_handle,
                    l.generation + 1 AS generation,
                    CASE
                        WHEN l.generation = 0 THEN parent.side
                        ELSE CONCAT(l.lineage_path, ' -> ', parent.side)
                    END AS lineage_path
                FROM lineage l
                JOIN {ds}.family_children fc
                  ON l.tree_id = fc.tree_id AND l.person_handle = fc.child_handle
                JOIN {ds}.families f
                  ON fc.tree_id = f.tree_id AND fc.family_handle = f.handle
                CROSS JOIN UNNEST([
                    STRUCT(f.father_handle AS parent_handle, 'Paternal' AS side),
                    STRUCT(f.mother_handle AS parent_handle, 'Maternal' AS side)
                ]) AS parent
                WHERE parent.parent_handle IS NOT NULL
                  AND l.generation < 25
            )
            SELECT
                l.tree_id,
                l.person_handle,
                l.generation,
                l.lineage_path,
                p.gramps_id,
                p.full_name,
                p.given_name,
                p.surname,
                p.gender,
                p.birth_year,
                p.birth_place,
                p.birth_country,
                p.birth_region,
                p.death_year,
                p.death_place,
                p.is_living
            FROM lineage l
            JOIN {ds}.v_people_enriched p
              ON l.tree_id = p.tree_id AND l.person_handle = p.handle
        """,
        "v_direct_ancestors_distinct": f"""
            CREATE OR REPLACE VIEW {ds}.v_direct_ancestors_distinct AS
            SELECT
                tree_id,
                person_handle,
                MIN(generation) AS min_generation,
                COUNT(*) AS lineage_path_count,
                -- Which of the root's parents this ancestor descends through
                -- ('Paternal', 'Maternal', or both joined by '+' after pedigree collapse)
                STRING_AGG(DISTINCT SPLIT(lineage_path, ' -> ')[SAFE_OFFSET(0)], '+'
                           ORDER BY SPLIT(lineage_path, ' -> ')[SAFE_OFFSET(0)]) AS root_side,
                ANY_VALUE(gramps_id) AS gramps_id,
                ANY_VALUE(full_name) AS full_name,
                ANY_VALUE(given_name) AS given_name,
                ANY_VALUE(surname) AS surname,
                ANY_VALUE(gender) AS gender,
                ANY_VALUE(birth_year) AS birth_year,
                ANY_VALUE(birth_place) AS birth_place,
                ANY_VALUE(birth_country) AS birth_country,
                ANY_VALUE(birth_region) AS birth_region,
                ANY_VALUE(death_year) AS death_year,
                ANY_VALUE(death_place) AS death_place,
                ANY_VALUE(is_living) AS is_living
            FROM {ds}.v_direct_ancestors
            GROUP BY tree_id, person_handle
        """,
        # One row per real ancestor across all trees. Every tree is rooted at the
        # same person, so an ancestor's position in the pedigree (its lineage
        # path, e.g. 'Maternal -> Paternal') identifies the same real person in
        # each tree even when the trees spell the name differently (maiden vs.
        # married name) or one tree lacks the dates. A person reached by several
        # paths (pedigree collapse) is keyed on the alphabetically first path.
        # Field values prefer the record that has a birth year, then tree order.
        "v_direct_ancestors_merged": f"""
            CREATE OR REPLACE VIEW {ds}.v_direct_ancestors_merged AS
            WITH per_record AS (
                SELECT
                    a.tree_id,
                    a.person_handle,
                    MIN(a.lineage_path) AS canonical_path
                FROM {ds}.v_direct_ancestors a
                GROUP BY a.tree_id, a.person_handle
            ),
            records AS (
                SELECT r.canonical_path, d.*
                FROM per_record r
                JOIN {ds}.v_direct_ancestors_distinct d
                  ON d.tree_id = r.tree_id AND d.person_handle = r.person_handle
            )
            SELECT
                canonical_path,
                MIN(min_generation) AS min_generation,
                MAX(lineage_path_count) AS lineage_path_count,
                STRING_AGG(DISTINCT root_side, '+' ORDER BY root_side) AS root_side,
                ARRAY_AGG(DISTINCT tree_id ORDER BY tree_id) AS trees,
                ARRAY_AGG(STRUCT(tree_id, person_handle, gramps_id, full_name) ORDER BY tree_id) AS records,
                ARRAY_AGG(full_name IGNORE NULLS ORDER BY birth_year IS NULL, tree_id LIMIT 1)[SAFE_OFFSET(0)] AS full_name,
                ARRAY_AGG(given_name IGNORE NULLS ORDER BY birth_year IS NULL, tree_id LIMIT 1)[SAFE_OFFSET(0)] AS given_name,
                ARRAY_AGG(surname IGNORE NULLS ORDER BY birth_year IS NULL, tree_id LIMIT 1)[SAFE_OFFSET(0)] AS surname,
                ARRAY_AGG(gender IGNORE NULLS ORDER BY tree_id LIMIT 1)[SAFE_OFFSET(0)] AS gender,
                ARRAY_AGG(birth_year IGNORE NULLS ORDER BY tree_id LIMIT 1)[SAFE_OFFSET(0)] AS birth_year,
                ARRAY_AGG(birth_place IGNORE NULLS ORDER BY birth_year IS NULL, tree_id LIMIT 1)[SAFE_OFFSET(0)] AS birth_place,
                ARRAY_AGG(birth_country IGNORE NULLS ORDER BY birth_year IS NULL, tree_id LIMIT 1)[SAFE_OFFSET(0)] AS birth_country,
                ARRAY_AGG(birth_region IGNORE NULLS ORDER BY birth_year IS NULL, tree_id LIMIT 1)[SAFE_OFFSET(0)] AS birth_region,
                MAX(death_year) AS death_year,
                ARRAY_AGG(death_place IGNORE NULLS ORDER BY birth_year IS NULL, tree_id LIMIT 1)[SAFE_OFFSET(0)] AS death_place,
                -- Any tree recording a death (is_living = FALSE) wins
                LOGICAL_AND(is_living) AS is_living
            FROM records
            GROUP BY canonical_path
        """,
    }


def build_person_media_view(
    project_id: str,
    dataset_id: str,
    has_direct_ancestors: bool,
) -> dict[str, str]:
    ds = f"`{project_id}.{dataset_id}`"
    if has_direct_ancestors:
        da_join = f"""
            LEFT JOIN {ds}.v_direct_ancestors_distinct da
              ON links.tree_id = da.tree_id AND links.person_handle = da.person_handle
        """
        da_cols = """
                (da.person_handle IS NOT NULL) AS is_direct_ancestor,
                da.min_generation,
                da.root_side,"""
    else:
        da_join = ""
        da_cols = """
                FALSE AS is_direct_ancestor,
                CAST(NULL AS INT64) AS min_generation,
                CAST(NULL AS STRING) AS root_side,"""

    return {
        "v_person_media": f"""
            CREATE OR REPLACE VIEW {ds}.v_person_media AS
            WITH person_links AS (
                SELECT
                    mr.tree_id,
                    mr.owner_handle AS person_handle,
                    mr.media_handle,
                    'person' AS link_source,
                    CAST(NULL AS STRING) AS event_handle,
                    CAST(NULL AS STRING) AS event_type,
                    CAST(NULL AS INT64) AS event_year,
                    CAST(NULL AS STRING) AS event_description,
                    mr.seq
                FROM {ds}.media_refs mr
                WHERE mr.owner_type = 'person'

                UNION ALL

                SELECT
                    mr.tree_id,
                    er.owner_handle AS person_handle,
                    mr.media_handle,
                    'event' AS link_source,
                    e.handle AS event_handle,
                    e.event_type,
                    e.year AS event_year,
                    e.description AS event_description,
                    mr.seq
                FROM {ds}.media_refs mr
                JOIN {ds}.events e
                  ON mr.tree_id = e.tree_id AND mr.owner_handle = e.handle
                JOIN {ds}.event_refs er
                  ON e.tree_id = er.tree_id AND e.handle = er.event_handle
                WHERE mr.owner_type = 'event'
                  AND er.owner_type = 'person'
            )
            SELECT
                links.tree_id,
                links.person_handle,
                p.gramps_id AS person_gramps_id,
                p.full_name,
                p.birth_year,
                p.death_year,
                p.is_living,
                p.is_private,{da_cols}
                links.media_handle,
                m.gramps_id AS media_gramps_id,
                m.src,
                m.mime,
                m.description AS media_description,
                links.link_source,
                links.event_handle,
                links.event_type,
                links.event_year,
                links.event_description,
                links.seq
            FROM person_links links
            JOIN {ds}.people p
              ON links.tree_id = p.tree_id AND links.person_handle = p.handle
            JOIN {ds}.media m
              ON links.tree_id = m.tree_id AND links.media_handle = m.handle
            {da_join}
        """,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy analytical BigQuery views.")
    parser.add_argument("--root-tree-id", default=None, help="Optional root tree_id for v_direct_ancestors")
    parser.add_argument("--root-person-handle", default=None, help="Optional root person handle for v_direct_ancestors")
    args = parser.parse_args()

    load_dotenv()
    project_id = os.environ["GCP_PROJECT_ID"]
    dataset_id = os.environ.get("BQ_DATASET", "genealogy")
    root_tree_id = args.root_tree_id or os.environ.get("ROOT_TREE_ID", "tree-1")
    root_person_handle = args.root_person_handle or os.environ.get("ROOT_PERSON_HANDLE", "").strip()

    # ROOT_PERSONS (one root per tree) wins unless a single root was passed on the command line.
    roots: list[tuple[str, str]] = []
    root_persons = os.environ.get("ROOT_PERSONS", "").strip()
    if root_persons and not args.root_person_handle:
        roots = parse_root_persons(root_persons)
    elif root_person_handle:
        roots = [(root_tree_id, root_person_handle)]

    client = bigquery.Client(project=project_id)
    views = build_tree_wide_views(project_id, dataset_id)
    if roots:
        print(f"[INFO] Direct-ancestor roots: {len(roots)} ({', '.join(t for t, _ in roots)})")
        views.update(build_direct_ancestor_views(project_id, dataset_id, roots))
    else:
        print("[INFO] ROOT_PERSONS / ROOT_PERSON_HANDLE not set; skipping v_direct_ancestors until a root person is provided.")

    views.update(build_person_media_view(project_id, dataset_id, has_direct_ancestors=bool(roots)))

    for name, sql in views.items():
        client.query(sql).result()
        print(f"[DEPLOYED] {project_id}.{dataset_id}.{name}")


if __name__ == "__main__":
    main()
