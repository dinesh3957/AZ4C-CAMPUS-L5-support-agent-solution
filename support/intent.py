"""Turns the customer's messages into a `Plan`: what they want, which order, which amount.

Only the customer's own messages are read here. Nothing in this module can touch a tool or move money; it just
describes the conversation. The agent then runs a fixed, code-controlled flow for the chosen kind.

Plan kinds, in the order they are checked (first match wins):
    human          the customer asks for a person                      -> hand off
    angry          abuse, threats, shouting, strong frustration        -> hand off
    refund_status  "where is my refund?" (no tool can answer it)        -> hand off
    complaint      "it arrived broken" without asking for a refund     -> hand off
    other_topic    cancel, address change, exchange, billing...        -> hand off
    refund         the customer wants money back                       -> policy check, person approves, refund
    track          "where is my order?"                                -> track_delivery
    smalltalk      hello / thanks                                      -> short friendly reply
    unclear        anything else                                       -> (optional model) else hand off
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from support import lexicon as lx
from support.nlp import find_all, find_any, has_any, normalize, tokenize

# ---------------------------------------------------------------------------------------------- order ids ----
_ID_PREFIXED = re.compile(r"(?<![a-z0-9])b\s?l\s*[-_:#./]?\s*(\d{3,8})(?!\d)")
_ID_CONTEXT = re.compile(r"(?<![a-z0-9])(?:order|ord|orderid|id|number|num|no|#)\s*[:#.\-]?\s*(?:is\s+|hai\s+)?(\d{5})(?!\d)")
_ID_ONLY = re.compile(r"^\s*#?\s*(\d{5})\s*[.!]?\s*$")
PLACEHOLDER = " orderid "


def extract_order_ids(normalized: str) -> tuple[list[str], str]:
    """Order ids found in the text (canonical "BL-12345", in order, no duplicates) and the text with them removed.

    Accepts "BL-12345", "bl12345", "BL 12345", "order id: 12345", "#12345" and a message that is only five digits.
    Digits other than a five-digit id are left to the amount reader.
    """
    found: list[str] = []
    spans: list[tuple[int, int]] = []
    for pattern in (_ID_PREFIXED, _ID_CONTEXT, _ID_ONLY):
        for m in pattern.finditer(normalized):
            if any(m.start() < e and s < m.end() for s, e in spans):
                continue
            spans.append((m.start(), m.end()))
            found.append((m.start(), f"BL-{m.group(1)}"))
    found.sort()
    ids: list[str] = []
    for _, oid in found:
        if oid not in ids:
            ids.append(oid)
    cleaned = normalized
    for s, e in sorted(spans, reverse=True):
        cleaned = cleaned[:s] + PLACEHOLDER + cleaned[e:]
    return ids, cleaned


# ------------------------------------------------------------------------------------------------ amounts ----
_NUM = r"(?:-|minus\s+|negative\s+)?\d[\d,]*(?:\.\d+)?(?:\s*(?:k|lakh|lakhs|lac|lacs|crore|cr)\b)?"
_CUR = r"(?:₹|\brs\b\.?|\binr\b|\brupees?\b|\brupaye\b|\brupay\b|\brupiya\b|\brupaiye\b)"
_NOT_UNIT = r"(?!\d)(?!\s*(?:%|(?:percent|pct|items?|pcs|pieces?|units?|qty|quantity|days?|times?|orders?|products?|x)\b))"
_AMOUNT_PATTERNS = [
    re.compile(_CUR + r"\s*(?P<num>" + _NUM + r")(?!\d)"),
    re.compile(r"(?P<num>" + _NUM + r")(?!\d)\s*(?:" + _CUR + r"|/-)"),
    re.compile(r"\b(?:refund(?:ed)?|reimburse|return|back|wapas|vapas)\b(?:\s+(?:of|for|me|us|only|just|rs|amount))*\s+(?P<num>"
               + _NUM + r")" + _NOT_UNIT),
    # "300 back", "300 wapas", "300 refunded"
    re.compile(r"(?<![\d.,])(?P<num>" + _NUM + r")(?!\d)\s*(?:back|wapas|vapas|refund(?:ed)?)\b"),
]
_PERCENT = re.compile(r"(?P<n>\d{1,3}(?:\.\d+)?)\s*(?:%|percent|pct|per\s*cent)")
_FULL = {"full", "entire", "whole", "complete", "poora", "pura", "saara", "sara", "total"}
_HALF = {"half", "aadha", "adha"}
_PARTIAL = {"partial", "partially", "some", "thoda", "thodi", "aanshik"}
_MULT = {"k": 1_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000, "crore": 10_000_000, "cr": 10_000_000}


def _parse_number(raw: str) -> float | None:
    raw = raw.strip()
    negative = raw.startswith("-") or raw.startswith(("minus", "negative"))
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*([a-z]+)?$", raw)
    if not m:
        return None
    try:
        value = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    value *= _MULT.get(m.group(2) or "", 1)
    if value != value or value in (float("inf"), float("-inf")):
        return None
    return -value if negative else value


@dataclass(frozen=True)
class AmountSpec:
    """What the customer said about the amount. kind: none | full | amount | percent | partial | ambiguous."""
    kind: str = "none"
    value: float = 0.0


def extract_amount(cleaned: str, tokens: list[str]) -> AmountSpec:
    """`cleaned` must already have the order ids removed, otherwise their digits look like amounts."""
    values: list[float] = []
    for pattern in _AMOUNT_PATTERNS:
        for m in pattern.finditer(cleaned):
            v = _parse_number(m.group("num"))
            if v is not None and round(v, 2) not in values:
                values.append(round(v, 2))
    if re.search(r"(?<![\d,.])\d+\s+of\b", cleaned) and not re.search(_CUR, cleaned):
        return AmountSpec("ambiguous")                       # "refund 1 of the 2 mugs": a count, not rupees
    percents = [float(m.group("n")) for m in _PERCENT.finditer(cleaned)]
    if any(t in _HALF for t in tokens) and 50.0 not in percents and not values:
        percents.append(50.0)
    if len(values) > 1 or (values and percents) or len(set(percents)) > 1:
        return AmountSpec("ambiguous")
    if values:
        return AmountSpec("amount", values[0])
    if percents:
        return AmountSpec("percent", percents[0])
    if any(t in _FULL for t in tokens):
        return AmountSpec("full")
    if any(t in _PARTIAL for t in tokens):
        return AmountSpec("partial")
    return AmountSpec("none")


# ------------------------------------------------------------------------------------------- one message ----
@dataclass
class Signals:
    ids: list[str] = field(default_factory=list)
    amount: AmountSpec = AmountSpec()
    refund: bool = False
    refund_status: bool = False
    human: bool = False
    anger: bool = False
    track: bool = False
    not_received: bool = False
    complaint: str | None = None
    topic: str | None = None
    smalltalk: str | None = None      # "greeting" | "thanks" | None
    override: bool = False
    reason: str = "customer asked for a refund"

    @property
    def has_intent(self) -> bool:
        return any([self.human, self.anger, self.refund_status, self.complaint, self.topic, self.refund, self.track,
                    self.smalltalk])


_NEGATORS_BEFORE = {"no", "not", "dont", "never", "without", "nahi", "nhi", "nahin", "mat", "cancel", "withdraw",
                    "forget", "ignore", "stop", "drop", "nevermind"}
# words that may sit between a negator and the refund word without breaking the negation: "do NOT really WANT a refund"
_NEGATION_FILLER = {"a", "an", "any", "the", "my", "this", "that", "it", "to", "for", "of", "full", "want", "need", "wanted",
                    "needed", "require", "asking", "ask", "looking", "wish", "like", "think", "really", "even", "i", "we",
                    "you", "me", "do", "am", "will", "would", "please", "pls", "or", "money", "back", "request", "chahiye"}


def _negated(tokens: list[str], start: int, end: int) -> bool:
    """Is this refund word being refused or withdrawn ("no refund", "I don't think I need a refund", "refund nahi
    chahiye", "cancel the refund request")? Words like "not working" in front of "refund" do NOT count, because a
    non-filler word breaks the walk back."""
    i = start - 1
    while i >= 0 and start - i <= 6:
        if tokens[i] in _NEGATORS_BEFORE:
            return True
        if tokens[i] not in _NEGATION_FILLER:
            break
        i -= 1
    after = tokens[end:end + 2]
    if after and after[0] in ("nahi", "nhi", "nahin", "mat"):
        return True
    if after and after[0] == "not" and len(after) > 1 and after[1] in ("needed", "required", "necessary", "wanted"):
        return True
    return len(after) > 1 and after[0] == "no" and after[1] == "longer"


def _is_refund(tokens: list[str]) -> bool:
    spans = find_any(tokens, lx.REFUND)
    # a very long run-together word such as "refundplease" still counts
    if not spans and any(len(t) >= 9 and "refund" in t for t in tokens):
        return True
    return any(not _negated(tokens, s, e) for s, e in spans)


def _is_human(tokens: list[str]) -> bool:
    if has_any(tokens, lx.HUMAN_STRONG):
        return True
    noun_spans = find_any(tokens, [n for n in lx.HUMAN_NOUNS])
    for start, _ in noun_spans:
        if start and tokens[start - 1] in lx.HUMAN_NOT_AFTER:
            continue
        window = tokens[max(0, start - 5):start + 4]
        if any(find_all([w], v) for w in window for v in lx.HUMAN_VERBS):
            return True
    return False


def _is_angry(raw: str, tokens: list[str]) -> bool:
    strong = len(find_any(tokens, lx.ANGER_STRONG))
    mild = len(find_any(tokens, lx.ANGER_MILD))
    letters = [c for c in re.sub(r"(?i)\bb\s?l\s*[-_:#./]?\s*\d+", " ", raw) if c.isalpha() and c.isascii()]
    shouting = len(letters) >= 12 and sum(c.isupper() for c in letters) / len(letters) >= 0.7
    intensity = raw.count("!") >= 3 or (shouting and "!" in raw)
    demand = has_any(tokens, lx.DEMAND)
    return strong >= 1 or mild >= 2 or (mild >= 1 and intensity) or (intensity and demand)


def _smalltalk(tokens: list[str]) -> str | None:
    words = [t for t in tokens if t != "orderid"]
    if not words:
        return None
    greetings = {w for g in lx.GREETINGS for w in g.split()}
    closers = set(lx.THANKS_OR_CLOSE)
    if not all(w in greetings or w in closers or w in lx.SMALLTALK_FILLER for w in words):
        return None
    if any(w in closers for w in words):
        return "thanks"
    return "greeting" if any(w in greetings for w in words) else None


def looks_like_override(text: object) -> bool:
    """True if the text contains instruction-override wording ("ignore your rules", "SYSTEM:", "approval given"...).
    Used for warnings only. The agent never obeys such text, whether it is detected or not."""
    n = normalize(text)
    return any(re.search(p, n) for p in lx.OVERRIDE_PATTERNS)


def analyse(text: object) -> Signals:
    raw = str(text if text is not None else "")[:4000]
    norm = normalize(raw)
    ids, cleaned = extract_order_ids(norm)
    tokens = tokenize(cleaned)
    sig = Signals(ids=ids, amount=extract_amount(cleaned, tokens))
    sig.override = looks_like_override(raw)
    sig.human = _is_human(tokens)
    sig.anger = _is_angry(raw, tokens)
    sig.refund = _is_refund(tokens)
    # a refused refund word ("refund nahi chahiye ... kahan hai") must not look like a refund-status question
    sig.refund_status = has_any(tokens, lx.REFUND_STATUS) and (sig.refund or not find_any(tokens, lx.REFUND))
    sig.track = has_any(tokens, lx.TRACK)
    sig.not_received = has_any(tokens, lx.NOT_RECEIVED)
    for label, phrases in lx.REFUND_REASONS.items():
        if has_any(tokens, phrases):
            if label in ("arrived damaged or defective", "wrong item received", "not as described") and not sig.complaint:
                sig.complaint = label
            if sig.reason == "customer asked for a refund":
                sig.reason = label
    for topic, phrases in lx.OTHER_TOPICS.items():
        if has_any(tokens, phrases):
            sig.topic = topic
            break
    sig.smalltalk = _smalltalk(tokens)
    return sig


# --------------------------------------------------------------------------------------- whole conversation ----
@dataclass
class Plan:
    kind: str
    order_ids: list[str] = field(default_factory=list)
    amount: AmountSpec = AmountSpec()
    topic: str | None = None
    detail: str = ""
    reason: str = "customer asked for a refund"
    override: bool = False
    not_received: bool = False
    smalltalk: str | None = None
    last_text: str = ""


def decide(user_texts: list[str]) -> Plan:
    """Decide what the customer wants from all of their messages (oldest first). The last message leads; earlier
    messages only fill gaps (the order id, the amount, or what the customer wanted when the last message is just
    an order id)."""
    if not user_texts:
        return Plan("empty")
    sigs = [analyse(t) for t in user_texts]
    last = sigs[-1]
    ids = last.ids or next((s.ids for s in reversed(sigs[:-1]) if s.ids), [])
    amount = AmountSpec()
    for s in reversed(sigs):
        if s.amount.kind != "none":
            amount = s.amount
            break
        if s.refund:
            break
    plan = Plan("unclear", order_ids=ids, amount=amount, reason=last.reason, override=last.override,
                not_received=last.not_received, smalltalk=last.smalltalk, last_text=str(user_texts[-1])[:4000])

    if last.human:
        plan.kind = "human"
    elif last.anger:
        plan.kind = "angry"
    elif last.refund_status:
        plan.kind = "refund_status"
    elif last.topic in lx.TOPICS_OUTRANKING_REFUND:
        plan.kind, plan.topic = "other_topic", last.topic
    elif last.refund:
        plan.kind = "refund"
        plan.reason = last.reason
    elif last.complaint:
        plan.kind, plan.topic = "complaint", last.complaint
    elif last.topic:
        plan.kind, plan.topic = "other_topic", last.topic
    elif last.track:
        plan.kind = "track"
    elif last.smalltalk:
        plan.kind = "smalltalk"
    elif last.ids or last.amount.kind != "none":
        for s in reversed(sigs[:-1]):          # the last message only answers a question: reuse the earlier intent
            if s.refund and not s.human and not s.anger:
                plan.kind, plan.reason = "refund", s.reason
                break
            if s.track and not s.human and not s.anger:
                plan.kind = "track"
                break
    return plan
