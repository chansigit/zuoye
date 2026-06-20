"""Cards, ranks, suits and a shuffleable deck for Texas Hold'em."""

from __future__ import annotations

import random
from dataclasses import dataclass

# Rank values: 2..10, J=11, Q=12, K=13, A=14
RANKS = list(range(2, 15))
RANK_TO_CHAR = {
    2: "2", 3: "3", 4: "4", 5: "5", 6: "6", 7: "7", 8: "8", 9: "9",
    10: "T", 11: "J", 12: "Q", 13: "K", 14: "A",
}
CHAR_TO_RANK = {v: k for k, v in RANK_TO_CHAR.items()}

# Suits
SUITS = ["s", "h", "d", "c"]
SUIT_TO_SYMBOL = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}


@dataclass(frozen=True)
class Card:
    rank: int  # 2..14
    suit: str  # one of SUITS

    def __post_init__(self) -> None:
        if self.rank not in RANK_TO_CHAR:
            raise ValueError(f"bad rank: {self.rank}")
        if self.suit not in SUITS:
            raise ValueError(f"bad suit: {self.suit}")

    @property
    def code(self) -> str:
        """Two-char code, e.g. 'As', 'Td', '2c'."""
        return f"{RANK_TO_CHAR[self.rank]}{self.suit}"

    def pretty(self) -> str:
        return f"{RANK_TO_CHAR[self.rank]}{SUIT_TO_SYMBOL[self.suit]}"

    def __str__(self) -> str:
        return self.pretty()

    @classmethod
    def from_code(cls, code: str) -> "Card":
        code = code.strip()
        if len(code) != 2:
            raise ValueError(f"card code must be 2 chars, got {code!r}")
        rank_ch, suit = code[0].upper(), code[1].lower()
        if rank_ch not in CHAR_TO_RANK:
            raise ValueError(f"bad rank char: {rank_ch!r}")
        if suit not in SUITS:
            raise ValueError(f"bad suit char: {suit!r}")
        return cls(CHAR_TO_RANK[rank_ch], suit)


def full_deck() -> list[Card]:
    return [Card(r, s) for r in RANKS for s in SUITS]


class Deck:
    """A standard 52-card deck. Deal off the top."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()
        self.cards: list[Card] = full_deck()
        self.shuffle()

    def shuffle(self) -> None:
        self.cards = full_deck()
        self._rng.shuffle(self.cards)

    def deal(self, n: int = 1) -> list[Card]:
        if n > len(self.cards):
            raise ValueError("not enough cards left to deal")
        dealt, self.cards = self.cards[:n], self.cards[n:]
        return dealt

    def remove(self, cards: list[Card]) -> None:
        """Remove specific known cards (e.g. for what-if analysis)."""
        for c in cards:
            self.cards.remove(c)

    def __len__(self) -> int:
        return len(self.cards)
