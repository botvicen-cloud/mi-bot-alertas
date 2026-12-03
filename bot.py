import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests
import yfinance as yf

# ==========================================
# CONFIGURACIÓN GENERAL Y UNIVERSO DE ACTIVOS
# ==========================================
INDICES_Y_FUTUROS = ["SPY", "QQQ", "IWM", "SMH", "ES=F", "NQ=F", "RTY=F"]

ACCIONES_UNIVERSO = [
    # Mega Caps y Tecnología
    "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "TSLA", "AVGO", "ORCL", "CRM",
    "ADBE", "AMD", "QCOM", "TXN", "AMAT", "LRCX", "KLAC", "MU", "MRVL", "ARM",
    "SMCI", "ANET", "PANW", "CRWD", "FTNT", "ZS", "NET", "DDOG", "SNOW", "MDB",
    "PLTR", "APP", "TTD", "UBER", "ABNB", "DASH", "SHOP", "XYZ", "COIN", "HOOD",
    "AFRM", "SOFI", "UPST", "NU", "MELI", "SE", "CPNG", "SPOT", "NFLX", "DIS",
    "ROKU", "RBLX", "U", "TTWO", "EA", "DELL", "HPE", "NTAP", "VRT",
    # Semiconductores y Hardware Alto Beta
    "ASML", "TSM", "ON", "MPWR", "ENTG", "ALAB", "ASTS", "RKLB", "LUNR", "IONQ",
    "RGTI", "QUBT", "SOUN", "AI", "PATH", "GTLB", "ESTC", "IOT", "S",
    # Salud, Biotech y MedTech
    "LLY", "NVO", "UNH", "ISRG", "VRTX", "REGN", "AMGN", "GILD", "MRNA", "BNTX",
    "CRSP", "NTLA", "BEAM", "VKTX", "ALT", "HIMS", "TMDX", "RXRX", "GH",
    "AXGN", "PODD", "DXCM", "ALGN", "INSP", "IRTC", "GMED", "CELH",
    # Consumo, Retail y Marca
    "COST", "WMT", "TGT", "HD", "LOW", "NKE", "LULU", "DECK", "ONON", "BIRK",
    "CROX", "ELF", "ULTA", "CMG", "CAVA", "SHAK", "WING", "DRI", "RCL", "CCL",
    "NCLH", "DAL", "UAL", "AAL", "BKNG", "EXPE", "MAR", "HLT", "CVNA", "CARG",
    # Industria, Defensa, Energía y Materiales
    "GE", "GEV", "CAT", "DE", "URI", "PWR", "ETN", "EMR", "PH", "TT",
    "CARR", "GNRC", "AXON", "TDG", "HEI", "LMT", "NOC", "RTX", "GD", "KTOS",
    "AVAV", "PL", "XOM", "CVX", "OXY", "DVN", "FANG", "EOG", "SLB", "HAL",
    "VLO", "MPC", "PSX", "CCJ", "UEC", "NXE", "SMR", "OKLO", "VST", "CEG",
    "NRG", "FSLR", "ENPH", "SEDG", "RUN", "FCX", "SCCO", "NEM", "GOLD", "AA",
    # Financiero y Otros Líderes
    "JPM", "BAC", "GS", "MS", "C", "WFC", "BLK", "BX", "KKR", "APO",
    "ARES", "V", "MA", "AXP", "PYPL", "IBKR", "SCHW", "MSTR", "MARA", "RIOT",
    "CLSK", "IREN", "CORZ", "WULF", "HUT", "GDYN", "EPAM", "GLOB", "DAVA", "KODK"
]

MIN_ADR_PCT = 3.2
MIN_VOLUMEN = 1_000_000
MIN_PRECIO = 10.0
COOLDOWN_HORAS = 48
STATE_FILE = "estado.json"

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")


# ==========================================
# GESTIÓN DE MEMORIA ANTI-SPAM
# ==========================================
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


# ==========================================
# CÁLCULO DE INDICADORES TÉCNICOS
# ==========================================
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
        data={"chat_id": chat_limpio, "text": message, "parse_mode": "HTML"},
        timeout=20,
    )
    resp.raise_for_status()


