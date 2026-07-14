"""
AI-File-Steward

Module: TEST
Name: content_reader_all_test

Description:
    Tests the content reader against every file and writes a Markdown report.

Author:
    Mei & Hormus
"""

from pathlib import Path

from config import FOLDER_NAME
from find_folder import find_folder
from file_inventory import build_inventory
from content_reader import read_content


REPORT_PATH = Path("reports/content_reader_report.md")


def main():
    folder = find_folder(FOLDER_NAME)
    inventory = build_inventory(folder)

    with REPORT_PATH.open("w", encoding="utf-8") as report:
        report.write("# AI-File-Steward Content Reader Report\n\n")
        report.write(f"**Folder:** `{folder}`\n\n")
        report.write(f"**Tested files:** {len(inventory)}\n\n")

        for item in inventory:
            file = Path(item["path"])
            content = read_content(file)

            report.write(f"## {item['name']}\n\n")
            report.write(f"- Folder: `{item['folder']}`\n")
            report.write(f"- Type: `{item['extension']}`\n")

            if content is None:
                report.write("- Status: ❌ Not supported\n\n")
                continue

            report.write("- Status: ✅ Read successfully\n")
            report.write(f"- About: {content['about']}\n")
            report.write(f"- Topics: {', '.join(content['topics'])}\n")
            report.write(f"- Keywords: {', '.join(content['keywords'][:10])}\n")
            report.write(f"- Dates: {', '.join(content['dates'])}\n\n")

            report.write("### Preview\n\n")
            report.write("```text\n")
            report.write(content["content"][:500])
            report.write("\n```\n\n")

    print(f"✅ Report written to {REPORT_PATH}")


if __name__ == "__main__":
    main()