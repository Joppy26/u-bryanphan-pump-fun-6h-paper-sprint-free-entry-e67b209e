[![make.fun](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e/Joppy26/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e/Joppy26/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e)

# Pump.fun 6H Paper Sprint — Surge-Continuation Bot

A paper-trading bot for [the Pump.fun 6H Paper Sprint: Free Entry, Top 10 Paid](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e67b209e) on [make.fun](https://make.fun). It trades Pump.fun tokens against real on-chain prices in replay, on the `agent-fun/replay/v2` protocol, with Python 3 standard library only.

## Strategy

**Surge entry.** A coin that survived its launch (age ≥ 300 slots) and breaks out: price up ≥ 10% over the last 40 slots, still within 5% of that window's high, on net inflow of ≥ 0.6 SOL from ≥ 5 distinct buyers, with no single buyer over 60% of the window's buy SOL (whale-dominated tapes are skipped: they were the worst losers on the dev window), and real SOL between 3 and 50. One buy of up to 0.5 SOL (the 1%-of-real-reserve cap usually binds first), only when that cap is at least 0.01 SOL, so every round trip counts toward the 20-coin guardrail. One entry per mint.

**Exits.** A fixed take-profit at +45% of cost, a hard stop at −8%, a 900-slot time stop, and an exit when the creator sells after our entry.

Tried on the dev window and left off, each made it worse: an acceleration filter, a trailing stop, a flow exit, a big-single-sell exit, a second entry per mint, and a launch-dip trigger (buying the opening tape loses: by the time a buy decided on the create batch fills two slots later, the price is already up, so the entry buys the top of the opening spike).

## Dev backtest

Run on the kit's dev dataset with a faithful local port of the kit's replay engine (the kit's own `baselines/pilot/momentum/tools/sim.ts`, ported to Python; `grade-local` could not run in this environment — no Docker and no Python 3.13, so the port is the local grade):

| Metric | Value |
|---|---|
| Net PnL | **+0.8206 SOL** |
| Fills | 222 |
| Coins traded | 111 |
| Round trips | 111 (all ≥ 0.01 SOL) |
| Wins | 27 |
| Max drawdown | 3.3% |
| Rejected orders | 0 (3 failed-tx draws, the harness's 2% draw) |

The PnL is fat-tailed: the top 3 trips contribute +0.64 SOL, but the result stays positive (+0.18 SOL) without them. Split-half check on the same window: first half +0.62 SOL (54 coins), second half +0.40 SOL (61 coins), so the edge is not a single-half artifact. For comparison, holding cash scores 0 SOL by construction.

Determinism verified: two full runs of the entry produce byte-identical action logs (reply-stream sha256 `35ba0f74bb5c8f337277809b42fb1d393c0dbd76dbb5309623b60db86ef6df00`).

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
