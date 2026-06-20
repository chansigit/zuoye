"""Tests for the hold'em engine: evaluator correctness, equity sanity,
and that full hands run end-to-end without leaking chips."""

import random
import sys
from pathlib import Path

# Allow running both as `python -m pytest` and directly.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from poker.cards import Card  # noqa: E402
from poker.engine import HoldemGame, Player, ai_policy  # noqa: E402
from poker.equity import estimate_equity  # noqa: E402
from poker.evaluator import (  # noqa: E402
    FLUSH,
    FULL_HOUSE,
    PAIR,
    QUADS,
    STRAIGHT,
    STRAIGHT_FLUSH,
    TWO_PAIR,
    evaluate,
)


def cards(*codes):
    return [Card.from_code(c) for c in codes]


def test_category_detection():
    assert evaluate(cards("As", "Ks", "Qs", "Js", "Ts"))[0] == STRAIGHT_FLUSH
    assert evaluate(cards("As", "Ah", "Ad", "Ac", "Kd"))[0] == QUADS
    assert evaluate(cards("As", "Ah", "Ad", "Kc", "Kd"))[0] == FULL_HOUSE
    assert evaluate(cards("2s", "5s", "9s", "Js", "Ks"))[0] == FLUSH
    assert evaluate(cards("As", "2h", "3d", "4c", "5d"))[0] == STRAIGHT  # wheel
    assert evaluate(cards("Ts", "Jh", "Qd", "Kc", "Ad"))[0] == STRAIGHT
    assert evaluate(cards("As", "Ah", "Kd", "Kc", "2d"))[0] == TWO_PAIR
    assert evaluate(cards("As", "Ah", "Kd", "Qc", "2d"))[0] == PAIR


def test_seven_card_picks_best_five():
    # Board makes a flush; hole cards add nothing better.
    score = evaluate(cards("As", "Ks", "Qs", "Js", "9s", "2h", "3d"))
    assert score[0] == FLUSH


def test_wheel_below_six_high_straight():
    wheel = evaluate(cards("As", "2h", "3d", "4c", "5d"))
    six_high = evaluate(cards("2s", "3h", "4d", "5c", "6d"))
    assert six_high > wheel


def test_higher_pair_wins():
    aces = evaluate(cards("As", "Ah", "Kd", "Qc", "2d"))
    kings = evaluate(cards("Ks", "Kh", "Ad", "Qc", "2d"))
    assert aces > kings


def test_equity_aces_beats_random():
    rng = random.Random(42)
    eq = estimate_equity(cards("As", "Ah"), [], n_opponents=1, iterations=800, rng=rng)
    assert eq > 0.8  # pocket aces crush a single random hand preflop


def test_equity_drops_with_more_opponents():
    rng = random.Random(1)
    eq1 = estimate_equity(cards("As", "Ah"), [], 1, 600, rng)
    eq5 = estimate_equity(cards("As", "Ah"), [], 5, 600, rng)
    assert eq1 > eq5


def test_full_hand_conserves_chips():
    rng = random.Random(7)
    players = [Player(f"P{i}", 1000) for i in range(4)]
    game = HoldemGame(players, 5, 10, rng)
    total_before = sum(p.stack for p in players)
    for _ in range(20):
        game.play_hand(ai_policy)
        assert sum(p.stack for p in players) == total_before, "chips leaked!"


def test_heads_up_runs():
    rng = random.Random(3)
    players = [Player("A", 500), Player("B", 500)]
    game = HoldemGame(players, 5, 10, rng)
    for _ in range(30):
        game.play_hand(ai_policy)
    assert sum(p.stack for p in players) == 1000


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-v"]))
