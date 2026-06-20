"""A small, self-contained Texas Hold'em engine with a practice coach.

Modules:
  cards      - Card / Deck primitives
  evaluator  - best 5-card hand ranking from 5..7 cards
  equity     - Monte Carlo win-probability estimation
  coach      - turns game state into pot-odds / equity-based advice
  engine     - full no-limit hold'em game loop with side pots + an AI policy
  play       - interactive terminal client (python -m poker.play)
"""

from .cards import Card, Deck
from .coach import Advice, advise
from .engine import HoldemGame, Player, ai_policy
from .equity import estimate_equity
from .evaluator import describe, evaluate

__all__ = [
    "Card",
    "Deck",
    "evaluate",
    "describe",
    "estimate_equity",
    "advise",
    "Advice",
    "HoldemGame",
    "Player",
    "ai_policy",
]
