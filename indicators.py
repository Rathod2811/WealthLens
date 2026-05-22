import pandas as pd
import yfinance as yf
from yahooquery import Ticker
import streamlit as st

# --- Advanced Indicators ---

@st.cache_data(ttl=3600)
def map_sector_trends():
    """Checks Nifty sectoral indices to see which sectors are currently strong."""
    sectors = {
        "Banking": "^NSEBANK",
        "IT/Tech": "^CNXIT",
        "Auto": "^CNXAUTO",
        "FMCG": "^CNXFMCG",
        "Pharma": "^CNXPHARMA"
    }
    
    results = []
    for name, ticker in sectors.items():
        try:
            data = yf.download(ticker, period="1y", progress=False)['Close']
            if data.empty:
                continue
                
            current_price = float(data.iloc[-1])
            dma_200 = float(data.rolling(window=200).mean().iloc[-1])
            trend_strength = ((current_price - dma_200) / dma_200) * 100
            
            # Simple trend logic based on distance from 200 DMA
            status = "Neutral"
            if trend_strength > 5:
                status = "Bullish/Leading"
            elif trend_strength < -5:
                status = "Bearish/Lagging"
                
            results.append({
                "Sector": name,
                "Current Level": round(current_price, 2),
                "200-DMA": round(dma_200, 2),
                "Trend Strength (%)": round(trend_strength, 2),
                "Status": status
            })
        except Exception:
            pass
            
    return pd.DataFrame(results)

@st.cache_data(ttl=3600)
def analyze_fund_stack(yahoo_ticker):
    """Pulls sector allocation data from Yahoo Finance."""
    if not yahoo_ticker:
        return None
        
    fund = Ticker(yahoo_ticker)
    try:
        sector_weights = fund.fund_sector_weightings
        
        # Handle the different formats Yahoo might return
        if isinstance(sector_weights, pd.DataFrame) and yahoo_ticker in sector_weights.columns:
            df_weights = sector_weights[[yahoo_ticker]].copy()
        elif isinstance(sector_weights, dict) and yahoo_ticker in sector_weights:
            df_weights = pd.DataFrame.from_dict(sector_weights[yahoo_ticker], orient='index')
        else:
            return None
            
        df_weights.columns = ['Allocation %']
        df_weights['Allocation %'] = (df_weights['Allocation %'] * 100).round(2)
        return df_weights.sort_values(by='Allocation %', ascending=False)
        
    except Exception:
        return None


@st.cache_data(ttl=3600)
def get_top_holdings(yahoo_ticker):
    """Pulls top stock holdings data from Yahoo Finance."""
    if not yahoo_ticker:
        return None
        
    try:
        fund = Ticker(yahoo_ticker)
        holdings = fund.fund_top_holdings
        
        # Check if we got a valid DataFrame back
        if isinstance(holdings, pd.DataFrame) and not holdings.empty:
            
            # Yahoo sometimes nests it under the ticker symbol
            if yahoo_ticker in holdings.index:
                df_holdings = holdings.loc[yahoo_ticker].copy()
            else:
                df_holdings = holdings.copy()
            
            # Format the columns nicely for Streamlit
            if 'holdingPercent' in df_holdings.columns:
                df_holdings['holdingPercent'] = (df_holdings['holdingPercent'] * 100).round(2)
                df_holdings = df_holdings.rename(columns={
                    'holdingName': 'Company Name', 
                    'holdingPercent': 'Weightage (%)'
                })
                # Drop unnecessary columns if they exist
                cols_to_keep = ['Company Name', 'Weightage (%)']
                return df_holdings[[c for c in cols_to_keep if c in df_holdings.columns]]
            
            return df_holdings
        return None
    except Exception as e:
        print(f"Error fetching holdings: {e}")
        return None


