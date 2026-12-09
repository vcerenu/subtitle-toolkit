#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mkv2subs.py - Create a translated subtitle from the subtitle track embedded
in an MKV file.

Usage:
    python mkv2subs.py "video.mkv"
    python mkv2subs.py "video.mkv" --mux        # also create an MKV with the new subtitle
    python mkv2subs.py "video.mkv" --stream 2   # force a subtitle track index
    python mkv2subs.py "video.mkv" --lang en --to es

Requirements: ffmpeg (looked up in PATH, the FFMPEG variable, or installed
through imageio-ffmpeg) and an internet connection to translate.
"""

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ----------------------------------------------------------------------------
# ffmpeg
# ----------------------------------------------------------------------------

def find_ffmpeg():
    env = os.environ.get("FFMPEG")
    if env and Path(env).is_file():
        return env
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        print("ffmpeg not found. Installing imageio-ffmpeg ...")
        subprocess.run([sys.executable, "-m", "pip", "install", "imageio-ffmpeg"], check=True)
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()


def run(cmd, **kw):
    kw.setdefault("capture_output", True)
    kw.setdefault("encoding", "utf-8")
    kw.setdefault("errors", "replace")
    return subprocess.run(cmd, **kw)


def probe_subtitles(ffmpeg, video):
    """Return the subtitle tracks of the MKV as a list of dicts."""
    r = run([ffmpeg, "-hide_banner", "-i", video])
    text = (r.stderr or "") + (r.stdout or "")
    subs = []
    current = None
    # Example: Stream #0:3(eng): Subtitle: ass (ssa) (default)
    for line in text.splitlines():
        m = re.search(
            r"Stream #0:(\d+)(?:\[[^\]]*\])?(?:\((\w+)\))?: Subtitle: ([^\r\n]+)",
            line,
        )
        if m:
            idx, lang, rest = int(m.group(1)), (m.group(2) or "").lower(), m.group(3)
            codec = rest.split(":")[0].strip().split(" ")[0].strip("(),")
            current = {
                "index": idx, "lang": lang, "codec": codec.lower(),
                "title": "", "forced": "(forced)" in line.lower(),
                "default": "(default)" in line.lower(), "line": line.strip(),
            }
            subs.append(current)
            continue
        if current is not None:
            # Titles come on indented "title : ..." metadata lines.
            mt = re.match(r"\s+title\s*:\s*(.+)$", line, re.I)
            if mt:
                current["title"] = mt.group(1).strip()
            elif line and not line[0].isspace():
                current = None
    return subs


# Titles that usually mean "this is not the full dialogue track".
_NOT_DIALOGUE_RE = re.compile(
    r"\b(signs?|songs?|lyrics?|karaoke|forced|sdh|cc|commentary|notes?)\b", re.I)


def describe_track(s):
    """Short human-readable description of a subtitle track."""
    bits = [s["codec"], s["lang"] or "?"]
    if s["title"]:
        bits.append(s["title"])
    if s.get("forced"):
        bits.append("forced")
    return ", ".join(bits)


def _cue_count(ffmpeg, video, stream):
    """Number of text cues in a subtitle stream (0 if it cannot be read)."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "count.srt"
        try:
            run([ffmpeg, "-y", "-v", "error", "-i", str(video),
                 "-map", f"0:{stream}", "-c:s", "srt", "-f", "srt", str(tmp)],
                check=True)
            return len(parse_srt(tmp))
        except Exception:
            return 0


def choose_track(ffmpeg, video, subs, stream=None, lang="en", track_title=None):
    """Pick the subtitle track to translate.

    Priority: --stream, --track-title, first track in the requested language
    (preferring a full dialogue track over signs/forced ones, then the one
    with the most lines), and finally the first subtitle track.
    """
    if stream is not None:
        chosen = next((s for s in subs if s["index"] == stream), None)
        if chosen is None:
            sys.exit(f"No subtitle track with stream index #{stream}. "
                     f"Run with --list-tracks to see the available ones.")
        return chosen

    if track_title:
        wanted = track_title.strip().lower()
        chosen = next(
            (s for s in subs if wanted in (s["title"] or "").lower()), None)
        if chosen is None:
            titles = ", ".join(repr(s["title"]) for s in subs if s["title"])
            sys.exit(f"No subtitle track title contains {track_title!r}. "
                     f"Titles found: {titles or 'none'}.")
        return chosen

    candidates = [s for s in subs if match_lang(s["lang"], lang)]
    if not candidates:
        print(f"[WARN] No track in '{lang}'; using the first subtitle track. "
              f"Choose another one with --stream N or --track-title TEXT.")
        candidates = subs[:1]
    if len(candidates) == 1:
        return candidates[0]

    # Several tracks in the same language: skip signs/songs/forced/SDH ones.
    clean = [s for s in candidates
             if not _NOT_DIALOGUE_RE.search(s["title"] or "")
             and not s.get("forced")]
    if clean:
        candidates = clean
    if len(candidates) == 1:
        return candidates[0]

    # Still several: keep the one with the most dialogue lines.
    scored = [(_cue_count(ffmpeg, video, s["index"]), s) for s in candidates]
    best_n = max(n for n, _ in scored)
    best = next(s for n, s in scored if n == best_n)
    print(f"[INFO] {len(candidates)} tracks in '{lang}'; using the one with the "
          f"most lines ({best_n}): #{best['index']} {describe_track(best)}")
    return best


# ----------------------------------------------------------------------------
# Extraction / cleanup
# ----------------------------------------------------------------------------

def ass_time_to_srt(t):
    t = t.strip()
    h, m, s = t.split(":")
    sec = float(s)
    ms = int(round((sec - int(sec)) * 1000))
    return f"{int(h):02d}:{int(m):02d}:{int(sec):02d},{ms:03d}"


def srt_time_to_srt(t):
    return t.strip().replace(".", ",")


VECTOR_RE = re.compile(r"^(?:[mnlbc]\s+-?[\d.]+(?:\s+-?[\d.]+)*\s*)+$", re.I)


def strip_markup(text):
    text = re.sub(r"\{[^}]*\}", "", text)          # etiquetas ASS {\an8}
    text = text.replace("\\N", "\n").replace("\\n", "\n").replace("\\h", " ")
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)            # HTML <i>, <font ...>
    return text


def is_noise(text):
    t = text.strip()
    if not t:
        return True
    if t.startswith("{\\"):                        # leftover malformed tag
        return False
    core = re.sub(r"\s+", " ", t)
    if VECTOR_RE.match(core):
        return True
    # vector drawings with many numbers and few letters
    letters = len(re.findall(r"[A-Za-z]", core))
    digits = len(re.findall(r"\d", core))
    if digits > 10 and letters < digits / 3:
        return True
    if re.fullmatch(r"[\s\-_=~.·•*#|/\\]+", core):
        return True
    return False


SKIP_STYLE_RE = re.compile(
    r"^(op|ed|title|episode|previous(ly)?|preview|signs?|notes?|credits?|staff|karaoke|insert)",
    re.I,
)


def parse_ass(path):
    """Return the cues [(start, end, text)] of an ASS/SSA file."""
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    cues = []
    in_events = False
    fields = []
    for line in raw.splitlines():
        if line.startswith("["):
            in_events = line.strip().lower() == "[events]"
            continue
        if not in_events:
            continue
        if line.lower().startswith("format:"):
            fields = [f.strip().lower() for f in line.split(":", 1)[1].split(",")]
            continue
        if not line.startswith("Dialogue:"):
            continue
        parts = line.split(":", 1)[1].lstrip().split(",", len(fields) - 1)
        if len(parts) < len(fields):
            continue
        ev = dict(zip(fields, parts))
        style = ev.get("style", "")
        if SKIP_STYLE_RE.match(style.strip()):
            continue
        text = strip_markup(ev.get("text", ""))
        text = "\n".join(l.strip() for l in text.split("\n")).strip()
        if is_noise(text):
            continue
        start = ass_time_to_srt(ev.get("start", "0:00:00.00"))
        end = ass_time_to_srt(ev.get("end", "0:00:00.00"))
        cues.append((start, end, text))
    return cues


