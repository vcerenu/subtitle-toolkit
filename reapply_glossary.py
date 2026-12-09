#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reapply glossary/corrections to subtitles that were already translated:

  1) apply corrections.txt
  2) replace terms that are still in the source language using glossary.txt
  3) fix articles/gender (Spanish only), spacing and punctuation
  4) regenerate the .ass file with the style/position of the original subtitle

A backup of every SRT is kept in the "srt_backup" folder.

Usage:
    python reapply_glossary.py
    python reapply_glossary.py --folder "C:\\path"
    python reapply_glossary.py --no-backup
    python reapply_glossary.py --to pt
"""

import argparse
import re
import shutil
import sys
from pathlib import Path

import mkv2subs


def apply_glossary(text, pairs):
    for src, dst in pairs:
        if not src or src.lower() == dst.lower():
            continue
        pat = r"(?<![\w'])" + re.escape(src) + r"(?![\w'])"
        text = re.sub(pat, lambda m: dst, text, flags=re.I)
    return text


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser(
        description="Reapply the glossary and corrections to existing translated SRT files.")
    ap.add_argument("--folder", dest="folder",
                    default=str(Path(__file__).resolve().parent),
                    help="folder with the videos and subtitles (default: script folder)")
    ap.add_argument("--to", "--target", dest="target", default=None,
                    help="language of the translated subtitles: es, pt... "
                         "(default: languages.txt, then es)")
    ap.add_argument("--suffix", dest="suffix", default=None,
                    help="SRT suffix (default: .es, .pt... from --to)")
    ap.add_argument("--no-backup", dest="no_backup",
                    action="store_true",
                    help="do not copy the SRT files to srt_backup")
    args = ap.parse_args()

    folder = Path(args.folder).expanduser().resolve()
    cfg = mkv2subs.load_idiomas(mkv2subs.find_config(folder, "languages.txt", "idiomas.txt"))
    if not cfg:
        cfg = mkv2subs.load_idiomas(
            mkv2subs.find_config(Path(__file__).parent, "languages.txt", "idiomas.txt"))
    destino = args.target or cfg.get("destino") or cfg.get("target") or "es"
    code = mkv2subs.short_code(destino)
    suffix = args.suffix or ("." + code)

    glossary = mkv2subs.Glossary.load(
        mkv2subs.find_config(folder, "glossary.txt", "glosario.txt"))
    fixes = mkv2subs.load_fixes([
        mkv2subs.find_config(folder, "corrections.txt", "correcciones.txt")])
    print(f"glossary: {len(glossary.pairs)} terms")
    print(f"corrections: {len(fixes)} rules")
    print(f"target language: {destino}   suffix: {suffix}\n")
    n_names = mkv2subs.load_person_names(
        mkv2subs.find_config(folder, "names.txt", "nombres.txt"))
    if n_names:
        print(f"names: {n_names} names\n")

    backup_dir = folder / "srt_backup"
    if not args.no_backup:
        backup_dir.mkdir(exist_ok=True)

    files = sorted(folder.glob(f"*{suffix}.srt"))
    total = changed_total = 0
    for srt in files:
        total += 1
        rows = mkv2subs.parse_srt(srt)
        if not rows:
            print(f"[EMPTY] {srt.name}")
            continue

        if not args.no_backup:
            dst = backup_dir / srt.name
            if not dst.exists():
                shutil.copy2(srt, dst)

        new_rows = []
        changed = 0
        for start, end, text in rows:
            new = mkv2subs.apply_fixes(text, fixes)
            new = apply_glossary(new, glossary.pairs)
            new = mkv2subs.apply_fixes(new, fixes)
            new = mkv2subs.polish_text(new, code)
            # reordering possessives can expose source-language words again
            new = apply_glossary(new, glossary.pairs)
            new = mkv2subs.polish_text(new, code)
            if new != text:
                changed += 1
            new_rows.append((start, end, new))

        mkv2subs.write_srt(srt, new_rows)

        ass = srt.with_suffix(".ass")
        if ass.is_file():
            header = mkv2subs.read_ass_header(ass)
            style = mkv2subs.pick_dialogue_style(ass)
            layout = mkv2subs.ass_layout(ass)
        else:
            header, style, layout = "", "Default", {}
        mkv2subs.write_ass(ass, new_rows, header, style, layout)

        print(f"OK  {srt.name}  ({len(new_rows)} lines, {changed} changed)")
        changed_total += changed

    print("\n" + "=" * 60)
    print(f"  SRT processed : {total}")
    print(f"  Lines changed : {changed_total}")
    print("=" * 60)


if __name__ == "__main__":
    main()
