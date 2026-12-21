import argparse
import sys
from pathlib import Path


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from open_english_teacher.db import DEFAULT_DB_PATH, init_db

    parser = argparse.ArgumentParser(
        description="Initialize the SQLite database with empty MVP tables."
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to the SQLite database file (default: data/app.db).",
    )
    db_file = init_db(parser.parse_args().db_path)
    print(f"Initialized SQLite database at {db_file}")


if __name__ == "__main__":
    main()
