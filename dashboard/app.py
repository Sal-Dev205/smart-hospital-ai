import sys, os
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import requests

try:
    from streamlit_autorefresh import st_autorefresh
    HAS_AR = True
except ImportError:
    HAS_AR = False

BACKEND = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Smart Hospital AI", page_icon="🏥", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
html,body,[class*="css"]{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;}
.stApp{background:#060b14;color:#e2e8f0;}
[data-testid="stSidebar"]{background:#080d18!important;border-right:1px solid #1a2540;}
.kcard{background:linear-gradient(135deg,#0d1526,#131f38);border:1px solid #1a2540;border-radius:14px;padding:16px 18px;margin-bottom:8px;}
.klabel{font-size:10px;font-weight:600;letter-spacing:2px;text-transform:uppercase;color:#64748b;margin-bottom:5px;}
.kvalue{font-size:32px;font-weight:800;line-height:1.1;}
.ksub{font-size:11px;color:#475569;margin-top:4px;min-height:16px;}
.sec{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:#3b82f6;font-weight:700;margin:16px 0 8px;padding-bottom:4px;border-bottom:1px solid #1a2540;}
.badge{display:inline-block;padding:2px 9px;border-radius:999px;font-size:10px;font-weight:700;letter-spacing:1px;text-transform:uppercase;}
#MainMenu,footer,header{visibility:hidden;}
.stButton>button{background:#1d4ed8;color:#fff;border:none;border-radius:8px;font-weight:600;padding:6px 16px;}
.stButton>button:hover{background:#2563eb;}
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def _session():
    s = requests.Session()
    a = requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=8, max_retries=0)
    s.mount("http://", a); s.mount("https://", a)
    return s

def _call(path, method="get", **kw):
    try:
        r = getattr(_session(), method)(BACKEND + path, timeout=3, **kw)
        r.raise_for_status(); return r.json()
    except Exception: return None

@st.cache_data(ttl=5)
def _queue_status(): return _call("/queue/status") or {}
@st.cache_data(ttl=7)
def _queue_history(limit=60): return _call("/queue/history?limit=" + str(limit)) or []
@st.cache_data(ttl=8)
def _appointments(): return _call("/appointments") or []
@st.cache_data(ttl=8)
def _active_checkins(): return _call("/checkins/active") or {"count": 0, "patients": []}
@st.cache_data(ttl=20)
def _patients(): return _call("/patients") or []
@st.cache_data(ttl=5)
def _backend_probe():
    try: _session().get(BACKEND + "/stats", timeout=2).raise_for_status(); return True
    except: return False

def bust_cache():
    _queue_status.clear(); _queue_history.clear(); _appointments.clear()
    _active_checkins.clear(); _patients.clear(); _backend_probe.clear()

def do_write(path, method="post", **kw):
    result = _call(path, method=method, **kw)
    bust_cache(); return result

def kcard(label, value, sub, color, top=None):
    tc = top if top else color
    return ('<div class="kcard" style="border-top:3px solid ' + tc + '">'
            '<div class="klabel">' + str(label) + '</div>'
            '<div class="kvalue" style="color:' + color + '">' + str(value) + '</div>'
            '<div class="ksub">' + str(sub) + '</div></div>')

def sev_badge(sev):
    m = {"Low":("#4ade80","#052e16"),"Moderate":("#fbbf24","#451a03"),"High":("#fb923c","#431407"),"Critical":("#f87171","#450a0a")}
    c, b = m.get(sev, ("#4ade80","#052e16"))
    return '<span class="badge" style="color:' + c + ';background:' + b + ';border:1px solid ' + c + '">' + sev + '</span>'

def get_dc(d):
    if d == 0: return "#22c55e"
    if d <= 15: return "#f59e0b"
    if d <= 30: return "#f97316"
    return "#ef4444"

def fmt_dt(iso, fmt="%d/%m %H:%M"):
    if not iso: return "—"
    try: return datetime.fromisoformat(str(iso)).strftime(fmt)
    except: return "—"

_LAYOUT = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
               font_color="rgba(100,116,139,1)", margin=dict(l=0,r=0,t=8,b=0),
               yaxis=dict(gridcolor="#0d1a2e", zeroline=False), xaxis=dict(gridcolor="#0d1a2e"))
_CFG = {"displayModeBar": False}

with st.sidebar:
    st.markdown('<div style="text-align:center;padding:10px 0 16px"><div style="font-size:32px">🏥</div>'
                '<div style="font-size:14px;font-weight:700;color:#e2e8f0;margin-top:4px">Smart Hospital AI</div>'
                '<div style="font-size:9px;color:#475569;letter-spacing:2px;margin-top:2px">HYBRID QUEUE v2</div></div>',
                unsafe_allow_html=True)
    page = st.radio("", ["📊 Live Dashboard","✅ Check-In","📅 Appointments","👤 Patients","📈 Analytics"], label_visibility="collapsed")
    st.markdown("---")
    online = _backend_probe()
    st.markdown('<div style="text-align:center;font-size:12px;color:' + ("#4ade80" if online else "#f87171") + '">' +
                ("🟢 Backend Online" if online else "🔴 Backend Offline") + '</div>', unsafe_allow_html=True)
    if st.button("🔄 Refresh", use_container_width=True):
        bust_cache(); st.rerun()
    if not online:
        st.caption("Start backend:\npython run.py")

if page == "📊 Live Dashboard":
    if HAS_AR: st_autorefresh(interval=7000, key="live_ar")
    st.markdown('<h1 style="font-size:22px;font-weight:700;color:#e2e8f0;margin-bottom:0">Live Queue Dashboard</h1>'
                '<p style="color:#475569;font-size:11px;margin-top:2px">Updated: ' + datetime.now().strftime("%H:%M:%S") + '</p>',
                unsafe_allow_html=True)
    q = _queue_status(); hist = _queue_history(60); appts_raw = _appointments()
    if not q:
        st.error("Cannot reach backend. Run: python run.py"); st.stop()
    detected  = int(q.get("detected_people", 0)); checked_in = int(q.get("checked_in_patients", 0))
    companions= int(q.get("estimated_companions", 0)); active = int(q.get("active_patients", 0))
    delay     = int(q.get("delay_minutes", 0)); sev = str(q.get("severity", "Low"))
    qcolor    = str(q.get("color", "#22c55e")); dc = get_dc(delay)
    c1,c2,c3,c4,c5 = st.columns(5)
    with c1: st.markdown(kcard("Detected",   detected,    "Camera count",        qcolor),    unsafe_allow_html=True)
    with c2: st.markdown(kcard("Checked-In", checked_in,  "Actual patients",     "#60a5fa"), unsafe_allow_html=True)
    with c3: st.markdown(kcard("Companions", companions,  "Est. non-patients",   "#a78bfa"), unsafe_allow_html=True)
    with c4: st.markdown(kcard("Delay",      "+" + str(delay) + "m", sev_badge(sev), dc),   unsafe_allow_html=True)
    with c5: st.markdown(kcard("Active",     active,      "Used for delay calc", "#22d3ee"), unsafe_allow_html=True)
    col_chart, col_gauge = st.columns([3,1])
    with col_chart:
        st.markdown('<div class="sec">Queue Trend</div>', unsafe_allow_html=True)
        if hist:
            df_h = pd.DataFrame(hist); df_h["ts"] = pd.to_datetime(df_h["timestamp"])
            if "companions" not in df_h.columns: df_h["companions"] = 0
            if "checked_in" not in df_h.columns: df_h["checked_in"] = 0
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=df_h["ts"], y=df_h["detected_people"], name="Detected", mode="lines", line=dict(color="#3b82f6",width=2), fill="tozeroy", fillcolor="rgba(59,130,246,0.07)"))
            fig.add_trace(go.Scatter(x=df_h["ts"], y=df_h["checked_in"],      name="Checked-In", mode="lines", line=dict(color="#22c55e",width=2)))
            fig.add_trace(go.Scatter(x=df_h["ts"], y=df_h["companions"],      name="Companions", mode="lines", line=dict(color="#8b5cf6",width=1.5,dash="dot")))
            fig.update_layout(**_LAYOUT, height=230, legend=dict(orientation="h",y=1.15,font=dict(size=11)))
            st.plotly_chart(fig, use_container_width=True, config=_CFG)
        else: st.info("No history yet. Start: python main.py --mock")
    with col_gauge:
        st.markdown('<div class="sec">Gauge</div>', unsafe_allow_html=True)
        fig_g = go.Figure(go.Indicator(mode="gauge+number", value=active,
            title={"text":"Active","font":{"color":"#64748b","size":11}},
            gauge={"axis":{"range":[0,15],"tickcolor":"#475569","tickfont":{"size":9}},"bar":{"color":qcolor},
                   "steps":[{"range":[0,2],"color":"#052e16"},{"range":[3,5],"color":"#451a03"},{"range":[6,8],"color":"#431407"},{"range":[9,15],"color":"#450a0a"}],
                   "bgcolor":"#080d18","bordercolor":"#1a2540"},
            number={"font":{"color":qcolor,"size":40}}))
        fig_g.update_layout(paper_bgcolor="rgba(0,0,0,0)", height=220, margin=dict(l=10,r=10,t=20,b=0))
        st.plotly_chart(fig_g, use_container_width=True, config=_CFG)
    st.markdown('<div class="sec">Upcoming Appointments</div>', unsafe_allow_html=True)
    if appts_raw:
        rows = []
        for a in appts_raw[:10]:
            p = a.get("patient") or {}; eff = a.get("updated_time") or a.get("appointment_time","")
            rows.append({"Patient":p.get("name","—"),"Doctor":a.get("doctor_name","—"),"Time":fmt_dt(eff),"Delay":"+" + str(a["delay_minutes"]) + "m" if a.get("delay_minutes") else "—","Status":a.get("status","—").title()})
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else: st.info("No appointments yet.")
    st.markdown('<div class="sec">Quick Controls</div>', unsafe_allow_html=True)
    col_a, col_b, col_c = st.columns([2,1,1])
    with col_a: sim_val = st.slider("Simulate detected people", 0, 15, detected, key="sim")
    with col_b:
        st.write("")
        if st.button("📡 Push", use_container_width=True):
            r = do_write("/queue/update", method="put", json={"detected_people":sim_val,"camera_source":"demo"})
            st.success("Pushed " + str(sim_val) if r else "Failed"); st.rerun()
    with col_c:
        ci_pid = st.number_input("Patient ID", min_value=1, step=1, value=1, key="ci_quick")
        if st.button("✅ Check-In", use_container_width=True):
            r = do_write("/checkin", json={"patient_id":int(ci_pid)})
            st.success("Checked in!" if r else "Failed"); st.rerun()

elif page == "✅ Check-In":
    st.markdown('<h1 style="font-size:22px;font-weight:700;color:#e2e8f0">Patient Check-In</h1>', unsafe_allow_html=True)
    active_ci = _active_checkins(); ci_count = int(active_ci.get("count",0))
    st.markdown(kcard("Active Check-Ins", ci_count, "Currently waiting", "#4ade80"), unsafe_allow_html=True)
    patients = _patients(); appts = _appointments()
    tab_in, tab_out, tab_list = st.tabs(["➕ Check In","➖ Check Out","📋 Active List"])
    with tab_in:
        if not patients: st.warning("Register a patient first.")
        else:
            opts = {p["name"] + " (" + p["phone"] + ")": p["id"] for p in patients}
            sel = st.selectbox("Select Patient", list(opts.keys()), key="ci_sel"); pid = opts[sel]
            pat_appts = [a for a in appts if a.get("patient_id")==pid and a.get("status") in ("scheduled","updated")]
            appt_opts = {"No specific appointment": None}
            for a in pat_appts:
                t = fmt_dt(a.get("updated_time") or a.get("appointment_time",""))
                appt_opts["#" + str(a["id"]) + " " + a.get("doctor_name","?") + " @ " + t] = a["id"]
            sel_appt = st.selectbox("Link to Appointment (optional)", list(appt_opts.keys()))
            if st.button("✅ Check In Patient", use_container_width=True):
                r = do_write("/checkin", json={"patient_id":pid,"appointment_id":appt_opts[sel_appt]})
                st.success("Checked in! Position #" + str(ci_count+1) if r else "Already checked in or error."); st.rerun()
    with tab_out:
        if not patients: st.warning("No patients.")
        else:
            opts2 = {p["name"] + " (" + p["phone"] + ")": p["id"] for p in patients}
            sel2 = st.selectbox("Patient to Check Out", list(opts2.keys()), key="co_sel")
            if st.button("➖ Check Out", use_container_width=True):
                r = do_write("/checkout/" + str(opts2[sel2]))
                st.success("Checked out." if r else "No active check-in found."); st.rerun()
    with tab_list:
        pats_list = active_ci.get("patients",[])
        if pats_list:
            st.dataframe(pd.DataFrame([{"Patient ID":p["id"],"Checked In":fmt_dt(p.get("checked_in_at",""),"%H:%M:%S")} for p in pats_list]), use_container_width=True, hide_index=True)
        else: st.info("No patients checked in.")

elif page == "📅 Appointments":
    st.markdown('<h1 style="font-size:22px;font-weight:700;color:#e2e8f0">Appointments</h1>', unsafe_allow_html=True)
    tab_all, tab_book = st.tabs(["📋 All","➕ Book New"])
    with tab_all:
        appts = _appointments()
        if appts:
            rows = []
            for a in appts:
                p = a.get("patient") or {}; eff = a.get("updated_time") or a.get("appointment_time","")
                rows.append({"ID":a.get("id","—"),"Patient":p.get("name","—"),"Phone":p.get("phone","—"),"Doctor":a.get("doctor_name","—"),"Original":fmt_dt(a.get("appointment_time","")),"Effective":fmt_dt(eff),"Delay":"+" + str(a["delay_minutes"]) + "m" if a.get("delay_minutes") else "0m","Status":a.get("status","—").title()})
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            st.markdown("---")
            cid = st.number_input("Appointment ID to cancel", min_value=1, step=1, key="cancel_id")
            if st.button("❌ Cancel Appointment"):
                r = do_write("/appointments/" + str(int(cid)) + "/cancel", method="get")
                st.success("Cancelled!" if r else "Failed."); st.rerun()
        else: st.info("No appointments.")
    with tab_book:
        patients = _patients()
        if not patients: st.warning("Register a patient first.")
        else:
            opts = {p["name"] + " (" + p["phone"] + ")": p["id"] for p in patients}
            sel = st.selectbox("Patient", list(opts.keys()), key="book_sel")
            col_d, col_t = st.columns(2)
            with col_d: d = st.date_input("Date", datetime.now().date() + timedelta(days=1))
            with col_t: t = st.time_input("Time", datetime.now().replace(hour=9,minute=0).time())
            doc = st.selectbox("Doctor", ["Dr. General","Dr. Ahmed Khan — Cardiology","Dr. Sara Malik — Pediatrics","Dr. Ali Raza — Orthopedics","Dr. Fatima Noor — Neurology"])
            notes = st.text_area("Notes (optional)", height=70, key="book_notes")
            if st.button("📅 Book Appointment", use_container_width=True):
                r = do_write("/appointments", json={"patient_id":opts[sel],"doctor_name":doc,"appointment_time":datetime.combine(d,t).isoformat(),"notes":notes or None})
                if r:
                    eff = r.get("updated_time") or r.get("appointment_time","")
                    st.success("Booked! Effective: " + fmt_dt(eff, "%d/%m/%Y %H:%M") + " (+" + str(r.get("delay_minutes",0)) + "m)"); st.rerun()
                else: st.error("Failed — is backend running?")

elif page == "👤 Patients":
    st.markdown('<h1 style="font-size:22px;font-weight:700;color:#e2e8f0">Patient Registry</h1>', unsafe_allow_html=True)
    tab_list, tab_add = st.tabs(["📋 All Patients","➕ Register New"])
    with tab_list:
        pts = _patients()
        if pts:
            df_p = pd.DataFrame(pts); cols = [c for c in ["id","name","phone"] if c in df_p.columns]
            st.dataframe(df_p[cols], use_container_width=True, hide_index=True)
            st.caption("Total: " + str(len(pts)) + " patients")
        else: st.info("No patients registered.")
    with tab_add:
        name_in = st.text_input("Full Name", placeholder="Ahmed Khan")
        phone_in = st.text_input("Phone", placeholder="+923001234567")
        if st.button("➕ Register", use_container_width=True):
            if name_in.strip() and phone_in.strip():
                r = do_write("/patients", json={"name":name_in.strip(),"phone":phone_in.strip()})
                if r: st.success("Registered: " + r["name"] + " (ID:" + str(r["id"]) + ")"); st.rerun()
                else: st.error("Failed — phone may already exist.")
            else: st.warning("Name and phone required.")

elif page == "📈 Analytics":
    st.markdown('<h1 style="font-size:22px;font-weight:700;color:#e2e8f0">Analytics</h1>', unsafe_allow_html=True)
    hist = _queue_history(200); appts = _appointments()
    if not hist: st.info("No data yet. Start: python main.py --mock")
    else:
        df = pd.DataFrame(hist); df["timestamp"] = pd.to_datetime(df["timestamp"]); df["hour"] = df["timestamp"].dt.hour
        if "companions" not in df.columns: df["companions"] = 0
        if "checked_in" not in df.columns: df["checked_in"] = 0
        c1,c2 = st.columns(2)
        with c1:
            st.markdown('<div class="sec">Detection vs Check-In</div>', unsafe_allow_html=True)
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=df["timestamp"],y=df["detected_people"],name="Detected",mode="lines",line=dict(color="#3b82f6",width=2),fill="tozeroy",fillcolor="rgba(59,130,246,0.06)"))
            fig.add_trace(go.Scatter(x=df["timestamp"],y=df["checked_in"],name="Checked-In",mode="lines",line=dict(color="#22c55e",width=2)))
            fig.add_trace(go.Scatter(x=df["timestamp"],y=df["companions"],name="Companions",mode="lines",line=dict(color="#8b5cf6",width=1.5,dash="dot")))
            fig.update_layout(**_LAYOUT, height=240, legend=dict(orientation="h",y=1.15))
            st.plotly_chart(fig, use_container_width=True, config=_CFG)
        with c2:
            st.markdown('<div class="sec">Avg by Hour</div>', unsafe_allow_html=True)
            hourly = df.groupby("hour")["detected_people"].mean().reset_index(); hourly.columns = ["Hour","Avg"]
            fig2 = px.bar(hourly, x="Hour", y="Avg", color="Avg", color_continuous_scale=["#1e3a5f","#1d4ed8","#f59e0b","#ef4444"])
            fig2.update_layout(**_LAYOUT, height=240, showlegend=False, coloraxis_showscale=False)
            st.plotly_chart(fig2, use_container_width=True, config=_CFG)
        total_det = int(df["detected_people"].sum()); total_ci = int(df["checked_in"].sum()); total_comp = int(df["companions"].sum())
        ratio = round(total_comp/total_det*100,1) if total_det else 0.0
        r1,r2,r3,r4 = st.columns(4)
        with r1: st.markdown(kcard("Total Detected",   str(total_det),   "Raw camera",    "#3b82f6"), unsafe_allow_html=True)
        with r2: st.markdown(kcard("Total Checked-In", str(total_ci),    "Ground truth",  "#22c55e"), unsafe_allow_html=True)
        with r3: st.markdown(kcard("Total Companions", str(total_comp),  "Estimated",     "#a78bfa"), unsafe_allow_html=True)
        with r4: st.markdown(kcard("Companion Rate",   str(ratio) + "%", "Of detections", "#f59e0b"), unsafe_allow_html=True)
    if appts:
        st.markdown('<div class="sec">Appointment Status</div>', unsafe_allow_html=True)
        df_a = pd.DataFrame(appts); sc = df_a["status"].value_counts().reset_index(); sc.columns = ["Status","Count"]
        fig3 = px.bar(sc, x="Status", y="Count", color="Status", color_discrete_map={"scheduled":"#3b82f6","updated":"#f59e0b","completed":"#22c55e","cancelled":"#ef4444"})
        fig3.update_layout(**_LAYOUT, height=220, showlegend=False)
        st.plotly_chart(fig3, use_container_width=True, config=_CFG)
