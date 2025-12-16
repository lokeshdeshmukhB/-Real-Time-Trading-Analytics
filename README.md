# 📈 Real-Time Quantitative Trading Dashboard

> **Turn chaotic market data into clear, mathematical trading signals.**

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.68+-green.svg)
![Streamlit](https://img.shields.io/badge/Streamlit-1.0+-FF4B4B.svg)
![DuckDB](https://img.shields.io/badge/DuckDB-Latest-yellow.svg)

## 💡 Overview

This project is a high-performance, full-stack trading analytics system designed for **Pairs Trading**. It connects directly to Binance's WebSocket feed to ingest live cryptocurrency trade data, computes complex statistical metrics (Z-Score, Spread, Hedge Ratio) in real-time, and visualizes opportunities on an interactive dashboard.

Unlike simple price trackers, this system identifies **relative value** opportunities—spotting when two correlated assets (like BTC and ETH) temporarily diverge, providing a mathematical edge for mean-reversion strategies.

## ✨ Key Features

-   **⚡ Live Data Ingestion**: Real-time sub-millisecond connection to Binance Futures WebSockets.
-   **🧮 Advanced Analytics Engine**:
    -   **Z-Score**: Instantly identify statistical anomalies (signals > 2.0).
    -   **Hedge Ratio**: Dynamic OLS regression updates with every new bar.
    -   **Spread Analysis**: Visualizes the price relationship between assets.
    -   **ADF Test**: Checks for stationarity to ensure valid statistical properties.
-   **💾 High-Performance Storage**: Uses **DuckDB** for lightning-fast time-series queries and storage.
-   **📊 Reactive Dashboard**: Built with **Streamlit** and **Plotly** for interactive, auto-refreshing charts.
-   **🚨 Alert System**: User-defined rules (e.g., "Alert me if Z-Score > 2.5") with logging.

## 🛠️ Technology Stack

-   **Backend**: Python, FastAPI, Uvicorn, WebSockets
-   **Data Processing**: Pandas, NumPy, SciPy, Statsmodels, Scikit-learn
-   **Database**: DuckDB (Columnar, In-process OLAP)
-   **Frontend**: Streamlit, Plotly

## 🚀 Quick Start

### Prerequisites
-   Python 3.9 or higher

### 1. Installation

Clone the repository and install dependencies:

```bash
git clone https://github.com/yourusername/trading-analytics-dashboard.git
cd trading-analytics-dashboard
pip install -r requirements.txt
```

### 2. Run the System

You need to run the Backend and Frontend in separate terminals.

**Terminal 1: Start the Backend API**
```powershell
python app.py
```
*You should see "Starting FastAPI server on http://localhost:8000"*

**Terminal 2: Start the Dashboard**
```powershell
python -m streamlit run streamlit_app.py
```
*The dashboard will automatically open in your browser at http://localhost:8501*

## 📖 Usage Guide

1.  **Select Pairs**: In the sidebar, choose two correlated assets (e.g., `BTCUSDT` and `ETHUSDT`).
2.  **Start Ingestion**: Click the **"🟢 Start"** button. The system will begin subscribing to live data.
3.  **Monitor Signals**:
    -   Watch the **Z-Score Gauge**. A value outside the -2 to +2 range indicates a potential trade.
    -   Check the **Spread Chart** for visual confirmation of divergence.
4.  **Set Alerts**: Go to the "Alerts" tab to configure custom notifications for signal thresholds.

## 📂 Project Structure

```
.
├── app.py                 # FastAPI Backend Entry Point
├── streamlit_app.py       # Streamlit Dashboard Frontend
├── requirements.txt       # Project Dependencies
├── modules/
│   ├── ingestion.py       # WebSocket connection & data collection
│   ├── storage.py         # DuckDB database manager
│   ├── resampling.py      # OHLCV aggregation logic
│   ├── analytics.py       # Math & Statistics (OLS, Z-Score)
│   └── alerts.py          # Alerting logic
└── trading_data.duckdb    # (Generated) Local database file
```

## ⚠️ Disclaimer
This software is for educational and analytical purposes only. It is not financial advice. Trading cryptocurrencies carries significant risk.
# -Real-Time-Trading-Analytics
<<<<<<< HEAD
# -Real-Time-Trading-Analytics
# -Real-Time-Trading-Analytics
=======
>>>>>>> 2d639e2d92b1a6987a05f7a0d30cdf7a5ef8196b
