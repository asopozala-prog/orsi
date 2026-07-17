import argparse
import json
from pathlib import Path

from orsi.backend.stage1_orchestrator import run_stage1


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run Orsi Stage 1 for a folder."
    )
    parser.add_argument(
        "folder",
        type=Path,
        help="Folder Orsi should inspect.",
    )
    args = parser.parse_args()

    result = run_stage1(args.folder)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
