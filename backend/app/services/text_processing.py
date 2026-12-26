"""
Text cleaning: normalization, tokenization, stopword removal and lemmatization.

NLTK's stopword list and WordNet lemmatizer are used when available. If the
corpora are missing and can't be downloaded (offline machines, locked-down
CI), a built-in stopword list and a conservative suffix lemmatizer take over,
so the pipeline never hard-fails on missing NLP data.
"""

from __future__ import annotations

import logging
import re
import threading
import unicodedata
from functools import lru_cache

from app.config import settings

log = logging.getLogger(__name__)

_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u00a0": " ",
    "\u200b": "",
    "\u2022": "•",
    "\uf0b7": "•",
    "\u25aa": "•",
    "\u25cf": "•",
}
_BULLET_RE = re.compile(r"^\s*(?:[•\-\*▪◦●‣⁃–—]|\d+[.)])\s+")
_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#/.\-]*[a-z0-9+#]|[a-z0-9]")

_FALLBACK_STOPWORDS = set(
    [
        "a",
        "about",
        "above",
        "after",
        "again",
        "against",
        "all",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "being",
        "below",
        "between",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "doing",
        "down",
        "during",
        "each",
        "few",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "he",
        "her",
        "here",
        "hers",
        "herself",
        "him",
        "himself",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "itself",
        "just",
        "me",
        "more",
        "most",
        "my",
        "myself",
        "no",
        "nor",
        "not",
        "now",
        "of",
        "off",
        "on",
        "once",
        "only",
        "or",
        "other",
        "our",
        "ours",
        "ourselves",
        "out",
        "over",
        "own",
        "same",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "theirs",
        "them",
        "themselves",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "until",
        "up",
        "very",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "you",
        "your",
        "yours",
        "yourself",
        "yourselves",
        "would",
        "also",
        "etc",
        "via",
        "within",
        "across",
        "per",
    ]
)
# Words that are frequent in JDs/resumes but carry no matching signal.
DOMAIN_STOPWORDS = {
    "experience",
    "experienced",
    "year",
    "years",
    "strong",
    "ability",
    "able",
    "excellent",
    "good",
    "great",
    "work",
    "working",
    "role",
    "team",
    "join",
    "looking",
    "candidate",
    "plus",
    "preferred",
    "required",
    "including",
    "using",
    "use",
    "new",
    "well",
    "related",
    "help",
    "make",
    "ideal",
    "responsibility",
    "requirement",
    "skill",
    "knowledge",
    "understanding",
    "familiarity",
    "proficiency",
    "proficient",
    "nice",
    "bonus",
    "must",
    "company",
    "opportunity",
    "day",
    "based",
    "will",
    "want",
    "need",
    "you",
    "we",
    "our",
    "us",
    "like",
    "least",
    "solid",
    "hands",
    "hand",
    "highly",
    "demonstrated",
    "proven",
    "track",
    "record",
    "minimum",
    "etc",
    "ideally",
    "senior",
    "junior",
    "mid",
    "level",
    "e.g",
    "i.e",
    "responsible",
    "within",
    "across",
    "part",
    "high",
}

_lock = threading.Lock()
_state: dict = {"stopwords": None, "lemmatizer": None, "backend": None}


def _try_nltk() -> tuple[set[str] | None, object | None]:
    try:
        import nltk
    except ImportError:
        return None, None

    def installed(resource: str) -> bool:
        # The downloader leaves some corpora (wordnet, omw-1.4) zipped, and
        # nltk.data.find("corpora/wordnet") does not match "wordnet.zip" even
        # though the corpus readers load from it. Check both forms so a
        # pre-installed corpus is used offline instead of re-downloaded.
        for candidate in (resource, f"{resource}.zip"):
            try:
                nltk.data.find(candidate)
                return True
            except LookupError:
                continue
        return False

    def ensure(resource: str, package: str) -> bool:
        if installed(resource):
            return True
        if not settings.nltk_auto_download:
            log.warning("NLTK '%s' is not installed and NLTK_AUTO_DOWNLOAD=0; using the built-in fallback", package)
            return False
        try:
            return bool(nltk.download(package, quiet=True, raise_on_error=True))
        except Exception as exc:  # network errors, permission errors
            log.warning("Could not download NLTK '%s': %s", package, exc)
            return False

    stop = None
    lemmatizer = None
    if ensure("corpora/stopwords", "stopwords"):
        try:
            from nltk.corpus import stopwords

            stop = set(stopwords.words("english"))
        except Exception as exc:
            log.warning("NLTK stopwords unavailable: %s", exc)
    if ensure("corpora/wordnet", "wordnet"):
        ensure("corpora/omw-1.4", "omw-1.4")
        try:
            from nltk.stem import WordNetLemmatizer

            candidate = WordNetLemmatizer()
            candidate.lemmatize("tests")  # forces corpus load; raises if broken
            lemmatizer = candidate
        except Exception as exc:
            log.warning("WordNet lemmatizer unavailable: %s", exc)
    return stop, lemmatizer


