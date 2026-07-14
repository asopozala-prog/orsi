"""
AI-File-Steward

Module: TEST
Name: qwen_pdf_intro_test

Description:
    Sends one PDF document to local Qwen and asks for an archive-style introduction.

Author:
    Mei & Hormus
"""

from pathlib import Path

import requests

from config import FOLDER_NAME
from find_folder import find_folder
from file_inventory import build_inventory
from content_reader import read_content


URL = "http://127.0.0.1:8080/v1/chat/completions"
REPORT_PATH = Path("reports/qwen_pdf_intro_report.md")


def ask_qwen(prompt: str) -> str:
    payload = {
        "model": "qwen2.5",
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "temperature": 0.2,
        "max_tokens": 500,
    }

    response = requests.post(URL, json=payload)
    response.raise_for_status()

    return response.json()["choices"][0]["message"]["content"]


def main():
    folder = find_folder(FOLDER_NAME)
    inventory = build_inventory(folder)

    for item in inventory:
        if item["extension"] != ".pdf":
            continue

        result = read_content(Path(item["path"]))

        if result is None:
            continue

        prompt = f"""
You are helping organize a local personal document archive.

Read the document text below.

Write:

1. A one-paragraph introduction.
2. What the document is mainly about.
3. Who would probably use this document.
4. Important topics.
5. A suggested filename.
6. A suggested folder.

Document text:

{result["content"][:2500]}
"""

        answer = ask_qwen(prompt)

        with REPORT_PATH.open("w", encoding="utf-8") as report:
            report.write("# AI-File-Steward Qwen PDF Introduction Report\n\n")
            report.write(f"## Source File\n\n")
            report.write(f"- Name: `{item['name']}`\n")
            report.write(f"- Folder: `{item['folder']}`\n")
            report.write(f"- Path: `{item['path']}`\n\n")

            report.write("## Python Detection\n\n")
            report.write(f"- About: {result['about']}\n")
            report.write(f"- Topics: {', '.join(result['topics'])}\n")
            report.write(f"- Keywords: {', '.join(result['keywords'][:10])}\n")
            report.write(f"- Dates: {', '.join(result['dates'])}\n\n")

            report.write("## Qwen Introduction\n\n")
            report.write(answer)
            report.write("\n")

        print(f"✅ Qwen PDF intro report written to {REPORT_PATH}")
        break


if __name__ == "__main__":
    main()