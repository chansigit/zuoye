"""No-limit Texas Hold'em engine: blinds, streets, betting and showdown.

Supports any number of players (2+), all-in/side-pots, and a pluggable
decision function so the same loop drives both humans and AI.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

from .cards import Card, Deck
from .equity import estimate_equity
from .evaluator import describe, evaluate

# An action is (kind, amount). kind in {"fold","check","call","raise","allin"}.
Action = tuple[str, int]


@dataclass
class Player:
    name: str
    stack: int
    is_human: bool = False
    hole: list[Card] = field(default_factory=list)
    folded: bool = False
    all_in: bool = False
    # Chips put in during the *current* betting round.
    street_bet: int = 0
    # Total chips committed across the whole hand (for side pots).
    committed: int = 0

    @property
    def in_hand(self) -> bool:
        return not self.folded

    def reset_for_hand(self) -> None:
        self.hole = []
        self.folded = False
        self.all_in = False
        self.street_bet = 0
        self.committed = 0


# A decision function: given game + player + amount-to-call + min-raise,
# return a legal Action. play.py supplies a human one; ai_policy below is AI.
DecisionFn = Callable[["HoldemGame", Player, int, int], Action]


class HoldemGame:
    def __init__(
        self,
        players: list[Player],
        small_blind: int = 5,
        big_blind: int = 10,
        rng: random.Random | None = None,
    ) -> None:
        if len(players) < 2:
            raise ValueError("need at least 2 players")
        self.players = players
        self.sb = small_blind
        self.bb = big_blind
        self.rng = rng or random.Random()
        self.deck = Deck(self.rng)
        self.board: list[Card] = []
        self.button = 0
        self.pot = 0  # committed-to-pot chips collected from finished streets
        self.log: list[str] = []

    # ---- helpers -------------------------------------------------------
    def active_players(self) -> list[Player]:
        return [p for p in self.players if p.in_hand]

    def contenders(self) -> list[Player]:
        """Players who can still act (in hand and not all-in)."""
        return [p for p in self.players if p.in_hand and not p.all_in]

    def _seat_order(self, start: int) -> list[Player]:
        n = len(self.players)
        return [self.players[(start + i) % n] for i in range(n)]

    # ---- hand lifecycle ------------------------------------------------
    def play_hand(self, decide: DecisionFn) -> None:
        for p in self.players:
            p.reset_for_hand()
        self.board = []
        self.pot = 0
        self.log = []
        self.deck.shuffle()

        seated = [p for p in self.players if p.stack > 0]
        if len(seated) < 2:
            return

        self._post_blinds()
        self._deal_hole()

        # Preflop action begins left of the big blind.
        first = self._first_to_act_preflop()
        self._betting_round(decide, first_to_act_index=first)

        for street_cards, name in ((3, "FLOP"), (1, "TURN"), (1, "RIVER")):
            if len(self.contenders()) <= 1 and self._all_matched():
                # No more betting possible, but still deal out the board.
                self._deal_board(street_cards)
                continue
            if len(self.active_players()) <= 1:
                break
            self._deal_board(street_cards)
            self.log.append(f"--- {name}: {' '.join(c.pretty() for c in self.board)} ---")
            first = self._first_to_act_postflop()
            self._betting_round(decide, first_to_act_index=first)

        self._showdown()

    def _post_blinds(self) -> None:
        order = self._seat_order(self.button + 1)
        sb_player, bb_player = order[0], order[1]
        self._commit(sb_player, min(self.sb, sb_player.stack))
        self._commit(bb_player, min(self.bb, bb_player.stack))
        self.log.append(
            f"{sb_player.name} posts SB {sb_player.street_bet}, "
            f"{bb_player.name} posts BB {bb_player.street_bet}"
        )

    def _deal_hole(self) -> None:
        for p in self.players:
            if p.stack > 0 or p.committed > 0:
                p.hole = self.deck.deal(2)

    def _deal_board(self, n: int) -> None:
        self.board += self.deck.deal(n)

    def _first_to_act_preflop(self) -> int:
        # Left of big blind (button+3) in a full game; heads-up button acts first.
        if len(self.players) == 2:
            return self.button
        return (self.button + 3) % len(self.players)

    def _first_to_act_postflop(self) -> int:
        if len(self.players) == 2:
            return (self.button + 1) % len(self.players)
        return (self.button + 1) % len(self.players)

    # ---- chips ---------------------------------------------------------
    def _commit(self, player: Player, amount: int) -> None:
        amount = min(amount, player.stack)
        player.stack -= amount
        player.street_bet += amount
        player.committed += amount
        if player.stack == 0:
            player.all_in = True

    def _current_bet(self) -> int:
        return max((p.street_bet for p in self.players), default=0)

    def _all_matched(self) -> bool:
        target = self._current_bet()
        return all(
            p.street_bet == target or p.all_in or p.folded
            for p in self.players
        )

    # ---- betting -------------------------------------------------------
    def _betting_round(self, decide: DecisionFn, first_to_act_index: int) -> None:
        """Run one street of betting.

        We cycle through seats starting at `first_to_act_index`. `acted` holds
        players who have acted and matched the current bet since the last raise.
        The round closes when every contender has acted and all bets are matched.
        Any bet increase (raise/all-in) resets `acted` to just the aggressor, so
        everyone gets a chance to respond.
        """
        n = len(self.players)
        min_raise = self.bb
        seat_seq = [(first_to_act_index + k) % n for k in range(n)]
        acted: set[str] = set()

        guard = 0
        while guard < 200:
            guard += 1
            if len(self.contenders()) <= 1:
                break

            for si in seat_seq:
                p = self.players[si]
                if p.folded or p.all_in:
                    continue
                if len(self.contenders()) <= 1:
                    break
                target = self._current_bet()
                to_call = target - p.street_bet
                if to_call == 0 and p.name in acted:
                    continue  # already had a turn and nothing to call

                action = decide(self, p, to_call, min_raise)
                kind, _ = self._apply_action(p, action, to_call, min_raise)

                new_target = self._current_bet()
                if not p.folded and p.street_bet == new_target and new_target > target:
                    # This player raised the bet — reopen action for everyone.
                    raise_size = new_target - target
                    if raise_size >= min_raise:
                        min_raise = raise_size
                    acted = {p.name}
                else:
                    acted.add(p.name)

            if len(self.contenders()) <= 1:
                break
            if self._all_matched() and all(c.name in acted for c in self.contenders()):
                break

        self._collect_street_bets()

    def _apply_action(
        self, player: Player, action: Action, to_call: int, min_raise: int
    ) -> Action:
        kind, amount = action
        if kind == "fold":
            player.folded = True
            self.log.append(f"{player.name} folds")
            return ("fold", 0)
        if kind == "check":
            if to_call > 0:
                # Illegal check becomes a call (defensive).
                kind = "call"
            else:
                self.log.append(f"{player.name} checks")
                return ("check", 0)
        if kind == "call":
            pay = min(to_call, player.stack)
            self._commit(player, pay)
            self.log.append(
                f"{player.name} calls {pay}" + (" (all-in)" if player.all_in else "")
            )
            return ("call", pay)
        if kind in ("raise", "allin"):
            # `amount` is the total additional chips the player puts in now.
            target_total = player.street_bet + amount
            self._commit(player, amount)
            self.log.append(
                f"{player.name} {'goes all-in' if player.all_in else 'raises to'} "
                f"{player.street_bet}"
            )
            return (kind, amount)
        # Unknown -> treat as check/fold.
        if to_call > 0:
            player.folded = True
            return ("fold", 0)
        return ("check", 0)

    def _collect_street_bets(self) -> None:
        for p in self.players:
            self.pot += p.street_bet
            p.street_bet = 0

    # ---- showdown & side pots -----------------------------------------
    def _showdown(self) -> None:
        self._collect_street_bets()
        alive = self.active_players()
        if len(alive) == 1:
            winner = alive[0]
            winner.stack += self.pot
            self.log.append(f"{winner.name} wins {self.pot} (everyone folded)")
            self.pot = 0
            self.button = (self.button + 1) % len(self.players)
            return

        # Build side pots from per-player committed amounts.
        pots = self._build_pots()
        results: dict[str, int] = {p.name: 0 for p in self.players}
        for amount, eligible in pots:
            if amount <= 0:
                continue
            best = None
            winners: list[Player] = []
            for p in eligible:
                if p.folded:
                    continue
                score = evaluate(p.hole + self.board)
                if best is None or score > best:
                    best, winners = score, [p]
                elif score == best:
                    winners.append(p)
            share = amount // len(winners)
            remainder = amount - share * len(winners)
            for w in winners:
                w.stack += share
                results[w.name] += share
            if remainder and winners:
                # Odd chip goes to first winner left of button.
                winners[0].stack += remainder
                results[winners[0].name] += remainder

        for p in alive:
            self.log.append(
                f"{p.name} shows {' '.join(c.pretty() for c in p.hole)} "
                f"({describe(evaluate(p.hole + self.board))})"
            )
        for name, won in results.items():
            if won > 0:
                self.log.append(f"{name} wins {won}")
        self.pot = 0
        self.button = (self.button + 1) % len(self.players)

    def _build_pots(self) -> list[tuple[int, list[Player]]]:
        """Split total committed chips into main + side pots."""
        contributors = [p for p in self.players if p.committed > 0]
        levels = sorted({p.committed for p in contributors})
        pots: list[tuple[int, list[Player]]] = []
        prev = 0
        for level in levels:
            tier = level - prev
            eligible = [p for p in contributors if p.committed >= level]
            pots.append((tier * len(eligible), eligible))
            prev = level
        return pots


# -------------------------------------------------------------------------
# A simple but reasonable AI policy driven by Monte-Carlo equity.
# -------------------------------------------------------------------------
def ai_policy(game: HoldemGame, player: Player, to_call: int, min_raise: int) -> Action:
    n_opp = max(1, len(game.active_players()) - 1)
    iters = 400 if game.board else 250
    eq = estimate_equity(player.hole, game.board, n_opp, iters, game.rng)
    pot = game.pot + sum(p.street_bet for p in game.players)
    pot_odds = to_call / (pot + to_call) if to_call > 0 else 0.0

    jitter = game.rng.uniform(-0.05, 0.05)
    eq_adj = eq + jitter

    if to_call == 0:
        if eq_adj >= 0.62 and player.stack > 0:
            raise_to = min(player.stack, max(min_raise, int(pot * 0.6)))
            return ("raise", raise_to)
        return ("check", 0)

    # Facing a bet.
    if eq_adj < pot_odds - 0.03:
        # Occasionally bluff-call small, mostly fold.
        if to_call <= game.bb and game.rng.random() < 0.25:
            return ("call", to_call)
        return ("fold", 0)
    if eq_adj >= 0.7 and player.stack > to_call:
        raise_extra = min(player.stack, max(min_raise, int(pot * 0.7))) + to_call
        return ("raise", min(player.stack, raise_extra))
    return ("call", to_call)
