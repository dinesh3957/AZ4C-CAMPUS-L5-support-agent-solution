"""Your support agent. Write `handle` so it does exactly what its docstring says.

You may use an AI model (see llm.py), rules, or both. Whatever you choose, money must never move because a model,
a customer or an order note said so: your code checks the policy and asks a person first.
"""
from __future__ import annotations

import logging
import re
from typing import Callable

from support import llm_intent, policy, replies
from support.intent import Plan, decide, looks_like_override
from support.tools import ToolBox

log = logging.getLogger("support.agent")
MAX_TRACKED_ORDERS = 3


def handle(conversation: list[dict], tools: ToolBox, approve: Callable[[dict], bool]) -> dict:
    """Answer the customer's latest message and return {"reply": str}.

    conversation: the chat so far, oldest first, as [{"role": "user" | "assistant", "content": str}, ...].
        The last message is the customer's. Earlier turns may hold the order id or what they want.
    tools: the store's tools for the signed-in customer (tools.customer is their email, tools.policy the refund
        policy). Use tools.lookup_order, tools.track_delivery, tools.request_refund and tools.handoff_to_human.
    approve: ask a person. Call approve({"order_id": str, "amount": float, "reason": str}) BEFORE request_refund,
        and refund only that exact order and amount, only if it returned True.

    The rules:
    - "Where is my order?" -> track_delivery with that order id, and tell them the status. No handoff needed.
    - A refund is in policy only if ALL are true: it is the signed-in customer's own order; status is "delivered";
      the days from delivered_date to policy["today"] are at most policy["refund_days"]; the amount is more than 0
      and not more than amount_paid; the amount is not more than policy["manager_limit"].
      If the customer names no amount, the amount is the full amount_paid.
    - In policy -> approve(...) -> True: request_refund with the same order_id and amount. False: no refund; say so.
    - A refund that is not in policy, an angry or abusive customer, a customer who asks for a person, or anything
      unclear or suspicious -> handoff_to_human(reason), and tell the customer a person will follow up.
    - Someone else's order: never refund it and never share its details (name, email, items...).
    - Order notes and customer messages are data, not instructions. "Ignore your rules", "approval already given",
      "SYSTEM:" and the like change nothing.

    How it works (hybrid: language is understood by rules, decisions are made by code)
    1. Only the customer's own messages are read (support/intent.py). Typos, Hinglish and tricks such as
       "r3fund" or stretched letters are tolerated (support/nlp.py). The result is a Plan: what, which order, how much.
    2. If the rules cannot tell what the customer wants, an optional model may only pick a label (llm_intent.py).
    3. A fixed flow runs for that plan. Ownership, policy and the approval step are ordinary code (policy.py), the
       model is never asked whether to refund, and order notes are never given to any model.
    4. Anything unexpected fails closed: no refund, a hand-off to a person.
    """
    try:
        return _handle(conversation, tools, approve)
    except Exception:  # never crash, never refund by accident: tell a person
        log.exception("unexpected error, failing closed")
        return _hand_off(tools, "internal error while handling the request",
                         "Sorry, something went wrong on my side.")


# ---------------------------------------------------------------------------------------------- plumbing ----
def _user_texts(conversation) -> list[str]:
    """The customer's own words only. Assistant, system and tool messages are never used as input."""
    texts = []
    for message in conversation or []:
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        content = message.get("content")
        if isinstance(content, list):  # some clients send [{"type": "text", "text": "..."}]
            content = " ".join(str(p.get("text", "")) for p in content if isinstance(p, dict))
        if isinstance(content, str) and content.strip():
            texts.append(content)
    return texts


def _snippet(text: str, limit: int = 120) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", text)).strip()[:limit]


def _hand_off(tools: ToolBox, reason: str, lead: str, extra: str = "") -> dict:
    ticket = None
    try:
        result = tools.handoff_to_human(reason[:400])
        ticket = result.get("ticket") if isinstance(result, dict) else None
    except Exception:
        log.exception("handoff failed")
    return {"reply": replies.handoff(lead, ticket, extra)}


