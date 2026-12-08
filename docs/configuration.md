# Configuration

All configuration files are optional. They live next to the videos or next to
the scripts.

## Lookup order

For each file the toolkit checks:

1. The folder that contains the video.
2. The folder that contains the scripts.

The first existing file wins.

Both English and Spanish names are accepted:

| English name | Spanish alias |
|---|---|
| `languages.txt` | `idiomas.txt` |
| `glossary.txt` | `glosario.txt` |
| `names.txt` | `nombres.txt` |
| `corrections.txt` | `correcciones.txt` |

If both names exist in the same folder, the English name is used.

This means an existing series that already has `idiomas.txt`, `glosario.txt`,
`nombres.txt` and `correcciones.txt` keeps working without renaming anything.

---

## `languages.txt`

Sets the source subtitle language and the target translation language.

```ini
# Comments start with #
source = en
target = es
```

| Key | Spanish alias | Meaning |
|---|---|---|
| `source` | `origen` | Language of the subtitle track inside the MKV. |
| `target` | `destino` | Language to translate into. |

Accepted values: 2-letter code, 3-letter code, English name or Spanish name.
See [languages.md](languages.md) for the full table.

Command-line `--lang` and `--to` override this file.

If the file is missing or a key is absent:

- source defaults to `en`
- target defaults to `es`

---

## `glossary.txt`

Protects and translates recurring terms.

```ini
# Original = Translation
Long Haochen = Long Haochen
Cai'er = Cai'er
Burning Legion = Legion Ardiente
Temple of the Assassins = Templo de los Asesinos
Divine Throne = Trono Divino
```

Rules:

- One term per line: `Original = Translation`.
- Matching is case-insensitive.
- Longer terms are matched before shorter ones.
- Lines starting with `#` and empty lines are ignored.
- If the translation must be identical to the source (a name), repeat the same
  text on both sides.
- The glossary is applied to the source text before translation. It is also
  applied to already translated text by `reapply_glossary.py`.

Use it for:

- character names
- sects and clans
- techniques and skills
- places and realms
- ranks and titles
- items, weapons and creatures
- any made-up term a machine translator would mangle

Do **not** put ordinary phrases here. A large glossary of common words can make
the translation worse.

---

## `names.txt`

A quick list of character names, one per line.

```ini
Long Haochen
Cai'er
Li Xin
Sheng Cai'er
```

Rules:

- One name per line.
- Lines starting with `#` are ignored.
- Names are protected during translation.
- The script also removes an article that the engine sometimes adds in front of a
  name (`el Naruto` -> `Naruto`).

Use `glossary.txt` for anything that is not a character name.

---

## `corrections.txt`

Fine corrections applied to the translated text.

```ini
# wrong text => correct text
el Long Haochen => Long Haochen
los Seis Pasos => las Seis Etapas
Eran salvado => Estamos a salvo
```

Rules:

- One rule per line: `wrong => correct`.
- Matching is literal (not a regular expression) and case-sensitive.
- Lines starting with `#` and empty lines are ignored.
- Applied before and after the glossary, and again by `reapply_glossary.py`.

Use it for repeated mistakes that the glossary cannot express:

- word order
- wrong gender or number
- a bad literal translation
- punctuation
- a term that must change depending on context

---

## Recommended workflow

1. Create `languages.txt` for the series.
2. Add the main characters to `names.txt`.
3. Add sects, places, techniques and items to `glossary.txt`.
4. Translate one episode.
5. Watch it and note mistakes.
6. Add rules to `corrections.txt` or terms to `glossary.txt`.
7. Run `reapply_glossary.py` to apply them without translating again.
8. When the episode looks right, run the batch for the rest of the season.

## Example folder

```
My Series/
├── Episode 01.mkv
├── Episode 02.mkv
├── languages.txt
├── glossary.txt
├── names.txt
├── corrections.txt
├── mkv2subs.py
├── process_all.cmd
└── ...
```

The scripts can live in the same folder as the videos or in a separate folder;
the configuration files are found in either place.
