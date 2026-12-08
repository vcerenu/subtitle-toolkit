# Troubleshooting

## `python` is not recognised

Python is not installed or not in `PATH`.

- Install Python from <https://www.python.org/downloads/>.
- On Windows, tick **Add Python to PATH**.
- Try `py --version`. If that works, use `py` instead of `python`.
- In the `.cmd` files, replace `python` with `py`.

## `ffmpeg not found`

The toolkit could not find ffmpeg.

1. Install ffmpeg and add it to `PATH`.
2. Or set the full path:

   ```bat
   set FFMPEG=C:\ffmpeg\bin\ffmpeg.exe
   ```

3. Or install the Python package:

   ```bash
   python -m pip install imageio-ffmpeg
   ```

## `The file has no subtitle tracks.`

The MKV does not contain a text subtitle track.

- Check with `--list-tracks`.
- If the only subtitles are burned into the video, there is nothing to extract.
- If the subtitles are image-based (PGS, VobSub), OCR would be required; this
  toolkit does not do OCR.

## `No dialogue text found in the subtitle (only drawings/effects).`

The chosen track contains only signs, drawings or empty cues.

- Run `--list-tracks` to see all tracks.
- Choose the dialogue track with `--stream N` or `--track-title TEXT`.

## The wrong track was chosen

Use `--list-tracks`, then:

```bash
python mkv2subs.py "video.mkv" --stream 2
```

or:

```bash
python mkv2subs.py "video.mkv" --track-title "English"
```

See [track-selection.md](track-selection.md).

## Translation stops with exit code `3`

The selected engine stopped responding, rate-limited the requests or rejected
the key.

- Wait a few minutes and run again.
- Finished episodes are kept; the batch skips them.
- Reduce concurrency: `--workers 1`.
- Increase retries: `--retries 6`.
- Only if you accept untranslated lines: `--max-failures 0`.
- If the message mentions `TRANSLATE_API_KEY`, see the next section.

No partial SRT is written when the run aborts.

## `needs an API key`

`DLA` and `CTA` require `TRANSLATE_API_KEY`. Set it in the same window before
running the script:

```powershell
$env:TRANSLATE_ENGINE = "DLA"
$env:TRANSLATE_API_KEY = "your-key"
```

`LT` needs a key only when the instance asks for one. A `401` or `403` response
means the key is missing, wrong or not allowed for that endpoint.

## `HTTP 401` or `HTTP 403`

- Check that `TRANSLATE_API_KEY` belongs to the engine you selected.
- For `CTA`, the key must allow server-side use (not restricted to HTTP
  referrers) and the Cloud Translation API must be enabled for the project.
- For `DLA`, free keys end in `:fx`; the script picks the free or pro host from
  that suffix.
- For `LT`, check `TRANSLATE_URL`; a self-hosted instance may not need a key,
  while the public one may.

## `Unknown TRANSLATE_ENGINE`

Only `GT`, `LT`, `DLA` and `CTA` are accepted, in any case. Remove spaces and
typos. See [`translation-engines.md`](translation-engines.md).

## Names are translated or changed

1. Add the names to `names.txt`.
2. Add important terms to `glossary.txt`.
3. Run:

   ```bash
   python reapply_glossary.py
   ```

No new translation is needed.

## The translation overlaps burned-in text

You are watching the `.srt`, which stores no position. Open the `.ass` output, or
create a muxed MKV; both keep the original style and position:

```bash
python mkv2subs.py "video.mkv" --mux
```

## The `.ass` file is missing

Rebuild it from the existing SRT:

```bash
python convert_to_ass.py
```

Use `--force` to rebuild ones that already exist.

## The output suffix is not what I expected

The suffix comes from the target language:

- `--to es` -> `.es.srt`
- `--to pt` -> `.pt.srt`
- `--to zh` -> `.zh.srt`

Check `languages.txt` too; `target = pt` produces `.pt` files.

## The batch skips every video

A translation already exists (`<name>.*.srt`). Use:

```bat
process_all.cmd --force
```

## A track is tagged with the wrong language

Some releases tag tracks incorrectly. `--list-tracks` shows the title and the
language tag, but only playing the track tells you what it really contains. If
`--lang` picks the wrong one, select it by number or title:

```bash
python mkv2subs.py "Episode.mkv" --list-tracks
python mkv2subs.py "Episode.mkv" --stream 25 --lang chi --to es
python mkv2subs.py "Episode.mkv" --track-title "Chinese(Simplified)" --lang chi --to es
```

## The batch processes its own muxed files

The batch skips the common language suffixes (`es`, `en`, `pt`, `zh`, ...) when
the original `<name>.mkv` is still in the folder. If you used an unusual target
code, rename the muxed files or move them out of the folder before running the
batch.

## Text is garbled in the console

The scripts force UTF-8 output. If your terminal still shows `?` or boxes:

- Use Windows Terminal or PowerShell 7.
- Run `chcp 65001` before the command.
- The files themselves are written as UTF-8; open them in a UTF-8 capable
  editor or player.

## `corrections.txt` does not apply

- Matching is literal and case-sensitive.
- Check that the file is named `corrections.txt` or `correcciones.txt`.
- Check that it is in the video folder or the script folder.
- Run `reapply_glossary.py` after editing it.

## The glossary does not apply

- Format is `Original = Translation`, one per line.
- Matching is case-insensitive, but the term must appear as a whole word.
- Longer terms are applied first.
- Run `reapply_glossary.py` to apply it to existing SRT files.

## Everything works but the translation quality is poor

Automatic translation is not perfect.

- Add a good glossary.
- Translate one episode, review it, and add corrections.
- Keep sentences whole; do not split cues manually before translating.
- Use `--workers 1` if you suspect rate limiting is causing truncated replies.

## Still stuck

Open an issue with:

- the command you ran
- the full console output
- the output of `python mkv2subs.py "video.mkv" --list-tracks`
- your Python version (`python --version`) and ffmpeg version (`ffmpeg -version`)
