#!/usr/bin/env python3
"""Build a portable Steve Chill demo release from WAV playlist recordings.

Produces an album-organized release tree:

    <release>/
    ├── index.html                 # story foreword + album links
    ├── albums/<Album>.html        # tracks (audio + lyrics), originals, TuxGuitar
    ├── audio/<Album>/NN - Steve Chill - <title>.mp3
    ├── lyrics/<Album>/<title>.md
    ├── originals/<Album>/...      # oldest source files (evidence)
    ├── tuxguitar/<Album>/...      # newest 100% hand-made TuxGuitar scores
    └── metadata/tracks.json
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote


KNOWN_EXTS = (".mp3", ".wav", ".flac", ".mid", ".midi", ".gp3", ".gp4", ".gp5", ".tg")
AUDIO_EXTS = (".mp3", ".wav", ".flac", ".ogg")


def is_excluded_track(track: dict) -> bool:
    return track.get("title", "").lower().startswith("vakiotallennus")


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower().replace("’", "'"))


def safe_name(value: str) -> str:
    value = value.replace("’", "'")
    return re.sub(r"[^A-Za-z0-9._ -]+", "_", value).strip(" .")


def wav_key(path: Path) -> tuple[int, int]:
    match = re.match(r"SC(\d+)v(\d+)\.wav$", path.name, re.I)
    if not match:
        raise ValueError(f"Unsupported WAV name: {path.name}")
    return int(match.group(1)), int(match.group(2))


def playlist_files(music: Path, album: int, version: int) -> list[Path]:
    result = []
    for path in music.glob("playlist_Steve_Chill_*.json"):
        text = path.name.lower()
        number = re.search(r"steve_chill_-?_(\d+)(?:_|-)", text)
        if not number or int(number.group(1)) != album:
            continue
        if (version > 1 and re.search(rf"[_-]v{version}(?:_|-)", text)) or (version == 1 and "_v" not in text):
            result.append(path)
    return sorted(result)


def load_playlist(music: Path, album: int, version: int) -> tuple[Path, dict, bool]:
    candidates = playlist_files(music, album, version)
    exact = bool(candidates)
    if not candidates:
        all_album = sorted(music.glob("playlist_Steve_Chill_*.json"))
        candidates = [path for path in all_album if re.search(rf"steve_chill_-?_{album}(?:_|-)", path.name.lower())]
        if len(candidates) == 1:
            print(f"  WARNING: SC{album:02d}v{version} uses only available playlist {candidates[0].name}")
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one playlist for SC{album:02d}v{version}: {candidates}")
    path = candidates[0]
    data = json.loads(path.read_text(encoding="utf-8"))
    tracks = data.get("tracks") or data.get("visited_tracks", [])
    if not tracks:
        raise RuntimeError(f"Playlist has no tracks: {path}")
    # Enrich track entries with the long per-song style/lyrics from visited_tracks.
    visited_by_url = {item.get("url"): item for item in (data.get("visited_tracks") or [])}
    merged = []
    for track in tracks:
        track = dict(track)
        visited = visited_by_url.get(track.get("url"), {})
        if len(visited.get("genre", "")) > len(track.get("genre", "")):
            track["genre"] = visited["genre"]
        if not track.get("lyrics") and visited.get("lyrics"):
            track["lyrics"] = visited["lyrics"]
        merged.append(track)
    return path, {**data, "tracks": merged}, exact


def silence_segments(wav: Path, noise: str, silence: float) -> list[tuple[float, float]]:
    command = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af",
               f"silencedetect=noise={noise}:d={silence}", "-f", "null", "-"]
    process = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
    output = process.stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", output)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", output)]
    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(wav)], text=True))
    boundaries = [(0.0, starts[0] if starts else duration)]
    for index, end in enumerate(ends):
        start = starts[index + 1] if index + 1 < len(starts) else duration
        if start - end > 0.001:
            boundaries.append((end, start))
    if starts and starts[-1] < duration and len(ends) < len(starts):
        boundaries.append((ends[-1] if ends else starts[-1], duration))
    return [(round(start, 3), round(end, 3)) for start, end in boundaries if end - start > 0.001]


def track_seconds(track: dict) -> float | None:
    match = re.match(r"^(\d+):(\d{2})$", (track.get("duration") or "").strip())
    if not match:
        return None
    seconds = float(int(match.group(1)) * 60 + int(match.group(2)))
    return seconds if seconds > 0 else None  # Suno shows 0:00 for broken tracks


SHORT_SEGMENT = 30.0


def align_segments(segments: list[tuple[float, float]], tracks: list[dict]) -> list[tuple]:
    """Align audio segments to playlist tracks by duration (in order).

    Returns a list of entries in wav order:
      ("track", segment, track_dict, alt_take)
      ("dropped", segment, None, None)      # short noise at the very start
      ("unmatched_segment", segment, None, None)
      ("unmatched_track", None, track_dict, None)
    Segments shorter than SHORT_SEGMENT after a matched segment become an
    "alt take" of that track (the song was split by an internal quiet part).
    """
    # Pair long segments to tracks with a global alignment (max matches,
    # tolerance 4% of the track duration, min 4 seconds).
    long_idx = [i for i, (s, e) in enumerate(segments) if e - s >= SHORT_SEGMENT]
    segs = [(i, segments[i]) for i in long_idx]
    n, m = len(segs), len(tracks)
    dur = [track_seconds(t) for t in tracks]

    def match(si: int, ti: int) -> bool:
        if dur[ti] is None:
            return False
        length = segs[si][1][1] - segs[si][1][0]
        return abs(length - dur[ti]) <= max(4.0, dur[ti] * 0.04)

    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best = dp[i + 1][j + 1] + 1 if match(i, j) else -10 ** 9
            dp[i][j] = max(best, dp[i + 1][j], dp[i][j + 1])
    pairs = []
    i = j = 0
    while i < n and j < m:
        if match(i, j) and dp[i][j] == dp[i + 1][j + 1] + 1:
            pairs.append((segs[i][0], j))
            i += 1
            j += 1
        elif dp[i][j] == dp[i + 1][j]:
            pairs.append((segs[i][0], None))
            i += 1
        else:
            pairs.append((None, j))
            j += 1
    while i < n:
        pairs.append((segs[i][0], None))
        i += 1
    while j < m:
        pairs.append((None, j))
        j += 1

    # Merge the alignment with the short segments, preserving wav order.
    pair_by_seg = {si: ti for si, ti in pairs if si is not None}
    unmatched_tracks = [ti for si, ti in pairs if si is None]
    result = []
    matched_any = False
    for si in range(len(segments)):
        if si in pair_by_seg:
            ti = pair_by_seg[si]
            if ti is None:
                result.append(("unmatched_segment", segments[si], None, None))
            else:
                result.append(("track", segments[si], tracks[ti], False))
                matched_any = True
        else:  # short segment
            if not matched_any:
                result.append(("dropped", segments[si], None, None))
            else:
                prev_track = next(e[2] for e in reversed(result) if e[0] == "track")
                result.append(("track", segments[si], prev_track, True))
    # Post-pair tracks without a usable duration (Suno shows 0:00) when exactly
    # one unmatched long segment sits at their ordinal position.
    unmatched_segments = [e for e in result if e[0] == "unmatched_segment"]
    for ti in unmatched_tracks:
        track = tracks[ti]
        prev_seg = max((si for si in pair_by_seg if pair_by_seg[si] is not None and pair_by_seg[si] < ti),
                       default=None)
        next_seg = min((si for si in pair_by_seg if pair_by_seg[si] is not None and pair_by_seg[si] > ti),
                       default=None)
        candidates = [e for e in unmatched_segments
                      if (prev_seg is None or segments.index(e[1]) > prev_seg)
                      and (next_seg is None or segments.index(e[1]) < next_seg)]
        if len(candidates) == 1:
            entry = candidates[0]
            result[result.index(entry)] = ("track", entry[1], track, False)
            unmatched_segments.remove(entry)
            continue
        result.append(("unmatched_track", None, track, None))
    return result


def index_align(segments: list[tuple[float, float]], tracks: list[dict]) -> list[tuple]:
    """Fallback pairing by order for playlists without reliable durations."""
    result = []
    matched_any = False
    ti = 0
    for segment in segments:
        if segment[1] - segment[0] < SHORT_SEGMENT:
            if not matched_any:
                result.append(("dropped", segment, None, None))
            else:
                prev_track = next(e[2] for e in reversed(result) if e[0] == "track")
                result.append(("track", segment, prev_track, True))
            continue
        if ti < len(tracks):
            result.append(("track", segment, tracks[ti], False))
            matched_any = True
            ti += 1
        else:
            result.append(("unmatched_segment", segment, None, None))
    for track in tracks[ti:]:
        result.append(("unmatched_track", None, track, None))
    return result


def read_song_docs(audio_assets: Path) -> dict[str, Path]:
    result = {}
    for path in audio_assets.glob("escsrc/*/Suno - *.md"):
        title = path.name[7:-3].strip()
        result.setdefault(norm(title), path)
    return result


def lyrics_from_md(path: Path | None) -> str:
    if not path:
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"(?ms)^## Lyrics(?: \d+)?\s*\n\s*```\n(.*?)\n```", text)
    lyric = match.group(1).strip() if match else ""
    return "" if lyric == "[No lyrics found]" else lyric


def album_dirs(audio_assets: Path) -> dict[str, Path]:
    result = {}
    for path in (audio_assets / "escsrc").iterdir():
        if path.is_dir() and re.match(r"^\d{2}\s", path.name) \
                and not path.name.lower().endswith(" trash") and not path.name.startswith("."):
            result[path.name[:2]] = path
    return result


# ---------------------------------------------------------------------------
# originals-story.txt parsing
# ---------------------------------------------------------------------------

SECTION_RE = re.compile(r"^#{1,2}\s+(\d+)(?:\s+(.*))?\s*$")


def parse_story(path: Path) -> tuple[str, dict]:
    """Parse originals-story.txt into (foreword, sections).

    sections: album number -> {"name": str, "intro": [paragraphs],
                               "entries": [(filenames, story_text)]}
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    foreword: list[str] = []
    sections: dict[str, dict] = {}
    current: dict | None = None
    pending_files: list[str] = []
    pending_story: list[str] = []

    def flush_entry() -> None:
        nonlocal pending_files, pending_story
        story = "\n".join(pending_story).strip("\n")
        if pending_files:
            current["entries"].append((pending_files, story.strip()))
        elif current is not None and story.strip():
            current["intro"].append(story.strip())
        pending_files, pending_story = [], []

    for line in lines:
        section = SECTION_RE.match(line)
        if section:
            flush_entry()
            current = sections.setdefault(
                section.group(1),
                {"name": (section.group(2) or "").strip(), "intro": [], "entries": []})
            continue
        if current is None:
            if not line.startswith("#"):
                foreword.append(line)
            continue
        stripped = line.strip()
        if stripped.startswith('"') and stripped.endswith('"') and len(stripped) > 2:
            if pending_files and any(x.strip() for x in pending_story):
                flush_entry()
            pending_files.append(stripped.strip('"'))
            continue
        pending_story.append(line)
    flush_entry()
    return "\n".join(foreword).strip("\n"), sections


