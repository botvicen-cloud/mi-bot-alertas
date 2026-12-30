import os
import requests
import webbrowser
from datetime import datetime
import numpy as np
import pandas as pd
import yfinance as yf

from universe import ACCIONES_UNIVERSO, INDICES_Y_FUTUROS, SECTOR_MAP, SECTORES_ETFS

MIN_ADR_PCT = 3.2
MIN_VOLUMEN = 1_000_000
MIN_PRECIO = 10.0
MIN_SCORE_PULLBACK = 70
MIN_SCORE_GIRO = 55
RIESGO_USD_OPERACION = 100.0
OUTPUT_HTML = "panel_alertas.html"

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

def generar_html(candidatas: list[dict], spy_bullish: bool, spy_ret_3m: float, sector_info: dict) -> str:
    ahora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    estado_spy = "ALCISTA (SPY >= EMA21)" if spy_bullish else "PRECAUCION (SPY < EMA21)"
    color_spy = "#10b981" if spy_bullish else "#ef4444"

    sectores_ordenados = sorted(sector_info.items(), key=lambda x: x[1]["rs_diff"], reverse=True)
    badges = []
    for etf, info in sectores_ordenados:
        bg = "#064e3b" if (info["bullish"] and info["rs_diff"] > 0) else "#374151"
        txt = "#34d399" if (info["rs_diff"] > 0) else "#f87171"
        badges.append(
            f'<span style="background:{bg};color:{txt};padding:4px 10px;border-radius:6px;'
            f'font-size:12px;font-weight:bold;margin:3px;display:inline-block;">'
            f'{etf}: {info["rs_diff"]:+.1f}%</span>'
        )
    badges_sectores = "".join(badges)

    tarjetas = []
    if not candidatas:
        tarjetas.append(
            '<div style="background:#1f2937;padding:30px;border-radius:12px;text-align:center;color:#9ca3af;">'
            '<h2>No hay senales activas que cumplan todos los filtros ahora mismo</h2>'
            '<p>Escaner completado sobre todo el universo (RS maximos 6M + sector fuerte + pullback EMA 8/21).</p>'
            '</div>'
        )
    else:
        for idx, sig in enumerate(candidatas, start=1):
            tv_sym = sig["ticker"].replace("=F", "1!")
            b_rs = ' [RS MAX 6M]' if sig["rs_en_maximos"] else ""
            borde = "#10b981" if sig["strategy"] == "PULLBACK_EMA_8_21" else "#3b82f6"
            tv_url = (
                "https://tradingview.com_" + str(idx)
                + "&symbol=" + tv_sym + "&interval=D&theme=dark&style=1"
                + "&timezone=Europe%2FMadrid&withdateranges=1&hide_side_toolbar=0"
                + "&allow_symbol_change=1&studies=MAExp%40tv-basicstudies&locale=es"
            )

            card = (
                f'<div style="background:#1f2937;border-left:5px solid {borde};border-radius:10px;padding:20px;margin-bottom:25px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #374151;padding-bottom:10px;margin-bottom:15px;">'
                f'<div><b style="font-size:22px;color:#fff;">#{idx} {sig["ticker"]}</b> '
                f'<span style="color:#9ca3af;">({sig["sector_etf"]} {sig["sector_rs"]:+.1f}%){b_rs}</span>'
                f'<div style="color:#60a5fa;font-size:14px;">{sig["title"]}</div></div>'
                f'<div style="text-align:right;"><b style="font-size:20px;color:#34d399;">Score: {sig["score"]}/100</b>'
                f'<div style="color:#d1d5db;">Precio: <b>${sig["price"]:.2f}</b></div></div></div>'
                f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:15px;font-size:14px;">'
                f'<div style="background:#111827;padding:10px;border-radius:6px;"><div style="color:#9ca3af;font-size:12px;">Stop Loss</div><b style="color:#f87171;font-size:16px;">${sig["stop"]:.2f}</b></div>'
                f'<div style="background:#111827;padding:10px;border-radius:6px;"><div style="color:#9ca3af;font-size:12px;">Objetivo 1 (2R)</div><b style="color:#34d399;font-size:16px;">${sig["tp1"]:.2f}</b></div>'
                f'<div style="background:#111827;padding:10px;border-radius:6px;"><div style="color:#9ca3af;font-size:12px;">Objetivo 2 (3R)</div><b style="color:#6ee7b7;font-size:16px;">${sig["tp2"]:.2f}</b></div>'
                f'<div style="background:#111827;padding:10px;border-radius:6px;"><div style="color:#9ca3af;font-size:12px;">Tamano (${RIESGO_USD_OPERACION:.0f})</div><b style="color:#fbbf24;font-size:16px;">{sig["shares"]} acc.</b></div>'
                f'<div style="background:#111827;padding:10px;border-radius:6px;"><div style="color:#9ca3af;font-size:12px;">Metricas</div>ADR: <b>{sig["adr_pct"]:.1f}%</b> | RSI: <b>{sig["rsi"]:.0f}</b></div>'
                f'<div style="background:#111827;padding:10px;border-radius:6px;"><div style="color:#9ca3af;font-size:12px;">EMAs 8/21/39</div>{sig["e8"]:.2f} / {sig["e21"]:.2f} / {sig["e39"]:.2f}</div></div>'
                f'<div style="height:420px;width:100%;border-radius:8px;overflow:hidden;border:1px solid #374151;">'
                f'<iframe src="{tv_url}" style="width:100%;height:100%;border:none;"></iframe></div></div>'
            )
            tarjetas.append(card)
    tarjetas_html = "".join(tarjetas)
    return (
        '<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">'
        '<title>Panel de Alertas - Escaner</title></head>'
        '<body style="background:#111827;color:#f3f4f6;font-family:Segoe UI,Arial,sans-serif;margin:0;padding:20px;">'
        '<div style="max-width:1100px;margin:0 auto;">'
        '<div style="display:flex;justify-content:space-between;align-items:center;background:#1f2937;padding:20px;border-radius:12px;margin-bottom:20px;">'
        f'<div><h1 style="margin:0;font-size:22px;">Escaner de Lideres RS y Pullbacks</h1>'
        f'<p style="margin:5px 0 0 0;color:#9ca3af;">Actualizado: {ahora} | Total alertas: <b>{len(candidatas)}</b></p></div>'
        f'<div><span style="background:{color_spy};color:#000;padding:6px 12px;border-radius:6px;font-weight:bold;">{estado_spy} ({spy_ret_3m:+.1f}% 3m)</span></div></div>'
        '<div style="background:#1f2937;padding:15px;border-radius:12px;margin-bottom:25px;">'
        '<div style="font-size:12px;color:#9ca3af;margin-bottom:8px;font-weight:bold;">FUERZA RELATIVA SECTORIAL VS SPY (3 MESES):</div>'
        f'{badges_sectores}</div>{tarjetas_html}</div></body></html>'
    )

