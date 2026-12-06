# Clipboard History Manager

A local, opt-in, text-only clipboard history manager written in Python and Tkinter.

## Requirements
- Python 3.10+
- Tkinter (bundled with most Windows/macOS Python distributions; Linux may require `python3-tk`)
- A graphical desktop session with clipboard access

## Run
```bash
python clipboard_history_manager.py
```

Click **Start Monitoring** to opt in. Text copied *after* monitoring starts is added to the history. Search entries, favorite, edit, copy again, or delete them. Use Export JSON / Export CSV to save a history file, or Import JSON to load an earlier export.

## Privacy and limitations
- Monitoring starts OFF; no hidden or background process is installed.
- History exists only in RAM unless you explicitly export it.
- The app monitors **text only**, not images, files, or clipboard formats other than text.
- Sensitive-data pattern filtering is heuristic and cannot guarantee secrets are never captured. Pause monitoring before copying credentials or private data.
- Exported JSON and CSV files are **not encrypted**. Store them securely or avoid exporting sensitive history.
- The app must remain open for monitoring to work.
- Tkinter clipboard behavior depends on OS and graphical session; Wayland clipboard support can vary.
- Editing snippets uses a single-line dialog; multiline text can still be captured and viewed.

## Files
- `clipboard_history_manager.py`: complete application
- `requirements.txt`: no third-party Python dependencies
- `LICENSE`: MIT License
