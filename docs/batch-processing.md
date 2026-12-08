# Batch processing

`process_all.cmd` processes every `.mkv` in its folder. It is a Windows wrapper
around `mkv2subs.py`.

## Usage

```bat
process_all.cmd
process_all.cmd --force
process_all.cmd --mux
process_all.cmd --lang zh --to es
process_all.cmd --force --mux --to pt
process_all.cmd --workers 2 --retries 5
```

| Option | Effect |
|---|---|
| `--force` | Redo videos that already have a translation. |
| `--mux` | Also create `<video>.<target>.mkv` for each video. |
| `--lang X` | Source language for this run. |
| `--to Y` | Target language for this run. |
| other options | Forwarded to `mkv2subs.py` (`--workers`, `--retries`, `--max-failures`, `--stream`...). |

## What counts as already translated

A video is skipped when **any** file matching `<name>.*.srt` exists.

Examples:

- `Episode 01.es.srt` -> skipped
- `Episode 01.pt.srt` -> skipped
- `Episode 01.en.srt` -> skipped

This makes the batch language-agnostic: if you already translated an episode to
Spanish, it will not translate it again to Portuguese unless you use `--force`.

## Muxed outputs are skipped

Files created by `--mux` have an extra language suffix:

```
Episode 01.es.mkv
Episode 01.pt.mkv
```

The batch recognises the common language suffixes and skips them, so it does not
try to translate its own output. To avoid skipping an original file that happens
to end in a language code (`Show.EN.mkv`, `Show.PT.mkv`), the skip only applies
when the base video (`Episode 01.mkv`) is still next to the muxed file. If you
deleted the original, the muxed file is processed normally.

## Missing `.ass` files

Before processing, the batch runs `convert_to_ass.py` once to create any `.ass`
files that are missing for existing SRT files. This repairs a folder where the
SRT files exist but the ASS files were deleted.

## Translation API failure

If the selected engine stops responding or rejects the key:

- `mkv2subs.py` aborts without writing a partial SRT and exits with code `3`.
- The batch stops immediately.
- Episodes already finished are kept.
- Run the batch again later; it will skip the finished ones and continue.

This is deliberate. The alternative would be to save English text as if it were
the translation.

If you prefer the old tolerant behaviour, pass:

```bat
process_all.cmd --max-failures 0
```

Failed lines then keep the original text and the run continues. Use this only
when you accept untranslated lines.

## Per-file errors

A file that fails for another reason (no subtitle track, no dialogue, bad track)
is counted as an error and the batch continues with the next file.

## Summary

At the end:

```
============================================================
 SUMMARY
   MKV found      : 24
   Processed      : 23
   Skipped        : 1
   With errors    : 0
============================================================
```

## Naming rules

| Input | Output (target `es`) |
|---|---|
| `Episode 01.mkv` | `Episode 01.es.srt`, `Episode 01.es.ass` |
| `Episode 01.mkv` + `--mux` | plus `Episode 01.es.mkv` |
| `Episode 01 (END).mkv` | `Episode 01 (END).es.srt` |

Names with parentheses, spaces, brackets and dots are handled. The batch uses
delayed expansion so names containing `(`, `)` and `!` do not break the loop.

## Running on Linux/macOS

Use a shell loop:

```bash
for f in *.mkv; do
  case "$f" in
    *.es.mkv|*.pt.mkv|*.en.mkv) continue ;;
  esac
  python mkv2subs.py "$f" --lang en --to es
done
```

Or run `mkv2subs.py` once per file from your own script.