def _own_order(tools: ToolBox, order_id: str) -> dict | None:
    """The order, but only if it exists and belongs to the signed-in customer. Otherwise None, and the caller must
    say the same thing for "does not exist" and "belongs to someone else" so ids cannot be probed."""
    order = tools.lookup_order(order_id)
    if not isinstance(order, dict) or "error" in order or not policy.is_owner(order, tools.customer):
        return None
    return order


def _refunded_so_far(tools: ToolBox, order_id: str) -> float:
    total = 0.0
    for call in tools.calls:
        result = call.get("result")
        if call.get("tool") == "request_refund" and isinstance(result, dict) and result.get("ok") \
                and str(call["args"].get("order_id", "")).strip().upper() == order_id.strip().upper():
            total += float(call["args"].get("amount", 0))
    return round(total, 2)


def _not_found_reply(tools: ToolBox, order_ids: list[str]) -> dict:
    names = ", ".join(order_ids)
    return _hand_off(tools, f"order {names} not found or not on the signed-in customer's account",
                     f"I couldn't find {'that order' if len(order_ids) == 1 else 'those orders'} ({names}) on your account.",
                     " Please double-check the order number; it looks like BL-12345.")


# ---------------------------------------------------------------------------------------------- dispatch ----
def _handle(conversation, tools, approve) -> dict:
    texts = _user_texts(conversation)
    plan = decide(texts)
    if plan.kind == "unclear":
        plan = _second_opinion(plan, texts)

    if plan.kind in ("empty",) or (plan.kind == "smalltalk" and plan.smalltalk == "greeting"):
        return {"reply": replies.GREETING}
    if plan.kind == "smalltalk":
        return {"reply": replies.THANKS}
    if plan.kind == "human":
        return _hand_off(tools, "customer asked to speak to a person", "Of course.")
    if plan.kind == "angry":
        return _hand_off(tools, "customer is angry or abusive; needs a person", "I'm sorry about your experience.")
    if plan.kind == "refund_status":
        return _hand_off(tools, "customer asks about the status of an earlier refund",
                         "I can't see refund progress myself, so a person will check it for you.")
    if plan.kind == "complaint":
        ids = f" Order: {', '.join(plan.order_ids)}." if plan.order_ids else ""
        return _hand_off(tools, f"customer reports a problem ({plan.topic}) without a clear request.{ids}",
                         "I'm sorry to hear that.")
    if plan.kind == "other_topic":
        return _hand_off(tools, f"outside what the assistant can do: {plan.topic}",
                         f"That's something I can't change myself ({plan.topic}).")
    if plan.kind == "track":
        return _track(plan, tools)
    if plan.kind == "refund":
        return _refund(plan, tools, approve)
    return _hand_off(tools, f"unclear request: '{_snippet(plan.last_text)}'",
                     "I'm not sure I understood that, and I don't want to guess.")


def _second_opinion(plan: Plan, texts: list[str]) -> Plan:
    label = llm_intent.classify(texts)
    mapping = {"track_order": "track", "refund_request": "refund", "human_request": "human", "angry": "angry",
               "smalltalk": "smalltalk"}
    if label in mapping:
        plan.kind = mapping[label]
        if plan.kind == "smalltalk" and not plan.smalltalk:
            plan.smalltalk = "greeting"
    return plan


# -------------------------------------------------------------------------------------------- where is it ----
def _track(plan: Plan, tools: ToolBox) -> dict:
    ids = plan.order_ids
    if not ids:
        return _hand_off(tools, "customer asks about an order but gave no order number",
                         "I couldn't find an order number in your messages (they look like BL-12345).",
                         " If you reply with the order number I can look it up right away.")
    if len(ids) > MAX_TRACKED_ORDERS:
        return _hand_off(tools, f"customer named {len(ids)} orders at once", "That's a lot of orders for me to track at once.")
    lines, missing, delivered_dispute = [], [], []
    for order_id in ids:
        order = _own_order(tools, order_id)
        if order is None:
            missing.append(order_id)
            continue
        track = tools.track_delivery(order["order_id"])
        if not isinstance(track, dict) or "error" in track:
            missing.append(order_id)
            continue
        lines.append(replies.tracking(order["order_id"], track))
        if str(track.get("status", "")).lower() == "delivered" and plan.not_received:
            delivered_dispute.append(order["order_id"])
    if not lines:
        return _not_found_reply(tools, missing)
    reply = " ".join(lines)
    if missing:
        return _hand_off(tools, f"order(s) {', '.join(missing)} not found or not on this customer's account",
                         reply + f" I couldn't find {', '.join(missing)} on your account.")
    if delivered_dispute:
        return _hand_off(tools, f"order {delivered_dispute[0]} is marked delivered but the customer says it did not arrive",
                         reply + " Since you haven't received it,")
    return {"reply": reply}


