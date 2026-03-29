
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
default_tickers = """7203,6358
2914,400
5903,1500
4502,100
5401,1000
6925,76
8766,100
9101,100
9432,1000
"""

# Initialize session state for ticker input
if "ticker_input" not in st.session_state:
    st.session_state.ticker_input = default_tickers

st.sidebar.subheader("リストの保存・読み込み")

# ファイル名入力の追加
filename_input = st.sidebar.text_input("ファイル名", value="saved_tickers.txt")

col1, col2 = st.sidebar.columns(2)

with col1:
    if st.button("💾 保存", use_container_width=True):
        if filename_input.strip() == "":
            st.sidebar.error("ファイル名を入力してください")
        else:
            with open(filename_input, "w", encoding="utf-8") as f:
                f.write(st.session_state.ticker_input)
            st.sidebar.success(f"{filename_input} に保存しました")

with col2:
    if st.button("📂 読込", use_container_width=True):
        if filename_input.strip() == "":
            st.sidebar.error("ファイル名を入力してください")
        elif os.path.exists(filename_input):
            with open(filename_input, "r", encoding="utf-8") as f:
                st.session_state.ticker_input = f.read()
            st.sidebar.success(f"{filename_input} を読み込みました")
        else:
            st.sidebar.error(f"{filename_input} がありません")

ticker_input = st.sidebar.text_area(
    "証券コード, 持ち株数 を入力 (1行に1つ)", 
    key="ticker_input",
    height=200
)
use_adj_close = st.sidebar.checkbox("調整後終値を使用する", value=True)

# Main Logic
if ticker_input:
    # Parse inputs
    parsed_inputs = []
    for line in ticker_input.split('\n'):
        if not line.strip(): continue
        parts = [p.strip() for p in line.split(',')]
        ticker_str = parts[0]
        shares = 0.0
        if len(parts) > 1:
            try:
                shares = float(parts[1])
            except ValueError:
                pass
        parsed_inputs.append((ticker_str, shares))
    
    if not parsed_inputs:
        st.info("証券コードを入力してください。")
        st.stop()

    st.write(f"**分析対象 ({len(parsed_inputs)}銘柄):** {', '.join([t for t, s in parsed_inputs])}")
    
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
    for i in range(0, len(parsed_inputs), cols_per_row):
        cols = st.columns(cols_per_row)
        batch_inputs = parsed_inputs[i:i+cols_per_row]
        
        for j, (ticker_str, shares) in enumerate(batch_inputs):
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
                         
                    # --- HOLDING METRICS ---
                    if not hist.empty and shares > 0:
                        current_price = float(hist[price_col].iloc[-1])
                        prev_1d_price = float(hist[price_col].iloc[-2]) if len(hist) > 1 else current_price
                        prev_1w_price = float(hist[price_col].iloc[-6]) if len(hist) > 5 else current_price
                        prev_1m_price = float(hist[price_col].iloc[-22]) if len(hist) > 21 else current_price

                        current_val = current_price * shares
                        diff_1d = current_val - (prev_1d_price * shares)
                        diff_1w = current_val - (prev_1w_price * shares)
                        diff_1m = current_val - (prev_1m_price * shares)

                        st.markdown(f'<div style="font-size:1.0rem; margin-bottom:8px;"><b>持ち株数:</b> {shares:,.0f} 株</div>', unsafe_allow_html=True)
                        
                        def __sm(lbl, val):
                            return f'<div style="line-height:1.2;"><div style="font-size:0.9rem; color:gray;">{lbl}</div><div style="font-size:1.2rem; font-weight:bold;">{val}</div></div>'
                        
                        val_cols = st.columns(4)
                        val_cols[0].markdown(__sm("現在の評価額", f"¥ {current_val:,.0f}"), unsafe_allow_html=True)
                        val_cols[1].markdown(__sm("前日比", f"¥ {diff_1d:+,.0f}"), unsafe_allow_html=True)
                        val_cols[2].markdown(__sm("先週比", f"¥ {diff_1w:+,.0f}"), unsafe_allow_html=True)
                        val_cols[3].markdown(__sm("先月比", f"¥ {diff_1m:+,.0f}"), unsafe_allow_html=True)
                        st.divider()
                    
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
