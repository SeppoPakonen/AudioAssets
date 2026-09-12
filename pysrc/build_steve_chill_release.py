#!/usr/bin/env python3
"""Build a portable Steve Chill demo release from WAV playlist recordings."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
from pathlib import Path

def is_excluded_track(track: dict) -> bool:
    return track.get("title", "").lower().startswith("vakiotallennus")


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower().replace("’", "'"))


def safe_name(value: str) -> str:
    value = value.replace("’", "'")
    return re.sub(r"[^A-Za-z0-9._ -]+", "_", value).strip(" .")


def release_name(track: dict, wav: Path, index: int, duplicate: bool) -> str:
    name = f"Steve Chill - {safe_name(track.get('title', 'Track'))}"
    if duplicate:
        name += f" ({wav.stem}-{index:03d})"
    return name + ".mp3"


def wav_key(path: Path) -> tuple[int, int]:
    match = re.match(r"SC(\d+)v(\d+)\.wav$", path.name, re.I)
    if not match:
        raise ValueError(f"Unsupported WAV name: {path.name}")
    return int(match.group(1)), int(match.group(2))


def playlist_files(music: Path, album: int, version: int) -> list[Path]:
    prefix = f"playlist_Steve_Chill"
    result = []
    for path in music.glob(f"{prefix}_*.json"):
        text = path.name.lower()
        number = re.search(r"steve_chill_-?_(\d+)(?:_|-)", text)
        if not number or int(number.group(1)) != album:
            continue
        if (version > 1 and re.search(rf"[_-]v{version}(?:_|-)", text)) or (version == 1 and "_v" not in text):
            result.append(path)
    return sorted(result)


def load_playlist(music: Path, album: int, version: int) -> tuple[Path, dict]:
    candidates = playlist_files(music, album, version)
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
    return path, {**data, "tracks": tracks}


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
    return match.group(1).strip() if match else ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--music", type=Path, default=Path("/home/sblo/Musiikki"))
    parser.add_argument("--audio-assets", type=Path, default=Path("/home/sblo/AudioAssets"))
    parser.add_argument("--output", type=Path, default=Path("/musiikki/Musiikki/archive_org/Steve Chill - All Demos 2026-09"))
    parser.add_argument("--noise", default="-50dB")
    parser.add_argument("--silence", type=float, default=1.5)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--clean", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.apply and args.clean:
        for name in ("audio", "lyrics", "metadata"):
            shutil.rmtree(args.output / name, ignore_errors=True)
    docs = read_song_docs(args.audio_assets)
    plans = []
    errors = []
    for wav in sorted(args.music.glob("SC*v*.wav")):
        album, version = wav_key(wav)
        try:
            playlist_path, playlist = load_playlist(args.music, album, version)
        except RuntimeError as error:
            errors.append(str(error))
            print(f"ERROR: {error}")
            continue
        segments = silence_segments(wav, args.noise, args.silence)
        tracks = [track for track in playlist["tracks"] if not is_excluded_track(track)]
        print(f"{wav.name}: {len(segments)} segments, {len(tracks)} playlist tracks")
        if len(segments) != len(tracks):
            print(f"  WARNING: using {min(len(segments), len(tracks))}; extra/missing items are not guessed")
        for index, (track, segment) in enumerate(zip(tracks, segments), 1):
            plans.append((wav, playlist_path, playlist, track, segment, index, docs.get(norm(track.get("title", "")))))
    print(f"Planned release tracks: {len(plans)}")
    if errors:
        print(f"Unresolved WAV/playlist mappings: {len(errors)}")
        return 2
    base_names = [f"Steve Chill - {safe_name(track.get('title', f'Track {index}'))}.mp3"
                  for _, _, _, track, _, index, _ in plans]
    duplicate_bases = {name for name in base_names if base_names.count(name) > 1}
    if not args.apply:
        print("Dry run only; use --apply to create the release.")
        return 0
    audio_dir = args.output / "audio"
    lyrics_dir = args.output / "lyrics"
    metadata_dir = args.output / "metadata"
    tmp_dir = args.music / "tmp" / "Steve Chill - All Demos 2026-09"
    for directory in (audio_dir, lyrics_dir, metadata_dir):
        directory.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    release_tracks = []
    seen_titles = set()
    for wav, playlist_path, playlist, track, (start, end), index, doc in plans:
        title = track.get("title", f"Track {index}")
        album_number, _ = wav_key(wav)
        album_dirs = [p for p in (args.audio_assets / "escsrc").iterdir()
                      if p.is_dir() and p.name.startswith(f"{album_number:02d} ")
                      and not p.name.lower().endswith(" trash") and not p.name.startswith(".")]
        if len(album_dirs) != 1:
            raise RuntimeError(f"Expected one album directory for {wav.name}: {album_dirs}")
        album_name = album_dirs[0].name
        base_name = f"Steve Chill - {safe_name(title)}.mp3"
        output_name = release_name(track, wav, index, base_name in duplicate_bases)
        if output_name in seen_titles:
            raise RuntimeError(f"Duplicate release filename: {output_name}")
        seen_titles.add(output_name)
        mp3 = audio_dir / album_name / output_name
        lyric_file = lyrics_dir / album_name / f"{safe_name(title)}.md"
        mp3.parent.mkdir(parents=True, exist_ok=True)
        lyric_file.parent.mkdir(parents=True, exist_ok=True)
        temp_wav = tmp_dir / f"{wav.stem}-{index:03d} - {safe_name(title)}.wav"
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", str(start), "-to", str(end),
                        "-i", str(wav), "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(temp_wav)], check=True)
        subprocess.run(["lame", "--silent", "-V0", "--resample", "44.1", str(temp_wav), str(mp3)], check=True)
        lyric = lyrics_from_md(doc)
        lyric_file.write_text(doc.read_text(encoding="utf-8") if doc else f"# {title}\n\n## Lyrics (EN)\n\n```\n{lyric}\n```\n", encoding="utf-8")
        release_tracks.append({"title": title, "album": album_name, "audio": f"audio/{album_name}/{mp3.name}",
                               "lyrics": f"lyrics/{album_name}/{lyric_file.name}", "url": track.get("url", ""),
                               "playlist": playlist.get("title", ""), "style": track.get("genre", "")})
    (metadata_dir / "tracks.json").write_text(json.dumps(release_tracks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.output / "index.html").write_text(make_html(release_tracks), encoding="utf-8")
    print(f"Release written to {args.output}")
    return 0


def make_html(tracks: list[dict]) -> str:
    cards = []
    current_album = None
    for track in tracks:
        album = track["album"]
        if album != current_album:
            cards.append(f'<h1>{html.escape(album)}</h1>')
            current_album = album
        title = html.escape(track["title"])
        audio = html.escape(track["audio"])
        lyrics = html.escape(track["lyrics"])
        cards.append(f'<article><h2>{title}</h2><audio controls preload="none" src="{audio}"></audio>'
                     f'<details><summary>Lyrics and metadata</summary><pre data-source="{lyrics}">Loading...</pre></details></article>')
    script = """<script>
for (const pre of document.querySelectorAll('pre[data-source]')) {
  fetch(pre.dataset.source).then(r => r.text()).then(text => {
    const blocks = [...text.matchAll(/## Lyrics(?: \\d+)?[\\s\\S]*?```([\\s\\S]*?)```/g)];
    pre.textContent = blocks.map(m => m[1].trim()).join('\\n\\n');
  }).catch(error => { pre.textContent = String(error); });
}
</script>"""
    return "<!doctype html>\n<html lang=\"en\"><meta charset=\"utf-8\"><title>Steve Chill - All Demos 2026-09</title>\n" + "\n".join(cards) + script + "\n</html>\n"


if __name__ == "__main__":
    raise SystemExit(main())
