import os
import webbrowser
from datetime import datetime
import pandas as pd
import yfinance as yf

from universe import ACCIONES_UNIVERSO, INDICES_Y_FUTUROS, SECTORES_ETFS
from bot import (
    MIN_ADR_PCT,
    MIN_VOLUMEN,
    RIESGO_USD_OPERACION,
    compute_adr_pct,
    evaluate_ticker,
)

OUTPUT_HTML = "panel_alertas.html"


def generar_html(candidatas: list[dict], spy_bullish: bool, spy_ret_3m: float, sector_info: dict) -> str:
    ahora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    estado_spy = "ALCISTA (SPY >= EMA21)" if spy_bullish else "PRECAUCIÓN (SPY < EMA21)"
    color_spy = "#10b981" if spy_bullish else "#ef4444"

    # Resumen de fuerza sectorial
    sectores_ordenados = sorted(sector_info.items(), key=lambda x: x[1]["rs_diff"], reverse=True)
    badges_sectores = ""
    for etf, info in sectores_ordenados:
        bg = "#064e3b" if (info["bullish"] and info["rs_diff"] > 0) else "#374151"
        txt = "#34d399" if (info["rs_diff"] > 0) else "#f87171"
        badges_sectores += (
            f'<span style="background:{bg}; color:{txt}; padding:4px 10px; border-radius:6px; '
            f'font-size:12px; font-weight:bold; margin:3px; display:inline-block;">'
            f'{etf}: {info["rs_diff"]:+.1f}%</span>'
        )

    # Tarjetas y gráficos de cada alerta
    tarjetas_html = ""
    if not candidatas:
        tarjetas_html = """
        <div style="background:#1f2937; padding:30px; border-radius:12px; text-align:center; color:#9ca3af;">
            <h2>No hay señales activas que cumplan todos los filtros en este momento</h2>
            <p>El escáner ha revisado todo el universo exigiendo RS en máximos de 6 meses, sector fuerte y pullback limpio a EMA 8/21.</p>
        </div>
        """
    else:
        for idx, sig in enumerate(candidatas, start=1):
            tv_symbol = sig["ticker"].replace("=F", "1!")
            badge_rs = '<span style="background:#f59e0b; color:#000; padding:2px 8px; border-radius:4px; font-size:12px; font-weight:bold; margin-left:8px;">🏆 RS MÁX 6M</span>' if sig["rs_en_maximos"] else ""
            color_borde = "#10b981" if sig["strategy"] == "PULLBACK_EMA_8_21" else "#3b82f6"

            tarjetas_html += f"""
            <div style="background:#1f2937; border-left:5px solid {color_borde}; border-radius:10px; padding:20px; margin-bottom:25px; box-shadow: 0 4px 6px rgba(0,0,0,0.3);">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; border-bottom:1px solid #374151; padding-bottom:12px; margin-bottom:15px;">
                    <div>
                        <span style="font-size:22px; font-weight:bold; color:#fff;">#{idx} {sig['ticker']}</span>
                        <span style="color:#9ca3af; font-size:14px; margin-left:8px;">({sig['sector_etf']} {sig['sector_rs']:+.1f}%)</span>
                        {badge_rs}
                        <div style="color:#60a5fa; font-size:14px; margin-top:4px;">{sig['title']}</div>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-size:20px; font-weight:bold; color:#34d399;">Score: {sig['score']}/100</div>
                        <div style="font-size:13px; color:#d1d5db;">Precio actual: <b>${sig['price']:.2f}</b></div>
                    </div>
                </div>

                <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap:10px; margin-bottom:15px; font-size:14px;">
                    <div style="background:#111827; padding:10px; border-radius:6px;">
                        <div style="color:#9ca3af; font-size:12px;">🛑 Stop Loss</div>
                        <div style="color:#f87171; font-weight:bold; font-size:16px;">${sig['stop']:.2f}</div>
                    </div>
                    <div style="background:#111827; padding:10px; border-radius:6px;">
                        <div style="color:#9ca3af; font-size:12px;">🎯 Objetivo 1 (2R)</div>
                        <div style="color:#34d399; font-weight:bold; font-size:16px;">${sig['tp1']:.2f}</div>
                    </div>
                    <div style="background:#111827; padding:10px; border-radius:6px;">
                        <div style="color:#9ca3af; font-size:12px;">🚀 Objetivo 2 (3R)</div>
                        <div style="color:#6ee7b7; font-weight:bold; font-size:16px;">${sig['tp2']:.2f}</div>
                    </div>
                    <div style="background:#111827; padding:10px; border-radius:6px;">
                        <div style="color:#9ca3af; font-size:12px;">⚖️ Posición (${RIESGO_USD_OPERACION:.0f} riesgo)</div>
                        <div style="color:#fbbf24; font-weight:bold; font-size:16px;">{sig['shares']} acc.</div>
                    </div>
                    <div style="background:#111827; padding:10px; border-radius:6px;">
                        <div style="color:#9ca3af; font-size:12px;">📊 Métricas</div>
                        <div style="color:#e5e7eb; font-size:13px;">ADR: <b>{sig['adr_pct']:.1f}%</b> | RSI: <b>{sig['rsi']:.0f}</b></div>
                    </div>
                    <div style="background:#111827; padding:10px; border-radius:6px;">
                        <div style="color:#9ca3af; font-size:12px;">📈 EMAs (8 / 21 / 39)</div>
                        <div style="color:#e5e7eb; font-size:13px;">{sig['e8']:.2f} / {sig['e21']:.2f} / {sig['e39']:.2f}</div>
                    </div>
                </div>

                <!-- Gráfico interactivo de TradingView -->
                <div style="height:420px; width:100%; border-radius:8px; overflow:hidden; border:1px solid #374151;">
                    <iframe
                        src="https://tradingview.com_{idx}&symbol={tv_symbol}&interval=D&hidesidetoolbar=0&symboledit=1&saveimage=0&toolbarbg=f1f3f6&studies=MASimple%40tv-basicstudies%1FMAExp%40tv-basicstudies&theme=dark&style=1&timezone=Europe%2FMadrid&withdateranges=1&showpopupbutton=1&locale=es"
                        style="width:100%; height:100%; border:none;">
                    </iframe>
                </div>
            </div>
            """

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Panel de Alertas - Escáner de Mercado</title>
</head>
<body style="background-color:#111827; color:#f3f4f6; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin:0; padding:20px;">
    <div style="max-width:1100px; margin:0 auto;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; margin-bottom:20px; background:#1f2937; padding:20px; border-radius:12px;">
            <div>
                <h1 style="margin:0; font-size:24px; color:#fff;">📡 Escáner de Líderes RS &amp; Pullbacks</h1>
                <p style="margin:5px 0 0 0; color:#9ca3af; font-size:14px;">Actualizado: {ahora} | Total alertas: <b>{len(candidatas)}</b></p>
            </div>
            <div style="text-align:right;">
                <span style="background:{color_spy}; color:#000; padding:6px 12px; border-radius:6px; font-weight:bold; font-size:13px;">
                    {estado_spy} ({spy_ret_3m:+.1f}% 3m)
                </span>
            </div>
        </div>

        <div style="background:#1f2937; padding:15px; border-radius:12px; margin-bottom:25px;">
            <div style="font-size:13px; color:#9ca3af; margin-bottom:8px; font-weight:bold;">FUERZA RELATIVA SECTORIAL VS SPY (3 MESES):</div>
            {badges_sectores}
        </div>

        {tarjetas_html}
    </div>
</body>
</html>
"""


def main() -> None:
    universo_escaneo = list(dict.fromkeys(INDICES_Y_FUTUROS + ACCIONES_UNIVERSO))
    universo_descarga = list(dict.fromkeys(universo_escaneo + SECTORES_ETFS))
    print(f"Escaneando {len(universo_escaneo)} activos en tiempo real... (tarda unos 15-20 segundos)")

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

    print(f"¡Listo! Se encontraron {len(candidatas)} alertas. Abriendo panel en tu navegador...")
    webbrowser.open(f"file:///{ruta_absoluta}")


if __name__ == "__main__":
    main()
