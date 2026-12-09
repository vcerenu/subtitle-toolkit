# `convert_to_ass.py`

Rebuilds `.ass` files from existing `.srt` files using the styles, margins and
per-line formatting of the original subtitle track in the MKV. The text is not
modified.

Use it when:

- the `.ass` files were deleted
- you changed the target language
- you want to rebuild the ASS after editing an SRT by hand
- you changed the original MKV and want the new style

## Synopsis

```bash
python convert_to_ass.py [FOLDER] [options]
```

`FOLDER` defaults to the script folder.

## Options

| Option | Default | Description |
|---|---|---|
| `FOLDER` | script folder | Folder with the videos and subtitles. |
| `--lang`, `--source-lang` | `languages.txt`, then `en` | Language of the original subtitle track. |
| `--to`, `--target` | `languages.txt`, then `es` | Language of the translated SRT files. |
| `--suffix` | from `--to` | SRT suffix to convert. |
| `--stream N` | auto | Track index to copy the style from. |
| `--track-title TEXT` | auto | Track title to copy the style from. |
| `--force` | off | Rebuild `.ass` files that already exist. |
| `-h`, `--help` | - | Show help. |

## Examples

Convert all Spanish SRT files in the script folder:

```bash
python convert_to_ass.py
```

Convert another folder:

```bash
python convert_to_ass.py "D:\Series\My Show"
```

Convert Portuguese subtitles:

```bash
python convert_to_ass.py --to pt
```

Rebuild every ASS even if it exists:

```bash
python convert_to_ass.py --force
```

Copy the style from a specific track:

```bash
python convert_to_ass.py --stream 2
```

## How it works

For each `*<suffix>.srt`:

1. Finds the matching `.mkv` (`<name>.mkv`).
2. Probes its subtitle tracks.
3. Chooses a track with the same rules as `mkv2subs.py` (stream, title, language,
   dialogue preference).
4. Extracts the track to a temporary ASS.
5. Reads its header and the per-cue layout (style, margins, leading tags).
6. Writes `<name>.<suffix>.ass` with the SRT text and that layout.

## Output

```
OK -> Episode 01.es.ass  (style Default, 412 lines, track #2)

============================================================
  SRT found     : 24
  Converted     : 24
  Skipped       : 0
  With errors   : 0
============================================================
```

## Notes

- It does not translate and does not change the SRT.
- If the MKV is missing, the SRT is reported as `[NO MKV]` and skipped.
- If the original track is SRT (no style), a fallback style sized to the video is
  generated.
- `--force` is required to overwrite existing ASS files.
