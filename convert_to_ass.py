#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convert translated .srt files to .ass using the same style and position as the
original subtitle track inside the MKV.

This keeps the translation just below the burned-in Chinese text, exactly
where the original subtitle was, instead of overlapping it.

Usage:
    python convert_to_ass.py                  # the script folder
    python convert_to_ass.py "C:\\path"        # another folder
    python convert_to_ass.py --force          # rebuild existing .ass files
    python convert_to_ass.py --lang zh --to es
"""

import argparse
import sys
import tempfile
from pathlib import Path

import mkv2subs


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser(
        description="Convert translated SRT files to .ass using the MKV subtitle style.")
    ap.add_argument("folder", nargs="?", default=str(Path(__file__).resolve().parent),
                    help="folder with the videos and subtitles (default: script folder)")
    ap.add_argument("--lang", "--source-lang", dest="lang", default=None,
                    help="language of the original subtitle track: en, eng, English... "
                         "(default: languages.txt, then en)")
    ap.add_argument("--to", "--target", dest="target", default=None,
                    help="language of the translated subtitles: es, pt... "
                         "(default: languages.txt, then es)")
    ap.add_argument("--suffix", dest="suffix", default=None,
                    help="SRT suffix (default: .es, .pt... from --to)")
    ap.add_argument("--stream", type=int, default=None,
                    help="absolute index of the subtitle track to copy the style from")
    ap.add_argument("--track-title", metavar="TEXT", default=None,
                    help="use the subtitle track whose title contains TEXT")
    ap.add_argument("--force", dest="force", action="store_true",
                    help="rebuild .ass files that already exist")
    args = ap.parse_args()

    folder = Path(args.folder).expanduser().resolve()
    cfg = mkv2subs.load_idiomas(mkv2subs.find_config(folder, "languages.txt", "idiomas.txt"))
    if not cfg:
        cfg = mkv2subs.load_idiomas(
            mkv2subs.find_config(Path(__file__).parent, "languages.txt", "idiomas.txt"))
    origen = args.lang or cfg.get("origen") or cfg.get("source") or "en"
    destino = args.target or cfg.get("destino") or cfg.get("target") or "es"
    suffix = args.suffix or ("." + mkv2subs.short_code(destino))

    ffmpeg = mkv2subs.find_ffmpeg()
    print(f"ffmpeg: {ffmpeg}")
    print(f"folder: {folder}")
    print(f"language: {origen} -> {destino}   suffix: {suffix}\n")

    total = done = skipped = errors = 0
    for srt in sorted(folder.glob(f"*{suffix}.srt")):
        total += 1
        base = srt.name[:-len(suffix + ".srt")]
        video = folder / (base + ".mkv")
        out = srt.with_suffix(".ass")

        if not video.is_file():
            print(f"[NO MKV] {srt.name}")
            errors += 1
            continue
        if out.exists() and not args.force:
            print(f"[SKIPPED] {out.name}")
            skipped += 1
            continue

        try:
            subs = mkv2subs.probe_subtitles(ffmpeg, str(video))
            if not subs:
                raise RuntimeError("the MKV has no subtitle tracks")
            chosen = mkv2subs.choose_track(
                ffmpeg, str(video), subs, stream=args.stream, lang=origen,
                track_title=args.track_title)

            with tempfile.TemporaryDirectory() as td:
                tmp = Path(td) / "sub.ass"
                mkv2subs.run(
                    [ffmpeg, "-y", "-v", "error", "-i", str(video),
                     "-map", f"0:{chosen['index']}", "-c:s", "ass", "-f", "ass", str(tmp)],
                    check=True,
                )
                header = mkv2subs.read_ass_header(tmp)
                style = mkv2subs.pick_dialogue_style(tmp)

            rows = mkv2subs.parse_srt(srt)
            if not rows:
                raise RuntimeError("the SRT has no dialogue lines")
            mkv2subs.write_ass(out, rows, header, style)
            print(f"OK -> {out.name}  (style {style}, {len(rows)} lines, "
                  f"track #{chosen['index']})")
            done += 1
        except Exception as e:
            print(f"[ERROR] {srt.name}: {e}")
            errors += 1

    print("\n" + "=" * 60)
    print(f"  SRT found     : {total}")
    print(f"  Converted     : {done}")
    print(f"  Skipped       : {skipped}")
    print(f"  With errors   : {errors}")
    print("=" * 60)


if __name__ == "__main__":
    main()
