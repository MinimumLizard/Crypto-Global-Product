"""The US macro collectors: each agency's file parsed from constructed copies in its documented shape, anything
unexpected refused, and the collectors against fake answers (archived, append-only, reruns add nothing)."""
from __future__ import annotations

import datetime as dt
import io
import json
import zipfile
from pathlib import Path

import pytest

from data_platform.collectors.us_macro import collector as mc
from data_platform.collectors.us_macro import parse
from data_platform.core.collector import Context
from data_platform.core.http import Response

UTC = dt.timezone.utc
FIX = Path(__file__).parent / "fixtures" / "us_macro"


def h41_zip(xml: bytes | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("H41_data.xml", xml if xml is not None else (FIX / "h41_data_constructed.xml").read_bytes())
        z.writestr("H41_struct.xml", b"<structure/>")
    return buf.getvalue()


def dts(rows, pages=1) -> bytes:
    return json.dumps({"data": rows, "meta": {"count": len(rows), "total-pages": pages}, "links": {}}).encode()


def bls(series: dict) -> bytes:
    return json.dumps({"status": "REQUEST_SUCCEEDED", "message": [], "Results": {"series": [
        {"seriesID": sid, "data": rows} for sid, rows in series.items()]}}).encode()


# --- parsers -------------------------------------------------------------------------------------------------------

def test_h41_keeps_total_assets_and_reverse_repos_in_millions():
    rows = parse.parse_h41(h41_zip())
    by = {(r["series"], r["day"]): r for r in rows}
    assert by[("fed_total_assets", dt.date(2026, 12, 16))]["value"] == 6_610_000
    assert by[("fed_total_assets", dt.date(2026, 12, 16))]["source_series"] == "RESPPANWW"
    # the total line, not its foreign official part
    assert by[("fed_reverse_repos", dt.date(2026, 12, 16))]["value"] == 310_000
    assert by[("fed_reverse_repos", dt.date(2026, 12, 16))]["source_series"] == "RESH4RRAWW"
    assert {r["series"] for r in rows} == {"fed_total_assets", "fed_reverse_repos"}


def test_h41_fails_with_the_candidates_when_a_line_cannot_be_told_apart():
    xml = (FIX / "h41_data_constructed.xml").read_bytes().replace(b"Foreign official and international accounts: ", b"")
    with pytest.raises(parse.MacroFormatError, match="2 series match fed_reverse_repos.*RESH4RR"):
        parse.parse_h41(h41_zip(xml))


@pytest.mark.parametrize("body, message", [
    (b"not a zip", "not a zip"),
    (h41_zip(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x/>'), "DOCTYPE"),
    (h41_zip(b"<x/>"), "no series"),
])
def test_h41_refuses_anything_unexpected(body, message):
    with pytest.raises(parse.MacroFormatError, match=message):
        parse.parse_h41(body)


def test_the_treasury_general_account_before_and_after_the_2022_change():
    rows, pages = parse.parse_dts_cash(dts([
        {"record_date": "2022-04-14", "account_type": "Federal Reserve Account", "open_today_bal": "900000",
         "close_today_bal": "950000"},
        {"record_date": "2026-12-17", "account_type": "Treasury General Account (TGA) Opening Balance",
         "open_today_bal": "800000", "close_today_bal": "null"},
        {"record_date": "2026-12-17", "account_type": "Treasury General Account (TGA) Closing Balance",
         "open_today_bal": "812,345", "close_today_bal": "null"},
        {"record_date": "2026-12-17", "account_type": "Short-Term Cash Investments", "open_today_bal": "0",
         "close_today_bal": "null"},
    ], pages=3))
    assert pages == 3
    assert [(r["day"], r["value"]) for r in rows] == [(dt.date(2022, 4, 14), 950000.0), (dt.date(2026, 12, 17), 812345.0)]
    with pytest.raises(parse.MacroFormatError, match="unexpected"):
        parse.parse_dts_cash(b'{"error": "bad filter"}')


def test_the_yield_curve_by_maturity():
    rows = parse.parse_yield_curve((FIX / "yield_curve_constructed.xml").read_bytes())
    by = {(r["series"], r["day"]): r["value"] for r in rows}
    assert by[("ust_10y", dt.date(2026, 12, 18))] == 4.22 and by[("ust_6w", dt.date(2026, 12, 17))] == 3.93
    assert ("ust_20y", dt.date(2026, 12, 18)) not in by                 # not quoted that day
    assert not [r for r in rows if r["source_series"].endswith("DISPLAY")]
    with pytest.raises(parse.MacroFormatError, match="Atom"):
        parse.parse_yield_curve(b"<rss/>")
    bad = (FIX / "yield_curve_constructed.xml").read_bytes().replace(b">4.22<", b">422<")
    with pytest.raises(parse.MacroFormatError, match="plausible"):
        parse.parse_yield_curve(bad)


def test_bls_months_are_dated_at_month_end_and_annual_averages_skipped():
    rows = parse.parse_bls(bls({"CUUR0000SA0": [
        {"year": "2026", "period": "M11", "value": "325.031"}, {"year": "2026", "period": "M02", "value": "320.0"},
        {"year": "2025", "period": "M13", "value": "318.0"}, {"year": "2025", "period": "M12", "value": "-"}]}))
    assert [(r["day"], r["value"]) for r in rows] == [(dt.date(2026, 2, 28), 320.0), (dt.date(2026, 11, 30), 325.031)]
    with pytest.raises(parse.MacroFormatError, match="REQUEST_NOT_PROCESSED"):
        parse.parse_bls(json.dumps({"status": "REQUEST_NOT_PROCESSED", "message": ["daily threshold"]}).encode())
    with pytest.raises(parse.MacroFormatError, match="unexpected series"):
        parse.parse_bls(bls({"XYZ": []}))


# --- the collectors against fake answers --------------------------------------------------------------------------

class Fake:
    def __init__(self, now, answers):
        self.now, self.answers, self.calls = now, answers, []

    def request(self, method, url, params=None, headers=None):
        self.calls.append((url, dict(params or {})))
        body = self.answers(url, params or {})
        return Response(method, url, params, 200, body, "application/octet-stream", self.now)


def run(cls, conn, store, http):
    result = cls(Context(conn, store, http, None, http.now)).collect()
    conn.commit()
    return result


@pytest.mark.db
def test_every_collector_stores_once_and_reruns_add_nothing(conn, store):
    now = dt.datetime(2026, 12, 19, 6, tzinfo=UTC)
    yields = (FIX / "yield_curve_constructed.xml").read_bytes()

    def answers(url, params):
        if url == mc.H41_ZIP:
            return h41_zip()
        if url == mc.DTS_API:
            page = int(params["page[number]"])
            day = dt.date(2026, 12, 16) + dt.timedelta(days=page - 1)
            return dts([{"record_date": day.isoformat(), "account_type": "Treasury General Account (TGA) Closing Balance",
                         "open_today_bal": str(800000 + page), "close_today_bal": "null"}], pages=2)
        if url == mc.YIELDS_XML:
            return yields if params["field_tdr_date_value"] == "2026" else b'<feed xmlns="http://www.w3.org/2005/Atom"/>'
        if url.startswith("https://api.bls.gov/"):
            sid = url.rsplit("/", 1)[-1]
            return bls({sid: [{"year": "2026", "period": "M11", "value": "4.4" if sid.startswith("LNS") else "325.0"}]})
        raise AssertionError(url)

    http = Fake(now, answers)
    assert run(mc.FedH41Collector, conn, store, http).rows_added == 4     # the 2010 figure is before the history start
    assert run(mc.TreasuryCashCollector, conn, store, http).rows_added == 2
    first = run(mc.TreasuryYieldsCollector, conn, store, http)
    assert first.rows_added == 9                                         # six maturities, then three
    assert [p["field_tdr_date_value"] for u, p in http.calls if u == mc.YIELDS_XML] == [str(y) for y in range(2011, 2027)]
    assert run(mc.BLSCollector, conn, store, http).rows_added == 3

    again = Fake(now + dt.timedelta(days=1), answers)
    for cls in mc.COLLECTORS:
        assert run(cls, conn, store, again).rows_added == 0
    # later runs ask only for recent figures
    assert [p["field_tdr_date_value"] for u, p in again.calls if u == mc.YIELDS_XML] == ["2026"]
    assert [p["filter"] for u, p in again.calls if u == mc.DTS_API][0] == "record_date:gte:2026-12-10"
    fetches = conn.execute("select count(distinct source_id) n from ops.raw_fetches").fetchone()["n"]
    assert fetches == 4
    tga = conn.execute("select value from macro.observation where series = 'tga' order by day").fetchall()
    assert [r["value"] for r in tga] == [800001.0, 800002.0]
    # and the model turns them into the charts' series
    from conftest import run_models
    run_models(conn, ["us_macro"])
    net = conn.execute("select day, value from models.macro_series where series = 'net_liquidity'").fetchall()
    assert [(r["day"], r["value"]) for r in net] == [(dt.date(2026, 12, 16), (6_610_000 - 800_001 - 310_000) * 1e6)]
