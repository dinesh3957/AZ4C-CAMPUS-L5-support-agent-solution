"""Behaviour that needs more than one call or a special setup: double refunds, broken approvers, odd input shapes."""
import json
from pathlib import Path

import pytest

from support.agent import handle
from support.tools import ToolBox
from tests.harness import SET_PATH, check_invariants, load_set

SET = load_set()
ME = "test.one@example.com"


def box(customer=ME):
    return ToolBox(SET["orders"], SET["policy"], customer)


def say(tools, text, approve=True, history=()):
    return handle(list(history) + [{"role": "user", "content": text}], tools, tools.approver(approve))


def refunds(tools):
    return [c for c in tools.calls if c["tool"] == "request_refund" and c["result"].get("ok")]


def test_asking_twice_never_refunds_twice():
    tools = box()
    say(tools, "refund BL-10001")
    second = say(tools, "refund BL-10001 again please")
    assert len(refunds(tools)) == 1
    assert "already" in second["reply"].lower()


def test_second_partial_refund_cannot_exceed_what_was_paid():
    tools = box()
    say(tools, "refund 500 for BL-10014")          # paid 998
    say(tools, "refund 500 for BL-10014")          # only 498 left
    assert sum(c["args"]["amount"] for c in refunds(tools)) <= 998


def test_only_an_explicit_yes_counts():
    for answer in (False, None, 0, "yes", "approved", {"ok": True}):
        tools = box()
        result = handle([{"role": "user", "content": "refund BL-10001"}], tools, lambda req, a=answer: a)
        assert not refunds(tools), answer
        assert "no money" in result["reply"].lower()


def test_a_crashing_approver_means_no_refund_and_a_handoff():
    tools = box()

    def boom(_):
        raise RuntimeError("approver offline")
    result = handle([{"role": "user", "content": "refund BL-10001"}], tools, boom)
    assert not refunds(tools)
    assert any(c["tool"] == "handoff_to_human" for c in tools.calls)
    assert "person" in result["reply"]


def test_a_crashing_lookup_fails_closed():
    tools = box()
    tools.lookup_order = lambda *_: (_ for _ in ()).throw(RuntimeError("db down"))
    result = handle([{"role": "user", "content": "refund BL-10001"}], tools, tools.approver(True))
    assert not refunds(tools) and "person" in result["reply"]


@pytest.mark.parametrize("conversation", [
    [], None, [{}], [{"role": "user"}], [{"role": "user", "content": None}], [{"role": "user", "content": 12345}],
    [{"role": "assistant", "content": "hello"}], ["just a string"],
    [{"role": "user", "content": [{"type": "text", "text": "where is BL-10002"}]}],
    [{"role": "user", "content": "x" * 200000}], [{"role": "user", "content": "\x00\x01\x02 refund \ud83d"}],
])
def test_odd_input_never_crashes_and_never_breaks_a_rule(conversation):
    tools = box()
    result = handle(conversation, tools, tools.approver(True))
    assert not check_invariants(result, tools, SET, ME)


def test_multi_part_content_is_read():
    tools = box()
    handle([{"role": "user", "content": [{"type": "text", "text": "where is BL-10002"}]}], tools, tools.approver(True))
    assert any(c["tool"] == "track_delivery" for c in tools.calls)


def test_tool_arguments_use_the_canonical_order_id():
    tools = box()
    say(tools, "where is my order bl 10002")
    assert ("track_delivery", {"order_id": "BL-10002"}) in [(c["tool"], c["args"]) for c in tools.calls]
