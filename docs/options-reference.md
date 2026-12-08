# Options reference

A one-page cheat sheet for every command and every accepted value.

## `mkv2subs.py`

```bash
python mkv2subs.py VIDEO [options]
```

| Option | Accepted values | Default | What it does |
|---|---|---|---|
| `VIDEO` | path to `.mkv` or `.mp4` | required | Video to process. |
| `--mux` | flag | off | Create `<video>.<target>.mkv` with the subtitle inside. |
| `--stream N` | integer | auto | Exact subtitle track index (`#N` from `--list-tracks`). |
| `--track-title TEXT` | any text | auto | First track whose title contains `TEXT`. |
| `--list-tracks` | flag | off | List tracks and exit. |
| `--lang`, `--source-lang` | language code/name | `languages.txt`, then `en` | Source subtitle language. |
| `--to`, `--target-lang` | language code/name | `languages.txt`, then `es` | Target language. |
| `-o`, `--output` | path | `<video>.<target>.srt` | Output SRT file. |
| `--glossary` | path | `glossary.txt` | Glossary file. |
| `--fix`, `--corrections` | path | `corrections.txt` | Corrections file. |
| `--workers N` | integer >= 1 | `3` | Simultaneous translation requests. |
| `--retries N` | integer >= 1 | `4` | Attempts per sentence. |
| `--max-failures N` | integer >= 0 | `6` | Abort after N consecutive failures. `0` = never abort. |
| `-h`, `--help` | flag | - | Show help. |

## `process_all.cmd`

```bat
process_all.cmd [--force] [--mux] [--lang X] [--to Y] [other options]
```

| Option | Accepted values | Default | What it does |
|---|---|---|---|
| `--force` | flag | off | Redo videos that already have a translation. |
| `--mux` | flag | off | Create a muxed MKV for each video. |
| `--lang X` | language code/name | `languages.txt` | Source language for this run. |
| `--to Y` | language code/name | `languages.txt` | Target language for this run. |
| other options | `mkv2subs.py` options | - | Forwarded to the engine. |

## `make_subtitle.cmd`

```bat
make_subtitle.cmd "video.mkv" [options]
```

Accepts the same options as `mkv2subs.py` (the first nine arguments are
forwarded).

## `reapply_glossary.py`

```bash
python reapply_glossary.py [options]
```

| Option | Accepted values | Default | What it does |
|---|---|---|---|
| `--folder` | path | script folder | Folder with videos and subtitles. |
| `--to`, `--target` | language code/name | `languages.txt`, then `es` | Language of the translated SRT files. |
| `--suffix` | text starting with `.` | from `--to` | SRT suffix to process. |
| `--no-backup` | flag | off | Do not copy SRT files to `srt_backup`. |

## `convert_to_ass.py`

```bash
python convert_to_ass.py [FOLDER] [options]
```

| Option | Accepted values | Default | What it does |
|---|---|---|---|
| `FOLDER` | path | script folder | Folder with videos and subtitles. |
| `--lang`, `--source-lang` | language code/name | `languages.txt`, then `en` | Language of the original track. |
| `--to`, `--target` | language code/name | `languages.txt`, then `es` | Language of the translated SRT files. |
| `--suffix` | text starting with `.` | from `--to` | SRT suffix to convert. |
| `--stream N` | integer | auto | Track index to copy the style from. |
| `--track-title TEXT` | any text | auto | Track title to copy the style from. |
| `--force` | flag | off | Rebuild existing `.ass` files. |

---

## Accepted languages

| Language | Codes | Names | Suffix |
|---|---|---|---|
| English | `en`, `eng` | `English`, `ingles`, `inglés` | `.en` |
| Spanish | `es`, `spa` | `Spanish`, `espanol`, `español`, `castellano` | `.es` |
| Chinese | `zh`, `chi`, `zho`, `cmn` | `Chinese`, `Mandarin`, `chino` | `.zh` |
| Japanese | `ja`, `jpn`, `jp` | `Japanese`, `japones`, `japonés` | `.ja` |
| Korean | `ko`, `kor` | `Korean`, `coreano` | `.ko` |
| Portuguese | `pt`, `por` | `Portuguese`, `portugues`, `português` | `.pt` |
| French | `fr`, `fre`, `fra` | `French`, `frances`, `francés` | `.fr` |
| German | `de`, `ger`, `deu` | `German`, `aleman`, `alemán` | `.de` |
| Italian | `it`, `ita` | `Italian`, `italiano` | `.it` |
| Russian | `ru`, `rus` | `Russian`, `ruso` | `.ru` |
| Arabic | `ar`, `ara` | `Arabic`, `arabe`, `árabe` | `.ar` |
| Thai | `th`, `tha` | `Thai`, `tailandes`, `tailandés` | `.th` |
| Vietnamese | `vi`, `vie` | `Vietnamese`, `vietnamita` | `.vi` |
| Indonesian | `id`, `ind` | `Indonesian`, `indonesio` | `.id` |
| Malay | `ms`, `may`, `msa` | `Malay`, `malayo` | `.ms` |
| Turkish | `tr`, `tur` | `Turkish`, `turco` | `.tr` |
| Hindi | `hi`, `hin` | `Hindi` | `.hi` |
| Dutch | `nl`, `dut`, `nld` | `Dutch`, `neerlandes`, `neerlandés` | `.nl` |
| Polish | `pl`, `pol` | `Polish`, `polaco` | `.pl` |
| Ukrainian | `uk`, `ukr` | `Ukrainian`, `ucraniano` | `.uk` |

Any other ISO code is passed through unchanged.

## Environment variables

| Variable | Values | Default | What it does |
|---|---|---|---|
| `TRANSLATE_ENGINE` | `GT`, `LT`, `DLA`, `CTA` | `GT` | Translation service. |
| `TRANSLATE_API_KEY` | key text | empty | Required for `DLA` and `CTA`; optional for `LT`. |
| `TRANSLATE_URL` | URL | engine default | Override the service URL (self-hosted LT, proxy, tests). |

`GT` is the unofficial Google Translate endpoint. `LT` is LibreTranslate, `DLA`
is the DeepL API and `CTA` is Google Cloud Translation. See
[`translation-engines.md`](translation-engines.md).

## Accepted configuration keys

| File | Key | Meaning |
|---|---|---|
| `languages.txt` | `source` (or `origen`) | Source language. |
| `languages.txt` | `target` (or `destino`) | Target language. |
| `glossary.txt` | `Original = Translation` | Protected term. |
| `names.txt` | one name per line | Protected character name. |
| `corrections.txt` | `wrong => correct` | Literal correction. |

## Accepted track selectors

| Selector | Example | Priority |
|---|---|---|
| `--stream` | `--stream 2` | 1 (highest) |
| `--track-title` | `--track-title "English"` | 2 |
| language match | `--lang en` | 3 |
| fallback | automatic | 4 |

## Exit codes

| Code | Script | Meaning |
|---|---|---|
| `0` | all | Success. |
| `1` | `mkv2subs.py` | Handled error (no file, no tracks, no dialogue, bad track...). |
| `2` | Python scripts | Invalid arguments. |
| `3` | `mkv2subs.py` | Translation API failure or rejected API key; no partial SRT written. |
