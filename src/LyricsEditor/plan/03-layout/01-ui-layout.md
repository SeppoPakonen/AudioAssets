# Task: UI Layout and AppRegistry Persistence

## Goal
Implement the user interface skeleton based on `DockingTemplate2`. Configure the main layout with two main tabs ("Lyrics Editor" and "Rules") and the three required dock windows ("Metadata Editor", "Line Evaluator", "AI Review"). Setup the AppRegistry to persist application settings (last open files, docking layout).

## Step-by-Step Plan
1. Create `src/LyricsEditor/plan/03-layout/REPORT.md`.
2. Clean and modify `MainWindow.h`:
   - Declare model variables `SongModel song_` and `RuleSet rules_`.
   - Track `String current_project_path_` and `String current_rules_path_`.
   - Declare the UI components: `TabCtrl main_tabs_`, `ArrayCtrl lyrics_grid_`, `ArrayCtrl rules_grid_`.
   - Declare the three DockableCtrls: `MetadataDock metadata_dock_`, `LineEvalDock line_eval_dock_`, `AiReviewDock ai_review_dock_`.
   - Wire close/load/save methods.
3. Clean and modify `MainWindow.cpp`:
   - Set app ID to `LyricsEditor` in `InitRegistry`.
   - Setup `main_tabs_` to have "Lyrics Editor" and "Rules" tabs.
   - Setup basic columns in `lyrics_grid_` and `rules_grid_`.
   - Setup three dock panels with appropriate size hints and positions.
   - Implement `LoadProject(String path)` and `SaveProject(String path)` using U++ JSON `LoadFromJsonFile` and `StoreAsJsonFile`.
   - Save/Restore last opened files in `LoadAppState` and `SaveAppState` using `registry_.Get("project_file")` and `registry_.Set("project_file")`.
4. Create the custom dock controls inside `DockViews.h` and `DockViews.cpp`.
5. Verify compile.
