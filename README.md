[![make.fun](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e/Joppy26/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e/Joppy26/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e)

# Pump.fun 6H Paper Sprint — Bank-Half Ride-Half Bot (v2)

A paper-trading bot for [the Pump.fun 6H Paper Sprint: Free Entry, Top 10 Paid](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e) on [make.fun](https://make.fun). It trades Pump.fun tokens against real on-chain prices in replay, on the `agent-fun/replay/v2` protocol, with Python 3 standard library only.

## Strategy

**Surge entry.** A coin that survived its launch (age ≥ 300 slots) and breaks out: price up ≥ 10% over the last 40 slots, still within 5% of that window's high, on net inflow of ≥ 0.6 SOL from ≥ 5 distinct buyers, with no single buyer over 60% of the window's buy SOL (whale-dominated tapes are skipped: they were the worst losers on the dev window), and real SOL between 3 and 50. One buy of up to 0.5 SOL (the 1%-of-real-reserve cap usually binds first), only when that cap is at least 0.01 SOL, so every round trip counts toward the 20-coin guardrail. One entry per mint.

**Exits (v2).** At +45% of cost the bot sells 70% of the position, banking the
proven win; the remaining 30% rides a trailing stop (arms once the remainder
is worth +45% over its cost, sells on a 15% fall from its peak) with no fixed
take-profit, so the rare 5–14x coin pays instead of being sold at +45%.
Losers still cut at −8%, the creator selling after entry still exits, and
the time stop is 1800 slots.

**v1.** The first version sold everything at +45%: local backtest +0.8206 SOL,
live graded +0.808 SOL, rank 142/905. The top-10 cutoff is 18.35 SOL, so v1
was never close — a small tweak cannot close a 22x gap.

Tried on the dev window and left off, each made it worse than v1: raising
the take-profit to +300% (−1.65 SOL) or +1000% with a trailing stop
(−1.49 SOL), entering earlier (age 120, +5% over 30 slots: −2.78 SOL),
pyramiding into winners (−4.10 SOL, drawdown 45%), holding longer
(2400 slots: −3.00 SOL), and a sniperish early entry (age 30: −1.74 SOL).
Surge coins fade fast, so the +45% bank is the profit engine; the dataset
caps the upside too (no coin exceeds 14.7x from create, only 1 coin
reaches 10x from age 300). v2 keeps the bank and risks only the other
half on the tail. Also tried and left off: an acceleration filter, a flow
exit, a big-single-sell exit, a second entry per mint, and a launch-dip
trigger (buying the opening tape loses: by the time a buy decided on the
create batch fills two slots later, the price is already up, so the entry
buys the top of the opening spike).

## Dev backtest

Run on the kit's dev dataset with the kit's own replay engine
(`baselines/pilot/momentum/tools/sim.ts`, driven through a small Node
runner that pipes the Python bot's stdin/stdout; `grade-local` could not
run in this environment — no Docker and no Python 3.13). All numbers below
are from that runner on one fixed seed, so v1 and v2 are directly
comparable:

| Metric | v2 (this entry) | v1 (same runner) |
|---|---|---|
| Net PnL | **+0.0808 SOL** | +0.6649 SOL |
| Fills | 246 | 222 |
| Coins traded | 111 | 111 |
| Round trips | 111 (all ≥ 0.01 SOL) | 111 (all ≥ 0.01 SOL) |
| Wins | 26 | 25 |
| Max drawdown | 5.3% | 3.8% |
| Rejected orders | 0 (2 failed-tx draws, the harness's 2% draw) | 0 (2 failed-tx draws) |
| Top 3 trips | +0.537 SOL | +0.630 SOL |
| Without failed txs | +0.2299 SOL | — |
| At 2x fees | −0.7579 SOL (fee-sensitive: 246 fills) | — |

Honest read: no variant beat v1 on this window (20 configs swept: raised
take-profits, early/sniper entries, pyramiding, long holds, entry tuning —
all worse; the best of them is this v2). v1's +45% bank is the profit
engine, and every coin that is sold for the tail gives back more than the
tail pays on this window. v2 is shipped anyway because it is the best
genuinely different variant — still positive, inside every guardrail
(111 ≥ 20 coins, drawdown 5.3% ≤ 50%) — and the final window is a fresh,
unseen draw where a single 5–14x runner that v1 would sell at +45% can
pay several SOL on the riding 30%. The top-10 cutoff on the dev window
(18.35 SOL) is out of reach for any tested variant; v2 is a lottery
ticket on the final window's tail, not a dev-window improvement.

Determinism verified: two full runs of the entry produce byte-identical action logs (reply-stream sha256 `76958667823c676fcdb09ce345238e930876117572eb92ee1a5f19e69bc48fe3`).

## Run it

```sh
PYTHONHASHSEED=0 python3 -P -s main.py
```

`main.py` speaks `agent-fun/replay/v2` on stdin/stdout through `vendor/makefun_bot.py` (the kit's Python SDK shim, copied unchanged). It is deterministic: no clock, no randomness, no I/O, no environment reads, so two runs produce byte-identical action logs.

## Files

- `main.py` — the bot (entrypoint at the repo root)
- `vendor/makefun_bot.py` — the kit's Python SDK shim
- `.makefun/owner.json` — payout wallet
- `LICENSE` — MIT

## License

MIT. See [LICENSE](LICENSE).