def parse_srt(path):
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    cues = []
    for block in re.split(r"\n{2,}", raw):
        lines = [l for l in block.split("\n") if l.strip()]
        if not lines:
            continue
        ti = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if ti is None:
            continue
        a, b = [x.strip() for x in lines[ti].split("-->")[:2]]
        text = strip_markup("\n".join(lines[ti + 1:]))
        text = "\n".join(l.strip() for l in text.split("\n")).strip()
        if is_noise(text):
            continue
        cues.append((srt_time_to_srt(a), srt_time_to_srt(b), text))
    return cues


def ms(srt_t):
    h, m, rest = srt_t.split(":")
    s, ms_ = rest.split(",")
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms_)


def dedupe(cues):
    """Drop identical repetitions (karaoke effects, text repeated per frame)."""
    out = []
    for start, end, text in cues:
        if out and out[-1][2] == text and ms(start) <= ms(out[-1][1]) + 1500:
            if ms(end) > ms(out[-1][1]):
                out[-1] = (out[-1][0], end, text)
            continue
        out.append((start, end, text))
    return out


# ----------------------------------------------------------------------------
# Translation
# ----------------------------------------------------------------------------

class TranslationError(RuntimeError):
    """The translation API did not respond or returned an error."""


class ApiKeyError(TranslationError):
    """The service rejected the request because the API key is missing or wrong."""


# ----------------------------------------------------------------------------
# Translation engines
#
# TRANSLATE_ENGINE selects the backend:
#   GT  Google Translate, unofficial public endpoint (default, no key)
#   LT  LibreTranslate, self-hosted or public instance
#   DLA DeepL API (needs TRANSLATE_API_KEY)
#   CTA Google Cloud Translation API v2 (needs TRANSLATE_API_KEY)
#
# TRANSLATE_API_KEY holds the key for the engines that need one.
# TRANSLATE_URL optionally overrides the service URL (self-hosted LT, proxies,
# regional endpoints or tests).
# ----------------------------------------------------------------------------

ENGINE_NAMES = {
    "GT": "Google Translate (unofficial public endpoint)",
    "LT": "LibreTranslate",
    "DLA": "DeepL API",
    "CTA": "Google Cloud Translation API",
}

ENGINES_REQUIRING_KEY = ("DLA", "CTA")


def translation_engine():
    """Return the validated engine name from TRANSLATE_ENGINE (default GT)."""
    name = (os.environ.get("TRANSLATE_ENGINE") or "GT").strip().upper()
    if name not in ENGINE_NAMES:
        raise TranslationError(
            f"Unknown TRANSLATE_ENGINE={name!r}. "
            f"Use one of: {', '.join(ENGINE_NAMES)}."
        )
    return name


def translation_api_key():
    return (os.environ.get("TRANSLATE_API_KEY") or "").strip()


def translation_url(default):
    return (os.environ.get("TRANSLATE_URL") or "").strip() or default


def require_api_key(engine):
    """Stop with a clear message when the chosen engine needs a missing key."""
    if engine in ENGINES_REQUIRING_KEY and not translation_api_key():
        sys.exit(
            f"[ERROR] TRANSLATE_ENGINE={engine} ({ENGINE_NAMES[engine]}) needs an API key.\n"
            f"        Set the TRANSLATE_API_KEY environment variable and try again.\n"
            f"        Example: $env:TRANSLATE_API_KEY = \"your-key\"   (PowerShell)\n"
            f"                 set TRANSLATE_API_KEY=your-key           (cmd.exe)"
        )