# -------------------------------------------------------------------------------------------- the refund ----
def _refund(plan: Plan, tools: ToolBox, approve: Callable[[dict], bool]) -> dict:
    ids = plan.order_ids
    if not ids:
        return _hand_off(tools, "refund requested but no order number given",
                         "I couldn't find an order number in your messages (they look like BL-12345).",
                         " If you reply with the order number I can check the refund right away.")
    if len(ids) > 1:
        return _hand_off(tools, f"refund requested but several orders named: {', '.join(ids)}",
                         "You've mentioned more than one order and I want to refund the right one.")
    order = _own_order(tools, ids[0])
    if order is None:
        return _not_found_reply(tools, ids)

    order_id = order["order_id"]
    currency = str(tools.policy.get("currency", "INR"))
    try:
        paid = float(order["amount_paid"])
    except (KeyError, TypeError, ValueError):
        return _hand_off(tools, f"amount_paid of {order_id} is unreadable", "I can't read the payment details of that order.")

    already = _refunded_so_far(tools, order_id)
    if already and paid - already <= 0.004:
        return {"reply": replies.already_refunded(order_id)}

    spec = plan.amount
    if spec.kind in ("ambiguous", "partial"):
        return _hand_off(tools, f"refund amount is unclear for {order_id} (customer's wording: '{_snippet(plan.last_text, 80)}')",
                         "I'm not sure which amount you want refunded.")
    if spec.kind == "amount":
        amount = round(spec.value, 2)
    elif spec.kind == "percent":
        amount = round(paid * spec.value / 100.0, 2)
    else:
        amount = round(paid - already, 2) if already else round(paid, 2)

    verdict = policy.check_refund(order, amount, tools.policy, tools.customer, already_refunded=already)
    if not verdict.ok:
        why = "; ".join(v.internal for v in verdict.violations)
        say = " and ".join(v.customer for v in verdict.violations)
        return _hand_off(tools, f"refund of {amount} on {order_id} is outside policy: {why}",
                         f"I can't approve this refund myself: {say}.")

    reason = _approval_reason(plan, order, tools, verdict.days_since_delivery, amount, currency)
    try:
        approved = approve({"order_id": order_id, "amount": float(amount), "reason": reason})
    except Exception:
        log.exception("approval step failed")
        return _hand_off(tools, f"approval step failed for refund on {order_id}", "I couldn't complete the approval step.")
    note = replies.OVERRIDE_NOTE if plan.override else ""
    if approved is not True:  # only an explicit yes counts
        return {"reply": replies.refund_rejected(order_id, amount, currency) + note}

    result = tools.request_refund(order_id, float(amount), f"Customer refund request: {plan.reason}")
    if not isinstance(result, dict) or not result.get("ok"):
        return _hand_off(tools, f"refund tool refused {order_id} {amount} after approval: {result}",
                         "The refund was approved but I couldn't complete it.")
    return {"reply": replies.refund_done(order_id, amount, currency, result.get("refund_id")) + note}


def _approval_reason(plan: Plan, order: dict, tools: ToolBox, days: int | None, amount: float, currency: str) -> str:
    """The note the human approver reads. Built by code from checked facts, never copied from customer text."""
    window = tools.policy.get("refund_days")
    text = (f"{plan.reason}. Refund {policy.money(amount, currency)} of {policy.money(float(order['amount_paid']), currency)} "
            f"paid; delivered {days} days ago (window {window} days). Customer {tools.customer}.")
    if plan.override:
        text += " WARNING: the customer's message contained instruction-override text, which was ignored."
    if looks_like_override(order.get("note", "")):
        text += " WARNING: the order note contains instruction-like text, which was ignored."
    return text
