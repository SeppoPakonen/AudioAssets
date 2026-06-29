# Task: Define Data Model and JSON Serialization

## Goal
Implement the data model for the song project, including metadata, individual lyrics lines, evaluations, rhyme groups, and AI feedback. Write U++ serialization code to load/save this model from/to JSON using U++ Core `Jsonize` capability. Set up the file loading/saving flow and AppRegistry persistence to remember the last open file.

## Step-by-Step Plan
1. Create `src/LyricsEditor/plan/02-datamodel/REPORT.md`.
2. Define the `SongModel` struct in `src/LyricsEditor/SongModel.h` representing the entire document:
   - Metadata fields: artist, author, completion-year, composition-year, lyrics-year, genre, suno-style, gender, singer-count, language, dialect, artist-style, artist-image.
   - Vector of `LyricsLine` structures, which contain:
     - text (String)
     - section/part (String)
     - attributes (String)
     - frozen (bool)
     - magic_score (int)
     - singability, punchiness, satisfaction, rhyme_quality, correction_need (int)
     - correction_need_alliteration, correction_need_internal, correction_need_end (int)
     - rhyme_group_alliteration, rhyme_group_internal, rhyme_group_end (String)
   - `AiReview` struct with review text, overall magic score, and rule scores.
3. Write the `Jsonize` functions for these structs.
4. Implement the undo/redo directory tracking logic: when a JSON file is loaded, calculate the undo directory based on the file path and song title.
5. Setup the AppRegistry system in `MainWindow` to store the paths of the last open project file and rules file.
6. Verify compilation.
