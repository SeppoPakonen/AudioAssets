# LyricsEditor Handoff 1

This folder captures the state of the `src/LyricsEditor` work so another conversation can continue cleanly.

## What LyricsEditor is
LyricsEditor is a U++ desktop application for editing song project data. It manages:
- song metadata
- lyric lines and per-line ratings
- AI review metadata
- total conversion workflows that consume TOON or JSON from the clipboard
- compare/review dialogs for choosing among alternative rewrites

In practice, it is a structured song-editor and AI-workflow tool rather than a plain text editor.

## High-level repo situation
- Repository root currently lives at `E:\active\sblo\Dev\AudioAssets`.
- The LyricsEditor work is under `src/LyricsEditor`.
- There are many unrelated changes in the worktree outside the LyricsEditor area. Do not clean them up unless explicitly asked.

## Current implementation state
The following LyricsEditor changes are already in place:
- total conversion prompts now explicitly require a new song title
- total conversion alternatives can carry a dedicated `title`
- compare dialog headers show the alternative title when available
- selected alternative title is applied back into the song model
- fenced TOON and JSON clipboard extraction uses the last closing fence
- recent files support exists in the File menu
- Open / Save / Save As remember a useful starting directory
- the metadata dock gained the `Low Friction` field

## Relevant code pointers
Use these files as the first stop when resuming:
- `src/LyricsEditor/MainWindow.cpp`
- `src/LyricsEditor/TotalConversionDialog.cpp`
- `src/LyricsEditor/SongModel.h`
- `src/LyricsEditor/DockViews.cpp`
- `src/LyricsEditor/MenuSetup.cpp`

Key details already confirmed in code:
- `MainWindow.cpp:1373` adds a hard requirement that every total conversion alternative includes a clearly new song title.
- `MainWindow.cpp:1407` and `MainWindow.cpp:1415` use `ReverseFind("```")` for fenced clipboard extraction.
- `TotalConversionDialog.cpp:446` adds the same rename requirement to the iteration prompt.
- `TotalConversionDialog.cpp:337` displays the alternative title in the compare grid header.
- `TotalConversionDialog.cpp:578-591` applies the selected alternative title to the resulting song.
- `SongModel.h:133` adds `title` to `ConversionAlternative`.
- `SongModel.h:155` still contains the main song `title` field.
- `MenuSetup.cpp:53` has the `Recent Files` menu.
- `DockViews.cpp:143` includes `Low Friction`.

## Build state
Last known build command:
```powershell
C:\Users\sblo\Dev\ai-upp\bin\build.exe -m MSVS26x64 --source-roots ".;../ai-upp" -j12 src/LyricsEditor/LyricsEditor.upp
```

Result:
- compilation succeeded
- linking failed because `bin\LyricsEditor.exe` was already open and locked

Known blocker:
- running process `LyricsEditor.exe` held the output executable open

## What the user was asking for
The last explicit request before this handoff was to create a folder that preserves enough context to continue the conversation elsewhere, with several files and "all essential and more".

## What should happen next
If the next session continues code work:
1. Close or kill the running `LyricsEditor.exe`.
2. Re-run the LyricsEditor build.
3. If there is still a total conversion issue, inspect whether the AI output schema now needs an explicit `title` field in more places.
4. Keep the clipboard extraction and title propagation logic aligned between main-window paste and compare-dialog paste.
