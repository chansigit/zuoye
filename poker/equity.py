"""Monte Carlo equity estimation for a hold'em hand vs. random opponents."""

from __future__ import annotations

import random

from .cards import Card, full_deck
from .evaluator import evaluate


def estimate_equity(
    hole: list[Card],
    board: list[Card],
    n_opponents: int = 1,
    iterations: int = 2000,
    rng: random.Random | None = None,
) -> float:
    """Probability that `hole` wins (ties counted fractionally).

    Runs random rollouts: deals the remaining board and opponent hole cards
    from the unseen deck, then compares showdown strength.
    """
    rng = rng or random.Random()
    known = set(hole) | set(board)
    available = [c for c in full_deck() if c not in known]
    need_board = 5 - len(board)

    won = 0.0
    for _ in range(iterations):
        rng.shuffle(available)
        idx = 0
        draw_board = available[idx:idx + need_board]
        idx += need_board

        opp_hands = []
        for _ in range(n_opponents):
            opp_hands.append(available[idx:idx + 2])
            idx += 2

        final_board = board + draw_board
        hero = evaluate(hole + final_board)
        opp_scores = [evaluate(h + final_board) for h in opp_hands]
        best_opp = max(opp_scores)

        if hero > best_opp:
            won += 1.0
        elif hero == best_opp:
            # Split among all players tied for best (hero + n tied opponents).
            n_tied = sum(1 for s in opp_scores if s == hero)
            won += 1.0 / (n_tied + 1)
    return won / iterations
