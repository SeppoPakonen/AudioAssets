# Task: Bootstrap LyricsEditor Project and Build Tooling

## Goal
Establish the `LyricsEditor` directory inside `src/`, copy/symlink the custom `build.exe` compiler from `../ai-upp/bin/build.exe` to a local `bin/` directory, create a `.gitignore` to ignore the compiler binary, set up the U++ package metadata (`LyricsEditor.upp`), write a minimal U++ "Hello World" GUI application, and verify compilation using the build command.

## Step-by-Step Plan
1. Create `bin/` directory in the repository root.
2. Copy `C:\Users\sblo\Dev\ai-upp\bin\build.exe` to the local `bin/` directory.
3. Update `.gitignore` at the repository root to ignore `bin/build.exe`.
4. Create the `src/LyricsEditor` package folder.
5. Create `src/LyricsEditor/LyricsEditor.upp` to define the package name and its source file list.
6. Create `src/LyricsEditor/main.cpp` containing a minimal U++ GUI main application using `CtrlLib`.
7. Configure `LyricsEditor` assembly or build environment so `build.exe` can compile it.
8. Verify compilation with the command: `bin/build.exe -m MSVS26x64 -M 0 -j12 LyricsEditor`.
9. Add the compiled binary to the `.gitignore` or check where it outputs.