def main() -> None:
        # Descargar últimos archivos actualizados desde GitHub a esta carpeta local
    archivos_github = [
        "historial_alertas.csv",
        "auditoria_real.csv",
        "auditoria_real.xlsx",
        "resultados_backtest.csv",
        "resultados_backtest.xlsx",
    ]
    base_raw = "https://raw." + "githubusercontent.com" + "/botvicen-cloud/mi-bot-alertas/main/"
    for archivo in archivos_github:
        try:
            r = requests.get(base_raw + archivo, timeout=10)
            if r.status_code == 200:
                with open(archivo, "wb") as f:
                    f.write(r.content)
        except Exception:
            pass

    universo_escaneo = list(dict.fromkeys(INDICES_Y_FUTUROS + ACCIONES_UNIVERSO))
    universo_descarga = list(dict.fromkeys(universo_escaneo + SECTORES_ETFS))
    print(f"Escaneando {len(universo_escaneo)} activos en tiempo real...")

    raw = yf.download(
        universo_descarga,
        period="1y",
        interval="1d",
        group_by="ticker",
        auto_adjust=True,
        progress=False,
        threads=True,
    )

    spy_df = raw["SPY"].dropna(subset=["Close"])
    spy_close = spy_df["Close"]
    spy_ret_3m = (float(spy_close.iloc[-1]) / float(spy_close.iloc[-63]) - 1.0) * 100.0
    spy_ema21 = float(spy_close.ewm(span=21, adjust=False).mean().iloc[-1])
    spy_bullish = float(spy_close.iloc[-1]) >= spy_ema21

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

    candidatas = []
    for ticker in universo_escaneo:
        try:
            if ticker not in raw.columns.get_level_values(0):
                continue
            df_t = raw[ticker].copy()
            is_index = ticker in INDICES_Y_FUTUROS
            signals = evaluate_ticker(ticker, df_t, spy_close, spy_ret_3m, spy_bullish, is_index, sector_info)
            candidatas.extend(signals)
        except Exception:
            pass

    candidatas.sort(key=lambda x: x["score"], reverse=True)
    html_content = generar_html(candidatas, spy_bullish, spy_ret_3m, sector_info)

    ruta_absoluta = os.path.abspath(OUTPUT_HTML)
    with open(ruta_absoluta, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"Listo. Se encontraron {len(candidatas)} alertas. Abriendo panel...")
    webbrowser.open(f"file:///{ruta_absoluta}")

if __name__ == "__main__":
    main()
