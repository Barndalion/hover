# Hover

Hover is a desktop utility designed to generate lightweight file previews for supported document and image types while a user browses files in Windows Explorer. The project is currently in Version 1 and focuses on a simple, background-driven experience: scan files, create previews, and show them when the user hovers over a supported file.

## What Hover Does

Hover watches the folder the user is currently browsing, indexes supported files, and generates preview images in the background. When the cursor hovers over a supported file, the application can display a preview without needing to open the file directly.

### Supported file types

The current implementation supports:

- PDF
- DOCX
- JPG / JPEG
- PNG

## Current Status

This project is an early Version 1 release. It is functional as a prototype and is intended to demonstrate the core preview workflow, but it may still have limitations or rough edges as development continues.

## How to Run

Run the application from the project root with:

```bash
python main.py
```

The app starts from the main entry point and then initializes the preview engine, background watcher, and GUI controller automatically.

## Project Overview

The application is organized around a few key components:

- main.py: the application entry point
- core/engine.py: coordinates preview jobs, indexing, and background processing
- core/scanner.py: scans folders for supported files
- core/preview_generator.py: converts supported files into preview images
- core/background/watcher.py: watches filesystem changes for updates
- GUI/hover_controller.py: detects hover activity and manages the preview popup
- parsers/: format-specific parsers for generating previews

## How It Works

1. The app starts the preview engine and begins scanning the user's home directory.
2. Supported files are queued for preview generation.
3. A background worker processes those jobs and stores preview metadata.
4. The hover controller tracks the mouse position and checks whether the file under the cursor has a preview available.
5. If a preview is ready, it is shown in a popup near the cursor.

## Architecture Notes

The design uses a small background processing pipeline:

- A queue-based job system handles preview generation work
- The engine tracks status for each file, including whether it is indexing, ready, or failed
- The filesystem watcher uses debouncing so rapid save events do not create duplicate jobs
- The GUI layer remains separate from the preview generation logic to keep the app modular

## Dependencies

This project relies on Python libraries such as:

- Pillow
- PyMuPDF
- watchdog

If needed, these can be installed into your environment before running the app.

## Folder Structure

```text
hover/
├── main.py
├── core/
│   ├── background/
│   ├── database.py
│   ├── engine.py
│   ├── errors.py
│   ├── file_record.py
│   ├── file_record_factory.py
│   ├── preview_generator.py
│   ├── registry.py
│   └── scanner.py
├── GUI/
│   ├── explorer_context.py
│   ├── hover_controller.py
│   └── hover_popup.py
├── parsers/
│   └── docxparser.py
└── database/
```

## Notes for Developers

- The app is currently focused on preview generation rather than full document editing or advanced search features.
- File previews are generated asynchronously so the UI stays responsive.
- The current implementation is best understood as a prototype for a hover-based preview workflow.

## Future Direction

Future improvements could include:

- better support for more file formats
- improved preview quality and layout
- more robust error handling
- a cleaner user interface and configuration options
