# `mkv2subs.py`

Main engine. Reads the subtitle track inside an MKV, translates it, and writes a
translated SRT plus an ASS that keeps the original formatting (header and, per
line, style, margins and position tags).

## Synopsis

```bash
python mkv2subs.py VIDEO [options]
```

`VIDEO` is an `.mkv` (or `.mp4`) file.

## Options

| Option | Type | Default | Description |
|---|---|---|---|
| `VIDEO` | path | required | Video file to process. |
| `--mux` | flag | off | Create `<video>.<target>.mkv` with the new subtitle inside. |
| `--stream N` | integer | auto | Absolute subtitle track index (the `#N` from `--list-tracks`). |
| `--track-title TEXT` | text | auto | Use the track whose title contains `TEXT` (case-insensitive). |
| `--list-tracks` | flag | off | List the subtitle tracks and exit. |
| `--lang`, `--source-lang` | code/name | `languages.txt`, then `en` | Source subtitle language. |
| `--to`, `--target-lang` | code/name | `languages.txt`, then `es` | Target language. |
| `-o`, `--output` | path | `<video>.<target>.srt` | Output SRT path. |
| `--glossary` | path | `glossary.txt` | Glossary file. |
| `--fix`, `--corrections` | path | `corrections.txt` | Corrections file. |
| `--workers N` | integer | `3` | Simultaneous translation requests. |
| `--retries N` | integer | `4` | Attempts per sentence. |
| `--max-failures N` | integer | `6` | Abort after N consecutive API failures. `0` never aborts. |
| `-h`, `--help` | flag | - | Show help and exit. |

## Environment variables

| Variable | Values | Default | Description |
|---|---|---|---|
| `TRANSLATE_ENGINE` | `GT`, `LT`, `DLA`, `CTA` | `GT` | Translation service. |
| `TRANSLATE_API_KEY` | key | empty | Required for `DLA` and `CTA`; optional for `LT`. |
| `TRANSLATE_URL` | URL | engine default | Override the service URL. |

See [../translation-engines.md](../translation-engines.md).

## Examples

Basic run, languages from `languages.txt`:

```bash
python mkv2subs.py "Episode 01.mkv"
```

Force languages for one run:

```bash
python mkv2subs.py "Episode 01.mkv" --lang zh --to es
```

List tracks:

```bash
python mkv2subs.py "Episode 01.mkv" --list-tracks
```

Use a specific track:

```bash
python mkv2subs.py "Episode 01.mkv" --stream 2
python mkv2subs.py "Episode 01.mkv" --track-title "English"
```

Translate to Portuguese and mux:

```bash
python mkv2subs.py "Episode 01.mkv" --to pt --mux
```

Custom output name:

```bash
python mkv2subs.py "Episode 01.mkv" -o "Episode 01.spanish.srt"
```

Slow down the API requests:

```bash
python mkv2subs.py "Episode 01.mkv" --workers 1 --retries 6
```

Tolerant mode (keep failed lines in the source language):

```bash
python mkv2subs.py "Episode 01.mkv" --max-failures 0
```

Use DeepL or Google Cloud Translation:

```bash
TRANSLATE_ENGINE=DLA TRANSLATE_API_KEY=your-key python mkv2subs.py "Episode 01.mkv"
TRANSLATE_ENGINE=CTA TRANSLATE_API_KEY=your-key python mkv2subs.py "Episode 01.mkv"
```

Self-hosted LibreTranslate:

```bash
TRANSLATE_ENGINE=LT TRANSLATE_URL=http://127.0.0.1:5000/translate python mkv2subs.py "Episode 01.mkv"
```

## What it does

1. Finds ffmpeg.
2. Reads `languages.txt` (video folder, then script folder).
3. Probes the subtitle tracks.
4. Chooses a track (see below).
5. Extracts it to ASS or SRT.
6. Removes noise: empty cues, vector drawings, duplicate repetitions, and
   Chinese-only cues when the source is English.
7. Groups lines into sentences.
8. Protects glossary terms and names with placeholders.
9. Translates sentence by sentence with retries.
10. Restores terms, applies corrections and polishes punctuation.
11. Writes the SRT.
12. Writes the ASS with the original header and, per line, its style, margins and
    leading tags.
13. Optionally muxes the ASS into a new MKV.

## Track selection

Priority:

1. `--stream N`
2. `--track-title TEXT`
3. First track matching the source language; among several, prefer a full
   dialogue track (ignore signs/songs/forced/SDH/commentary titles), then the
   track with the most cues.
4. Fallback: first subtitle track, with a warning.

See [../track-selection.md](../track-selection.md).

## Configuration precedence

| Setting | Command line | Series file | Script folder | Default |
|---|---|---|---|---|
| Source language | `--lang` | `languages.txt` | `languages.txt` | `en` |
| Target language | `--to` | `languages.txt` | `languages.txt` | `es` |
| Glossary | `--glossary` | `glossary.txt` | `glossary.txt` | none |
| Corrections | `--fix` | `corrections.txt` | `corrections.txt` | none |

Spanish aliases (`idiomas.txt`, `glosario.txt`, `correcciones.txt`,
`nombres.txt`) are also accepted.

## Output

| File | When |
|---|---|
| `<video>.<target>.srt` | Always. |
| `<video>.<target>.ass` | Always. |
| `<video>.<target>.mkv` | Only with `--mux`. |

With `-o custom.srt`, the SRT uses that path and the ASS uses the same stem with
`.ass`.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Success. |
| `1` | File not found, no subtitle tracks, no dialogue, bad track, or another handled error. |
| `2` | Invalid arguments (argparse). |
| `3` | Translation API failure; no partial SRT was written. |

## Notes

- Only text subtitle tracks are supported (ASS, SSA, SRT, mov_text).
- The default `GT` endpoint needs no key but can rate-limit; `DLA` and `CTA`
  need `TRANSLATE_API_KEY`.
- `--max-failures 0` is the old tolerant mode: failed lines keep the source
  text. The default aborts instead, so an untranslated file is never saved as if
  it were the translation.
- Spanish targets get extra grammar polish; other targets get language-neutral
  cleanup only.
- The ASS header is copied from the original track. If the original is SRT, a
  fallback style is generated from the video size.
