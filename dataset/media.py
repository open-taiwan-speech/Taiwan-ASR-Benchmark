"""Download the original audio track and the manual caption track, then decode and cut audio.

Every function here is idempotent: it returns early when its output exists, and writes to a
temporary path that it renames into place, so an interrupted run leaves nothing a rerun trusts.
"""

import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import deno
import numpy as np
import yt_dlp

from dataset.registry import Source
from dataset.segments import FRAME_MS, Span

# Prefer the track YouTube marks original: four of the 37 videos of 0.3.0 also carry AI-dubbed tracks.
AUDIO_FORMAT = "bestaudio[format_note*=original]/bestaudio"
SAMPLE_RATE = 16_000
_FLAC_OUT = ["-ac", "1", "-ar", str(SAMPLE_RATE), "-sample_fmt", "s16", "-c:a", "flac"]
_BITEXACT = ["-fflags", "+bitexact", "-flags:a", "+bitexact", "-map_metadata", "-1"]


class FetchError(RuntimeError):
    pass


@dataclass(frozen=True)
class Fetched:
    audio: Path
    subtitles: Path
    audio_format: dict


def fetch(source: Source, video_dir: Path, attempts: int = 3) -> Fetched:
    subtitles = video_dir / f"subtitles.{source.subtitle_track}.vtt"
    marker = video_dir / "audio.json"
    if subtitles.exists() and marker.exists():
        audio_format = json.loads(marker.read_text(encoding="utf-8"))
        return Fetched(video_dir / audio_format["file"], subtitles, audio_format)

    tmp = video_dir / "tmp"
    for attempt in range(1, attempts + 1):
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        try:
            info = _download(source, tmp)
            break
        except yt_dlp.utils.DownloadError as e:
            if attempt == attempts:
                raise FetchError(str(e)) from e
            time.sleep(15 * attempt)

    if source.subtitle_track not in (info.get("subtitles") or {}):
        raise FetchError(f"manual subtitle track {source.subtitle_track!r} is not offered")
    downloaded = info["requested_downloads"][0]
    audio_languages = {
        f.get("language") for f in info["formats"] if f.get("vcodec") == "none" and f.get("acodec") != "none"
    } - {None}
    if len(audio_languages) > 1 and "original" not in (downloaded.get("format_note") or ""):
        raise FetchError("the video offers several audio languages and none is marked original")
    vtts = list(tmp.glob("*.vtt"))
    if len(vtts) != 1:
        raise FetchError(f"expected one caption file, yt-dlp wrote {len(vtts)}")
    [vtt] = vtts

    audio = video_dir / f"audio.{downloaded['ext']}"
    os.replace(downloaded["filepath"], audio)
    os.replace(vtt, subtitles)
    keys = ("format_id", "format_note", "language", "ext", "acodec", "abr", "asr", "audio_channels")
    audio_format = {"file": audio.name} | {k: downloaded.get(k) for k in keys}
    write_atomic(marker, json.dumps(audio_format, ensure_ascii=False, indent=2) + "\n")
    shutil.rmtree(tmp)
    return Fetched(audio, subtitles, audio_format)


def _download(source: Source, tmp: Path) -> dict:
    opts = {
        "format": AUDIO_FORMAT,
        "outtmpl": {"default": str(tmp / "media.%(ext)s")},
        "writesubtitles": True,
        "writeautomaticsub": False,
        "subtitleslangs": [re.escape(source.subtitle_track)],
        "subtitlesformat": "vtt",
        "js_runtimes": {"deno": {"path": deno.find_deno_bin()}},
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "retries": 10,
        "fragment_retries": 10,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.sanitize_info(ydl.extract_info(source.url, download=True))


def decode_16k(src: Path, dst: Path) -> None:
    if dst.exists():
        return
    _ffmpeg(dst, "-i", str(src), "-map", "0:a:0", *_FLAC_OUT)


def num_samples(path: Path) -> int:
    cmd = ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration_ts", "-of", "csv=p=0"]
    return int(subprocess.run([*cmd, str(path)], capture_output=True, text=True, check=True).stdout.strip())


def frame_energy(path: Path) -> np.ndarray:
    """Sum of squared samples in each FRAME_MS frame of a 16 kHz mono FLAC, as exact integers."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-"]
    pcm = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, dtype="<i2")
    frame = SAMPLE_RATE * FRAME_MS // 1000
    squares = np.square(pcm[: len(pcm) // frame * frame].astype(np.int32))
    return squares.reshape(-1, frame).sum(axis=1, dtype=np.int64)


def cut(src: Path, dst: Path, span: Span) -> None:
    if dst.exists():
        return
    samples = (span.end_ms - span.start_ms) * SAMPLE_RATE // 1000
    _ffmpeg(dst, "-ss", f"{span.start_ms / 1000:.3f}", "-i", str(src), "-af", f"atrim=end_sample={samples}", *_FLAC_OUT)


def _ffmpeg(dst: Path, *args: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.stem}.tmp{dst.suffix}")
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", *args, *_BITEXACT, str(tmp)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg failed for {dst.name}: {result.stderr.strip()}")
    os.replace(tmp, dst)


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
