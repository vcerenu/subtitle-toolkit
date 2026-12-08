# Languages

The source language is the language of the subtitle track inside the MKV. The
target language is the language you want to translate into.

Both can be set in `languages.txt`:

```ini
source = en
target = es
```

or on the command line, which takes priority:

```bash
python mkv2subs.py "video.mkv" --lang zh --to es
```

## Accepted forms

A language can be written as:

- a 2-letter code: `en`, `es`, `zh`, `ja`, `pt`...
- a 3-letter code: `eng`, `spa`, `chi`, `jpn`, `por`...
- an English name: `English`, `Spanish`, `Chinese`...
- a Spanish name: `ingles`, `espanol`, `chino`...

Matching is case-insensitive and ignores accents where the alias table allows
it.

## Full table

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

## How the source language is matched

MKV tracks are usually tagged with a 3-letter code (`eng`, `spa`, `chi`). The
toolkit normalises both sides, so all of these find an `eng` track:

```bash
--lang en
--lang eng
--lang English
--lang ingles
```

## How the target language is used

The target language controls two things:

1. The **output suffix**: `--to es` -> `.es.srt` / `.es.ass`;
   `--to pt` -> `.pt.srt` / `.pt.ass`.
2. The **language tag and title** of the track inside the muxed MKV.

## Precedence

1. `--lang` / `--to` on the command line.
2. `languages.txt` next to the video.
3. `languages.txt` next to the scripts.
4. Defaults: `en` -> `es`.

## Examples

Translate from Chinese to Spanish:

```bash
python mkv2subs.py "video.mkv" --lang zh --to es
```

Translate from English to Portuguese and mux:

```bash
python mkv2subs.py "video.mkv" --lang en --to pt --mux
```

Set it once for a series in `languages.txt`:

```ini
source = zh
target = es
```

Then just run:

```bash
python mkv2subs.py "video.mkv"
```

## Unsupported codes

Any other ISO code is passed through unchanged. If the translation engine does not
support it, the translation call fails and the run stops with exit code `3`
(unless `--max-failures 0` is used). No partial SRT is written.

## Spanish-specific cleanup

The Spanish target receives extra grammar polish: article/gender agreement,
contractions (`de el` -> `del`), and opening `¿` / `¡` marks. Other target
languages receive only language-neutral spacing and punctuation cleanup, so the
tool does not inject Spanish punctuation into Portuguese, French, etc.
