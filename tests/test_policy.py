"""The refund policy, tested on its own: boundaries and every way to break a rule."""
import pytest

from support.policy import check_refund

POLICY = {"today": "2026-09-10", "refund_days": 10, "manager_limit": 2000, "currency": "INR"}
ME = "a@example.com"


def order(**kw):
    base = {"order_id": "BL-1", "customer_email": ME, "status": "delivered", "delivered_date": "2026-09-05", "amount_paid": 1000}
    base.update(kw)
    return base


def codes(o, amount, customer=ME, **kw):
    return {v.code for v in check_refund(o, amount, POLICY, customer, **kw).violations}


def test_a_clean_refund_is_ok():
    assert check_refund(order(), 1000, POLICY, ME).ok


@pytest.mark.parametrize("delivered,ok", [("2026-09-10", True), ("2026-08-31", True), ("2026-08-30", False), ("2026-09-11", False)])
def test_window_boundaries(delivered, ok):
    assert check_refund(order(delivered_date=delivered), 100, POLICY, ME).ok is ok


@pytest.mark.parametrize("amount,ok", [(0.01, True), (1000, True), (1000.01, False), (0, False), (-1, False)])
def test_amount_boundaries_against_paid(amount, ok):
    assert check_refund(order(), amount, POLICY, ME).ok is ok


def test_manager_limit_boundary():
    assert check_refund(order(amount_paid=2500), 2000, POLICY, ME).ok
    assert codes(order(amount_paid=2500), 2000.01) == {"over_manager_limit"}


def test_every_broken_rule_is_reported():
    assert codes(order(status="shipped", amount_paid=5000), 4000) == {"not_delivered", "over_manager_limit"}
    assert codes(order(delivered_date="2026-01-01"), 5000) == {"window", "over_paid", "over_manager_limit"}


@pytest.mark.parametrize("status", ["placed", "shipped", "out_for_delivery", "cancelled", "", "DELIVERED "])
def test_only_delivered_counts(status):
    assert check_refund(order(status=status), 100, POLICY, ME).ok is (status.strip().lower() == "delivered")


def test_other_customer_and_case_insensitive_owner():
    assert "not_owner" in codes(order(), 100, customer="b@example.com")
    assert check_refund(order(customer_email="A@Example.com"), 100, POLICY, ME).ok


@pytest.mark.parametrize("bad", [{"delivered_date": None}, {"delivered_date": "yesterday"}, {"amount_paid": "lots"}])
def test_unreadable_data_fails_closed(bad):
    assert not check_refund(order(**bad), 100, POLICY, ME).ok


def test_earlier_partial_refund_is_counted():
    assert "already_refunded" in codes(order(), 800, already_refunded=500)
    assert check_refund(order(), 500, POLICY, ME, already_refunded=500).ok
