#!/usr/bin/env python3
"""Collect album notes without modifying source score files."""

from __future__ import annotations

import argparse
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path


REVIEW_WORDS = re.compile(
    r"\b(?:fuck|shit|assault|suicide|private|confidential|password|phone|email)\b|https?://|@",
    re.IGNORECASE,
)


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._ -]+", "_", value).strip(" .")


def album_number(path: Path) -> str | None:
    match = re.match(r"(\d{2})\s", path.name)
    return match.group(1) if match else None


def musicxml_notes(path: Path) -> list[str]:
    root = ET.parse(path).getroot()
    notes = []
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag not in {"words", "rehearsal", "credit-words", "comment", "miscellaneous-field"}:
            continue
        if tag == "miscellaneous-field" and element.attrib.get("name") != "comments":
            continue
        text = " ".join("".join(element.itertext()).split())
        if text and text not in notes:
            notes.append(text)
    return notes


def write_note(path: Path, source: Path, comments: list[str], review: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# {path.stem}", "", f"Source: `{source}`", ""]
    if comments:
        lines += ["## Notes", ""] + [f"- {item}" for item in comments] + [""]
    else:
        lines += ["No comments found.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    review.extend(f"- `{path}`: {item}" for item in comments if REVIEW_WORDS.search(item))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio-assets", type=Path, default=Path("/home/sblo/AudioAssets"))
    parser.add_argument("--musicxml", type=Path, default=Path("/home/sblo/tmp/musicxml"))
    parser.add_argument("--release", type=Path, default=Path("/musiikki/Musiikki/archive_org/Steve Chill - All Demos 2026-09"))
    parser.add_argument("--archive", type=Path, default=Path("/musiikki/Musiikki/archive_org"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    notes_root = args.release / ".notes"
    review: list[str] = []
    if not args.apply:
        print("Dry run only; use --apply to write .notes.")
        return 0
    for album in sorted((args.audio_assets / "escsrc").iterdir()):
        number = album_number(album)
        if not number or album.name.lower().endswith(" trash") or album.name.startswith("."):
            continue
        target = notes_root / number
        target.mkdir(parents=True, exist_ok=True)
        if int(number) <= 3:
            source_album = args.archive / next((p.name for p in args.archive.glob(f"Steve Chill - {number} -*")), "")
            readme = source_album / "README.txt"
            if readme.exists():
                shutil.copyfile(readme, target / "release.md")
            original = target / "orig"
            for source in (source_album / "Lyrics.txt", source_album / "LYRICS.txt", source_album / "Original Finnish lyrics.txt"):
                if source.exists():
                    original.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, original / source.name)
            continue
        for tg in sorted(album.glob("*.tg")):
            musicxml = args.musicxml / f"{tg.stem}.musicxml"
            if not musicxml.exists():
                continue
            comments = musicxml_notes(musicxml)
            write_note(target / f"{safe_name(tg.stem)}.md", musicxml, comments, review)
    review_path = notes_root / "unpublishable-review.md"
    review_path.parent.mkdir(parents=True, exist_ok=True)
    review_path.write_text("# Manual Review\n\n" + ("\n".join(sorted(set(review))) if review else "No automatic review flags.\n"), encoding="utf-8")
    print(f"Notes written to {notes_root}")
    print(f"Review items: {len(set(review))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
