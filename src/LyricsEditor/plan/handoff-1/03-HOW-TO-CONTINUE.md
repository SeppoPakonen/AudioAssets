# How to Continue

If you resume this work in another chat, start here:

1. Read `00-HANDOFF.md`.
2. Read `01-CHANGES.md`.
3. Read `02-OPEN-ISSUES.md`.
4. Close the running `LyricsEditor.exe` if the next step is a rebuild.
5. Rebuild with:
   ```powershell
   C:\Users\sblo\Dev\ai-upp\bin\build.exe -m MSVS26x64 --source-roots ".;../ai-upp" -j12 src/LyricsEditor/LyricsEditor.upp
   ```

Suggested follow-up checks:
- Paste the sample TOON text from the conversation into total conversion and confirm it parses.
- Open the Compare Conversion Alternatives dialog and confirm the new title is visible when present.
- Verify that applying alternatives also updates the song title.
- Confirm the File menu recent-file list still works after reopening the app.

If you need to explain the program to someone else, use one of these summaries:
- `LyricsEditor` is a U++ song-project editor with metadata, ratings, compare workflows, and AI clipboard import/export.
- `LyricsEditor` is a structured lyrics editor that can ingest AI-produced TOON or JSON responses and apply them safely.