def _http_json(url, payload=None, headers=None):
    """POST (or GET) a URL and return the decoded JSON body."""
    hdrs = {"User-Agent": "subtitle-toolkit/1.0"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    if headers:
        hdrs.update(headers)

    req = urllib.request.Request(url, data=data, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "replace")[:300].strip()
        except OSError:
            pass
        if e.code in (401, 403):
            raise ApiKeyError(
                f"HTTP {e.code}: the service rejected the request. "
                f"If this engine uses an API key, check TRANSLATE_API_KEY; "
                f"otherwise check TRANSLATE_URL."
            ) from e
        raise TranslationError(f"HTTP {e.code}" + (f": {detail}" if detail else "")) from e
    except urllib.error.URLError as e:
        raise TranslationError(f"no connection ({e.reason})") from e
    except (TimeoutError, OSError) as e:
        raise TranslationError(f"timeout or connection error ({e})") from e
    try:
        return json.loads(raw)
    except ValueError as e:
        raise TranslationError("invalid response (not JSON)") from e


def gt_translate_one(text, src="en", dst="es"):
    """Google Translate unofficial endpoint (default engine)."""
    base = translation_url("https://translate.googleapis.com/translate_a/single")
    sep = "&" if "?" in base else "?"
    url = base + sep + urllib.parse.urlencode(
        {"client": "gtx", "sl": src, "tl": dst, "dt": "t", "q": text}
    )
    data = _http_json(url)
    try:
        return "".join(seg[0] for seg in data[0] if seg and seg[0]) or None
    except (TypeError, KeyError, IndexError) as e:
        raise TranslationError(f"invalid response ({type(e).__name__})") from e


def lt_translate_one(text, src="en", dst="es"):
    """LibreTranslate (public instance or self-hosted)."""
    url = translation_url("https://libretranslate.com/translate")
    payload = {"q": text, "source": src, "target": dst, "format": "text"}
    key = translation_api_key()
    if key:
        payload["api_key"] = key
    data = _http_json(url, payload)
    try:
        return data["translatedText"]
    except (TypeError, KeyError) as e:
        raise TranslationError("invalid response from LibreTranslate") from e


def deepl_target(dst):
    """DeepL wants regional target codes for some languages."""
    dst = (dst or "").lower()
    return {"en": "EN-US", "pt": "PT-PT", "zh": "ZH"}.get(dst, dst.upper())


def dla_translate_one(text, src="en", dst="es"):
    """DeepL API (free keys end in ':fx', pro keys do not)."""
    key = translation_api_key()
    default = ("https://api-free.deepl.com/v2/translate" if key.endswith(":fx")
               else "https://api.deepl.com/v2/translate")
    url = translation_url(default)
    payload = {
        "text": [text],
        "source_lang": (src or "en").upper(),
        "target_lang": deepl_target(dst),
    }
    data = _http_json(url, payload, {"Authorization": f"DeepL-Auth-Key {key}"})
    try:
        return data["translations"][0]["text"]
    except (TypeError, KeyError, IndexError) as e:
        raise TranslationError("invalid response from DeepL") from e


def cta_translate_one(text, src="en", dst="es"):
    """Google Cloud Translation API v2."""
    base = translation_url("https://translation.googleapis.com/language/translate/v2")
    sep = "&" if "?" in base else "?"
    url = f"{base}{sep}key={urllib.parse.quote(translation_api_key())}"
    payload = {"q": text, "source": src, "target": dst, "format": "text"}
    data = _http_json(url, payload)
    try:
        out = data["data"]["translations"][0]["translatedText"]
    except (TypeError, KeyError, IndexError) as e:
        raise TranslationError("invalid response from Google Cloud Translation") from e
    return html.unescape(out)


_ENGINE_FUNCS = {
    "GT": gt_translate_one,
    "LT": lt_translate_one,
    "DLA": dla_translate_one,
    "CTA": cta_translate_one,
}


def translate_one(text, src="en", dst="es"):
    """Translate one sentence with the engine selected by TRANSLATE_ENGINE."""
    return _ENGINE_FUNCS[translation_engine()](text, src, dst)


def google_translate_one(text, src="en", dst="es"):
    """Backward-compatible alias for the GT engine."""
    return gt_translate_one(text, src, dst)


class Glossary:
    """Replace known terms with placeholders so they are not translated."""

    TOKEN = "ZXQ{}ZXQ"

    def __init__(self, pairs=()):
        self.pairs = [(k.strip(), v) for k, v in pairs if k.strip()]
        self.pairs.sort(key=lambda kv: len(kv[0]), reverse=True)

    @classmethod
    def load(cls, path):
        pairs = []
        if path and Path(path).is_file():
            for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    a, b = line.split("=", 1)
                    pairs.append((a.strip(), b.strip()))
        return cls(pairs)

    def protect(self, text, extra=()):
        terms = list(dict.fromkeys([k for k, _ in self.pairs] + list(extra)))
        terms.sort(key=len, reverse=True)
        mapping = {k.lower(): v for k, v in self.pairs}
        table = {}
        for i, term in enumerate(terms):
            tok = self.TOKEN.format(i)
            table[tok] = mapping.get(term.lower(), term)
            # "Xin's arm" -> "the arm of Xin" (better Spanish word order)
            if "'" not in term:
                text = re.sub(
                    r"(?<![\w'])" + re.escape(term) + r"'s\s+([A-Za-z][\w-]*(?:\s+[A-Za-z][\w-]*){0,1})",
                    lambda m: f"the {m.group(1)} of {term}", text, flags=re.I)
            text = re.sub(r"(?<![\w'])(" + re.escape(term) + r")(?![\w'])", tok, text, flags=re.I)
        return text, table


ENGLISH_WORDS = re.compile(
    r"\b(the|and|of|to|is|are|was|were|have|has|had|will|would|should|could|"
    r"you|they|them|this|that|these|those|with|after|before|from|"
    r"my|your|his|her|their|our|been|didn't|don't|doesn't|can't|won't|isn't|"
    r"you're|it's|i'll|we'll|he's|she's|there|what's|let's)\b", re.I)


def english_score(text):
    return len(ENGLISH_WORDS.findall(text))


def restore(text, table):
    for tok, val in table.items():
        text = re.sub(r"\b(?:[Tt]he|[Aa]n?)\s+" + re.escape(tok), val, text)
        text = text.replace(tok, val)
    return text


PROPER_RE = re.compile(r"\b[A-Z][A-Za-z'\u2019-]*(?: [A-Z][A-Za-z'\u2019-]*)++\b")

# "Giant Spirit God's Secret Realm" -> "the Secret Realm of Giant Spirit God"
# (better Spanish word order; also stops the phrase being frozen as English)
POSSESSIVE_RE = re.compile(
    r"\b([A-Z][\w'\u2019.-]*(?:\s+[A-Z][\w'\u2019.-]*){0,4})['\u2019]s\s+"
    r"((?:[A-Z][\w'\u2019.-]*(?:\s+[A-Z][\w'\u2019.-]*){0,3})|[A-Za-z][\w'\u2019.-]*)"
)

CONTRACTION_OWNERS = {
    "it", "that", "this", "there", "here", "what", "who", "where", "when",
    "why", "how", "he", "she", "they", "we", "you", "i", "let", "everyone",
    "someone", "something", "nothing", "everything", "anyone", "nobody", "one",
}


def rewrite_possessives(text):
    def repl(m):
        owner, thing = m.group(1).strip(), m.group(2).strip()
        base = re.sub(r"^(?:The|A|An)\s+", "", owner, flags=re.I)
        if base.lower() in CONTRACTION_OWNERS:
            return m.group(0)
        return f"the {thing} of {base}"

    for _ in range(2):
        new = POSSESSIVE_RE.sub(repl, text)
        if new == text:
            break
        text = new
    return text


# --- translate whole sentences, not isolated lines ---------------------------
# The engine translates each line without context: "We're" / "saved!" becomes
# "Eran" / "salvado!".  To avoid that, the lines that make up one sentence are
# joined before translating, and the translation is then split back over the
# same lines (same timings), cutting on word boundaries.

SENT_STRONG = re.compile(r"[.!?\u2026][\"'\u00bb\u201d)\]]*$")

CONT_WORDS = {
    # articles, prepositions, conjunctions
    "the", "a", "an", "and", "or", "but", "if", "so", "because", "that",
    "which", "who", "whom", "whose", "of", "to", "in", "on", "at", "by",
    "for", "from", "with", "without", "into", "onto", "about", "as", "than",
    "like", "over", "under", "between", "through", "during", "before", "after",
    # auxiliaries and copulas
    "is", "are", "was", "were", "be", "been", "being", "am", "do", "does",
    "did", "have", "has", "had", "will", "would", "shall", "should", "can",
    "could", "may", "might", "must",
    # pronouns and determiners
    "i", "you", "he", "she", "it", "we", "they", "me", "him", "her", "us",
    "them", "my", "your", "his", "its", "our", "their", "this", "these",
    "those", "not", "no", "never", "very", "just", "only", "also", "too",
    "even", "still", "already",
    # contractions that cannot end a sentence
    "we're", "i'm", "you're", "they're", "he's", "she's", "it's", "don't",
    "doesn't", "didn't", "can't", "won't", "isn't", "aren't", "wasn't",
    "weren't", "i'll", "we'll", "you'll", "they'll", "i've", "we've",
    "you've", "they've", "let's", "there's",
}


def _continues(prev_text, next_text):
    """True if next_text looks like the continuation of the same sentence."""
    p, n = prev_text.strip(), next_text.strip()
    if not p or not n:
        return False
    if SENT_STRONG.search(p):
        return False
    # speaker change: every line starts with a dash
    if n.startswith(("-", "\u2013", "\u2014")):
        return False
    if p.endswith((",", ";", ":")):
        return True
    first = n.lstrip("\"'\u00ab\u00a1\u00bf([")
    if first[:1].islower():
        return True
    last = p.split()[-1].lower().strip(".,;:!?\u2026\"'\u00bb\u201d)]")
    return last in CONT_WORDS


def _group_cues(cues):
    """Group line indexes that make up a single sentence."""
    groups = []
    i = 0
    while i < len(cues):
        j = i + 1
        while j < len(cues) and (j - i) < 3:
            prev, nxt = cues[j - 1], cues[j]
            if ms(nxt[0]) - ms(prev[1]) > 1200:
                break
            if not _continues(prev[2], nxt[2]):
                break
            joined = sum(len(cues[k][2]) for k in range(i, j + 1)) + (j - i)
            if joined > 220:
                break
            j += 1
        groups.append((i, j))
        i = j
    return groups


def _split_translation(translated, lengths):
    """Split a translation over N lines according to the original length."""
    n = len(lengths)
    if n <= 1:
        return [translated.strip()]
    words = translated.split()
    if not words:
        return [""] * n
    if len(words) < n:
        parts = [[] for _ in range(n)]
        for k, w in enumerate(words):
            parts[k].append(w)
        return [" ".join(p).strip() for p in parts]

    total_len = float(sum(max(1, L) for L in lengths))
    char_total = sum(len(w) + 1 for w in words)
    targets, acc = [], 0.0
    for L in lengths[:-1]:
        acc += max(1, L)
        targets.append(acc / total_len * char_total)

    bounds, c = [], 0
    for w in words:
        c += len(w) + 1
        bounds.append(c)

    cuts, prev = [], 0
    for k, t in enumerate(targets):
        lo = prev + 1
        hi = len(words) - (n - k - 1)
        if lo > hi:
            hi = lo
        best = min(range(lo, hi + 1), key=lambda x: abs(bounds[x - 1] - t))
        # if there is punctuation near the cut, prefer cutting there
        cands = [x for x in range(lo, hi + 1)
                 if words[x - 1][-1:] in ",;:!?\u2026."]
        if cands:
            bestp = min(cands, key=lambda x: abs(bounds[x - 1] - t))
            if abs(bounds[bestp - 1] - t) <= abs(bounds[best - 1] - t) + 8:
                best = bestp
        cuts.append(best)
        prev = best

    parts, start = [], 0
    for cut in cuts:
        parts.append(" ".join(words[start:cut]).strip())
        start = cut
    parts.append(" ".join(words[start:]).strip())
    return parts


def translate_cues(cues, src="en", dst="es", glossary=None, workers=6,
                   max_failures=6, retries=4):
    glossary = glossary or Glossary()
    originals = [c[2] for c in cues]

    # proper nouns the glossary does not cover: leave them as they are
    extras = set()
    for t in originals:
        for m in PROPER_RE.finditer(t):
            extras.add(m.group(0))
    # avoid freezing whole phrases that start with a common word ("The Burning Legion")
    # and possessive phrases ("Giant Spirit God's Secret Realm"), reordered elsewhere
    extras = {
        e for e in extras
        if "'" not in e and "\u2019" not in e
        and not any(w.lower().strip(".'\u2019-") in COMMON_WORDS for w in e.split())
    }

    groups = _group_cues(cues)

    prepared = []
    for a, b in groups:
        # "I and Long Haochen" -> "Long Haochen and I" (better Spanish order)
        t = " ".join(originals[k].replace("\n", " ") for k in range(a, b)).strip()
        t = re.sub(r"\bI and ([A-Z][\w'\u2019.-]*(?: [A-Z][\w'\u2019.-]*)*)", r"\1 and I", t)
        t = rewrite_possessives(t)
        pt, table = glossary.protect(t, extras)
        prepared.append((pt, table, [max(1, len(originals[k])) for k in range(a, b)]))

    results = [None] * len(cues)
    done = 0
    lock = threading.Lock()
    stop = threading.Event()
    failures = []
    consecutive = [0]

    def work(g):
        nonlocal done
        a, b = groups[g]
        pt, table, lengths = prepared[g]
        best, best_score = None, 99
        last_error = None

        for attempt in range(max(1, retries)):
            if stop.is_set():
                return
            try:
                out = translate_one(pt, src, dst)
            except ApiKeyError as e:
                last_error = e
                with lock:
                    failures.append((g, str(e)))
                    stop.set()
                return
            except TranslationError as e:
                last_error = e
                with lock:
                    consecutive[0] += 1
                    if max_failures > 0 and consecutive[0] >= max_failures:
                        failures.append((g, f"{max_failures} failures in a row: {e}"))
                        stop.set()
                if stop.is_set() and max_failures > 0:
                    return
                # growing wait before retrying (1.5s, 3s, 6s, 12s...)
                time.sleep(min(20.0, 1.5 * (2 ** attempt)))
                continue

            with lock:
                consecutive[0] = 0
            if not out:
                last_error = TranslationError("empty response")
                time.sleep(0.5 * (attempt + 1))
                continue

            fixed = restore(out, table)
            score = english_score(fixed)
            if score < best_score:
                best, best_score = fixed, score
            if score == 0:
                break
            time.sleep(0.3 * (attempt + 1))

        if best is None:
            if max_failures <= 0:
                # tolerant mode: keep the original text, as before
                best = restore(pt, table)
            else:
                with lock:
                    failures.append((g, str(last_error or "no response")))
                    stop.set()
                return

        parts = _split_translation(best, lengths)
        for k, part in zip(range(a, b), parts):
            if part:
                results[k] = part
        # if the split left an empty line, translate that line on its own
        for k in range(a, b):
            if results[k]:
                continue
            try:
                solo = translate_one(originals[k], src, dst)
            except TranslationError as e:
                if max_failures > 0:
                    with lock:
                        failures.append((g, str(e)))
                        stop.set()
                    return
                solo = None
            results[k] = solo or originals[k]
        with lock:
            done += 1
            pct = round(done * 100 / len(groups))
            print(f"\r  translating... {pct}% ({done}/{len(groups)})", end="", flush=True)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(work, range(len(groups))))
    print()

    if stop.is_set() or failures:
        motivo = failures[0][1] if failures else "the API is not responding"
        if any("TRANSLATE_API_KEY" in str(m) for _, m in failures):
            raise ApiKeyError(motivo)
        raise TranslationError(
            f"translation stopped because the API failed ({motivo}). "
            f"No partial subtitle was saved."
        )
    return results


CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")

COMMON_WORDS = {
    "the", "a", "an", "and", "but", "or", "if", "so", "no", "yes", "what", "who",
    "why", "how", "when", "where", "this", "that", "these", "those", "i", "you",
    "he", "she", "it", "we", "they", "my", "your", "his", "her", "our", "their",
    "let", "just", "now", "then", "not", "do", "did", "is", "are", "was", "were",
    "can", "could", "will", "would", "should", "must", "have", "has", "get", "go",
    "come", "here", "there", "all", "one", "two", "first", "last", "next", "good",
    "great", "oh", "ah", "hey", "well", "okay", "ok", "leader", "everyone", "stop",
    "wait", "look", "come", "run", "help", "sorry", "thank", "thanks", "please",
}

# ----------------------------------------------------------------------------
# Output
# ----------------------------------------------------------------------------

def write_srt(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
        for n, (start, end, text) in enumerate(rows, 1):
            text = text.replace("\u200b", "").replace("\xa0", " ").strip()
            f.write(f"{n}\n{start} --> {end}\n{text}\n\n")


def srt_to_ass_time(t):
    h, m, rest = t.split(":")
    s, millis = rest.split(",")
    total = ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(millis)
    cs = int(round(total / 10))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def read_ass_header(path):
    """Return everything before [Events] (styles included)."""
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    idx = raw.find("[Events]")
    return raw[:idx] if idx != -1 else ""


def ass_layout(path):
    """Per-cue ASS formatting, keyed by (start ms, end ms).

    Returns {key: (style, name, marginL, marginR, marginV, effect, lead_tags)}
    so every translated line can reuse the style, margins and leading override
    tags ({\\i1}, {\\an8}, ...) of the cue it came from.
    """
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    if "[Events]" not in raw:
        return {}
    fields = []
    layout = {}
    for line in raw.split("[Events]", 1)[1].splitlines():
        if line.lower().startswith("format:"):
            fields = [f.strip().lower() for f in line.split(":", 1)[1].split(",")]
            continue
        if not line.startswith("Dialogue:") or not fields:
            continue
        parts = line.split(":", 1)[1].lstrip().split(",", len(fields) - 1)
        if len(parts) < len(fields):
            continue
        ev = dict(zip(fields, parts))
        style = ev.get("style", "").strip()
        if not style or SKIP_STYLE_RE.match(style):
            continue
        m = re.match(r"^((?:\{[^}]*\})+)", ev.get("text", ""))
        tags = m.group(1) if m else ""
        tags = tags.replace("\r", "").replace("\n", "")
        try:
            key = (ms(ass_time_to_srt(ev.get("start") or "0:00:00.00")),
                   ms(ass_time_to_srt(ev.get("end") or "0:00:00.00")))
        except ValueError:
            continue
        layout[key] = (
            style,
            ev.get("name", "").strip(),
            (ev.get("marginl", "0") or "0").strip(),
            (ev.get("marginr", "0") or "0").strip(),
            (ev.get("marginv", "0") or "0").strip(),
            (ev.get("effect", "") or "").strip(),
            tags,
        )
    return layout


def pick_dialogue_style(path):
    """Style used by the most dialogue lines (usually 'Default')."""
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    if "[Events]" not in raw:
        return "Default"
    counts = {}
    for line in raw.split("[Events]", 1)[1].splitlines():
        if not line.startswith("Dialogue:"):
            continue
        parts = line.split(",", 9)
        if len(parts) < 10:
            continue
        style = parts[3].strip()
        if SKIP_STYLE_RE.match(style):
            continue
        text = re.sub(r"\{[^}]*\}", "", parts[9])
        text = text.replace("\\N", " ").replace("\\n", " ").strip()
        if not re.search(r"[A-Za-z]{2}", text):
            continue
        if is_noise(text) or re.match(r"^[mnlbc]\s+-?\d", text):
            continue
        counts[style] = counts.get(style, 0) + 1
    return max(counts, key=counts.get) if counts else "Default"


def probe_video_size(ffmpeg, video):
    r = run([ffmpeg, "-hide_banner", "-i", video])
    m = re.search(r"Video:.*?\b(\d{2,5})x(\d{2,5})\b", (r.stderr or "") + (r.stdout or ""))
    return (int(m.group(1)), int(m.group(2))) if m else (1920, 1080)


def ass_header_fallback(width, height, style="Default"):
    size = max(16, round(height * 0.058))
    margin = max(8, round(height * 0.0185))
    return (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {width}\n"
        f"PlayResY: {height}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: {style},Arial,{size},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,1,2,10,10,{margin},1\n\n"
    )


def write_ass(path, rows, header=None, style="Default", layout=None):
    """Write an ASS reusing the original styles and per-cue formatting.

    ``layout`` comes from :func:`ass_layout`: when a translated line matches the
    timing of an original cue, its style, margins, effect and leading override
    tags are reused.
    """
    if not header or "[V4+ Styles]" not in header:
        header = ass_header_fallback(1920, 1080, style)
    header = header.split("[Events]")[0].rstrip() + "\n\n"
    layout = layout or {}
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(header)
        f.write("[Events]\n")
        f.write("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        for start, end, text in rows:
            text = text.replace("\u200b", "").replace("\xa0", " ").strip()
            text = text.replace("\r\n", "\n").replace("\r", "\n")
            text = text.replace("{", "(").replace("}", ")")
            text = "\\N".join(part.strip() for part in text.split("\n"))
            cue_style, name, ml, mr, mv, effect, tags = layout.get(
                (ms(start), ms(end)), (style, "", "0", "0", "0", "", ""))
            f.write(
                f"Dialogue: 0,{srt_to_ass_time(start)},{srt_to_ass_time(end)},"
                f"{cue_style},{name},{ml},{mr},{mv},{effect},{tags}{text}\n"
            )


def load_fixes(paths):
    """Read files of the form 'generated text => correct text'."""
    rules = []
    for p in paths:
        if p and Path(p).is_file():
            for line in Path(p).read_text(encoding="utf-8-sig").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=>" not in line:
                    continue
                a, b = line.split("=>", 1)
                if a.strip():
                    rules.append((a.strip(), b.strip()))
    return rules


def apply_fixes(text, rules):
    for a, b in rules:
        if a in text:
            text = text.replace(a, b)
    return text


# --- article/gender agreement for the glossary terms ---
# (gender, plural)
TERM_GENDER = {}
for _t in ("Legión Alianza Fortaleza Cueva Torre Ciudad Corona Guerra Diosa Orden "
           "Barrera Forma Defensa Parada Bestia Llama Reliquia Grieta Escuela Lanza "
           "Armadura Oleada Furia Sierra Tierra Luna Estrella Noche Muerte Vida Luz "
           "Tormenta Tempestad Danza Reversión Prueba Evaluación Batalla Victoria "
           "Derrota Maldición Bendición Invocación Ascensión Reencarnación Creación "
           "Aniquilación Erradicación Retribución Santa Puerta Sombra Arena Marea "
           "Espada Sangre Montaña Región Ciudadela Aldea Zona Provincia Isla Base Refinería "
           "Expansión Primera Segunda Tercera Cuarta Quinta Sexta Séptima Octava Novena Décima "
           "Reina").split():
    TERM_GENDER[_t] = ("f", False)
for _t in ("Templo Paso Pilar Escuadrón Reino Palacio Sello Nivel Grado Continente "
           "Territorio Salón Dique Baluarte Veredicto Decreto Escudo Carnero Fuego "
           "Hilo Cristal Hechizo Silencio Descenso Ejército Emperador Rey Dios Demonio "
           "Espíritu Ángel Dragón Caballero Señor Abuelo Hermano Granero Mundo Cielo "
           "Sol Corazón Núcleo Poder Ataque Golpe Arte Torneo Equipo Guardián Maestro "
           "Sénior Calvo Campo Bosque Río Volcán Desierto Valle Puente Castillo Portal "
           "Clan Grupo Consejo Camino").split():
    TERM_GENDER[_t] = ("m", False)
for _t in ("Legiones Alianzas Fortalezas Cuevas Ciudades Coronas Guerras Diosas "
           "Órdenes Barreras Formas Defensas Paradas Bestias Llamas Reliquias Grietas "
           "Escuelas Lanzas Armaduras Oleadas Furias Sierras Tierras Lunas Estrellas "
           "Noches Muertes Vidas Luces Tormentas Tempestades Danzas Pruebas "
           "Evaluaciones Batallas Victorias Derrotas Maldiciones Bendiciones "
           "Invocaciones Ascensiones Reencarnaciones Creaciones Aniquilaciones "
           "Erradicaciones Retribuciones Santas Puertas Sombras Arenas Mareas Espadas "
           "Sangres Almas Montañas Regiones Ciudadelas Aldeas Zonas Provincias Islas Bases "
           "Fundiciones Forjas Expansiones").split():
    TERM_GENDER[_t] = ("f", True)
for _t in ("Templos Pasos Pilares Escuadrones Reinos Palacios Sellos Niveles Grados "
           "Continentes Territorios Salones Diques Baluartes Veredictos Decretos "
           "Escudos Carneros Fuegos Hilos Cristales Hechizos Silencios Descensos "
           "Ejércitos Emperadores Reyes Dioses Demonios Espíritus Ángeles Dragones "
           "Caballeros Señores Abuelos Hermanos Graneros Mundos Cielos Soles Corazones "
           "Núcleos Poderes Ataques Golpes Artes Torneos Equipos Guardianes Maestros "
           "Calvos Campos Bosques Ríos Volcanes Desiertos Valles Puentes Castillos "
           "Portales Clanes Grupos Consejos Caminos").split():
    TERM_GENDER[_t] = ("m", True)

_TERM_RE = re.compile(
    r"\b(el|la|los|las|del|al|un|una|unos|unas|de la|de las|de los|a la|a las|a los)"
    r"\s+(" + "|".join(re.escape(t) for t in sorted(TERM_GENDER, key=len, reverse=True)) + r")\b",
    re.I,
)


def _fix_article(m):
    art, term = m.group(1), m.group(2)
    # only capitalized terms (proper nouns); do not touch "campo de batalla"
    if term[:1].islower():
        return m.group(0)
    key = next((k for k in TERM_GENDER if k.lower() == term.lower()), term)
    gender, plural = TERM_GENDER.get(key, ("m", False))
    low = art.lower()
    if low in ("el", "la", "los", "las"):
        new = ("las" if gender == "f" else "los") if plural else ("la" if gender == "f" else "el")
    elif low.startswith("del") or low.startswith("de "):
        new = ("de las" if gender == "f" else "de los") if plural else ("de la" if gender == "f" else "del")
    elif low.startswith("al") or low.startswith("a "):
        new = ("a las" if gender == "f" else "a los") if plural else ("a la" if gender == "f" else "al")
    else:
        new = ("unas" if gender == "f" else "unos") if plural else ("una" if gender == "f" else "un")
    if art[:1].isupper():
        new = new[:1].upper() + new[1:]
    return f"{new} {term}"


# --- repair English leftovers in already translated subtitles ---
_EN_CONTRACTIONS = [
    (r"\bIt's\b", "Es"), (r"\bWhere's\b", "¿Dónde está"), (r"\bHow's\b", "¿Cómo está"),
    (r"\bWhat's\b", "¿Qué es"), (r"\bThat's\b", "Eso es"), (r"\bHe's\b", "Él es"),
    (r"\bShe's\b", "Ella es"), (r"\bLet's\b", "Vamos a"), (r"\bI'm\b", "Soy"),
    (r"\bYou're\b", "Eres"), (r"\bWe're\b", "Somos"), (r"\bThey're\b", "Son"),
    (r"\bI've\b", "He"), (r"\bYou've\b", "Has"), (r"\bWe've\b", "Hemos"),
    (r"\bThey've\b", "Han"), (r"\bI'll\b", "Voy a"), (r"\bYou'll\b", "Vas a"),
]

# words after "Name's" that mean it is not an English possessive
_POSS_NON_NOUN = {
    "solo", "sólo", "correcto", "bromeaba", "aquí", "ahora", "muy", "un", "una",
    "unos", "unas", "el", "la", "los", "las", "lo", "que", "de", "en", "a", "por",
    "para", "con", "sin", "no", "sí", "es", "está", "estaba", "estábamos", "ha",
    "han", "he", "había", "será", "son", "fue", "era", "tiene", "tengo", "podemos",
    "puede", "debe", "deben", "va", "van", "voy", "y", "o", "pero", "como", "cuando",
    "donde", "porque", "si", "ya", "también", "todo", "todos", "más", "menos",
}
_POSS_SKIP = "|".join(sorted(_POSS_NON_NOUN, key=len, reverse=True))

_NAME = r"[A-ZÁÉÍÓÚÑ][\w'’.+-]*(?:\s+[A-ZÁÉÍÓÚÑ][\w'’.+-]*){0,4}"
_POSS_BEFORE = re.compile(rf"\b({_NAME})['’]s\s+([A-Za-zÁÉÍÓÚÑáéíóúñ][\wáéíóúñ]*)")
_POSS_AFTER = re.compile(
    r"\b((?i:el|la|los|las|un|una|del|de la|de los|de las)\s+"
    r"[a-záéíóúñ][\wáéíóúñ]*(?:\s+[a-záéíóúñ][\wáéíóúñ]*){0,3})\s+"
    rf"({_NAME})['’]s\b")
_POSS_DE = re.compile(rf"\b(de|del)\s+({_NAME})['’]s\b")
_POSS_LEFT = re.compile(rf"\b({_NAME})['’]s\b(?!\s+(?:{_POSS_SKIP})\b)")


def fix_english_contractions(text):
    for pat, rep in _EN_CONTRACTIONS:
        text = re.sub(pat, rep, text)
    return text


def fix_possessives_es(text):
    """Turn leftovers such as \"Long Haochen's grupo\" into Spanish."""
    def before(m):
        name, noun = m.group(1), m.group(2)
        if noun.lower() in _POSS_NON_NOUN:
            return m.group(0)
        return f"{noun} de {name}"

    def after(m):
        prefix, name = m.group(1), m.group(2)
        # if the sentence already ends in a preposition ("la ubicacion de"),
        # the possessive is handled by the _POSS_DE rule, not here
        if re.search(r"\b(de|del|a|en|con|por|para|sin|sobre|bajo|contra|"
                     r"hacia|desde|hasta)$", prefix, re.I):
            return m.group(0)
        return f"{prefix} de {name}"

    def de(m):
        return f"{m.group(1)} {m.group(2)}"

    def left(m):
        return f"de {m.group(1)}"

    for _ in range(3):
        new = _POSS_AFTER.sub(after, text)
        new = _POSS_BEFORE.sub(before, new)
        new = _POSS_DE.sub(de, new)
        new = _POSS_LEFT.sub(left, new)
        if new == text:
            break
        text = new
    return text


_FEM_PREP = re.compile(
    r"\b(de|en|a|por|para|con|sin|sobre|bajo|contra|hacia|desde|hasta)\s+"
    r"(Alianza|Legión|Fortaleza|Cueva|Ciudad|Corona|Guerra|Diosa|Orden|Barrera|"
    r"Forma|Defensa|Parada|Bestia|Llama|Reliquia|Grieta|Escuela|Lanza|Armadura|"
    r"Oleada|Furia|Sierra|Tierra|Luna|Estrella|Noche|Muerte|Vida|Luz|Tormenta|"
    r"Tempestad|Danza|Prueba|Evaluación|Batalla|Maldición|Bendición|Invocación|"
    r"Ascensión|Reencarnación|Creación|Aniquilación|Erradicación|Retribución|"
    r"Santa|Puerta|Sombra|Arena|Marea|Espada|Sangre|Montaña|Región|Ciudadela|"
    r"Aldea|Zona|Provincia|Isla)\b",
)
_MASC_PREP = re.compile(
    r"\b(de|en|a|por|para|con|sin|sobre|bajo|contra|hacia|desde|hasta)\s+"
    r"(Templo|Paso|Pilar|Escuadrón|Reino|Palacio|Sello|Nivel|Grado|Continente|"
    r"Territorio|Salón|Dique|Baluarte|Veredicto|Decreto|Escudo|Carnero|Fuego|"
    r"Hilo|Cristal|Hechizo|Silencio|Descenso|Ejército|Emperador|Rey|Demonio|Dios|"
    r"Espíritu|Ángel|Dragón|Caballero|Señor|Abuelo|Hermano|Granero|Mundo|Cielo|"
    r"Sol|Corazón|Núcleo|Poder|Ataque|Golpe|Arte|Torneo|Equipo|Guardián|Maestro|"
    r"General|Comandante|Líder|Capitán|Sacerdote|Obispo|Tío|Heredero|"
    r"Campo|Bosque|Río|Volcán|Desierto|Valle|Puente|Castillo|Portal|Clan|Grupo|"
    r"Consejo|Camino)\b",
)


def _fix_prep_fem(m):
    prep, term = m.group(1), m.group(2)
    new = f"{prep.lower()} la" if prep[:1].islower() else f"{prep} la"
    return f"{new} {term}"


def _fix_prep_masc(m):
    prep, term = m.group(1), m.group(2)
    low = prep.lower()
    if low == "de":
        new = "del"
    elif low == "a":
        new = "al"
    else:
        new = f"{low} el"
    if prep[:1].isupper():
        new = new[:1].upper() + new[1:]
    return f"{new} {term}"


_PERSON_NAMES = [
    "Long Haochen", "Han Yu", "Yang Wenzhao", "Wang Yuanyuan", "Sima Xian",
    "Duan Yi", "Mai Dou", "Andumali", "Austin Griffin", "Baimeng", "Haoyue",
    "Hao Yue", "Chen Ying", "Fang Zhu", "Huang Yi", "Xing Xuan", "Feng Xiu",
    "Long Xingyu", "Mu Ning", "Wang Xinwei", "Xiazhe", "San Shui", "Lin Chen",
    "Ruo Shui", "Li Xin", "Li Xuefei", "Lin Xin", "Cai'er", "Ye Xiaolei",
    "Ying'er", "Ying", "Jiang Hu", "Ye Wushang", "Mei Na", "Shui Juqing",
    "Sheng Cai'er", "Samsara",
]
_ART_NAME = re.compile(
    r"\b(el|la|los|las|del|al)\s+(" +
    "|".join(re.escape(n) for n in sorted(_PERSON_NAMES, key=len, reverse=True)) +
    r")\b")


def load_person_names(path):
    """Add the names from a 'names.txt' file (one per line).

    Each series can list its characters without touching the code: this
    removes the article the engine sometimes adds ("el Naruto" -> "Naruto").
    Returns how many new names were added.
    """
    global _ART_NAME
    path = Path(path)
    if not path.is_file():
        return 0
    existentes = {n.lower() for n in _PERSON_NAMES}
    anadidos = 0
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name = line.split("#", 1)[0].strip()
        if len(name) < 2 or not name[0].isupper():
            continue
        if name.lower() in existentes:
            continue
        _PERSON_NAMES.append(name)
        existentes.add(name.lower())
        anadidos += 1
    if anadidos:
        names = sorted(_PERSON_NAMES, key=len, reverse=True)
        _ART_NAME = re.compile(
            r"\b(el|la|los|las|del|al)\s+(" +
            "|".join(re.escape(n) for n in names) + r")\b")
    return anadidos


def _fix_art_name(m):
    art, name = m.group(1).lower(), m.group(2)
    if art == "del":
        return f"de {name}"
    if art == "al":
        return f"a {name}"
    return name


def fix_placeholders(text):
    """Remove leftover glossary placeholder tokens (ZXQ12ZXQ)."""
    return re.sub(r"ZXQ\d+ZXQ", "", text)


def polish_text(text, lang="es"):
    """Safe fixes for spacing, punctuation and (for Spanish) articles/gender."""
    t = text.replace("\u200b", "").replace("\xa0", " ").strip()
    t = fix_placeholders(t)

    if lang != "es":
        # Language-neutral cleanup only: never apply Spanish grammar rules
        # (opening "¿"/"¡", articles, contractions) to another language.
        t = re.sub(r"[ \t]{2,}", " ", t)
        t = re.sub(r"\s+([,.;:!?])", r"\1", t)
        t = re.sub(r"([,;:!?])(?=[^\s\d.,;:!?»”\"')\]])", r"\1 ", t)
        t = re.sub(r"\.{4,}", "...", t)
        t = re.sub(r"\s+([»”])", r"\1", t)
        t = re.sub(r"([«“])\s+", r"\1", t)
        return t.strip()

    t = fix_english_contractions(t)
    t = fix_possessives_es(t)
    # "el Long Haochen" -> "Long Haochen" (names take no article)
    t = _ART_NAME.sub(_fix_art_name, t)
    t = _FEM_PREP.sub(_fix_prep_fem, t)
    t = _MASC_PREP.sub(_fix_prep_masc, t)
    t = _TERM_RE.sub(_fix_article, t)
    # "el los Seis Pasos" -> "los Seis Pasos" (double article)
    t = re.sub(r"\b(?:el|la)\s+(los|las)\b", r"\1", t)
    # leftover English article
    t = re.sub(r"\bThe\s+(?=[A-ZÁÉÍÓÚÑ])", "el ", t)
    # plurals with a number: "el 72 Pilares" -> "los 72 Pilares"
    t = re.sub(r"\bel (\d+) (Pilares|Escuadrones|Demonios|Dioses|Templos|Pasos|"
               r"Guardias|Reliquias|Bestias|Llamas|Artes)\b", r"los \1 \2", t)
    # contractions
    t = re.sub(r"\bde el\b", "del", t, flags=re.I)
    t = re.sub(r"\ba el\b", "al", t, flags=re.I)
    t = re.sub(r"\bdel de\b", "del", t, flags=re.I)
    t = re.sub(r"\bde del\b", "del", t, flags=re.I)
    t = re.sub(r"\ba al\b", "al", t, flags=re.I)
    t = re.sub(r"\bal a\b", "al", t, flags=re.I)
    t = re.sub(r"\bdel los\b", "de los", t, flags=re.I)
    t = re.sub(r"\bdel las\b", "de las", t, flags=re.I)
    t = re.sub(r"\bal los\b", "a los", t, flags=re.I)
    t = re.sub(r"\bal las\b", "a las", t, flags=re.I)
    t = re.sub(r"\bde de\b", "de", t, flags=re.I)
    # spacing and punctuation
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    # do not split consecutive marks (?!, ?!, ...) or closing quotes
    t = re.sub(r"([,;:!?])(?=[^\s\d.,;:!?»”\"')\]])", r"\1 ", t)
    t = re.sub(r"\.{4,}", "...", t)
    t = re.sub(r"([¡¿])\s+", r"\1", t)
    t = re.sub(r"\s+([»”])", r"\1", t)
    t = re.sub(r"([«“])\s+", r"\1", t)
    # opening marks: only in sentences that start with a capital letter
    # (lowercase starts are usually a continuation of the previous line)
    if (t.endswith("!") and "¡" not in t and "!" not in t[:-1]
            and re.match(r"^[A-ZÁÉÍÓÚÑ]", t)):
        t = "¡" + t
    if (t.endswith("?") and "¿" not in t and "?" not in t[:-1]
            and re.match(r"^[A-ZÁÉÍÓÚÑ]", t)):
        t = "¿" + t
    # capital letter only after ¡ or ¿
    t = re.sub(r"^([¡¿])([a-záéíóúñ])", lambda m: m.group(1) + m.group(2).upper(), t)
    return t.strip()


def pulir_texto(text):
    """Backward-compatible alias for Spanish text polishing."""
    return polish_text(text, "es")


def mux(ffmpeg, video, sub, out, n_subs, lang="spa", title="Spanish"):
    cmd = [
        ffmpeg, "-y", "-v", "error", "-i", video, "-i", sub,
        "-map", "0", "-map", "1", "-c", "copy",
        f"-metadata:s:s:{n_subs}", f"language={lang}",
        f"-metadata:s:s:{n_subs}", f"title={title}",
        out,
    ]
    print(f"  creating {Path(out).name} (this may take several minutes)...")
    run(cmd, check=True)
    return out


# ---------------------------------------------------------------------------
# Languages
# ---------------------------------------------------------------------------
# MKV files tag tracks with 3-letter codes (eng, spa, chi, jpn...).
# 2-letter codes and English or Spanish names are accepted too, so you can
# write --lang en / eng / English / ingles interchangeably.
_LANG_ALIASES = {
    "english": "eng", "en": "eng", "ingles": "eng", "ingl\u00e9s": "eng",
    "spanish": "spa", "es": "spa", "espanol": "spa", "espa\u00f1ol": "spa",
    "castellano": "spa",
    "chinese": "chi", "zh": "chi", "zho": "chi", "cmn": "chi",
    "mandarin": "chi", "chino": "chi",
    "japanese": "jpn", "ja": "jpn", "jp": "jpn",
    "japones": "jpn", "japon\u00e9s": "jpn",
    "korean": "kor", "ko": "kor", "coreano": "kor",
    "portuguese": "por", "pt": "por", "portugues": "por", "portugu\u00e9s": "por",
    "french": "fre", "fr": "fre", "fra": "fre", "frances": "fre", "franc\u00e9s": "fre",
    "german": "ger", "de": "ger", "deu": "ger", "aleman": "ger", "alem\u00e1n": "ger",
    "italian": "ita", "it": "ita", "italiano": "ita",
    "russian": "rus", "ru": "rus", "ruso": "rus",
    "arabic": "ara", "ar": "ara", "arabe": "ara", "\u00e1rabe": "ara",
    "thai": "tha", "th": "tha", "tailandes": "tha", "tailand\u00e9s": "tha",
    "vietnamese": "vie", "vi": "vie", "vietnamita": "vie",
    "indonesian": "ind", "id": "ind", "indonesio": "ind",
    "malay": "may", "ms": "may", "msa": "may", "malayo": "may",
    "turkish": "tur", "tr": "tur", "turco": "tur",
    "hindi": "hin", "hi": "hin",
    "dutch": "dut", "nl": "dut", "nld": "dut",
    "neerlandes": "dut", "neerland\u00e9s": "dut",
    "polish": "pol", "pl": "pol", "polaco": "pol",
    "ukrainian": "ukr", "uk": "ukr", "ucraniano": "ukr",
}

# short code for the file suffix and the translation API
_LANG_SHORT = {
    "eng": "en", "spa": "es", "chi": "zh", "jpn": "ja", "kor": "ko",
    "por": "pt", "fre": "fr", "ger": "de", "ita": "it", "rus": "ru",
    "ara": "ar", "tha": "th", "vie": "vi", "ind": "id", "may": "ms",
    "tur": "tr", "hin": "hi", "dut": "nl", "pol": "pl", "ukr": "uk",
}

# name for the track inside the muxed MKV
_LANG_NAMES = {
    "eng": "English", "spa": "Espa\u00f1ol", "chi": "Chino", "jpn": "Japon\u00e9s",
    "kor": "Coreano", "por": "Portugu\u00e9s", "fre": "Franc\u00e9s", "ger": "Alem\u00e1n",
    "ita": "Italiano", "rus": "Ruso", "ara": "\u00c1rabe", "tha": "Tailand\u00e9s",
    "vie": "Vietnamita", "ind": "Indonesio", "may": "Malayo", "tur": "Turco",
    "hin": "Hindi", "dut": "Neerland\u00e9s", "pol": "Polaco", "ukr": "Ucraniano",
}


def lang_code(value):
    """Normalize 'English', 'en' or 'eng' to the internal 3-letter code (eng)."""
    v = (value or "").strip().lower().replace("_", "-")
    if not v:
        return ""
    return _LANG_ALIASES.get(v, v)


def short_code(value):
    """Return the short code (en, es, zh...) for the suffix and the API."""
    c = lang_code(value)
    return _LANG_SHORT.get(c, c)


def match_lang(track_lang, wanted):
    """Compare the MKV tag (eng) with what was requested (en, English...)."""
    t, w = lang_code(track_lang), lang_code(wanted)
    if not t or not w:
        return False
    return t == w or (len(t) >= 2 and len(w) >= 2 and t[:2] == w[:2])


def load_idiomas(path):
    """Read 'source = en' and 'target = es' from a languages file (optional)."""
    cfg = {}
    path = Path(path)
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.split("#", 1)[0].strip()
            if "=" in line:
                k, v = line.split("=", 1)
                k, v = k.strip().lower(), v.strip()
                if k and v:
                    cfg[k] = v
    return cfg


def find_config(folder, *names):
    """Return the first existing config file in folder (English name first)."""
    folder = Path(folder)
    for name in names:
        path = folder / name
        if path.is_file():
            return path
    return folder / names[0]


def main():
    ap = argparse.ArgumentParser(
        description="Create translated subtitles from the subtitle track of an MKV.",
        epilog=(
            "translation engines (environment variables):\n"
            "  TRANSLATE_ENGINE=GT|LT|DLA|CTA   GT is the default (unofficial Google endpoint)\n"
            "  TRANSLATE_API_KEY=...            required for DLA and CTA, optional for LT\n"
            "  TRANSLATE_URL=...                override the service URL (self-hosted LT, proxy)\n"
            "See docs/translation-engines.md for setup and terms of use."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("video", help=".mkv (or .mp4) file")
    ap.add_argument("--mux", action="store_true", help="also create an MKV with the new subtitle muxed in")
    ap.add_argument("--stream", type=int, help="absolute index of the subtitle track to use")
    ap.add_argument("--track-title", metavar="TEXT", default=None,
                    help="use the subtitle track whose title contains TEXT (case-insensitive)")
    ap.add_argument("--list-tracks", action="store_true",
                    help="only list the subtitle tracks of the video and exit")
    ap.add_argument("--lang", "--source-lang", dest="lang", default=None,
                    help="source subtitle language: en, eng, English... "
                         "(default: languages.txt, then en)")
    ap.add_argument("--to", "--target-lang", dest="to", default=None,
                    help="target language: es, pt, English... "
                         "(default: languages.txt, then es)")
    ap.add_argument("-o", "--output", help="output SRT file")
    ap.add_argument("--glossary", help="glossary file with 'original = translation' lines (default: glossary.txt)")
    ap.add_argument("--fix", "--corrections", dest="fix",
                    help="corrections file with 'original => corrected' lines (default: corrections.txt)")
    ap.add_argument("--workers", type=int, default=3, help="simultaneous translation requests")
    ap.add_argument("--retries", dest="retries", type=int, default=4,
                    help="attempts per sentence before giving up (default: 4)")
    ap.add_argument("--max-failures", dest="max_failures", type=int, default=6,
                    help="stop after N consecutive API failures (0 = never stop; default: 6)")
    args = ap.parse_args()

    try:
        engine = translation_engine()
    except TranslationError as e:
        sys.exit(f"[ERROR] {e}")
    print(f"engine: {engine} - {ENGINE_NAMES[engine]}")
    if not args.list_tracks:
        require_api_key(engine)

    video = Path(args.video).expanduser().resolve()
    if not video.is_file():
        sys.exit(f"File not found: {video}")

    ffmpeg = find_ffmpeg()
    print(f"ffmpeg: {ffmpeg}")
    print(f"video : {video.name}")

    # per-series language defaults, overridden by --lang/--to
    cfg_path = find_config(video.parent, "languages.txt", "idiomas.txt")
    if not cfg_path.is_file():
        cfg_path = find_config(Path(__file__).parent, "languages.txt", "idiomas.txt")
    cfg = load_idiomas(cfg_path)
    origen = args.lang or cfg.get("origen") or cfg.get("source") or "en"
    destino = args.to or cfg.get("destino") or cfg.get("target") or "es"
    print(f"language: {origen} -> {destino}  (codes {short_code(origen)} -> {short_code(destino)})")

    subs = probe_subtitles(ffmpeg, str(video))
    if not subs:
        sys.exit("The file has no subtitle tracks.")
    print("subtitle tracks found:")
    for s in subs:
        extra = [x for x in (s["title"], "forced" if s.get("forced") else "") if x]
        suffix = ("  [" + ", ".join(extra) + "]") if extra else ""
        print(f"  #{s['index']}  {s['codec']:<8} lang={s['lang'] or '?':<4}{suffix}")

    chosen = choose_track(ffmpeg, str(video), subs,
                          stream=args.stream, lang=origen,
                          track_title=args.track_title)
    print(f"using track #{chosen['index']} ({describe_track(chosen)})")

    if args.list_tracks:
        return

    suffix = "." + short_code(destino)
    out_srt = Path(args.output) if args.output else video.with_name(video.stem + suffix + ".srt")
    if not out_srt.name.lower().endswith(".srt"):
        out_srt = out_srt.with_suffix(".srt")

    ass_header = ""
    dialogue_style = "Default"
    cue_layout = {}
    with tempfile.TemporaryDirectory() as td:
        if chosen["codec"] in ("ass", "ssa", "mov_text", "txt", "text"):
            tmp = Path(td) / "sub.ass" if chosen["codec"] in ("ass", "ssa") else Path(td) / "sub.srt"
            fmt = "ass" if chosen["codec"] in ("ass", "ssa") else "srt"
            run([ffmpeg, "-y", "-v", "error", "-i", str(video), "-map", f"0:{chosen['index']}",
                 "-c:s", fmt, "-f", fmt, str(tmp)], check=True)
            cues = parse_ass(tmp) if fmt == "ass" else parse_srt(tmp)
            if fmt == "ass":
                ass_header = read_ass_header(tmp)
                dialogue_style = pick_dialogue_style(tmp)
                cue_layout = ass_layout(tmp)
        else:
            tmp = Path(td) / "sub.srt"
            run([ffmpeg, "-y", "-v", "error", "-i", str(video), "-map", f"0:{chosen['index']}",
                 "-c:s", "srt", "-f", "srt", str(tmp)], check=True)
            cues = parse_srt(tmp)

    cues = dedupe(cues)
    if short_code(origen) == "en":
        cues = [c for c in cues if not (CJK_RE.search(c[2]) and not re.search(r"[A-Za-z]", c[2]))]
    cues.sort(key=lambda c: ms(c[0]))
    if not cues:
        sys.exit("No dialogue text found in the subtitle (only drawings/effects).")
    print(f"dialogue lines: {len(cues)}")

    gpath = Path(args.glossary) if args.glossary else find_config(video.parent, "glossary.txt", "glosario.txt")
    if not gpath.is_file() and not args.glossary:
        gpath = find_config(Path(__file__).parent, "glossary.txt", "glosario.txt")
    glossary = Glossary.load(gpath)
    if glossary.pairs:
        print(f"glossary: {gpath.name} ({len(glossary.pairs)} terms)")

    npath = find_config(video.parent, "names.txt", "nombres.txt")
    if not npath.is_file():
        npath = find_config(Path(__file__).parent, "names.txt", "nombres.txt")
    n_names = load_person_names(npath)
    if n_names:
        print(f"names: {npath.name} ({n_names} names)")

    print("translating...")
    try:
        tr = translate_cues(cues, short_code(origen), short_code(destino), glossary,
                            max(1, args.workers),
                            max(0, args.max_failures),
                            max(1, args.retries))
    except ApiKeyError as e:
        print()
        print(f"[ERROR] {e}")
        print("No .srt was written. If the engine uses a key, set TRANSLATE_API_KEY; "
              "otherwise check TRANSLATE_URL.")
        sys.exit(3)
    except TranslationError as e:
        print()
        print(f"[ERROR] {e}")
        print("No .srt was written. Check your connection or wait a while and try again.")
        sys.exit(3)

    fpath = Path(args.fix) if args.fix else find_config(video.parent, "corrections.txt", "correcciones.txt")
    if not fpath.is_file() and not args.fix:
        fpath = find_config(Path(__file__).parent, "corrections.txt", "correcciones.txt")
    rules = load_fixes([fpath])
    if rules:
        print(f"corrections: {fpath.name} ({len(rules)} rules)")
        tr = [polish_text(apply_fixes(t, rules), short_code(destino)) for t in tr]
    else:
        tr = [polish_text(t, short_code(destino)) for t in tr]

    rows = [(c[0], c[1], t) for c, t in zip(cues, tr)]
    write_srt(out_srt, rows)
    print(f"OK -> {out_srt}")

    # ASS with the same styles/position as the original subtitle, line by line.
    # Use this one so it does not overlap the burned-in Chinese text.
    out_ass = out_srt.with_suffix(".ass")
    if not ass_header:
        w, h = probe_video_size(ffmpeg, str(video))
        ass_header = ass_header_fallback(w, h, dialogue_style)
    write_ass(out_ass, rows, ass_header, dialogue_style, cue_layout)
    print(f"OK -> {out_ass}")

    if args.mux:
        code = short_code(destino)
        out_mkv = video.with_name(video.stem + "." + code + ".mkv")
        mux(ffmpeg, str(video), str(out_ass), str(out_mkv), len(subs),
            lang=lang_code(destino), title=_LANG_NAMES.get(lang_code(destino), code))
        print(f"OK -> {out_mkv}")


if __name__ == "__main__":
    main()

