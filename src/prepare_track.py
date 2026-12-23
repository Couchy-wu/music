#!/usr/bin/env python3
"""Prepare a new 40-second climax clip and its audio-reactive features.

This mirrors prepare_assets.py's audio steps without touching the original
work/climax.wav or work/features.npz.  The selection JSON comes from
select_climax.select() and carries the beat-aligned start/end and beats.

Example:
  .venv/bin/python src/prepare_track.py \
    --input music/周杰伦-青花瓷.mp3 \
    --selection analysis/climax_selection_qinghuaci.json \
    --wav work/qinghuaci_climax.wav \
    --features work/qinghuaci_features.npz \
    --loudness analysis/qinghuaci_loudness.json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg

sys.path.insert(0, os.path.dirname(__file__))
from prepare_assets import (  # noqa: E402
    CLIP_SECONDS,
    SR,
    TARGET_LUFS,
    TRUE_PEAK,
    extract_features,
    loudness,
)


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd[:10]), "…" if len(cmd) > 10 else "")
    subprocess.run(cmd, check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--selection", required=True)
    ap.add_argument("--wav", required=True)
    ap.add_argument("--features", required=True)
    ap.add_argument("--loudness", default=None)
    ap.add_argument("--work-tmp", default=None)
    args = ap.parse_args()

    with open(args.selection, encoding="utf-8") as fh:
        selection = json.load(fh)
    start = float(selection["start_seconds"])
    end = float(selection["end_seconds"])
    if abs((end - start) - CLIP_SECONDS) > 1e-3:
        raise SystemExit(f"selection is {end - start:.3f}s; expected {CLIP_SECONDS}s")

    out_wav = Path(args.wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_full = Path(args.work_tmp or (out_wav.with_name(out_wav.stem + "_full_48k.wav")))
    tmp_pre = out_wav.with_name(out_wav.stem + "_pre_norm.wav")
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", args.input,
         "-vn", "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", str(tmp_full)])
    filters = (
        f"atrim=start={start}:end={end},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d=0.35,afade=t=out:st={CLIP_SECONDS - 1.3}:d=1.3"
    )
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(tmp_full),
         "-af", filters, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(tmp_pre)])
    before = loudness(str(tmp_pre))
    gain_db = TARGET_LUFS - float(before["input_i"])
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(tmp_pre),
         "-af", f"volume={gain_db:.3f}dB", "-ar", str(SR), "-ac", "2",
         "-c:a", "pcm_s16le", str(out_wav)])
    after = loudness(str(out_wav))
    if args.loudness:
        lp = Path(args.loudness)
        lp.parent.mkdir(parents=True, exist_ok=True)
        with open(lp, "w", encoding="utf-8") as fh:
            json.dump({"input": args.input, "selection": args.selection,
                       "start_seconds": start, "end_seconds": end,
                       "before": before, "after": after, "gain_db": round(gain_db, 3)},
                      fh, ensure_ascii=False, indent=2)
    print(f"[audio] {start:.3f}–{end:.3f}s | gain {gain_db:+.2f} dB | "
          f"I={after['input_i']} LUFS TP={after['input_tp']} dBTP")
    extract_features(str(out_wav), selection, args.features)


if __name__ == "__main__":
    main()
