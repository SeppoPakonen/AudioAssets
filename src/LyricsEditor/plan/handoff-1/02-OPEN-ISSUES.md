# Open Issues

## 1. Build verification was incomplete
The last build reached link time, but the executable could not be replaced because `bin\LyricsEditor.exe` was still running.

Why this matters:
- the code changes were compiled
- the final binary was not rewritten
- the next session should verify the link step after closing the running app

## 2. Total conversion schema assumptions
The code now expects a `title` field to be present in alternative outputs if the model supplies one.

Open question:
- should the compare workflow require a title for every alternative, or only use it when present?

Current behavior:
- if an alternative title is present, it is displayed and can be applied to the resulting song
- if not present, the old title remains

## 3. Clipboard extraction behavior
The clipboard parser now uses the last closing fence for fenced TOON and JSON.

Open question:
- do we also want the same last-fence logic in the standalone `--test-total-conversion-toon` CLI path?

## 4. Validation coverage
There is no dedicated automated test suite for the total conversion clipboard path yet.

Useful next step:
- add a small CLI-driven regression test that feeds the sample TOON text used in the discussion and confirms that parsing returns alternatives and titles correctly

## 5. Existing unrelated repo changes
The worktree contains unrelated pending changes outside the LyricsEditor area.

Rule:
- do not touch them as part of this handoff unless the user explicitly asks
