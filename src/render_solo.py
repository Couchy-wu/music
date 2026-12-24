#!/usr/bin/env python3
"""Render the song-neutral Ocean, Spectrum and Glass Orb scenes (stills or MP4)."""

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
from solo_renderer import OceanScene, SpectrumScene, save_still
from glass_renderer import GlassSphereScene
from tidal_renderer import DURATION, FPS, H, N_FRAMES, W


_SCENE = None


def _make_scene(name: str):
    if name == "ocean":
        return OceanScene()
    if name == "spectrum":
        return SpectrumScene()
    if name == "glass":
        return GlassSphereScene()
    if name == "crystal":
        from crystal_scene import CrystalShatterScene
        return CrystalShatterScene()
    if name == "terrain":
        from terrain_scene import TerrainScene
        return TerrainScene()
    if name == "blackhole":
        from blackhole_scene import BlackHoleScene
        return BlackHoleScene()
    if name == "chrome":
        from chrome_scene import LiquidChromeScene
        return LiquidChromeScene()
    if name == "tunnel":
        from tunnel_scene import FeedbackTunnelScene
        return FeedbackTunnelScene()
    if name == "ink":
        from ink_scene import InkSmokeScene
        return InkSmokeScene()
    if name == "voxel":
        from voxel_scene import VoxelPlanetScene
        return VoxelPlanetScene()
    if name == "led":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None)
    if name == "led_bw":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=True)
    if name == "led_bw_lively":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=True, lively_dots=True)
    if name == "led_512":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=False, lively_dots=True, fireflies=True,
                                bars=512)
    if name == "led_bw_512":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=True, lively_dots=True, fireflies=True,
                                bars=512)
    if name == "led_512_rhythm":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=False, lively_dots=True, fireflies=True,
                                bars=512, rhythm_fall=True)
    if name == "led_bw_512_rhythm":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=True, lively_dots=True, fireflies=True,
                                bars=512, rhythm_fall=True)
    if name == "led_256_walk":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=False, lively_dots=True, fireflies=True,
                                bars=256, rhythm_fall=True, walkers=True)
    if name == "led_bw_256_walk":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=True, lively_dots=True, fireflies=True,
                                bars=256, rhythm_fall=True, walkers=True)
    if name == "led_256_dense":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=False, lively_dots=True, fireflies=True,
                                bars=256, rhythm_fall=True, walkers=True,
                                high_density=True)
    if name == "led_bw_256_dense":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=True, lively_dots=True, fireflies=True,
                                bars=256, rhythm_fall=True, walkers=True,
                                high_density=True)
    if name == "led_256_dense_v2":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=False, lively_dots=True, fireflies=True,
                                bars=256, rhythm_fall=True, walkers=True,
                                dense_v2=True)
    if name == "led_bw_256_dense_v2":
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=True, lively_dots=True, fireflies=True,
                                bars=256, rhythm_fall=True, walkers=True,
                                dense_v2=True)
    if name in ("led_256_rainstorm", "led_bw_256_rainstorm"):
        from led_spectrum_scene import LedSpectrumScene
        return LedSpectrumScene(os.environ.get("MUSICVIZ_FEATURES_PATH") or None,
                                monochrome=name == "led_bw_256_rainstorm",
                                lively_dots=True, fireflies=False, bars=256,
                                rhythm_fall=False, walkers=False,
                                dense_v2=False, rainstorm=True)
    raise ValueError(name)


def _init_worker(name: str) -> None:
    global _SCENE
    cv2.setNumThreads(1)
    _SCENE = _make_scene(name)


def _worker_render(f: int) -> bytes:
    return cv2.cvtColor(_SCENE.frame(f), cv2.COLOR_BGR2RGB).tobytes()


