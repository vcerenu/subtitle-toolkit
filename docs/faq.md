# FAQ

## Does it translate from Chinese?

Yes. Set `source = zh` in `languages.txt`, or pass `--lang zh`. The glossary
must then use Chinese source terms.

## Does it keep the original subtitle style?

Yes. The `.ass` header is copied from the original subtitle track, and every
translated line reuses the style, margins and leading formatting tags of the
original cue. If the original is SRT (no style), a fallback style is generated
with the size and position of the video.

## What is the difference between the `.srt` and the `.ass`?

Both contain the same translated text and timings. The `.srt` is the most
portable: it stores no styling, so the player chooses the font and the position.
The `.ass` also carries the original track's styles, margins and alignment, so
the translation looks like the original subtitle and appears in the same place.

Use the `.srt` when compatibility matters, and the `.ass` when you want to keep
the original look.

## Can I translate to a language that is not in the table?

Any ISO code is passed through. If the engine supports it, it works. If not, the run
stops with an error and does not save a partial file.

## Can I process several series with the same folder?

Yes. Either copy the folder once per series, or change `languages.txt`,
`glossary.txt`, `names.txt` and `corrections.txt` between series.

## Can I redo the text without calling the API again?

Yes. Edit the glossary or corrections and run:

```bash
python reapply_glossary.py
```

It reapplies the files to existing SRT files and regenerates the ASS files.

## Can I rebuild only the `.ass` files?

Yes:

```bash
python convert_to_ass.py
```

Add `--force` to rebuild ones that already exist.

## Does it merge multiple subtitle tracks?

No. It translates one track. With `--mux`, the new MKV keeps every original
track and appends the translated subtitle at the end.

## What happens if the translation service stops responding?

The run aborts with exit code `3` and does not write a partial SRT. In batch
mode the batch stops and keeps finished episodes. Run it again later.

## Can I keep the original text when a line fails?

Yes, with the tolerant mode:

```bash
python mkv2subs.py "video.mkv" --max-failures 0
```

Failed lines keep the original text. This is not the default because it can save
untranslated English as if it were the translation.

## Does it work on Linux and macOS?

The Python scripts do. The `.cmd` launchers are Windows-only. Use the Python
commands directly on other systems.

## Does it need an API key?

Only for some engines. The default `GT` uses the public Google Translate
endpoint and needs no key. `DLA` (DeepL) and `CTA` (Google Cloud Translation)
require `TRANSLATE_API_KEY`. `LT` (LibreTranslate) accepts an optional key.

## Can I use a different translation service?

Yes, without editing the code. Set `TRANSLATE_ENGINE` to `GT`, `LT`, `DLA` or
`CTA` and, when needed, `TRANSLATE_API_KEY`. A self-hosted LibreTranslate instance
is selected with `TRANSLATE_URL`. See
[`translation-engines.md`](translation-engines.md).

## Is the default engine legal to use?

`GT` is an unofficial Google endpoint. It is free but automated use may conflict
with Google's terms of service and it can be rate-limited or blocked. For a
supported setup use `CTA`, `DLA` or a self-hosted `LT`. See
[`../DISCLAIMER.md`](../DISCLAIMER.md).

## Can it translate image-based subtitles?

No. PGS, VobSub and other image formats would need OCR first.

## Can I translate only part of an episode?

Not directly. You can edit the extracted SRT, but the intended workflow is to
translate the whole track and then edit the result.

## Are the `.srt` and `.ass` timings identical?

Yes. The ASS file is generated from the same rows as the SRT, so the timings are
the same.

## Why are some lines joined or split?

The translator works on whole sentences. If a sentence is split over several
cues, the cues are joined before translating and the translation is split back
over the same cues with the same timings. This produces much better grammar.

## Why does the output contain `¿` or `¡` only in Spanish?

Those are Spanish opening punctuation marks. The Spanish target gets extra
grammar polish; other languages receive only language-neutral cleanup.

## Can I use the tool commercially?

The code is MIT licensed, so the software itself can be used commercially. The
translation service and the source material have their own rules: check the
terms of the selected engine (`GT` is unofficial; `DLA`/`CTA` have paid plans)
and make sure you have the rights to the videos and subtitles you process. See
[`../DISCLAIMER.md`](../DISCLAIMER.md).
