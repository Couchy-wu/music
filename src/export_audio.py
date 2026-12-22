#!/usr/bin/env python3
"""Export the mastered 40-second climax as standalone WAV and MP3 files."""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import imageio_ffmpeg
import soundfile as sf


SRC = "work/climax.wav"
WAV = "deliverables/climax_40s.wav"
MP3 = "deliverables/climax_40s.mp3"


def main():
    os.makedirs("deliverables", exist_ok=True)
    shutil.copyfile(SRC, WAV)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", WAV,
            "-map_metadata", "-1", "-c:a", "libmp3lame", "-b:a", "320k",
            "-ar", "48000", "-ac", "2",
            "-metadata", "title=Climax Cut (40s)",
            "-metadata", "artist=GARNiDELiA",
            "-metadata", "comment=40-second climax excerpt; 48 kHz stereo; mastered to -14 LUFS.",
            "-id3v2_version", "3", MP3,
        ],
        check=True,
    )
    x, sr = sf.read(WAV, always_2d=True)
    report = {
        "source_master": SRC,
        "clip_seconds": round(len(x) / sr, 6),
        "sample_rate": sr,
        "channels": int(x.shape[1]),
        "frames": int(len(x)),
        "wav": {"path": WAV, "bytes": os.path.getsize(WAV), "encoding": "PCM s16le"},
        "mp3": {"path": MP3, "bytes": os.path.getsize(MP3), "encoding": "MP3 CBR 320 kb/s"},
    }
    with open("analysis/audio_clip.json", "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