DEFAULTS = {
    "ocean": "deliverables/ocean_wave_40s_1080p.mp4",
    "spectrum": "deliverables/spectrum_bars_40s_1080p.mp4",
    "glass": "deliverables/glass_orb_40s_1080p.mp4",
    "crystal": "deliverables/forms/crystal_shatter_40s_1080p.mp4",
    "terrain": "deliverables/forms/fft_terrain_40s_1080p.mp4",
    "blackhole": "deliverables/forms/particle_blackhole_40s_1080p.mp4",
    "chrome": "deliverables/forms/liquid_chrome_40s_1080p.mp4",
    "tunnel": "deliverables/forms/milkdrop_tunnel_40s_1080p.mp4",
    "ink": "deliverables/forms/ink_smoke_40s_1080p.mp4",
    "voxel": "deliverables/forms/voxel_planet_40s_1080p.mp4",
    "led": "deliverables/qinghuaci/qinghuaci_led_spectrum_40s_1080p.mp4",
    "led_bw": "deliverables/qinghuaci/qinghuaci_led_spectrum_bw_40s_1080p.mp4",
    "led_bw_lively": "deliverables/qinghuaci/qinghuaci_led_spectrum_bw_lively_40s_1080p.mp4",
    "led_512": "deliverables/qinghuaci/qinghuaci_led_spectrum_512_40s_1080p.mp4",
    "led_bw_512": "deliverables/qinghuaci/qinghuaci_led_spectrum_bw_512_40s_1080p.mp4",
    "led_512_rhythm": "deliverables/qinghuaci/qinghuaci_led_spectrum_512_rhythm_40s_1080p.mp4",
    "led_bw_512_rhythm": "deliverables/qinghuaci/qinghuaci_led_spectrum_bw_512_rhythm_40s_1080p.mp4",
    "led_256_walk": "deliverables/qinghuaci/qinghuaci_led_spectrum_256_walk_40s_1080p.mp4",
    "led_bw_256_walk": "deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_walk_40s_1080p.mp4",
    "led_256_dense": "deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_40s_1080p.mp4",
    "led_bw_256_dense": "deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_40s_1080p.mp4",
    "led_256_dense_v2": "deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v2_40s_1080p.mp4",
    "led_bw_256_dense_v2": "deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_40s_1080p.mp4",
    "led_256_rainstorm": "deliverables/qinghuaci/qinghuaci_led_spectrum_256_rainstorm_full_1080p.mp4",
    "led_bw_256_rainstorm": "deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_rainstorm_full_1080p.mp4",
}

META = {
    "ocean": [
        "-metadata", "title=OCEAN — Tidal Wave Field (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Clean Scenes",
        "-metadata", "comment=Standalone audio-reactive wave field. No song-branded on-screen elements.",
    ],
    "spectrum": [
        "-metadata", "title=SPECTRUM — 96-Band Frequency Analyser (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Clean Scenes",
        "-metadata", "comment=Standalone audio-reactive spectrum columns. No song-branded on-screen elements.",
    ],
    "glass": [
        "-metadata", "title=GLASS ORB — Audio-Reactive Sphere (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Clean Scenes",
        "-metadata", "comment=Standalone audio-reactive glass sphere. No song-branded on-screen elements.",
    ],
    "crystal": [
        "-metadata", "title=CRYSTAL SHATTER — Beat-Reactive Facets (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Other Forms",
        "-metadata", "comment=Faceted crystal heart that fractures and reassembles with the beat.",
    ],
    "terrain": [
        "-metadata", "title=FFT TERRAIN — Neon Mountain Flight (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Other Forms",
        "-metadata", "comment=Audio-reactive 3D FFT landscape flight.",
    ],
    "blackhole": [
        "-metadata", "title=PARTICLE BLACK HOLE — Accretion Vortex (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Other Forms",
        "-metadata", "comment=Audio-reactive particle accretion disk and event horizon.",
    ],
    "chrome": [
        "-metadata", "title=LIQUID CHROME — Ferrofluid Orb (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Other Forms",
        "-metadata", "comment=Audio-reactive liquid metal orb with spectrum-driven spikes.",
    ],
    "tunnel": [
        "-metadata", "title=MILKDROP TUNNEL — Kaleidoscopic Audio Feedback (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Other Forms",
        "-metadata", "comment=Original procedural feedback-tunnel visualiser inspired by MilkDrop-style workflows.",
    ],
    "ink": [
        "-metadata", "title=INK & SMOKE — Chromatic Curl Flow (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Other Forms",
        "-metadata", "comment=Audio-reactive luminous ink and smoke fluid.",
    ],
    "voxel": [
        "-metadata", "title=VOXEL PLANET — Music-Reactive Block World (40s)",
        "-metadata", "artist=GARNiDELiA",
        "-metadata", "album=Tidal Frequency Study — Other Forms",
        "-metadata", "comment=Procedural voxel planet whose terrain and lights react to the music.",
    ],
    "led": [
        "-metadata", "title=QINGHUACI — LED Spectrum Display (40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=LED-style audio spectrum with glossy reflection; original procedural interpretation.",
    ],
    "led_bw": [
        "-metadata", "title=QINGHUACI — LED Spectrum (Monochrome Projection, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=High-contrast monochrome LED spectrum for black-and-white projection.",
    ],
    "led_bw_lively": [
        "-metadata", "title=QINGHUACI — LED Spectrum (Lively Monochrome, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=Monochrome LED spectrum with animated firefly-like sparkles above the bars.",
    ],
    "led_512": [
        "-metadata", "title=QINGHUACI — LED Spectrum 512 (40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=512-column LED spectrum with lively twinkling dots and random fireflies.",
    ],
    "led_bw_512": [
        "-metadata", "title=QINGHUACI — LED Spectrum 512 (Monochrome, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=512-column monochrome LED spectrum with lively twinkling dots and random fireflies.",
    ],
    "led_512_rhythm": [
        "-metadata", "title=QINGHUACI — LED Spectrum 512 (Rhythmic Falling Sparks, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=512-column colour LED spectrum with randomly falling sparks whose speed follows the beat.",
    ],
    "led_bw_512_rhythm": [
        "-metadata", "title=QINGHUACI — LED Spectrum 512 (Monochrome, Rhythmic Falling Sparks, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=512-column monochrome LED spectrum with randomly falling sparks whose speed follows the beat.",
    ],
    "led_256_walk": [
        "-metadata", "title=QINGHUACI — LED Spectrum 256 (Random Walkers, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=256-column colour LED spectrum with more random falling speeds and beat-linked random-walk fireflies.",
    ],
    "led_bw_256_walk": [
        "-metadata", "title=QINGHUACI — LED Spectrum 256 (Monochrome, Random Walkers, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=256-column monochrome LED spectrum with more random falling speeds and beat-linked random-walk fireflies.",
    ],
    "led_256_dense": [
        "-metadata", "title=QINGHUACI — LED Spectrum 256 (High-Density Treble Sparks, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=256-column colour LED spectrum with treble-driven spark density and beat-linked random-walk fireflies.",
    ],
    "led_bw_256_dense": [
        "-metadata", "title=QINGHUACI — LED Spectrum 256 (Monochrome, High-Density Treble Sparks, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=256-column monochrome LED spectrum with treble-driven spark density and beat-linked random-walk fireflies.",
    ],
    "led_256_dense_v2": [
        "-metadata", "title=QINGHUACI — LED Spectrum 256 (20–100 Treble Sparks per Frame, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=256-column colour LED spectrum with 20–100 new treble sparks per frame, 0.80 high-energy correlation.",
    ],
    "led_bw_256_dense_v2": [
        "-metadata", "title=QINGHUACI — LED Spectrum 256 (Monochrome, 20–100 Treble Sparks per Frame, 40s)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=256-column monochrome LED spectrum with 20–100 new treble sparks per frame, 0.80 high-energy correlation.",
    ],
    "led_256_rainstorm": [
        "-metadata", "title=QINGHUACI — LED Spectrum 256 — Rainstorm",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=Three-layer audio-reactive rainstorm: falling line drops, splash sparks, concentric floor ripples and bass thunder.",
    ],
    "led_bw_256_rainstorm": [
        "-metadata", "title=QINGHUACI — LED Spectrum 256 — Rainstorm (Monochrome)",
        "-metadata", "artist=周杰伦",
        "-metadata", "album=Qinghuaci — LED Spectrum Study",
        "-metadata", "comment=Three-layer audio-reactive monochrome rainstorm: falling line drops, splash sparks, concentric floor ripples and bass thunder.",
    ],
}


