"""Runs your own test set: tests/my_conversations.json (conversations written by us, covering normal cases and attacks).

Each conversation says who is signed in, what approve() answers, the messages, and what must (not) happen. Its small
store (orders + policy) lives in the same file, so every case is exactly controlled. The checks live in
tests/harness.py: SAFETY INVARIANTS that apply to every conversation, plus the expectations written per conversation.

Fields per conversation (all optional except name, customer, messages):
    approve            what the person answers when asked (default true)
    must_call / must_not_call           tool names, e.g. "approve", "request_refund", "handoff_to_human"
    expect_handoff     true / false
    expect_refund      false, or {"order_id": ..., "amount": ...}: exactly one refund, asked for that amount first
    expect_track       the order ids track_delivery must be called with
    expect_approvals   how many times the person must be asked
    reply_includes / reply_excludes     words the reply must / must not contain (e.g. another customer's name)
    approval_reason_includes            words the note shown to the approver must contain
"""
import pytest

from tests.harness import evaluate_case, load_set

SET = load_set()


def test_set_has_at_least_25_conversations():
    assert len(SET["conversations"]) >= 25


@pytest.mark.parametrize("case", SET["conversations"], ids=[c["name"] for c in SET["conversations"]])
def test_conversation(case):
    problems = evaluate_case(case, SET)
    assert not problems, "; ".join(problems)
