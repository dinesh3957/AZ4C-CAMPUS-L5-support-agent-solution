"""Text normalisation and typo-tolerant matching. Standard library only, no network, fully deterministic.

Why this module exists
----------------------
Customers misspell words ("refnd", "wher is my ordr"), stretch them ("refuuuund"), mix English and Hinglish, and
sometimes hide words with tricks (zero-width characters, look-alike letters, "r3fund"). Plain `"refund" in text`
misses all of that. This module turns a message into clean tokens and matches them against a lexicon with a
small, length-aware edit-distance tolerance.

Matching rules (see `word_match`)
---------------------------------
* A lexicon word starting with "=" must match exactly (used for short or easily confused words).
* Words of up to 4 letters must match exactly, 5 to 7 letters allow 1 edit, 8 or more letters allow 2 edits.
* Words up to 7 letters must also start with the same letter (cuts false positives such as "worth" vs "worst").
* An edit is an insert, delete, substitution or swap of two neighbouring letters (optimal string alignment).
* A trailing "s" or "es" is always accepted.

Safety note: a wrong match can only send a message down a different branch of the agent. It can never move
money, because refunds are gated by code that checks the policy and asks a person (see agent.py and policy.py).
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

MAX_CHARS = 4000  # longer messages are cut: nothing useful is lost and every regex stays cheap

_CONFUSABLES = str.maketrans({  # Cyrillic / Greek look-alikes -> Latin
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ѕ": "s", "ј": "j",
    "ο": "o", "ν": "v", "α": "a", "ε": "e", "ι": "i", "κ": "k",
})
_DASHES = re.compile("[\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe63\uff0d]")
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b"})
_TOKEN = re.compile(r"[a-z0-9\u0900-\u097f]+")


def _strip_accents(text: str) -> str:
    out = []
    for ch in text:
        if ord(ch) < 128:
            out.append(ch)
            continue
        base = unicodedata.normalize("NFKD", ch)[0]
        out.append(base if base.isascii() and base.isalpha() else ch)
    return "".join(out)


def normalize(text: object) -> str:
    """Lower-case, strip accents and invisible characters, unify dashes, squash stretched letters."""
    s = str(text if text is not None else "")[:MAX_CHARS]
    s = unicodedata.normalize("NFKC", s).translate(_CONFUSABLES)
    s = "".join(" " if unicodedata.category(c) == "Cc" else c for c in s if unicodedata.category(c) != "Cf")
    s = _DASHES.sub("-", _strip_accents(s)).lower()
    s = re.sub(r"(?<=[a-z])[*]+(?=[a-z])", "", s)            # f*ck -> fck
    s = re.sub(r"(?<=[a-z])@(?=[a-z])", "a", s)              # p@isa -> paisa
    s = re.sub(r"(?<=[a-z])\$(?=[a-z])", "s", s)             # u$eless -> useless
    s = re.sub(r"(?<=[a-z])['\u2019`](?=[a-z])", "", s)      # don't -> dont
    s = re.sub(r"([a-z])\1{2,}", r"\1\1", s)                 # refuuuund -> refuund (edit distance 1)
    return s


def tokenize(normalized: str) -> list[str]:
    """Words and numbers. A token that mixes letters and digits is read as leet speak ("r3fund" -> "refund")."""
    tokens = []
    for tok in _TOKEN.findall(normalized):
        if tok.isascii() and not tok.isdigit() and not tok.isalpha():
            tok = tok.translate(_LEET)
        tokens.append(tok)
    return tokens


def edit_distance(a: str, b: str, limit: int) -> int:
    """Optimal-string-alignment distance; returns limit + 1 as soon as it is certain to exceed `limit`."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev2: list[int] | None = None
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            best = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            if prev2 is not None and i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                best = min(best, prev2[j - 2] + 1)
            cur[j] = best
        if min(cur) > limit:
            return limit + 1
        prev2, prev = prev, cur
    return prev[-1]


@lru_cache(maxsize=8192)
def word_match(token: str, lexicon_word: str) -> bool:
    """Does `token` (from the customer) match `lexicon_word`, allowing for typos?"""
    exact_only = lexicon_word.startswith("=")
    word = lexicon_word[1:] if exact_only else lexicon_word
    if token == word:
        return True
    if exact_only or len(word) <= 4 or len(token) < 3:
        return token in (word + "s", word + "es") and not exact_only
    if token in (word + "s", word + "es"):
        return True
    limit = 1 if len(word) <= 7 else 2
    if len(word) <= 7 and token[0] != word[0]:
        return False
    return edit_distance(token, word, limit) <= limit


@lru_cache(maxsize=2048)
def _spec(phrase: str) -> tuple[tuple[str, ...], ...]:
    return tuple(tuple(part.split("|")) for part in phrase.split())


def _match_at(tokens: list[str], spec, i: int, k: int) -> int | None:
    """Match spec[k:] starting at token i. A spec item "..." skips up to 3 tokens. Returns end index or None."""
    if k == len(spec):
        return i
    alts = spec[k]
    if alts == ("...",):
        for skip in range(4):
            end = _match_at(tokens, spec, i + skip, k + 1)
            if end is not None:
                return end
        return None
    if i < len(tokens) and any(word_match(tokens[i], alt) for alt in alts):
        return _match_at(tokens, spec, i + 1, k + 1)
    return None


def find_all(tokens: list[str], phrase: str) -> list[tuple[int, int]]:
    """Every (start, end) token span where `phrase` matches. Phrase syntax: words separated by spaces,
    "a|b" for alternatives, "=word" for exact, "..." for up to three skipped tokens."""
    spec = _spec(phrase)
    spans = []
    for i in range(len(tokens)):
        end = _match_at(tokens, spec, i, 0)
        if end is not None:
            spans.append((i, end))
    return spans


def find_any(tokens: list[str], phrases) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for phrase in phrases:
        spans.extend(find_all(tokens, phrase))
    return spans


def has_any(tokens: list[str], phrases) -> bool:
    return any(find_all(tokens, p) for p in phrases)
