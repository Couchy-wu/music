#!/usr/bin/env python3
"""Extract the timed lyrics embedded in the supplied Qinghuaci MP3.

The TEXT frame is a GBK LRC stored in a Latin-1 Python string; decode it and
write both a machine-readable JSON timeline and a styled ASS overlay used by
ffmpeg for the monochrome-with-lyrics video.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from mutagen.id3 import ID3

STAMP = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)")


def timestamp(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--json", default="analysis/qinghuaci_full_lyrics.json")
    ap.add_argument("--ass", default="analysis/qinghuaci_full_lyrics.ass")
    ap.add_argument("--duration", type=float, default=237.2)
    ap.add_argument("--title", default="周杰伦 · 青花瓷")
    ap.add_argument("--credits", default="词 方文山    ·    曲 周杰伦    ·    编曲 钟兴民")
    ap.add_argument("--fs-start", type=int, default=52,
                    help="font size at the start of each lyric line")
    ap.add_argument("--fs-end", type=int, default=80,
                    help="font size at the end of each lyric line (progress cue)")
    ap.add_argument("--mode", choices=("char", "line"), default="char",
                    help="char: each sung character grows and stays big; line: whole line grows")
    args = ap.parse_args()

    raw = ID3(args.input)["TEXT"].text[0]
    lrc = raw.encode("latin1").decode("gb18030")
    parsed = []
    for line in lrc.splitlines():
        m = STAMP.match(line.strip())
        if m:
            parsed.append((int(m.group(1)) * 60 + float(m.group(2)), m.group(3).strip()))

    # Intro metadata from the LRC (title / writer / composer / arranger) is
    # not a sung lyric; keep it as a small persistent header instead.
    def is_credit(text: str) -> bool:
        return (text.startswith(("词：", "曲：", "编曲："))
                or "Jay Chou" in text or text.startswith("青花瓷 -"))

    lyrics = [(t, s) for t, s in parsed if not is_credit(s) and s]
    out = []
    for i, (start, text) in enumerate(lyrics):
        nxt = lyrics[i + 1][0] if i + 1 < len(lyrics) else args.duration
        # LRC has only start stamps.  Hold a line naturally for its text
        # length, but never across a long instrumental gap or the next line.
        hold = max(3.0, min(6.5, 0.50 * len(text)))
        end = min(nxt - 0.18, start + hold, args.duration)
        if end <= start:
            end = start + 1.0
        out.append({"start": round(start, 2), "end": round(end, 2),
                    "text": text, "next_start": round(nxt, 2)})
    Path(args.json).write_text(json.dumps({
        "source": str(args.input),
        "source_tag": "ID3 TEXT (LRC)",
        "decode": "latin-1 bytes -> GBK/GB18030",
        "duration": args.duration,
        "lyric_count": len(out),
        "lines": out,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    head = """[Script Info]
Title: 青花瓷 歌词
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Lyric,Songti SC,62,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,2.0,0,1,3.2,2.0,2,80,80,84,1
Style: Header,Songti SC,34,&H00F2F2F2,&H000000FF,&H00101010,&H80000000,0,0,0,0,100,100,3.0,0,1,1.0,0,7,92,92,58,1
Style: HeaderSmall,Songti SC,20,&H00C8C8C8,&H000000FF,&H00101010,&H80000000,0,0,0,0,100,100,1.5,0,1,0.5,0,7,94,94,104,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows = [head]
    rows.append(f"Dialogue: 0,{timestamp(0.0)},{timestamp(args.duration)},Header,,0,0,0,,{{\\fad(600,600)}}{args.title}\n")
    rows.append(f"Dialogue: 0,{timestamp(0.0)},{timestamp(args.duration)},HeaderSmall,,0,0,0,,{{\\fad(600,600)}}{args.credits}\n")
    for row in out:
        dur_ms = int(round((row["end"] - row["start"]) * 1000))
        if args.mode == "line":
            body = ("{\\fs" + str(args.fs_start) + "\\t(0," + str(dur_ms) + ",\\fs" +
                    str(args.fs_end) + ")\\fad(220,260)}" + row["text"])
        else:
            # The embedded LRC only has line timestamps.  Split the visible
            # line duration evenly over its characters: once a character is
            # reached it grows from fs-start to fs-end and then stays big,
            # so the whole line is large by the time the line ends.
            text = row["text"]
            n = max(1, len(text))
            # Finish the last character growth ~0.2 s before the fade-out
            # starts, so the "whole line large" state is actually visible.
            span_ms = max(500, dur_ms - 500)
            step = span_ms / n
            grow = max(80, min(190, int(round(step * 0.55))))
            parts = ["{\\fad(220,260)}"]
            for i, ch in enumerate(text):
                t0 = int(round(i * step))
                t1 = min(dur_ms, t0 + grow)
                parts.append("{\\fs" + str(args.fs_start) + "\\t(" + str(t0) + "," +
                             str(t1) + ",\\fs" + str(args.fs_end) + ")}" + ch)
            body = "".join(parts)
        rows.append(
            "Dialogue: 0," + timestamp(row['start']) + "," +
            timestamp(row['end']) + ",Lyric,,0,0,0,," + body + "\n")
    Path(args.ass).write_text("".join(rows), encoding="utf-8")
    print(f"[lyrics] {len(out)} timed lines -> {args.json} / {args.ass}")


if __name__ == "__main__":
    main()
