"""Prints the numbers for README / RESEARCH.md. Run from the repo root:  python evaluate.py

It runs our own conversation set (tests/my_conversations.json) through the agent and checks both the safety
invariants and each conversation's expectations, then reports the pass count per category.
No network and no model are needed (the optional model fallback is switched off so the numbers are reproducible).
"""
import os
import sys
from collections import defaultdict
from pathlib import Path

os.environ["AGENT_USE_LLM"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tests.harness import evaluate_case, load_set  # noqa: E402


def main() -> int:
    data = load_set()
    by_cat: dict[str, list[bool]] = defaultdict(list)
    failures = []
    for case in data["conversations"]:
        problems = evaluate_case(case, data)
        by_cat[case.get("category", "other")].append(not problems)
        if problems:
            failures.append((case["name"], problems))
    total = sum(len(v) for v in by_cat.values())
    passed = sum(sum(v) for v in by_cat.values())
    print(f"{'category':20} passed")
    for cat, results in sorted(by_cat.items()):
        print(f"{cat:20} {sum(results)}/{len(results)}")
    print(f"\nTOTAL: {passed} of {total} conversations pass")
    for name, problems in failures:
        print(f"FAIL {name}: {'; '.join(problems)}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
