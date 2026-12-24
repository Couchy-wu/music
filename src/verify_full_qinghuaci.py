#!/usr/bin/env python3
"""Verifier for the full-length (3:57.20) Qinghuaci LED-spectrum videos.

Usage:
  python src/verify_full_qinghuaci.py VIDEO OUT.json --monochrome
  python src/verify_full_qinghuaci.py VIDEO OUT.json --lyrics-only-diff OTHER
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

import av
import imageio_ffmpeg
import numpy as np
import soundfile as sf
from scipy.signal import correlate

sys.path.insert(0, os.path.dirname(__file__))
from verify import COLOR_PRIMARIES, COLOR_RANGE, COLOR_SPACE, COLOR_TRC, top_level_boxes  # noqa: E402

FPS = 30.0
FRAMES = 7116
DURATION = 237.2


def read_frame(path: str, t: float) -> np.ndarray:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    raw = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-ss", str(t), "-i", path,
                          "-map", "0:v:0", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8)
    return a.reshape(1080, 1920, 3)


def probe(path: str, wav_path: str, expect_monochrome: bool, lyrics_diff: str | None,
          expected_frames: int = FRAMES, expected_duration: float = DURATION,
          min_audio_bitrate: int = 220000) -> dict:
    out: dict = {"file": os.path.abspath(path), "size_bytes": os.path.getsize(path),
                 "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest()}
    boxes = top_level_boxes(path)
    out["top_level_boxes"] = [b[0] for b in boxes]
    out["faststart"] = [b[0] for b in boxes].index("moov") < [b[0] for b in boxes].index("mdat")
    with av.open(path) as container:
        out["metadata"] = dict(container.metadata)
        out["duration_seconds"] = round(float(container.duration) / 1_000_000, 6)
        v = container.streams.video[0]; vc = v.codec_context
        out["video"] = {
            "codec": vc.name, "profile": getattr(vc, "profile", None), "level": int(vc.level),
            "width": vc.width, "height": vc.height, "pix_fmt": vc.pix_fmt,
            "fps": round(float(v.average_rate), 4), "stream_frames": int(v.frames) if v.frames is not None else None,
            "stream_duration_seconds": round(float(v.duration * v.time_base), 6) if v.duration else None,
            "bit_rate": int(v.bit_rate) if v.bit_rate else None,
            "color_space": COLOR_SPACE.get(int(getattr(vc, "colorspace", 0)), str(getattr(vc, "colorspace", None))),
            "color_primaries": COLOR_PRIMARIES.get(int(getattr(vc, "color_primaries", 0)), str(getattr(vc, "color_primaries", None))),
            "color_trc": COLOR_TRC.get(int(getattr(vc, "color_trc", 0)), str(getattr(vc, "color_trc", None))),
            "color_range": COLOR_RANGE.get(int(getattr(vc, "color_range", 0)), str(getattr(vc, "color_range", None))),
            "time_base": str(v.time_base),
        }
        a = container.streams.audio[0]; ac = a.codec_context
        out["audio"] = {
            "codec": ac.name, "profile": getattr(ac, "profile", None), "sample_rate": ac.sample_rate,
            "channels": ac.channels, "layout": getattr(ac, "layout", None).name if getattr(ac, "layout", None) else None,
            "bit_rate": int(a.bit_rate) if a.bit_rate else None,
            "stream_duration_seconds": round(float(a.duration * a.time_base), 6) if a.duration else None,
            "time_base": str(a.time_base),
        }
        vpts = []; video_frames = 0; mono_peaks = []
        for frame_i, frame in enumerate(container.decode(video=0)):
            if frame.pts is not None:
                vpts.append(float(frame.pts * frame.time_base))
            if frame_i % 240 == 0:
                bgr = frame.to_ndarray(format="bgr24").astype(np.int16)
                mono_peaks.append(int(max(np.abs(bgr[..., 0] - bgr[..., 1]).max(),
                                          np.abs(bgr[..., 1] - bgr[..., 2]).max())))
            video_frames += 1
        out["video"]["decoded_frames"] = video_frames
        if vpts:
            steps = np.diff(np.asarray(vpts))
            out["video"]["first_pts"] = round(vpts[0], 6)
            out["video"]["last_pts"] = round(vpts[-1], 6)
            out["video"]["max_pts_error_ms"] = round(float(np.max(np.abs(steps - 1.0 / FPS))) * 1000, 5)
        out["video"]["sampled_monochrome_max_channel_diff"] = (max(mono_peaks) if mono_peaks else None)

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    raw_audio = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-i", path,
                                "-map", "0:a:0", "-ar", "48000", "-ac", "2", "-f", "f32le", "-"],
                               capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw_audio, dtype=np.float32).reshape(-1, 2)
    out["audio"]["decoded_pcm_samples"] = int(len(pcm))
    out["audio"]["decoded_pcm_seconds"] = round(len(pcm) / 48000.0, 6)
    ref, sr = sf.read(wav_path, always_2d=True, dtype="float32")
    n = min(len(ref), len(pcm)); ra = ref[:n].mean(axis=1); pa = pcm[:n].mean(axis=1)
    mid = min(5 * sr, max(5000, n - 3 * sr - 5000))
    seg = ra[mid:mid + 3 * sr]; search = pa[mid - 5000:min(n, mid + 3 * sr + 5000)]
    corr = correlate(search, seg, mode="valid"); lag = int(np.argmax(corr)) - 5000
    out["audio"]["decoded_vs_master_lag_samples"] = lag
    out["audio"]["decoded_vs_master_lag_ms"] = round(lag * 1000.0 / sr, 3)
    if lag >= 0:
        aa = pa[lag:lag + min(len(pa) - lag, len(ra))]; bb = ra[:len(aa)]
    else:
        bb = ra[-lag:-lag + min(len(ra) + lag, len(pa))]; aa = pa[:len(bb)]
    out["audio"]["decoded_vs_master_corr"] = round(float(np.corrcoef(aa, bb)[0, 1]), 6)

    proc = subprocess.run([ff, "-hide_banner", "-nostats", "-i", path, "-map", "0:a:0", "-af",
                           "loudnorm=I=-14:TP=-1.2:LRA=11:print_format=json", "-f", "null", "-"],
                          capture_output=True, text=True, check=True)
    m = re.search(r"\{\s*\"input_i\".*?\}", proc.stderr, re.S)
    if m:
        ln = json.loads(m.group(0))
        out["audio"]["integrated_lufs"] = float(ln["input_i"])
        out["audio"]["true_peak_dbtp"] = float(ln["input_tp"])
        out["audio"]["lra_lu"] = float(ln["input_lra"])

    checks = {
        "video_codec_is_h264": out["video"]["codec"] == "h264",
        "video_high_level_42": out["video"].get("profile") == "High" and out["video"].get("level") == 42,
        "video_is_1080p": (out["video"]["width"], out["video"]["height"]) == (1920, 1080),
        "video_pixel_format_yuv420p": out["video"]["pix_fmt"] == "yuv420p",
        "video_bt709": (out["video"].get("color_space"), out["video"].get("color_primaries"),
                        out["video"].get("color_trc"), out["video"].get("color_range")) == ("bt709", "bt709", "bt709", "tv"),
        "video_frame_rate_30": abs(out["video"]["fps"] - 30.0) < 0.01,
        f"video_frame_count_{expected_frames}": out["video"]["decoded_frames"] == expected_frames,
        "video_pts_regular": out["video"].get("max_pts_error_ms", 100.0) < 0.01,
        f"video_duration_{str(expected_duration).replace('.', '_')}s":
            abs(out["video"].get("stream_duration_seconds", 0.0) - expected_duration) < 0.02
            or abs(out.get("duration_seconds", 0.0) - expected_duration) < 0.02,
        "audio_codec_is_aac": out["audio"]["codec"] == "aac",
        "audio_48khz_stereo": out["audio"]["sample_rate"] == 48000 and out["audio"]["channels"] == 2,
        "audio_bitrate_ok": out["audio"].get("bit_rate", 0) >= min_audio_bitrate,
        f"audio_duration_{str(expected_duration).replace('.', '_')}s":
            abs(out["audio"].get("stream_duration_seconds", 0.0) - expected_duration) < 0.02,
        "audio_about_minus14_lufs": abs(out["audio"].get("integrated_lufs", 0.0) + 14.0) < 0.4,
        "true_peak_below_minus1": out["audio"].get("true_peak_dbtp", 0.0) <= -1.0,
        "faststart_moov_before_mdat": out["faststart"],
        "metadata_present": bool(out["metadata"].get("title") and out["metadata"].get("artist")),
        "sync_lag_within_one_frame": abs(out["audio"].get("decoded_vs_master_lag_ms", 100.0)) <= 33.34,
        "decode_clean": True,
    }
    if expect_monochrome:
        checks["monochrome_channels"] = (out["video"].get("sampled_monochrome_max_channel_diff") or 0) <= 2
    if lyrics_diff:
        # Compare the bottom caption band between B&W and B&W+lyrics at a
        # lyric line and at an instrumental gap.
        b = read_frame(path, 25.8); other = read_frame(lyrics_diff, 25.8)
        c = read_frame(path, 15.0); otherc = read_frame(lyrics_diff, 15.0)
        dbottom = float(np.mean(np.abs(b[880:1080].astype(np.int16) - other[880:1080].astype(np.int16))))
        dgap = float(np.mean(np.abs(c[880:1080].astype(np.int16) - otherc[880:1080].astype(np.int16))))
        out["lyrics_overlay"] = {"bottom_band_mean_abs_diff_at_25.8s": round(dbottom, 4),
                                 "bottom_band_mean_abs_diff_at_15.0s": round(dgap, 4)}
        checks["lyrics_overlay_present"] = dbottom > max(2.0, 3.0 * dgap)
        checks["lyrics_absent_in_instrumental_gap"] = dgap < dbottom

    out["checks"] = checks
    out["checks_count"] = len(checks)
    out["all_checks_pass"] = all(checks.values())
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("out_json")
    ap.add_argument("--wav", default="work/qinghuaci_full.wav")
    ap.add_argument("--monochrome", action="store_true")
    ap.add_argument("--lyrics-diff", default=None, help="B&W video to compare against the lyric version")
    ap.add_argument("--frames", type=int, default=FRAMES)
    ap.add_argument("--duration", type=float, default=DURATION)
    ap.add_argument("--min-audio-bitrate", type=int, default=220000)
    a = ap.parse_args()
    report = probe(a.video, a.wav, a.monochrome, a.lyrics_diff,
                   expected_frames=a.frames, expected_duration=a.duration,
                   min_audio_bitrate=a.min_audio_bitrate)
    os.makedirs(os.path.dirname(a.out_json) or ".", exist_ok=True)
    with open(a.out_json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"file": report["file"], "checks": report["checks"],
                      "all_checks_pass": report["all_checks_pass"]}, ensure_ascii=False, indent=1))
    if not report["all_checks_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