def resolve_original(originals_root: Path, name: str) -> Path | None:
    direct = originals_root / name
    if direct.is_file():
        return direct
    for ext in KNOWN_EXTS:
        candidate = originals_root / (name + ext)
        if candidate.is_file():
            return candidate
    stem = name
    for ext in KNOWN_EXTS:
        if stem.lower().endswith(ext):
            stem = stem[:-len(ext)]
            break
    wanted = norm(stem)
    files = [p for p in originals_root.rglob("*") if p.is_file() and norm(p.stem) == wanted]
    if not files:
        return None
    # Prefer the exact extension from the story, then any order.
    for path in files:
        if path.name.lower() == name.lower():
            return path
    for path in files:
        if path.suffix.lower() == Path(name).suffix.lower():
            return path
    return files[0]


# ---------------------------------------------------------------------------
# Playlists (m3u / pls / xspf)
# ---------------------------------------------------------------------------

FINNISH_WORDS = set("""
ja mutta minä sinä hän me te he on ovat ei en kun jos tai että niin nyt se yksi vain myös jo vielä vaan
kyllä missä miksi miten joka tämä tuo nuo ilman kanssa vastaan kaikki jotain koska sitten kunnes minulla
sinulla minut sinut minua sinua minun sinun meidän teidän heidän ole olet olen olemme olette olevat oli
ovatko ei ole ei ollut nyt vain täällä siellä tänne sinne takaisin ylös alas pois päälle alle edessä
""".split())

