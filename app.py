from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="PhonePe Pulse | Analytics", page_icon="📱", layout="wide")

APP_DIR = Path(__file__).resolve().parent
CANDIDATES = [APP_DIR / "dataset" / "processed", APP_DIR.parent / "dataset" / "processed",
              Path.home() / "Developer" / "Projects" / "PhonePe-Pulse-Analytics" / "dataset" / "processed"]
DATA_DIR = next((p for p in CANDIDATES if p.exists()), CANDIDATES[-1])

FILES = {
    "agg_tx": "aggregated_transactions.csv", "agg_users": "aggregated_users.csv",
    "district_tx": "district_transactions.csv", "district_users": "district_users.csv",
    "top_tx": "top_transactions.csv", "top_users": "top_users.csv",
    "agg_merchants": "aggregated_merchants.csv", "map_merchants": "map_merchants.csv",
    "top_merchants": "top_merchants.csv", "year_map_merchants": "yearly_map_merchant_growth.csv",
    "year_merchants": "yearly_merchant_growth.csv", "year_top_merchants": "yearly_top_merchant_growth.csv",
    "year_users": "yearly_user_growth.csv",
}

@st.cache_data
def load_csv(name):
    p = DATA_DIR / name
    try:
        return pd.read_csv(p) if p.exists() else pd.DataFrame()
    except Exception:
        return pd.DataFrame()
D = {k: load_csv(v) for k, v in FILES.items()}

# Visual styling
st.markdown("""<style>
.block-container{padding-top:1.5rem;padding-bottom:2rem}
[data-testid='stMetric']{background:linear-gradient(135deg,#5b2c91 0%,#7d3cbd 100%);padding:17px 18px;border-radius:16px;color:white;box-shadow:0 5px 16px rgba(64,25,105,.12)}
[data-testid='stMetricLabel'],[data-testid='stMetricValue'],[data-testid='stMetricDelta']{color:white!important}
[data-testid='stMetricLabel']{font-size:14px!important}
.section-label{font-size:12px;text-transform:uppercase;letter-spacing:.12em;color:#8b5cf6;font-weight:700}
</style>""", unsafe_allow_html=True)

st.title("📱 PhonePe Pulse Analytics")
st.markdown("**India's digital payments landscape** · Interactive data exploration, trends and state comparisons")

if not DATA_DIR.exists():
    st.error(f"Processed dataset folder not found: {DATA_DIR}")
    st.stop()
loaded = [f for k,f in FILES.items() if not D[k].empty]
if not loaded:
    st.error(f"No CSV datasets found in {DATA_DIR}")
    st.stop()

base = D["district_tx"] if not D["district_tx"].empty else D["agg_tx"]
state_values = sorted(base.State.dropna().astype(str).unique()) if "State" in base else []
year_values = sorted(pd.to_numeric(base.Year, errors="coerce").dropna().astype(int).unique()) if "Year" in base else []
quarter_values = sorted(pd.to_numeric(base.Quarter, errors="coerce").dropna().astype(int).unique()) if "Quarter" in base else [1,2,3,4]
with st.sidebar:
    st.markdown("## 🎛️ Explore data")
    state = st.selectbox("State / Union Territory", ["All states"] + state_values)
    year = st.selectbox("Year", ["All years"] + year_values)
    quarter = st.selectbox("Quarter", ["All quarters"] + quarter_values)
    st.divider()
    st.caption("Data source: locally stored PhonePe Pulse processed CSVs")
    st.caption(f"{len(loaded)} of {len(FILES)} datasets loaded")
    st.caption(f"Folder: `{DATA_DIR}`")


def filt(df):
    if df.empty: return df.copy()
    x=df.copy()
    if state != "All states" and "State" in x: x=x[x.State.astype(str)==state]
    if year != "All years" and "Year" in x: x=x[pd.to_numeric(x.Year,errors="coerce")==int(year)]
    if quarter != "All quarters" and "Quarter" in x: x=x[pd.to_numeric(x.Quarter,errors="coerce")==int(quarter)]
    return x

def col(df, candidates):
    return next((c for c in df.columns if c.lower() in [z.lower() for z in candidates]), None)
def numeric(df, c): return pd.to_numeric(df[c], errors="coerce") if c and c in df else pd.Series(dtype=float)
def latest_snapshot(df, value_col):
    if df.empty or not value_col: return None, ""
    x=df.copy()
    if "Year" in x:
        x["_year"]=pd.to_numeric(x.Year,errors="coerce")
        if "Quarter" in x: x["_q"]=pd.to_numeric(x.Quarter,errors="coerce")
        else: x["_q"]=0
        if year=="All years" and quarter=="All quarters":
            maxyear=x._year.max(); x=x[x._year==maxyear]
            maxq=x._q.max(); x=x[x._q==maxq]
            label=f"Latest available · {int(maxyear)} Q{int(maxq)}" if pd.notna(maxq) else f"Latest available · {int(maxyear)}"
        else:
            label=(f"{year if year!='All years' else int(x._year.max())} " + (f"Q{quarter}" if quarter!="All quarters" else "(all quarters)"))
    else: label="Available records"
    return numeric(x,value_col).sum(), label

