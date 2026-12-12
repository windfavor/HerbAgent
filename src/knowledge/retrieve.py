import argparse
import json

from .database import SOURCE_COLUMNS, read_knowledge, source_ref


def retrieve_classics(query: str) -> list[dict]:
    query = query.strip()
    if not query:
        return []
    with read_knowledge() as db:
        hits = db.execute(
            f"""
            SELECT {SOURCE_COLUMNS}, c.excerpt, c.content_sha256
            FROM chunks AS c
            JOIN sources AS s ON s.source_id = c.source_id
            WHERE s.kind = 'classic_original' AND c.license_status = 'verified_for_display'
              AND (instr(c.excerpt, ?) > 0 OR instr(c.locator_label, ?) > 0)
            ORDER BY (instr(c.excerpt, ?) > 0) DESC, c.chunk_id
            """, (query, query, query),
        )
        return [
            {**source_ref(row), "excerpt": row["excerpt"], "content_sha256": row["content_sha256"]}
            for row in hits
        ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Search display-licensed classical excerpts.")
    parser.add_argument("query", help="Literal substring in the source text or locator.")
    args = parser.parse_args()
    print(json.dumps(retrieve_classics(args.query), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