ENGLISH_WORDS = set("""
the and you i me we they he she it is are was were be been have has had do does did not no yes if but or
so of to in on at for with from by as that this these those what when where who why how all any some my
your his her our their love night day time baby heart way down up out over under again more now here there
""".split())


def classify_lyrics(text: str) -> str:
    """Return "instrumental", "finnish" or "english" based on the lyrics text."""
    body = re.sub(r"\[[^\]]*\]", " ", text or "")
    body = re.sub(r"\s+", " ", body).strip()
    if not body or body.lower() == "no lyrics found":
        return "instrumental"
    words = re.findall(r"[a-zA-ZåäöÅÄÖ']+", body.lower())
    finnish = sum(1 for w in words if w in FINNISH_WORDS) + 2 * sum(1 for c in body.lower() if c in "äöå")
    english = sum(1 for w in words if w in ENGLISH_WORDS)
    return "finnish" if finnish > english else "english"


def playlist_groups(tracks: list[dict]) -> dict[str, list[dict]]:
    groups = {"all": tracks, "english": [], "finnish": [], "instrumental": []}
    for track in tracks:
        language = classify_lyrics(track.get("lyrics_text", ""))
        groups[language].append(track)
    return groups


def write_playlists(output: Path, groups: dict[str, list[dict]]) -> None:
    for name, items in groups.items():
        m3u = ["#EXTM3U"]
        pls = ["[playlist]"]
        xspf_tracks = []
        for index, track in enumerate(items, 1):
            rel = track["audio"]
            title = f'{track["number"]:02d} - Steve Chill - {track["title"]} ({track["album"]})'
            seconds = int(round(track.get("duration", 0)))
            m3u.append(f"#EXTINF:{seconds},{title}\n{rel}")
            pls.append(f"File{index}={rel}\nTitle{index}={title}\nLength{index}={seconds}")
            xspf_tracks.append(
                "<track><location>" + html.escape(quote(rel, safe="/"), quote=False) + "</location>"
                "<title>" + html.escape(title, quote=False) + "</title>"
                f"<duration>{seconds * 1000}</duration></track>")
        pls.append(f"NumberOfEntries={len(items)}\nVersion=2")
        xspf = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<playlist version="1" xmlns="http://xspf.org/ns/0/">\n<trackList>\n'
                + "\n".join(xspf_tracks) + "\n</trackList>\n</playlist>\n")
        for ext, content in (("m3u", "\n".join(m3u) + "\n"), ("pls", "\n".join(pls) + "\n"), ("xspf", xspf)):
            # Remove the previous naming scheme and write the current one.
            (output / f"{name}.{ext}").unlink(missing_ok=True)
            (output / f"playlist - {name}.{ext}").write_text(content, encoding="utf-8")


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

