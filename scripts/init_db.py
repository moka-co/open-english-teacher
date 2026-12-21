import argparse
import sys
from pathlib import Path


def _ensure_src_on_path() -> None:
    src_dir = Path(__file__).resolve().parents[1] / "src"
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Initialize the SQLite database with empty MVP tables.",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=Path("data/app.db"),
        help="Path to the SQLite database file (default: data/app.db).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _ensure_src_on_path()
    from open_english_teacher.db import init_db

    args = parse_args(argv)
    db_file = init_db(args.db_path)
    print(f"Initialized SQLite database at {db_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
