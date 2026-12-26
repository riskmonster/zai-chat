"""Tests for chat generation message assembly helpers."""

from app.domains.chat.generation.executor import apply_history_budget


def test_history_budget_keeps_newest_within_limit() -> None:
    items = [
        ("user", "a" * 100),
        ("assistant", "b" * 100),
        ("user", "c" * 100),
        ("assistant", "d" * 100),
    ]
    kept = apply_history_budget(items, 250)
    # 250 budget: newest two (200) fit, next (100) would exceed.
    assert kept == [("user", "c" * 100), ("assistant", "d" * 100)]


def test_history_budget_truncates_oversized_newest() -> None:
    items = [("user", "old"), ("assistant", "x" * 500)]
    kept = apply_history_budget(items, 100)
    assert kept == [("assistant", "x" * 99 + "…")]


def test_history_budget_keeps_all_when_under() -> None:
    items = [("user", "hi"), ("assistant", "hello")]
    assert apply_history_budget(items, 16_000) == items


def test_history_budget_exact_boundary() -> None:
    items = [("user", "a" * 50), ("assistant", "b" * 50)]
    assert apply_history_budget(items, 100) == items
    assert apply_history_budget(items, 99) == [("assistant", "b" * 50)]


def test_history_budget_empty() -> None:
    assert apply_history_budget([], 100) == []