STYLE = """<style>
body{font-family:sans-serif;max-width:60em;margin:1em auto;padding:0 1em;line-height:1.45}
h1{border-bottom:2px solid #444}article{border-bottom:1px solid #ccc;padding:.7em 0}
audio{width:100%;margin:.4em 0}pre{white-space:pre-wrap;background:#f6f6f6;padding:.8em}
ol.albums li{margin:.3em 0}.story p{margin:.6em 0}.meta{color:#666;font-size:.9em}
</style>
<script>
for (const player of document.querySelectorAll('audio')) {
  player.addEventListener('play', () => {
    for (const other of document.querySelectorAll('audio')) {
      if (other !== player) other.pause();
    }
  });
}
</script>"""


def paragraphs(text: str) -> str:
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
    return "\n".join(f"<p>{html.escape(b).replace(chr(10), '<br>')}</p>" for b in blocks)


def md_inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)\*([^*]+)\*(?!\w)", r"<em>\1</em>", text)
    text = re.sub(r"(?<!href=&quot;)((?:https?://)[^\s<]+)", r'<a href="\1">\1</a>', text)
    return text


def markdown_to_html(text: str) -> str:
    """Small Markdown subset: headings, section titles, bold/italic, links, lists, paragraphs.

    A short line ending with ":" that is followed by bullets is rendered as a
    section title (h3), so "Story:", "License:", "Contact:" become real tags.
    """
    lines = text.splitlines()
    out, para, in_list = [], [], False

    def flush_para():
        if para:
            out.append("<p>" + "<br>".join(md_inline(x) for x in para) + "</p>")
            para.clear()

    def close_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    for index, line in enumerate(lines):
        stripped = line.strip()
        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        item = re.match(r"^[-*]\s+(.*)$", stripped)
        rest = "\n".join(lines[index + 1:]).lstrip()
        label = stripped.rstrip(":").strip()
        is_section_title = (stripped.endswith(":")
                            and len(label.split()) <= 2 and "," not in label
                            and not heading and not item)
        if heading:
            flush_para()
            close_list()
            level = min(len(heading.group(1)) + 1, 6)
            out.append(f"<h{level}>{md_inline(heading.group(2))}</h{level}>")
        elif is_section_title:
            flush_para()
            close_list()
            out.append(f"<h3>{md_inline(stripped.rstrip(':'))}</h3>")
        elif item:
            flush_para()
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{md_inline(item.group(1))}</li>")
        elif not stripped:
            flush_para()
            close_list()
        else:
            close_list()
            para.append(line.rstrip())
    flush_para()
    close_list()
    return "\n".join(out)


def album_nav(albums_sorted: list[str], current: str, prefix: str = "") -> str:
    index = albums_sorted.index(current)
    prev = albums_sorted[index - 1] if index > 0 else None
    nxt = albums_sorted[index + 1] if index + 1 < len(albums_sorted) else None
    links = [f'<a href="{prefix}index.html">All Albums</a>']
    if prev:
        links.append(f'<a href="{html.escape(prev)}.html">Previous album</a>')
    if nxt:
        links.append(f'<a href="{html.escape(nxt)}.html">Next album</a>')
    return '<nav><p>' + " · ".join(links) + "</p></nav>"


def make_album_page(album_name: str, tracks: list[dict], story_section: dict | None,
                    originals: list[tuple[Path, str]], tg_files: list[Path],
                    nav_html: str = "", midi_files: list[Path] | None = None) -> str:
    out = ["<!doctype html>", '<html lang="en"><meta charset="utf-8">',
           f"<title>Steve Chill - {html.escape(album_name)}</title>", STYLE,
           nav_html,
           f"<h1>{html.escape(album_name)}</h1>"]
    if story_section and story_section["intro"]:
        out.append('<section class="story"><h2>Story</h2>' +
                   "\n".join(paragraphs(p) for p in story_section["intro"]) + "</section>")
    out.append("<h2>Tracks</h2>")
    for track in tracks:
        title = html.escape(track["title"])
        lyrics_text = track.get("lyrics_text", "")
        meta_lines = [f"Playlist: {track.get('playlist', '')}", f"Suno: {track.get('url', '')}"]
        out.append(
            f'<article><h3>{track["number"]:02d} — {title}</h3>'
            f'<audio controls preload="none" src="../{html.escape(track["audio"])}"></audio>'
            f'<details><summary>Lyrics and metadata</summary>'
            f'<p class="meta">Style: {html.escape(track.get("style", ""))}</p>'
            f'<p class="meta">{html.escape(" | ".join(meta_lines))}</p>'
            f'<p class="meta">Lyrics file: <a href="../{html.escape(track["lyrics"])}">'
            f'{html.escape(track["lyrics"].split("/")[-1])}</a></p>'
            f'<pre>{html.escape(lyrics_text) if lyrics_text else "[No lyrics found]"}</pre></details></article>')
    if originals:
        out.append(f'<p><a href="{html.escape(album_name)} - Original files.html">'
                   f'Some original files as evidence</a></p>')
    if tg_files:
        out.append("<h2>TuxGuitar scores (latest hand-written notation)</h2><ul>")
        for path in tg_files:
            rel = f"../tuxguitar/{album_name}/{path.name}"
            out.append(f'<li><a href="{html.escape(rel)}">{html.escape(path.name)}</a></li>')
        out.append("</ul>")
    if midi_files:
        out.append("<h2>MIDI exports</h2><ul>")
        for path in midi_files:
            rel = f"../midi/{album_name}/{path.name}"
            out.append(f'<li><a href="{html.escape(rel)}">{html.escape(path.name)}</a></li>')
        out.append("</ul>")
    out.append(nav_html)
    out.append("</html>")
    return "\n".join(out) + "\n"


