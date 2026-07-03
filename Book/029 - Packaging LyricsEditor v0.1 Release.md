# Packaging LyricsEditor v0.1 Release

I rebuilt `LyricsEditor` and packaged a versioned release bundle under `bin/v0.1/`. The release folder now contains the executable, a short README, the two rule JSON files the app expects at runtime, and a sanitized `example.json` derived from `escsrc/01 Freshman/E01.json`.

The example project keeps the song metadata and lyric lines, but I stripped the per-line `comment` fields and the `ai_review` block so the sample is less verbose and avoids carrying internal editorial notes. I kept the project structure intact so it can still be opened as a realistic sample.

While rebuilding, I had to fix a BLITZ-specific helper-name collision between `main.cpp`, `MainWindow.cpp`, and `TotalConversionDialog.cpp`. Renaming the local helper functions unblocked the build and let the executable link cleanly again.
