import pandas as pd
import streamlit as st
from pyxirr import xirr
import requests

from mftool import Mftool

# Cache the Mftool instance so it doesn't re-initialize on every rerun
@st.cache_resource
def get_mftool():
    return Mftool()

mf = get_mftool()


# --- Data Fetching & Analytics ---

@st.cache_data(ttl=3600)
def fetch_historical_data(scheme_code):
    """Pulls historical NAV data from AMFI and cleans it up."""
    try:
        df = mf.get_scheme_historical_nav(scheme_code, as_Dataframe=True)
        if df is None or df.empty:
            return None, "AMFI", "No historical data found for this scheme."
            
        df = df.reset_index()
        df['date'] = pd.to_datetime(df['date'], format='%d-%m-%Y')
        df['nav'] = pd.to_numeric(df['nav'], errors='coerce')
        
        # Sort chronologically and set date as index
        df = df[['date', 'nav']].sort_values('date').set_index('date')
        return df, "AMFI", None
        
    except Exception as e:
        return None, "AMFI", f"Error fetching from AMFI: {str(e)}"

@st.cache_data(ttl=3600)
def get_performance_bands(scheme_code, window_years=3):
    """Calculates rolling returns to categorize the fund's form."""
    df, source_used, err = fetch_historical_data(scheme_code)
    
    if err or df is None:
        return {"error": err or "No data found for this scheme."}, source_used

    # Resample to get month-end NAVs
    monthly_df = df.resample('ME').last()
    
    # Adjust window if the fund is too new for a 3-year lookback
    if len(monthly_df) >= 3 * 12:
        window_years = 3
    elif len(monthly_df) >= 1 * 12:
        window_years = 1
    else:
        return {"error": "Fund is too new. Needs at least 1 year of data to show performance bands."}, source_used

    months_in_window = window_years * 12

    # Calculate rolling CAGR
    monthly_df['past_nav'] = monthly_df['nav'].shift(months_in_window)
    monthly_df['rolling_cagr'] = (monthly_df['nav'] / monthly_df['past_nav']) ** (1/window_years) - 1
    monthly_df = monthly_df.dropna()

    def categorize_performance(cagr):
        pct = cagr * 100
        if pct >= 18.0: return 4, "In-form"
        elif pct >= 15.0: return 3, "On-track"
        elif pct >= 12.0: return 2, "Off-track"
        else: return 1, "Out-of-form"

    # Apply categorization
    monthly_df[['state', 'label']] = monthly_df.apply(
        lambda row: pd.Series(categorize_performance(row['rolling_cagr'])), axis=1
    )

    # Just take the last 24 months for the UI plot
    ui_data = monthly_df.tail(24).copy()
    ui_data['month_str'] = ui_data.index.strftime('%b %Y')

    payload = [
        {
            "month": row['month_str'],
            "rawReturn": round(row['rolling_cagr'] * 100, 2),
            "state": int(row['state']),
            "label": row['label']
        }
        for _, row in ui_data.iterrows()
    ]
    return payload, source_used

@st.cache_data(ttl=3600)
def calculate_sip(scheme_code, monthly_amount=10000, duration_months=0):
    """Simulates a monthly SIP and calculates the XIRR."""
    df, source_used, err = fetch_historical_data(scheme_code)
    
    if err or df is None:
        return None, None, None, None, source_used, err or "No historical data found."

    df = df.reset_index()
    
    # Simulate buying on the first available NAV of each month
    df_monthly = df.set_index('date').resample('MS').first().dropna()
    
    if df_monthly.empty:
        return None, None, None, None, source_used, "Not enough data for SIP."
        
    if duration_months > 0 and duration_months < len(df_monthly):
        df_monthly = df_monthly.tail(duration_months)
    
    dates = []
    amounts = []
    total_units = 0.0
    total_invested = 0.0
    
    # Process each SIP installment
    for dt, row in df_monthly.iterrows():
        units_bought = monthly_amount / row['nav']
        total_units += units_bought
        total_invested += monthly_amount
        dates.append(dt.date())
        amounts.append(-monthly_amount)
        
    # Add the final valuation
    latest_nav = df['nav'].iloc[-1]
    latest_date = df['date'].iloc[-1].date()
    current_value = total_units * latest_nav
    
    dates.append(latest_date)
    amounts.append(current_value)
    
    years_active = (latest_date - df_monthly.index[0].date()).days / 365.25
    
    try:
        calculated_xirr = xirr(dates, amounts)
        return total_invested, current_value, calculated_xirr, years_active, source_used, None
    except Exception as e:
        return total_invested, current_value, None, years_active, source_used, str(e)


# --- AMFI to Yahoo ISIN Mapping ---

@st.cache_data(ttl=86400) # Cache for 24 hours
def get_amfi_isin_mapping():
    """Grabs the AMFI master text file and maps scheme codes to ISINs."""
    try:
        text = requests.get("https://www.amfiindia.com/spages/NAVAll.txt").text
        mapping = {}
        for line in text.split("\n"):
            parts = line.split(";")
            if len(parts) >= 2 and parts[0].isdigit():
                mapping[parts[0]] = parts[1]
        return mapping
    except Exception:
        return {}

@st.cache_data(ttl=86400)
def get_yahoo_ticker_from_amfi(scheme_code):
    """Attempts to find the corresponding Yahoo Finance ticker via its ISIN."""
    mapping = get_amfi_isin_mapping()
    isin = mapping.get(str(scheme_code))
    
    if not isin or isin == '-':
        return None
        
    try:
        from yahooquery import search
        res = search(isin)
        quotes = res.get("quotes", [])
        if quotes:
            return quotes[0].get("symbol")
    except Exception:
        pass
        
    return None