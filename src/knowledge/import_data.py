import argparse
import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

from .database import PROJECT_ROOT, knowledge_db_path
from .expanded_data import import_expansion


def import_data(database: Path) -> None:
    schema = "\n".join(
        Path(__file__).with_name(name).read_text(encoding="utf-8")
        for name in ("schema.sql", "formula_schema.sql", "graph_schema.sql")
    )
    seed = "\n".join(
        (PROJECT_ROOT / "data" / "graph" / name).read_text(encoding="utf-8")
        for name in ("mint.sql", "shanghanlun.sql")
    )
    database.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.create_function(
            "sha256", 1, lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest()
        )
        connection.executescript(f"BEGIN IMMEDIATE;\n{schema}\n{seed}")
        import_expansion(connection)
        graph_seed = "\n".join(
            (PROJECT_ROOT / "data" / "graph" / name).read_text(encoding="utf-8")
            for name in ("t07.sql", "card-enrichment.sql", "directory-enrichment.sql")
        )
        # execute statements on the open transaction; executescript would commit it.
        statement = ""
        for line in graph_seed.splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                connection.execute(statement)
                statement = ""
        if statement.strip():
            raise ValueError("Incomplete graph seed statement")


def main() -> None:
    parser = argparse.ArgumentParser(description="Import the verified HerbAgent knowledge pilot.")
    parser.add_argument("--db", type=Path, default=knowledge_db_path())
    args = parser.parse_args()
    import_data(args.db)
    print(f"Knowledge data ready: {args.db.resolve()}")


if __name__ == "__main__":
    main()
