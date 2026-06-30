# Restoring Bootstrap and Source-Root Expansion

I chased a `LyricsEditor` build failure that first looked like an `INCLUDE`-path problem in `MSVS26x64.bm`, but the actual regression was in the build wrapper. The `stdsrc/build/bootstrap.ps1` script had been flattened into a single line, so PowerShell could no longer parse it. I restored the script to a normal multi-line form, rebuilt `build.exe`, and then traced the remaining package lookup behavior in `stdsrc/build/main.cpp`.

The director’s `--source-roots` change was the second issue: it had been expanded too aggressively and was feeding `umk` roots that broke package discovery or shadowed headers. I tightened that expansion so the wrapper keeps the normal repo roots, skips redundant roots already covered by `ai-upp`, and only adds the workspace tree needed for the external project. After that, `LyricsEditor` compiled and linked cleanly once I stopped the running executable that was holding `bin/LyricsEditor.exe` open.

The practical result is that `build.exe` can again bootstrap `umk` from Windows PowerShell, and the AudioAssets `LyricsEditor` package builds with `--source-roots ".;../ai-upp"` without falling back into the old `string.h` confusion.
