# 🔭 WealthLens

[![GitHub Repo](https://img.shields.io/badge/GitHub-Repository-black?logo=github)](https://github.com/Rathod2811/WealthLens)

Welcome to **WealthLens**, a comprehensive, interactive dashboard built with Python and Streamlit. This application allows users to seamlessly track, analyze, and visualize the performance of both **Indian Mutual Funds** and **NSE Listed Equities**.

## 🌟 Key Features

### 📈 Stock Market Dashboard
- **2,000+ NSE Companies**: Automatically fetches and maintains a database of all active companies listed on the National Stock Exchange (NSE).
- **Angel One Style Charts**: Interactive, dual-pane financial charts powered by Plotly. Features dynamic Japanese Candlesticks (OHLC) for price action and color-coded Volume bars to visualize daily strength.
- **Intraday & Historical Views**: Explore stock trends over multiple timeframes, ranging from 1-Day Intraday (5-minute intervals) up to 5+ Years of historical data. Weekend and holiday gaps are automatically filtered out for a pristine viewing experience.
- **Comprehensive Fundamentals Grid**: Get instant access to crucial financial metrics without leaving the dashboard:
  - Market Capitalization (Formatted elegantly in Crores)
  - P/E and P/B Ratios
  - Dividend Yield & ROE (Return on Equity)
  - EPS (Earnings Per Share) & Debt to Equity
  - Beta (Volatility Indicator)
- **Parallel Historical Data**: A strictly maintained 100-day historical data table runs parallel to the chart, displaying exact daily closing prices, absolute price changes (₹), and percentage changes (%).

### 🏦 Mutual Fund & SIP Analyzer
- **Real-Time NAV Tracking**: Fetches the latest Net Asset Value (NAV) directly from the AMFI (Association of Mutual Funds in India) API.
- **Advanced SIP Calculator**: Calculate potential returns on Systematic Investment Plans (SIPs) using robust XIRR calculations. 
- **Predictive Performance Indicators**: Utilizes Moving Averages, RSI (Relative Strength Index), and standard-deviation-based models to provide an action-oriented "SIP Action Meter" (Buy, Hold, or Sell signals).
- **Historical Benchmarking**: Analyzes historical CAGR to project future wealth and assesses whether the fund's future outlook is classified as 'Great', 'Good', or 'Bad'.

## 🛠️ Technology Stack
- **Frontend / UI**: [Streamlit](https://streamlit.io/)
- **Financial Charts**: [Plotly](https://plotly.com/python/) (Interactive Candlesticks), Matplotlib
- **Data Fetching**: 
  - `yfinance` (Yahoo Finance for Stocks & ISIN Fallbacks)
  - `mftool` (AMFI India for Mutual Funds)
  - `requests` / `beautifulsoup4` (NSE Web Scraping)
- **Data Processing**: Pandas, NumPy
- **Financial Math**: `pyxirr` (XIRR calculations for SIPs)

## 🚀 Quick Start Guide

### Prerequisites
Make sure you have Python 3.9+ installed.

### Installation
1. Clone the repository to your local machine:
   ```bash
   git clone https://github.com/Rathod2811/WealthLens.git
   cd WealthLens
   ```
2. Install the required Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### Running the Application
Launch the Streamlit dashboard using the following command:
```bash
streamlit run ui.py
```
The application will automatically open in your default web browser at `http://localhost:8501`.

## 🔄 Keeping Data Updated
The application maintains a local database of over 2,000 Indian stock tickers. To ensure you have the latest IPOs and actively trading companies:
1. Open the **Stocks** tab in the sidebar.
2. Click the **"🔄 Sync Latest NSE Stocks List"** button.
3. The app will fetch the master file directly from the NSE archives and instantly update your local environment!

## 📂 Project Structure
- `ui.py`: The main Streamlit frontend application.
- `sip_data.py`: Backend logic for Mutual Fund fetching and SIP calculations.
- `stock_data.py`: Backend logic for YFinance API calls and NSE synchronization.
- `indicators.py`: Advanced mathematical models (RSI, Moving Averages) for evaluating funds.
- `sip_list.py`: Master list of AMFI mutual fund categories and scheme codes.
- `stock_list.py`: Master list of NSE stock symbols and company names.