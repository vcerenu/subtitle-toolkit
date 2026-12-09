# `reapply_glossary.py`

Reapplies `glossary.txt`, `names.txt` and `corrections.txt` to SRT files that
were already translated, then regenerates their ASS files. It does **not** call
the translation API.

Use it after adding terms, names or corrections. It is the fast way to improve a
whole season without retranslating it.

## Synopsis

```bash
python reapply_glossary.py [options]
```

## Options

| Option | Default | Description |
|---|---|---|
| `--folder` | script folder | Folder with the videos and subtitles. |
| `--to`, `--target` | `languages.txt`, then `es` | Language of the translated subtitles. |
| `--suffix` | from `--to` | SRT suffix to process (`.es`, `.pt`...). |
| `--no-backup` | off | Do not copy SRT files to `srt_backup`. |
| `-h`, `--help` | - | Show help. |

## Examples

Reapply to the current folder, target from `languages.txt`:

```bash
python reapply_glossary.py
```

Reapply to another folder:

```bash
python reapply_glossary.py --folder "D:\Series\My Show"
```

Reapply Portuguese subtitles:

```bash
python reapply_glossary.py --to pt
```

Use a custom suffix:

```bash
python reapply_glossary.py --suffix .pt-br
```

Skip the backup:

```bash
python reapply_glossary.py --no-backup
```

## What it does

For every `*<suffix>.srt` in the folder:

1. Parses the SRT.
2. Applies `corrections.txt`.
3. Applies `glossary.txt` (case-insensitive, whole words).
4. Applies corrections again.
5. Polishes text for the target language (Spanish grammar rules only when the
   target is Spanish).
6. Applies the glossary again, because reordering can expose source words.
7. Writes the SRT.
8. Regenerates the ASS with the existing header and per-line style, margins and
   leading tags, or a fallback style if the ASS does not exist yet.

Before modifying an SRT, a copy is saved in `srt_backup/` (unless
`--no-backup`).

## Configuration lookup

The script looks for:

- `languages.txt` (or `idiomas.txt`)
- `glossary.txt` (or `glosario.txt`)
- `names.txt` (or `nombres.txt`)
- `corrections.txt` (or `correcciones.txt`)

in the target folder first, then in the script folder.

## Output

```
OK  Episode 01.es.srt  (412 lines, 37 changed)

============================================================
  SRT processed : 24
  Lines changed : 891
============================================================
```

## Notes

- It only touches files matching the chosen suffix. `--to pt` processes
  `*.pt.srt`, not `*.es.srt`.
- It does not translate. If a line is still in the source language and is not in
  the glossary, this script will not fix it.
- The backup folder is never overwritten: if a backup already exists, it is
  kept as is.
- Run it after every glossary or correction update; it is cheap.
