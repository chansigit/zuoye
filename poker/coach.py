"""The poker coach: turns the game state into actionable advice.

The coach never sees opponents' cards. It reasons only from public
information plus the hero's hole cards, exactly like a human would:
  - hand equity vs. the field (Monte Carlo),
  - pot odds for a call,
  - position,
  - a recommended action with a short rationale.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .cards import Card
from .equity import estimate_equity
from .evaluator import describe, evaluate


@dataclass
class Advice:
    equity: float          # 0..1 chance to win at showdown
    pot_odds: float        # break-even equity needed to call (0..1)
    recommendation: str    # "fold" | "check" | "call" | "raise"
    rationale: str

    def render(self) -> str:
        lines = [
            f"  Coach: ~{self.equity * 100:.0f}% to win this hand.",
        ]
        if self.pot_odds > 0:
            lines.append(
                f"         Pot odds: you need {self.pot_odds * 100:.0f}% equity to call."
            )
        lines.append(f"         Suggestion: {self.recommendation.upper()} — {self.rationale}")
        return "\n".join(lines)


def preflop_hand_class(hole: list[Card]) -> str:
    """A quick label for a starting hand (educational shorthand)."""
    a, b = sorted(hole, key=lambda c: c.rank, reverse=True)
    suited = a.suit == b.suit
    if a.rank == b.rank:
        if a.rank >= 13:
            return "premium pair"
        if a.rank >= 10:
            return "strong pair"
        return "small/medium pair"
    gap = a.rank - b.rank
    label = "suited" if suited else "offsuit"
    if a.rank == 14 and b.rank >= 12:
        return f"premium {label} ace"
    if a.rank >= 13 and b.rank >= 11:
        return f"strong broadway ({label})"
    if suited and gap <= 2 and b.rank >= 5:
        return f"suited connector-ish ({label})"
    if a.rank == 14:
        return f"ace-x ({label})"
    return f"speculative ({label})"


def advise(
    hole: list[Card],
    board: list[Card],
    pot: int,
    to_call: int,
    n_opponents: int,
    position_is_late: bool,
    iterations: int = 1500,
    rng: random.Random | None = None,
) -> Advice:
    """Produce coaching advice for the current decision."""
    rng = rng or random.Random()
    equity = estimate_equity(hole, board, n_opponents, iterations, rng)

    # Break-even equity for a call: to_call / (pot + to_call).
    pot_odds = to_call / (pot + to_call) if to_call > 0 else 0.0

    street = {0: "preflop", 3: "the flop", 4: "the turn", 5: "the river"}.get(
        len(board), "this street"
    )

    if to_call == 0:
        # We can check for free, or bet/raise for value/protection.
        if equity >= 0.65:
            rec, why = "raise", (
                f"you're well ahead (~{equity*100:.0f}%); bet for value before a "
                "scare card arrives."
            )
        elif equity >= 0.45:
            rec, why = "check", "decent but not dominant — control the pot size."
        else:
            rec, why = "check", "weak holding; see a free card rather than bloat the pot."
    else:
        margin = equity - pot_odds
        if equity < pot_odds - 0.05:
            rec, why = "fold", (
                f"your ~{equity*100:.0f}% is below the {pot_odds*100:.0f}% the price "
                "demands — calling loses money long run."
            )
        elif margin >= 0.20 and equity >= 0.6:
            rec, why = "raise", (
                f"you have a big edge over pot odds (~{equity*100:.0f}% vs "
                f"{pot_odds*100:.0f}%); raise for value."
            )
        elif equity >= pot_odds:
            rec, why = "call", (
                f"~{equity*100:.0f}% clears the {pot_odds*100:.0f}% you need — a "
                "profitable call."
            )
        else:
            rec, why = "call", (
                f"~{equity*100:.0f}% is just under the {pot_odds*100:.0f}% break-even, "
                "but it's close — a thin call you can justify with implied odds; "
                "folding is also fine."
            )

    if position_is_late and rec == "check" and equity >= 0.5:
        why += " In late position you can also take a stab if it checks to you."

    if not board:
        why = f"({preflop_hand_class(hole)}) " + why
    else:
        hand_now = describe(evaluate(hole + board))
        why = f"(you currently hold {hand_now} on {street}) " + why

    return Advice(equity=equity, pot_odds=pot_odds, recommendation=rec, rationale=why)
