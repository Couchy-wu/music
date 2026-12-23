#!/usr/bin/env python3
"""Validate the delivered MP4 at container, stream and signal level."""

from __future__ import annotations

import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

import av
import imageio_ffmpeg
import numpy as np
import soundfile as sf
from scipy.signal import correlate


EXPECTED_FRAMES = 1200
EXPECTED_FPS = 30.0
EXPECTED_DURATION = 40.0
COLOR_SPACE = {0: "unknown", 1: "bt709", 2: "unspecified", 5: "bt470bg", 6: "smpte170m"}
COLOR_PRIMARIES = {1: "bt709", 2: "unspecified", 5: "bt470bg", 6: "smpte170m"}
COLOR_TRC = {1: "bt709", 2: "unspecified", 6: "smpte170m", 13: "iec61966-2-1"}
COLOR_RANGE = {0: "unknown", 1: "tv", 2: "pc"}


def top_level_boxes(path: str) -> list[tuple[str, int]]:
    boxes = []
    with open(path, "rb") as fh:
        size = os.fstat(fh.fileno()).st_size
        pos = 0
        while pos + 8 <= size:
            fh.seek(pos)
            header = fh.read(8)
            if len(header) < 8:
                break
            atom_size, atom_type = struct.unpack(">I4s", header)
            if atom_size == 1:
                atom_size = struct.unpack(">Q", fh.read(8))[0]
            elif atom_size == 0:
                atom_size = size - pos
            if atom_size < 8:
                break
            boxes.append((atom_type.decode("latin1"), int(atom_size)))
            pos += atom_size
    return boxes


