"""The coin register, config/crypto_assets.yaml: each crypto-asset's name, sector and kind (decision 0028).

The price source decides which coins are collected (the Bitstamp collector discovers its pairs each day); this
register only names and groups them. A collected coin missing from the register is still collected and shown, under
its ticker and in the sector "other", so a new listing never waits for a code change.

    python -m data_platform.core.assets check          # the register is valid
    python -m data_platform.core.assets unclassified   # collected coins the register does not name yet (DATABASE_URL)
"""
from __future__ import annotations

import argparse
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from .settings import REPO_ROOT

ASSETS_FILE = REPO_ROOT / "config" / "crypto_assets.yaml"
SYMBOL = re.compile(r"^[a-z0-9]{1,15}$")
Kind = Literal["coin", "stablecoin", "pegged", "fiat"]

# Quote currencies the collector understands, longest first so "usdt" is never read as "usd" + "t".
QUOTES = ("usdt", "usdc", "usd", "btc", "eur", "gbp")


class Asset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    sector: str
    kind: Kind = "coin"

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        if not v.strip() or v != v.strip():
            raise ValueError("a name must not be empty or padded")
        return v


class Register(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sectors: list[str]
    assets: dict[str, Asset]

    @model_validator(mode="after")
    def _consistent(self) -> "Register":
        if len(set(self.sectors)) != len(self.sectors):
            raise ValueError("a sector is listed twice")
        if "other" not in self.sectors:
            raise ValueError("the sector 'other' (for coins the register does not name) must exist")
        for symbol, asset in self.assets.items():
            if not SYMBOL.match(symbol):
                raise ValueError(f"{symbol!r}: keys are Bitstamp's base symbol, lower-case letters and digits")
            if asset.sector not in self.sectors:
                raise ValueError(f"{symbol}: unknown sector {asset.sector!r}")
            if asset.kind == "stablecoin" and asset.sector != "stablecoins":
                raise ValueError(f"{symbol}: a stablecoin belongs in the sector 'stablecoins'")
        names = [a.name.lower() for a in self.assets.values()]
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise ValueError(f"two coins share a name: {dupes}")
        return self

    def get(self, symbol: str) -> Asset:
        """The register's entry, or a stand-in for a coin it does not name yet (its ticker, sector 'other')."""
        return self.assets.get(symbol) or Asset(name=symbol.upper(), sector="other")

    def excluded(self) -> list[str]:
        """Base symbols that are not freely floating crypto-assets: stablecoins, pegged tokens and currencies."""
        return sorted(s for s, a in self.assets.items() if a.kind != "coin")


def _with_raw_keys(raw: dict) -> dict:
    # YAML reads a key such as 1inch as a string already; a purely numeric key would become an int. Keep keys text.
    raw = dict(raw or {})
    raw["assets"] = {str(k): v for k, v in (raw.get("assets") or {}).items()}
    return raw


def load(path: Path = ASSETS_FILE) -> Register:
    return Register.model_validate(_with_raw_keys(yaml.safe_load(path.read_text())))


@lru_cache(maxsize=1)
def register() -> Register:
    return load()


def split_pair(pair: str) -> tuple[str, str]:
    """('btc', 'usd') for 'btcusd': Bitstamp's url_symbol is the base symbol followed by the quote symbol."""
    for quote in QUOTES:
        if pair.endswith(quote) and len(pair) > len(quote):
            return pair[: -len(quote)], quote
    raise ValueError(f"{pair!r} does not end in a known quote currency {QUOTES}")


def web_export(reg: Register | None = None) -> dict:
    """What the website needs: names, sectors and kinds, keyed by base symbol. Generated into web/lib/generated."""
    reg = reg or register()
    return {
        "sectors": reg.sectors,
        "assets": {s: {"name": a.name, "sector": a.sector, "kind": a.kind} for s, a in sorted(reg.assets.items())},
    }


def unclassified(conn) -> list[str]:
    """Pairs that are collected, quoted in US dollars, and whose base the register does not name."""
    reg = register()
    pairs = [r["pair"] for r in conn.execute("select distinct pair from crypto.ohlc_daily order by pair")]
    out = []
    for pair in pairs:
        try:
            base, quote = split_pair(pair)
        except ValueError:
            out.append(pair)
            continue
        if quote == "usd" and base not in reg.assets:
            out.append(pair)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check", "unclassified"])
    args = parser.parse_args(argv)
    reg = load()
    if args.command == "check":
        kinds = {k: sum(a.kind == k for a in reg.assets.values()) for k in ("coin", "stablecoin", "pegged", "fiat")}
        print(f"coin register: {len(reg.assets)} entries in {len(reg.sectors)} sectors; {kinds}")
        return 0
    from . import db, settings
    conn = db.connect(settings.load().database_url)
    missing = unclassified(conn)
    for pair in missing:
        print(pair)
    print(f"{len(missing)} collected pair(s) the register does not name yet (they show under their ticker, in 'other')")
    return 0


if __name__ == "__main__":
    sys.exit(main())


def sync(conn, reg: Register | None = None) -> int:
    """Copy the register into crypto.asset_register (migration 0010), which models read. Replaces it whole, in the
    caller's transaction. Returns the number of entries."""
    reg = reg or load()
    conn.execute("delete from crypto.asset_register")
    with conn.cursor() as cur:
        cur.executemany("insert into crypto.asset_register (symbol, name, sector, kind) values (%s, %s, %s, %s)",
                        [(s, a.name, a.sector, a.kind) for s, a in sorted(reg.assets.items())])
    return len(reg.assets)