@st.cache_data(ttl=3600)
def sip_timing_indicator(yahoo_ticker):
    """Calculates if the fund is overheated or heavily discounted vs its 200 DMA."""
    if not yahoo_ticker:
        return None
        
    try:
        data = yf.download(yahoo_ticker, period="2y", progress=False)['Close']
        if data.empty:
            return None
            
        if isinstance(data, pd.DataFrame):
            data = data.iloc[:, 0]
            
        current_nav = float(data.iloc[-1])
        
        dma_50_series = data.rolling(window=50).mean()
        dma_200_series = data.rolling(window=200).mean()
        
        current_dma_50 = float(dma_50_series.iloc[-1])
        current_dma_200 = float(dma_200_series.iloc[-1])
        
        # Figure out the historical volatility profile
        historical_distance = ((data - dma_200_series) / dma_200_series) * 100
        historical_distance = historical_distance.dropna()
        
        if historical_distance.empty:
            return None
            
        current_distance = float(historical_distance.iloc[-1])
        std_dev = float(historical_distance.std())
        
        overheated_threshold = std_dev * 1.5
        discount_threshold = -std_dev * 0.5
        
        # Generate the signal
        if current_distance > overheated_threshold:
            signal = "🟡 REGULAR SIP ONLY: Fund is trading significantly above its long-term average. Maintain your regular automated monthly installment, but DO NOT invest extra lump-sum capital right now."
        elif current_nav < current_dma_50 or current_distance < discount_threshold:
            signal = "🟢 ACCUMULATE / TOP-UP: Fund is experiencing a healthy correction or trading at a statistical discount. Continue your regular SIP and consider adding an extra lump-sum top-up amount to maximize units."
        else:
            signal = "🔵 STEADY ACCUMULATION: Fund is moving along its normal long-term trend line. Keep your existing automated investments running smoothly."
            
        return {
            "current_nav": round(current_nav, 2),
            "dma_50": round(current_dma_50, 2),
            "dma_200": round(current_dma_200, 2),
            "distance_from_200_pct": round(current_distance, 2),
            "fund_volatility_score": round(std_dev, 2),
            "signal": signal
        }
    except Exception as e:
        print(f"Error executing SIP indicator calculation: {e}")
        return None

@st.cache_data(ttl=3600)
def sip_action_indicator(yahoo_ticker):
    """Combines RSI and distance from 200 DMA to suggest tactical SIP actions."""
    if not yahoo_ticker:
        return None
        
    try:
        data = yf.download(yahoo_ticker, period="2y", progress=False)['Close']
        if data.empty:
            return None
            
        if isinstance(data, pd.DataFrame):
            data = data.iloc[:, 0]
            
        current_nav = float(data.iloc[-1])
        dma_200 = float(data.rolling(window=200).mean().dropna().iloc[-1])
        distance_from_200 = ((current_nav - dma_200) / dma_200) * 100
        
        # 14-day RSI calc
        delta = data.diff()
        gain = delta.where(delta > 0, 0).rolling(window=14).mean()
        loss = -delta.where(delta < 0, 0).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        current_rsi = float(rsi.dropna().iloc[-1])
        
        if current_rsi >= 70 and distance_from_200 > 10:
            action = "🔴 TAKE OUT MONEY (Profit Booking)"
            reason = "The fund is extremely overheated and greedy right now. Consider booking partial profits."
        elif current_rsi <= 35 or distance_from_200 < -5:
            action = "🟢 INVEST MORE (Step-Up SIP)"
            reason = "The market is fearful and the fund is cheap. This is the time to aggressively increase your SIP or add lump-sums."
        else:
            action = "🟡 STAY IN YOUR SIP (Hold)"
            reason = "The fund is moving normally. Do not interrupt compounding, just let your SIP run."
            
        return {"action": action, "reason": reason, "rsi": round(current_rsi, 2)}
        
    except Exception as e:
        print(f"Error in SIP action indicator: {e}")
        return None

@st.cache_data(ttl=3600)
def future_sip_predictor(yahoo_ticker):
    """Calculates historical 5-year CAGR to project future returns."""
    if not yahoo_ticker:
        return None
        
    try:
        data = yf.download(yahoo_ticker, period="5y", progress=False)['Close']
        if data.empty:
            return None
            
        if isinstance(data, pd.DataFrame):
            data = data.iloc[:, 0]
            
        # 252 trading days roughly equals a year
        years = len(data) / 252 
        if years < 1:
            return None
            
        cagr = ((float(data.iloc[-1]) / float(data.iloc[0])) ** (1 / years)) - 1
        cagr_pct = cagr * 100
        
        if cagr_pct >= 15:
            verdict = "🟢 GREAT: High-growth wealth creator (>15% historical CAGR)."
        elif cagr_pct >= 10:
            verdict = "🟡 GOOD: Steady, conservative performer (10-15% historical CAGR)."
        else:
            verdict = "🔴 BAD: Poor historical growth (<10% CAGR). Barely beating inflation."
        
        return {
            "cagr_pct": round(cagr_pct, 2),
            "years_history": round(years, 1),
            "verdict": verdict
        }
    except Exception as e:
        print(f"Error in future SIP predictor: {e}")
        return None
