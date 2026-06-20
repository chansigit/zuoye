# Texas Hold'em — play & practice with a coach

A small, dependency-free No-Limit Texas Hold'em engine you can play at the
terminal against AI opponents. Its point of difference is the **coach**: before
every decision it estimates your equity (Monte Carlo), computes the pot odds,
and recommends an action with a short reason — so each hand is a practice rep.

## Play

```bash
# From the repo root:
python -m poker.play --coach          # 3-handed vs bots, advice ON
python -m poker.play --coach --players 6 --stack 2000 --seed 1
python -m poker.play                  # advice OFF (test yourself)
```

At your turn you'll see the board, your hand, the pot, and (with `--coach`):

```
  Coach: ~37% to win this hand.
         Pot odds: you need 40% equity to call.
         Suggestion: CALL — (ace-x offsuit) ~37% clears the 40% you need.
```

Controls: `c` = check/call, `r`/`b` = raise/bet (then enter extra chips or
`all`), `f` = fold.

### Flags
| flag | meaning | default |
|------|---------|---------|
| `--coach` | show advice before each decision | off |
| `--players` | total players including you (2–9) | 3 |
| `--stack` | starting stack | 1000 |
| `--sb` / `--bb` | blinds | 5 / 10 |
| `--hands` | stop after N hands (0 = until you quit) | 0 |
| `--seed` | RNG seed for reproducible deals | random |

## How the coach thinks (the skills it drills)
- **Equity**: `poker.equity.estimate_equity` runs random rollouts of the
  remaining board + opponent hands and counts how often you win/tie.
- **Pot odds**: the break-even equity for a call is `to_call / (pot + to_call)`.
  Call when equity ≥ pot odds; the gap tells you whether to fold, call, or raise.
- **Position & street** nuance is folded into the wording so you learn *why*,
  not just *what*.

The coach only ever sees public cards + your hole cards — exactly your
information at the table.

## Module map
| module | role |
|--------|------|
| `cards.py` | `Card`, `Deck` |
| `evaluator.py` | best 5-card rank from 5–7 cards |
| `equity.py` | Monte Carlo win probability |
| `coach.py` | equity + pot odds → advice |
| `engine.py` | full game loop, betting, side pots, AI policy |
| `play.py` | interactive terminal client |

## Tests
```bash
python -m pytest poker/tests/test_poker.py -v
```
Covers hand-ranking correctness, equity sanity, and that full multi-hand games
never leak chips (validates the betting / side-pot math).
