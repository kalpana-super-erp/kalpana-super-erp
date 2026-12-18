import json
from datetime import date
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ModuleNotFoundError:
    go = None
    HAS_PLOTLY = False

st.set_page_config(
    page_title="Kalpana Super ERP — NC 7QC Suite",
    page_icon="🐟",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .erp-banner {
        background: linear-gradient(90deg, #0b4f8a 0%, #146cb8 100%);
        color: #ffffff;
        padding: 12px 18px;
        border-radius: 8px;
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 10px;
      }
      .erp-title { font-size: 17px; font-weight: 800; }
      .erp-sub { font-size: 12px; opacity: 0.92; }
      .focus-strip {
        background: #f1f5f9;
        border-left: 4px solid #0b4f8a;
        padding: 8px 12px;
        border-radius: 6px;
        font-size: 13px;
        margin-bottom: 12px;
      }
      .qc-card {
        background: #ffffff;
        border: 1px solid #dce5ef;
        border-radius: 10px;
        padding: 14px;
        margin-bottom: 14px;
      }
      .qc-head {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        border-bottom: 1px solid #eef2f6;
        padding-bottom: 8px;
        margin-bottom: 10px;
      }
      .badge {
        background: #d62839;
        color: #fff;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

DEFAULT_RECORDS = [
    {
        "Sl.No": 1,
        "Customer NC Reg NO": "CNC-01/26-27",
        "Date": "8-Aug-26",
        "Customer Name": "Roots Multiclean Pvt Ltd- Unit 2",
        "Debit Note NO": "5900001348",
        "Col 5": "28.07.2026",
        "Part Name": "928532",
        "Part Number": "850Watts 110V/100V/50Hz/60Hz CSCR W44 Motor-41156",
        "Serial NO": "26-1351",
        "Complaint Details": "Machine test failure under load condition",
        "Issue Category": "Machine Test Failure (Load)",
        "Corrective Action": "Supplier instructed to dispatch only after load test verification.",
        "Status": "CLOSED",
        "Observed OD (mm)": None,
    },
    {
        "Sl.No": 2,
        "Customer NC Reg NO": "CNC-02/26-27",
        "Date": "8-Aug-26",
        "Customer Name": "Roots Multiclean Pvt Ltd- Unit 2",
        "Debit Note NO": "5900001348",
        "Col 5": "28.07.2026",
        "Part Name": "928532",
        "Part Number": "850Watts 110V/100V/50Hz/60Hz CSCR W44 Motor-41156",
        "Serial NO": "26-1359",
        "Complaint Details": "Machine test failure under load condition",
        "Issue Category": "Machine Test Failure (Load)",
        "Corrective Action": "Supplier instructed to dispatch only after load test verification.",
        "Status": "CLOSED",
        "Observed OD (mm)": None,
    },
    {
        "Sl.No": 3,
        "Customer NC Reg NO": "CNC-03/26-27",
        "Date": "17-Aug-26",
        "Customer Name": "Roots Multiclean Pvt Ltd- Unit 2",
        "Debit Note NO": "5900001492",
        "Col 5": "12.08.2026",
        "Part Name": "553340074",
        "Part Number": "3.0HP 4P 230V/50Hz Foot Cum B14FL Motor-HPJ",
        "Serial NO": "26-5827",
        "Complaint Details": "OD 28 mm (+0.009,-0.004) Observed 28.01 to 28.03 mm",
        "Issue Category": "OD Dimensional Out-of-Spec",
        "Corrective Action": "100% inspection using Ring Gauge so OD stays within spec.",
        "Status": "CLOSED",
        "Observed OD (mm)": 28.02,
    },
]

if "nc_df" not in st.session_state:
    st.session_state.nc_df = pd.DataFrame(DEFAULT_RECORDS)

if "hidden_qc" not in st.session_state:
    st.session_state.hidden_qc = {
        "check_sheet": False,
        "pareto": False,
        "fishbone": False,
        "stratification": False,
        "histogram": False,
        "scatter": False,
        "control_chart": False,
    }


def build_nc_ribs(row: pd.Series) -> dict:
    complaint = str(row.get("Complaint Details", "")).lower()
    action = str(row.get("Corrective Action", "")).lower()
    serial = str(row.get("Serial NO", ""))

    if "od" in complaint or "dimension" in complaint or "ring gauge" in action:
        return {
            "Man": [f"Setup ({serial})", "Gauge reading"],
            "Machine": ["Grinding wear", "Spindle runout"],
            "Method": ["Ring gauge SOP", "In-process QC"],
            "Material": ["Shaft bar stock", "Heat-treat lot"],
            "Measurement": ["Micrometer drift", "Zero-set check"],
            "Environment": ["Shop temp", "Coolant temp"],
        }
    return {
        "Man": [f"Load setup ({serial})", "Test skill gap"],
        "Machine": ["Rig sensor drift", "Load test skip"],
        "Method": ["Pre-dispatch QC", "Test duration"],
        "Material": ["CSCR / winding", "Rotor/stator"],
        "Measurement": ["V/Hz/torque", "Calibration"],
        "Environment": ["Voltage sag", "Ambient temp"],
    }


def render_fish_fishbone_svg(effect_label: str, badge_label: str, ribs: dict) -> str:
    bones = [
        ("Man", "#0ea5e9", ribs.get("Man", ["Setup", "Skill"])),
        ("Machine", "#f97316", ribs.get("Machine", ["Rig drift", "Skip"])),
        ("Method", "#8b5cf6", ribs.get("Method", ["QC gate", "SOP"])),
        ("Material", "#10b981", ribs.get("Material", ["Batch", "Spec"])),
        ("Measurement", "#eab308", ribs.get("Measurement", ["Gauge", "Sensor"])),
        ("Environment", "#ec4899", ribs.get("Environment", ["Temp", "Power"])),
    ]
    top_x = [220, 430, 640]
    bot_x = [260, 470, 680]
    rib_svg = []

    for i, (name, color, items) in enumerate(bones):
        is_top = i % 2 == 0
        xs = top_x[i // 2] if is_top else bot_x[i // 2]
        xt = xs - 85
        yt = 75 if is_top else 445
        ys = 260

        rib_svg.append(
            f'<line x1="{xt}" y1="{yt}" x2="{xs}" y2="{ys}" stroke="{color}" stroke-width="6" stroke-linecap="round"/>'
        )
        rib_svg.append(
            f'<rect x="{xt - 68}" y="{yt - 24 if is_top else yt + 6}" width="136" height="24" rx="12" fill="{color}"/>'
        )
        rib_svg.append(
            f'<text x="{xt}" y="{yt - 8 if is_top else yt + 22}" text-anchor="middle" '
            f'fill="#ffffff" font-size="12" font-weight="700" font-family="Arial, sans-serif">{name}</text>'
        )

        for idx, item in enumerate(items[:2]):
            t = 0.35 + idx * 0.32
            bx = xt + (xs - xt) * t
            by = yt + (ys - yt) * t
            tx = bx - 52
            ty = by - 14 if is_top else by + 18
            rib_svg.append(f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{color}" stroke-width="2.5"/>')
            rib_svg.append(
                f'<text x="{tx - 4:.1f}" y="{ty + 4:.1f}" text-anchor="end" fill="#1e293b" '
                f'font-size="10.5" font-weight="600" font-family="Arial, sans-serif">{item[:24]}</text>'
            )

    return f"""
    <div style="width:100%; overflow-x:auto;">
      <svg viewBox="0 0 1120 520" width="100%" style="min-width:680px; height:auto; display:block;" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="fishBodyGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.24"/>
            <stop offset="50%" stop-color="#34d399" stop-opacity="0.22"/>
            <stop offset="100%" stop-color="#fbbf24" stop-opacity="0.25"/>
          </linearGradient>
          <linearGradient id="fishHeadGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#ef4444"/>
            <stop offset="100%" stop-color="#b91c1c"/>
          </linearGradient>
          <linearGradient id="fishTailGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#0284c7"/>
            <stop offset="100%" stop-color="#06b6d4"/>
          </linearGradient>
        </defs>
        <path d="M 145 260 C 90 190, 45 140, 22 155 C 48 210, 52 240, 58 260 C 52 280, 48 310, 22 365 C 45 380, 90 330, 145 260 Z"
              fill="url(#fishTailGrad)" stroke="#0369a1" stroke-width="2.5"/>
        <path d="M 380 148 Q 520 78 680 154 Z" fill="#22c55e" fill-opacity="0.35" stroke="#15803d" stroke-width="2"/>
        <path d="M 410 372 Q 535 442 665 366 Z" fill="#f59e0b" fill-opacity="0.35" stroke="#b45309" stroke-width="2"/>
        <path d="M 145 260 C 235 135, 560 112, 825 190 C 905 215, 935 240, 945 260 C 935 280, 905 305, 825 330 C 560 408, 235 385, 145 260 Z"
              fill="url(#fishBodyGrad)" stroke="#0f172a" stroke-width="2.5"/>
        <line x1="115" y1="260" x2="835" y2="260" stroke="#0f172a" stroke-width="7" stroke-linecap="round"/>
        {"".join(rib_svg)}
        <path d="M 815 186 C 915 192, 1025 214, 1092 260 C 1025 306, 915 328, 815 334 C 845 285, 845 235, 815 186 Z"
              fill="url(#fishHeadGrad)" stroke="#7f1d1d" stroke-width="2.5"/>
        <circle cx="1015" cy="240" r="14" fill="#ffffff"/>
        <circle cx="1019" cy="240" r="7" fill="#0f172a"/>
        <text x="935" y="254" text-anchor="middle" fill="#ffffff" font-size="12.5" font-weight="800" font-family="Arial, sans-serif">{effect_label[:26]}</text>
        <text x="935" y="276" text-anchor="middle" fill="#fde68a" font-size="11.5" font-weight="700" font-family="Arial, sans-serif">{badge_label[:26]}</text>
      </svg>
    </div>
    """


def build_html(title: str, df_sub: pd.DataFrame, note: str) -> bytes:
    return (
        f"<html><head><meta charset='utf-8'><title>{title}</title></head>"
        f"<body style='font-family:Arial,sans-serif;margin:20px;'><h2>{title}</h2><p>{note}</p>"
        f"{df_sub.to_html(index=False, border=1)}</body></html>"
    ).encode("utf-8")


def download_pack(key: str, label: str, df_sub: pd.DataFrame, note: str = ""):
    c1, c2 = st.columns(2)
    c1.download_button(f"⬇️ {label} (CSV)", df_sub.to_csv(index=False).encode("utf-8"), f"{key}.csv", "text/csv", key=f"c_{key}", use_container_width=True)
    c2.download_button(f"📄 {label} (HTML)", build_html(label, df_sub, note), f"{key}.html", "text/html", key=f"h_{key}", use_container_width=True)


def render_bar(x, y, title, color="#146cb8"):
    if HAS_PLOTLY:
        fig = go.Figure(go.Bar(x=x, y=y, marker_color=color))
        fig.update_layout(title=title, height=280, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.bar_chart(pd.DataFrame({"Label": x, "Value": y}).set_index("Label"))


st.markdown(
    """
    <div class="erp-banner">
      <div class="erp-title">KALPANA SUPER ERP — NC 7QC SUITE</div>
      <div class="erp-sub">Separate Page Views • No Duplicate Register</div>
    </div>
    """,
    unsafe_allow_html=True,
)

df_all = st.session_state.nc_df.copy()

top_nav, top_nc = st.columns([3, 1.4])
with top_nav:
    page = st.radio(
        "Page",
        ["1. NC Register & Priority", "2. 7 QC Tools Suite", "3. Fishbone Studio", "4. Add NC & Export"],
        horizontal=True,
        label_visibility="collapsed",
    )
with top_nc:
    nc_list = df_all["Customer NC Reg NO"].tolist()
    focus_nc = st.selectbox("Select NC No", nc_list, index=0)

focus_df = df_all[df_all["Customer NC Reg NO"] == focus_nc]
focus_row = focus_df.iloc[0]
ribs = build_nc_ribs(focus_row)

# Compact single-line context bar (NOT the register table)
st.markdown(
    f'<div class="focus-strip"><b>Selected:</b> {focus_nc} | <b>Serial:</b> {focus_row["Serial NO"]} | '
    f'<b>Category:</b> {focus_row["Issue Category"]} | <b>Status:</b> {focus_row["Status"]}</div>',
    unsafe_allow_html=True,
)

# -----------------------------
# PAGE 1: ONLY Register & Priority
# -----------------------------
if page == "1. NC Register & Priority":
    st.markdown("### 🚨 Priority Order (Edha First Pakkanum?)")
    counts = df_all["Issue Category"].value_counts()
    prio = pd.DataFrame([
        {
            "Priority": f"#{i} {'(MAJOR)' if i == 1 else ''}",
            "Issue Category": k,
            "Count": int(v),
            "Share %": round(v / len(df_all) * 100, 1),
        }
        for i, (k, v) in enumerate(counts.items(), start=1)
    ])
    st.dataframe(prio, use_container_width=True, hide_index=True)

    st.markdown("### 📋 Customer NC Register")
    st.dataframe(df_all, use_container_width=True, hide_index=True)
    download_pack("page1_register", "NC Register", df_all, f"Total records: {len(df_all)}")

# -----------------------------
# PAGE 2: ONLY 7 QC Tools for Selected NC
# -----------------------------
elif page == "2. 7 QC Tools Suite":
    h_cols = st.columns(4)
    for idx, (k, lbl) in enumerate([
        ("check_sheet", "Check Sheet"), ("pareto", "Pareto"), ("fishbone", "Fishbone"),
        ("stratification", "Stratification"), ("histogram", "Histogram"), ("scatter", "Scatter"),
        ("control_chart", "Control Chart"),
    ]):
        st.session_state.hidden_qc[k] = h_cols[idx % 4].checkbox(f"Hide {lbl}", value=st.session_state.hidden_qc[k], key=f"hc_{k}")

    if not st.session_state.hidden_qc["check_sheet"]:
        st.markdown(f'<div class="qc-card"><div class="qc-head"><b>1. Check Sheet — {focus_nc}</b><span class="badge">Selected</span></div>', unsafe_allow_html=True)
        st.dataframe(focus_df, use_container_width=True, hide_index=True)
        download_pack("qc_cs", f"Check Sheet {focus_nc}", focus_df)
        st.markdown("</div>", unsafe_allow_html=True)

    if not st.session_state.hidden_qc["pareto"]:
        st.markdown('<div class="qc-card"><div class="qc-head"><b>2. Pareto (Category Count)</b></div>', unsafe_allow_html=True)
        vc = df_all["Issue Category"].value_counts()
        render_bar(vc.index.tolist(), vc.values.tolist(), "Defect Priority", "#d62839")
        st.markdown("</div>", unsafe_allow_html=True)

    if not st.session_state.hidden_qc["fishbone"]:
        st.markdown(f'<div class="qc-card"><div class="qc-head"><b>3. Fishbone — {focus_nc}</b></div>', unsafe_allow_html=True)
        svg = render_fish_fishbone_svg(str(focus_row["Complaint Details"]), f"{focus_nc} | {focus_row['Serial NO']}", ribs)
        components.html(svg, height=540, scrolling=True)
        st.download_button("🐟 Download Fishbone SVG", svg.encode("utf-8"), f"fishbone_{focus_nc.replace('/', '_')}.svg", "image/svg+xml", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if not st.session_state.hidden_qc["stratification"]:
        st.markdown(f'<div class="qc-card"><div class="qc-head"><b>4. Stratification — {focus_row["Part Name"]}</b></div>', unsafe_allow_html=True)
        st.dataframe(focus_df[["Customer NC Reg NO", "Part Name", "Part Number", "Serial NO"]], use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if not st.session_state.hidden_qc["histogram"]:
        st.markdown('<div class="qc-card"><div class="qc-head"><b>5. Histogram (Observed OD mm)</b></div>', unsafe_allow_html=True)
        od = df_all["Observed OD (mm)"].dropna()
        st.write(f"Selected {focus_nc} OD: {focus_row['Observed OD (mm)']} | All recorded ODs: {od.tolist()}")
        st.markdown("</div>", unsafe_allow_html=True)

    if not st.session_state.hidden_qc["scatter"]:
        st.markdown('<div class="qc-card"><div class="qc-head"><b>6. Scatter (Sl.No vs OD)</b></div>', unsafe_allow_html=True)
        sc = df_all.dropna(subset=["Observed OD (mm)"])
        if len(sc):
            render_bar(sc["Customer NC Reg NO"].tolist(), sc["Observed OD (mm)"].tolist(), "Observed OD (mm)", "#0b4f8a")
        else:
            st.info("No numeric OD rows yet.")
        st.markdown("</div>", unsafe_allow_html=True)

    if not st.session_state.hidden_qc["control_chart"]:
        st.markdown('<div class="qc-card"><div class="qc-head"><b>7. Control Chart (Severity)</b></div>', unsafe_allow_html=True)
        sev = df_all.assign(Severity=df_all["Issue Category"].map(lambda x: 2 if "Load" in str(x) else 1))
        render_bar(sev["Customer NC Reg NO"].tolist(), sev["Severity"].tolist(), "Severity Index", "#0d9468")
        st.markdown("</div>", unsafe_allow_html=True)

# -----------------------------
# PAGE 3: ONLY Fishbone Studio
# -----------------------------
elif page == "3. Fishbone Studio":
    hide_fish = st.checkbox("Hide Fishbone Canvas", value=False)
    if not hide_fish:
        effect = st.text_input("Fish Head (Effect)", value=str(focus_row["Complaint Details"]))
        badge = st.text_input("Badge", value=f"{focus_nc} | {focus_row['Serial NO']}")
        custom_ribs = {}
        cols = st.columns(3)
        for idx, (k, vals) in enumerate(ribs.items()):
            raw = cols[idx % 3].text_input(k, value=", ".join(vals), key=f"f_{focus_nc}_{k}")
            custom_ribs[k] = [x.strip() for x in raw.split(",") if x.strip()]
        svg = render_fish_fishbone_svg(effect, badge, custom_ribs)
        components.html(svg, height=560, scrolling=True)
        st.download_button("🐟 Download Fishbone SVG", svg.encode("utf-8"), f"fishbone_{focus_nc.replace('/', '_')}.svg", "image/svg+xml", use_container_width=True)
        download_pack("page3_fishbone", f"Fishbone {focus_nc}", focus_df, effect)

# -----------------------------
# PAGE 4: ONLY Add NC & Export
# -----------------------------
elif page == "4. Add NC & Export":
    with st.form("add_nc_form", clear_on_submit=True):
        nc_no = st.text_input("Customer NC Reg NO", value=f"CNC-0{len(df_all)+1}/26-27")
        nc_date = st.text_input("Date", value=date.today().strftime("%d-%b-%y"))
        serial = st.text_input("Serial NO", value="26-1400")
        part_num = st.text_input("Part Number", value="850Watts CSCR W44 Motor")
        cat = st.selectbox("Issue Category", ["Machine Test Failure (Load)", "OD Dimensional Out-of-Spec", "Other Quality NC"])
        complaint = st.text_input("Complaint Details", value="Machine test failure under load condition")
        action = st.text_area("Corrective Action", value="100% inspection before dispatch.")
        status = st.selectbox("Status", ["OPEN", "CLOSED"])
        od_val = st.number_input("Observed OD (mm) (0 if N/A)", min_value=0.0, value=0.0, step=0.01)
        if st.form_submit_button("Save NC"):
            new_row = {
                "Sl.No": int(df_all["Sl.No"].max() + 1) if len(df_all) else 1,
                "Customer NC Reg NO": nc_no, "Date": nc_date,
                "Customer Name": "Roots Multiclean Pvt Ltd- Unit 2",
                "Debit Note NO": "5900001500", "Col 5": date.today().strftime("%d.%m.%Y"),
                "Part Name": "928532", "Part Number": part_num, "Serial NO": serial,
                "Complaint Details": complaint, "Issue Category": cat,
                "Corrective Action": action, "Status": status,
                "Observed OD (mm)": od_val if od_val > 0 else None,
            }
            st.session_state.nc_df = pd.concat([st.session_state.nc_df, pd.DataFrame([new_row])], ignore_index=True)
            st.success(f"Added {nc_no}")

    st.download_button("🧾 Full JSON", json.dumps(df_all.to_dict(orient="records"), indent=2).encode("utf-8"), "nc_register.json", "application/json", use_container_width=True)
    download_pack("page4_full", "Full NC Register", df_all)
