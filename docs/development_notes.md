# AI-File-Steward — Technical Development Notes

Last updated: 2026-07-08

## Current Project Location

Code project:

```text
/Users/kugel/AI-File-Steward
```

Image data folder:

```text
/Users/kugel/Downloads/AI-Image-Steward
```

Image workflow folders:

```text
/Users/kugel/Downloads/AI-Image-Steward/incoming
/Users/kugel/Downloads/AI-Image-Steward/processed
```

## Active Python Environment

Virtual environment:

```text
/Users/kugel/AI-File-Steward/.venv
```

Verified Python path:

```text
/Users/kugel/AI-File-Steward/.venv/bin/python
```

Important: LaunchAgent does not reliably know the shortcut command `python`.

When a background service calls Python, always use the full path:

```text
/Users/kugel/AI-File-Steward/.venv/bin/python
```

## Active Background Services

Two macOS LaunchAgents are currently used.

### 1. Image Converter Watcher

LaunchAgent file:

```text
/Users/kugel/Library/LaunchAgents/com.kugel.ai-image-steward.plist
```

Runs:

```text
/Users/kugel/AI-File-Steward/image_watcher.py
```

Purpose:

```text
Watches:
    /Users/kugel/Downloads/AI-Image-Steward/incoming

When a new image appears:
    runs image_converter.py

Output:
    /Users/kugel/Downloads/AI-Image-Steward/processed
```

### 2. Download Image Router

LaunchAgent file:

```text
/Users/kugel/Library/LaunchAgents/com.kugel.download-image-router.plist
```

Runs:

```text
/Users/kugel/AI-File-Steward/download_image_router.py
```

Purpose:

```text
Watches:
    /Users/kugel/Downloads

When a new image appears:
    moves it to:
    /Users/kugel/Downloads/AI-Image-Steward/incoming
```

## Current Image Automation Pipeline

```text
Downloaded / AirDropped image
        ↓
/Users/kugel/Downloads
        ↓
download_image_router.py
        ↓
/Users/kugel/Downloads/AI-Image-Steward/incoming
        ↓
image_watcher.py
        ↓
image_converter.py
        ↓
/Users/kugel/Downloads/AI-Image-Steward/processed
```

## Important Behavior

`download_image_router.py` should ignore files that already existed in Downloads when the service started.

The important line is:

```python
seen = {
    file.name
    for file in DOWNLOADS_DIR.iterdir()
    if file.is_file()
}
```

This prevents the router from moving old images when the Mac starts.

## Known Bug Fixed

### Problem

`image_watcher.py` worked in Terminal but failed as a LaunchAgent.

Error:

```text
FileNotFoundError: [Errno 2] No such file or directory: 'python'
```

### Cause

Terminal has a normal shell environment and can find `python`.

LaunchAgent has a minimal environment and cannot always find `python`.

### Fix

Do not call:

```python
subprocess.run(["python", "image_converter.py"])
```

Use absolute paths instead:

```python
subprocess.run(
    [
        "/Users/kugel/AI-File-Steward/.venv/bin/python",
        "/Users/kugel/AI-File-Steward/image_converter.py",
    ],
    check=False,
)
```

## Useful Debug Commands

Check whether image watcher is loaded:

```bash
launchctl list | grep ai-image-steward
```

Check whether download router is loaded:

```bash
launchctl list | grep download-image-router
```

Restart image watcher:

```bash
launchctl kickstart -k gui/$(id -u)/com.kugel.ai-image-steward
```

Restart download router:

```bash
launchctl kickstart -k gui/$(id -u)/com.kugel.download-image-router
```

Validate image watcher plist:

```bash
plutil -lint ~/Library/LaunchAgents/com.kugel.ai-image-steward.plist
```

Validate download router plist:

```bash
plutil -lint ~/Library/LaunchAgents/com.kugel.download-image-router.plist
```

Check image watcher error log:

```bash
tail -40 ~/AI-File-Steward/image_watcher.err.log
```

Check image watcher output log:

```bash
tail -40 ~/AI-File-Steward/image_watcher.out.log
```

Check download router error log:

```bash
tail -40 ~/AI-File-Steward/download_image_router.err.log
```

Check download router output log:

```bash
tail -40 ~/AI-File-Steward/download_image_router.out.log
```

## Current Important Python Files

### image_converter.py

Purpose:

```text
Reads image files from incoming/
Renames them using file creation date/time
Converts them to JPG
Writes output to processed/
```

Uses:

```text
/usr/bin/sips
```

Verified location:

```text
/usr/bin/sips
```

Supported image types:

```python
{
    ".heic",
    ".heif",
    ".png",
    ".tif",
    ".tiff",
    ".jpeg",
    ".jpg",
}
```

### image_watcher.py

Purpose:

```text
Watches incoming/
When new file appears, runs image_converter.py
```

Important caution:

```text
When running under LaunchAgent, do not call "python".
Use the absolute Python path.
```

### download_image_router.py

Purpose:

```text
Watches Downloads/
Moves new image files into AI-Image-Steward/incoming/
```

Important caution:

```text
It must not move all existing images on startup.
Initialize "seen" with existing files first.
```

## LaunchAgent Notes

LaunchAgent files live here:

```text
/Users/kugel/Library/LaunchAgents
```

This folder is hidden in Finder.

To open it in Finder:

```text
Finder → Cmd + Shift + G → ~/Library/LaunchAgents
```

To open in VS Code:

```bash
code ~/Library/LaunchAgents
```

## What To Be Careful About Later

1. Do not let automation modify old files unexpectedly.
2. Always test watcher scripts manually before loading them as LaunchAgents.
3. Always validate `.plist` files with `plutil -lint`.
4. Always use absolute paths in LaunchAgent scripts.
5. Keep router and worker separate:

   * router moves files;
   * watcher detects incoming files;
   * converter performs conversion.
6. Check logs before guessing when something fails.
7. If a script works in Terminal but not as LaunchAgent, suspect environment/path issues first.

## Current Status

Working:

```text
Download / AirDrop image
        ↓
Automatically moved to incoming/
        ↓
Automatically converted to JPG
        ↓
Saved in processed/
```

Verified issue fixed:

```text
LaunchAgent could not find python.
Fixed by using absolute Python path.
```

## Next Possible Improvements

1. Add a small conversion log file.
2. Avoid reconverting already processed images using a persistent record.
3. Add EXIF-based date detection if file creation date is not reliable.
4. Add AI image description later.
5. Add semantic image filenames later.
6. Add a small status checker script for all LaunchAgents.

2026-07-08

Objective:
Build the first local OCR pipeline for scanned PDFs.

Problem:
Homebrew no longer reliably supports macOS Monterey (12.7.6) and the installation failed.

Decision:
Installed Tesseract using MacPorts instead.

Reason:
MacPorts continues to support Monterey and provides prebuilt binaries.

Result:
Tesseract 5.4.1 installed successfully.
Default OCR languages:
    eng + deu

Future implication:
Use MacPorts for future system-level packages on this Mac whenever Homebrew support is insufficient.
