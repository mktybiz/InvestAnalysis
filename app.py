
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import yfinance as yf
import os
from datetime import datetime, timedelta
import stock_analysis  # Import existing logic

# Page Configuration
st.set_page_config(page_title="株価分析ツール", layout="wide")

st.title("株価分析ダッシュボード")

# Sidebar for Inputs
st.sidebar.header("入力設定")

# Default example tickers (approx 15 mix of JP and US)
default_tickers = """
2914
8316
8058
3231
1928
8725
5947
8031
8306
4503
9977
4188
8018
8766
8725
"""

# Initialize session state for ticker input
if "ticker_input" not in st.session_state:
    st.session_state.ticker_input = default_tickers

st.sidebar.subheader("リストの保存・読み込み")
col1, col2 = st.sidebar.columns(2)

with col1:
    if st.button("💾 保存", use_container_width=True):
        with open("saved_tickers.txt", "w", encoding="utf-8") as f:
            f.write(st.session_state.ticker_input)
        st.sidebar.success("保存しました")

with col2:
    if st.button("📂 読込", use_container_width=True):
        if os.path.exists("saved_tickers.txt"):
            with open("saved_tickers.txt", "r", encoding="utf-8") as f:
                st.session_state.ticker_input = f.read()
            st.sidebar.success("読み込みました")
        else:
            st.sidebar.error("保存されたファイルがありません")

ticker_input = st.sidebar.text_area(
    "証券コードを入力 (1行に1つ、またはカンマ区切)", 
    key="ticker_input",
    height=200
)
use_adj_close = st.sidebar.checkbox("調整後終値を使用する", value=True)

# Main Logic
if ticker_input:
    # Parse inputs
    # Replace commas with newlines, split by newline, strip whitespace
    raw_tickers = [t.strip() for t in ticker_input.replace(',', '\n').split('\n') if t.strip()]
    
    if not raw_tickers:
        st.info("証券コードを入力してください。")
        st.stop()

    st.write(f"**分析対象 ({len(raw_tickers)}銘柄):** {', '.join(raw_tickers)}")
    
    # Analyze all tickers
    # We will fetch sequentially. For 15 stocks it might take a moment.
    
    # Create grid: 3 columns
    # We need to loop and place items in columns
    
    # Define columns
    cols_per_row = 3
    
    # We will process sequentially and use st.columns inside loop or prepare data first?
    # Streamlit renders as execution goes.
    # It is cleaner to iterate and calculate index.
    
    # We can use batches.
    for i in range(0, len(raw_tickers), cols_per_row):
        cols = st.columns(cols_per_row)
        batch_tickers = raw_tickers[i:i+cols_per_row]
        
        for j, ticker_str in enumerate(batch_tickers):
            with cols[j]:
                # 1. Convert Ticker
                target_ticker = stock_analysis.get_ticker_symbol(ticker_str)
                
                # Fetch Data (no spinner here to avoid flashing spinners, maybe one global spinner?)
                # But we are inside loop.
                # Let's just fetch.
                try:
                    stock, hist, name = stock_analysis.fetch_data(target_ticker)
                    
                    if hist is None or hist.empty:
                        st.error(f"{ticker_str}: データなし")
                        continue

                    st.subheader(f"{name}")
                    st.caption(f"Code: {target_ticker}")
                    
                    # 2. Chart
                    price_col = 'Adj Close' if use_adj_close else 'Close'
                    price_label = '調整後' if use_adj_close else '終値'
                    
                    if price_col not in hist.columns and 'Close' in hist.columns:
                         price_col = 'Close'
                         price_label = '終値'
                    
                    end_date = hist.index.max()
                    start_date = end_date - pd.DateOffset(years=1)
                    df_1y = hist.loc[start_date:end_date]
                    
                    if not df_1y.empty:
                        fig = go.Figure()
                        fig.add_trace(go.Scatter(
                            x=df_1y.index, 
                            y=df_1y[price_col], 
                            mode='lines', 
                            name=price_label
                        ))
                        fig.update_layout(
                            title=None, # Save space
                            xaxis_title=None,
                            yaxis_title=None,
                            margin=dict(l=20, r=20, t=10, b=20),
                            template="plotly_dark",
                            height=250 # Compact height for grid
                        )
                        st.plotly_chart(fig, use_container_width=True)
                    else:
                        st.warning("データ不足")
                    
                    # 3. Table
                    # Don't save CSV for every grid item unless user wants? 
                    # Let's disable file save for grid performance and cleanliness.
                    output_dir = "."
                    try:
                        summary_df = stock_analysis.generate_summary_table(
                            stock, hist, output_dir, price_col, 
                            ticker=target_ticker, save_csv=False # Disable auto-save for grid
                        )
                        
                        # Rename columns
                        display_df = summary_df.rename(columns={
                            "High": "高値",
                            "Low": "安値",
                            "Close": "終値",
                            "Dividend": "配当",
                            "Yield(%)": "利回り"
                        })
                        
                        # Display compact table
                        st.dataframe(
                            display_df.style.format("{:.2f}"), 
                            use_container_width=True,
                            height=250 # Fixed height to align grid roughly
                        )
                        
                        # Mini download button
                        csv = summary_df.to_csv().encode('utf-8')
                        st.download_button(
                            label="CSV",
                            data=csv,
                            file_name=f"{target_ticker}_summary.csv",
                            mime="text/csv",
                            key=f"dl_{target_ticker}_{i}_{j}" # Unique key required
                        )

                    except Exception as e:
                        st.error(f"Error: {e}")
                        
                except Exception as e:
                    st.error(f"Err: {ticker_str}")

else:
    st.info("サイドバーから証券コードを入力してください。")
