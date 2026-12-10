"""Track record of the morning sheets: what following each sheet's top idea every day would have earned.

Rules (also printed on the page):
- Each weekday, the idea ranked first on each of the three research sheets (Volatility, Dispersion, Basket) is traded.
  The sheet is read after the close of its date; the trade is entered at the close of the next session and held
  21 sessions (one month), like the backtests behind the ideas.
- Each trade is sized so that the worst case printed on the sheet that day equals EUR 10,000. That is the only way
  to add vol points, correlation points and basket returns, and it is how the sheets rank their ideas.
- Closed trades count their final result. Open trades are marked every day: vol, correlation and dispersion trades
  by accrual (result so far x days elapsed / 21, as a swap is marked), baskets at the day's prices.
- No transaction costs. Ideas that are advice rather than a trade (stay flat, timing around an event) count as zero.

Outcomes reuse the research code of each project: dispersion's point-in-time top 50 and realized correlation,
basket_optimizer's covariance and optimizers, vol_dashboard's delta-hedged straddle. Prices come from Yahoo, COR1M
from CBOE. Nothing is written into the project checkouts.

Usage: python track/build_track.py --root <folder with vol_dashboard, dispersion, basket_optimizer checkouts>
"""
from __future__ import annotations

import argparse
import io
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import requests
import yfinance as yf

RISK_EUR = 10_000
HORIZON = 21
ANN = 252
PRICE_START = "2025-06-01"  # 252 sessions of history before the first sheet, for the basket covariance
OUT = Path(__file__).resolve().parents[1] / "sheet" / "track.json"
SHEETS = [  # (key on the page, checkout folder, label)
    ("vol", "vol_dashboard", "Volatility"),
    ("dispersion", "dispersion", "Dispersion"),
    ("basket", "basket_optimizer", "Basket"),
]
COLORS = {"total": "#37352f", "vol": "#2f6f9f", "dispersion": "#b5653a", "basket": "#4f8a5b"}


# ---------------------------------------------------------------- inputs

def sheet_history(repo: Path) -> list[dict]:
    """Every committed version of sheet/latest.json; the last commit of each sheet date wins (re-runs and restatements)."""
    log = subprocess.run(["git", "-C", str(repo), "log", "--reverse", "--format=%H", "--", "sheet/latest.json"],
                         capture_output=True, text=True, check=True).stdout.split()
    by_date: dict[str, dict] = {}
    for sha in log:
        raw = subprocess.run(["git", "-C", str(repo), "show", f"{sha}:sheet/latest.json"], capture_output=True, text=True)
        if raw.returncode:
            continue
        try:
            s = json.loads(raw.stdout)
        except json.JSONDecodeError:
            continue
        if s.get("as_of") and s.get("ideas"):
            by_date[s["as_of"][:10]] = {"as_of": s["as_of"][:10], "ideas": s["ideas"], "commit": sha[:7]}
    return [by_date[d] for d in sorted(by_date)]


def download(tickers: list[str], adjusted: bool) -> pd.DataFrame:
    """Daily closes from Yahoo; names a batch drops come back on a retry."""
    field = "Close"
    px = yf.download(tickers, start=PRICE_START, auto_adjust=adjusted, progress=False, threads=True)[field]
    px = px.to_frame(tickers[0]) if isinstance(px, pd.Series) else px
    for _ in range(4):
        miss = [t for t in tickers if t not in px or px[t].dropna().empty]
        if not miss:
            break
        time.sleep(5)
        extra = yf.download(miss, start=PRICE_START, auto_adjust=adjusted, progress=False)[field]
        extra = extra.to_frame(miss[0]) if isinstance(extra, pd.Series) else extra
        px = px.drop(columns=[c for c in miss if c in px]).join(extra, how="outer")
    px.index = pd.to_datetime(px.index).tz_localize(None)
    return px.sort_index().dropna(how="all")


