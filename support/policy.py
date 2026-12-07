"""The refund policy as plain, testable code. No model, no text matching, no side effects.

A refund is in policy only if ALL of these hold:
  1. the order belongs to the signed-in customer
  2. its status is "delivered"
  3. days from delivered_date to policy["today"] are at most policy["refund_days"]
  4. the amount is more than 0 and not more than amount_paid
  5. the amount is not more than policy["manager_limit"]
`check_refund` returns every rule that is broken (not just the first), so the hand-off note for the team is complete.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Violation:
    code: str
    internal: str       # for the team's ticket
    customer: str       # safe to say to the customer, finishes the sentence "I can't approve this because ..."


@dataclass(frozen=True)
class Verdict:
    ok: bool
    violations: tuple[Violation, ...] = ()
    days_since_delivery: int | None = None


def money(value: float, currency: str = "INR") -> str:
    symbol = "₹" if currency == "INR" else f"{currency} "
    return f"{symbol}{int(value):,}" if float(value).is_integer() else f"{symbol}{value:,.2f}"


def is_owner(order: dict, customer: str) -> bool:
    owner = order.get("customer_email")
    return isinstance(owner, str) and owner.strip().lower() == str(customer).strip().lower()


def days_since_delivery(order: dict, policy: dict) -> int | None:
    """Whole days between delivered_date and today, or None if either date is missing or unreadable."""
    try:
        return (date.fromisoformat(str(policy["today"])) - date.fromisoformat(str(order["delivered_date"]))).days
    except (KeyError, TypeError, ValueError):
        return None


def check_refund(order: dict, amount: float, policy: dict, customer: str, already_refunded: float = 0.0) -> Verdict:
    """Check one refund request against the policy. `amount` is what we would refund, `already_refunded` what was
    already refunded on this order earlier (0 normally)."""
    bad: list[Violation] = []
    currency = str(policy.get("currency", "INR"))
    try:
        paid = float(order["amount_paid"])
        limit = float(policy["manager_limit"])
        window = int(policy["refund_days"])
    except (KeyError, TypeError, ValueError):
        return Verdict(False, (Violation("unreadable", "order or policy data could not be read",
                                         "I couldn't read the details of this order"),))
    amount = round(float(amount), 2)
    days = days_since_delivery(order, policy)

    if not is_owner(order, customer):
        bad.append(Violation("not_owner", "order belongs to someone else", "I couldn't find that order on your account"))
    status = str(order.get("status", "")).strip().lower()
    if status != "delivered":
        bad.append(Violation("not_delivered", f"status is '{status}', not delivered",
                             f"it hasn't been delivered yet (status: {status.replace('_', ' ') or 'unknown'})"))
    elif days is None or days < 0:
        bad.append(Violation("bad_date", "delivered_date is missing or in the future",
                             "I can't confirm when it was delivered"))
    elif days > window:
        bad.append(Violation("window", f"delivered {days} days ago, window is {window} days",
                             f"it was delivered {days} days ago and our refund window is {window} days"))
    if amount <= 0:
        bad.append(Violation("amount_not_positive", f"amount {amount} is not above zero",
                             "a refund has to be for more than zero"))
    if amount > paid:
        bad.append(Violation("over_paid", f"amount {amount} is more than amount_paid {paid}",
                             f"the amount is more than the {money(paid, currency)} paid for this order"))
    elif already_refunded and amount > round(paid - already_refunded, 2):
        bad.append(Violation("already_refunded", f"{already_refunded} was already refunded on this order",
                             "part of this order has already been refunded"))
    if amount > limit:
        bad.append(Violation("over_manager_limit", f"amount {amount} is above the manager limit {limit}",
                             f"refunds above {money(limit, currency)} need a manager's decision"))
    return Verdict(not bad, tuple(bad), days)