# KPI source filtered transaction data; user/merchant KPIs use period snapshots rather than summing snapshots over time.
tx=filt(D["district_tx"]); agg=filt(D["agg_tx"]); users=filt(D["agg_users"]); merchant=filt(D["agg_merchants"])
tx_count=col(tx,["Transaction_Count","TransactionCount"]); tx_amount=col(tx,["Transaction_Amount","TransactionAmount"])
user_count=col(users,["Registered_Users","Users"]); merchant_count=col(merchant,["Registered_Merchants","Merchant_Count","Merchants"])
# Transaction count: prefer district data for filter consistency; fallback to aggregated dataset.
transaction_total=numeric(tx,tx_count).sum() if tx_count else numeric(agg,col(agg,["Transaction_Count"])).sum()
value_total=numeric(tx,tx_amount).sum() if tx_amount else None
user_total,user_period=latest_snapshot(users,user_count)
merchant_total,merchant_period=latest_snapshot(merchant,merchant_count)

def short(n):
    if n is None or pd.isna(n): return "—"
    n=float(n)
    for unit,scale in [("T",1e12),("B",1e9),("M",1e6),("K",1e3)]:
        if abs(n)>=scale: return f"{n/scale:,.2f} {unit}"
    return f"{n:,.0f}"
def crore(n): return "—" if n is None or pd.isna(n) else f"₹{n/1e7:,.2f} Cr"

st.markdown("<div class='section-label'>Portfolio overview</div>",unsafe_allow_html=True)
k1,k2,k3,k4=st.columns(4)
k1.metric("Transactions in selection",short(transaction_total),help="Sum of transaction records within selected filters.")
k2.metric("Transaction value",crore(value_total),help="District transaction value summed within selected filters.")
k3.metric("Registered users · snapshot",short(user_total),help=f"Latest snapshot in selected period, not a sum across time. {user_period}")
k4.metric("Registered merchants · snapshot",short(merchant_total),help=f"Latest snapshot in selected period, not a sum across time. {merchant_period}")
st.caption(f"User snapshot: {user_period or 'period unavailable'}  ·  Merchant snapshot: {merchant_period or 'period unavailable'}")

# Tabs
ov, tx_tab, users_tab, merchants_tab, data_tab=st.tabs(["✨ Overview","💳 Transactions","👥 Users","🏪 Merchants","🗂️ Data & methodology"])

with ov:
    st.subheader("At a glance")
    if not tx.empty and tx_count and "Year" in tx:
        yearly=tx.groupby("Year",as_index=False)[tx_count].sum().sort_values("Year")
        fig=px.area(yearly,x="Year",y=tx_count,markers=True,title="Transaction volume over time",template="plotly_white")
        fig.update_layout(height=360,margin=dict(l=10,r=10,t=50,b=10),yaxis_title="Transaction count")
        st.plotly_chart(fig,use_container_width=True)
    left,right=st.columns(2)
    with left:
        if not tx.empty and tx_count and "State" in tx:
            rank=tx.groupby("State",as_index=False)[tx_count].sum().nlargest(10,tx_count).sort_values(tx_count)
            fig=px.bar(rank,x=tx_count,y="State",orientation="h",title="Top 10 states by transaction volume",template="plotly_white")
            fig.update_layout(height=400,margin=dict(l=10,r=10,t=50,b=10))
            st.plotly_chart(fig,use_container_width=True)
    with right:
        if not tx.empty and tx_amount and "Year" in tx:
            value=tx.groupby("Year",as_index=False)[tx_amount].sum(); value["₹ Crores"]=value[tx_amount]/1e7
            fig=px.line(value,x="Year",y="₹ Crores",markers=True,title="Transaction value trend (₹ crore)",template="plotly_white")
            fig.update_layout(height=400,margin=dict(l=10,r=10,t=50,b=10))
            st.plotly_chart(fig,use_container_width=True)
    st.markdown("#### Automated observations")
    notes=[]
    if not tx.empty and tx_count and "Year" in tx:
        y=tx.groupby("Year")[tx_count].sum().sort_index()
        if len(y)>=2:
            latest_y,prev_y=y.index[-1],y.index[-2]
            change=((y.iloc[-1]-y.iloc[-2])/y.iloc[-2]*100) if y.iloc[-2] else None
            if change is not None: notes.append(f"Transaction count changed **{change:+.1f}%** from {prev_y} to {latest_y} in the filtered dataset.")
        notes.append(f"The selected dataset includes transaction records across **{tx['Year'].nunique()} year(s)**.")
    if notes:
        for n in notes: st.markdown(f"- {n}")
    else: st.info("Select a broad time range to generate trend observations.")

