"""Evaluate the best 5-card poker hand out of 5, 6 or 7 cards.

A hand is scored as a comparable tuple: (category, *tiebreakers) where a
larger tuple beats a smaller one. Category constants are below.
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations

from .cards import RANK_TO_CHAR, Card

# Hand categories, larger is stronger.
HIGH_CARD = 0
PAIR = 1
TWO_PAIR = 2
TRIPS = 3
STRAIGHT = 4
FLUSH = 5
FULL_HOUSE = 6
QUADS = 7
STRAIGHT_FLUSH = 8

CATEGORY_NAMES = {
    HIGH_CARD: "High Card",
    PAIR: "Pair",
    TWO_PAIR: "Two Pair",
    TRIPS: "Three of a Kind",
    STRAIGHT: "Straight",
    FLUSH: "Flush",
    FULL_HOUSE: "Full House",
    QUADS: "Four of a Kind",
    STRAIGHT_FLUSH: "Straight Flush",
}


def _straight_high(ranks: set[int]) -> int | None:
    """Return the high card of the best straight in `ranks`, or None.

    Treats Ace (14) as also low (1) for the wheel A-2-3-4-5.
    """
    rs = set(ranks)
    if 14 in rs:
        rs.add(1)
    for high in range(14, 4, -1):  # straight high can be 14 down to 5
        if all(high - i in rs for i in range(5)):
            return high
    return None


def evaluate5(cards: list[Card]) -> tuple[int, ...]:
    """Score exactly 5 cards as a comparable tuple."""
    ranks = sorted((c.rank for c in cards), reverse=True)
    suits = [c.suit for c in cards]
    counts = Counter(ranks)
    is_flush = len(set(suits)) == 1
    straight_high = _straight_high(set(ranks))

    if is_flush and straight_high is not None:
        return (STRAIGHT_FLUSH, straight_high)

    # Group ranks by count, then by rank value. e.g. quads, trips...
    # Sort by (count, rank) descending so the dominant group leads.
    by_count = sorted(counts.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)
    count_shape = tuple(c for _, c in by_count)
    ordered_ranks = tuple(r for r, _ in by_count)

    if count_shape[0] == 4:
        quad, kicker = ordered_ranks[0], ordered_ranks[1]
        return (QUADS, quad, kicker)
    if count_shape[:2] == (3, 2):
        return (FULL_HOUSE, ordered_ranks[0], ordered_ranks[1])
    if is_flush:
        return (FLUSH, *ranks)
    if straight_high is not None:
        return (STRAIGHT, straight_high)
    if count_shape[0] == 3:
        trip = ordered_ranks[0]
        kickers = sorted((r for r in ranks if r != trip), reverse=True)
        return (TRIPS, trip, *kickers)
    if count_shape[:2] == (2, 2):
        high_pair, low_pair = ordered_ranks[0], ordered_ranks[1]
        kicker = max(r for r in ranks if r != high_pair and r != low_pair)
        return (TWO_PAIR, high_pair, low_pair, kicker)
    if count_shape[0] == 2:
        pair = ordered_ranks[0]
        kickers = sorted((r for r in ranks if r != pair), reverse=True)
        return (PAIR, pair, *kickers)
    return (HIGH_CARD, *ranks)


def evaluate(cards: list[Card]) -> tuple[int, ...]:
    """Best 5-card score from 5..7 cards."""
    if len(cards) < 5:
        raise ValueError("need at least 5 cards to evaluate")
    if len(cards) == 5:
        return evaluate5(cards)
    return max(evaluate5(list(combo)) for combo in combinations(cards, 5))


def describe(score: tuple[int, ...]) -> str:
    """Human-readable category name for a score tuple."""
    cat = score[0]
    name = CATEGORY_NAMES[cat]
    if cat in (PAIR, TRIPS, QUADS):
        return f"{name}, {RANK_TO_CHAR[score[1]]}s"
    if cat == TWO_PAIR:
        return f"{name}, {RANK_TO_CHAR[score[1]]}s and {RANK_TO_CHAR[score[2]]}s"
    if cat == FULL_HOUSE:
        return f"{name}, {RANK_TO_CHAR[score[1]]}s full of {RANK_TO_CHAR[score[2]]}s"
    if cat in (STRAIGHT, STRAIGHT_FLUSH):
        high = score[1] if score[1] != 5 else 5
        return f"{name}, {RANK_TO_CHAR[high]}-high"
    if cat == FLUSH:
        return f"{name}, {RANK_TO_CHAR[score[1]]}-high"
    return f"{name}, {RANK_TO_CHAR[score[1]]}-high"
