import argparse
import json
from pathlib import Path

from orsi.backend.inspection_service import inspect_folder


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspect a folder with Orsi."
    )
    parser.add_argument(
        "folder",
        type=Path,
        help="Folder Orsi should inspect.",
    )
    args = parser.parse_args()

    try:
        result = inspect_folder(args.folder)
    except (FileNotFoundError, NotADirectoryError, PermissionError) as error:
        raise SystemExit(f"❌ {error}") from error

    print("🐌 Orsi inspection completed.")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
