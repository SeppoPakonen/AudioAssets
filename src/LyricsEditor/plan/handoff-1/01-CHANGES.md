# Change Log

## Total conversion title propagation
- The conversion prompt now tells the model to rename the song as part of the conversion.
- The TOON schema example now includes a `title` field.
- The compare dialog can read and show that title.
- When the user applies alternatives, the selected title is copied into the final song.

## Clipboard parsing
- The clipboard extraction for fenced TOON and fenced JSON blocks now uses the last closing fence instead of the first one.
- This is meant to tolerate AI responses that contain more than one fenced block or extra markdown around the structured output.

## Metadata and workflow UX
- The File menu now has a `Recent Files` submenu with the 10 latest projects.
- Open, Save, and Save As remember a better starting folder.
- Metadata now includes `Low Friction`.

## Parser and test support
- The TOON parser path was hardened earlier so the app can cope with TOON blocks that are not wrapped exactly as expected.
- A CLI test hook was added earlier for total conversion TOON parsing.

## Book logging
- A new Book chapter and matching compact note were added for the title-renaming work.
- The Book index was regenerated.

## Relevant file list
- `src/LyricsEditor/MainWindow.cpp`
- `src/LyricsEditor/TotalConversionDialog.cpp`
- `src/LyricsEditor/SongModel.h`
- `src/LyricsEditor/DockViews.cpp`
- `src/LyricsEditor/MenuSetup.cpp`
- `Book/028 - Requiring New Song Titles in Total Conversion.md`
- `Book/Requiring New Song Titles in Total Conversion.md`
