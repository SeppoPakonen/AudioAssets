# Handoff 1 AGENTS

This folder is a continuation bundle for `src/LyricsEditor`.

Purpose:
- Preserve the current state of the LyricsEditor work so another chat can continue without rebuilding context from scratch.
- Record what is already implemented, what was intentionally changed, and what still needs verification.

Rules for follow-up work:
- Treat the existing LyricsEditor code as the source of truth.
- Do not revert unrelated work in the repository.
- Prefer small, targeted edits in `src/LyricsEditor`.
- When resuming, start from `00-HANDOFF.md` and `01-STATUS.md`.
- If you change code again, update this handoff folder so the new state stays documented.

Important current context:
- Total conversion now requires a new song title in the prompt and schema.
- `ConversionAlternative` gained a `title` field.
- Clipboard extraction for fenced TOON/JSON blocks now uses the last closing fence.
- Build verification was blocked by a running `LyricsEditor.exe` locking the output file.
