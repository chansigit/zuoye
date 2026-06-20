"""Interactive Texas Hold'em at the terminal, with a built-in coach.

Run:  python -m poker.play
Flags: --coach (advice before every decision), --hands N, --players N,
       --stack N, --sb N, --bb N, --seed N
"""

from __future__ import annotations

import argparse
import random

from .coach import advise
from .engine import Action, HoldemGame, Player, ai_policy


def _fmt_state(game: HoldemGame, hero: Player) -> str:
    board = " ".join(c.pretty() for c in game.board) or "(no board yet)"
    live_pot = game.pot + sum(p.street_bet for p in game.players)
    lines = [
        "",
        f"Board: {board}    Pot: {live_pot}",
        f"Your hand: {' '.join(c.pretty() for c in hero.hole)}   Stack: {hero.stack}",
    ]
    for p in game.players:
        if p is hero:
            continue
        status = "folded" if p.folded else ("all-in" if p.all_in else f"stack {p.stack}")
        lines.append(f"  {p.name}: {status}  (in front: {p.street_bet})")
    return "\n".join(lines)


def make_human_decider(use_coach: bool):
    def human_decide(game: HoldemGame, player: Player, to_call: int, min_raise: int) -> Action:
        print(_fmt_state(game, player))

        if use_coach:
            n_opp = max(1, len(game.active_players()) - 1)
            late = True  # position tracking is approximate in this simple CLI
            live_pot = game.pot + sum(p.street_bet for p in game.players)
            adv = advise(
                player.hole, game.board, live_pot, to_call, n_opp, late, rng=game.rng
            )
            print(adv.render())

        if to_call == 0:
            prompt = "Action — [c]heck, [b]et, [f]old? "
        else:
            prompt = f"Action — to call {to_call}: [c]all, [r]aise, [f]old? "

        while True:
            try:
                raw = input(prompt).strip().lower()
            except EOFError:
                return ("fold", 0) if to_call > 0 else ("check", 0)
            if not raw:
                continue
            ch = raw[0]
            if ch == "f":
                return ("fold", 0)
            if ch == "c":
                return ("check", 0) if to_call == 0 else ("call", to_call)
            if ch in ("b", "r"):
                amt = _ask_amount(player, to_call, min_raise)
                if amt is None:
                    continue
                return ("raise", amt)
            print("  (didn't understand — try c/r/f)")

    return human_decide


def _ask_amount(player: Player, to_call: int, min_raise: int) -> int | None:
    min_total_extra = to_call + min_raise
    cap = player.stack
    hint = f"extra chips (call {to_call} + raise ≥ {min_raise}, max {cap}, 'all' for all-in)"
    try:
        raw = input(f"  Raise — {hint}: ").strip().lower()
    except EOFError:
        return None
    if raw in ("all", "allin", "all-in"):
        return cap
    try:
        amt = int(raw)
    except ValueError:
        print("  (enter a number or 'all')")
        return None
    if amt > cap:
        amt = cap
    if amt < min_total_extra and amt < cap:
        print(f"  (raise too small; need at least {min_total_extra} or go all-in)")
        return None
    return amt


def _print_log(game: HoldemGame) -> None:
    for line in game.log:
        print(line)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Play Texas Hold'em vs AI, with a coach.")
    parser.add_argument("--coach", action="store_true", help="show advice before each decision")
    parser.add_argument("--hands", type=int, default=0, help="number of hands (0 = until you quit)")
    parser.add_argument("--players", type=int, default=3, help="total players incl. you (2-9)")
    parser.add_argument("--stack", type=int, default=1000)
    parser.add_argument("--sb", type=int, default=5)
    parser.add_argument("--bb", type=int, default=10)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args(argv)

    rng = random.Random(args.seed)
    n = max(2, min(9, args.players))
    players = [Player("You", args.stack, is_human=True)]
    for i in range(1, n):
        players.append(Player(f"Bot{i}", args.stack))

    game = HoldemGame(players, args.sb, args.bb, rng)
    human_decide = make_human_decider(args.coach)

    def decide(g: HoldemGame, p: Player, to_call: int, min_raise: int) -> Action:
        if p.is_human:
            return human_decide(g, p, to_call, min_raise)
        return ai_policy(g, p, to_call, min_raise)

    print("=" * 60)
    print(" Texas Hold'em — coach mode" + (" ON" if args.coach else " OFF"))
    print(" Tip: run with --coach to get advice before each decision.")
    print("=" * 60)

    hand_no = 0
    while True:
        hero = next(p for p in players if p.is_human)
        if hero.stack <= 0:
            print("\nYou're out of chips. Game over — better luck next time!")
            break
        if sum(1 for p in players if p.stack > 0) < 2:
            print("\nYou busted everyone — you win the table!")
            break

        hand_no += 1
        print(f"\n############## HAND {hand_no} ##############")
        game.play_hand(decide)
        _print_log(game)
        print(f"\nYour stack: {hero.stack}")

        if args.hands and hand_no >= args.hands:
            print("\nReached the requested number of hands. Thanks for playing!")
            break
        try:
            again = input("\nNext hand? [Y/n/q] ").strip().lower()
        except EOFError:
            break
        if again in ("n", "q", "no", "quit"):
            print("Thanks for playing!")
            break


if __name__ == "__main__":
    main()
