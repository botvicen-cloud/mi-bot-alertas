import csv
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests
import yfinance as yf

from universe import ACCIONES_UNIVERSO, INDICES_Y_FUTUROS, SECTOR_MAP, SECTORES_ETFS

MIN_ADR_PCT = 3.2
MIN_VOLUMEN = 1_000_000
MIN_PRECIO = 10.0
MIN_SCORE_PULLBACK = 70
MIN_SCORE_GIRO = 55
COOLDOWN_HORAS = 240
RIESGO_USD_OPERACION = 100.0

STATE_FILE = "estado.json"
HISTORY_FILE = "historial_alertas.csv"

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_state(state: dict) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def can_alert(state: dict, key: str) -> bool:
    last_ts = state.get(key)
    if not last_ts:
        return True
    last_dt = datetime.fromisoformat(last_ts)
    return datetime.now(timezone.utc) - last_dt > timedelta(hours=COOLDOWN_HORAS)


def append_history(sig: dict, rank: int) -> None:
    file_exists = os.path.exists(HISTORY_FILE)
    headers = [
        "fecha_utc", "rank", "score", "ticker", "estrategia", "rs_en_maximos",
        "precio_entrada", "stop_loss", "tp1_2r", "tp2_3r", "acciones_sugeridas",
        "adr_pct", "atr", "ret_3m_pct", "rs_vs_spy_pct", "rsi_14"
    ]
    with open(HISTORY_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(headers)
        writer.writerow([
            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            rank,
            sig["score"],
            sig["ticker"],
            sig["strategy"],
            sig["rs_en_maximos"],
            round(sig["price"], 2),
            round(sig["stop"], 2),
            round(sig["tp1"], 2),
            round(sig["tp2"], 2),
            sig["shares"],
            round(sig["adr_pct"], 2),
            round(sig["atr"], 2),
            round(sig["ret_3m"], 2),
            round(sig["rs_diff"], 2),
            round(sig["rsi"], 1),
        ])


def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(100.0).where(avg_loss.notna())


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    close_prev = df["Close"].shift(1)
    tr = pd.concat(
        [high - low, (high - close_prev).abs(), (low - close_prev).abs()],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def compute_adr_pct(df: pd.DataFrame, period: int = 20) -> float:
    daily_range_pct = ((df["High"] - df["Low"]) / df["Low"]) * 100.0
    return float(daily_range_pct.tail(period).mean())


def send_telegram(message: str) -> None:
    if not TELEGRAM_TOKEN or not CHAT_ID:
        raise RuntimeError("Faltan TELEGRAM_TOKEN o CHAT_ID")
    match = re.search(r"\d{8,12}:[A-Za-z0-9_-]{30,50}", TELEGRAM_TOKEN)
    if not match:
        raise ValueError("El secreto TELEGRAM_TOKEN no contiene un token válido")
    token_limpio = match.group(0)
    chat_limpio = str(CHAT_ID).strip()
    url = "https://api." + "telegram.org" + "/bot" + token_limpio + "/sendMessage"
    resp = requests.post(
        url,
        data={
            "chat_id": chat_limpio,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=20,
    )
    resp.raise_for_status()


def evaluate_ticker(
    ticker: str,
    df: pd.DataFrame,
    spy_close: pd.Series,
    spy_ret_3m: float,
    spy_bullish: bool,
    is_index: bool,
    sector_info: dict,
) -> list[dict]:
    df = df.dropna(subset=["Open", "High", "Low", "Close", "Volume"]).copy()
    if len(df) < 205:
        return []

    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    open_ = df["Open"]
    vol = df["Volume"]

    price = float(close.iloc[-1])
    prev_close = float(close.iloc[-2])
    prev_high = float(high.iloc[-2])
    curr_low = float(low.iloc[-1])
    prev_low = float(low.iloc[-2])
    curr_high = float(high.iloc[-1])
    curr_open = float(open_.iloc[-1])

    avg_vol_20 = float(vol.tail(20).mean())
    curr_vol = float(vol.iloc[-1])
    prev_vol = float(vol.iloc[-2])
    adr_pct = compute_adr_pct(df, 20)

    if not is_index:
        if price < MIN_PRECIO or avg_vol_20 < MIN_VOLUMEN or adr_pct < MIN_ADR_PCT:
            return []

    ema8 = close.ewm(span=8, adjust=False).mean()
    ema21 = close.ewm(span=21, adjust=False).mean()
    ema39 = close.ewm(span=39, adjust=False).mean()
    sma200 = close.rolling(200).mean()

    e8 = float(ema8.iloc[-1])
    e21 = float(ema21.iloc[-1])
    e39 = float(ema39.iloc[-1])
    s200 = float(sma200.iloc[-1])
    s200_prev = float(sma200.iloc[-10])

    atr = float(compute_atr(df, 14).iloc[-1])
    rsi_series = compute_rsi(close, 14)
    rsi = float(rsi_series.iloc[-1])
    rsi_min_3d = float(rsi_series.tail(3).min())

    ret_1m = (price / float(close.iloc[-21]) - 1.0) * 100.0
    ret_3m = (price / float(close.iloc[-63]) - 1.0) * 100.0
    rs_diff = ret_3m - spy_ret_3m

    aligned = pd.concat([close, spy_close], axis=1, join="inner").dropna()
    if len(aligned) >= 126:
        rs_line = aligned.iloc[:, 0] / aligned.iloc[:, 1]
        rs_curr = float(rs_line.iloc[-1])
        rs_peak_10d = float(rs_line.tail(10).max())
        rs_max_126d = float(rs_line.tail(126).max())
        rs_en_maximos = (rs_peak_10d >= rs_max_126d * 0.995) and (rs_curr >= rs_peak_10d * 0.97)
        rs_pct_from_high = ((rs_curr / rs_max_126d) - 1.0) * 100.0
    else:
        rs_en_maximos = False
        rs_pct_from_high = -10.0

    sector_etf = SECTOR_MAP.get(ticker, "SPY")
    sec_data = sector_info.get(sector_etf, {"bullish": True, "rs_diff": 0.0})
    sector_fuerte = True if is_index else (sec_data["bullish"] and sec_data["rs_diff"] > 0)

    candle_range = max(curr_high - curr_low, 1e-6)
    close_pos = (price - curr_low) / candle_range
    signals = []

    regimen_ok = True if is_index else spy_bullish
    tendencia_alcista = (e8 > e21 > e39) and (price > s200) and (s200 >= s200_prev)
    fuerza_relativa_ok = True if is_index else (rs_diff > 0 and rs_en_maximos and sector_fuerte)
    toca_cinta = (min(curr_low, prev_low) <= e8 * 1.005) and (price >= e21 * 0.995)
    no_sobreextendido = ((price - e21) / max(atr, 1e-6)) <= 2.2
    volumen_seco = (curr_vol < avg_vol_20 * 1.15) or (prev_vol < avg_vol_20 * 0.85)
    rechazo_alcista = (close_pos >= 0.55) and (price >= curr_open or price > prev_close)

    if regimen_ok and tendencia_alcista and fuerza_relativa_ok and toca_cinta and no_sobreextendido and volumen_seco and rechazo_alcista:
        pts_crecimiento = min(max(ret_3m, 0.0) * 0.6 + max(ret_1m, 0.0) * 0.7, 30.0)
        pts_rs_high = max(0.0, 35.0 + (rs_pct_from_high * 5.0))
        vol_ratio = min(curr_vol, prev_vol) / max(avg_vol_20, 1.0)
        pts_volumen = max(0.0, min((1.1 - vol_ratio) * 35.0, 20.0))
        pts_adr = min(max(adr_pct - 2.5, 0.0) * 3.0, 15.0)
        quality_score = int(round(min(pts_crecimiento + pts_rs_high + pts_volumen + pts_adr, 100)))

        if quality_score >= MIN_SCORE_PULLBACK:
            stop_loss = min(curr_low, prev_low, e21) - (0.35 * atr)
            risk = max(price - stop_loss, 0.5 * atr)
            shares = max(1, int(RIESGO_USD_OPERACION // risk))
            signals.append({
                "strategy": "PULLBACK_EMA_8_21",
                "title": "📈 PULLBACK LÍDER RS (EMA 8/21)",
                "ticker": ticker,
                "sector_etf": sector_etf,
                "sector_rs": sec_data["rs_diff"],
                "score": quality_score,
                "rs_en_maximos": rs_en_maximos,
                "ret_3m": ret_3m,
                "price": price,
                "adr_pct": adr_pct,
                "atr": atr,
                "rsi": rsi,
                "rs_diff": rs_diff,
                "e8": e8,
                "e21": e21,
                "e39": e39,
                "stop": stop_loss,
                "tp1": price + (2.0 * risk),
                "tp2": price + (3.0 * risk),
                "shares": shares,
            })

    sobreventa_previa = rsi_min_3d < 34.0
    cerca_soporte = (min(curr_low, prev_low) <= float(low.tail(60).min()) * 1.02) or (abs(price - s200) <= 1.2 * atr)
    vela_giro = (price > curr_open) and (price > prev_high or price > e8) and (close_pos >= 0.60)
    volumen_giro = curr_vol > prev_vol

    if sobreventa_previa and cerca_soporte and vela_giro and volumen_giro:
        pts_sobreventa = min(max(36.0 - rsi_min_3d, 0.0) * 3.5, 35.0)
        vol_exp = curr_vol / max(avg_vol_20, 1.0)
        pts_vol_giro = min(max(vol_exp - 0.8, 0.0) * 25.0, 30.0)
        pts_tend_fondo = 20.0 if price >= s200 * 0.98 else 5.0
        pts_adr = min(max(adr_pct - 2.5, 0.0) * 3.0, 15.0)
        quality_score = int(round(min(pts_sobreventa + pts_vol_giro + pts_tend_fondo + pts_adr, 100)))   
        if quality_score >= MIN_SCORE_GIRO:
            stop_loss = min(curr_low, prev_low) - (0.4 * atr)
            risk = max(price - stop_loss, 0.5 * atr)
            shares = max(1, int(RIESGO_USD_OPERACION // risk))
            signals.append({
                "strategy": "GIRO_SOPORTE",
                "title": "🔄 GIRO EN SOPORTE / SOBREVENTA",
                "ticker": ticker,
                "sector_etf": sector_etf,
                "sector_rs": sec_data["rs_diff"],
                "score": quality_score,
                "rs_en_maximos": rs_en_maximos,
                "ret_3m": ret_3m,
                "price": price,
                "adr_pct": adr_pct,
                "atr": atr,
                "rsi": rsi,
                "rs_diff": rs_diff,
                "e8": e8,
                "e21": e21,
                "e39": e39,
                "stop": stop_loss,
                "tp1": price + (2.0 * risk),
                "tp2": price + (3.0 * risk),
                "shares": shares,
            })
    return signals

        
def main() -> None:
    universo_escaneo = list(dict.fromkeys(INDICES_Y_FUTUROS + ACCIONES_UNIVERSO))
    universo_descarga = list(dict.fromkeys(universo_escaneo + SECTORES_ETFS))
    print(f"Iniciando escáner sobre {len(universo_escaneo)} activos...")

    raw = yf.download(
        universo_descarga,
        period="1y",
        interval="1d",
        group_by="ticker",
        auto_adjust=True,
        progress=False,
        threads=False,
    )

    if raw is None or raw.empty:
        print("Error: No se pudieron descargar datos de mercado.")
        sys.exit(1)

    try:
        spy_df = raw["SPY"].dropna(subset=["Close"])
        spy_close = spy_df["Close"]
        spy_ret_3m = (float(spy_close.iloc[-1]) / float(spy_close.iloc[-63]) - 1.0) * 100.0
        spy_ema21 = float(spy_close.ewm(span=21, adjust=False).mean().iloc[-1])
        spy_bullish = float(spy_close.iloc[-1]) >= spy_ema21
    except Exception:
        spy_close = pd.Series(dtype=float)
        spy_ret_3m = 0.0
        spy_bullish = True

    sector_info = {}
    for etf in SECTORES_ETFS:
        try:
            s_df = raw[etf].dropna(subset=["Close"])
            s_close = s_df["Close"]
            s_ret_3m = (float(s_close.iloc[-1]) / float(s_close.iloc[-63]) - 1.0) * 100.0
            s_ema21 = float(s_close.ewm(span=21, adjust=False).mean().iloc[-1])
            sector_info[etf] = {
                "bullish": float(s_close.iloc[-1]) >= s_ema21,
                "rs_diff": s_ret_3m - spy_ret_3m,
            }
        except Exception:
            sector_info[etf] = {"bullish": True, "rs_diff": 0.0}

    print(f"Régimen de mercado SPY >= EMA21: {spy_bullish} (Retorno 3m SPY: {spy_ret_3m:+.1f}%)")

    state = load_state()
    candidatas = []
    activos_filtrados_adr = 0

    for ticker in universo_escaneo:
        try:
            if ticker not in raw.columns.get_level_values(0):
                continue
            df_t = raw[ticker].copy()
            is_index = ticker in INDICES_Y_FUTUROS

            if not is_index and len(df_t.dropna()) >= 25:
                if compute_adr_pct(df_t.dropna(), 20) >= MIN_ADR_PCT and float(df_t["Volume"].tail(20).mean()) >= MIN_VOLUMEN:
                    activos_filtrados_adr += 1

            signals = evaluate_ticker(ticker, df_t, spy_close, spy_ret_3m, spy_bullish, is_index, sector_info)
            for sig in signals:
                state_key = f"{sig['ticker']}_{sig['strategy']}"
                if not can_alert(state, state_key):
                    print(f"[OMITIDA POR COOLDOWN] {state_key}")
                    continue
                sig["state_key"] = state_key
                candidatas.append(sig)

        except Exception as e:
            print(f"Error analizando {ticker}: {e}")

    candidatas.sort(key=lambda x: x["score"], reverse=True)

    alertas_enviadas = 0
    total_candidatas = len(candidatas)

    for rank, sig in enumerate(candidatas, start=1):
        try:
            badge_rs = " 🏆 <b>RS MÁX 6M</b>" if sig["rs_en_maximos"] else ""
            tv_ticker = sig["ticker"].replace("=F", "1!")
            tv_url = f"https://tradingview.com{tv_ticker}"
            msg = (
                f"#{rank}/{total_candidatas} | Calidad: <b>{sig['score']}/100</b>{badge_rs}\n"
                f"{sig['title']}\n"
                f"Activo: <b>{sig['ticker']}</b> ({sig['sector_etf']} {sig['sector_rs']:+.1f}%) | Precio: <b>${sig['price']:.2f}</b>\n"
                f"Crecimiento 3m: <b>{sig['ret_3m']:+.1f}%</b> | RS vs SPY: {sig['rs_diff']:+.1f}%\n"
                f"ADR (20d): <b>{sig['adr_pct']:.2f}%</b> | ATR: ${sig['atr']:.2f} | RSI: {sig['rsi']:.1f}\n"
                f"EMAs (8/21/39): {sig['e8']:.2f} / {sig['e21']:.2f} / {sig['e39']:.2f}\n"
                f"--------------------\n"
                f"🛑 Stop Loss: <b>${sig['stop']:.2f}</b>\n"
                f"🎯 Objetivo 1 (2R): <b>${sig['tp1']:.2f}</b>\n"
                f"🚀 Objetivo 2 (3R): <b>${sig['tp2']:.2f}</b>\n"
                f"⚖️ Tamaño sugerido (riesgo ${RIESGO_USD_OPERACION:.0f}): <b>{sig['shares']} acc/ctr</b>\n"
                f"📊 <a href=\"{tv_url}\">Abrir gráfico en TradingView</a>"
            )
            send_telegram(msg)
            append_history(sig, rank)
            state[sig["state_key"]] = datetime.now(timezone.utc).isoformat()
            alertas_enviadas += 1
            print(f"[ALERTA #{rank} ENVIADA] {sig['state_key']} (Score: {sig['score']}/100)")
        except Exception as e:
            print(f"Error enviando alerta {sig['state_key']}: {e}")

    save_state(state)
    print(f"Escaneo finalizado. Acciones con ADR >= {MIN_ADR_PCT}%: {activos_filtrados_adr}. Alertas enviadas: {alertas_enviadas}")


if __name__ == "__main__":
    main()
