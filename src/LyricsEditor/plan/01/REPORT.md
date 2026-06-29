# DockingTemplate2 Core logging side task report

Status: complete

This side task introduced a tiny headless logging helper in `uppsrc/Core` and
switched the DockingTemplate2/AppRegistry path to use it.

## Files changed

- `uppsrc/Core/CoreLog.h`
- `uppsrc/Core/CoreLog.cpp`
- `uppsrc/Core/AppRegistry.h`
- `uppsrc/Core/AppRegistry.cpp`
- `uppsrc/Core/Core.h`
- `uppsrc/Core/Core.upp`
- `reference/DockingTemplate2/MainWindow.h`

## Where the abstraction was placed

- The new helper lives in `uppsrc/Core/CoreLog.h` and `uppsrc/Core/CoreLog.cpp`.
- It is Core-only and does not depend on `CtrlLib`, `Docking`, or other GUI code.
- It captures formatted lines in memory and can forward structured records to
  `AppLog`.

## What was migrated

- `AppRegistry` stopped building its own prefixed string vector manually.
- `AppRegistry::LogMsg()` now routes through `CoreLog`.
- DockingTemplate2 now uses the same helper entry point for its `AppLog`-based
  component logging.

## GUI dependency check

- No GUI dependency was added to the new helper.
- `AppLog` remains the structured sink, which is already part of Core.
- DockingTemplate2 kept its existing debug tab and `AppLog` capture behavior.

## Build commands

```text
bin\build.exe -m 4 -j12 DockingTemplate2
bin\build.exe -m 4 -j12 pkg
git diff --check -- uppsrc/Core reference/DockingTemplate2
```

## Command results

- `bin\build.exe -m 4 -j12 DockingTemplate2` succeeded after the helper overload
  was added for `AppLog`.
- `bin\build.exe -m 4 -j12 pkg` succeeded.
- `git diff --check -- uppsrc/Core reference/DockingTemplate2` passed.

## Remaining limitations

- The helper is intentionally minimal and does not add categories, async delivery,
  rotation, or structured logging output.
- DockingTemplate2 still uses `AppLog` directly for its structured UI log stream;
  the new helper only centralizes formatting and forwarding.