def cboe(index: str) -> pd.Series:
    """CBOE's daily file, plus the sessions it has not published yet from Yahoo (the file runs a day late)."""
    r = requests.get(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{index}_History.csv", timeout=30)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    s = df.set_index(pd.to_datetime(df["DATE"]))["CLOSE"].astype(float)
    try:
        y = download([f"^{index}"], adjusted=False)[f"^{index}"].dropna()
        s = pd.concat([s, y[y.index > s.index[-1]]])
    except Exception:
        pass
    return s.sort_index()


# ---------------------------------------------------------------- one trade = a path of daily marks

def _sessions_after(index: pd.DatetimeIndex, day: pd.Timestamp) -> pd.DatetimeIndex:
    return index[index > day]


def vol_path(strike: float, close: pd.Series, entry: pd.Timestamp, sign: float = 1.0) -> pd.Series:
    """Short (sign +1) or long (-1) variance at `strike` vol points against the close-to-close realized vol after entry,
    marked by accrual: (strike - realized so far) x days / 21."""
    r = np.log(close / close.shift(1)).dropna()
    fwd = r[r.index > entry].iloc[:HORIZON]
    marks = {}
    for k in range(1, len(fwd) + 1):
        rv = float(fwd.iloc[:k].std() * math.sqrt(ANN) * 100) if k >= 2 else strike
        marks[fwd.index[k - 1]] = sign * (strike - rv) * k / HORIZON
    return pd.Series(marks, dtype=float)


def straddle_path(atm_vol: float, close: pd.Series, entry: pd.Timestamp) -> pd.Series:
    """Delta-hedged short ATM straddle, % of spot. Closed: vol_dashboard's hedge_one_trade on the 21-session path.
    Open: vega accrual (vega per vol point x (ATM vol - realized so far) x days / 21)."""
    from vol_dashboard import hedging
    path = close[close.index >= entry].iloc[: HORIZON + 1]
    vega_pct = hedging.straddle_vega(1.0, 1.0, atm_vol / 100, HORIZON / ANN) * 0.01 * 100  # % of spot per vol point
    marks = dict(vol_path(atm_vol, close, entry) * vega_pct)
    if len(path) == HORIZON + 1:
        marks[path.index[-1]] = float(hedging.hedge_one_trade(path.values, atm_vol / 100)["pnl_pct"])
    return pd.Series(marks, dtype=float).sort_index()


class Correlation:
    """Realized correlation of the point-in-time top 50 against SPY, dispersion's own definition, for any window."""

    def __init__(self, adj: pd.DataFrame, close: pd.DataFrame, shares: pd.Series):
        from dispersion.universe import point_in_time_weights
        names = [t for t in shares.index if t in close]
        self.adj, self.spy = adj[names], adj["SPY"]
        self.w = point_in_time_weights(close[names], shares[names], 50)
        self.cache: dict[int, pd.Series] = {}

    def rho(self, window: int) -> pd.Series:
        from dispersion.correlation import realized_correlation_history
        if window not in self.cache:
            self.cache[window] = realized_correlation_history(self.adj, self.w, window=window, index_prices=self.spy)["rho"] * 100
        return self.cache[window]

    def path(self, strike: float, entry: pd.Timestamp, sign: float) -> pd.Series:
        """sign +1 = long correlation (receive realized, pay the strike)."""
        days = _sessions_after(self.adj.index, entry)[:HORIZON]
        marks = {}
        for k, d in enumerate(days, 1):
            realized = float(self.rho(k).get(d, np.nan)) if k >= 2 else strike
            marks[d] = sign * (realized - strike) * k / HORIZON
        return pd.Series(marks, dtype=float)


def book_path(root: Path, entry: pd.Timestamp, adj: pd.DataFrame, weights: pd.Series, excl_earnings: bool) -> pd.Series:
    """Vega-weighted dispersion book from the chain snapshot saved on the entry date (or the last one before it):
    long each single name's variance at its ATM vol, short SPY's. Vol points per unit of index vega."""
    data = root / "dispersion" / "data"
    snaps = sorted(p for p in data.glob("implied_snapshot_*_30d.csv") if p.stem.split("_")[2] <= str(entry.date()))
    snap = pd.read_csv(snaps[-1])
    hist = pd.read_csv(data / "implied_corr_history.csv", parse_dates=["date"])
    hist = hist[(hist["target_days"] == 30) & (hist["date"] <= entry)]
    index_iv = float(hist["index_iv"].iloc[-1]) if len(hist) else float(snap.loc[snap.ticker == "SPY", "atm_iv"].iloc[0])
    legs = snap[(snap.ticker != "SPY") & snap.atm_iv.notna() & snap.ticker.isin(adj.columns)].copy()
    if excl_earnings and "earnings" in legs:
        e, x = pd.to_datetime(legs["earnings"], errors="coerce"), pd.to_datetime(legs["expiry"], errors="coerce")
        legs = legs[~(e <= x).fillna(False)]
    legs["vw"] = weights.reindex(legs.ticker).fillna(0).values
    legs = legs[legs.vw > 0]
    legs["vw"] /= legs["vw"].sum()
    r = np.log(adj / adj.shift(1))
    fwd = r[r.index > entry].iloc[:HORIZON]
    marks = {fwd.index[0]: 0.0} if len(fwd) else {}  # one session gives no realized vol yet
    for k in range(2, len(fwd) + 1):
        rv = fwd.iloc[:k].std() * math.sqrt(ANN) * 100
        single = float((legs.vw.values * (rv[legs.ticker].values - legs.atm_iv.values)).sum())
        marks[fwd.index[k - 1]] = (single - (float(rv["SPY"]) - index_iv)) * k / HORIZON
    return pd.Series(marks, dtype=float)


def basket_path(title: str, as_of: pd.Timestamp, entry: pd.Timestamp, adj: pd.DataFrame, names: list[str]) -> pd.Series:
    """Buy the basket at the entry close with the weights the sheet would compute (basket_optimizer's covariance and
    optimizers on data up to the sheet date), let it drift for 21 sessions. % of the amount invested."""
    from basket import covariance as cv, optimizers as opt
    from basket.sheet import DEFAULTS as P
    from basket.universe import MAG7
    scheme = next(m for m in opt.METHODS if title.startswith(m))
    simple = adj[names].pct_change()
    if scheme == "Equal weight":
        wt = pd.Series(1 / len(names), index=names)
    else:
        hist = np.log1p(simple[simple.index <= as_of].iloc[-P["window"]:]).dropna(axis=1)
        cov = cv.ESTIMATORS[P["estimator"]](hist)
        wt = opt.METHODS[scheme](cov, max_weight=P["max_weight"], group_caps={"mag7": (MAG7, P["mag7_cap"])})
    fwd = simple[simple.index > entry].iloc[:HORIZON][wt.index].fillna(0)
    nav = ((1 + fwd).cumprod() * wt).sum(axis=1) / wt.sum()
    daily = nav.pct_change().fillna(nav.iloc[0] - 1) if len(nav) else nav
    if "vol target" in title:  # basket_optimizer's overlay: leverage = target / trailing 22d vol, set the day before, capped
        past = (simple[simple.index <= entry].iloc[-260:][wt.index].fillna(0) * wt).sum(axis=1)
        both = pd.concat([past, daily])
        lev = (P["target"] / (both.rolling(22).std() * math.sqrt(ANN))).clip(upper=P["max_leverage"]).shift(1).reindex(daily.index)
        daily = lev * daily
    return ((1 + daily).cumprod() - 1) * 100


# ---------------------------------------------------------------- the record

def family(title: str) -> str:
    t = re.sub(r" \(\d+\.\d+x today\)", "", title)
    t = re.sub(r" \(\d{4}-\d{2}-\d{2}\)", "", t)
    return t.replace(" excluding earnings names", "")


def build(root: Path) -> dict:
    sys.path[:0] = [str(root / d / "src") for _, d, _ in SHEETS]
    from basket.data import completed_sessions

    hist = {key: sheet_history(root / d) for key, d, _ in SHEETS}
    first = min(h[0]["as_of"] for h in hist.values())

    w_disp = pd.read_csv(root / "dispersion" / "data" / "weights_top50.csv").set_index("ticker")["weight"]
    w_bask = pd.read_csv(root / "basket_optimizer" / "data" / "weights_top50.csv")["ticker"].tolist()
    shares = pd.read_csv(root / "dispersion" / "data" / "pit_shares.csv").set_index("ticker")["shares"]
    stocks = sorted(set(shares.index) | set(w_disp.index) | set(w_bask) | {"SPY"})
    raw = yf.download(stocks, start=PRICE_START, auto_adjust=False, progress=False, threads=True)
    close, adj = raw["Close"], raw["Adj Close"]
    miss = [t for t in stocks if t not in adj or adj[t].dropna().empty]
    if miss:
        c2, a2 = download(miss, adjusted=False), download(miss, adjusted=True)
        close, adj = close.drop(columns=miss, errors="ignore").join(c2), adj.drop(columns=miss, errors="ignore").join(a2)
    for df in (close, adj):
        df.index = pd.to_datetime(df.index).tz_localize(None)
    close, adj = completed_sessions(close.dropna(how="all")), completed_sessions(adj.dropna(how="all"))
    idx = completed_sessions(download(["^OVX", "CL=F", "^GSPC", "^VIX"], adjusted=False))
    cor1m = cboe("COR1M")
    corr = Correlation(adj, close, shares)
    sessions = adj.index

    trades, warnings = [], []
    for key, _, label in SHEETS:
        for s in hist[key]:
            top = min(s["ideas"], key=lambda i: i.get("rank", 99))
            title, st = top["title"], top.get("stats") or {}
            as_of = pd.Timestamp(s["as_of"])
            after = _sessions_after(sessions, as_of)
            if not len(after):
                continue  # read tonight, traded tomorrow
            entry = after[0]
            worst = st.get("worst")
            row = {"sheet": key, "label": label, "as_of": s["as_of"], "entry": str(entry.date()), "title": title,
                   "family": family(title), "worst": worst, "entry_level": None, "unit": "", "path": pd.Series(dtype=float)}
            try:
                if title.startswith("Sell WTI vol"):
                    lvl = float(idx["^OVX"].loc[:entry].dropna().iloc[-1])
                    row.update(entry_level=f"OVX {lvl:.1f}", unit="vol pts", path=vol_path(lvl, idx["CL=F"].dropna(), entry))
                elif title.startswith(("Sell 1-month S&P variance", "Own 1-month S&P variance")):
                    lvl = float(idx["^VIX"].loc[:entry].dropna().iloc[-1])
                    sign = 1.0 if title.startswith("Sell") else -1.0
                    row.update(entry_level=f"VIX {lvl:.1f}", unit="vol pts", path=vol_path(lvl, idx["^GSPC"].dropna(), entry, sign))
                elif title.startswith("Sell the 1-month ATM S&P straddle"):
                    from vol_dashboard.atm import MEASURED_RATIO
                    lvl = float(idx["^VIX"].loc[:entry].dropna().iloc[-1]) * MEASURED_RATIO["^VIX"]
                    row.update(entry_level=f"ATM vol {lvl:.1f}", unit="% of spot", path=straddle_path(lvl, idx["^GSPC"].dropna(), entry))
                elif "correlation swap" in title or title.startswith("Buy correlation"):
                    lvl = float(cor1m.loc[:entry].iloc[-1])
                    sign = 1.0 if title.startswith("Buy") else -1.0
                    row.update(entry_level=f"COR1M {lvl:.1f}", unit="corr pts", path=corr.path(lvl, entry, sign))
                elif "dispersion book" in title:
                    row.update(entry_level="chains of the day", unit="vol pts",
                               path=book_path(root, entry, adj, w_disp, "excluding earnings" in title))
                elif key == "basket" and any(title.startswith(m) for m in ("Equal weight", "Risk parity", "Min variance", "Inverse vol", "Max diversification", "HRP")):
                    row.update(entry_level="close", unit="%", path=basket_path(title, as_of, entry, adj, [t for t in w_bask if t in adj]))
                else:
                    row.update(unit="no trade")  # advice to stay flat or about timing: nothing to mark
            except Exception as exc:  # one bad trade must not stop the page
                warnings.append(f"{label} {s['as_of']}: {type(exc).__name__}: {str(exc)[:100]}")
                row["unit"] = "no trade"
            trades.append(row)

    # daily marks in euros, carried forward after expiry; nothing before entry
    days = sessions[sessions > pd.Timestamp(first)]
    paths = {}
    for i, t in enumerate(trades):
        p = t["path"].dropna()
        p = p[~p.index.duplicated(keep="last")]
        scale = RISK_EUR / abs(t["worst"]) if t["worst"] else 0.0
        t["days"] = int(len(p))
        t["closed"] = len(p) >= HORIZON
        t["result"] = float(p.iloc[-1]) if len(p) else 0.0
        t["eur"] = t["result"] * scale if t["unit"] != "no trade" else 0.0
        paths[i] = (p * scale).reindex(days).ffill().fillna(0.0) if t["unit"] != "no trade" else pd.Series(0.0, index=days)
    eur = pd.DataFrame(paths)
    by_sheet = {key: eur[[i for i, t in enumerate(trades) if t["sheet"] == key]].sum(axis=1) for key, _, _ in SHEETS}
    total = sum(by_sheet.values())
    return {"trades": trades, "by_sheet": by_sheet, "total": total, "warnings": warnings, "first": first,
            "as_of": str(days[-1].date()) if len(days) else first}


# ---------------------------------------------------------------- the page

def _k(x: float) -> str:
    return f"{x / 1000:+,.0f}k €".replace("-", "−")


def _res(v: float, unit: str) -> str:
    if unit == "no trade":
        return "no trade"
    u = {"%": "%", "% of spot": "% of spot"}.get(unit, " " + unit)
    return (f"{v:+.2f}{u}" if "%" in unit else f"{v:+.1f}{u}").replace("-", "−")


def page(r: dict) -> dict:
    trades, total = r["trades"], r["total"]
    live = [t for t in trades if t["unit"] != "no trade"]
    closed = [t for t in live if t["closed"]]
    won = sum(t["eur"] > 0 for t in closed)
    tot = float(total.iloc[-1]) if len(total) else 0.0
    sheet_tot = {k: float(v.iloc[-1]) if len(v) else 0.0 for k, v in r["by_sheet"].items()}
    names = {k: lbl for k, _, lbl in SHEETS}
    open_n = len(live) - len(closed)
    peak = float((total.cummax() - total).max()) if len(total) else 0.0
    first = pd.Timestamp(r["first"]).strftime("%-d %B %Y")

    headline = (f"Trading the top idea of each sheet every day since {first} would show {_k(tot)} today: "
                + ", ".join(f"{names[k]} {_k(v)}" for k, v in sheet_tot.items())
                + f". {len(closed)} trades are closed ({won} winners) and {open_n} are still open. Each trade risks €10,000 at the worst case its sheet printed; no costs.")

    tiles = [
        {"label": "Total P&L", "value": round(tot / 1000, 1), "unit": "k€", "sub": f"since {first}", "tone": "pos" if tot >= 0 else "neg",
         "spark": [round(float(x) / 1000, 1) for x in total.values[-60:]]},
        *[{"label": f"{names[k]} sheet", "value": round(v / 1000, 1), "unit": "k€", "sub": f"{sum(t['sheet'] == k for t in live)} trades",
           "tone": "pos" if v >= 0 else "neg", "spark": [round(float(x) / 1000, 1) for x in r["by_sheet"][k].values[-60:]]}
          for k, v in sheet_tot.items()],
        {"label": "Closed trades won", "value": won, "unit": "trades", "sub": f"of {len(closed)} closed; {open_n} still open", "tone": "neutral", "spark": []},
        {"label": "Largest fall from a high", "value": round(-peak / 1000, 1), "unit": "k€", "sub": "of the total, marked daily", "tone": "neutral", "spark": []},
    ]

    fam_rows = []
    for (key, fam), g in pd.DataFrame(live).groupby(["sheet", "family"], sort=False) if live else []:
        cl = g[g["closed"]]
        fam_rows.append([names[key], fam, int(len(g)), int(len(cl)), int((cl["eur"] > 0).sum()),
                         _res(float(g["result"].mean()), g["unit"].iloc[0]), round(float(g["eur"].sum()))])
    trade_rows = [[t["entry"], t["label"], t["title"], t["entry_level"] or "", t["days"], _res(t["result"], t["unit"]),
                   round(t["eur"]), "closed" if t["closed"] else ("open" if t["unit"] != "no trade" else "")]
                  for t in sorted(trades, key=lambda t: (t["entry"], t["sheet"]), reverse=True)]

    best = max(fam_rows, key=lambda x: x[-1]) if fam_rows else None
    worst = min(fam_rows, key=lambda x: x[-1]) if fam_rows else None
    sections = [
        {"title": "How the record is kept",
         "paragraphs": [
             "Every weekday each research sheet ranks its trade ideas. Here we take the idea ranked first on the Volatility, "
             "Dispersion and Basket sheets, read it after the close and enter it at the close of the next session. "
             "Each trade is held for one month (21 sessions), the horizon the ideas were tested on.",
             "The ideas are in different units (volatility points, correlation points, percent of a basket). To add them up, each "
             "trade is sized so that the worst case its sheet printed that day would cost €10,000. With one new trade a day per sheet, "
             "about 21 trades per sheet are open at any time.",
             "Closed trades count their final result. Open trades are marked daily: swaps on volatility or correlation by accrual "
             "(the result so far times the share of the month elapsed), baskets at the day's prices. Ideas that advise staying "
             "flat or waiting for an event count as zero.",
         ]},
        {"title": "Result by idea",
         "paragraphs": [p for p in (
             f"Best contributor: {best[1].lower()} on the {best[0]} sheet, {_k(best[-1])}." if best else "",
             f"Worst: {worst[1].lower()} on the {worst[0]} sheet, {_k(worst[-1])}." if worst and worst is not best else "",
             "Average result is in the idea's own unit, over all its trades, open ones at their current mark.") if p],
         "table": {"columns": ["Sheet", "Idea", "Trades", "Closed", "Closed won", "Average result", "P&L (€)"], "rows": fam_rows}},
        {"title": "Every trade",
         "paragraphs": ["Most recent first. Entry level is where the trade was struck; days counts the sessions since entry (21 = closed)."],
         "table": {"columns": ["Entered", "Sheet", "Idea", "Entry level", "Days", "Result", "P&L (€)", "Status"], "rows": trade_rows}},
    ]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[d.strftime("%Y-%m-%d") for d in total.index], y=(total / 1000).round(2).tolist(), name="Total",
                             line={"color": COLORS["total"], "width": 2}))
    for k, v in r["by_sheet"].items():
        fig.add_trace(go.Scatter(x=[d.strftime("%Y-%m-%d") for d in v.index], y=(v / 1000).round(2).tolist(), name=names[k],
                                 line={"color": COLORS[k], "width": 1.5}))
    fig.update_layout(title="P&L of the top ideas, marked daily (k€)", yaxis={"title": "k€", "zeroline": True}, hovermode="x unified",
                      legend={"orientation": "h", "y": -0.15})
    d = json.loads(pio.to_json(fig, validate=False))
    d["layout"].pop("template", None)

    return {
        "project": "morning_sheet", "slug": "track", "title": "Track record",
        "subtitle": "What following the sheets' top ideas would have earned",
        "as_of": r["as_of"], "generated_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "headline": headline, "tiles": tiles, "sections": sections, "ideas": [],
        "charts": [{"id": "track_pnl", "title": "P&L of the top ideas, marked daily (k€)", "figure": d}],
        "method": ("Outcomes use each project's own code and definitions: realized volatility of the front WTI future against the OVX, "
                   "realized correlation of the point-in-time top 50 against SPY (the COR1M method), vega-weighted single-name "
                   "and SPY volatility for the dispersion book, and basket_optimizer's covariance, optimizers and 10% vol-target overlay. "
                   "Prices from Yahoo, COR1M from CBOE. Rebuilt every weekday from the sheets' commit history."),
        "caveats": [
            "No transaction costs. A spread of about one volatility point on oil options or one to two points on a correlation swap "
            "would take roughly €250 to €1,300 off each trade at this size.",
            "Trades overlap: the same idea ranked first twenty days in a row is closer to one bet than to twenty. A few weeks of "
            "record says little about the ideas themselves.",
            "The oil trade is a variance swap struck at the OVX (an index on options of the USO fund). Options on the WTI future trade "
            "about 5% lower, so a trader selling those would have collected less.",
            "Correlation and dispersion swaps trade over the counter; the strike used is the published COR1M, not a dealer quote.",
            "The Basket sheet's names are today's top 50; the dispersion book uses the chains saved the day of entry.",
        ],
        "warnings": r["warnings"],
        "links": {"repo": "https://github.com/lonb3k/morning-sheet/tree/main/track", "streamlit": ""},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True, help="folder holding the vol_dashboard, dispersion and basket_optimizer checkouts")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    sheet = page(build(a.root.resolve()))
    a.out.write_text(json.dumps(sheet, separators=(",", ":"), allow_nan=False))
    print(sheet["headline"])
    for w in sheet["warnings"]:
        print("warning:", w)


if __name__ == "__main__":
    main()
