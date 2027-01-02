"""Годовая отчётность публичных компаний из Yahoo Finance (yfinance) → companies/data/<ticker>.json. v2 (02.01.2027: пауза и повтор, цена акции за 2026 год в price_year)"""
import json, os, sys, time
import yfinance as yf

TICKERS = sys.argv[1:] or """SALIK.AE EMPOWER.AE EMAAR.AE DEWA.AE PARKIN.AE TALABAT.AE ADNOCGAS.AD ALDAR.AD
EAND.AD DU.AE ADPORTS.AD AIRARABIA.AE EMIRATESNBD.AE FAB.AD ADNOCDIST.AD ADNOCDRILL.AD TAQA.AD
DEYAAR.AE SPINNEYS.AE ALPHADHABI.AD PUREHEALTH.AD BURJEEL.AD AMANAT.AE ADIB.AD DIB.AE GFH.AE AMLAK.AE
ADNOCLS.AD TECOM.AE DFM.AE""".split()

ROWS = {
    "revenue": ["Total Revenue", "Operating Revenue"],
    "gross_profit": ["Gross Profit"],  # 13.12: для ролика «Как зарабатывает компания» (из $100 выручки)
    "pretax_income": ["Pretax Income"],
    "net_income": ["Net Income Common Stockholders", "Net Income"],
    "operating_income": ["Operating Income"],
    "ebitda": ["EBITDA", "Normalized EBITDA"],
}
BS = {"total_debt": ["Total Debt"], "cash": ["Cash And Cash Equivalents"], "equity": ["Stockholders Equity", "Total Equity Gross Minority Interest"]}

def pick(df, names):
    out = {}
    if df is None or df.empty:
        return out
    for n in names:
        if n in df.index:
            for col, v in df.loc[n].items():
                if v == v:  # not NaN
                    out[str(col.year)] = float(v)
            if out:
                return out
    return out

def year_price(tk, year=2026):
    """Цена акции за календарный год: последнее закрытие прошлого года и последнее закрытие этого. Без дивидендов."""
    try:
        h = tk.history(start=f"{year - 1}-12-15", end=f"{year + 1}-01-01", auto_adjust=False)["Close"].dropna()
        a, b = h[h.index.year == year - 1], h[h.index.year == year]
        if len(a) and len(b) > 200:  # бумага торговалась весь год
            return {"year": year, "start": round(float(a.iloc[-1]), 4), "end": round(float(b.iloc[-1]), 4),
                    "start_date": str(a.index[-1].date()), "end_date": str(b.index[-1].date()),
                    "change": round(float(b.iloc[-1]) / float(a.iloc[-1]) - 1, 4)}
    except Exception as e:  # цена года не должна ломать загрузку отчётности
        print("  цена года не получена:", e, flush=True)
    return None


def load(t):
    tk = yf.Ticker(t)
    info = tk.info or {}
    return tk, info, tk.income_stmt, tk.balance_sheet


os.makedirs("companies/data", exist_ok=True)
for t in TICKERS:
    try:
        time.sleep(1.5)  # длинные очереди: не упираться в лимит Yahoo
        try:
            tk, info, inc, bal = load(t)
            if inc is None or inc.empty:
                raise RuntimeError("пустой отчёт")
        except Exception:
            time.sleep(20)
            tk, info, inc, bal = load(t)
        rec = {"ticker": t, "name": info.get("longName") or info.get("shortName"), "currency": info.get("financialCurrency") or info.get("currency"),
               "sector": info.get("sector"), "industry": info.get("industry"), "summary": (info.get("longBusinessSummary") or "")[:1500],
               "market_cap": info.get("marketCap"), "price": info.get("currentPrice") or info.get("regularMarketPrice"),
               "dividend_yield": info.get("dividendYield"), "employees": info.get("fullTimeEmployees"), "source": "Yahoo Finance"}
        for k, n in ROWS.items(): rec[k] = pick(inc, n)
        for k, n in BS.items(): rec[k] = pick(bal, n)
        rec["price_year"] = year_price(tk)
        ok = bool(rec["revenue"])
        print(("OK " if ok else "EMPTY ") + t, rec["name"], rec["currency"], sorted(rec["revenue"]), flush=True)
        with open(f"companies/data/{t}.json", "w") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
    except Exception as e:
        print("ERR", t, e, flush=True)
