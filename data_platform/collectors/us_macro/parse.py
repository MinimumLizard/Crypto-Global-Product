"""US macro figures from the agencies' own files: pure functions, bytes in, rows out. No network, no database.

Each parser returns rows {series, day, value, source_series}: balances in millions of US dollars, rates in percent,
the consumer price index as its level. A file with a DOCTYPE or entity declaration is refused (none is needed, and it
is how entity tricks get in), and anything unexpected fails with a reason rather than storing a guess.
"""
from __future__ import annotations

import calendar
import datetime as dt
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile


class MacroFormatError(ValueError):
    pass


def _xml(body: bytes, what: str):
    if b"<!DOCTYPE" in body[:4000].upper() or b"<!ENTITY" in body.upper():
        raise MacroFormatError(f"{what}: declares a DOCTYPE or entities; refused")
    try:
        return ET.fromstring(body)
    except ET.ParseError as exc:
        raise MacroFormatError(f"{what}: not XML ({exc})") from None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _number(text: str | None) -> float | None:
    if text is None:
        return None
    t = text.replace(",", "").replace(" ", "")
    if not t or t.lower() in ("null", "nd", "nc", "na", "n/a", "-", "."):
        return None
    try:
        return float(t)
    except ValueError:
        return None


# --- the Federal Reserve Board's H.4.1 (FRB_h41_xml.zip on the release page) ---------------------------------------

# Which H.4.1 series we keep, as {our name: how to find it}. The Board's own id is used where it is known for certain
# (RESPPANWW, total assets, Wednesday level); otherwise the one series whose short description is exactly this line of
# the release, Wednesday level. If none or several match, the run fails and lists the candidates, so a renamed line is
# noticed, never guessed.
H41_SERIES = {
    "fed_total_assets": {"id": "RESPPANWW", "description": "total assets: wednesday level"},
    "fed_reverse_repos": {"id": None, "description": "reverse repurchase agreements: wednesday level",
                          "exclude": ("foreign official", "others", "other ")},
}


def _h41_document(body: bytes) -> bytes:
    """The data file inside the Board's zip (the one that is not the structure file)."""
    try:
        z = zipfile.ZipFile(io.BytesIO(body))
    except zipfile.BadZipFile:
        raise MacroFormatError("H.4.1: the download is not a zip file") from None
    names = [n for n in z.namelist() if n.lower().endswith(".xml") and "struct" not in n.lower()]
    if len(names) != 1:
        raise MacroFormatError(f"H.4.1: expected one data file in the zip, found {z.namelist()}")
    info = z.getinfo(names[0])
    if info.file_size > 400 * 1024 * 1024:
        raise MacroFormatError("H.4.1: the data file is implausibly large; refused")
    return z.read(names[0])


def _series_description(series) -> str:
    for ann in series.iter():
        if _local(ann.tag) == "Annotation":
            kind = text = None
            for child in ann:
                if _local(child.tag) == "AnnotationType":
                    kind = (child.text or "").strip().lower()
                elif _local(child.tag) == "AnnotationText":
                    text = (child.text or "").strip()
            if kind == "short description" and text:
                return text
    return ""


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def parse_h41(body: bytes, wanted: dict | None = None) -> list[dict]:
    """Rows for the wanted H.4.1 series (H41_SERIES), from the Board's zip of the whole release history."""
    wanted = wanted or H41_SERIES
    root = _xml(_h41_document(body), "H.4.1")
    series = [el for el in root.iter() if _local(el.tag) == "Series" and el.get("SERIES_NAME")]
    if not series:
        raise MacroFormatError("H.4.1: no series in the file")
    rows = []
    for ours, spec in wanted.items():
        chosen = [s for s in series if spec.get("id") and s.get("SERIES_NAME") == spec["id"]]
        if not chosen:
            target = spec["description"]
            chosen = [s for s in series if _norm(_series_description(s)).endswith(target)
                      and not any(x in _norm(_series_description(s)) for x in spec.get("exclude", ()))]
        if len(chosen) != 1:
            line = spec["description"].split(":")[0]
            candidates = sorted(f"{s.get('SERIES_NAME')}: {_series_description(s)}" for s in series
                                if line in _norm(_series_description(s)))[:20]
            raise MacroFormatError(f"H.4.1: {len(chosen)} series match {ours} ({line!r}); candidates: {candidates}")
        s = chosen[0]
        mult = _number(s.get("UNIT_MULT")) or 1.0
        for obs in s:
            if _local(obs.tag) != "Obs":
                continue
            value = _number(obs.get("OBS_VALUE"))
            when = obs.get("TIME_PERIOD")
            if value is None or not when:
                continue
            try:
                day = dt.date.fromisoformat(when[:10])
            except ValueError:
                raise MacroFormatError(f"H.4.1: {s.get('SERIES_NAME')}: unreadable date {when!r}") from None
            rows.append({"series": ours, "day": day, "value": value * mult / 1e6, "source_series": s.get("SERIES_NAME")})
    return rows


