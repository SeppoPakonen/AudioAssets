# Revised Song Review and Improvement Task Series

This revised task series replaces the earlier shallow review pipeline.

The main change:

> Deep criticism comes first. Scores come late. Rewrites must answer the criticism.

## Files

1. `task_1_deep_review_latest_folder.txt`
   - Deep critical review of the latest numbered folder.
   - Creates `<number>-review.txt` and `review.json`.
   - Requires long line-aware critique before scoring.

2. `task_2_generate_rewrite_candidates.txt`
   - Creates two full rewrite candidates per song.
   - Writes `<number>-rewrite-options.md` inside Folder A.
   - Does not create the next folder.

3. `task_3_create_next_improved_folder.txt`
   - Creates Folder B.
   - Writes final improved title/style/text/notes files.
   - Uses the best rewrite option or a justified hybrid.

4. `task_4_deep_review_new_folder.txt`
   - Reviews the newly improved latest folder.
   - Checks whether the rewrite actually improved the song.

5. `task_5_compare_two_latest_reviewed_folders.txt`
   - Compares two reviewed folders.
   - Creates `comparison-to-previous.md`.

## Recommended Loop

1. Run Task 1.
2. Run Task 2.
3. Run Task 3.
4. Run Task 4.
5. Run Task 5 if useful.
6. Repeat from Task 2 or Task 3 only for songs that still need work.

## Key Philosophy

Do not optimize songs into blandness.

The goal is:

- more critical awareness
- better hooks
- better English
- stronger radio usability
- lower cringe risk
- stronger internal rhymes and wordplay where useful
- more intentional style prompts
- higher listener scores

The process should resemble serious creative development, not a spreadsheet pretending to have ears.
