import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import streamlit as st

from categories_data import CATEGORIES_DATA
from indicators import (
    map_sector_trends,
    analyze_fund_stack,
    get_top_holdings,
    sip_timing_indicator,
    sip_action_indicator,
    future_sip_predictor
)

# Import backend functions from app.py
from app import (
    mf,
    calculate_sip,
    get_performance_bands,
    get_yahoo_ticker_from_amfi
)

# --- Page Config ---
st.set_page_config(page_title="Mutual Fund Analyzer", layout="wide", page_icon="📈")
st.title("📈 Mutual Fund Performance Analyzer")

# --- Sidebar Setup ---
st.sidebar.header("Select Mutual Fund")
category = st.sidebar.selectbox("Category", list(CATEGORIES_DATA.keys()))

# Grab schemes for the chosen category and filter out any missing codes
schemes_in_cat = CATEGORIES_DATA[category]
valid_schemes = [s for s in schemes_in_cat if s.get('scheme_code')]

if not valid_schemes:
    st.warning("No valid schemes with codes found in this category.")
    st.stop()

# Create a mapping dictionary for the selectbox
scheme_map = {s['scheme_name']: s['scheme_code'] for s in valid_schemes}
selected_scheme_name = st.sidebar.selectbox("Scheme", list(scheme_map.keys()))
scheme_code = scheme_map[selected_scheme_name]

# --- Main UI ---

st.header(f"📊 {selected_scheme_name}")
st.write(f"**Scheme Code:** {scheme_code}")

# Top level scheme info
with st.spinner("Fetching Scheme Details..."):
    try:
        details = mf.get_scheme_details(scheme_code)
        if details:
            with st.expander("Scheme Details", expanded=True):
                c1, c2, c3 = st.columns(3)
                c1.write(f"**Fund House:** {details.get('fund_house', 'N/A')}")
                c2.write(f"**Category:** {details.get('scheme_category', 'N/A')}")
                c3.write(f"**Type:** {details.get('scheme_type', 'N/A')}")
    except Exception:
        st.warning("Could not fetch scheme details.")

# Latest NAV block
with st.spinner("Fetching Latest NAV..."):
    try:
        quote = mf.get_scheme_quote(scheme_code)
        current_nav = float(quote['nav'])
        nav_date = quote.get('last_updated', 'Unknown Date')
        
        col1, col2, col3 = st.columns(3)
        col1.metric("Latest NAV", f"₹{current_nav}", f"As of {nav_date}")
    except Exception:
        st.error("Could not fetch the latest NAV. AMFI API might be slow or returning errors.")
        current_nav = None

st.divider()

# SIP Simulator
st.subheader("SIP Performance Simulator")

col1, col2, col3 = st.columns(3)
sip_amount = col1.number_input("Monthly SIP Amount (₹)", min_value=100, value=1000, step=500)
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

# Rolling returns plot
st.subheader("Performance Trends (Rolling Returns)")
with st.spinner("Calculating performance bands..."):
    data, source = get_performance_bands(scheme_code)

if isinstance(data, dict) and "error" in data:
    st.error(data['error'])
else:
    df_plot = pd.DataFrame(data)
    df_plot['date'] = pd.to_datetime(df_plot['month'], format='%b %Y')

    fig, ax = plt.subplots(figsize=(12, 6))

    # Color bands for form visualization
    ax.axhspan(3.5, 4.5, facecolor='#c1f0c1', alpha=0.5, label='In-form')
    ax.axhspan(2.5, 3.5, facecolor='#e6ffe6', alpha=0.5, label='On-track')
    ax.axhspan(1.5, 2.5, facecolor='#fff0e6', alpha=0.5, label='Off-track')
    ax.axhspan(0.5, 1.5, facecolor='#ffe6e6', alpha=0.5, label='Out-of-form')

    ax.plot(df_plot['date'], df_plot['state'], marker='o', markersize=8, 
            linestyle='-', linewidth=2, color='#1a1a1a', zorder=3)

    # Clean up the y-axis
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

st.divider()

# --- Advanced Analysis Section ---
st.subheader("Advanced Analysis (Indicators 1, 2 & 3)")

st.write("#### 🗺️ Indicator 1: Sector Mapping (The Macro View)")
with st.spinner("Analyzing Nifty Sectoral Indices..."):
    df_macro = map_sector_trends()
    if not df_macro.empty:
        st.dataframe(df_macro, use_container_width=True)
    else:
        st.warning("Could not fetch sector data at this time.")

st.write("#### Yahoo Finance Integration for Fund Analysis")
st.info("Indicators 2 & 3 require a Yahoo Finance ticker. The app attempts to automatically resolve this using the fund's ISIN.")

with st.spinner("Resolving Yahoo Finance Ticker..."):
    auto_ticker = get_yahoo_ticker_from_amfi(scheme_code)

yahoo_ticker_input = st.text_input(
    "Yahoo Finance Ticker", 
    value=auto_ticker if auto_ticker else "", 
    placeholder="e.g., 0P0000YWL1.BO"
)