def probe(path: str, wav_path: str = "work/climax.wav") -> dict:
    out: dict = {"file": os.path.abspath(path), "size_bytes": os.path.getsize(path)}
    boxes = top_level_boxes(path)
    out["top_level_boxes"] = [b[0] for b in boxes]
    out["faststart"] = [b[0] for b in boxes].index("moov") < [b[0] for b in boxes].index("mdat")
    with av.open(path) as container:
        out["metadata"] = dict(container.metadata)
        out["duration_seconds"] = round(float(container.duration) / 1_000_000, 6)
        v = container.streams.video[0]
        vc = v.codec_context
        out["video"] = {
            "codec": vc.name,
            "profile": getattr(vc, "profile", None),
            "width": vc.width,
            "height": vc.height,
            "pix_fmt": vc.pix_fmt,
            "fps": round(float(v.average_rate), 4),
            "stream_frames": int(v.frames) if v.frames is not None else None,
            "stream_duration_seconds": round(float(v.duration * v.time_base), 6) if v.duration else None,
            "bit_rate": int(v.bit_rate) if v.bit_rate else None,
            "color_space": COLOR_SPACE.get(int(getattr(vc, "colorspace", 0)), str(getattr(vc, "colorspace", None))),
            "color_primaries": COLOR_PRIMARIES.get(int(getattr(vc, "color_primaries", 0)), str(getattr(vc, "color_primaries", None))),
            "color_trc": COLOR_TRC.get(int(getattr(vc, "color_trc", 0)), str(getattr(vc, "color_trc", None))),
            "color_range": COLOR_RANGE.get(int(getattr(vc, "color_range", 0)), str(getattr(vc, "color_range", None))),
            "time_base": str(v.time_base),
        }
        a = container.streams.audio[0]
        ac = a.codec_context
        out["audio"] = {
            "codec": ac.name,
            "profile": getattr(ac, "profile", None),
            "sample_rate": ac.sample_rate,
            "channels": ac.channels,
            "layout": getattr(ac, "layout", None).name if getattr(ac, "layout", None) else None,
            "bit_rate": int(a.bit_rate) if a.bit_rate else None,
            "stream_duration_seconds": round(float(a.duration * a.time_base), 6) if a.duration else None,
            "time_base": str(a.time_base),
        }

        # Decode every frame to verify real frame count, PTS regularity and no corruption.
        vpts = []
        samples = 0
        video_frames = 0
        for frame in container.decode(video=0):
            if frame.pts is not None:
                vpts.append(float(frame.pts * frame.time_base))
            video_frames += 1
        out["video"]["decoded_frames"] = video_frames
        if vpts:
            steps = np.diff(np.asarray(vpts))
            out["video"]["first_pts"] = round(vpts[0], 6)
            out["video"]["last_pts"] = round(vpts[-1], 6)
            out["video"]["max_pts_error_ms"] = round(float(np.max(np.abs(steps - 1.0 / EXPECTED_FPS))) * 1000, 5)

    # Decode the audio to PCM and measure alignment against the mastered excerpt.
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    raw_audio = subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", path, "-map", "0:a:0",
         "-ar", "48000", "-ac", "2", "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    pcm = np.frombuffer(raw_audio, dtype=np.float32).reshape(-1, 2)
    out["audio"]["decoded_pcm_samples"] = int(len(pcm))
    out["audio"]["decoded_pcm_seconds"] = round(len(pcm) / 48000.0, 6)
    out["audio"]["decoded_peak_dbfs"] = round(float(20 * np.log10(np.max(np.abs(pcm)) + 1e-9)), 3)

    if os.path.exists(wav_path):
        ref, sr = sf.read(wav_path, always_2d=True, dtype="float32")
        if sr == 48000 and ref.shape[1] == 2:
            n = min(len(ref), len(pcm))
            ra = ref[:n].mean(axis=1)
            pa = pcm[:n].mean(axis=1)
            mid = min(5 * sr, max(5000, n - 3 * sr - 5000))
            seg = ra[mid:mid + 3 * sr]
            search = pa[mid - 5000:min(n, mid + 3 * sr + 5000)]
            corr = correlate(search, seg, mode="valid")
            lag = int(np.argmax(corr)) - 5000
            out["audio"]["decoded_vs_master_lag_samples"] = lag
            out["audio"]["decoded_vs_master_lag_ms"] = round(lag * 1000.0 / sr, 3)
            # residual after lag alignment
            if lag >= 0:
                aa = pa[lag:lag + min(len(pa) - lag, len(ra))]
                bb = ra[:len(aa)]
            else:
                bb = ra[-lag:-lag + min(len(ra) + lag, len(pa))]
                aa = pa[:len(bb)]
            out["audio"]["decoded_vs_master_corr"] = round(float(np.corrcoef(aa, bb)[0, 1]), 6)

    # EBU R128 loudness of the muxed stream.
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", path, "-map", "0:a:0", "-af",
         "loudnorm=I=-14:TP=-1.2:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{\s*\"input_i\".*?\}", proc.stderr, re.S)
    if m:
        ln = json.loads(m.group(0))
        out["audio"]["integrated_lufs"] = float(ln["input_i"])
        out["audio"]["true_peak_dbtp"] = float(ln["input_tp"])
        out["audio"]["lra_lu"] = float(ln["input_lra"])

    checks = {
        "video_codec_is_h264": out["video"]["codec"] == "h264",
        "video_is_1080p": (out["video"]["width"], out["video"]["height"]) == (1920, 1080),
        "video_pixel_format_yuv420p": out["video"]["pix_fmt"] == "yuv420p",
        "video_frame_rate_30": abs(out["video"]["fps"] - 30.0) < 0.01,
        "video_frame_count_1200": out["video"]["decoded_frames"] == EXPECTED_FRAMES,
        "video_pts_regular": out["video"].get("max_pts_error_ms", 0.0) < 0.01,
        "video_duration_40s": abs(out["video"].get("stream_duration_seconds", 0.0) - 40.0) < 0.01
                              or abs(out.get("duration_seconds", 0.0) - 40.0) < 0.02,
        "audio_codec_is_aac": out["audio"]["codec"] == "aac",
        "audio_48khz_stereo": out["audio"]["sample_rate"] == 48000 and out["audio"]["channels"] == 2,
        "audio_duration_40s": abs(out["audio"].get("stream_duration_seconds", 0.0) - 40.0) < 0.02,
        "audio_about_minus14_lufs": abs(out["audio"].get("integrated_lufs", 0.0) + 14.0) < 0.35,
        "true_peak_below_minus1": out["audio"].get("true_peak_dbtp", 0.0) <= -1.0,
        "faststart_moov_before_mdat": out["faststart"],
        "metadata_present": bool(out["metadata"].get("title") and out["metadata"].get("artist")),
        "sync_lag_within_one_frame": abs(out["audio"].get("decoded_vs_master_lag_ms", 0.0)) <= 33.34,
    }
    out["checks"] = checks
    out["all_checks_pass"] = all(checks.values())
    return out


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "deliverables/gokuraku_jodo_abyssal_bloom_40s_1080p.mp4"
    out_json = sys.argv[2] if len(sys.argv) > 2 else "analysis/verification.json"
    wav_path = sys.argv[3] if len(sys.argv) > 3 else "work/climax.wav"
    report = probe(path, wav_path)
    os.makedirs("analysis", exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["all_checks_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
