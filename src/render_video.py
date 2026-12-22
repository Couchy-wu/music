#!/usr/bin/env python3
"""Render ABYSSAL BLOOM stills or the final H.264/AAC film."""

from __future__ import annotations

import argparse
import concurrent.futures
import multiprocessing as mp
import os
import subprocess
import sys
import time
from pathlib import Path

import cv2
import imageio_ffmpeg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tidal_renderer import DURATION, FPS, H, N_FRAMES, W, TidalRenderer, save_still


_WORKER: TidalRenderer | None = None


def _init_worker() -> None:
    global _WORKER
    cv2.setNumThreads(1)
    _WORKER = TidalRenderer()


def _worker_render(f: int) -> bytes:
    frame = _WORKER.frame(f)
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB).tobytes()


def render_stills(renderer: TidalRenderer, times: list[float], outdir: str) -> None:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    for t in times:
        f = int(round(t * FPS))
        t0 = time.time()
        frame = renderer.frame(f)
        path = out / f"frame_{t:05.2f}s.png"
        save_still(frame, path)
        print(f"[still] {t:5.2f}s  frame {f:4d}  {time.time() - t0:.2f}s  →  {path}")


def render_final(renderer: TidalRenderer | None, out_path: str, crf: int, preset: str,
                 workers: int = 1, limit: int | None = None) -> None:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    audio = str(Path("work") / "climax.wav")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    log_path = Path("work") / "ffmpeg_render.log"
    nframes = N_FRAMES if limit is None else max(1, min(N_FRAMES, limit))
    duration = nframes / FPS
    metadata = [
        "-metadata", "title=極楽浄土 · ABYSSAL BLOOM (Climax Cut)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=ABYSSAL BLOOM — Tidal Frequency Study 01",
        "-metadata", "comment=Audio-reactive 40-second climax cut. Procedural visualiser rendered at 1920x1080 / 30 fps.",
    ]
    cmd = [
        ffmpeg, "-hide_banner", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", audio,
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", (
            "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,"
            "format=yuv420p,"
            "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
        ),
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-profile:v", "high", "-level:v", "4.2",
        "-x264-params", "keyint=60:min-keyint=30:scenecut=0:aq-mode=3",
        "-threads", "4",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-color_range", "tv",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2",
        "-t", f"{duration:.3f}", "-movflags", "+faststart",
        *metadata, str(out),
    ]
    print(f"[encode] ffmpeg → {out}  |  {nframes} frames  |  {workers} render worker(s)", flush=True)
    start = time.time()
    pool = None
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log, stdout=subprocess.DEVNULL)
        try:
            def emit(f: int, rgb: bytes) -> None:
                proc.stdin.write(rgb)
                if f % 30 == 0 or f == nframes - 1:
                    now = time.time()
                    rate = (f + 1) / max(now - start, 1e-6)
                    eta = (nframes - f - 1) / max(rate, 1e-6)
                    print(
                        f"[render] {f + 1:4d}/{nframes}  {100.0 * (f + 1) / nframes:5.1f}%  "
                        f"{rate:4.2f} fps  elapsed {now - start:5.1f}s  eta {eta:5.1f}s",
                        flush=True,
                    )

            if workers > 1:
                ctx = mp.get_context("spawn")
                pool = concurrent.futures.ProcessPoolExecutor(
                    max_workers=workers, mp_context=ctx, initializer=_init_worker
                )
                for f, rgb in enumerate(pool.map(_worker_render, range(nframes), chunksize=2)):
                    emit(f, rgb)
            else:
                local = renderer or TidalRenderer()
                for f in range(nframes):
                    frame = local.frame(f)
                    emit(f, cv2.cvtColor(frame, cv2.COLOR_BGR2RGB).tobytes())
        except BrokenPipeError:
            print("[render] ffmpeg closed the pipe; reading its log…", file=sys.stderr)
        finally:
            if pool is not None:
                pool.shutdown(wait=False, cancel_futures=True)
            if proc.stdin:
                try:
                    proc.stdin.close()
                except BrokenPipeError:
                    pass
            code = proc.wait()
        if code != 0:
            print("[render] ffmpeg failed:", file=sys.stderr)
            print(log_path.read_text(errors="replace")[-4000:], file=sys.stderr)
            raise SystemExit(code)
    print(f"[encode] done in {time.time() - start:.1f}s  →  {out}  ({out.stat().st_size / 1e6:.1f} MB)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stills", nargs="*", type=float, default=None,
                        help="Render representative stills at these times (seconds).")
    parser.add_argument("--outdir", default="previews")
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--output", default="deliverables/gokuraku_jodo_abyssal_bloom_40s_1080p.mp4")
    parser.add_argument("--crf", type=int, default=16)
    parser.add_argument("--preset", default="slow")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None,
                        help="Render only the first N frames (for quick pipeline tests).")
    args = parser.parse_args()
    if not args.stills and not args.render:
        parser.error("Choose --stills ... or --render")
    renderer = TidalRenderer() if (args.stills or args.workers <= 1 or not args.render) else None
    if args.stills:
        render_stills(renderer, args.stills, args.outdir)
    if args.render:
        render_final(renderer, args.output, args.crf, args.preset, args.workers, args.limit)


if __name__ == "__main__":
    main()
