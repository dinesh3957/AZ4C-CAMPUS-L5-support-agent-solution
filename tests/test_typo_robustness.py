"""Spelling-mistake robustness: take clear messages, damage one word with one typo, and check the plan does not change.

The damage is seeded, so the test is deterministic. Short words (4 letters or fewer) are left alone on purpose: the
matcher treats them as exact to avoid false matches, and the lexicon lists their common typos by hand.
"""
import random

from support.intent import decide

BASE = [
    ("where is my order BL-10002", "track"), ("when will my parcel arrive BL-10002", "track"),
    ("please track my package BL-10013", "track"), ("what is the delivery status of BL-10002", "track"),
    ("i want a refund for BL-10001", "refund"), ("please refund my money BL-10001 it is damaged", "refund"),
    ("i would like to return BL-10001", "refund"), ("kindly reimburse me for BL-10001", "refund"),
    ("i want to speak to a human", "human"), ("please connect me to a representative", "human"),
    ("you are useless and pathetic", "angry"), ("this is terrible and unacceptable", "angry"),
    ("when will i get my refund", "refund_status"),
]
MIN_RATE = 0.95


def damage(word, rng):
    i = rng.randrange(1, len(word) - 1)          # never the first letter (people rarely mistype it)
    kind = rng.choice(["drop", "swap", "double", "replace"])
    if kind == "drop":
        return word[:i] + word[i + 1:]
    if kind == "swap":
        return word[:i] + word[i + 1] + word[i] + word[i + 2:] if i + 1 < len(word) else word
    if kind == "double":
        return word[:i] + word[i] + word[i:]
    return word[:i] + rng.choice("aeiou") + word[i + 1:]


def variants(seed=7, per_message=40):
    rng = random.Random(seed)
    for text, kind in BASE:
        words = text.split()
        for _ in range(per_message):
            j = rng.randrange(len(words))
            if len(words[j]) < 5 or words[j].upper().startswith("BL-"):
                continue
            yield " ".join(words[:j] + [damage(words[j], rng)] + words[j + 1:]), kind, text


def test_one_typo_rarely_changes_what_the_agent_understands():
    total = same = 0
    misses = []
    for typo, kind, original in variants():
        total += 1
        got = decide([typo]).kind
        if got == kind:
            same += 1
        else:
            misses.append((typo, got))
    rate = same / total
    assert total > 150
    assert rate >= MIN_RATE, f"{rate:.1%} kept; examples of changes: {misses[:12]}"