# ==========================================
# ANÁLISIS Y PUNTUACIÓN DE CALIDAD POR ACTIVO
# ==========================================
def evaluate_ticker(
    ticker: str,
    df: pd.DataFrame,
    spy_close: pd.Series,
    spy_ret_3m: float,
    is_index: bool,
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

    # Medias móviles 8 - 21 - 39 y SMA 200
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

    # Crecimiento previo (1 mes y 3 meses) + Fuerza Relativa
    ret_1m = (price / float(close.iloc[-21]) - 1.0) * 100.0
    ret_3m = (price / float(close.iloc[-63]) - 1.0) * 100.0
    rs_diff = ret_3m - spy_ret_3m

    # Línea de Fuerza Relativa (Activo / SPY) frente a su máximo de 60 sesiones
    aligned = pd.concat([close, spy_close], axis=1, join="inner").dropna()
    if len(aligned) >= 60:
        rs_line = aligned.iloc[:, 0] / aligned.iloc[:, 1]
        rs_curr = float(rs_line.iloc[-1])
        rs_max_60 = float(rs_line.tail(60).max())
        rs_pct_from_high = ((rs_curr / rs_max_60) - 1.0) * 100.0  # 0% = en máximos
    else:
        rs_pct_from_high = -5.0

    rs_en_maximos = rs_pct_from_high >= -2.0

    candle_range = max(curr_high - curr_low, 1e-6)
    close_pos = (price - curr_low) / candle_range

    signals = []

    # ---------------------------------------------------------
    # ESTRATEGIA 1: PULLBACK ORDENADO A CINTA EMA 8 - 21 - 39
    # ---------------------------------------------------------
    tendencia_alcista = (e8 > e21 > e39) and (price > s200) and (s200 >= s200_prev)
    fuerza_relativa_ok = True if is_index else (rs_diff > 0)
    toca_cinta = (min(curr_low, prev_low) <= e8 * 1.005) and (price >= e39 * 0.995)
    no_sobreextendido = ((price - e21) / max(atr, 1e-6)) <= 2.2
    volumen_seco = (curr_vol < avg_vol_20 * 1.15) or (prev_vol < avg_vol_20 * 0.85)
    rechazo_alcista = (close_pos >= 0.55) and (price >= curr_open or price > prev_close)

    if tendencia_alcista and fuerza_relativa_ok and toca_cinta and no_sobreextendido and volumen_seco and rechazo_alcista:
        # Cálculo de Score de Calidad (0 - 100)
        pts_crecimiento = min(max(ret_3m, 0.0) * 0.7 + max(ret_1m, 0.0) * 0.8, 35.0)
        pts_rs_high = max(0.0, 30.0 + (rs_pct_from_high * 4.0))  # 30 pts si está en máximos de RS
        vol_ratio = min(curr_vol, prev_vol) / max(avg_vol_20, 1.0)
        pts_volumen = max(0.0, min((1.1 - vol_ratio) * 35.0, 20.0))
        pts_adr = min(max(adr_pct - 2.5, 0.0) * 3.0, 15.0)
        quality_score = int(round(min(pts_crecimiento + pts_rs_high + pts_volumen + pts_adr, 100)))

        stop_loss = min(curr_low, prev_low, e39) - (0.3 * atr)
        risk = max(price - stop_loss, 0.5 * atr)
        signals.append({
            "strategy": "PULLBACK_EMA_8_21",
            "title": "📈 PULLBACK EN TENDENCIA (EMA 8/21/39)",
            "ticker": ticker,
            "score": quality_score,
            "rs_en_maximos": rs_en_maximos,
            "rs_pct_from_high": rs_pct_from_high,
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
        })

        # ---------------------------------------------------------
    # ESTRATEGIA 2: GIRO EN ZONA DE DEMANDA / SOBREVENTA EXTREMA
    # ---------------------------------------------------------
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

        stop_loss = min(curr_low, prev_low) - (0.4 * atr)
        risk = max(price - stop_loss, 0.5 * atr)
        signals.append({
            "strategy": "GIRO_SOPORTE",
            "title": "🔄 GIRO EN SOPORTE / SOBREVENTA",
            "ticker": ticker,
            "score": quality_score,
            "rs_en_maximos": rs_en_maximos,
            "rs_pct_from_high": rs_pct_from_high,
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
        })

    return signals


# ==========================================
# EJECUCIÓN PRINCIPAL CON RANKING DE CALIDAD
# ==========================================
def main() -> None:
    universo_total = list(dict.fromkeys(INDICES_Y_FUTUROS + ACCIONES_UNIVERSO))
    print(f"Iniciando escáner sobre {len(universo_total)} activos...")

    raw = yf.download(
        universo_total,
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
    except Exception:
        spy_close = pd.Series(dtype=float)
        spy_ret_3m = 0.0

    state = load_state()
    candidatas = []
    activos_filtrados_adr = 0

    for ticker in universo_total:
        try:
            if ticker not in raw.columns.get_level_values(0):
                continue
            df_t = raw[ticker].copy()
            is_index = ticker in INDICES_Y_FUTUROS

            if not is_index and len(df_t.dropna()) >= 25:
                if compute_adr_pct(df_t.dropna(), 20) >= MIN_ADR_PCT and float(df_t["Volume"].tail(20).mean()) >= MIN_VOLUMEN:
                    activos_filtrados_adr += 1

            signals = evaluate_ticker(ticker, df_t, spy_close, spy_ret_3m, is_index)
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
            badge_rs = " 🏆 <b>RS EN MÁXIMOS</b>" if sig["rs_en_maximos"] else ""
            msg = (
                f"#{rank}/{total_candidatas} | Calidad: <b>{sig['score']}/100</b>{badge_rs}\n"
                f"{sig['title']}\n"
                f"Activo: <b>{sig['ticker']}</b> | Precio: <b>${sig['price']:.2f}</b>\n"
                f"Crecimiento 3m: <b>{sig['ret_3m']:+.1f}%</b> | RS vs SPY: {sig['rs_diff']:+.1f}%\n"
                f"ADR (20d): <b>{sig['adr_pct']:.2f}%</b> | ATR: ${sig['atr']:.2f} | RSI: {sig['rsi']:.1f}\n"
                f"EMAs (8/21/39): {sig['e8']:.2f} / {sig['e21']:.2f} / {sig['e39']:.2f}\n"
                f"--------------------\n"
                f"🛑 Stop Loss: <b>${sig['stop']:.2f}</b>\n"
                f"🎯 Objetivo 1 (2R): <b>${sig['tp1']:.2f}</b>\n"
                f"🚀 Objetivo 2 (3R): <b>${sig['tp2']:.2f}</b>"
            )
            send_telegram(msg)
            state[sig["state_key"]] = datetime.now(timezone.utc).isoformat()
            alertas_enviadas += 1
            print(f"[ALERTA #{rank} ENVIADA] {sig['state_key']} (Score: {sig['score']}/100)")
        except Exception as e:
            print(f"Error enviando alerta {sig['state_key']}: {e}")

    save_state(state)
    print(f"Escaneo finalizado. Acciones con ADR >= {MIN_ADR_PCT}%: {activos_filtrados_adr}. Alertas enviadas: {alertas_enviadas}")


if __name__ == "__main__":
    main()
