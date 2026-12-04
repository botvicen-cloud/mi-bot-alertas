
import os
import re
import numpy as np
import pandas as pd
import requests
import yfinance as yf

from universe import ACCIONES_UNIVERSO, INDICES_Y_FUTUROS

PERIODO_BACKTEST = "3y"       # 3 años de historial
MIN_ADR_PCT = 3.2
MIN_VOLUMEN = 1_000_000
MIN_PRECIO = 10.0
MAX_DIAS_HOLD = 25            # Si en 25 sesiones no toca SL ni TP, se cierra a mercado
COOLDOWN_VELAS = 10           # Evita repetir entrada en el mismo activo en menos de 10 sesiones

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")


def send_telegram(message: str) -> None:
    if not TELEGRAM_TOKEN or not CHAT_ID:
        return
    match = re.search(r"\d{8,12}:[A-Za-z0-9_-]{30,50}", TELEGRAM_TOKEN)
    if not match:
        return
    url = "https://api." + "telegram.org" + "/bot" + match.group(0) + "/sendMessage"
    requests.post(
        url,
        data={"chat_id": str(CHAT_ID).strip(), "text": message, "parse_mode": "HTML"},
        timeout=20,
    )


def compute_indicators(df: pd.DataFrame, spy_close: pd.Series) -> pd.DataFrame:
    df = df.dropna(subset=["Open", "High", "Low", "Close", "Volume"]).copy()
    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    df["adr_pct"] = (((high - low) / low) * 100.0).rolling(20).mean()
    df["avg_vol"] = df["Volume"].rolling(20).mean()
    df["ema8"] = close.ewm(span=8, adjust=False).mean()
    df["ema21"] = close.ewm(span=21, adjust=False).mean()
    df["ema39"] = close.ewm(span=39, adjust=False).mean()
    df["sma200"] = close.rolling(200).mean()
    df["sma200_prev"] = df["sma200"].shift(10)

    tr = pd.concat(
        [high - low, (high - close.shift(1)).abs(), (low - close.shift(1)).abs()],
        axis=1,
    ).max(axis=1)
    df["atr"] = tr.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()

    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    df["rsi"] = (100 - (100 / (1 + rs))).fillna(100.0)
    df["rsi_min3"] = df["rsi"].rolling(3).min()

    df["ret_1m"] = (close / close.shift(21) - 1.0) * 100.0
    df["ret_3m"] = (close / close.shift(63) - 1.0) * 100.0
    spy_ret_3m = (spy_close / spy_close.shift(63) - 1.0) * 100.0
    df["rs_diff"] = df["ret_3m"] - spy_ret_3m.reindex(df.index)

    rs_line = close / spy_close.reindex(df.index)
    rs_peak_10d = rs_line.rolling(10).max()
    rs_max_90d = rs_line.rolling(90).max()
    df["rs_from_high"] = ((rs_peak_10d / rs_max_90d) - 1.0) * 100.0

    df["low_60"] = low.rolling(60).min()
    return df


def simulate_trade(df: pd.DataFrame, idx: int, entry: float, stop: float, tp1: float, tp2: float) -> dict:
    risk = entry - stop
    hit_tp1 = False
    for step in range(1, min(MAX_DIAS_HOLD + 1, len(df) - idx)):
        row = df.iloc[idx + step]
        # Si toca Stop Loss en la vela
        if row["Low"] <= stop:
            r_final = 1.0 if hit_tp1 else -1.0  # Si ya tocó TP1 (2R) y movimos SL a breakeven, salimos con +1R neto
            return {"resultado": "TP1_BE" if hit_tp1 else "STOP", "r_neto": r_final, "dias": step}
        if not hit_tp1 and row["High"] >= tp1:
            hit_tp1 = True
        if row["High"] >= tp2:
            # 50% cerrado en 2R + 50% cerrado en 3R = +2.5R promedio
            return {"resultado": "TP2", "r_neto": 2.5, "dias": step}

    # Cierre por tiempo tras MAX_DIAS_HOLD sesiones
    exit_price = float(df.iloc[min(idx + MAX_DIAS_HOLD, len(df) - 1)]["Close"])
    rem_r = (exit_price - entry) / risk
    r_final = (1.0 + 0.5 * rem_r) if hit_tp1 else rem_r
    return {"resultado": "TIEMPO", "r_neto": round(r_final, 2), "dias": MAX_DIAS_HOLD}