def render_stills(scene, times, outdir):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    for t in times:
        f = int(round(t * FPS))
        t0 = time.time()
        frame = scene.frame(f)
        path = out / f"frame_{t:05.2f}s.png"
        save_still(frame, path)
        print(f"[still] {t:5.2f}s frame {f:4d} {time.time() - t0:.2f}s → {path}", flush=True)


def encode(scene_name: str, scene, out_path: str, workers: int, crf: int, preset: str, limit: int | None,
           audio_path: str = "work/climax.wav"):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Use the feature file's actual length (1200 for the 40s clips, 7116 for
    # the full Qinghuaci cut).  Existing 40s renders are unchanged.
    scene_frames = int(getattr(scene, "n_frames", N_FRAMES))
    nframes = scene_frames if limit is None else max(1, min(scene_frames, limit))
    duration = nframes / FPS
    log_path = Path("work") / f"ffmpeg_{scene_name}.log"
    cmd = [
        ffmpeg, "-hide_banner", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", audio_path,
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
        *META[scene_name], str(out),
    ]
    print(f"[encode] {scene_name} → {out} | {nframes} frames | {workers} worker(s)", flush=True)
    start = time.time()
    pool = None
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log, stdout=subprocess.DEVNULL)
        try:
            def emit(f, rgb):
                proc.stdin.write(rgb)
                if f % 30 == 0 or f == nframes - 1:
                    now = time.time()
                    rate = (f + 1) / max(now - start, 1e-6)
                    eta = (nframes - f - 1) / max(rate, 1e-6)
                    print(
                        f"[render] {scene_name} {f + 1:4d}/{nframes} {100.0 * (f + 1) / nframes:5.1f}% "
                        f"{rate:4.2f} fps elapsed {now - start:5.1f}s eta {eta:5.1f}s", flush=True,
                    )

            if workers > 1:
                ctx = mp.get_context("spawn")
                pool = concurrent.futures.ProcessPoolExecutor(
                    max_workers=workers, mp_context=ctx,
                    initializer=_init_worker, initargs=(scene_name,),
                )
                for f, rgb in enumerate(pool.map(_worker_render, range(nframes), chunksize=2)):
                    emit(f, rgb)
            else:
                local = scene or _make_scene(scene_name)
                for f in range(nframes):
                    emit(f, cv2.cvtColor(local.frame(f), cv2.COLOR_BGR2RGB).tobytes())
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
    print(f"[encode] {scene_name} done in {time.time() - start:.1f}s → {out} ({out.stat().st_size / 1e6:.1f} MB)", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--scene",
        choices=["ocean", "spectrum", "glass", "crystal", "terrain", "blackhole", "chrome", "tunnel", "ink", "voxel", "led", "led_bw", "led_bw_lively", "led_512", "led_bw_512", "led_512_rhythm", "led_bw_512_rhythm", "led_256_walk", "led_bw_256_walk", "led_256_dense", "led_bw_256_dense", "led_256_dense_v2", "led_bw_256_dense_v2", "led_256_rainstorm", "led_bw_256_rainstorm"],
        required=True,
    )
    parser.add_argument("--stills", nargs="*", type=float, default=None)
    parser.add_argument("--outdir", default="previews/solo")
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--output", default=None)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--crf", type=int, default=16)
    parser.add_argument("--preset", default="slow")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--features", default=None,
                        help="npz feature file (currently used by the led scene)")
    parser.add_argument("--audio", default=None,
                        help="audio file for muxing (default: work/climax.wav)")
    parser.add_argument("--dense-v2-seed", type=int, default=None,
                        help="override noise seed for dense-v2 spark counts")
    parser.add_argument("--dense-v2-sigma", type=float, default=None,
                        help="override noise sigma for dense-v2 spark counts")
    parser.add_argument("--title", default=None,
                        help="override output title metadata (for other songs)")
    parser.add_argument("--artist", default=None,
                        help="override output artist metadata (for other songs)")
    parser.add_argument("--album", default=None,
                        help="override output album metadata (for other songs)")
    parser.add_argument("--comment", default=None,
                        help="override output comment metadata (for other songs)")
    args = parser.parse_args()
    if not args.stills and not args.render:
        parser.error("Choose --stills ... or --render")
    if args.render and args.scene == "ink" and args.workers > 1:
        print("[render] ink is a stateful feedback scene; using 1 worker.", flush=True)
        args.workers = 1
    if args.scene in ("led", "led_bw", "led_bw_lively", "led_512", "led_bw_512", "led_512_rhythm", "led_bw_512_rhythm", "led_256_walk", "led_bw_256_walk", "led_256_dense", "led_bw_256_dense", "led_256_dense_v2", "led_bw_256_dense_v2", "led_256_rainstorm", "led_bw_256_rainstorm") and not args.features:
        args.features = "work/qinghuaci_features.npz"
    if args.features:
        os.environ["MUSICVIZ_FEATURES_PATH"] = str(Path(args.features).resolve())
    if args.dense_v2_seed is not None:
        os.environ["MUSICVIZ_DENSE_V2_SEED"] = str(args.dense_v2_seed)
    if args.dense_v2_sigma is not None:
        os.environ["MUSICVIZ_DENSE_V2_SIGMA"] = str(args.dense_v2_sigma)
    overrides = {"title": args.title, "artist": args.artist,
                 "album": args.album, "comment": args.comment}
    if any(v is not None for v in overrides.values()):
        kept = []
        seen = set()
        for i in range(0, len(META[args.scene]), 2):
            text = META[args.scene][i + 1]
            key = text.split("=", 1)[0]
            if overrides.get(key) is not None:
                kept.extend(("-metadata", f"{key}={overrides[key]}"))
                seen.add(key)
            else:
                kept.extend(META[args.scene][i:i + 2])
        for key, val in overrides.items():
            if val is not None and key not in seen:
                kept.extend(("-metadata", f"{key}={val}"))
        META[args.scene] = kept
    audio = args.audio or ("work/qinghuaci_climax.wav" if args.scene in ("led", "led_bw", "led_bw_lively", "led_512", "led_bw_512", "led_512_rhythm", "led_bw_512_rhythm", "led_256_walk", "led_bw_256_walk", "led_256_dense", "led_bw_256_dense", "led_256_dense_v2", "led_bw_256_dense_v2", "led_256_rainstorm", "led_bw_256_rainstorm") else "work/climax.wav")
    scene = _make_scene(args.scene)
    if args.stills:
        render_stills(scene, args.stills, args.outdir)
    if args.render:
        encode(args.scene, scene, args.output or DEFAULTS[args.scene], args.workers,
               args.crf, args.preset, args.limit, audio)


if __name__ == "__main__":
    main()
