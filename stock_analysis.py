
import argparse
import sys
import os
import pandas as pd
import matplotlib.pyplot as plt
import yfinance as yf
import matplotlib.dates as mdates
from datetime import datetime

# Font settings for Japanese characters in plots if needed (standard heuristic)
# Using 'sans-serif' which generally falls back to available fonts.
# Matplotlib handling of CJK can be tricky depending on OS.
plt.rcParams['font.family'] = 'sans-serif'

def get_ticker_symbol(input_code):
    """
    Convert input code to ticker symbol.
    - If all digits, assume Japanese stock and append '.T'
    - Otherwise, assume US/other and return as is.
    """
    if input_code.isdigit():
        return f"{input_code}.T"
    return input_code.upper()

def fetch_data(ticker, period="10y"):
    """
    Fetch stock data using yfinance.
    """
    try:
        stock = yf.Ticker(ticker)
        # Fetch history
        hist = stock.history(period=period)
        
        if hist.empty:
            raise ValueError(f"No data found for ticker symbol '{ticker}'.")
        
        # Determine company name
        # info dictionary usage can be unstable, use with caution or fallback
        try:
            name = stock.info.get('longName', stock.info.get('shortName', ticker))
        except:
            name = ticker
            
        return stock, hist, name
    except Exception as e:
        print(f"Error fetching data: {e}", file=sys.stderr)
        return None, None, None

def generate_chart(hist, name, ticker, output_dir, price_col='Adj Close'):
    """
    Generate and save a 1-year daily closing price chart.
    """
    # Filter last 1 year
    end_date = hist.index.max()
    start_date = end_date - pd.DateOffset(years=1)
    df_1y = hist.loc[start_date:end_date]

    if df_1y.empty:
        print("Not enough data for 1-year chart.", file=sys.stderr)
        return

    plt.figure(figsize=(10, 6))
    
    # Check if price_col exists, else fallback to 'Close'
    if price_col not in df_1y.columns:
        # Fallback if specific column missing (e.g. Adj Close sometimes not in history depending on yf version/settings)
        # But yf.history usually returns 'Close' which IS adjusted if auto_adjust=True (default in some versions)
        # Let's try to use what's available.
        if 'Close' in df_1y.columns:
             price_col = 'Close'
        else:
             print(f"Column {price_col} not found in data.", file=sys.stderr)
             return

    plt.plot(df_1y.index, df_1y[price_col], label=price_col)
    
    plt.title(f"{name} ({ticker}) - 1 Year Price History")
    plt.xlabel("Date")
    plt.ylabel("Price")
    plt.grid(True)
    plt.legend()

    # Format Date Axis
    ax = plt.gca()
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    plt.gcf().autofmt_xdate() # Rotation

    filename = "price_1y.png"
    output_path = os.path.join(output_dir, filename)
    plt.savefig(output_path)
    print(f"Chart saved to: {output_path}")
    # plt.show() # Requirement says "displayable", but in script execution we usually just save. 
    # The prompt says "save ... and make it displayable". 'plt.show()' blocks execution until closed.
    # I will stick to save and maybe print a message. Users can open the file.

def generate_summary_table(stock_obj, hist, output_dir, price_col='Adj Close', ticker=None, save_csv=True):
    """
    Generate 10-year summary table: High, Low, Year-End Close, Dividend Yield.
    """
    # Ensure index is datetime
    hist.index = pd.to_datetime(hist.index)
    
    # Resample by Year ('Y' usually means calendar year end)
    # We want 'A' (Year end) or 'YE' (Pandas 2.2+ uses 'YE' but let's stick to safe 'Y' or 'A')
    # Use 'A' (Year end frequency)
    yearly_groups = hist.resample('YE') # YE is YearEnd in newer pandas
    
    summary = pd.DataFrame()
    summary['High'] = yearly_groups['High'].max()
    summary['Low'] = yearly_groups['Low'].min()
    
    # Year-End Close: Take the last available value in that year
    # Check column availability
    col_to_use = price_col if price_col in hist.columns else 'Close'
    summary['Close'] = yearly_groups[col_to_use].last()

    # Index is now Year-End-Date (e.g. 2023-12-31). 
    # We want to display just the Year (YYYY).
    summary.index.name = 'Year'
    
    # Dividend Calculation
    dividends = stock_obj.dividends
    if not dividends.empty:
        # Sum dividends by year
        # dividends index should be timezone-naive or match hist. 
        # yfinance dividends index is usually localized. hist index is also localized.
        # It's safest to group by year integers.
        div_yearly = dividends.groupby(dividends.index.year).sum()
        
        # summary index is timestamps, let's map by year
        summary['Dividend'] = summary.index.year.map(div_yearly)
    else:
        summary['Dividend'] = float('nan')
        print("Warning: Dividend data not available or empty.", file=sys.stderr)

    # Calculate Yield
    # Yield = Dividend / YearEndClose * 100
    summary['Yield(%)'] = (summary['Dividend'] / summary['Close']) * 100

    # Format index to just YYYY
    summary.index = summary.index.year
    
    # Sort descending by year is usually good for financial data, but prompt says "Past 10 years ... table".
    # Usually ascending is standard for time series. Reference: "Past 10 years annual table".
    # Let's keep it ascending (2014, 2015...).
    
    # Rounding
    summary = summary.round(2)

    # Print to console
    print("\n--- Summary Table (Last 10 Years) ---")
    print(summary.tail(10)) # Show last 10 rows if more
    
    # Save to CSV
    if save_csv:
        filename = f"{ticker}_summary_10y.csv" if ticker else "summary_10y.csv"
        output_path = os.path.join(output_dir, filename)
        summary.to_csv(output_path)
        print(f"Summary table saved to: {output_path}")
    
    return summary

def main():
    # 1. Argument Parsing
    parser = argparse.ArgumentParser(description="Stock Analysis Tool")
    parser.add_argument("ticker", help="Stock ticker (e.g. 7203 or AAPL)")
    parser.add_argument("--use_close", action="store_true", help="Use 'Close' instead of 'Adj Close'")
    parser.add_argument("--output_dir", default=".", help="Directory to save outputs")
    
    args = parser.parse_args()
    
    ticker_input = args.ticker
    target_ticker = get_ticker_symbol(ticker_input)
    price_col = 'Close' if args.use_close else 'Adj Close'
    output_dir = args.output_dir
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    print(f"Processing: {target_ticker}")
    
    # 2. Fetch Data
    stock, hist, name = fetch_data(target_ticker)
    
    if hist is None:
        sys.exit(1)
        
    print(f"Name: {name}")
        
    # 3. Generate Chart
    generate_chart(hist, name, target_ticker, output_dir, price_col)
    
    # 4. Generate Summary Table
    generate_summary_table(stock, hist, output_dir, price_col)
    
if __name__ == "__main__":
    # Example Usage Comment in code
    # Usage: python stock_analysis.py 7203
    # Usage: python stock_analysis.py AAPL --output_dir ./results
    main()
