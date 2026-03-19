from flask import Flask, render_template, request, redirect, url_for, session, flash
from cse_lk import CSEClient, CSEError
import json

app = Flask(__name__)
app.secret_key = "cse-secret-key-123"  # change in production

# Portfolio stored in session (demo)
if 'portfolio' not in session:
    session['portfolio'] = []

def get_client():
    return CSEClient(timeout=30, max_retries=3)

@app.route("/")
def index():
    client = get_client()
    try:
        overview = client.get_market_summary()
        gainers = client.get_top_gainers()[:10]
        losers = client.get_top_losers()[:10]
        status = client.get_market_status()
        aspi = client.get_aspi_data()
    except CSEError as e:
        flash(f"API Error: {e}", "danger")
        overview = gainers = losers = status = aspi = None

    return render_template("index.html", 
                           overview=overview, 
                           gainers=gainers, 
                           losers=losers,
                           status=status,
                           aspi=aspi)

@app.route("/search", methods=["GET", "POST"])
def search():
    if request.method == "POST":
        symbol = request.form.get("symbol", "").strip().upper()
        if symbol:
            return redirect(url_for("stock_detail", symbol=symbol))
    return render_template("index.html")  # fallback

@app.route("/stock/<symbol>")
def stock_detail(symbol):
    client = get_client()
    try:
        company = client.get_company_info(symbol)
        detailed = client.get_detailed_trades(symbol) if hasattr(client, 'get_detailed_trades') else None
    except CSEError as e:
        flash(f"Stock {symbol} not found or API error: {e}", "danger")
        return redirect(url_for("index"))
    
    return render_template("stock.html", company=company, detailed=detailed)

@app.route("/portfolio", methods=["GET", "POST"])
def portfolio():
    client = get_client()
    portfolio = session.get('portfolio', [])
    
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            symbol = request.form.get("symbol", "").strip().upper()
            qty = float(request.form.get("qty", 0))
            buy_price = float(request.form.get("buy_price", 0))
            
            try:
                info = client.get_company_info(symbol)
                current_price = info.last_traded_price
                
                portfolio.append({
                    "symbol": symbol,
                    "name": info.name,
                    "qty": qty,
                    "buy_price": buy_price,
                    "current_price": current_price
                })
                session['portfolio'] = portfolio
                flash(f"Added {symbol} to portfolio!", "success")
            except:
                flash("Invalid symbol", "danger")
        
        elif action == "remove":
            idx = int(request.form.get("index"))
            portfolio.pop(idx)
            session['portfolio'] = portfolio

    # Calculate live P&L
    total_value = 0
    total_cost = 0
    for item in portfolio:
        try:
            info = client.get_company_info(item["symbol"])
            item["current_price"] = info.last_traded_price
            item["value"] = item["qty"] * item["current_price"]
            item["pnl"] = item["value"] - (item["qty"] * item["buy_price"])
            total_value += item["value"]
            total_cost += item["qty"] * item["buy_price"]
        except:
            item["current_price"] = item.get("current_price", 0)
            item["value"] = item["qty"] * item["current_price"]
            item["pnl"] = 0

    total_pnl = total_value - total_cost
    total_pnl_pct = (total_pnl / total_cost * 100) if total_cost else 0

    return render_template("portfolio.html", 
                           portfolio=portfolio,
                           total_value=total_value,
                           total_pnl=total_pnl,
                           total_pnl_pct=total_pnl_pct)

@app.route("/announcements")
def announcements():
    client = get_client()
    try:
        announcements = [
            client.get_new_listings_announcements(),
            client.get_financial_announcements(),
            client.get_circular_announcements()
        ]
    except:
        announcements = []
    return render_template("announcements.html", announcements=announcements)

if __name__ == "__main__":
    app.run(debug=True)