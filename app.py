import streamlit as st
import json
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import yfinance as yf
from datetime import date
from mftool import Mftool
from pyxirr import xirr
from categories_data import CATEGORIES_DATA

# Set up page
st.set_page_config(page_title="Mutual Fund Analyzer", layout="wide", page_icon="📈")
st.title("📈 Mutual Fund Performance Analyzer")

@st.cache_resource
def get_mftool():
    return Mftool()

mf = get_mftool()

# Sidebar for selection
st.sidebar.header("Select Mutual Fund")
category = st.sidebar.selectbox("Category", list(CATEGORIES_DATA.keys()))

# Get schemes for selected category
schemes_in_cat = CATEGORIES_DATA[category]
# Filter out empty scheme codes
valid_schemes = [s for s in schemes_in_cat if s.get('scheme_code')]

if not valid_schemes:
    st.warning("No valid schemes with codes found in this category.")
    st.stop()

# Map name to code for selectbox
scheme_map = {s['scheme_name']: s['scheme_code'] for s in valid_schemes}
selected_scheme_name = st.sidebar.selectbox("Scheme", list(scheme_map.keys()))
scheme_code = scheme_map[selected_scheme_name]


# ==========================================
# CORE FETCH ENGINE
# ==========================================
@st.cache_data(ttl=3600)
def fetch_historical_data(scheme_code):
    """Fetches NAV using AMFI."""
    try:
        df = mf.get_scheme_historical_nav(scheme_code, as_Dataframe=True)
        if df is not None and not df.empty:
            df = df.reset_index()
            # Clean up the dataframe
            df['date'] = pd.to_datetime(df['date'], format='%d-%m-%Y')
            df['nav'] = pd.to_numeric(df['nav'], errors='coerce')
            df = df[['date', 'nav']].sort_values('date').set_index('date')
            return df, "AMFI", None
        else:
            return None, "AMFI", "No historical data found for this scheme."
    except Exception as e:
        return None, "AMFI", f"Error fetching from AMFI: {str(e)}"


# ==========================================
# ANALYTICS FUNCTIONS
# ==========================================
@st.cache_data(ttl=3600)
def get_performance_bands(scheme_code, window_years=3):
    df, source_used, err = fetch_historical_data(scheme_code)
    
    if err or df is None:
        return {"error": err or "No data found for this scheme."}, source_used

    monthly_df = df.resample('ME').last()
    
    # Dynamic window logic: Fallback to 1 year if 3 years of data isn't available
    if len(monthly_df) >= 3 * 12:
        window_years = 3
    elif len(monthly_df) >= 1 * 12:
        window_years = 1
    else:
        return {"error": "Fund is too new. Needs at least 1 year of data to show performance bands."}, source_used

    months_in_window = window_years * 12

    monthly_df['past_nav'] = monthly_df['nav'].shift(months_in_window)
    monthly_df['rolling_cagr'] = (monthly_df['nav'] / monthly_df['past_nav']) ** (1/window_years) - 1
    monthly_df = monthly_df.dropna()

    def categorize_performance(cagr):
        cagr_percent = cagr * 100
        if cagr_percent >= 18.0: return 4, "In-form"
        elif cagr_percent >= 15.0: return 3, "On-track"
        elif cagr_percent >= 12.0: return 2, "Off-track"
        else: return 1, "Out-of-form"

    monthly_df[['state', 'label']] = monthly_df.apply(
        lambda row: pd.Series(categorize_performance(row['rolling_cagr'])), axis=1
    )

    ui_data = monthly_df.tail(24).copy()
    ui_data['month_str'] = ui_data.index.strftime('%b %Y')

    payload = []
    for index, row in ui_data.iterrows():
        payload.append({
            "month": row['month_str'],
            "rawReturn": round(row['rolling_cagr'] * 100, 2),
            "state": int(row['state']),
            "label": row['label']
        })
    return payload, source_used


@st.cache_data(ttl=3600)
def calculate_sip(scheme_code, monthly_amount=10000, duration_months=0):
    df, source_used, err = fetch_historical_data(scheme_code)
    
    if err or df is None:
        return None, None, None, None, source_used, err or "No historical data found."

    df = df.reset_index()
    
    # SIP on the first available NAV of each month
    df_monthly = df.set_index('date').resample('MS').first().dropna()
    
    if df_monthly.empty:
        return None, None, None, None, source_used, "Not enough data for SIP."
        
    if duration_months > 0:
        if duration_months < len(df_monthly):
            df_monthly = df_monthly.tail(duration_months)
    
    dates = []
    amounts = []
    total_units = 0.0
    total_invested = 0.0
    
    for dt, row in df_monthly.iterrows():
        nav = row['nav']
        units_bought = monthly_amount / nav
        total_units += units_bought
        total_invested += monthly_amount
        dates.append(dt.date())
        amounts.append(-monthly_amount)
        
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


