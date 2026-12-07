import os
import re
import pandas as pd
import requests
import yfinance as yf

HISTORY_FILE = "historial_alertas.csv"
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")


def send_telegram(message: str) -> None:
    if not TELEGRAM_TOKEN or not CHAT_ID:
        return
    match = re.search(r"\d{8,12}:[A-Za-z0-9_-]{30,50}", TELEGRAM_TOKEN)
    if not match:
        return
    url = "https://api." + "telegram.org" + "/bot" + match.group(0) + "/sendMessage"
    try:
        requests.post(
            url,
            data={"chat_id": str(CHAT_ID).strip(), "text": message, "parse_mode": "HTML"},
            timeout=20,
        )
    except Exception as e:
        print(f"Aviso enviando Telegram: {e}")


def main() -> None:
    if not os.path.exists(HISTORY_FILE):
        msg = "ℹ️ Aún no existe <b>historial_alertas.csv</b> (no se han registrado alertas nuevas todavía)."
        print(msg.replace("<b>", "").replace("</b>", ""))
        send_telegram(msg)
        return

    df = pd.read_csv(HISTORY_FILE)
    if df.empty:
        print("El historial está vacío.")
        return

    tickers = df["ticker"].unique().tolist()
    print(f"Auditando {len(df)} alertas reales sobre {len(tickers)} activos...")

    raw = yf.download(tickers, period="1mo", interval="1d", group_by="ticker", auto_adjust=True, progress=False, threads=False)
    resultados = []

    for _, row in df.iterrows():
        t = row["ticker"]
        fecha_alerta = pd.to_datetime(row["fecha_utc"]).tz_localize(None).normalize()
        entry = float(row["precio_entrada"])
        stop = float(row["stop_loss"])
        tp1 = float(row["tp1_2r"])
        tp2 = float(row["tp2_3r"])
        risk = max(entry - stop, 0.01)

        try:
            hist = raw[t].dropna(subset=["High", "Low", "Close"]) if len(tickers) > 1 else raw.dropna(subset=["High", "Low", "Close"])
            hist.index = pd.to_datetime(hist.index).tz_localize(None).normalize()
            posteriores = hist[hist.index > fecha_alerta]

            if posteriores.empty:
                curr = float(hist["Close"].iloc[-1])
                r_actual = round((curr - entry) / risk, 2)
                resultados.append({"ticker": t, "fecha": str(fecha_alerta.date()), "estado": "ABIERTA", "r_neto": r_actual})
                continue

            hit_tp1 = False
            cerrada = False
            for _, vela in posteriores.iterrows():
                if vela["Low"] <= stop:
                    estado = "TP1 + BE" if hit_tp1 else "STOP LOSS"
                    r_neto = 1.0 if hit_tp1 else -1.0
                    resultados.append({"ticker": t, "fecha": str(fecha_alerta.date()), "estado": estado, "r_neto": r_neto})
                    cerrada = True
                    break
                if not hit_tp1 and vela["High"] >= tp1:
                    hit_tp1 = True
                if vela["High"] >= tp2:
                    resultados.append({"ticker": t, "fecha": str(fecha_alerta.date()), "estado": "TP2 (3R)", "r_neto": 2.5})
                    cerrada = True
                    break

            if not cerrada:
                curr = float(posteriores["Close"].iloc[-1])
                rem_r = (curr - entry) / risk
                r_neto = round((1.0 + 0.5 * rem_r) if hit_tp1 else rem_r, 2)
                estado = "ABIERTA (TP1 ok)" if hit_tp1 else "ABIERTA"
                resultados.append({"ticker": t, "fecha": str(fecha_alerta.date()), "estado": estado, "r_neto": r_neto})

        except Exception as e:
            print(f"Error auditando {t}: {e}")

    res_df = pd.DataFrame(resultados)
    res_df.to_csv("auditoria_real.csv", index=False, sep=";", decimal=",")

    res_df.to_excel("auditoria_real.xlsx", index=False)

    lineas = [f"🔍 <b>AUDITORÍA DE ALERTAS REALES ({len(res_df)})</b>\n--------------------"]
    for _, r in res_df.iterrows():
        lineas.append(f"• <b>{r['ticker']}</b> ({r['fecha']}): {r['estado']} -> <b>{r['r_neto']:+.2f}R</b>")

    total_r = res_df["r_neto"].sum()
    lineas.append(f"--------------------\nBalance acumulado: <b>{total_r:+.2f}R</b>")
    reporte = "\n".join(lineas)
    print(reporte.replace("<b>", "").replace("</b>", ""))
    send_telegram(reporte)


if __name__ == "__main__":
    main()
