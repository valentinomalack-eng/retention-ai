import streamlit as st
import pandas as pd
import database as db
import payments
import ml_engine as ml

db.init_db()
st.set_page_config(page_title="RetentionAI - E-Commerce Growth Engine", page_icon="📈", layout="wide")

if "user" not in st.session_state:
    st.session_state.user = None

# --- HANDLE PAYSTACK PAYMENT VERIFICATION ---
query_params = st.query_params
ref = query_params.get("reference") or query_params.get("trxref")
if ref and st.session_state.user:
    if payments.verify_payment(ref):
        db.upgrade_to_pro(st.session_state.user["email"], ref)
        st.session_state.user["is_pro"] = True
        st.query_params.clear()
        st.success("🎉 Payment verified! Welcome to RetentionAI Pro.")

# --- SIDEBAR: ACCOUNT & UPGRADE ---
with st.sidebar:
    st.title("📈 RetentionAI")
    if st.session_state.user is None:
        tab1, tab2 = st.tabs(["Login", "Sign Up"])
        with tab1:
            email = st.text_input("Email", key="l_email")
            pwd = st.text_input("Password", type="password", key="l_pwd")
            if st.button("Login", use_container_width=True):
                user = db.authenticate_user(email, pwd)
                if user:
                    st.session_state.user = user
                    st.rerun()
                else:
                    st.error("Wrong email or password.")
        with tab2:
            r_email = st.text_input("Email", key="r_email")
            r_pwd = st.text_input("Password", type="password", key="r_pwd")
            if st.button("Create Free Account", use_container_width=True):
                if db.register_user(r_email, r_pwd):
                    st.success("Account created! Switch to Login tab.")
                else:
                    st.error("Email already exists or fields are empty.")
    else:
        u_email = st.session_state.user["email"]
        is_pro = db.check_is_pro(u_email)
        st.write(f"👤 **{u_email}**")
        st.write(f"Plan: **{'🌟 PRO' if is_pro else '🆓 FREE TIER'}**")

        if not is_pro:
            st.divider()
            st.subheader("🚀 Upgrade to Pro")
            st.write("Unlock custom CSV uploads, WhatsApp recovery links & full exports for **KES 2,000/mo** (~$15).")
            if st.button("Pay via M-Pesa / Card", type="primary", use_container_width=True):
                url, ref, err = payments.create_checkout_link(u_email, amount_kes=2000)
                if url:
                    st.markdown(f"👉 **[Click Here to Complete Payment]({url})**")
                else:
                    st.error(err)

        st.divider()
        currency = st.selectbox("Store Currency", ["KES", "USD", "EUR", "GBP", "NGN"])
        churn_days = st.slider("Churn Window (Days inactive)", 15, 120, 45)
        if st.button("Logout", use_container_width=True):
            st.session_state.user = None
            st.rerun()

# --- MAIN PAGE ---
if st.session_state.user is None:
    st.title("Stop Losing Repeat Customers & Running Out of Stock")
    st.write("Upload your store orders (Shopify, WooCommerce, Jumia, or Excel) to predict churn, generate WhatsApp win-back messages, and forecast inventory.")
    st.info("👈 **Log in or create a free account in the sidebar to try the live demo.**")
    st.stop()

is_pro = db.check_is_pro(st.session_state.user["email"])
st.title("📊 Store Retention & Inventory Intelligence")

# --- DATA UPLOAD & SMART COLUMN MAPPER ---
raw_df = None
if is_pro:
    uploaded = st.file_uploader("Upload Store Orders CSV", type=["csv"])
    if uploaded:
        temp_df = pd.read_csv(uploaded)
        st.caption("Match your CSV columns below:")
        cols = list(temp_df.columns)
        c1, c2, c3, c4, c5 = st.columns(5)
        col_date = c1.selectbox("Order Date", cols, index=0)
        col_cust = c2.selectbox("Customer ID / Phone", cols, index=min(1, len(cols)-1))
        col_prod = c3.selectbox("Product Name", cols, index=min(2, len(cols)-1))
        col_qty = c4.selectbox("Quantity", cols, index=min(3, len(cols)-1))
        col_amt = c5.selectbox("Order Amount", cols, index=min(4, len(cols)-1))

        raw_df = temp_df.rename(columns={
            col_date: "order_date",
            col_cust: "customer_id",
            col_prod: "product_name",
            col_qty: "quantity",
            col_amt: "order_amount"
        })
else:
    st.warning("🔒 **Free Preview Mode:** Showing demo store data. Upgrade to **Pro** in the sidebar to upload your own store CSV.")

if raw_df is None:
    raw_df = ml.generate_demo_data()

# --- RUN ML ENGINE ---
rfm = ml.analyze_customers(raw_df, churn_days=churn_days, currency=currency)
prod_stats, bundles_df = ml.forecast_inventory_and_bundles(raw_df)

# --- TOP KPI METRICS ---
at_risk_df = rfm[rfm["Churn_Risk_%"] >= 60].sort_values(by="Monetary", ascending=False)
rev_at_risk = at_risk_df["Monetary"].sum()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Customers", len(rfm))
m2.metric("High-Risk Customers", len(at_risk_df))
m3.metric(f"Revenue at Risk ({currency})", f"{rev_at_risk:,.0f}")
m4.metric("Top Product to Restock", prod_stats.iloc[0]["product_name"] if not prod_stats.empty else "N/A")

st.divider()

# --- TABS FOR ACTIONABLE INSIGHTS ---
tab_churn, tab_stock, tab_bundles = st.tabs([
    "🚨 Customer Win-Back & WhatsApp",
    "📦 30-Day Restock Forecast",
    "🛍️ Product Bundling Ideas"
])

with tab_churn:
    st.subheader("Customers Likely to Churn (Action Needed)")
    display_cols = ["customer_id", "Segment", "Recency", "Frequency", "Monetary", "Churn_Risk_%", "WinBack_Message"]
    st.dataframe(at_risk_df[display_cols], use_container_width=True)

    if is_pro:
        st.download_button(
            "⬇️ Download Win-Back Campaign CSV (with WhatsApp Links)",
            at_risk_df.to_csv(index=False),
            "winback_campaign.csv",
            "text/csv",
            type="primary"
        )
    else:
        st.button("🔒 Upgrade to Pro to Export CSV & WhatsApp Links", disabled=True)

with tab_stock:
    st.subheader("30-Day Inventory Restock Plan (Includes 15% Safety Buffer)")
    st.dataframe(prod_stats, use_container_width=True)

with tab_bundles:
    st.subheader("Frequently Bought Together")
    if not bundles_df.empty:
        st.dataframe(bundles_df, use_container_width=True)
    else:
        st.info("Upload multi-item orders with an `order_id` column to discover product bundles.")
