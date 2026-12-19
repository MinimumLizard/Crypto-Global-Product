"""crypto_marketcap: the whole crypto market on each day of CoinMarketCap's snapshots: every coin's market
capitalisation and share, its sector, and the Bitstamp pair with its price history; the day's totals (with bitcoin's,
ether's and stablecoins' shares); and each sector's size. Each day uses that day's snapshot only. See METHOD.md."""
from __future__ import annotations

import datetime as dt
from collections import defaultdict


def classify(symbol: str, tags: list[str], register: dict[str, dict], p: dict) -> tuple[str, str]:
    """(sector, kind) for a coin: the coin register's entry if it names the symbol, else CoinMarketCap's tags."""
    entry = register.get(symbol)
    if entry and entry["kind"] != "fiat":
        return entry["sector"], entry["kind"]
    tagset = set(tags)
    if tagset & set(p["stablecoin_tags"]):
        return "stablecoins", "stablecoin"
    if tagset & set(p["pegged_tags"]):
        return "rwa", "pegged"
    for tag, sector in p["tag_sectors"]:
        if tag in tagset:
            return sector, "coin"
    return "other", "coin"


def _weighted(pairs: list[tuple[float, float | None]]) -> float | None:
    """Market-cap weighted average of the changes, over the coins that have one."""
    num = sum(w * r for w, r in pairs if r is not None and w)
    den = sum(w for w, r in pairs if r is not None and w)
    return num / den if den else None


def compute(inputs, as_of):
    p = inputs.params
    where, params = ("day <= %s", (as_of,)) if as_of else ("", ())
    snapshot = inputs.rows("crypto.market_snapshot", "*", where=where, params=params, order_by="day, cmc_rank, cmc_id")
    register = {r["symbol"]: r for r in inputs.rows("crypto.asset_register", "symbol, sector, kind")}
    if not snapshot:
        return {"models.crypto_marketcap_daily": [], "models.crypto_market_totals": [], "models.crypto_sector_caps": []}
    first = snapshot[0]["day"] - dt.timedelta(days=p["pair_fresh_days"])
    cwhere, cparams = ("day >= %s and day <= %s", (first, as_of)) if as_of else ("day >= %s", (first,))
    candle_days = defaultdict(set)
    for r in inputs.rows("crypto.ohlc_daily", "pair, day", where=cwhere, params=cparams):
        candle_days[r["day"]].add(r["pair"])

    by_day = defaultdict(list)
    for r in snapshot:
        by_day[r["day"]].append(r)
    coins, totals, sectors = [], [], []
    for day, rows in sorted(by_day.items()):
        fresh = set()
        for k in range(p["pair_fresh_days"] + 1):
            fresh |= candle_days.get(day - dt.timedelta(days=k), set())
        ranked = sorted(rows, key=lambda r: (-(r["market_cap"] or 0.0), r["cmc_rank"], r["cmc_id"]))
        total = sum(r["market_cap"] or 0.0 for r in rows)
        seen_symbols: set[str] = set()
        day_coins = []
        for i, r in enumerate(ranked, start=1):
            symbol = r["symbol"].lower()
            first_of_symbol = symbol not in seen_symbols      # symbols repeat: the larger coin keeps the name
            seen_symbols.add(symbol)
            sector, kind = classify(symbol if first_of_symbol else "", r["tags"] or [], register, p)
            pair = f"{symbol}{p['quote']}"
            cap = r["market_cap"]
            day_coins.append({
                "cmc_id": r["cmc_id"], "day": day, "rank": i, "symbol": r["symbol"], "name": r["name"],
                "sector": sector, "kind": kind, "price": r["price"], "market_cap": cap,
                "share": cap / total if cap is not None and total else None,
                "fully_diluted_market_cap": r["fully_diluted_market_cap"], "volume_24h": r["volume_24h"],
                "circulating_supply": r["circulating_supply"], "max_supply": r["max_supply"],
                "ret_24h": r["ret_24h"], "ret_7d": r["ret_7d"], "ret_30d": r["ret_30d"],
                "pair": pair if first_of_symbol and pair in fresh else None,
            })
        coins += day_coins
        capped = [c for c in day_coins if c["market_cap"]]
        share_of = lambda cond: sum(c["market_cap"] for c in capped if cond(c)) / total if total else None  # noqa: E731
        totals.append({
            "day": day, "coins": len(capped), "total_market_cap": total,
            "total_volume_24h": sum(c["volume_24h"] or 0.0 for c in day_coins),
            "btc_share": share_of(lambda c: c["cmc_id"] == 1) if any(c["cmc_id"] == 1 for c in capped) else None,
            "eth_share": share_of(lambda c: c["cmc_id"] == 1027) if any(c["cmc_id"] == 1027 for c in capped) else None,
            "stablecoin_share": share_of(lambda c: c["kind"] == "stablecoin"),
            "top10_share": sum(c["market_cap"] for c in capped[:10]) / total if total else None,
        })
        groups = defaultdict(list)
        for c in capped:
            groups[c["sector"]].append(c)
        for sector, members in sorted(groups.items()):
            cap = sum(c["market_cap"] for c in members)
            sectors.append({
                "day": day, "sector": sector, "coins": len(members), "market_cap": cap,
                "share": cap / total if total else 0.0,
                "ret_24h": _weighted([(c["market_cap"], c["ret_24h"]) for c in members]),
                "ret_7d": _weighted([(c["market_cap"], c["ret_7d"]) for c in members]),
            })
    return {"models.crypto_marketcap_daily": coins, "models.crypto_market_totals": totals,
            "models.crypto_sector_caps": sectors}