# --- the Treasury's Daily Treasury Statement: the Treasury General Account (Fiscal Data API) ------------------------

def parse_dts_cash(body: bytes) -> tuple[list[dict], int]:
    """The Treasury General Account's closing balance each day, and the number of pages the answer has.

    Since 18 April 2022 the closing balance is the row "Treasury General Account (TGA) Closing Balance", in the opening
    balance column (Fiscal Data's own note); before that, the "Federal Reserve Account" (or "Treasury General Account
    (TGA)") row's closing balance. Amounts are in millions of dollars."""
    try:
        doc = json.loads(body)
    except ValueError:
        raise MacroFormatError("DTS: not JSON") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("data"), list):
        raise MacroFormatError(f"DTS: unexpected answer: {str(doc)[:200]}")
    pages = int((doc.get("meta") or {}).get("total-pages") or 1)
    rows = {}
    for r in doc["data"]:
        kind = (r.get("account_type") or "").strip()
        k = kind.lower()
        if "closing balance" in k and "tga" in k:
            value = _number(r.get("open_today_bal"))
        elif k in ("federal reserve account", "treasury general account (tga)"):
            value = _number(r.get("close_today_bal"))
        else:
            continue
        if value is None:
            continue
        try:
            day = dt.date.fromisoformat(r["record_date"])
        except (KeyError, ValueError):
            raise MacroFormatError(f"DTS: a row without a readable record_date: {r}") from None
        rows[day] = {"series": "tga", "day": day, "value": value, "source_series": kind}
    return [rows[d] for d in sorted(rows)], pages


# --- the Treasury's daily par yield curve (XML feed, one year per file) --------------------------------------------

TENORS = {"BC_1MONTH": "ust_1m", "BC_1_5MONTH": "ust_6w", "BC_2MONTH": "ust_2m", "BC_3MONTH": "ust_3m",
          "BC_4MONTH": "ust_4m", "BC_6MONTH": "ust_6m", "BC_1YEAR": "ust_1y", "BC_2YEAR": "ust_2y", "BC_3YEAR": "ust_3y",
          "BC_5YEAR": "ust_5y", "BC_7YEAR": "ust_7y", "BC_10YEAR": "ust_10y", "BC_20YEAR": "ust_20y",
          "BC_30YEAR": "ust_30y"}


def parse_yield_curve(body: bytes) -> list[dict]:
    """Every day's par yields (percent) by maturity from the Treasury's XML feed (an Atom feed whose entries hold
    NEW_DATE and BC_<maturity> properties). A maturity not quoted that day (e.g. 20 years before 1993) is absent."""
    root = _xml(body, "yield curve")
    if _local(root.tag) != "feed":
        raise MacroFormatError(f"yield curve: not an Atom feed (root {_local(root.tag)!r})")
    rows = []
    for entry in root.iter():
        if _local(entry.tag) != "properties":
            continue
        props = {_local(c.tag): (c.text or "").strip() for c in entry}
        when = props.get("NEW_DATE")
        if not when:
            raise MacroFormatError("yield curve: an entry without NEW_DATE")
        try:
            day = dt.date.fromisoformat(when[:10])
        except ValueError:
            raise MacroFormatError(f"yield curve: unreadable NEW_DATE {when!r}") from None
        for field, ours in TENORS.items():
            v = _number(props.get(field))
            if v is not None:
                if not -5 < v < 30:
                    raise MacroFormatError(f"yield curve: {day} {field} = {v} is not a plausible yield")
                rows.append({"series": ours, "day": day, "value": v, "source_series": field})
    return rows


# --- the Bureau of Labor Statistics: CPI and unemployment (public API, version 1) ----------------------------------

BLS_SERIES = {"CUUR0000SA0": "cpi", "CUUR0000SA0L1E": "core_cpi", "LNS14000000": "unemployment"}


def parse_bls(body: bytes) -> list[dict]:
    """Monthly values, dated the month's last day. Annual averages (period M13) are skipped."""
    try:
        doc = json.loads(body)
    except ValueError:
        raise MacroFormatError("BLS: not JSON") from None
    if doc.get("status") != "REQUEST_SUCCEEDED":
        raise MacroFormatError(f"BLS: {doc.get('status')}: {doc.get('message')}")
    rows = []
    for s in (doc.get("Results") or {}).get("series", []):
        ours = BLS_SERIES.get(s.get("seriesID"))
        if not ours:
            raise MacroFormatError(f"BLS: unexpected series {s.get('seriesID')!r}")
        for r in s.get("data", []):
            period = r.get("period", "")
            if not re.fullmatch(r"M(0[1-9]|1[0-2])", period):
                continue
            value = _number(r.get("value"))
            if value is None:
                continue
            year, month = int(r["year"]), int(period[1:])
            day = dt.date(year, month, calendar.monthrange(year, month)[1])
            rows.append({"series": ours, "day": day, "value": value, "source_series": s["seriesID"]})
    return sorted(rows, key=lambda r: (r["series"], r["day"]))
