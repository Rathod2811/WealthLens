import yfinance as yf
import pandas as pd
import streamlit as st
import requests
import io
import json

@st.cache_data(ttl=3600)
def fetch_stock_history(ticker, period="1y", interval="1d"):
    """
    Fetches historical stock data using Yahoo Finance.
    
    Args:
        ticker (str): The stock ticker symbol (e.g., 'AAPL', 'RELIANCE.NS', 'TCS.NS').
        period (str): The time period to fetch data for (e.g., '1mo', '1y', '5y', 'max').
        interval (str): The interval of the data (e.g., '1d', '1wk', '1mo').
        
    Returns:
        tuple: (DataFrame containing historical data, error_message)
    """
    try:
        stock = yf.Ticker(ticker)
        df = stock.history(period=period, interval=interval)
        
        if df.empty:
            return None, f"No data found for ticker '{ticker}'."
            
        df = df.reset_index()
        
        # Clean up timezone information to make it easier to work with in Streamlit
        if 'Date' in df.columns:
            df['Date'] = pd.to_datetime(df['Date']).dt.tz_localize(None)
        elif 'Datetime' in df.columns:
            df['Datetime'] = pd.to_datetime(df['Datetime']).dt.tz_localize(None)
            df.rename(columns={'Datetime': 'Date'}, inplace=True)
            
        return df, None
        
    except Exception as e:
        return None, f"Error fetching stock data: {str(e)}"

@st.cache_data(ttl=3600)
def get_stock_info(ticker):
    """
    Fetches basic information and metadata about a stock.
    
    Args:
        ticker (str): The stock ticker symbol.
        
    Returns:
        tuple: (Dictionary containing stock info, error_message)
    """
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        return info, None
    except Exception as e:
        return None, f"Error fetching stock info: {str(e)}"

def fetch_and_update_stocks():
    """Fetches all active listed equities from NSE and updates the data file."""
    url = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
    }
    
    try:
        session = requests.Session()
        session.headers.update(headers)
        session.get("https://www.nseindia.com", timeout=10) # Get cookies
        
        response = session.get(url, timeout=10)
        response.raise_for_status()
        
        df = pd.read_csv(io.StringIO(response.text))
        
        stocks_data = {"All NSE Stocks": []}
        
        for _, row in df.iterrows():
            symbol = str(row['SYMBOL']).strip()
            name = str(row['NAME OF COMPANY']).strip()
            
            if not symbol or symbol.lower() == 'nan':
                continue
                
            stocks_data["All NSE Stocks"].append({
                "scheme_code": f"{symbol}.NS",
                "scheme_name": name
            })
            
        with open('stocks_categories_data.py', 'w', encoding='utf-8') as f:
            f.write("STOCKS_CATEGORIES_DATA = {\n")
            f.write('    "All NSE Stocks": [\n')
            for i, s in enumerate(stocks_data["All NSE Stocks"]):
                comma = "," if i < len(stocks_data["All NSE Stocks"]) - 1 else ""
                f.write(f'        {json.dumps(s)}{comma}\n')
            f.write("    ]\n")
            f.write("}\n")
            
        return True, f"Successfully refreshed {len(stocks_data['All NSE Stocks'])} companies from NSE!"
        
    except Exception as e:
        return False, f"Failed to fetch data from NSE: {str(e)}"
