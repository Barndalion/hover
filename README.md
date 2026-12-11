# Hover

**Version 1.1.0**

Hover is a Windows desktop utility that shows lightweight previews when you hover over supported files in File Explorer. It runs in the system tray and can be exited from the tray menu.

## Features

- Preview PDF, DOCX, JPG/JPEG, and PNG files.
- Generate previews in the background so Explorer browsing stays responsive.
- Watch the folder currently open in Explorer for file changes.
- Cache preview status and metadata locally.

Hover monitors the current Explorer folder; it does not scan the entire home directory at startup.

## Run

From the project directory, install the dependencies and start Hover:

```powershell
python -m pip install -r requirements.txt
python main.py
```

Hover requires Windows because it uses Windows Explorer and UI Automation APIs. The tray icon may appear in the notification area's overflow menu.

## Project layout

- `main.py` — application startup and system-tray menu
- `GUI/` — Explorer hover detection and preview popup
- `core/` — preview engine, file indexing, database, and folder watcher
- `parsers/` — document-specific preview generation
