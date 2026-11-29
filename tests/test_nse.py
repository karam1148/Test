from tracker.nse import apply_live_quote, from_records, _records


def rec(d, c, series="EQ"):
    return {"date": d, "open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 10, "series": series}


def test_chunks_merged_sorted_and_t0_dropped():
    chunks = [{"data": [rec("2026-11-02", 3), rec("2026-11-03", 4)]},
              {"data": [rec("2026-10-30", 1), rec("2026-10-31", 99, "T0")]}]
    df = from_records(_records(chunks))
    assert list(df["Close"]) == [1, 3, 4]


def test_live_quote_updates_today():
    df = from_records([rec("2026-11-26", 10), rec("2026-11-27", 11)])
    q = {"stock": {"openPrice": 11, "highPrice": 13, "lowPrice": 10.5, "lastTradedPrice": 12.5,
                   "volume": 5, "latestTimestamp": "2026-11-27 15:29:59"}}
    out = apply_live_quote(df, q)
    assert len(out) == 2 and out["Close"].iloc[-1] == 12.5
    out = apply_live_quote(df, {**q["stock"], "latestTimestamp": "2026-11-30 10:00:00"})
    assert len(out) == 3 and out.index[-1].day == 30
