# Changelog

## 1.2.0 - 2026-12-09

### Output

- The generated `.ass` now reuses the formatting of each original cue: style
  name, `MarginL`/`MarginR`/`MarginV`, effect and the leading override tags
  (`{\i1}`, `{\an8}`, `{\pos(...)}`, ...). Previously every line was written
  with one shared dialogue style, so italics and per-line positions were lost.
- `reapply_glossary.py` and `convert_to_ass.py` keep the per-line layout too.
- Tags found in the middle of a line are still dropped, because the translated
  word order changes; the line keeps its style and margins.

### Documentation

- README: the `.ass` output is described as a format feature, with the per-line
  formatting it preserves and what it does not.

## 1.1.0 - 2026-12-08

### Translation engines

- Select the translation service with `TRANSLATE_ENGINE`: `GT` (default,
  unofficial Google endpoint), `LT` (LibreTranslate), `DLA` (DeepL API) and
  `CTA` (Google Cloud Translation API).
- `TRANSLATE_API_KEY` is required for `DLA` and `CTA`; the run stops with a
  clear message before touching the video when it is missing.
- `TRANSLATE_URL` overrides the service URL for self-hosted LibreTranslate,
  proxies and tests.
- `401`/`403` responses abort immediately with a key-specific message instead of
  retrying.
- `GT` remains the default and keeps working exactly as before.

### Documentation

- New `docs/translation-engines.md` with setup for every engine.
- New `DISCLAIMER.md` covering service terms and content copyright.
- README rewritten around the general workflow: extract, translate, write a new
  subtitle or embed it in an MKV. The ASS output is described as a format feature
  (it keeps the original styles and position), not as the purpose of the tool.
- README, options reference, FAQ and troubleshooting updated.

### Batch

- Muxed outputs (`name.es.mkv`, ...) are skipped only when the original
  `name.mkv` is still in the folder.

## 1.0.0 - 2026-12-05

First public release.

### Translation

- Extract the subtitle track from an MKV and translate it to a configurable
  target language.
- Translate whole sentences instead of isolated cues, then split the result back
  over the original cues and timings.
- Protect glossary terms and character names with placeholders.
- Retry failed sentences and abort the run when the translation API keeps
  failing, so an untranslated file is never saved as if it were translated.
- Optional tolerant mode (`--max-failures 0`) that keeps the source text on
  failed lines.

### Output

- Write `<video>.<target>.srt` and `<video>.<target>.ass`.
- Copy the original ASS header and dialogue style so the translation keeps the
  original position, below burned-in text.
- Optionally mux the new subtitle into `<video>.<target>.mkv`.

### Track selection

- `--stream N` for an exact track.
- `--track-title TEXT` to choose by title.
- `--list-tracks` to inspect the file.
- Automatic preference for a full dialogue track over signs/songs/forced/SDH
  tracks when several tracks share a language.
- Fall back to the most dialogue-rich track when titles are missing.

### Languages

- Source and target language configurable per series (`languages.txt`) or per
  run (`--lang` / `--to`).
- Accept 2-letter codes, 3-letter codes, and English or Spanish names.
- Output suffix derived from the target language.
- Language tag and title set correctly on the muxed track.
- Spanish-specific grammar polish only for Spanish targets; other languages get
  language-neutral cleanup.

### Configuration

- `languages.txt`, `glossary.txt`, `names.txt`, `corrections.txt`.
- Backward-compatible Spanish names: `idiomas.txt`, `glosario.txt`,
  `nombres.txt`, `correcciones.txt`.
- Files are looked up next to the video first, then next to the scripts.

### Batch processing

- `process_all.cmd` processes every MKV in the folder.
- Skips videos that already have any `<name>.*.srt` translation.
- Skips muxed outputs such as `<name>.es.mkv`.
- Stops on API failure and keeps finished episodes.
- Handles file names containing parentheses, spaces and dots.

### Maintenance

- `reapply_glossary.py` reapplies glossary, names and corrections to existing
  SRT files and regenerates the ASS files, with automatic backups.
- `convert_to_ass.py` rebuilds missing ASS files from existing SRT files.