def make_originals_page(album_name: str, originals: list[tuple[Path, str]], nav_html: str) -> str:
    out = ["<!doctype html>", '<html lang="en"><meta charset="utf-8">',
           f"<title>Steve Chill - {html.escape(album_name)} - Original files</title>", STYLE,
           nav_html,
           f"<h1>{html.escape(album_name)}</h1>",
           "<h2>Some original files as evidence</h2>",
           "<p>These are some of the original files related to this album. "
           "It is not a complete collection of every original file.</p>"]
    for path, story in originals:
        rel = f"../originals/{album_name}/{path.name}"
        escaped = html.escape(path.name)
        if path.suffix.lower() in AUDIO_EXTS:
            out.append(f'<article><h3>{escaped}</h3><audio controls preload="none" src="{html.escape(rel)}"></audio>')
        else:
            out.append(f'<article><h3><a href="{html.escape(rel)}">{escaped}</a></h3>')
        if story:
            out.append(paragraphs(story))
        out.append("</article>")
    out.append(nav_html)
    out.append("</html>")
    return "\n".join(out) + "\n"


def make_foreword_page(foreword_html: str, has_face: bool, nav_html: str = "") -> str:
    out = ["<!doctype html>", '<html lang="en"><meta charset="utf-8">',
           "<title>Steve Chill — Foreword</title>", STYLE, nav_html,
           "<h1>Steve Chill — All Demos 2026-09 — Foreword</h1>"]
    if has_face:
        out.append('<img src="face.jpg" alt="Steve Chill" style="float:right;max-width:160px;border-radius:4px;margin:0 0 1em 1em">')
    if foreword_html:
        out.append('<section class="story">' + foreword_html + "</section>")
    out.append(nav_html)
    out.append("</html>")
    return "\n".join(out) + "\n"