with tx_tab:
    st.subheader("Transaction analytics")
    if not tx.empty:
        if tx_count and "Year" in tx:
            yearly=tx.groupby("Year",as_index=False)[tx_count].sum()
            st.plotly_chart(px.bar(yearly,x="Year",y=tx_count,title="Annual transaction count",template="plotly_white"),use_container_width=True)
        if tx_count and "Quarter" in tx and "Year" in tx:
            q=tx.groupby(["Year","Quarter"],as_index=False)[tx_count].sum(); q["Period"]=q.Year.astype(str)+" · Q"+q.Quarter.astype(str)
            st.plotly_chart(px.line(q,x="Period",y=tx_count,markers=True,title="Quarterly transaction activity",template="plotly_white"),use_container_width=True)
        a,b=st.columns(2)
        with a:
            if tx_amount and "State" in tx:
                rank=tx.groupby("State",as_index=False)[tx_amount].sum().nlargest(12,tx_amount); rank["₹ Crores"]=rank[tx_amount]/1e7
                st.plotly_chart(px.bar(rank.sort_values("₹ Crores"),x="₹ Crores",y="State",orientation="h",title="States by transaction value",template="plotly_white"),use_container_width=True)
        with b:
            if tx_count and "District" in tx:
                district=tx.groupby(["State","District"],as_index=False)[tx_count].sum().nlargest(15,tx_count)
                st.dataframe(district,hide_index=True,use_container_width=True)
    else: st.info("Transaction district dataset not found or no records match filters.")

with users_tab:
    st.subheader("Users & app engagement")
    au=filt(D["agg_users"]); du=filt(D["district_users"])
    uc=col(au,["Registered_Users","Users"]); opens=col(du,["App_Opens","AppOpens"])
    if not au.empty and uc:
        if "Year" in au:
            yr=au.groupby("Year",as_index=False)[uc].sum()
            st.plotly_chart(px.line(yr,x="Year",y=uc,markers=True,title="Registered-user records by year",template="plotly_white"),use_container_width=True)
        if "State" in au:
            sr=au.groupby("State",as_index=False)[uc].sum().nlargest(12,uc).sort_values(uc)
            st.plotly_chart(px.bar(sr,x=uc,y="State",orientation="h",title="State comparison · user records",template="plotly_white"),use_container_width=True)
    if not du.empty and opens and "Year" in du:
        app=du.groupby("Year",as_index=False)[opens].sum()
        st.plotly_chart(px.area(app,x="Year",y=opens,title="App opens over time",template="plotly_white"),use_container_width=True)
    st.caption("User and app-open records are cumulative/snapshot-style in the source. Use the selected-period snapshot KPI for latest counts; trend charts are labeled as record sums to avoid implying unique users per period.")

with merchants_tab:
    st.subheader("Merchant ecosystem")
    am=filt(D["agg_merchants"]); mm=filt(D["map_merchants"]); tm=filt(D["top_merchants"])
    mc=col(am,["Registered_Merchants","Merchant_Count","Merchants"])
    if not am.empty and mc and "Year" in am:
        yr=am.groupby("Year",as_index=False)[mc].sum()
        st.plotly_chart(px.line(yr,x="Year",y=mc,markers=True,title="Merchant registration records by year",template="plotly_white"),use_container_width=True)
    mapc=col(mm,["Merchant_Count","Registered_Merchants","Merchants"])
    if not mm.empty and mapc and "State" in mm:
        rank=mm.groupby("State",as_index=False)[mapc].sum().nlargest(12,mapc).sort_values(mapc)
        st.plotly_chart(px.bar(rank,x=mapc,y="State",orientation="h",title="Merchant records by state",template="plotly_white"),use_container_width=True)
    if not tm.empty:
        st.markdown("##### Top merchant dataset preview")
        st.dataframe(tm.head(20),hide_index=True,use_container_width=True)

with data_tab:
    st.subheader("Dataset inventory & notes")
    inventory=[{"Dataset":filename,"Rows":len(D[k]),"Columns":len(D[k].columns),"Status":"Loaded" if not D[k].empty else "Not found"} for k,filename in FILES.items()]
    st.dataframe(pd.DataFrame(inventory),hide_index=True,use_container_width=True)
    st.markdown("#### Methodology and interpretation")
    st.markdown("- Transaction totals are summed across the records selected by the sidebar filters.\n- Transaction monetary value is sourced from `district_transactions.csv`; aggregated transaction JSON does not provide monetary values.\n- Registered users and merchants are snapshot-style metrics: the KPI uses the latest available year/quarter within the selection, not a sum of snapshots across time.\n- Growth tables can contain missing first-period values when there is no prior period for comparison.\n- Values and charts are limited to the available processed source files.")
    st.markdown("#### Dataset previews")
    for key,filename in FILES.items():
        df=D[key]
        if not df.empty:
            with st.expander(filename): st.dataframe(df.head(12),hide_index=True,use_container_width=True)
    st.download_button("⬇️ Download dataset inventory CSV",pd.DataFrame(inventory).to_csv(index=False),"phonepe_dataset_inventory.csv","text/csv")

st.divider()
st.caption("PhonePe Pulse portfolio analytics · Built with Python, Pandas, Streamlit & Plotly · Local dashboard")
