#!/usr/bin/env python3
"""Dry-run/apply Suno playlist metadata into AudioAssets escsrc albums."""
import argparse
import json
import re
import unicodedata
from pathlib import Path


def norm(value):
    return re.sub(r"[^a-z0-9]+", "", value.lower().replace("’", "'"))


def filename(value):
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9._ -]+", "_", value).strip(" .")


def album_no(title):
    match = re.search(r"(?:^|\s)(\d{1,2})(?:\s|$|-)", title)
    return f"{int(match.group(1)):02d}" if match else None


def lyric_source_index(music):
    result = {}
    for path in music.rglob("*.txt"):
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        if lines and lines[0].startswith("Title: "):
            result.setdefault(norm(lines[0][7:]), []).append(path)
    return result


def lyrics(path):
    if not path:
        return ""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    marker = next((i for i, line in enumerate(lines) if line == "Lyrics:"), None)
    return "\n".join(lines[marker + 1:]).strip() if marker is not None else ""


def make_md(title, versions):
    version_blocks = []
    lyric_blocks = []
    references = {}
    for number, (track, playlist, source) in enumerate(versions, 1):
        lyric = track.get("lyrics", "") or lyrics(source)
        lyric_key = lyric or "[No lyrics found]"
        if lyric_key not in references:
            references[lyric_key] = len(lyric_blocks) + 1
            lyric_blocks.append(lyric_key)
        date = track.get("date", "")
        duration = track.get("duration", "")
        blocks_text = f"## Version {number}\n- Source: Suno\n- URL: {track.get('url', '')}\n"
        blocks_text += f"- Playlist: {playlist.get('title', '')}\n- Date:{(' ' + date) if date else ''}\n- Duration:{(' ' + duration) if duration else ''}\n\n"
        blocks_text += "### Production/Style\n\n```\n" + track.get("genre", "") + "\n```\n\n"
        blocks_text += f"### Lyrics\nSee Lyrics {references[lyric_key]}.\n\n"
        version_blocks.append(blocks_text)
    versions_text = "\n".join(version_blocks)
    lyric_text = "\n".join(f"## Lyrics {i}\n\n```\n{text}\n```\n" for i, text in enumerate(lyric_blocks, 1))
    return f"# {title}\n\n{versions_text}\n{lyric_text}"


def add_files(upp, names):
    text = upp.read_text(encoding="utf-8")
    text = re.sub(r'("[^"\n]+")\s+("Suno )', r'\1,\n\t\2', text)
    allowed = set(names)
    text = "\n".join(line for line in text.splitlines()
                        if not (line.strip().startswith('"Suno - ') and
                                line.strip().strip('",') not in allowed)) + "\n"
    for name in sorted(names):
        if name not in text:
            end = text.rfind(";")
            prefix = "" if text[:end].rstrip().endswith(",") else ","
            text = text[:end].rstrip() + prefix + f"\n\t\"{name}\"\n" + text[end:]
    upp.write_text(text, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio-assets", type=Path, default=Path("/home/sblo/AudioAssets"))
    parser.add_argument("--music", type=Path, default=Path("/home/sblo/Musiikki"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    albums = {p.name[:2]: p for p in (args.audio_assets / "escsrc").iterdir()
              if p.is_dir() and re.match(r"^\d{2}\s", p.name)}
    sources = lyric_source_index(args.music)
    plans, conflicts = [], []
    url_albums = {}
    for playlist_path in sorted(args.music.glob("playlist_Steve_Chill_*.json")):
        playlist = json.loads(playlist_path.read_text(encoding="utf-8"))
        album = albums.get(album_no(playlist.get("title", playlist_path.name)) or "")
        if not album:
            conflicts.append(f"no album for {playlist_path.name}")
            continue
        tracks = playlist.get("tracks", []) or playlist.get("visited_tracks", [])
        visited_by_url = {item.get("url"): item for item in playlist.get("visited_tracks", [])}
        for track in tracks:
            track = dict(track)
            visited = visited_by_url.get(track.get("url"), {})
            visited_genre = visited.get("genre", "")
            track_genre = track.get("genre", "")
            track["genre"] = visited_genre if len(visited_genre) >= len(track_genre) else track_genre
            track["lyrics"] = visited.get("lyrics", "")
            url_albums.setdefault(track.get("url", ""), set()).add(album)
            matches = sources.get(norm(track.get("title", "")), [])
            source = next((path for path in matches if track.get("url", "") in path.read_text(encoding="utf-8", errors="replace")), None)
            plans.append((album, playlist_path, playlist, track, source))
    for url, album_set in url_albums.items():
        if url and len(album_set) > 1:
            conflicts.append(f"Suno URL belongs to multiple albums: {url}")
    if conflicts:
        print("\n".join("CONFLICT: " + item for item in conflicts))
        return 2
    print(f"Playlists: {len({p[1] for p in plans})}")
    print(f"Song versions: {len(plans)}")
    print(f"Markdown songs: {len({(p[0], norm(p[3]['title'])) for p in plans})}")
    print(f"Missing lyric sources: {sum(source is None for *_, source in plans)}")
    if not args.apply:
        print("Dry run only; use --apply after reviewing.")
        return 0
    by_song = {}
    by_album = {}
    for album, playlist_path, playlist, track, source in plans:
        song_key = (album, norm(track["title"]))
        by_song.setdefault(song_key, []).append((track, playlist, source))
        by_album.setdefault(album, set()).add(playlist_path.name)
        (album / playlist_path.name).write_text(json.dumps(playlist, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for (album, _), versions in by_song.items():
        name = f"Suno - {filename(versions[0][0]['title'])}.md"
        (album / name).write_text(make_md(versions[0][0]["title"], versions), encoding="utf-8")
        by_album[album].add(name)
    for album, names in by_album.items():
        upp_files = list(album.glob("*.upp"))
        if len(upp_files) != 1:
            raise RuntimeError(f"expected one .upp file in {album}, found {upp_files}")
        expected = {name for name in names if name.endswith(".md")}
        for old in album.glob("Suno - *.md"):
            if old.name not in expected:
                old.unlink()
        add_files(upp_files[0], names)
    print("Applied.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
