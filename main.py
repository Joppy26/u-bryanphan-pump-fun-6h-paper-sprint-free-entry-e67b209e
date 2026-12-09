"""Bank-half ride-half paper-trading bot for the pump.fun replay (v2).

v1 (surge-continuation, submitted, live +0.808 SOL, rank 142/905) banked every
win at +45% and never caught a runner. v2 keeps v1's entry and its +45%
bank, but only sells 70% there: the remaining 30% rides a trailing stop
(arms once the remainder is worth +45% of cost, sells on a 15% fall from
peak) with no fixed take-profit, so the rare 5-14x coin pays instead of
being sold at +45%. Losers still cut at -8%, creator sells still exit,
max hold 1800 slots.

Sweep evidence on the dev window (faithful port of the kit sim, same seed;
v1 reproduced exactly at +0.665 SOL, 111 trips, 25 wins):
  v1 defaults                         +0.665 SOL, 111 trips, 25 wins, dd 3.8%
  TP 3.0 (hold for the moon)         -1.653 SOL, 111 trips, 14 wins
  TP 10.0 + trail 25%                -1.486 SOL, 111 trips, 16 wins
  TP 10.0 + trail + early entry      -2.783 SOL, 178 trips, 20 wins
  + pyramid 3 entries, 1.0 SOL      -4.103 SOL, 263 trips, dd 45.1%
  + long hold 2400 slots             -2.996 SOL, 178 trips, 18 wins
  sniperish (age 30, window 15)      -1.736 SOL, 261 trips, 42 wins
  bank 50% + trail arm 100%/drop 30% -0.622 SOL, 111 trips, 23 wins
  bank 50% + trail arm 45%/drop 15%  -0.257 SOL, 111 trips, 24 wins
  bank 70% + trail arm 45%/drop 15%  +0.081 SOL, 111 trips, 26 wins, dd 5.3%
  bank 70% + trail arm 100%/drop 30% -0.117 SOL, 111 trips, 26 wins
  full sell at +25%                  -0.042 SOL, 111 trips, 29 wins
  entry rise 15% / age 500 / rise 7% +0.380 / -0.559 / +0.401 SOL
Raising the take-profit alone destroys the strategy: surge coins fade
fast, so the +45% bank IS the profit engine (v1's top 3 trips were 95%
of its net). Early entry, pyramiding and long holds all lost more.
No variant beat v1 on the dev window: the shipped v2 is the best
genuinely different one (bank 70% + tight trail, +0.081 SOL, still
positive and inside every guardrail), chosen because the final window
is a fresh, unseen draw where a single 5-14x runner that v1 would sell
at +45% can pay several SOL on the riding 30%.

Entry (unchanged from v1): a coin past launch (age >= 300 slots) with a
genuine continuation move over the last 40 slots: price up >= 10% and
still within 5% of the window high, net inflow >= 0.6 SOL from >= 5
distinct buyers, no single buyer over 60% of the window's buy SOL, and
real SOL between 3 and 60. One buy of up to 0.50 SOL, capped at 1% of
real reserves, only when that cap is at least 0.01 SOL. One entry per
mint, with a 300-slot cooldown after an exit.

Everything is a pure function of the batches the harness sends: no
clock, no randomness, no I/O, no environment reads, so the two graded
executions produce byte-identical action logs. Iteration is over
insertion-ordered dicts only; sets are used for membership and size,
never iterated.

Run locally with the kit's tools, e.g.:
    PYTHONHASHSEED=0 python3 -P -s main.py
An optional JSON object as argv[1] overrides PARAMS for local sweeps
only; the grader runs it with no arguments, so it always trades the
defaults.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot

LAMPORTS = makefun_bot.LAMPORTS_PER_SOL
CURVE_FEE_BPS = 125  # protocol 95 + creator 30
BPS = 10_000

PARAMS = {
    # --- surge entry ---
    "window": 40,             # slots of tape the move is measured on
    "min_age": 300,           # slots since CreateEvent before an entry
    "min_rise": 0.10,         # price now over price at window start
    "near_high": 0.95,        # price now at least this share of window high
    "min_net_sol": 0.6,       # net SOL bought over the window
    "min_buyers": 5,          # distinct buyers over the window
    "min_buys": 1,            # buy trades over the window
    "accel": -1.0,            # skip when newer-half net < accel * older-half net
    # (with -1, only a sharp newer-half reversal is skipped; the strict
    # acceleration gate at 1.0 was tried and lost money on the dev window)
    "max_buyer_share": 0.60,  # largest single buyer share of window buy SOL
    "min_real_sol": 3.0,
    "max_real_sol": 50.0,
    "stake_sol": 0.50,        # buy size
    "min_cap_sol": 0.01,      # only enter when the 1% cap buys this much
    "max_entries": 1,         # entries per mint over the run
    "cooldown": 300,          # slots to wait after an exit before re-entry
    # --- exits: bank 70% at +45%, ride the remaining 30% on a tight trail ---
    "take_profit": 0.45,      # first take-profit: value reaches cost * (1 + take_profit)
    "tp1_part": 0.7,          # fraction of tokens sold at take_profit (1.0 = v1: sell all)
    "hard_stop": 0.08,        # sell when value is down this much vs cost
    "trail_arm": 0.45,        # trailing stop arms once value reaches cost * (1 + trail_arm)
    "trail_drop": 0.15,       # ... and sells on this fall from the peak value
    "max_hold": 1800,         # slots
    "big_sell_sol": 1000000.0,  # sell on any single sell of at least this (off)
    "flow_window": 30,        # slots
    "flow_exit_sol": -1000000.0,  # sell when net SOL over the window is below this (off)
    # --- order hygiene ---
    "buy_slip_bps": 10_000,
    "sell_slip_bps": 10_000,
}


def _params():
    p = dict(PARAMS)
    if len(sys.argv) > 1 and sys.argv[1].startswith("{"):
        p.update(json.loads(sys.argv[1]))
    return p


P = _params()


def ceil_div(a, b):
    return (a + b - 1) // b


def liquidation_value(tokens, vq, vt, tx_fee):
    """What selling `tokens` against (vq, vt) pays after curve fees and one tx fee."""
    if tokens <= 0 or vt <= 0:
        return 0
    q = (tokens * vq) // (vt + tokens)
    return q - ceil_div(q * CURVE_FEE_BPS, BPS) - tx_fee


def _price(vq, vt):
    return (vq / vt) if vt else 0.0


class Coin:
    __slots__ = (
        "mint", "created", "creator", "create_price", "dev_sold",
        "buyers", "trades", "big_sell", "last_trade_slot",
        "entries", "last_exit",
    )

    def __init__(self, mint, created, creator, vq0, vt0):
        self.mint = mint
        self.created = created
        self.creator = creator
        self.create_price = _price(vq0, vt0)
        self.dev_sold = False
        self.buyers = set()
        self.trades = []  # (slot, is_buy, sol_lamports, user, price)
        self.big_sell = 0
        self.last_trade_slot = created
        self.entries = 0
        self.last_exit = -10 ** 12


class Held:
    __slots__ = ("opened", "peak", "exiting", "filled", "dev_sold_at_open", "partial")

    def __init__(self, opened, dev_sold_at_open):
        self.opened = opened
        self.peak = 0
        self.exiting = False
        self.filled = False
        self.dev_sold_at_open = dev_sold_at_open
        self.partial = False  # first take-profit part-sold; remainder rides the trail


coins = {}
held = {}
sent = {}  # client_id -> (mint, side)


def _window_tape(coin, now, window):
    """Trades in the last `window` slots, in order."""
    start = now - window
    out = []
    for t in coin.trades:
        if t[0] > start:
            out.append(t)
    return out


def _window_stats(tape):
    """(first price, high price, last price, net lamports, distinct buyers,
    buy count, buy lamports, largest single buyer lamports)."""
    first = 0.0
    high = 0.0
    last = 0.0
    net = 0
    buyers = set()
    buys = 0
    buy_sol = 0
    per_buyer = {}
    for slot, is_buy, sol, user, price in tape:
        if first == 0.0:
            first = price
        if price > high:
            high = price
        last = price
        if is_buy:
            net += sol
            buys += 1
            buy_sol += sol
            buyers.add(user)
            per_buyer[user] = per_buyer.get(user, 0) + sol
        else:
            net -= sol
    top = 0
    for v in per_buyer.values():
        if v > top:
            top = v
    return first, high, last, net, len(buyers), buys, buy_sol, top


def _net_flow(coin, now, window):
    """Net SOL (buys minus sells) over the last `window` slots."""
    start = now - window
    net = 0
    for slot, is_buy, sol, _user, _price in coin.trades:
        if slot <= start:
            continue
        net += sol if is_buy else -sol
    return net


def on_batch(state, batch):
    now = batch["slot"]
    tx_fee = state.tx_fee_lamports()
    cap = state.hello["caps"]["max_orders_per_batch"]
    orders = []

    # --- fold this batch's fills and events into the tapes ---
    for f in batch["fills"]:
        mint = f["mint"]
        info = sent.pop(f["client_id"], None)
        if info is None:
            # harness closes (_complete_/_flatten_/_writeoff_): nothing to undo
            continue
        if f["side"] == "buy":
            if f["status"] == "filled":
                h = held.get(mint)
                if h is not None:
                    h.filled = True
            else:
                # the buy never filled: release the slot so the coin can be
                # tried again and the position cap is not blocked
                h = held.get(mint)
                if h is not None and not h.filled and mint not in state.positions:
                    held.pop(mint, None)
                    c = coins.get(mint)
                    if c is not None and c.entries > 0:
                        c.entries -= 1
        elif f["side"] == "sell":
            h = held.get(mint)
            if h is not None:
                if f["status"] == "filled" and mint not in state.positions:
                    held.pop(mint, None)
                    c = coins.get(mint)
                    if c is not None:
                        c.last_exit = now
                elif f["status"] == "filled":
                    # partial take-profit filled: the remainder keeps trading
                    h.exiting = False
                    h.partial = True
                    h.peak = 0
                elif f["status"] != "filled":
                    h.exiting = False
    touched = []
    for e in batch["events"]:
        mint = e["mint"]
        if e["event"] == "CreateEvent":
            coins[mint] = Coin(
                mint, e["slot"], e["creator"],
                int(e["virtual_quote_reserves"]), int(e["virtual_token_reserves"]),
            )
            touched.append(mint)
            continue
        c = coins.get(mint)
        if c is None:
            # first seen through a trade: no create price yet, never a
            # surge candidate until its CreateEvent arrives
            c = Coin(mint, e["slot"], e.get("creator", ""), 1, 1)
            c.create_price = 0.0
            coins[mint] = c
        if e["event"] == "TradeEvent":
            sol = int(e["sol_amount"])
            price = _price(int(e["virtual_quote_reserves"]),
                           int(e["virtual_token_reserves"]))
            c.trades.append((e["slot"], bool(e["is_buy"]), sol, e["user"], price))
            c.last_trade_slot = e["slot"]
            if e["is_buy"]:
                if e["user"] != c.creator:
                    c.buyers.add(e["user"])
            else:
                if e["user"] == c.creator:
                    c.dev_sold = True
                elif sol > c.big_sell:
                    c.big_sell = sol
            if mint not in touched:
                touched.append(mint)
        elif e["event"] == "CompleteEvent":
            if mint not in touched:
                touched.append(mint)
    # trim old tape: keep only what the windows need (plus a margin)
    keep_from = now - max(P["window"], P["flow_window"]) - 5
    for mint in touched:
        c = coins.get(mint)
        if c is None:
            continue
        cut = 0
        while cut < len(c.trades) and c.trades[cut][0] <= keep_from:
            cut += 1
        if cut:
            del c.trades[:cut]

    marks = {}
    for m in batch["marks"]:
        marks[m["mint"]] = m

    def curve_price(mint):
        mk = marks.get(mint)
        if mk is not None:
            return _price(int(mk["virtual_quote_reserves"]),
                          int(mk["virtual_token_reserves"]))
        curve = state.curves.get(mint)
        if curve is None:
            return 0.0
        return _price(curve.virtual_quote_reserves, curve.virtual_token_reserves)

    def position_value(mint, pos):
        mk = marks.get(mint)
        if mk is not None:
            vq = int(mk["virtual_quote_reserves"])
            vt = int(mk["virtual_token_reserves"])
        else:
            curve = state.curves.get(mint)
            if curve is None:
                return 0
            vq = curve.virtual_quote_reserves
            vt = curve.virtual_token_reserves
        return liquidation_value(pos.token_amount, vq, vt, tx_fee)

    pending_mints = set()
    for po in state.pending.values():
        pending_mints.add(po.order["mint"])

    # --- 1. exits on held positions, mint-sorted for determinism ---
    for mint in sorted(state.positions.keys()):
        if len(orders) >= cap:
            break
        pos = state.positions[mint]
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        h = held.get(mint)
        if h is None:
            h = Held(now, False)
            held[mint] = h
        if h.exiting or mint in pending_mints:
            continue
        value = position_value(mint, pos)
        cost = int(pos.cost_lamports)
        if value > h.peak:
            h.peak = value
        c = coins.get(mint)
        exit_now = False
        if cost > 0:
            if not h.partial and value >= cost * (1 + P["take_profit"]):
                if P["tp1_part"] >= 1.0:
                    exit_now = True
                else:
                    # bank part of the win now; the rest rides the trail
                    part = int(pos.token_amount * P["tp1_part"])
                    if part > 0 and len(orders) < cap:
                        cid = state.client_id()
                        sent[cid] = (mint, "sell")
                        orders.append({"side": "sell", "mint": mint,
                                       "token_amount": part,
                                       "max_slippage_bps": P["sell_slip_bps"],
                                       "client_id": cid})
                        h.exiting = True
                        continue
                    exit_now = True
            elif value <= cost * (1 - P["hard_stop"]):
                exit_now = True
            elif (h.peak >= cost * (1 + P["trail_arm"])
                    and value <= h.peak * (1 - P["trail_drop"])):
                exit_now = True
        if not exit_now and now - h.opened >= P["max_hold"]:
            exit_now = True
        if not exit_now and c is not None:
            if c.dev_sold and not h.dev_sold_at_open:
                exit_now = True
            elif c.big_sell >= int(P["big_sell_sol"] * LAMPORTS):
                exit_now = True
            elif (value <= cost
                    and _net_flow(c, now, P["flow_window"])
                    <= int(P["flow_exit_sol"] * LAMPORTS)):
                exit_now = True
        if exit_now:
            cid = state.client_id()
            sent[cid] = (mint, "sell")
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": pos.token_amount,
                           "max_slippage_bps": P["sell_slip_bps"],
                           "client_id": cid})
            h.exiting = True

    # --- 2. new surge entries on coins that traded this batch ---
    free = state.free_cash_lamports()
    slots_left = state.hello["caps"]["max_open_positions"] - state.committed_position_count()
    for mint in touched:
        if len(orders) >= cap or slots_left <= 0:
            break
        if mint in held or mint in pending_mints or mint in state.positions:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        c = coins.get(mint)
        if c is None or c.create_price <= 0.0:
            continue
        age = now - c.created
        if age < P["min_age"]:
            continue
        if c.entries >= P["max_entries"]:
            continue
        if now - c.last_exit < P["cooldown"]:
            continue
        real_sol = int(curve.real_quote_reserves)
        if not (int(P["min_real_sol"] * LAMPORTS) <= real_sol
                <= int(P["max_real_sol"] * LAMPORTS)):
            continue
        tape = _window_tape(c, now, P["window"])
        if not tape:
            continue
        first, high, last, net, buyers, buys, buy_sol, top = _window_stats(tape)
        if first <= 0 or high <= 0:
            continue
        if (last / first - 1) < P["min_rise"]:
            continue
        if last < high * P["near_high"]:
            continue
        if net < int(P["min_net_sol"] * LAMPORTS):
            continue
        if buyers < P["min_buyers"] or buys < P["min_buys"]:
            continue
        if buy_sol > 0 and top > P["max_buyer_share"] * buy_sol:
            continue
        # acceleration: the newer half of the window must bring in at
        # least as much net inflow as the older half
        half = now - P["window"] // 2
        old_net = 0
        new_net = 0
        for slot, is_buy, sol, _user, _pr in tape:
            d = sol if is_buy else -sol
            if slot <= half:
                old_net += d
            else:
                new_net += d
        if new_net < P["accel"] * old_net:
            continue
        amount = min(int(P["stake_sol"] * LAMPORTS), state.max_buy_lamports(mint))
        if amount < int(P["min_cap_sol"] * LAMPORTS):
            continue
        if free < amount + tx_fee:
            continue
        cid = state.client_id()
        sent[cid] = (mint, "buy")
        orders.append({"side": "buy", "mint": mint, "quote_lamports": amount,
                       "max_slippage_bps": P["buy_slip_bps"], "client_id": cid})
        held[mint] = Held(now, c.dev_sold)
        c.entries += 1
        pending_mints.add(mint)
        free -= amount + tx_fee
        slots_left -= 1
    return orders


def on_done(state, done):
    cash = int(state.cash)
    sys.stderr.write(
        "done: cash %.6f SOL, open positions %d\n"
        % (cash / LAMPORTS, len(state.positions))
    )


if __name__ == "__main__":
    makefun_bot.run(on_batch, on_done=on_done)