if yahoo_ticker_input:
    col_ind2, col_ind3 = st.columns(2)
    
    with col_ind2:
        st.write("#### 🥞 Indicator 2: Portfolio Stack & Holdings")
        
        # 1. Sector Allocation
        with st.spinner("Fetching sector overlap..."):
            df_stack = analyze_fund_stack(yahoo_ticker_input)
            if df_stack is not None and not df_stack.empty:
                st.write("**Top Sector Exposures:**")
                st.dataframe(df_stack, use_container_width=True)
            else:
                st.warning("Sector data not available for this fund on Yahoo.")
        
        st.write("---")
        
        # 2. Top Stock Holdings
        with st.spinner("Fetching top stock holdings..."):
            df_holdings = get_top_holdings(yahoo_ticker_input)
            if df_holdings is not None and not df_holdings.empty:
                st.write("**Top Stock Holdings:**")
                st.dataframe(df_holdings, use_container_width=True, hide_index=True)
            else:
                st.info("Specific stock holdings data is not available for this fund on Yahoo Finance.")
                
    with col_ind3:
        st.write("#### ⏱️ Indicator 3: SIP Timing Signal")
        with st.spinner("Calculating timing signal..."):
            timing = sip_timing_indicator(yahoo_ticker_input)
            if timing:
                st.metric("Current NAV (Yahoo)", f"₹{timing['current_nav']:.2f}")
                st.write(f"**50-DMA (Short-term):** ₹{timing['dma_50']:.2f}")
                st.write(f"**200-DMA (Long-term):** ₹{timing['dma_200']:.2f}")
                st.write(f"**Distance from 200-DMA:** {timing['distance_from_200_pct']:.2f}%")
                st.write(f"**Volatility Score (Std Dev):** {timing['fund_volatility_score']:.2f}")
                
                st.success(f"**>> FINAL VERDICT:** {timing['signal']}")
                
                with st.expander("Should I buy this SIP? (Decision Logic)"):
                    st.markdown("""
                    This logic analyzes the fund's unique historical volatility to determine if it is currently cheap or expensive:
                    
                    * **🟢 ACCUMULATE / TOP-UP:** The fund is trading below its normal trend or experiencing a short-term dip. Great time to add a lump-sum!
                    * **🔵 STEADY ACCUMULATION:** The fund is in a normal steady state. Continue your regular SIP smoothly.
                    * **🟡 REGULAR SIP ONLY:** The fund has surged significantly higher than its normal volatility range. Do not invest new lump sums right now, just let existing SIPs run.
                    """)
            else:
                st.warning("Could not calculate timing signal for this ticker.")
                
    st.divider()
    
    st.write("#### 🏦 Indicator 4: The SIP Action Meter")
    with st.spinner("Analyzing market psychology..."):
        action_data = sip_action_indicator(yahoo_ticker_input)
        if action_data:
            st.metric("Short-term Momentum (14-Day RSI)", f"{action_data['rsi']}/100")
            st.success(f"**>> SUGGESTED ACTION:** {action_data['action']}")
            st.info(f"**Why?** {action_data['reason']}")
            
            with st.expander("How does this work?"):
                st.markdown("""
                This indicator answers the ultimate question for existing investors: *Should I invest more, hold, or withdraw?*
                
                * **🟢 INVEST MORE (Step-Up):** The market is crashing or fearful (RSI is low, or price is way below average). Be greedy when others are fearful.
                * **🟡 STAY IN SIP (Hold):** The market is normal. Let compounding do its magic. Do not touch it.
                * **🔴 TAKE OUT MONEY (Profit Booking):** The market is experiencing extreme euphoria (RSI > 70 and price has surged). It might be wise to take some profits off the table before a correction.
                """)
        else:
            st.warning("Could not calculate SIP Action indicator for this ticker.")
            
    st.divider()
    
    st.write("#### 🔮 Indicator 5: The Future of Your SIP (Projections)")
    with st.spinner("Calculating historical CAGR for projections..."):
        future_data = future_sip_predictor(yahoo_ticker_input)
        if future_data:
            cagr = future_data["cagr_pct"]
            history = future_data["years_history"]
            verdict = future_data["verdict"]
            
            st.info(f"Based on the last **{history} years** of data, this fund has an average annual growth rate (CAGR) of **{cagr}%**.")
            st.success(f"**>> LONG-TERM VERDICT:** {verdict}")
            
            col_sip, col_years = st.columns(2)
            monthly_sip = col_sip.number_input("Monthly SIP Amount (₹)", min_value=500, max_value=1000000, value=5000, step=500, key="future_sip_amount")
            invest_years = col_years.slider("Investment Horizon (Years)", min_value=1, max_value=30, value=10, key="future_sip_years")
            
            monthly_rate = (cagr / 100) / 12
            months = invest_years * 12
            
            # Simple compound interest formula for SIPs
            if monthly_rate > 0:
                future_value = monthly_sip * (((1 + monthly_rate) ** months - 1) / monthly_rate) * (1 + monthly_rate)
            else:
                future_value = monthly_sip * months 
                
            total_invested = monthly_sip * months
            estimated_profit = future_value - total_invested
            
            col_res1, col_res2, col_res3 = st.columns(3)
            col_res1.metric("Total Invested", f"₹{total_invested:,.0f}")
            col_res2.metric("Estimated Profit", f"₹{estimated_profit:,.0f}")
            col_res3.metric("Projected Wealth", f"₹{future_value:,.0f}")
            
            with st.expander("Is this realistic?"):
                st.markdown(f"""
                This tool projects your wealth assuming the fund continues to perform exactly as it did over the last {history} years ({cagr}% annually). 
                
                * **Conservative check:** Mutual funds rarely sustain >20% returns over 10+ years. If this fund's historical CAGR is very high, treat this projection as a 'best-case scenario'.
                * **The power of compounding:** As you drag the years slider to the right, notice how your wealth explodes. That's compounding at work!
                """)
        else:
            st.warning("Not enough historical data to predict future values for this fund.")
