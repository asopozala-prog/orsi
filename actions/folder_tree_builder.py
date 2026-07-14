from pathlib import Path
import subprocess


TREE_EXECUTABLE = "/opt/local/bin/tree"


def build_folder_tree(
    shelf_root: Path,
    output_path: Path,
) -> None:
    """
    Build a plain-text folder tree for any shelf.
    """

    output_path.parent.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        [TREE_EXECUTABLE, str(shelf_root)],
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"tree command failed for {shelf_root}: {result.stderr.strip()}"
        )

    output_path.write_text(result.stdout, encoding="utf-8")
