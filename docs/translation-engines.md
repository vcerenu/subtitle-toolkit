# Translation engines

`mkv2subs.py` can send the text to four different services. The engine is chosen
with the `TRANSLATE_ENGINE` environment variable and applies to every request of
the run.

| Value | Engine | API key | Cost | Terms |
|---|---|---|---|---|
| `GT` (default) | Google Translate, unofficial public endpoint | No | Free | Unofficial; may conflict with Google's terms of service |
| `LT` | LibreTranslate | Optional | Free (self-hosted) | Open source; depends on the instance |
| `DLA` | DeepL API | **Required** | Free tier + paid plans | DeepL terms |
| `CTA` | Google Cloud Translation API v2 | **Required** | Paid (free monthly credit) | Google Cloud terms |

## Environment variables

| Variable | Meaning |
|---|---|
| `TRANSLATE_ENGINE` | `GT`, `LT`, `DLA` or `CTA`. Default: `GT`. |
| `TRANSLATE_API_KEY` | Key for `DLA` and `CTA`. Optional for `LT`. |
| `TRANSLATE_URL` | Optional service URL override. Use it for a self-hosted LibreTranslate, a proxy, a regional endpoint or tests. |

The scripts read these variables on every run. They are never written to disk,
so they do not end up in the repository.

### PowerShell

```powershell
$env:TRANSLATE_ENGINE = "DLA"
$env:TRANSLATE_API_KEY = "your-key"
python mkv2subs.py "Episode 01.mkv"
```

To make them permanent for your user:

```powershell
[Environment]::SetEnvironmentVariable("TRANSLATE_ENGINE", "DLA", "User")
[Environment]::SetEnvironmentVariable("TRANSLATE_API_KEY", "your-key", "User")
```

### cmd.exe

```bat
set TRANSLATE_ENGINE=DLA
set TRANSLATE_API_KEY=your-key
python mkv2subs.py "Episode 01.mkv"
```

### Bash

```bash
export TRANSLATE_ENGINE=DLA
export TRANSLATE_API_KEY=your-key
python mkv2subs.py "Episode 01.mkv"
```

## Missing keys

`DLA` and `CTA` stop before touching the video when `TRANSLATE_API_KEY` is
empty:

```
[ERROR] TRANSLATE_ENGINE=DLA (DeepL API) needs an API key.
        Set the TRANSLATE_API_KEY environment variable and try again.
```

`LT` only needs a key when the instance asks for one. If the server answers
`401` or `403`, the run stops at once with:

```
[ERROR] HTTP 403: the service rejected the request. If this engine uses an API key, check TRANSLATE_API_KEY; otherwise check TRANSLATE_URL.
No .srt was written. If the engine uses a key, set TRANSLATE_API_KEY; otherwise check TRANSLATE_URL.
```

No partial subtitle is saved in any of these cases.

## GT - Google Translate (default)

Uses the public endpoint:

```
https://translate.googleapis.com/translate_a/single
```

No key, no account, no cost. This is the endpoint used by the original version
of the toolkit.

**Important:** this endpoint is not part of the official Google Cloud API. Using
it programmatically may conflict with Google's terms of service, it has no
support or SLA, and Google can rate-limit or block an IP at any time. It is fine
for personal, low-volume use, but if you need a compliant setup use `CTA` or a
self-hosted `LT` instance.

```powershell
python mkv2subs.py "Episode 01.mkv"          # GT is the default
```

## LT - LibreTranslate

LibreTranslate is open source and can be self-hosted. The public instance may
require an API key or be rate-limited.

Public instance:

```powershell
$env:TRANSLATE_ENGINE = "LT"
python mkv2subs.py "Episode 01.mkv"
```

Self-hosted instance:

```powershell
$env:TRANSLATE_ENGINE = "LT"
$env:TRANSLATE_URL = "http://127.0.0.1:5000/translate"
python mkv2subs.py "Episode 01.mkv"
```

Docker example:

```bash
docker run -d -p 5000:5000 libretranslate/libretranslate
```

If the instance requires a key, also set `TRANSLATE_API_KEY`. The key is sent as
the `api_key` field of the request.

## DLA - DeepL API

DeepL has a free plan and paid plans. Free keys end in `:fx`; the script picks
the correct host automatically:

- `https://api-free.deepl.com/v2/translate` for keys ending in `:fx`
- `https://api.deepl.com/v2/translate` for all other keys

```powershell
$env:TRANSLATE_ENGINE = "DLA"
$env:TRANSLATE_API_KEY = "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx:fx"
python mkv2subs.py "Episode 01.mkv" --to pt
```

Notes:

- DeepL needs regional target codes for some languages. The script maps `en` to
  `EN-US`, `pt` to `PT-PT` and `zh` to `ZH`; every other target is uppercased.
- DeepL's free plan has a monthly character limit. A 24-minute episode can use a
  noticeable part of it.
- The glossary placeholders (`ZXQ0ZXQ`, `ZXQ1ZXQ`, ...) are plain ASCII and
  survive DeepL translation.

## CTA - Google Cloud Translation API

This is the official, supported Google API. It needs a Google Cloud project with
billing enabled and the Cloud Translation API turned on.

1. Create or select a project in <https://console.cloud.google.com/>.
2. Enable **Cloud Translation API**.
3. Create an API key in **APIs & Services -> Credentials**.
4. Set the variables:

```powershell
$env:TRANSLATE_ENGINE = "CTA"
$env:TRANSLATE_API_KEY = "your-google-api-key"
python mkv2subs.py "Episode 01.mkv"
```

The script calls:

```
https://translation.googleapis.com/language/translate/v2?key=...
```

with a JSON body containing `q`, `source`, `target` and `format=text`. HTML
entities returned by the API are decoded before the text is written.

Google Cloud has a free monthly credit, but check the current pricing and quota
for your project. If the key is restricted by HTTP referrer or IP, the request
will fail with `403`; create a key that allows server-side use.

## Overriding the URL

`TRANSLATE_URL` replaces the default URL of the selected engine. This is useful
for:

- a self-hosted LibreTranslate (`http://127.0.0.1:5000/translate`);
- a corporate proxy;
- a regional or test endpoint.

```powershell
$env:TRANSLATE_ENGINE = "CTA"
$env:TRANSLATE_URL = "https://translation.googleapis.com/language/translate/v2"
```

For `GT` and `CTA` the key (when used) is appended as a query parameter; for
`DLA` it goes in the `Authorization` header; for `LT` it goes in the JSON body.

## Privacy

Every engine receives the subtitle text, sentence by sentence, over the
network. Do not use these services for confidential material. The scripts do not
send the video or the audio, only the dialogue text and the glossary placeholders.

## Legal notice

The engine you choose is your responsibility. `GT` is an unofficial endpoint and
may conflict with Google's terms of service. `DLA` and `CTA` have their own
terms, quotas and prices. See [`../DISCLAIMER.md`](../DISCLAIMER.md).