# ==========================================
# MAIN UI VIEW
# ==========================================
st.header(f"📊 {selected_scheme_name}")
st.write(f"**Scheme Code:** {scheme_code}")

with st.spinner("Fetching Scheme Details..."):
    try:
        details = mf.get_scheme_details(scheme_code)
        if details:
            with st.expander("Scheme Details", expanded=True):
                c1, c2, c3 = st.columns(3)
                c1.write(f"**Fund House:** {details.get('fund_house', 'N/A')}")
                c2.write(f"**Category:** {details.get('scheme_category', 'N/A')}")
                c3.write(f"**Type:** {details.get('scheme_type', 'N/A')}")
    except Exception as e:
        st.warning("Could not fetch scheme details.")

with st.spinner("Fetching Latest NAV..."):
    try:
        quote = mf.get_scheme_quote(scheme_code)
        current_nav = float(quote['nav'])
        nav_date = quote.get('last_updated', 'Unknown Date')
        
        col1, col2, col3 = st.columns(3)
        col1.metric("Latest NAV", f"₹{current_nav}", f"As of {nav_date}")
    except Exception as e:
        st.error("Could not fetch the latest NAV. AMFI API might be slow or returning errors.")
        current_nav = None

st.divider()

st.subheader("SIP Performance Simulator")

col1, col2, col3 = st.columns(3)
sip_amount = col1.number_input(
    "Monthly SIP Amount (₹)",
    min_value=100,
    value=1000,
    step=500
)
sip_years = col2.number_input("Duration (Years)", min_value=0, value=0, step=1)
sip_months = col3.number_input("Duration (Months)", min_value=0, max_value=11, value=0, step=1)

total_months_to_invest = (sip_years * 12) + sip_months

if total_months_to_invest == 0:
    st.write(f"Assuming a ₹{sip_amount:,} monthly SIP from the fund's **inception** until today (Lifetime).")
else:
    st.write(f"Assuming a ₹{sip_amount:,} monthly SIP for the last **{sip_years} Years and {sip_months} Months**.")

with st.spinner("Calculating SIP XIRR..."):
    inv, val, xirr_val, years, source, err = calculate_sip(
        scheme_code, 
        monthly_amount=sip_amount, 
        duration_months=total_months_to_invest
    )
    
    if err:
        st.warning(err)
    elif xirr_val is not None:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Invested", f"₹{inv:,.0f}")
        c2.metric("Current Value", f"₹{val:,.0f}")
        c3.metric("Absolute Return", f"₹{(val - inv):,.0f}")
        c4.metric("SIP XIRR", f"{xirr_val * 100:.2f}%", f"Over {years:.1f} years")
        st.caption(f"Historical Data Source Used: **{source}**")
    else:
        st.warning("Could not calculate XIRR. Fund might be too new.")

st.divider()

st.subheader("Performance Trends (Rolling Returns)")
with st.spinner("Calculating performance bands..."):
    data, source = get_performance_bands(scheme_code)

if isinstance(data, dict) and "error" in data:
    st.error(data['error'])
else:
    df_plot = pd.DataFrame(data)
    df_plot['date'] = pd.to_datetime(df_plot['month'], format='%b %Y')

    fig, ax = plt.subplots(figsize=(12, 6))

    ax.axhspan(3.5, 4.5, facecolor='#c1f0c1', alpha=0.5, label='In-form')
    ax.axhspan(2.5, 3.5, facecolor='#e6ffe6', alpha=0.5, label='On-track')
    ax.axhspan(1.5, 2.5, facecolor='#fff0e6', alpha=0.5, label='Off-track')
    ax.axhspan(0.5, 1.5, facecolor='#ffe6e6', alpha=0.5, label='Out-of-form')

    ax.plot(df_plot['date'], df_plot['state'], marker='o', markersize=8, 
            linestyle='-', linewidth=2, color='#1a1a1a', zorder=3)

    ax.set_ylim(0.5, 4.5)
    ax.set_yticks([1, 2, 3, 4])
    ax.set_yticklabels(['Out-of-form', 'Off-track', 'On-track', 'In-form'], fontweight='bold', color='#4a4a4a')

    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
    plt.xticks(rotation=45)

    ax.grid(axis='x', color='white', linestyle='-', linewidth=1.5, zorder=1)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.tick_params(axis='y', length=0)
    
    plt.title(f"Data Source: {source}", fontsize=10, color="gray", loc="right")

    st.pyplot(fig)