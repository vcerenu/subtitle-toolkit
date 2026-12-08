# Track selection

An MKV can contain several subtitle tracks: full dialogue, signs and songs,
forced subtitles, SDH, commentary, Chinese, English, and so on. The toolkit
translates **one** track.

## List the tracks

```bash
python mkv2subs.py "video.mkv" --list-tracks
```

Example:

```
subtitle tracks found:
  #1  ass      lang=eng   [Signs & Songs]
  #2  ass      lang=eng   [English]
  #3  ass      lang=chi   [Chinese]
using track #2 (ass, eng, English)
```

- `#N` is the absolute stream index. Use it with `--stream N`.
- `lang=` is the language tag stored in the MKV.
- The text in brackets is the track title, when present.
- `using track ...` shows what would be chosen.

`--list-tracks` only lists and exits; it does not translate.

## Selection order

1. **`--stream N`** - use exactly that track. This is the most explicit option
   and wins over everything else.
2. **`--track-title TEXT`** - use the first track whose title contains `TEXT`
   (case-insensitive). Example: `--track-title "English"`.
3. **Language match** - use the first track whose language matches `--lang` /
   `languages.txt`.
4. **Fallback** - if no track matches the language, print a warning and use the
   first subtitle track.

## Several tracks in the same language

This is common: one English track with signs and songs, another with the full
dialogue.

When more than one track matches the language, the toolkit:

1. Discards tracks whose title contains any of:
   `signs`, `songs`, `lyrics`, `karaoke`, `forced`, `sdh`, `cc`, `commentary`,
   `notes`.
2. Discards tracks flagged as `forced`.
3. If more than one remains, counts the dialogue cues in each track and keeps
   the one with the most lines.
4. If there is still a tie, keeps the first one in MKV order.

Example:

```
subtitle tracks found:
  #1  ass      lang=eng   [Signs & Songs]
  #2  ass      lang=eng   [English]
using track #2 (ass, eng, English)
```

If the titles are missing or unhelpful, choose explicitly:

```bash
python mkv2subs.py "video.mkv" --stream 2
```

## `--stream` versus `--track-title`

- `--stream` is exact and never guesses.
- `--track-title` is a case-insensitive substring match; the first match wins.
- If both are given, `--stream` wins.
- If `--track-title` finds nothing, the script lists the titles it did find and
  exits with an error.

## No matching language

If you ask for `--lang en` and the file only has a Chinese track, the script
prints a warning and uses the first subtitle track. That is intentional: it is
better to translate something than to fail silently. If the fallback is wrong,
use `--stream`.

To translate from Chinese in that case:

```bash
python mkv2subs.py "video.mkv" --lang zh --to es
```

Remember that the glossary must then use Chinese source terms.

## Mislabeled tracks

Some releases store the wrong language tag or a misleading title. If the tag says
`chi` but the text is Korean, the tag cannot be trusted: check `--list-tracks`,
then choose the real track with `--stream N` and pass the language that actually
matches its content:

```bash
python mkv2subs.py "video.mkv" --stream 25 --lang zh --to es
```

## Image subtitles

Only text subtitle tracks are supported:

- ASS / SSA
- SRT / SubRip
- mov_text
- plain text

Image-based tracks (PGS, VobSub, DVD subtitles) cannot be translated without OCR.
If the only track is image-based, the toolkit cannot help.

## The muxed file

With `--mux`, the new MKV keeps **all** original tracks and appends the
translated subtitle at the end, tagged with the target language. The original
tracks are copied unchanged.