def make_index(albums: list[dict], unsorted: list[Path],
               playlist_groups: dict[str, int], has_qa: bool,
               has_foreword: bool) -> str:
    out = ["<!doctype html>", '<html lang="en"><meta charset="utf-8">',
           "<title>Steve Chill - All Demos 2026-09</title>", STYLE,
           "<h1>Steve Chill — All Demos 2026-09</h1>"]
    if has_foreword:
        out.append('<p><a href="foreword.html">Foreword</a></p>')
    if has_qa:
        out.append('<p><a href="qa.html">Questions &amp; Answers</a></p>')
    out.append("<h2>Playlists</h2><ul>")
    for name, count in playlist_groups.items():
        out.append(f'<li>{name} <span class="meta">({count} tracks)</span>: '
                   f'<a href="playlist - {name}.m3u">m3u</a> · <a href="playlist - {name}.pls">pls</a> · '
                   f'<a href="playlist - {name}.xspf">xspf</a></li>')
    out.append("</ul>")
    out.append("<h2>Albums</h2><ol class=\"albums\">")
    for album in albums:
        display = re.sub(r"^\d{2}\s+", "", album["name"])
        out.append(f'<li><a href="albums/{html.escape(album["page"])}">{html.escape(display)}</a> '
                   f'<span class="meta">({album["tracks"]} tracks)</span></li>')
    out.append("</ol>")
    if unsorted:
        out.append("<h2>Unsorted original files</h2><ul>")
        for path in unsorted:
            out.append(f'<li><a href="originals/{html.escape(path.name)}">{html.escape(path.name)}</a></li>')
        out.append("</ul>")
    out.append("</html>")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--music", type=Path, default=Path("/home/sblo/Musiikki"))
    parser.add_argument("--audio-assets", type=Path, default=Path("/home/sblo/AudioAssets"))
    parser.add_argument("--output", type=Path, default=Path("/musiikki/Musiikki/archive_org/Steve Chill - All Demos 2026-09"))
    parser.add_argument("--musicxml", type=Path, default=Path("/home/sblo/tmp/musicxml"))
    parser.add_argument("--midi", type=Path, default=Path("/home/sblo/tmp/midi"))
    parser.add_argument("--noise", default="-50dB")
    parser.add_argument("--silence", type=float, default=1.5)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--clean", action="store_true")
    parser.add_argument("--zip", action="store_true", help="create the distribution zip after applying")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.apply and args.clean:
        for name in ("audio", "lyrics", "metadata", "tuxguitar", "albums"):
            shutil.rmtree(args.output / name, ignore_errors=True)
    docs = read_song_docs(args.audio_assets)
    album_map = album_dirs(args.audio_assets)

    plans = []
    errors = []
    for wav in sorted(args.music.glob("SC*v*.wav"), key=wav_key):
        album, version = wav_key(wav)
        try:
            playlist_path, playlist, exact = load_playlist(args.music, album, version)
        except RuntimeError as error:
            errors.append(str(error))
            print(f"ERROR: {error}")
            continue
        segments = silence_segments(wav, args.noise, args.silence)
        tracks = [track for track in playlist["tracks"] if not is_excluded_track(track)]
        usable = sum(1 for track in tracks if track_seconds(track))
        if exact and tracks and usable / len(tracks) >= 0.8:
            aligned = align_segments(segments, tracks)
        else:
            aligned = index_align(segments, tracks)
        seg_count = sum(1 for e in aligned if e[0] in ("track", "unmatched_segment", "dropped"))
        used = [e for e in aligned if e[0] == "track"]
        print(f"{wav.name}: {seg_count} segments, {len(tracks)} playlist tracks, {len(used)} aligned")
        for kind, segment, track, alt in aligned:
            if kind == "dropped":
                print(f"  dropped noise segment: {segment[1]-segment[0]:.1f}s at {segment[0]:.1f}s")
            elif kind == "unmatched_segment":
                print(f"  WARNING: unmatched audio segment: {segment[1]-segment[0]:.1f}s at {segment[0]:.1f}s")
            elif kind == "unmatched_track":
                print(f"  WARNING: no audio for playlist track: {track.get('title')}")
            elif alt:
                print(f"  alt take: {track.get('title')} ({segment[1]-segment[0]:.1f}s at {segment[0]:.1f}s)")
        for index, (kind, segment, track, alt) in enumerate((e for e in aligned if e[0] == "track"), 1):
            entry_track = dict(track)
            if alt:
                entry_track["title"] = entry_track.get("title", "") + " (alt take)"
            plans.append((wav, playlist_path, playlist, entry_track, segment, index,
                          docs.get(norm(track.get("title", "")))))
    # Distinguish repeated songs across WAV versions: second and later
    # occurrences of the same base title within an album get "(take N)".
    take_counter: dict[tuple[str, str], int] = {}
    print(f"Planned release tracks: {len(plans)}")
    if errors:
        print(f"Unresolved WAV/playlist mappings: {len(errors)}")
        return 2

    # Per-album sequence numbers (wav order, then segment order).
    per_album: dict[str, list] = {}
    for plan in plans:
        album_number, _ = wav_key(plan[0])
        album_name = album_map[f"{album_number:02d}"].name
        per_album.setdefault(album_name, []).append(plan)
    numbered = []  # (number, album_name, plan)
    for album_name in sorted(per_album):
        for number, plan in enumerate(per_album[album_name], 1):
            numbered.append((number, album_name, plan))
    # Distinguish repeated songs across WAV versions: second and later
    # occurrences of the same base title within an album get "(take N)".
    take_counter: dict[tuple[str, str], int] = {}
    for position, (number, album_name, plan) in enumerate(numbered):
        entry_track = plan[3]
        key = (album_name, norm(re.sub(r" \((?:alt take|take \d+)\)$", "", entry_track["title"])))
        take_counter[key] = take_counter.get(key, 0) + 1
        if take_counter[key] > 1:
            entry_track["title"] = re.sub(r" \((?:alt take|take \d+)\)$", "", entry_track["title"]) \
                + f" (take {take_counter[key]})"

    # Old flat naming (for rename-without-reencode of existing files).
    base_names = [f"Steve Chill - {safe_name(track.get('title', f'Track {index}'))}.mp3"
                  for _, _, _, track, _, index, _ in plans]
    duplicate_bases = {name for name in base_names if base_names.count(name) > 1}

    if not args.apply:
        print("Dry run only; use --apply to create the release.")
        return 0

    audio_dir = args.output / "audio"
    lyrics_dir = args.output / "lyrics"
    metadata_dir = args.output / "metadata"
    albums_dir = args.output / "albums"
    tg_dir = args.output / "tuxguitar"
    tmp_dir = args.music / "tmp" / "Steve Chill - All Demos 2026-09"
    for directory in (audio_dir, lyrics_dir, metadata_dir, albums_dir, tg_dir):
        directory.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    release_tracks = []
    album_pages: dict[str, list[dict]] = {}
    seen_titles = set()
    renamed = encoded = 0
    for number, album_name, (wav, playlist_path, playlist, track, (start, end), index, doc) in numbered:
        title = track.get("title", f"Track {index}")
        output_name = f"{number:02d} - Steve Chill - {safe_name(title)}.mp3"
        if output_name in seen_titles:
            raise RuntimeError(f"Duplicate release filename: {output_name}")
        seen_titles.add(output_name)
        mp3 = audio_dir / album_name / output_name
        lyric_file = lyrics_dir / album_name / f"{safe_name(title)}.md"
        mp3.parent.mkdir(parents=True, exist_ok=True)
        lyric_file.parent.mkdir(parents=True, exist_ok=True)
        if not mp3.exists():
            base_title = re.sub(r" \((?:alt take|take \d+)\)$", "", title)
            rename_sources = [
                audio_dir / album_name / f"{number:02d} - Steve Chill - {safe_name(base_title)}.mp3",
            ]
            old_base = f"Steve Chill - {safe_name(title)}.mp3"
            if old_base in duplicate_bases:
                old_base = f"Steve Chill - {safe_name(title)} ({wav.stem}-{index:03d}).mp3"
            rename_sources.append(audio_dir / album_name / old_base)
            for old_mp3 in rename_sources:
                if old_mp3.exists():
                    old_mp3.rename(mp3)
                    renamed += 1
                    break
            else:
                temp_wav = tmp_dir / f"{wav.stem}-{index:03d} - {safe_name(title)}.wav"
                subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                                "-ss", str(start), "-to", str(end), "-i", str(wav),
                                "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(temp_wav)], check=True)
                subprocess.run(["lame", "--silent", "-V0", "--resample", "44.1", str(temp_wav), str(mp3)], check=True)
                encoded += 1
        lyric = lyrics_from_md(doc)
        is_take = bool(re.search(r" \((?:alt take|take \d+)\)$", title))
        if is_take and track.get("lyrics"):
            lyric_file.write_text(
                f"# {title}\n\n## Meta\n- Playlist: {playlist.get('title', '')}\n"
                f"- URL: {track.get('url', '')}\n\n## Production/Style\n\n```\n"
                f"{track.get('genre', '')}\n```\n\n## Lyrics (EN)\n\n```\n"
                f"{track['lyrics']}\n```\n", encoding="utf-8")
        else:
            lyric_file.write_text(doc.read_text(encoding="utf-8") if doc else
                                  f"# {title}\n\n## Lyrics (EN)\n\n```\n{lyric}\n```\n", encoding="utf-8")
        entry = {"number": number, "title": title, "album": album_name,
                 "audio": f"audio/{album_name}/{mp3.name}", "lyrics": f"lyrics/{album_name}/{lyric_file.name}",
                 "url": track.get("url", ""), "playlist": playlist.get("title", ""), "style": track.get("genre", ""),
                 "lyrics_text": track.get("lyrics", "") or lyric, "duration": end - start}
        release_tracks.append(entry)
        album_pages.setdefault(album_name, []).append(entry)
    print(f"Audio: {renamed} renamed, {encoded} encoded, {len(numbered) - renamed - encoded} kept")

    # Foreword: .notes/FOREWORD.md (Markdown) wins over the story file foreword.
    notes_dir = args.output / ".notes"
    foreword_md = notes_dir / "FOREWORD.md"
    story_path = notes_dir / "originals-story.txt"
    if foreword_md.exists():
        foreword_html = markdown_to_html(foreword_md.read_text(encoding="utf-8"))
        _, sections = parse_story(story_path) if story_path.exists() else ("", {})
    else:
        foreword, sections = parse_story(story_path) if story_path.exists() else ("", {})
        foreword_html = markdown_to_html(foreword) if foreword else ""

    # Author photo, Foreword page and Q&A page.
    has_face = False
    face = notes_dir / "face.jpg"
    if face.is_file():
        shutil.copyfile(face, args.output / "face.jpg")
        has_face = True
    has_foreword = False
    if foreword_html:
        (args.output / "foreword.html").write_text(
            make_foreword_page(foreword_html, has_face,
                               '<p><a href="index.html">All Demos 2026-09</a></p>'), encoding="utf-8")
        has_foreword = True
    has_qa = False
    qa_md = notes_dir / "QA.md"
    if qa_md.exists():
        qa_html = ["<!doctype html>", '<html lang="en"><meta charset="utf-8">',
                   "<title>Steve Chill — Q&amp;A</title>", STYLE,
                   '<p><a href="index.html">All Demos 2026-09</a></p>',
                   markdown_to_html(qa_md.read_text(encoding="utf-8")), "</html>\n"]
        (args.output / "qa.html").write_text("\n".join(qa_html), encoding="utf-8")
        has_qa = True
    originals_root = args.output / "originals"
    originals_by_album: dict[str, list[tuple[Path, str]]] = {}
    missing_story_files = []

    # Pass 1: resolve every story reference against the current filesystem and
    # let the FIRST section that mentions a file claim it. Later references to
    # the same file keep pointing at the claimed location (the story sometimes
    # repeats a file on purpose, e.g. mislocated songs).
    claims: dict[str, tuple[str, str]] = {}  # resolved name -> (album, story)
    claim_order: list[tuple[str, str, str, str]] = []  # (album, story, resolved_name, story_name)
    for number, section in sorted(sections.items()):
        album_name = album_map.get(number, Path(f"{number}")).name if number != "00" else "00 Early years"
        for filenames, story in section["entries"]:
            for name in filenames:
                source = resolve_original(originals_root, name)
                if source is None:
                    missing_story_files.append(name)
                    continue
                if source.name not in claims:
                    claims[source.name] = (album_name, story)
                claim_album, claim_story = claims[source.name]
                claim_order.append((claim_album, claim_story, source.name, name))

    # Pass 2: move claimed files into their album folder, then build page lists.
    for album_name, story, resolved_name, story_name in claim_order:
        source = originals_root / resolved_name
        if not source.is_file():
            source = resolve_original(originals_root, story_name)
        if source is None:
            missing_story_files.append(story_name)
            continue
        target_dir = originals_root / album_name
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / source.name
        if source != target:
            source.rename(target)
        originals_by_album.setdefault(album_name, []).append((target, story))
    # Drop originals album folders that became empty after remapping.
    if originals_root.is_dir():
        for sub in sorted(originals_root.iterdir()):
            if sub.is_dir() and not any(sub.iterdir()):
                sub.rmdir()
    unsorted = sorted(p for p in originals_root.iterdir() if p.is_file()) if originals_root.is_dir() else []
    if missing_story_files:
        print(f"WARNING: story references missing originals: {missing_story_files}")
    if unsorted:
        print(f"WARNING: {len(unsorted)} originals without a story mapping kept at originals/ root:")
        for path in unsorted:
            print(f"  {path.name}")

    # TuxGuitar scores: newest hand-written notation from escsrc albums.
    tg_by_album: dict[str, list[Path]] = {}
    for number, album_path in sorted(album_map.items()):
        album_name = album_path.name
        tg_files = sorted(p for p in album_path.glob("*.tg") if p.is_file())
        if not tg_files:
            continue
        target_dir = tg_dir / album_name
        target_dir.mkdir(parents=True, exist_ok=True)
        copied = []
        used_names = set()
        for tg in tg_files:
            clean_name = re.sub(r"^_+\s*", "", tg.name)
            target = target_dir / clean_name
            if target.name in used_names:
                target = target_dir / tg.name  # collision after trimming
            used_names.add(target.name)
            if not target.exists() or target.stat().st_mtime < tg.stat().st_mtime:
                shutil.copyfile(tg, target)
            copied.append(target)
        tg_by_album[album_name] = copied
        # Remove stale files (e.g. old underscore-prefixed names).
        for old in target_dir.glob("*.tg"):
            if old.name not in {p.name for p in copied}:
                old.unlink()

    # MIDI exports converted from the TuxGuitar files.
    midi_dir = args.output / "midi"
    midi_source = args.midi
    midi_by_stem = {norm(p.stem): p for p in midi_source.glob("*.mid")} if midi_source.is_dir() else {}
    midi_by_album: dict[str, list[Path]] = {}
    unmatched_tg = []
    used_midi = set()
    for album_name, tg_files in tg_by_album.items():
        target_dir = midi_dir / album_name
        target_dir.mkdir(parents=True, exist_ok=True)
        copied = []
        for tg in tg_files:
            clean_name = re.sub(r"^_+\s*", "", tg.name)
            midi = midi_by_stem.get(norm(tg.stem))
            if midi is None:
                unmatched_tg.append(f"{album_name}/{tg.name}")
                continue
            used_midi.add(midi.name)
            target = target_dir / (re.sub(r"^_+\s*", "", tg.stem) + ".mid")
            if not target.exists() or target.stat().st_mtime < midi.stat().st_mtime:
                shutil.copyfile(midi, target)
            copied.append(target)
        if copied:
            midi_by_album[album_name] = copied
            # Remove stale files (e.g. old underscore-prefixed names).
            for old in target_dir.glob("*.mid"):
                if old.name not in {p.name for p in copied}:
                    old.unlink()
    unused_midi = sorted(p.name for p in midi_by_stem.values() if p.name not in used_midi)
    if unmatched_tg:
        print(f"WARNING: {len(unmatched_tg)} TuxGuitar files without MIDI: {unmatched_tg[:5]} ...")
    if unused_midi:
        print(f"WARNING: {len(unused_midi)} MIDI files without a TuxGuitar match: "
              f"{unused_midi[:5]} ...")

    # Playlists at the release root (relative paths only).
    groups = playlist_groups(release_tracks)
    write_playlists(args.output, groups)
    for name, items in groups.items():
        print(f"Playlist {name}: {len(items)} tracks")

    # HTML pages (fully regenerated; drop stale album pages first).
    shutil.rmtree(albums_dir, ignore_errors=True)
    albums_dir.mkdir(parents=True, exist_ok=True)
    (metadata_dir / "tracks.json").write_text(
        json.dumps(release_tracks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    albums_meta = []
    album_names = sorted(set(album_pages) | set(originals_by_album) | set(tg_by_album) | set(midi_by_album))
    for album_name in album_names:
        page_name = f"{album_name}.html"
        section = None
        number = album_name[:2]
        if number in sections:
            section = sections[number]
        nav = album_nav(album_names, album_name, prefix="../")
        page = make_album_page(album_name, album_pages.get(album_name, []), section,
                               originals_by_album.get(album_name, []), tg_by_album.get(album_name, []),
                               nav, midi_by_album.get(album_name, []))
        (albums_dir / page_name).write_text(page, encoding="utf-8")
        if originals_by_album.get(album_name):
            originals_page = make_originals_page(album_name, originals_by_album[album_name], nav)
            (albums_dir / f"{album_name} - Original files.html").write_text(originals_page, encoding="utf-8")
        albums_meta.append({"name": album_name, "page": page_name,
                            "tracks": len(album_pages.get(album_name, []))})
    (args.output / "index.html").write_text(
        make_index(albums_meta, unsorted,
                   {name: len(items) for name, items in groups.items()}, has_qa,
                   has_foreword),
        encoding="utf-8")
    print(f"Release written to {args.output}")
    if args.zip:
        zip_path = args.output.parent / f"{args.output.name}.zip"
        if zip_path.exists():
            zip_path.unlink()
        subprocess.run(["zip", "-r", "-q", str(zip_path), args.output.name,
                        "-x", f"{args.output.name}/.notes/*", f"{args.output.name}/.notes/",
                        "*/.*", ".*"], cwd=args.output.parent, check=True)
        size = zip_path.stat().st_size / (1024 * 1024)
        print(f"Zip written to {zip_path} ({size:.1f} MiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
