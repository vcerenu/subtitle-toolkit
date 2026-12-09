# Subtitle Toolkit

Extract the subtitle track of a video, translate it, and get a translated
subtitle back: as a standalone file or embedded in a new MKV.

The toolkit reads the subtitle track already inside the video, translates the
dialogue with the engine you choose, and writes:

- `<video>.<target>.srt` - translated text and timings.
- `<video>.<target>.ass` - the same translation with the original subtitle
  formatting.
- `<video>.<target>.mkv` - optional, with the translated subtitle embedded.

It works with any series and any source/target language that the selected
translation engine supports.

---

## Table of contents

- [What it does](#what-it-does)
- [Output formats](#output-formats)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Repository layout](#repository-layout)
- [How it works](#how-it-works)
- [Translation engines](#translation-engines)
- [Options reference](docs/options-reference.md)
- [Command reference](#command-reference)
  - [`mkv2subs.py`](#mkv2subspy)
  - [`process_all.cmd`](#process_allcmd)
  - [`make_subtitle.cmd`](#make_subtitlecmd)
  - [`reapply_glossary.py`](#reapply_glossarypy)
  - [`convert_to_ass.py`](#convert_to_asspy)
- [Languages](#languages)
- [Configuration files](#configuration-files)
  - [`languages.txt`](#languagestxt)
  - [`glossary.txt`](#glossarytxt)
  - [`names.txt`](#namestxt)
  - [`corrections.txt`](#correctionstxt)
- [Track selection](#track-selection)
- [Output files](#output-files)
- [Batch processing](#batch-processing)
- [Exit codes](#exit-codes)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Limitations](#limitations)
- [Responsible use](#responsible-use)
- [License](#license)

---

## What it does

For every MKV it:

1. Reads the subtitle tracks inside the file.
2. Chooses the track you want (by language, index or title).
3. Extracts the dialogue.
4. Translates it **sentence by sentence**, not line by line, so split lines keep
   their context.
5. Protects character names and glossary terms with placeholders so they are not
   translated.
6. Applies your correction rules.
7. Writes:
   - `<video>.<target>.srt` - plain translated text.
   - `<video>.<target>.ass` - the same text with the original subtitle
     formatting.
8. Optionally embeds the `.ass` into a new MKV.

Example:

```
Episode 01.mkv
  -> Episode 01.es.srt
  -> Episode 01.es.ass
  -> Episode 01.es.mkv     (only with --mux)
```

---

## Output formats

The translation is written in two subtitle formats:

- **`.srt`** - the most portable one: numbered cues with timings and text. It
  stores no styling, so the player chooses the font and the position.
- **`.ass`** - the same cues plus the formatting of the original track. The
  toolkit copies the `[Script Info]` and `[V4+ Styles]` header (resolution,
  fonts, sizes, colours, margins, alignment) and, line by line, reuses the
  style, the margins and the leading formatting tags (italics, top/bottom
  alignment, position) of the original cue.

That is what keeps each translated line looking and sitting where the original
one did. It is useful whenever the source subtitle had a deliberate format or
position (for example, under burned-in text), but it is simply how the `.ass`
output works, not something the tool requires.

Tags that appear in the middle of a line are dropped, because the translated
word order changes; the line keeps its style and margins.

When the source track has no style information (an SRT track, for example), a
neutral style sized to the video is generated.

With `--mux`, the `.ass` is embedded in the new MKV and keeps its formatting.

---

## Requirements

- **Python 3.8 or newer** (3.10+ recommended).
- **ffmpeg**:
  - If `ffmpeg` is in `PATH`, it is used directly.
  - If the `FFMPEG` environment variable points to an executable, that is used.
  - Otherwise the script tries to install `imageio-ffmpeg` automatically.
- **Internet connection**: translation sends the text to the selected engine
  (`GT` by default; see [Translation engines](#translation-engines)).
- **Windows** for the `.cmd` launchers. The Python scripts also run on Linux and
  macOS.

No third-party Python package is required if ffmpeg is already installed.

---

## Installation

```bash
git clone https://github.com/<your-user>/subtitle-toolkit.git
cd subtitle-toolkit
```

Optional, if you do not have ffmpeg:

```bash
python -m pip install imageio-ffmpeg
```

Check that it runs:

```bash
python mkv2subs.py --help
```

On Windows you can simply double-click `process_all.cmd` or drag an MKV onto
`make_subtitle.cmd`.

---

## Quick start

1. Copy the whole folder and rename it after your series.
2. Put the `.mkv` files inside.
3. Open `languages.txt` and set the source and target language:

   ```ini
   source = en
   target = es
   ```

4. Fill `names.txt` with the character names, one per line.
5. Fill `glossary.txt` with sects, techniques, places, items, ranks, etc.
6. Process **one** episode and review it before running the whole batch:

   ```bash
   python mkv2subs.py "Episode 01.mkv"
   ```

   Or on Windows, drag the MKV onto `make_subtitle.cmd`.

7. When the result looks right, process the whole folder:

   ```bat
   process_all.cmd
   ```

8. Open `Episode 01.es.ass` (or `Episode 01.es.mkv` if you used `--mux`) and
   check a few lines.

The glossary and the names list are what separate a good translation from one
with renamed characters. See [`docs/configuration.md`](docs/configuration.md).

---

## Repository layout

```
subtitle-toolkit/
├── mkv2subs.py              Main engine: extract, translate, write SRT + ASS.
├── process_all.cmd          Windows batch: process every MKV in the folder.
├── make_subtitle.cmd        Windows drag-and-drop launcher for one MKV.
├── reapply_glossary.py      Reapply glossary/corrections to existing SRT files.
├── convert_to_ass.py        Rebuild missing .ass files from existing SRT files.
├── languages.txt            Per-series source and target language.
├── glossary.txt             Terms: "Original = Translation".
├── names.txt                Character names, one per line.
├── corrections.txt          Fine fixes: "wrong => correct".
├── requirements.txt         Optional Python dependency.
├── LICENSE                  MIT license.
├── DISCLAIMER.md            Responsible use, services and content copyright.
├── README.md                This file.
└── docs/
    ├── README.md            Documentation index.
    ├── options-reference.md Every option and accepted value in one page.
    ├── translation-engines.md GT, LT, DLA, CTA, keys and terms of use.
    ├── installation.md      Install Python, ffmpeg and the toolkit.
    ├── configuration.md     All configuration files and precedence.
    ├── languages.md         Full language table and examples.
    ├── track-selection.md   How the subtitle track is chosen.
    ├── batch-processing.md  Batch mode, skipping and muxing.
    ├── troubleshooting.md   Common errors and fixes.
    ├── faq.md               Frequently asked questions.
    └── scripts/
        ├── mkv2subs.md      Full CLI reference for the main engine.
        ├── reapply_glossary.md
        └── convert_to_ass.md
```

---

## How it works

### 1. Probe

`ffmpeg -i` is parsed to list the subtitle tracks, their absolute index, codec,
language tag, title and flags (`default`, `forced`).

### 2. Choose a track

Priority:

1. `--stream N` - exact track index.
2. `--track-title TEXT` - first track whose title contains `TEXT`
   (case-insensitive).
3. The first track whose language matches `--lang` / `languages.txt`.
   If several tracks share that language, tracks whose title looks like
   `Signs`, `Songs`, `Lyrics`, `Karaoke`, `Forced`, `SDH`, `CC`,
   `Commentary` or `Notes` are discarded. If more than one remains, the track
   with the most dialogue cues is used.
4. If no track matches the language, the first subtitle track is used and a
   warning is printed.

### 3. Extract and clean

The chosen track is converted to ASS (or SRT) with ffmpeg. Empty cues, vector
drawings and identical repetitions are removed. When the source language is
English, cues that contain only Chinese characters are dropped.

### 4. Group lines into sentences

Machine translators translate each request without context. If a sentence is
split over three cues, translating each cue alone produces broken grammar. The
tool joins the cues that form one sentence, translates the whole sentence, and
then splits the translation back over the same cues with the same timings.

### 5. Protect terms

Every glossary term and character name is replaced by a placeholder before
translation and restored afterwards. This is what keeps `Long Haochen` from
becoming `Long Hao Chen` or being translated as a normal phrase.

### 6. Translate

The text is sent to the engine selected by `TRANSLATE_ENGINE` (see
[Translation engines](#translation-engines)). Each sentence is
retried up to `--retries` times (default 4). If `--max-failures` consecutive
sentences fail (default 6), the run aborts **without writing a partial file**.
With `--max-failures 0`, the old tolerant behaviour is used: failed lines keep
the original text.

### 7. Polish

Spacing and punctuation are normalised. For Spanish targets, additional
article/gender agreement and opening `¿` / `¡` marks are applied. Other
languages only receive language-neutral cleanup.

### 8. Write

- `.srt` with the translated text.
- `.ass` with the original header and, per line, its style, margins and
  position tags, so the translation keeps the source formatting.
- `.mkv` (optional) with the new subtitle embedded at the end.

---

## Translation engines

The text can be sent to four services. Choose one with the `TRANSLATE_ENGINE`
environment variable; the default is `GT`.

| Value | Engine | `TRANSLATE_API_KEY` | Cost | Notes |
|---|---|---|---|---|
| `GT` | Google Translate, unofficial endpoint | Not used | Free | Default; may conflict with Google's terms of service |
| `LT` | LibreTranslate | Optional | Free (self-hosted) | Public instance or `TRANSLATE_URL` |
| `DLA` | DeepL API | **Required** | Free tier + paid | Free keys end in `:fx` |
| `CTA` | Google Cloud Translation API | **Required** | Paid, monthly credit | Official Google API |

```powershell
# Default (GT)
python mkv2subs.py "Episode 01.mkv"

# DeepL
$env:TRANSLATE_ENGINE = "DLA"
$env:TRANSLATE_API_KEY = "your-key"
python mkv2subs.py "Episode 01.mkv" --to pt

# Self-hosted LibreTranslate
$env:TRANSLATE_ENGINE = "LT"
$env:TRANSLATE_URL = "http://127.0.0.1:5000/translate"
python mkv2subs.py "Episode 01.mkv"

# Google Cloud Translation
$env:TRANSLATE_ENGINE = "CTA"
$env:TRANSLATE_API_KEY = "your-google-key"
python mkv2subs.py "Episode 01.mkv"
```

`DLA` and `CTA` stop before reading the video when the key is missing, with a
message telling you to set `TRANSLATE_API_KEY`. `LT` accepts an optional key and
stops with the same kind of message if the instance rejects it. No partial
subtitle is written on failure.

`TRANSLATE_URL` overrides the service URL for self-hosted instances, proxies or
tests. Keys are never written to disk.

Full setup, quotas, privacy and legal notes:
[`docs/translation-engines.md`](docs/translation-engines.md).

---

## Command reference

### `mkv2subs.py`

Main engine. Processes one video.

```bash
python mkv2subs.py "video.mkv" [options]
```

| Option | Type | Default | Description |
|---|---|---|---|
| `video` | path | required | `.mkv` or `.mp4` file. |
| `--mux` | flag | off | Also create `<video>.<target>.mkv` with the new subtitle inside. |
| `--stream N` | integer | auto | Absolute subtitle track index, as shown by `--list-tracks`. |
| `--track-title TEXT` | text | auto | Use the track whose title contains `TEXT` (case-insensitive). |
| `--list-tracks` | flag | off | List the subtitle tracks and exit. |
| `--lang`, `--source-lang` | code/name | `languages.txt`, then `en` | Source subtitle language. |
| `--to`, `--target-lang` | code/name | `languages.txt`, then `es` | Target language. |
| `-o`, `--output` | path | `<video>.<target>.srt` | Output SRT path. |
| `--glossary` | path | `glossary.txt` | Glossary file. |
| `--fix`, `--corrections` | path | `corrections.txt` | Corrections file. |
| `--workers N` | integer | `3` | Simultaneous translation requests. |
| `--retries N` | integer | `4` | Attempts per sentence. |
| `--max-failures N` | integer | `6` | Abort after N consecutive API failures. `0` never aborts and keeps the original text. |
| `-h`, `--help` | flag | - | Show help. |

Examples:

```bash
# Default: languages from languages.txt (en -> es)
python mkv2subs.py "Episode 01.mkv"

# Force languages for this run
python mkv2subs.py "Episode 01.mkv" --lang zh --to es

# See which tracks exist
python mkv2subs.py "Episode 01.mkv" --list-tracks

# Use the second English track (the full dialogue one)
python mkv2subs.py "Episode 01.mkv" --stream 2

# Use a track by title
python mkv2subs.py "Episode 01.mkv" --track-title "English"

# Translate to Portuguese and mux the result
python mkv2subs.py "Episode 01.mkv" --to pt --mux
```

Full reference: [`docs/scripts/mkv2subs.md`](docs/scripts/mkv2subs.md).

---

### `process_all.cmd`

Windows batch runner. Processes every `.mkv` in its folder.

```bat
process_all.cmd [--force] [--mux] [--lang X] [--to Y] [other mkv2subs options]
```

| Option | Description |
|---|---|
| `--force` | Redo videos that already have a translation. |
| `--mux` | Also create `<video>.<target>.mkv` for each video. |
| `--lang X` | Source language for this run. |
| `--to Y` | Target language for this run. |
| any other option | Forwarded to `mkv2subs.py` (`--workers`, `--retries`, `--max-failures`...). |

Behaviour:

- A video is skipped when **any** `<name>.*.srt` already exists.
- Videos created by `--mux` (`name.es.mkv`, `name.pt.mkv`, ...) are skipped while
  the original `name.mkv` is still next to them.
- On translation API failure it stops the batch and keeps finished episodes.
- At the end it prints how many were found, processed, skipped and failed.

Details: [`docs/batch-processing.md`](docs/batch-processing.md).

---

### `make_subtitle.cmd`

Windows drag-and-drop launcher for one video.

- Drag an `.mkv` onto the file.
- Or run it from a console:

  ```bat
  make_subtitle.cmd "video.mkv" --lang zh --to es
  ```

It forwards the first nine arguments to `mkv2subs.py`.

---

### `reapply_glossary.py`

Reapplies `glossary.txt`, `names.txt` and `corrections.txt` to subtitles that
were already translated, then regenerates the `.ass` files. Use it after adding
new terms or corrections; it does **not** call the translation API.

```bash
python reapply_glossary.py [options]
```

| Option | Default | Description |
|---|---|---|
| `--folder` | script folder | Folder with the videos and subtitles. |
| `--to`, `--target` | `languages.txt`, then `es` | Language of the translated subtitles. |
| `--suffix` | from `--to` | SRT suffix to process (`.es`, `.pt`...). |
| `--no-backup` | off | Do not copy the SRT files to `srt_backup`. |

A copy of every SRT is saved in `srt_backup/` before it is modified.

Full reference: [`docs/scripts/reapply_glossary.md`](docs/scripts/reapply_glossary.md).

---

### `convert_to_ass.py`

Rebuilds `.ass` files from existing `.srt` files without touching the text.
Useful if you deleted the `.ass` files or changed the target language.

```bash
python convert_to_ass.py [folder] [options]
```

| Option | Default | Description |
|---|---|---|
| `folder` | script folder | Folder with the videos and subtitles. |
| `--lang`, `--source-lang` | `languages.txt`, then `en` | Language of the original track. |
| `--to`, `--target` | `languages.txt`, then `es` | Language of the translated SRT. |
| `--suffix` | from `--to` | SRT suffix to convert. |
| `--stream N` | auto | Track index to copy the style from. |
| `--track-title TEXT` | auto | Track title to copy the style from. |
| `--force` | off | Rebuild `.ass` files that already exist. |

Full reference: [`docs/scripts/convert_to_ass.md`](docs/scripts/convert_to_ass.md).

---

## Languages

Languages can be written as a 2-letter code, a 3-letter code, or an English or
Spanish name. Matching is case-insensitive.

| Language | 2-letter | 3-letter (MKV) | Also accepted | Output suffix |
|---|---|---|---|---|
| English | `en` | `eng` | `English`, `ingles`, `inglés` | `.en` |
| Spanish | `es` | `spa` | `Spanish`, `espanol`, `español`, `castellano` | `.es` |
| Chinese | `zh` | `chi` | `Chinese`, `zho`, `cmn`, `Mandarin`, `chino` | `.zh` |
| Japanese | `ja` | `jpn` | `Japanese`, `jp`, `japones`, `japonés` | `.ja` |
| Korean | `ko` | `kor` | `Korean`, `coreano` | `.ko` |
| Portuguese | `pt` | `por` | `Portuguese`, `portugues`, `português` | `.pt` |
| French | `fr` | `fre` / `fra` | `French`, `frances`, `francés` | `.fr` |
| German | `de` | `ger` / `deu` | `German`, `aleman`, `alemán` | `.de` |
| Italian | `it` | `ita` | `Italian`, `italiano` | `.it` |
| Russian | `ru` | `rus` | `Russian`, `ruso` | `.ru` |
| Arabic | `ar` | `ara` | `Arabic`, `arabe`, `árabe` | `.ar` |
| Thai | `th` | `tha` | `Thai`, `tailandes`, `tailandés` | `.th` |
| Vietnamese | `vi` | `vie` | `Vietnamese`, `vietnamita` | `.vi` |
| Indonesian | `id` | `ind` | `Indonesian`, `indonesio` | `.id` |
| Malay | `ms` | `may` / `msa` | `Malay`, `malayo` | `.ms` |
| Turkish | `tr` | `tur` | `Turkish`, `turco` | `.tr` |
| Hindi | `hi` | `hin` | `Hindi` | `.hi` |
| Dutch | `nl` | `dut` / `nld` | `Dutch`, `neerlandes`, `neerlandés` | `.nl` |
| Polish | `pl` | `pol` | `Polish`, `polaco` | `.pl` |
| Ukrainian | `uk` | `ukr` | `Ukrainian`, `ucraniano` | `.uk` |

Notes:

- MKV files usually tag tracks with the **3-letter** code. The toolkit normalises
  `en` = `eng` = `English`, so `--lang en` finds an `eng` track.
- The output suffix always comes from the **target** language:
  `--to es` creates `.es.srt` / `.es.ass`, `--to pt` creates `.pt.srt` / `.pt.ass`.
- The muxed track is labelled with the proper 3-letter code and a native language
  name.
- Any other ISO code is passed through unchanged. If the engine does not support it,
  translation will fail and the run will stop.

More: [`docs/languages.md`](docs/languages.md).

---

## Configuration files

All configuration files are optional. They are looked up in this order:

1. The folder that contains the video.
2. The folder that contains the scripts.

Both English and Spanish file names are accepted:

| English name | Spanish alias |
|---|---|
| `languages.txt` | `idiomas.txt` |
| `glossary.txt` | `glosario.txt` |
| `names.txt` | `nombres.txt` |
| `corrections.txt` | `correcciones.txt` |

The English name wins if both exist.

### `languages.txt`

```ini
# Comments start with #
source = en
target = es
```

- `source` / `origen`: language of the subtitle track in the MKV.
- `target` / `destino`: language to translate into.
- Command-line `--lang` and `--to` override the file.
- Defaults if the file is missing: `source = en`, `target = es`.

### `glossary.txt`

```ini
# Original = Translation
Long Haochen = Long Haochen
Cai'er = Cai'er
Burning Legion = Legion Ardiente
Temple of the Assassins = Templo de los Asesinos
```

- One term per line, `Original = Translation`.
- Matching is case-insensitive.
- Longer terms are matched before shorter ones.
- Lines starting with `#` and empty lines are ignored.
- If a name must stay identical, use the same text on both sides.
- The glossary is applied to the **source** text before translation and to the
  translated text when you run `reapply_glossary.py`.

### `names.txt`

```ini
Long Haochen
Cai'er
Li Xin
Sheng Cai'er
```

- One character name per line.
- Lines starting with `#` are ignored.
- Names are protected and articles added by the translator are removed
  (`el Naruto` -> `Naruto`).
- Use `glossary.txt` for sects, places, techniques and items.

### `corrections.txt`

```ini
# wrong text => correct text
el Long Haochen => Long Haochen
los Seis Pasos => las Seis Etapas
Eran salvado => Estamos a salvo
```

- One rule per line, `wrong => correct`.
- Matching is literal and case-sensitive.
- Applied to the translated text before and after the glossary.
- Use it for repeated mistakes that the glossary cannot express: word order,
  gender, punctuation, a bad literal translation.

More: [`docs/configuration.md`](docs/configuration.md).

---

## Track selection

List the tracks first:

```bash
python mkv2subs.py "video.mkv" --list-tracks
```

Example output:

```
subtitle tracks found:
  #1  ass      lang=eng   [Signs & Songs]
  #2  ass      lang=eng   [English]
  #3  ass      lang=chi   [Chinese]
using track #2 (ass, eng, English)
```

The number after `#` is the value for `--stream`.

Selection order:

1. `--stream N` - exact index.
2. `--track-title TEXT` - first title containing `TEXT`.
3. First track matching `--lang`; among several in the same language, prefer a
   full dialogue track (ignore signs/songs/forced/SDH/commentary titles) and then
   the one with the most cues.
4. If nothing matches, warn and use the first subtitle track.

If an MKV has two English tracks and the first one is only signs and songs, the
automatic rule picks the full dialogue track. If the titles are missing, use
`--stream N` to choose explicitly.

More: [`docs/track-selection.md`](docs/track-selection.md).

---

## Output files

| File | Content |
|---|---|
| `<video>.<target>.srt` | Translated text and timings, no styling. |
| `<video>.<target>.ass` | Same text with the original subtitle styles and position. |
| `<video>.<target>.mkv` | Original video with all original tracks plus the translated subtitle, only with `--mux`. |
| `srt_backup/` | Backup of the SRT files made by `reapply_glossary.py`. |

Examples:

```
Episode 01.es.srt
Episode 01.es.ass
Episode 01.es.mkv
Episode 01.pt.srt
Episode 01.pt.ass
```

---

## Batch processing

```bat
process_all.cmd
process_all.cmd --force
process_all.cmd --mux
process_all.cmd --lang zh --to es
process_all.cmd --force --mux --to pt
```

Rules:

- Any `<name>.*.srt` counts as an existing translation. The video is skipped
  unless `--force` is used.
- Muxed outputs (`<name>.es.mkv`, `<name>.pt.mkv`, ...) are skipped while the
  original `<name>.mkv` is still in the folder.
- The batch first creates missing `.ass` files for existing SRT files.
- If the translation API stops responding, the batch stops, keeps finished
  episodes and tells you to run it again later.
- Per-file errors are counted; the batch continues with the next file.

More: [`docs/batch-processing.md`](docs/batch-processing.md).

---

## Exit codes

`mkv2subs.py`:

| Code | Meaning |
|---|---|
| `0` | Success. |
| `1` | File not found, no subtitle tracks, no dialogue, bad track selection, or another handled error. |
| `2` | Invalid command-line arguments (argparse). |
| `3` | Translation API failed or rejected the key and the run was aborted. No partial SRT was written. |

`reapply_glossary.py` and `convert_to_ass.py` return `0` on completion; per-file
errors are printed and counted.

The `.cmd` launchers pause at the end so the window stays open.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `ffmpeg not found` | Install ffmpeg and add it to `PATH`, set the `FFMPEG` variable, or run `python -m pip install imageio-ffmpeg`. |
| `The file has no subtitle tracks.` | The MKV has no text subtitle track. This toolkit cannot OCR image-based subtitles. |
| `No dialogue text found...` | The chosen track only contains signs or drawings. Use `--list-tracks` and `--stream N`. |
| Translation stops with exit code `3` | The service stopped responding, rate-limited or rejected the key. Wait and run again; finished episodes are kept. Use `--max-failures 0` only if you accept untranslated lines. |
| Names are translated or changed | Add them to `names.txt` and `glossary.txt`, then run `reapply_glossary.py`. |
| Subtitle overlaps burned-in text | The `.srt` has no position information. Use the `.ass` output or the muxed `.mkv`, which keep the original style and position. |
| Wrong language track chosen | Use `--list-tracks`, then `--stream N` or `--track-title TEXT`. |
| Output suffix is not what I expected | The suffix comes from `--to`: `--to es` -> `.es`, `--to pt` -> `.pt`. |
| Batch skips everything | Translations already exist. Use `--force`. |
| `python` is not recognised | Install Python and enable "Add Python to PATH". |

More: [`docs/troubleshooting.md`](docs/troubleshooting.md).

---

## FAQ

**Does it translate from Chinese?**
Yes. Set `source = zh` (or `--lang zh`). The glossary must then use Chinese
source terms.

**Does it keep the original styling?**
Yes. The `.ass` copies the source track's header (fonts, colours, sizes, margins,
alignment) and, for each line, reuses the style, margins and leading formatting
tags of the original cue (italics, top/bottom alignment, position). If the source
track is SRT, a fallback style sized to the video is generated.

**Can I translate to a language not in the table?**
Any ISO code is passed through. If the engine supports it, it works; if not, the run
stops with an error.

**Can I process several series?**
Yes. Copy the whole folder once per series, or keep one folder and switch
`languages.txt` / `glossary.txt` per series.

**Can I redo only the text without translating again?**
Yes: edit the glossary or corrections and run `reapply_glossary.py`.

**Can I rebuild only the `.ass` files?**
Yes: run `convert_to_ass.py`.

**Does it merge multiple subtitle tracks?**
No. It translates one track. `--mux` keeps all original tracks and adds the new
one at the end.

**Does it work on Linux/macOS?**
The Python scripts do. The `.cmd` launchers are Windows-only; use the Python
commands directly elsewhere.

**Is the translation perfect?**
No. It is automatic. Review the first episode of each series and add corrections;
the rest of the season will be much more consistent.

---

## Limitations

- Only **text** subtitle tracks (ASS, SSA, SRT, mov_text) are supported. Image
  subtitles (PGS, VobSub) would need OCR and are not handled.
- One subtitle track is translated at a time.
- The `GT` endpoint is unofficial and can rate-limit or stop responding; `DLA`
  and `CTA` have quotas and costs. The abort-on-failure behaviour exists to avoid
  saving English text as if it were a translation.
- Automatic translation always needs a review pass.
- The Spanish polish rules are Spanish-specific. Other target languages receive
  only language-neutral spacing and punctuation cleanup.

---

## Responsible use

- The default `GT` engine uses an **unofficial Google endpoint**. Automated use
  may conflict with Google's terms of service. Use `CTA`, `DLA` or a self-hosted
  `LT` instance if you need a supported setup.
- Subtitle text is sent to the selected service over the network. Do not process
  confidential material.
- The MKV files and their subtitles are copyrighted. Translating creates
  derivative material; do not redistribute translated subtitles or muxed videos
  without permission from the rights holders.
- The software is provided "as is", under the MIT license, without warranty.

Read [`DISCLAIMER.md`](DISCLAIMER.md) for the full notice.

---

## License

MIT. See [`LICENSE`](LICENSE).