def init_nlp() -> str:
    """Load NLP resources once. Returns a short description of the backend in use."""
    with _lock:
        if _state["backend"]:
            return _state["backend"]
        stop, lemmatizer = _try_nltk()
        _state["stopwords"] = (stop or _FALLBACK_STOPWORDS) | DOMAIN_STOPWORDS
        _state["lemmatizer"] = lemmatizer
        _state["backend"] = "nltk-wordnet" if lemmatizer else "rule-based"
        log.info("Text preprocessing backend: %s", _state["backend"])
        return _state["backend"]


def _stopwords() -> set[str]:
    if _state["stopwords"] is None:
        init_nlp()
    return _state["stopwords"]


def _fallback_lemma(token: str) -> str:
    if len(token) <= 4 or not token.isalpha():
        return token
    if token.endswith("ies"):
        return token[:-3] + "y"
    if token.endswith(("sses", "shes", "ches", "xes", "zes")):
        return token[:-2]
    if token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


@lru_cache(maxsize=50_000)
def lemmatize(token: str) -> str:
    if _state["backend"] is None:
        init_nlp()
    lemmatizer = _state["lemmatizer"]
    if lemmatizer is None or not token.isalpha():
        return _fallback_lemma(token)
    noun = lemmatizer.lemmatize(token, pos="n")
    if noun != token:
        return noun
    return lemmatizer.lemmatize(token, pos="v")


# ── Normalization ────────────────────────────────────────────────────────────


def normalize_text(text: str) -> str:
    """Clean raw extracted text while keeping line structure (needed for sections)."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    for src, dst in _LIGATURES.items():
        text = text.replace(src, dst)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # pdfminer emits "(cid:N)" for glyphs without a unicode mapping. At the start
    # of a line it is almost always a bullet symbol; elsewhere it's noise.
    text = re.sub(r"(?m)^[ \t]*\(cid:\d+\)[ \t]*", "• ", text)
    text = re.sub(r"\(cid:\d+\)", "", text)
    # Re-join words hyphenated across line breaks: "develop-\nment" → "development"
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    # Strip control characters except newline/tab
    text = "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z]{2,}", text or ""))


def is_stopword(token: str) -> bool:
    return token in _stopwords()


def tokenize(text: str) -> list[str]:
    return [t.strip(".-/") for t in _TOKEN_RE.findall((text or "").lower()) if t.strip(".-/")]


def content_tokens(text: str) -> list[str]:
    """Lowercased, stopword-free, lemmatized tokens."""
    stop = _stopwords()
    out = []
    for tok in tokenize(text):
        if tok in stop or len(tok) < 2 or tok.isdigit():
            continue
        lemma = lemmatize(tok)
        if lemma in stop:
            continue
        out.append(lemma)
    return out


def clean_for_vectorizer(text: str) -> str:
    return " ".join(content_tokens(text))


def strip_bullet(line: str) -> str:
    return _BULLET_RE.sub("", line).strip()


def is_bullet(line: str) -> bool:
    return bool(_BULLET_RE.match(line))


_DATE_HINT_RE = re.compile(r"\b(?:19|20)\d{2}\b|\bpresent\b", re.I)


def _is_short_heading(line: str) -> bool:
    words = line.rstrip(":").split()
    return 0 < len(words) <= 4 and (line.isupper() or line.istitle() or line.endswith(":"))


def merge_wrapped_lines(lines: list[str]) -> list[str]:
    """Re-join lines that a PDF extractor broke mid-sentence.

    A line continues the previous unit when it isn't a bullet, heading or dated
    role line, and either starts lowercase/with a digit or the previous unit
    hasn't reached sentence-ending punctuation. Bullet markers are kept on the
    first line so callers can still tell bullets apart."""
    units: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            units.append("")  # paragraph break marker
            continue
        prev = units[-1] if units else ""
        starts_new = (
            not prev
            or _is_short_heading(prev)
            or is_bullet(line)
            or _is_short_heading(line)
            or bool(_DATE_HINT_RE.search(line) and not line[:1].islower())
        )
        if not starts_new:
            continuation = line[:1].islower() or line[:1].isdigit() or line[:1] in ",;)%&"
            if continuation or not re.search(r"[.!?:;]$", prev):
                units[-1] = f"{prev} {line}"
                continue
        units.append(line)
    return [u for u in units if u]


def split_sentences(text: str, min_words: int = 4, max_words: int = 60) -> list[str]:
    """Sentence-like units: wrapped lines are re-joined, bullets become their own
    unit, and long units are split further on sentence punctuation."""
    units = [strip_bullet(u) for u in merge_wrapped_lines((text or "").split("\n"))]
    sentences: list[str] = []
    for unit in units:
        for part in re.split(r"(?<=[.!?;])\s+(?=[A-Z])", unit):
            words = part.split()
            if len(words) < min_words:
                continue
            if len(words) > max_words:
                for i in range(0, len(words), max_words):
                    chunk = " ".join(words[i : i + max_words])
                    if len(chunk.split()) >= min_words:
                        sentences.append(chunk)
            else:
                sentences.append(part.strip())
    return sentences
