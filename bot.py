import os
import sys

import numpy as np
import pandas as pd
import requests
import yfinance as yf

TICKERS = ["SPY", "QQQ", "AAPL", "NVDA", "MSFT", "AMZN", "META"]
SMA_PERIOD = 200
RSI_PERIOD = 14
RSI_THRESHOLD = 35

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")


def download(ticker: str, period: str, interval: str) -> pd.DataFrame:
    """Descarga datos y aplana el MultiIndex de columnas de yfinance."""
    df = yf.download(
        ticker,
        period=period,
        interval=interval,
        auto_adjust=True,
        progress=False,
        threads=False,
    )
    if df is None or df.empty:
        raise ValueError(f"Sin datos ({interval}) para {ticker}")

    if isinstance(df.columns, pd.MultiIndex):
        if ticker in df.columns.get_level_values(-1):
            df = df.xs(ticker, axis=1, level=-1)
        else:
            df.columns = df.columns.get_level_values(0)

    df = df.loc[:, ~df.columns.duplicated()]
    return df.dropna(subset=["Close"])


def compute_rsi(close: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
    """RSI de Wilder."""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(100.0).where(avg_loss.notna())


def resample_4h(df_1h: pd.DataFrame) -> pd.DataFrame:
    """Reagrupa velas de 1h a 4h."""
    ohlc = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    ohlc = {k: v for k, v in ohlc.items() if k in df_1h.columns}
    out = df_1h.resample("4h").agg(ohlc)
    return out.dropna(subset=["Close"])


def send_telegram(message: str) -> None:
    if not TELEGRAM_TOKEN or not CHAT_ID:
        raise RuntimeError("Faltan TELEGRAM_TOKEN o CHAT_ID en las variables de entorno")
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    resp = requests.post(
        url,
        data={"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML"},
        timeout=20,
    )
    resp.raise_for_status()


def analyze(ticker: str) -> dict:
    daily = download(ticker, period="1y", interval="1d")
    if len(daily) < SMA_PERIOD:
        raise ValueError(f"Solo {len(daily)} sesiones diarias; se necesitan {SMA_PERIOD}")
    close_d = daily["Close"].astype(float)
    price = float(close_d.iloc[-1])
    sma200 = float(close_d.rolling(SMA_PERIOD).mean().iloc[-1])

    hourly = download(ticker, period="1mo", interval="1h")
    h4 = resample_4h(hourly)
    if len(h4) < RSI_PERIOD + 1:
        raise ValueError(f"Solo {len(h4)} velas de 4h; insuficientes para RSI")
    rsi = float(compute_rsi(h4["Close"].astype(float)).iloc[-1])
    if np.isnan(rsi):
        raise ValueError("RSI no calculable")

    above_sma = price > sma200
    oversold = rsi < RSI_THRESHOLD
    return {
        "ticker": ticker,
        "price": price,
        "sma200": sma200,
        "rsi": rsi,
        "above_sma": above_sma,
        "oversold": oversold,
        "signal": above_sma and oversold,
    }


def main() -> None:
    print(f"{'Ticker':<7}{'Precio':>10}{'SMA200':>10}{'RSI 4h':>8}  Estado")
    print("-" * 50)
    errors = 0

    for ticker in TICKERS:
        try:
            r = analyze(ticker)
            status = "SEÑAL" if r["signal"] else "-"
            print(
                f"{r['ticker']:<7}{r['price']:>10.2f}{r['sma200']:>10.2f}"
                f"{r['rsi']:>8.1f}  {status}"
            )
            if r["signal"]:
                msg = (
                    f"🚨 <b>Alerta {r['ticker']}</b>\n"
                    f"Precio: <b>${r['price']:.2f}</b>\n"
                    f"SMA 200: ${r['sma200']:.2f}\n"
                    f"RSI (4h): {r['rsi']:.1f}\n"
                    f"Tendencia alcista (sobre SMA 200) con RSI sobrevendido."
                )
                try:
                    send_telegram(msg)
                    print(f"  -> Alerta enviada para {ticker}")
                except Exception as e:
                    errors += 1
                    print(f"  -> Error enviando alerta de {ticker}: {e}")
        except Exception as e:
            errors += 1
            print(f"{ticker:<7} ERROR: {e}")

    print("-" * 50)
    print(f"Análisis finalizado. Errores: {errors}")
    sys.exit(0)


if __name__ == "__main__":
    main()
