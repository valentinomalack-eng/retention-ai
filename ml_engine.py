import pandas as pd
import numpy as np
from itertools import combinations
from collections import Counter
from urllib.parse import quote
from sklearn.ensemble import RandomForestClassifier

def generate_demo_data():
    """Creates realistic Kenyan/Global e-commerce sample data."""
    np.random.seed(42)
    dates = pd.date_range(end=pd.Timestamp.today(), periods=180)
    customers = [f"2547{np.random.randint(10000000, 99999999)}" for _ in range(80)]
    products = ["AirForce Sneakers", "Cotton Hoodie", "Smart Watch", "Leather Backpack", "Sunglasses", "Perfume Oil"]
    
    rows = []
    for order_id in range(1001, 1450):
        cust = np.random.choice(customers)
        dt = np.random.choice(dates)
        # Some orders have 2 items to demonstrate product bundling
        num_items = np.random.choice([1, 2], p=[0.7, 0.3])
        chosen_prods = np.random.choice(products, num_items, replace=False)
        for p in chosen_prods:
            qty = np.random.randint(1, 3)
            price = np.random.choice([1500, 2500, 3500, 4500, 6000])
            rows.append({
                "order_id": f"ORD-{order_id}",
                "order_date": dt,
                "customer_id": cust,
                "product_name": p,
                "quantity": qty,
                "order_amount": qty * price
            })
    return pd.DataFrame(rows)

def analyze_customers(df, churn_days=45, currency="KES"):
    """Runs RFM segmentation, Random Forest Churn ML, and generates WhatsApp recovery links."""
    df = df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_date", "customer_id", "order_amount"])
    
    snapshot_date = df["order_date"].max() + pd.Timedelta(days=1)

    rfm = df.groupby("customer_id").agg(
        Recency=("order_date", lambda x: (snapshot_date - x.max()).days),
        Frequency=("order_date", "count"),
        Monetary=("order_amount", "sum"),
        Favorite_Product=("product_name", lambda x: x.mode()[0] if not x.mode().empty else "Items")
    ).reset_index()

    # Label historical churn behavior
    rfm["Churned"] = (rfm["Recency"] > churn_days).astype(int)

    # Train Random Forest model on customer purchasing patterns
    X = rfm[["Frequency", "Monetary"]]
    y = rfm["Churned"]

    if len(y.unique()) > 1 and len(rfm) >= 10:
        model = RandomForestClassifier(n_estimators=120, max_depth=5, random_state=42)
        model.fit(X, y)
        rfm["Churn_Risk_%"] = (model.predict_proba(X)[:, 1] * 100).round(1)
    else:
        rfm["Churn_Risk_%"] = np.where(rfm["Recency"] > churn_days, 85.0, 15.0)

    # Assign Business Segments
    def segment_customer(row):
        if row["Recency"] <= churn_days and row["Frequency"] >= 3:
            return "🌟 Champion"
        elif row["Recency"] <= churn_days:
            return "✅ Active Buyer"
        elif row["Monetary"] >= rfm["Monetary"].median():
            return "🚨 At-Risk VIP"
        else:
            return "💤 Hibernating"

    rfm["Segment"] = rfm.apply(segment_customer, axis=1)

    # Generate Personalized Win-Back Message & WhatsApp Link
    def build_outreach(row):
        msg = (
            f"Hi! We missed you at our store. Since you loved {row['Favorite_Product']}, "
            f"here is a 10% VIP discount code: COMEBACK10 valid for 48 hours!"
        )
        clean_phone = "".join(filter(str.isdigit, str(row["customer_id"])))
        wa_link = f"https://wa.me{clean_phone}?text={quote(msg)}" if len(clean_phone) >= 9 else ""
        return pd.Series([msg, wa_link])

    rfm[["WinBack_Message", "WhatsApp_Link"]] = rfm.apply(build_outreach, axis=1)
    return rfm

def forecast_inventory_and_bundles(df):
    """Calculates 30-day stock needs and finds products frequently bought together."""
    df = df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    days_span = max((df["order_date"].max() - df["order_date"].min()).days, 1)

    # 1. Restock Forecast
    prod_stats = df.groupby("product_name").agg(
        Units_Sold=("quantity", "sum"),
        Revenue=("order_amount", "sum")
    ).reset_index()

    prod_stats["Daily_Velocity"] = (prod_stats["Units_Sold"] / days_span).round(2)
    # Add 15% safety buffer for demand spikes
    prod_stats["Recommended_30D_Stock"] = np.ceil(prod_stats["Daily_Velocity"] * 30 * 1.15).astype(int)
    prod_stats = prod_stats.sort_values(by="Revenue", ascending=False)

    # 2. Product Bundling (Market Basket Analysis)
    bundles = []
    if "order_id" in df.columns:
        baskets = df.groupby("order_id")["product_name"].apply(lambda x: sorted(set(x)))
        pair_counts = Counter()
        for items in baskets:
            if len(items) > 1:
                pair_counts.update(combinations(items, 2))
        
        for (item_a, item_b), count in pair_counts.most_common(5):
            bundles.append({
                "Product A": item_a,
                "Product B": item_b,
                "Times Bought Together": count,
                "Suggested Promo": f"Bundle {item_a} + {item_b} for 5% off"
            })

    return prod_stats, pd.DataFrame(bundles)
