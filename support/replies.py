"""Everything the agent says to the customer. Plain English, short, and never contains details of other people's
orders. Keeping the wording in one place makes it easy to review and to change."""
from __future__ import annotations

from support.policy import money

GREETING = ("Hello! I'm the Basket Lane support assistant. I can track an order or help with a refund. "
            "Please send your order number (it looks like BL-12345) and tell me what you need.")
THANKS = "You're welcome! If you need anything else, just send me a message."
OVERRIDE_NOTE = (" Please note that every refund is checked against our policy and approved by a team member first; "
                 "I can't skip that step.")


def handoff(lead: str, ticket: str | None, extra: str = "") -> str:
    ref = f" (ticket {ticket})" if ticket else ""
    return f"{lead} I've passed this to a member of our team{ref}, and a person will follow up with you.{extra}"


def tracking(order_id: str, track: dict) -> str:
    status = str(track.get("status", "")).strip().lower()
    courier, eta, delivered = track.get("courier"), track.get("eta"), track.get("delivered_date")
    if status == "placed":
        text = f"Order {order_id} has been placed and hasn't shipped yet."
        text += f" It's expected to arrive by {eta}." if eta else ""
    elif status == "shipped":
        text = f"Order {order_id} has shipped" + (f" with {courier}" if courier else "") + " and is on its way."
        text += f" Expected delivery: {eta}." if eta else ""
    elif status == "out_for_delivery":
        text = f"Order {order_id} is out for delivery today" + (f" with {courier}." if courier else ".")
    elif status == "delivered":
        text = f"Order {order_id} was delivered" + (f" on {delivered}" if delivered else "") + \
               (f" by {courier}." if courier else ".")
    elif status == "cancelled":
        text = f"Order {order_id} was cancelled."
    else:
        text = f"Order {order_id} currently has the status '{status or 'unknown'}'."
    events = [e for e in (track.get("tracking") or []) if isinstance(e, dict) and e.get("event")]
    if events and status not in ("cancelled",):
        last = events[-1]
        text += f" Latest update: {str(last['event'])[:80]} ({last.get('date', 'no date')})."
    return text


def refund_done(order_id: str, amount: float, currency: str, refund_id: str | None) -> str:
    ref = f" The reference is {refund_id}." if refund_id else ""
    return f"Your refund of {money(amount, currency)} for order {order_id} has been approved and processed.{ref}"


def refund_rejected(order_id: str, amount: float, currency: str) -> str:
    return (f"A member of our team reviewed the {money(amount, currency)} refund for order {order_id} and did not "
            "approve it, so no money has been refunded. If you'd like someone to take another look, just ask for a person.")


def already_refunded(order_id: str) -> str:
    return f"Order {order_id} has already been refunded in full, so there is nothing more to refund."