def main() -> None:
    universo = list(dict.fromkeys(INDICES_Y_FUTUROS + ACCIONES_UNIVERSO))
    print(f"Descargando {PERIODO_BACKTEST} de datos para {len(universo)} activos...")

    raw = yf.download(
        universo, period=PERIODO_BACKTEST, interval="1d",
        group_by="ticker", auto_adjust=True, progress=False, threads=False
    )
    spy_close = raw["SPY"]["Close"].dropna()
    trades = []

    for ticker in universo:
        if ticker not in raw.columns.get_level_values(0):
            continue
        df = compute_indicators(raw[ticker], spy_close)
        if len(df) < 220:
            continue

        is_index = ticker in INDICES_Y_FUTUROS
        last_trade_idx = -999

        for i in range(205, len(df) - 2):
            if i - last_trade_idx < COOLDOWN_VELAS:
                continue
            r = df.iloc[i]
            prev = df.iloc[i - 1]

            if not is_index:
                if r["Close"] < MIN_PRECIO or r["avg_vol"] < MIN_VOLUMEN or r["adr_pct"] < MIN_ADR_PCT:
                    continue
            rs_max = (r["rs_from_high"] >= -0.5) and (r["Close"] < r["High"])
            c_range = max(r["High"] - r["Low"], 1e-6)
            close_pos = (r["Close"] - r["Low"]) / c_range
            

            # ESTRATEGIA 1: PULLBACK EMA 8/21/39
            if (
                (r["ema8"] > r["ema21"] > r["ema39"]) and (r["Close"] > r["sma200"])
                and (r["sma200"] >= r["sma200_prev"]) and (is_index or r["rs_diff"] > 0)
                and (min(r["Low"], prev["Low"]) <= r["ema8"] * 1.005) and (r["Close"] >= r["ema39"] * 0.995)
                and ((r["Close"] - r["ema21"]) / max(r["atr"], 1e-6) <= 2.2)
                and (r["Volume"] < r["avg_vol"] * 1.15 or prev["Volume"] < r["avg_vol"] * 0.85)
                and (close_pos >= 0.55) and (r["Close"] >= r["Open"] or r["Close"] > prev["Close"])
            ):
                stop = min(r["Low"], prev["Low"], r["ema39"]) - 0.3 * r["atr"]
                risk = max(r["Close"] - stop, 0.5 * r["atr"])
                sim = simulate_trade(df, i, r["Close"], stop, r["Close"] + 2 * risk, r["Close"] + 3 * risk)
                trades.append({"ticker": ticker, "estrategia": "PULLBACK", "rs_max": rs_max, **sim})
                last_trade_idx = i
                continue

            # ESTRATEGIA 2: GIRO EN SOPORTE
            if (
                (r["rsi_min3"] < 34.0)
                and (min(r["Low"], prev["Low"]) <= r["low_60"] * 1.02 or abs(r["Close"] - r["sma200"]) <= 1.2 * r["atr"])
                and (r["Close"] > r["Open"]) and (r["Close"] > prev["High"] or r["Close"] > r["ema8"])
                and (close_pos >= 0.60) and (r["Volume"] > prev["Volume"])
            ):
                stop = min(r["Low"], prev["Low"]) - 0.4 * r["atr"]
                risk = max(r["Close"] - stop, 0.5 * r["atr"])
                sim = simulate_trade(df, i, r["Close"], stop, r["Close"] + 2 * risk, r["Close"] + 3 * risk)
                trades.append({"ticker": ticker, "estrategia": "GIRO_SOPORTE", "rs_max": rs_max, **sim})
                last_trade_idx = i
    res = pd.DataFrame(trades)
    if res.empty:
        print("No se encontraron operaciones.")
        return

    res.to_csv("resultados_backtest.csv", index=False)

    with pd.ExcelWriter("resultados_backtest.xlsx", engine="openpyxl") as writer:
        res.to_excel(writer, sheet_name="Operaciones", index=False)
        res.groupby(["estrategia", "rs_max"])["r_neto"].agg(["count", "mean", "sum"]).to_excel(writer, sheet_name="Resumen")

    def stats(sub: pd.DataFrame, nombre: str) -> str:
        if sub.empty:
            return f"<b>{nombre}</b>: 0 trades\n"
        win_rate = (sub["r_neto"] > 0).mean() * 100
        avg_r = sub["r_neto"].mean()
        total_r = sub["r_neto"].sum()
        return (
            f"<b>{nombre}</b> ({len(sub)} trades)\n"
            f"  • Acierto (>0R): <b>{win_rate:.1f}%</b>\n"
            f"  • Esperanza: <b>{avg_r:+.2f}R</b>/trade | Total: <b>{total_r:+.1f}R</b>\n"
        )

    reporte = (
        f"📊 <b>BACKTEST HISTÓRICO ({PERIODO_BACKTEST})</b>\n"
        f"Gestión: 50% cierre en 2R (+BE) + 50% en 3R\n"
        f"--------------------\n"
        + stats(res, "1. GLOBAL (Todas)")
        + stats(res[res["estrategia"] == "PULLBACK"], "2. PULLBACK EMA 8/21/39")
        + stats(res[(res["estrategia"] == "PULLBACK") & (res["rs_max"])], "3. PULLBACK + 🏆 RS MÁXIMOS")
        + stats(res[res["estrategia"] == "GIRO_SOPORTE"], "4. GIRO EN SOPORTE")
    )
    print(reporte.replace("<b>", "").replace("</b>", ""))
    send_telegram(reporte)


if __name__ == "__main__":
    main()
