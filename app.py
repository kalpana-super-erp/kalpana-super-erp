import json
import os
import re
import time
from datetime import date, datetime, timedelta
from html import escape
from io import BytesIO
from urllib.parse import quote

import pandas as pd
import streamlit as st

try:
    import gspread
    from google.oauth2.service_account import Credentials
    HAS_GSPREAD = True
except Exception:
    HAS_GSPREAD = False

try:
    import requests
    HAS_REQUESTS = True
except Exception:
    HAS_REQUESTS = False

try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    HAS_OPENPYXL = True
except Exception:
    HAS_OPENPYXL = False

st.set_page_config(
    page_title="Manufacturing ERP — Production Live",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==============================================================================
# CONFIGURATION & CONSTANTS
# ==============================================================================
DEFAULT_SHEET_ID = os.environ.get("ERP_SHEET_ID", "").strip()
DEFAULT_APPS_SCRIPT_URL = os.environ.get("ERP_APPS_SCRIPT_URL", "").strip()
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "erp_data")
os.makedirs(DATA_DIR, exist_ok=True)

ASSEMBLY_LINES = [
    "LINE A - Assembly Line A",
    "LINE B - Assembly Line B",
    "LINE C - Assembly Line C",
]

DEPARTMENTS = {
    "Live Center": [
        "__OVERALL_DASHBOARD__",
        "__DASHBOARD__",
        "__PRODUCTION_LIVE__",
        "__SO_360__",
    ],
    "Master Planning": [
        "Work_Order_Master",
        "BOM_Master",
        "Process_Master",
        "LIST OF MACHINERIES",
        "Employee_Master",
    ],
    "Production": [
        "Production_Plan",
        "Production_Actual",
    ],
    "Quality": [
        "Quality_Inspection",
        "Rejection_Log",
    ],
    "Stores": [
        "Store_Stock",
        "Material_Issue",
    ],
}

PAGE_LABELS = {
    "__OVERALL_DASHBOARD__": "Overall ERP Dashboard",
    "__DASHBOARD__": "Department Dashboard",
    "__PRODUCTION_LIVE__": "Production Live",
    "__SO_360__": "Work Order 360° View",
    "Work_Order_Master": "Work Order Master",
    "BOM_Master": "BOM Master",
    "Process_Master": "Process Master",
    "LIST OF MACHINERIES": "Machinery Master",
    "Employee_Master": "Employee Master",
    "Production_Plan": "Production Plan",
    "Production_Actual": "Production Actual",
    "Quality_Inspection": "Quality Inspection",
    "Rejection_Log": "Rejection Log",
    "Store_Stock": "Store Stock",
    "Material_Issue": "Material Issue",
}

ROLE_PRESETS = {
    "Admin": {
        "pages": list(PAGE_LABELS.keys()),
        "actions": ["view", "add", "edit", "delete", "export"],
    },
    "Planner": {
        "pages": [
            "__OVERALL_DASHBOARD__",
            "__DASHBOARD__",
            "__PRODUCTION_LIVE__",
            "__SO_360__",
            "Work_Order_Master",
            "BOM_Master",
            "Process_Master",
            "Production_Plan",
            "Store_Stock",
        ],
        "actions": ["view", "add", "edit", "export"],
    },
    "Operator": {
        "pages": [
            "__PRODUCTION_LIVE__",
            "Production_Plan",
            "Production_Actual",
            "Material_Issue",
        ],
        "actions": ["view", "add", "export"],
    },
}

DEFAULT_SCHEMAS = {
    "Work_Order_Master": [
        "WO_ID", "Date", "Part_Number", "Part_Name", "Target_Qty",
        "Process_Items", "Delivery_Date", "Status",
    ],
    "BOM_Master": [
        "BOM_ID", "Part_Number", "Item_Code", "Item_Name", "BOM_Qty", "UOM",
    ],
    "Process_Master": [
        "Process_ID", "Part_Number", "Sequence_NO", "Process_Name", "Cycle_Time_Sec",
    ],
    "LIST OF MACHINERIES": [
        "Sl_No", "Machine_Code", "Machine_Name", "Department", "Status",
    ],
    "Employee_Master": [
        "Emp_Code", "Employee_Name", "Department", "Role", "Shift",
    ],
    "Production_Plan": [
        "Plan_ID", "Date", "Work_Order_No", "Part_Number", "Part_Name",
        "Process_Name_From", "Process_Name_To", "Machine_Name",
        "Planned_Employee", "Plan_Qty",
        "Plan_Status (Normal/Contingency)", "Contingency_Reason",
    ],
    "Production_Actual": [
        "Actual_ID", "Date", "Plan_ID", "Work_Order_No", "Part_Number",
        "Machine_Name", "Operator_Name", "Actual_Qty", "Accepted_Qty",
        "Rework_Qty", "Rejection_Qty", "Remarks", "Last_Update",
    ],
    "Quality_Inspection": [
        "QC_ID", "Date", "Work_Order_No", "Part_Number", "Inspected_Qty",
        "Accepted_Qty", "Rejected_Qty", "Inspector",
    ],
    "Rejection_Log": [
        "Rej_ID", "Date", "Work_Order_No", "Part_Number", "Machine_Name",
        "Rejection_Qty", "Reason",
    ],
    "Store_Stock": [
        "Item_Code", "Item_Name", "Opening_Stock", "Received_Qty",
        "Issued_Qty", "Closing_Stock", "UOM",
    ],
    "Material_Issue": [
        "Issue_ID", "Date", "Work_Order_No", "Item_Code", "Item_Name",
        "Issued_Qty", "Issued_To",
    ],
}

# ==============================================================================
# STYLES
# ==============================================================================
st.markdown(
    """
    <style>
    .app-header {
        background: linear-gradient(90deg, #0f172a 0%, #1d4ed8 55%, #0284c7 100%);
        color: #ffffff;
        padding: 14px 18px;
        border-radius: 10px;
        margin-bottom: 12px;
        box-shadow: 0 6px 18px rgba(15, 23, 42, 0.16);
    }
    .app-header h2 { margin: 0; font-size: 1.25rem; font-weight: 900; }
    .app-header p { margin: 3px 0 0 0; font-size: 0.82rem; opacity: 0.92; }
    .screen-heading {
        font-size: 0.96rem; font-weight: 900; color: #0f172a;
        border-left: 5px solid #1d4ed8; padding-left: 10px;
        margin: 14px 0 8px 0;
    }
    .kpi-grid {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
        gap: 10px; margin: 8px 0 14px 0;
    }
    .kpi-card {
        border-radius: 10px; padding: 12px 14px; color: #ffffff;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.14);
    }
    .kpi-blue { background: linear-gradient(135deg, #1d4ed8, #0284c7); }
    .kpi-emerald { background: linear-gradient(135deg, #047857, #10b981); }
    .kpi-amber { background: linear-gradient(135deg, #b45309, #f59e0b); }
    .kpi-crimson { background: linear-gradient(135deg, #b91c1c, #ef4444); }
    .kpi-label { font-size: 0.72rem; font-weight: 800; text-transform: uppercase; opacity: 0.9; }
    .kpi-val { font-size: 1.35rem; font-weight: 900; margin: 2px 0; }
    .kpi-detail { font-size: 0.74rem; opacity: 0.92; }

    .prod-live-grid {
        display: grid; grid-template-columns: repeat(auto-fill, minmax(265px, 1fr));
        gap: 10px; margin: 8px 0 14px 0;
    }
    .machine-box {
        border-radius: 10px; padding: 11px 13px; color: #0f172a;
        background: #ffffff; border: 2px solid #cbd5e1; border-top: 6px solid #0284c7;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.10);
    }
    .machine-box.st-running {
        border-top-color: #10b981;
        background: linear-gradient(180deg, #ecfdf5 0%, #ffffff 42%);
        border-color: #6ee7b7;
    }
    .machine-box.st-alert {
        border-top-color: #ef4444;
        background: linear-gradient(180deg, #fef2f2 0%, #ffffff 42%);
        border-color: #fca5a5;
    }
    .machine-box.st-idle {
        border-top-color: #94a3b8;
        background: linear-gradient(180deg, #f8fafc 0%, #ffffff 45%);
        border-color: #cbd5e1;
    }
    .machine-box.st-line {
        border-top-color: #7c3aed;
        background: linear-gradient(180deg, #f5f3ff 0%, #ffffff 42%);
        border-color: #c4b5fd;
    }
    .mb-title {
        font-size: 0.80rem; font-weight: 900; color: #0f172a;
        margin-bottom: 4px; display: flex; justify-content: space-between;
        align-items: center; gap: 6px;
    }
    .mb-status {
        font-size: 0.62rem; font-weight: 800; padding: 2px 7px;
        border-radius: 999px; color: #ffffff; white-space: nowrap;
    }
    .mb-st-run { background: #059669; }
    .mb-st-rej { background: #dc2626; }
    .mb-st-idle { background: #64748b; }
    .mb-st-line { background: #6d28d9; }
    .mb-sub {
        font-size: 0.68rem; font-weight: 700; color: #334155;
        margin-bottom: 7px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .mb-metrics {
        display: grid; grid-template-columns: repeat(3, 1fr);
        gap: 5px; margin-bottom: 6px;
    }
    .mb-m {
        background: rgba(255,255,255,0.92); border: 1px solid #cbd5e1;
        border-radius: 6px; padding: 4px 5px; text-align: center;
    }
    .mb-m-lbl { font-size: 0.58rem; font-weight: 800; color: #475569; text-transform: uppercase; }
    .mb-m-val { font-size: 0.82rem; font-weight: 900; color: #0f172a; }
    .mb-m-val.c-plan { color: #1d4ed8; }
    .mb-m-val.c-act { color: #047857; }
    .mb-m-val.c-acc { color: #15803d; }
    .mb-m-val.c-rew { color: #b45309; }
    .mb-m-val.c-rej { color: #b91c1c; }
    .mb-m-val.c-bal { color: #6d28d9; }
    .mb-foot {
        font-size: 0.63rem; font-weight: 700; color: #475569;
        border-top: 1px dashed #cbd5e1; padding-top: 4px;
        display: flex; justify-content: space-between; gap: 6px;
    }
    .assy-banner {
        background: linear-gradient(90deg, #4c1d95 0%, #6d28d9 55%, #0284c7 100%);
        color: #ffffff; font-size: 0.84rem; font-weight: 900;
        padding: 7px 12px; border-radius: 6px; margin: 12px 0 6px 0; letter-spacing: 0.4px;
    }
    .legend-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 6px 0 10px 0; }
    .legend-chip {
        font-size: 0.72rem; font-weight: 700; padding: 3px 9px;
        border-radius: 999px; border: 1px solid #cbd5e1; background: #f8fafc; color: #0f172a;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# HELPERS & NORMALIZATION
# ==============================================================================
def normalize_text_display(val) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    return "" if s.lower() in ("nan", "none", "nat") else re.sub(r"\s+", " ", s)

def normalize_text_key(val) -> str:
    return normalize_text_display(val).lower()

def _safe_float(val, default: float = 0.0) -> float:
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return float(val) if pd.notna(val) else default
    s = re.sub(r"[^0-9.\-]", "", str(val).strip())
    if not s or s in (".", "-"):
        return default
    try:
        return float(s)
    except ValueError:
        return default

def _find_col(df: pd.DataFrame, candidates: list):
    if df is None or df.empty:
        return None
    norm_map = {re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_"): c for c in df.columns}
    for cand in candidates:
        k = re.sub(r"[^a-z0-9]+", "_", cand.strip().lower()).strip("_")
        if k in norm_map:
            return norm_map[k]
    for cand in candidates:
        k = re.sub(r"[^a-z0-9]+", "_", cand.strip().lower()).strip("_")
        for nk, orig in norm_map.items():
            if k and k in nk:
                return orig
    return None

def try_parse_date(val):
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = normalize_text_display(val)
    if not s:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s[:19], fmt).date()
        except ValueError:
            continue
    return None

def _get_fy_suffix() -> str:
    today = date.today()
    start_yr = today.year if today.month >= 4 else today.year - 1
    return f"{start_yr % 100:02d}-{(start_yr + 1) % 100:02d}"

def _extract_part_number(val: str) -> str:
    s = normalize_text_display(val)
    if " - " in s:
        return s.split(" - ", 1)[0].strip()
    return s

# ==============================================================================
# STORAGE & GOOGLE SHEETS SYNC
# ==============================================================================
def _sheet_file_path(tab_name: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", tab_name.strip())
    return os.path.join(DATA_DIR, f"{safe}.json")

def _get_gspread_client():
    if not HAS_GSPREAD:
        return None
    try:
        creds_dict = st.secrets.get("gcp_service_account")
        if not creds_dict:
            return None
        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_info(dict(creds_dict), scopes=scopes)
        return gspread.authorize(creds)
    except Exception:
        return None

def _get_sheet_id() -> str:
    try:
        sid = str(st.secrets.get("sheet_id", "")).strip()
        if sid:
            return sid
    except Exception:
        pass
    return DEFAULT_SHEET_ID

def _get_apps_script_url() -> str:
    try:
        url = str(st.secrets.get("apps_script_url", "")).strip()
        if url:
            return url
    except Exception:
        pass
    return DEFAULT_APPS_SCRIPT_URL

def _seed_sample_rows(tab_name: str) -> list:
    today_str = date.today().strftime("%d/%m/%Y")
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    seeds = {
        "Work_Order_Master": [
            {"WO_ID": "WO-001", "Date": today_str, "Part_Number": "PN-101", "Part_Name": "Gear Housing", "Target_Qty": "100", "Process_Items": "Turning, Drilling, Assembly", "Delivery_Date": (date.today() + timedelta(days=5)).strftime("%d/%m/%Y"), "Status": "Open"},
            {"WO_ID": "WO-002", "Date": today_str, "Part_Number": "PN-202", "Part_Name": "Valve Body", "Target_Qty": "60", "Process_Items": "CNC Milling, Inspection, Assembly", "Delivery_Date": (date.today() + timedelta(days=7)).strftime("%d/%m/%Y"), "Status": "Open"},
        ],
        "BOM_Master": [
            {"BOM_ID": "BOM-1", "Part_Number": "PN-101", "Item_Code": "RM-01", "Item_Name": "Alloy Billet", "BOM_Qty": "1", "UOM": "Nos"},
            {"BOM_ID": "BOM-2", "Part_Number": "PN-202", "Item_Code": "RM-02", "Item_Name": "Cast Block", "BOM_Qty": "1", "UOM": "Nos"},
        ],
        "Process_Master": [
            {"Process_ID": "PR-1", "Part_Number": "PN-101", "Sequence_NO": "1", "Process_Name": "Turning", "Cycle_Time_Sec": "45"},
            {"Process_ID": "PR-2", "Part_Number": "PN-101", "Sequence_NO": "2", "Process_Name": "Drilling", "Cycle_Time_Sec": "30"},
            {"Process_ID": "PR-3", "Part_Number": "PN-101", "Sequence_NO": "3", "Process_Name": "Assembly", "Cycle_Time_Sec": "60"},
            {"Process_ID": "PR-4", "Part_Number": "PN-202", "Sequence_NO": "1", "Process_Name": "CNC Milling", "Cycle_Time_Sec": "70"},
            {"Process_ID": "PR-5", "Part_Number": "PN-202", "Sequence_NO": "2", "Process_Name": "Inspection", "Cycle_Time_Sec": "25"},
            {"Process_ID": "PR-6", "Part_Number": "PN-202", "Sequence_NO": "3", "Process_Name": "Assembly", "Cycle_Time_Sec": "55"},
        ],
        "LIST OF MACHINERIES": [
            {"Sl_No": "1", "Machine_Code": "CNC-01", "Machine_Name": "CNC Turning Center 1", "Department": "Production", "Status": "Active"},
            {"Sl_No": "2", "Machine_Code": "VMC-02", "Machine_Name": "VMC Milling 2", "Department": "Production", "Status": "Active"},
            {"Sl_No": "3", "Machine_Code": "DRL-03", "Machine_Name": "Radial Drill 3", "Department": "Production", "Status": "Active"},
        ],
        "Employee_Master": [
            {"Emp_Code": "EMP-01", "Employee_Name": "Karthik", "Department": "Production", "Role": "Operator", "Shift": "A"},
            {"Emp_Code": "EMP-02", "Employee_Name": "Suresh", "Department": "Production", "Role": "Lead", "Shift": "A"},
        ],
        "Store_Stock": [
            {"Item_Code": "RM-01", "Item_Name": "Alloy Billet", "Opening_Stock": "500", "Received_Qty": "0", "Issued_Qty": "100", "Closing_Stock": "400", "UOM": "Nos"},
            {"Item_Code": "RM-02", "Item_Name": "Cast Block", "Opening_Stock": "300", "Received_Qty": "0", "Issued_Qty": "60", "Closing_Stock": "240", "UOM": "Nos"},
        ],
        "Production_Plan": [
            {"Plan_ID": "PP-001", "Date": today_str, "Work_Order_No": "WO-001", "Part_Number": "PN-101", "Part_Name": "Gear Housing", "Process_Name_From": "Turning", "Process_Name_To": "Drilling", "Machine_Name": "CNC-01 - CNC Turning Center 1", "Planned_Employee": "EMP-01 - Karthik", "Plan_Qty": "100", "Plan_Status (Normal/Contingency)": "Normal", "Contingency_Reason": ""},
            {"Plan_ID": "PP-002", "Date": today_str, "Work_Order_No": "WO-001", "Part_Number": "PN-101", "Part_Name": "Gear Housing", "Process_Name_From": "Drilling", "Process_Name_To": "Assembly", "Machine_Name": "LINE A - Assembly Line A", "Planned_Employee": "EMP-02 - Suresh", "Plan_Qty": "80", "Plan_Status (Normal/Contingency)": "Normal", "Contingency_Reason": ""},
        ],
        "Production_Actual": [
            {"Actual_ID": "PA-001", "Date": today_str, "Plan_ID": "PP-001", "Work_Order_No": "WO-001", "Part_Number": "PN-101", "Machine_Name": "CNC-01 - CNC Turning Center 1", "Operator_Name": "EMP-01 - Karthik", "Actual_Qty": "65", "Accepted_Qty": "60", "Rework_Qty": "3", "Rejection_Qty": "2", "Remarks": "On track", "Last_Update": now_str},
            {"Actual_ID": "PA-002", "Date": today_str, "Plan_ID": "PP-002", "Work_Order_No": "WO-001", "Part_Number": "PN-101", "Machine_Name": "LINE A - Assembly Line A", "Operator_Name": "EMP-02 - Suresh", "Actual_Qty": "40", "Accepted_Qty": "39", "Rework_Qty": "1", "Rejection_Qty": "0", "Remarks": "Line A running", "Last_Update": now_str},
        ],
    }
    return seeds.get(tab_name, [])

def save_local_rows(tab_name: str, rows: list):
    path = _sheet_file_path(tab_name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)

def load_local_rows(tab_name: str) -> list:
    path = _sheet_file_path(tab_name)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return data
        except Exception:
            pass
    seeded = _seed_sample_rows(tab_name)
    if seeded:
        save_local_rows(tab_name, seeded)
    return seeded

def pull_sheet_to_store(tab_name: str, force_refresh: bool = False) -> pd.DataFrame:
    cache_key = f"cache_df_{tab_name}"
    if not force_refresh and cache_key in st.session_state:
        return st.session_state[cache_key].copy()

    client = _get_gspread_client()
    sheet_id = _get_sheet_id()
    rows = None
    if client and sheet_id:
        try:
            sh = client.open_by_key(sheet_id)
            ws = sh.worksheet(tab_name)
            records = ws.get_all_records()
            if isinstance(records, list) and len(records) > 0:
                rows = records
                save_local_rows(tab_name, rows)
        except Exception:
            pass

    if rows is None:
        rows = load_local_rows(tab_name)

    cols = DEFAULT_SCHEMAS.get(tab_name, [])
    if rows:
        df = pd.DataFrame(rows)
        for c in cols:
            if c not in df.columns:
                df[c] = ""
    else:
        df = pd.DataFrame(columns=cols)
    st.session_state[cache_key] = df
    return df.copy()

def load_local_df(tab_name: str, auto_pull_if_missing: bool = True) -> pd.DataFrame:
    return pull_sheet_to_store(tab_name, force_refresh=False)

def push_row_to_google(tab_name: str, action: str, row_data: dict) -> dict:
    rows = load_local_rows(tab_name)
    if action == "add":
        rows.append(row_data)
    save_local_rows(tab_name, rows)
    st.session_state.pop(f"cache_df_{tab_name}", None)

    client = _get_gspread_client()
    sheet_id = _get_sheet_id()
    if client and sheet_id:
        try:
            sh = client.open_by_key(sheet_id)
            ws = sh.worksheet(tab_name)
            headers = ws.row_values(1) or DEFAULT_SCHEMAS.get(tab_name, list(row_data.keys()))
            if not ws.row_values(1):
                ws.append_row(headers)
            values = [str(row_data.get(h, "")) for h in headers]
            ws.append_row(values)
            return {"ok": True, "mode": "gspread"}
        except Exception as e:
            return {"ok": True, "mode": "local_fallback", "warning": str(e)}

    url = _get_apps_script_url()
    if url and HAS_REQUESTS:
        try:
            resp = requests.post(url, json={"tab": tab_name, "action": action, "row": row_data}, timeout=15)
            if resp.ok:
                return {"ok": True, "mode": "apps_script"}
        except Exception:
            pass
    return {"ok": True, "mode": "local"}

# ==============================================================================
# AUTH & RBAC
# ==============================================================================
def init_auth_state():
    if "role" not in st.session_state:
        st.session_state["role"] = "Admin"
    if "user_name" not in st.session_state:
        st.session_state["user_name"] = "Plant Admin"

def has_action(action: str) -> bool:
    role = st.session_state.get("role", "Admin")
    return action in ROLE_PRESETS.get(role, ROLE_PRESETS["Admin"])["actions"]

def can_access_page(page_key: str) -> bool:
    role = st.session_state.get("role", "Admin")
    return page_key in ROLE_PRESETS.get(role, ROLE_PRESETS["Admin"])["pages"]

# ==============================================================================
# DOMAIN LOOKUPS & PROCESS SEQUENCE
# ==============================================================================
def build_lookups() -> dict:
    return {
        "wo": _get_wo_records_map(),
        "machines": _get_machine_code_name_options(),
        "employees": _get_employee_code_name_options(),
    }

def _get_wo_records_map() -> dict:
    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=True)
    out = {}
    if df_wo.empty:
        return out
    id_c = _find_col(df_wo, ["wo_id", "work_order_no", "id"])
    pn_c = _find_col(df_wo, ["part_number", "part_no"])
    nm_c = _find_col(df_wo, ["part_name", "description"])
    tq_c = _find_col(df_wo, ["target_qty", "qty"])
    pr_c = _find_col(df_wo, ["process_items", "processes"])
    for _, r in df_wo.iterrows():
        wo_id = normalize_text_display(r.get(id_c, "")) if id_c else ""
        if not wo_id:
            continue
        out[wo_id] = {
            "part_number": normalize_text_display(r.get(pn_c, "")) if pn_c else "",
            "part_name": normalize_text_display(r.get(nm_c, "")) if nm_c else "",
            "target_qty": _safe_float(r.get(tq_c, 0.0), 0.0) if tq_c else 0.0,
            "process_items": normalize_text_display(r.get(pr_c, "")) if pr_c else "",
        }
    return out

def _get_process_sequence_for_part(part_number: str) -> list:
    """Part Number-ku Process_Master sheet-la ulla exact Sequence_NO padi process list return pannum."""
    pn_key = normalize_text_key(_extract_part_number(part_number))
    df_p = load_local_df("Process_Master", auto_pull_if_missing=True)
    seq_rows = []
    if not df_p.empty and pn_key:
        pn_col = _find_col(df_p, ["part_number", "part_no", "item_code"])
        seq_col = _find_col(df_p, ["sequence_no", "seq_no", "sequence", "seq"])
        name_col = _find_col(df_p, ["process_name", "process", "operation_name", "name"])
        ct_col = _find_col(df_p, ["cycle_time_sec", "cycle_time"])
        if pn_col and name_col:
            for idx, r in df_p.iterrows():
                row_pn = normalize_text_key(_extract_part_number(r.get(pn_col, "")))
                if row_pn == pn_key:
                    p_name = normalize_text_display(r.get(name_col, ""))
                    if not p_name:
                        continue
                    s_no = int(_safe_float(r.get(seq_col, idx + 1), float(idx + 1))) if seq_col else (idx + 1)
                    ct = normalize_text_display(r.get(ct_col, "")) if ct_col else ""
                    seq_rows.append({"seq": s_no, "process_name": p_name, "cycle_time": ct})
    seq_rows.sort(key=lambda x: x["seq"])
    seen, ordered = set(), []
    for item in seq_rows:
        pk = normalize_text_key(item["process_name"])
        if pk not in seen:
            seen.add(pk)
            ordered.append(item)
    return ordered

def _get_process_list_options() -> list:
    df_p = load_local_df("Process_Master", auto_pull_if_missing=True)
    opts = []
    if not df_p.empty:
        name_col = _find_col(df_p, ["process_name", "process", "name"])
        if name_col:
            for _, r in df_p.iterrows():
                nm = normalize_text_display(r.get(name_col, ""))
                if nm and nm not in opts:
                    opts.append(nm)
    return opts or ["Turning", "Drilling", "Assembly"]

def _get_machine_code_name_options() -> list:
    """LIST OF MACHINERIES + Assembly Lines (LINE A, LINE B, LINE C)."""
    df_m = load_local_df("LIST OF MACHINERIES", auto_pull_if_missing=True)
    opts = []
    if not df_m.empty:
        code_col = _find_col(df_m, ["machine_code", "code", "machine_id", "sl_no"])
        name_col = _find_col(df_m, ["machine_name", "machinery_name", "name"])
        for _, r in df_m.iterrows():
            cd = normalize_text_display(r.get(code_col, "")) if code_col else ""
            nm = normalize_text_display(r.get(name_col, "")) if name_col else ""
            lbl = f"{cd} - {nm}" if (cd and nm and not nm.lower().startswith(cd.lower())) else (cd or nm)
            if lbl and lbl not in opts:
                opts.append(lbl)
    for line in ASSEMBLY_LINES:
        if line not in opts:
            opts.append(line)
    if not opts:
        opts = ["CNC-01 - CNC Turning Center 1"] + ASSEMBLY_LINES
    return opts

def _get_employee_code_name_options() -> list:
    df_e = load_local_df("Employee_Master", auto_pull_if_missing=True)
    opts = []
    if not df_e.empty:
        code_c = _find_col(df_e, ["emp_code", "code", "id"])
        name_c = _find_col(df_e, ["employee_name", "name"])
        for _, r in df_e.iterrows():
            cd = normalize_text_display(r.get(code_c, "")) if code_c else ""
            nm = normalize_text_display(r.get(name_c, "")) if name_c else ""
            lbl = f"{cd} - {nm}" if (cd and nm) else (cd or nm)
            if lbl and lbl not in opts:
                opts.append(lbl)
    return opts or ["EMP-01 - Operator"]

def get_bom_items_for_part(part_number: str) -> list:
    pn_key = normalize_text_key(_extract_part_number(part_number))
    df_b = load_local_df("BOM_Master", auto_pull_if_missing=True)
    out = []
    if df_b.empty or not pn_key:
        return out
    pn_c = _find_col(df_b, ["part_number", "part_no"])
    ic_c = _find_col(df_b, ["item_code"])
    in_c = _find_col(df_b, ["item_name"])
    bq_c = _find_col(df_b, ["bom_qty", "qty"])
    for _, r in df_b.iterrows():
        if normalize_text_key(_extract_part_number(r.get(pn_c, ""))) == pn_key:
            out.append({
                "item_code": normalize_text_display(r.get(ic_c, "")) if ic_c else "",
                "item_name": normalize_text_display(r.get(in_c, "")) if in_c else "",
                "bom_qty": _safe_float(r.get(bq_c, 0.0), 0.0) if bq_c else 0.0,
            })
    return out

def get_store_stock_map() -> dict:
    df_s = load_local_df("Store_Stock", auto_pull_if_missing=True)
    out = {}
    if df_s.empty:
        return out
    ic_c = _find_col(df_s, ["item_code"])
    cq_c = _find_col(df_s, ["closing_stock", "stock", "qty"])
    for _, r in df_s.iterrows():
        ic = normalize_text_key(r.get(ic_c, "")) if ic_c else ""
        if ic:
            out[ic] = _safe_float(r.get(cq_c, 0.0), 0.0) if cq_c else 0.0
    return out

# ==============================================================================
# TABLE STYLING & EXPORT
# ==============================================================================
def prepare_display_dataframe(df: pd.DataFrame, lookups: dict, tab_name: str) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=DEFAULT_SCHEMAS.get(tab_name, []))
    return df.copy()

def style_erp_dataframe(df: pd.DataFrame):
    if df is None or df.empty:
        return df
    return df

def _download_table_button(label: str, df: pd.DataFrame, sheet_name: str, filename_prefix: str, key: str):
    if df is None or df.empty:
        return
    if HAS_OPENPYXL:
        wb = Workbook()
        ws = wb.active
        ws.title = sheet_name[:31]
        hdr_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        hdr_font = Font(color="FFFFFF", bold=True)
        headers = list(df.columns)
        ws.append(headers)
        for cell in ws[1]:
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for _, r in df.iterrows():
            ws.append(["" if pd.isna(v) else v for v in r.tolist()])
        buf = BytesIO()
        wb.save(buf)
        st.download_button(
            label=label,
            data=buf.getvalue(),
            file_name=f"{filename_prefix}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=key,
        )
    else:
        st.download_button(
            label=f"{label} (CSV)",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=f"{filename_prefix}.csv",
            mime="text/csv",
            key=key,
        )

def render_color_legend():
    st.markdown(
        '<div class="legend-row">'
        '<span class="legend-chip">🟢 Running / Active</span>'
        '<span class="legend-chip">🟣 Assembly Line (LINE A/B/C)</span>'
        '<span class="legend-chip">🔴 Rejection Alert</span>'
        '<span class="legend-chip">⚪ Idle</span>'
        '</div>',
        unsafe_allow_html=True,
    )

def render_colorful_screen_dashboard(df: pd.DataFrame, tab_name: str, lookups: dict):
    total_rows = 0 if df is None else len(df)
    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Module</div><div class="kpi-val">{escape(PAGE_LABELS.get(tab_name, tab_name))}</div><div class="kpi-detail">Live Sync Ready</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Total Records</div><div class="kpi-val">{total_rows}</div><div class="kpi-detail">Stored Rows</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Role</div><div class="kpi-val">{escape(st.session_state.get("role", "Admin"))}</div><div class="kpi-detail">RBAC Active</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

def render_add_edit_tabs(tab_name: str, df: pd.DataFrame, lookups: dict):
    headers = DEFAULT_SCHEMAS.get(tab_name, list(df.columns) if df is not None else [])
    if has_action("add"):
        tabs = st.tabs(["View Records", "Add New Entry"])
    else:
        tabs = st.tabs(["View Records"])
    return tabs, headers

# ==============================================================================
# DASHBOARDS & LIVE PRODUCTION PAGE
# ==============================================================================
def render_overall_dashboard(lookups: dict):
    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=True)
    df_pp = load_local_df("Production_Plan", auto_pull_if_missing=True)
    df_pa = load_local_df("Production_Actual", auto_pull_if_missing=True)
    plan_qty = sum(_safe_float(x, 0.0) for x in df_pp.get("Plan_Qty", [])) if not df_pp.empty else 0.0
    act_qty = sum(_safe_float(x, 0.0) for x in df_pa.get("Actual_Qty", [])) if not df_pa.empty else 0.0
    acc_qty = sum(_safe_float(x, 0.0) for x in df_pa.get("Accepted_Qty", [])) if not df_pa.empty else 0.0
    rej_qty = sum(_safe_float(x, 0.0) for x in df_pa.get("Rejection_Qty", [])) if not df_pa.empty else 0.0
    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Work Orders</div><div class="kpi-val">{len(df_wo)}</div><div class="kpi-detail">Total Planned WOs</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Plan vs Actual</div><div class="kpi-val">{plan_qty:g} / {act_qty:g}</div><div class="kpi-detail">Cumulative Qty</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Accepted Qty</div><div class="kpi-val">{acc_qty:g}</div><div class="kpi-detail">OK Output</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Rejection Qty</div><div class="kpi-val">{rej_qty:g}</div><div class="kpi-detail">Scrap / Reject</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.info("Tip: Open **Live Center → Production Live** for machine-wise and LINE A / LINE B / LINE C colour boxes.")

def render_department_dashboard(dept_name: str, lookups: dict):
    pages = DEPARTMENTS.get(dept_name, [])
    st.markdown(f'<div class="screen-heading">{escape(dept_name)} Summary</div>', unsafe_allow_html=True)
    for p in pages:
        if not p.startswith("__"):
            df = load_local_df(p, auto_pull_if_missing=True)
            st.write(f"- **{PAGE_LABELS.get(p, p)}**: {len(df)} records")

def render_production_live_page(lookups: dict):
    """Live Center -> Production Live: Machine-wise + LINE A / LINE B / LINE C colourful live board."""
    df_plan = load_local_df("Production_Plan", auto_pull_if_missing=True)
    df_act = load_local_df("Production_Actual", auto_pull_if_missing=True)
    all_machines = _get_machine_code_name_options()
    today_dt = date.today()

    fc1, fc2, fc3 = st.columns([2.2, 2.2, 1.6])
    sel_date = fc1.date_input("Production Date", value=today_dt, key="prod_live_date")
    view_scope = fc2.selectbox("Filter Scope", ["Selected Date (Today)", "All Dates (Live Total)"], key="prod_live_scope")
    if fc3.button("Refresh Live Data", type="primary", use_container_width=True, key="prod_live_refresh"):
        pull_sheet_to_store("Production_Plan", force_refresh=True)
        pull_sheet_to_store("Production_Actual", force_refresh=True)
        st.rerun()

    plan_by_id = {}
    machine_stats = {}
    for m in all_machines:
        machine_stats[m] = {
            "name": m, "is_line": m.startswith("LINE "),
            "plan": 0.0, "actual": 0.0, "accepted": 0.0, "rework": 0.0, "rej": 0.0,
            "last_update": "-", "active_wo": "-", "active_part": "-", "process": "-",
        }

    def _match_bucket(raw_m: str) -> str:
        nm = normalize_text_display(raw_m)
        if not nm:
            return "Unassigned"
        for k in machine_stats:
            if normalize_text_key(k) == normalize_text_key(nm):
                return k
        machine_stats[nm] = {
            "name": nm, "is_line": nm.upper().startswith("LINE "),
            "plan": 0.0, "actual": 0.0, "accepted": 0.0, "rework": 0.0, "rej": 0.0,
            "last_update": "-", "active_wo": "-", "active_part": "-", "process": "-",
        }
        return nm

    if not df_plan.empty:
        pid_c = _find_col(df_plan, ["plan_id"])
        dt_c = _find_col(df_plan, ["date"])
        wo_c = _find_col(df_plan, ["work_order_no", "wo_id"])
        pn_c = _find_col(df_plan, ["part_number"])
        pf_c = _find_col(df_plan, ["process_name_from"])
        pt_c = _find_col(df_plan, ["process_name_to"])
        mc_c = _find_col(df_plan, ["machine_name"])
        pq_c = _find_col(df_plan, ["plan_qty"])
        for _, r in df_plan.iterrows():
            pid = normalize_text_display(r.get(pid_c, "")) if pid_c else ""
            mc_raw = normalize_text_display(r.get(mc_c, "")) if mc_c else ""
            if pid:
                plan_by_id[normalize_text_key(pid)] = mc_raw
            if view_scope == "Selected Date (Today)" and dt_c:
                r_dt = try_parse_date(r.get(dt_c, ""))
                if r_dt and r_dt != sel_date:
                    continue
            bkey = _match_bucket(mc_raw)
            st_obj = machine_stats[bkey]
            st_obj["plan"] += _safe_float(r.get(pq_c, 0.0), 0.0) if pq_c else 0.0
            if wo_c and normalize_text_display(r.get(wo_c, "")):
                st_obj["active_wo"] = normalize_text_display(r.get(wo_c, ""))
            if pn_c and normalize_text_display(r.get(pn_c, "")):
                st_obj["active_part"] = normalize_text_display(r.get(pn_c, ""))
            pf = normalize_text_display(r.get(pf_c, "")) if pf_c else ""
            pt = normalize_text_display(r.get(pt_c, "")) if pt_c else ""
            if pf or pt:
                st_obj["process"] = f"{pf} → {pt}" if (pf and pt) else (pf or pt)

    if not df_act.empty:
        pid_c = _find_col(df_act, ["plan_id"])
        dt_c = _find_col(df_act, ["date"])
        mc_c = _find_col(df_act, ["machine_name"])
        aq_c = _find_col(df_act, ["actual_qty", "qty"])
        acc_c = _find_col(df_act, ["accepted_qty", "ok_qty"])
        rw_c = _find_col(df_act, ["rework_qty", "rew_qty"])
        rj_c = _find_col(df_act, ["rejection_qty", "rej_qty"])
        lu_c = _find_col(df_act, ["last_update", "updated_at", "date_time"])
        for _, r in df_act.iterrows():
            if view_scope == "Selected Date (Today)" and dt_c:
                r_dt = try_parse_date(r.get(dt_c, ""))
                if r_dt and r_dt != sel_date:
                    continue
            mc_raw = normalize_text_display(r.get(mc_c, "")) if mc_c else ""
            if not mc_raw and pid_c:
                mc_raw = plan_by_id.get(normalize_text_key(r.get(pid_c, "")), "")
            bkey = _match_bucket(mc_raw)
            st_obj = machine_stats[bkey]
            aq = _safe_float(r.get(aq_c, 0.0), 0.0) if aq_c else 0.0
            rj = _safe_float(r.get(rj_c, 0.0), 0.0) if rj_c else 0.0
            rw = _safe_float(r.get(rw_c, 0.0), 0.0) if rw_c else 0.0
            acc = _safe_float(r.get(acc_c, 0.0), 0.0) if acc_c else max(0.0, aq - rj - rw)
            st_obj["actual"] += aq
            st_obj["rej"] += rj
            st_obj["rework"] += rw
            st_obj["accepted"] += acc
            lu_val = normalize_text_display(r.get(lu_c, "")) if lu_c else ""
            st_obj["last_update"] = lu_val or (normalize_text_display(r.get(dt_c, "")) if dt_c else "-")

    tot_plan = sum(v["plan"] for v in machine_stats.values())
    tot_act = sum(v["actual"] for v in machine_stats.values())
    tot_acc = sum(v["accepted"] for v in machine_stats.values())
    tot_rew = sum(v["rework"] for v in machine_stats.values())
    tot_rej = sum(v["rej"] for v in machine_stats.values())
    ach_pct = round((tot_act / tot_plan) * 100, 1) if tot_plan > 0 else 0.0

    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Today Plan Qty</div><div class="kpi-val">{tot_plan:g}</div><div class="kpi-detail">{escape(sel_date.strftime("%d/%m/%Y"))}</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Actual / Accepted Qty</div><div class="kpi-val">{tot_act:g} / {tot_acc:g}</div><div class="kpi-detail">Achievement: {ach_pct}%</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Rework Qty</div><div class="kpi-val">{tot_rew:g}</div><div class="kpi-detail">Needs Rework</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Rejection Qty</div><div class="kpi-val">{tot_rej:g}</div><div class="kpi-detail">Quality Scrap</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    def _build_box_html(v: dict) -> str:
        bal = max(0.0, v["plan"] - v["actual"])
        if v["is_line"]:
            cls, st_cls, st_txt = "machine-box st-line", "mb-st-line", "ASSEMBLY"
        elif v["rej"] > 0:
            cls, st_cls, st_txt = "machine-box st-alert", "mb-st-rej", "REJ ALERT"
        elif v["plan"] > 0 or v["actual"] > 0:
            cls, st_cls, st_txt = "machine-box st-running", "mb-st-run", "RUNNING"
        else:
            cls, st_cls, st_txt = "machine-box st-idle", "mb-st-idle", "IDLE"
        pct = round((v["actual"] / v["plan"]) * 100, 1) if v["plan"] > 0 else 0.0
        return (
            f'<div class="{cls}">'
            f'<div class="mb-title"><span>{escape(v["name"])}</span><span class="mb-status {st_cls}">{st_txt}</span></div>'
            f'<div class="mb-sub">WO: {escape(v["active_wo"])} &bull; {escape(v["active_part"])} &bull; {escape(v["process"])}</div>'
            f'<div class="mb-metrics">'
            f'<div class="mb-m"><div class="mb-m-lbl">Plan</div><div class="mb-m-val c-plan">{v["plan"]:g}</div></div>'
            f'<div class="mb-m"><div class="mb-m-lbl">Actual</div><div class="mb-m-val c-act">{v["actual"]:g}</div></div>'
            f'<div class="mb-m"><div class="mb-m-lbl">Accepted</div><div class="mb-m-val c-acc">{v["accepted"]:g}</div></div>'
            f'<div class="mb-m"><div class="mb-m-lbl">Rework</div><div class="mb-m-val c-rew">{v["rework"]:g}</div></div>'
            f'<div class="mb-m"><div class="mb-m-lbl">Rejection</div><div class="mb-m-val c-rej">{v["rej"]:g}</div></div>'
            f'<div class="mb-m"><div class="mb-m-lbl">Pending</div><div class="mb-m-val c-bal">{bal:g}</div></div>'
            f'</div>'
            f'<div class="mb-foot"><span>Ach: <b>{pct}%</b></span><span>Last Update: <b>{escape(v["last_update"])}</b></span></div>'
            f'</div>'
        )

    st.markdown('<div class="screen-heading">Machine-Wise Live Production Status</div>', unsafe_allow_html=True)
    mach_items = [v for v in machine_stats.values() if not v["is_line"]]
    st.markdown('<div class="prod-live-grid">' + "".join(_build_box_html(v) for v in mach_items) + '</div>', unsafe_allow_html=True)

    st.markdown('<div class="assy-banner">ASSEMBLY LINES LIVE STATUS (LINE A &bull; LINE B &bull; LINE C)</div>', unsafe_allow_html=True)
    line_items = [v for v in machine_stats.values() if v["is_line"]]
    st.markdown('<div class="prod-live-grid">' + "".join(_build_box_html(v) for v in line_items) + '</div>', unsafe_allow_html=True)

    st.markdown('<div class="screen-heading">Consolidated Production &amp; Quality Sheet (All Machines &amp; Assembly Lines)</div>', unsafe_allow_html=True)
    rows = []
    for i, v in enumerate(list(machine_stats.values()), 1):
        pct = round((v["actual"] / v["plan"]) * 100, 1) if v["plan"] > 0 else 0.0
        rows.append({
            "Sl.No": i,
            "Type": "Assembly Line" if v["is_line"] else "Machine",
            "Machine / Line Name": v["name"],
            "Work Order": v["active_wo"],
            "Part Number": v["active_part"],
            "Process (From → To)": v["process"],
            "Plan Qty": v["plan"],
            "Actual Qty": v["actual"],
            "Accepted Qty": v["accepted"],
            "Rework Qty": v["rework"],
            "Rejection Qty": v["rej"],
            "Pending Qty": max(0.0, v["plan"] - v["actual"]),
            "Achievement %": f"{pct}%",
            "Last Update": v["last_update"],
            "Status": "Rejection Alert" if v["rej"] > 0 else ("Running" if (v["plan"] > 0 or v["actual"] > 0) else "Idle"),
        })
    df_live_sheet = pd.DataFrame(rows)
    if has_action("export"):
        _download_table_button("Export Production Live Sheet", df_live_sheet, "Production_Live", f"Production_Live_{sel_date}", "dl_prod_live_xlsx")
    st.dataframe(style_erp_dataframe(df_live_sheet), use_container_width=True, hide_index=True, height=380)

def render_wo_360_page(lookups: dict):
    wo_map = _get_wo_records_map()
    if not wo_map:
        st.info("No Work Orders found.")
        return
    sel_wo = st.selectbox("Select Work Order", list(wo_map.keys()), key="wo_360_sel")
    info = wo_map[sel_wo]
    st.json(info)

# ==============================================================================
# PRODUCTION PLAN & ACTUAL PAGES
# ==============================================================================
def render_production_plan_page(lookups: dict):
    tab_name = "Production_Plan"
    df_p = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_p, tab_name, lookups)
    render_color_legend()
    wo_map = _get_wo_records_map()

    tabs, headers = render_add_edit_tabs(tab_name, df_p, lookups)
    with tabs[0]:
        disp = prepare_display_dataframe(df_p, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Production Plan", disp, "Production_Plan", "Production_Plan", "dl_pp_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=380)

    if has_action("add") and headers:
        with tabs[1]:
            if not wo_map:
                st.warning("Create a Work Order in Master Planning → Work Order Master first.")
            else:
                sel_wo = st.selectbox("Work_Order_No", list(wo_map.keys()), key="pp_wo_sel")
                wo_info = wo_map[sel_wo]
                if wo_info.get("process_items"):
                    st.info(f"WO Process Items: **{wo_info['process_items']}**")

                seq_list = _get_process_sequence_for_part(wo_info["part_number"])
                if seq_list:
                    seq_display = " → ".join([f"{s['seq']}. {s['process_name']}" for s in seq_list])
                    st.success(f"Process Master Sequence for **{wo_info['part_number']}**: {seq_display}")
                    from_options = [s["process_name"] for s in seq_list]
                else:
                    st.warning(f"No Process Master sequence found for Part Number **{wo_info['part_number']}**. Showing default list.")
                    from_options = _get_process_list_options()

                c5, c6 = st.columns(2)
                proc_from = c5.selectbox("Process_Name_From (Process Master)", from_options, index=0, key=f"pp_from_{sel_wo}")
                from_idx = from_options.index(proc_from)
                to_options = from_options[from_idx:]
                proc_to = c6.selectbox("Process_Name_To (Process Master)", to_options, index=len(to_options) - 1, key=f"pp_to_{sel_wo}_{from_idx}")

                bom_items = get_bom_items_for_part(wo_info["part_number"])
                stock_map = get_store_stock_map()
                missing_bom_items = []
                for b in bom_items:
                    req = b["bom_qty"] * wo_info["target_qty"]
                    avail = stock_map.get(normalize_text_key(b["item_code"]), 0.0)
                    if avail + 1e-6 < req:
                        missing_bom_items.append(f"{b['item_code']} ({b['item_name']}) — Req: {req:g}, Stock: {avail:g}")
                accept_missing = False
                if missing_bom_items:
                    st.error("BOM Item Shortage / Missing Detected: " + "; ".join(missing_bom_items))
                    accept_missing = st.checkbox("OK / Accept missing BOM items and proceed with Production Plan", key="pp_accept_missing")

                machine_opts = _get_machine_code_name_options()
                emp_opts = _get_employee_code_name_options()

                with st.form("pp_add_form"):
                    c1, c2 = st.columns(2)
                    plan_id = c1.text_input("Plan_ID", value=f"PP-{int(time.time()) % 1000:03d}/{_get_fy_suffix()}")
                    plan_date = c2.date_input("Date", value=date.today())
                    c3, c4 = st.columns(2)
                    part_no = c3.text_input("Part_Number", value=wo_info["part_number"], disabled=True)
                    part_name = c4.text_input("Part_Name", value=wo_info["part_name"], disabled=True)
                    c7, c8 = st.columns(2)
                    machine = c7.selectbox("Machine_Name / Assembly Line", machine_opts)
                    plan_qty = c8.number_input("Plan_Qty", min_value=1.0, max_value=max(1.0, wo_info["target_qty"]), value=min(10.0, max(1.0, wo_info["target_qty"])))
                    emp = st.selectbox("Planned_Employee (Code - Employee Name)", emp_opts)
                    save_pp = st.form_submit_button("Save Entry", type="primary")
                if save_pp:
                    if missing_bom_items and not accept_missing:
                        st.error("Blocked: Accept missing BOM items override above before saving.")
                    else:
                        row_data = {
                            "Plan_ID": plan_id.strip(),
                            "Date": plan_date.strftime("%d/%m/%Y"),
                            "Work_Order_No": sel_wo,
                            "Part_Number": part_no,
                            "Part_Name": part_name,
                            "Process_Name_From": proc_from,
                            "Process_Name_To": proc_to,
                            "Machine_Name": machine,
                            "Planned_Employee": emp,
                            "Plan_Qty": str(plan_qty),
                            "Plan_Status (Normal/Contingency)": "Contingency" if missing_bom_items else "Normal",
                            "Contingency_Reason": "; ".join(missing_bom_items) if missing_bom_items else "",
                        }
                        res = push_row_to_google(tab_name, "add", row_data)
                        if res.get("ok"):
                            pull_sheet_to_store(tab_name, force_refresh=True)
                            st.success(f"Production Plan {plan_id} saved ({proc_from} → {proc_to})!")
                            st.rerun()

def render_production_actual_page(lookups: dict):
    tab_name = "Production_Actual"
    df_a = load_local_df(tab_name, auto_pull_if_missing=True)
    df_p = load_local_df("Production_Plan", auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_a, tab_name, lookups)
    render_color_legend()

    tabs, headers = render_add_edit_tabs(tab_name, df_a, lookups)
    with tabs[0]:
        disp = prepare_display_dataframe(df_a, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Production Actual", disp, "Production_Actual", "Production_Actual", "dl_pa_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=380)

    if has_action("add") and headers:
        with tabs[1]:
            plan_ids = []
            plan_map = {}
            if not df_p.empty:
                pid_c = _find_col(df_p, ["plan_id"])
                wo_c = _find_col(df_p, ["work_order_no"])
                pn_c = _find_col(df_p, ["part_number"])
                mc_c = _find_col(df_p, ["machine_name"])
                for _, r in df_p.iterrows():
                    pid = normalize_text_display(r.get(pid_c, "")) if pid_c else ""
                    if pid:
                        plan_ids.append(pid)
                        plan_map[pid] = {
                            "wo": normalize_text_display(r.get(wo_c, "")) if wo_c else "",
                            "pn": normalize_text_display(r.get(pn_c, "")) if pn_c else "",
                            "mc": normalize_text_display(r.get(mc_c, "")) if mc_c else "",
                        }
            sel_pid = st.selectbox("Plan_ID", plan_ids or ["PP-001"], key="pa_plan_sel")
            pinfo = plan_map.get(sel_pid, {"wo": "", "pn": "", "mc": _get_machine_code_name_options()[0]})
            emp_opts = _get_employee_code_name_options()
            mc_opts = _get_machine_code_name_options()
            default_mc_idx = mc_opts.index(pinfo["mc"]) if pinfo["mc"] in mc_opts else 0

            with st.form("pa_add_form"):
                c1, c2 = st.columns(2)
                act_id = c1.text_input("Actual_ID", value=f"PA-{int(time.time()) % 1000:03d}")
                act_date = c2.date_input("Date", value=date.today())
                c3, c4 = st.columns(2)
                machine = c3.selectbox("Machine_Name / Assembly Line", mc_opts, index=default_mc_idx)
                operator = c4.selectbox("Operator_Name", emp_opts)
                c5, c6, c7 = st.columns(3)
                actual_qty = c5.number_input("Actual_Qty", min_value=0.0, step=1.0, value=10.0)
                rej_qty = c6.number_input("Rejection_Qty", min_value=0.0, step=1.0, value=0.0)
                rework_qty = c7.number_input("Rework_Qty", min_value=0.0, step=1.0, value=0.0)
                accepted_qty = st.number_input("Accepted_Qty", min_value=0.0, step=1.0, value=max(0.0, actual_qty - rej_qty - rework_qty))
                remarks = st.text_input("Remarks", value="")
                save_pa = st.form_submit_button("Save Actual Entry", type="primary")
            if save_pa:
                row_data = {
                    "Actual_ID": act_id.strip(),
                    "Date": act_date.strftime("%d/%m/%Y"),
                    "Plan_ID": sel_pid,
                    "Work_Order_No": pinfo["wo"],
                    "Part_Number": pinfo["pn"],
                    "Machine_Name": machine,
                    "Operator_Name": operator,
                    "Actual_Qty": str(actual_qty),
                    "Accepted_Qty": str(accepted_qty),
                    "Rework_Qty": str(rework_qty),
                    "Rejection_Qty": str(rej_qty),
                    "Remarks": remarks.strip(),
                    "Last_Update": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                }
                res = push_row_to_google(tab_name, "add", row_data)
                if res.get("ok"):
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    st.success(f"Production Actual {act_id} saved!")
                    st.rerun()

def render_generic_master_page(tab_name: str, lookups: dict):
    df = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df, tab_name, lookups)
    tabs, headers = render_add_edit_tabs(tab_name, df, lookups)
    with tabs[0]:
        disp = prepare_display_dataframe(df, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button(f"Export {tab_name}", disp, tab_name, tab_name, f"dl_{tab_name}")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=380)
    if has_action("add") and headers:
        with tabs[1]:
            with st.form(f"add_form_{tab_name}"):
                vals = {}
                for h in headers:
                    vals[h] = st.text_input(h, value="")
                if st.form_submit_button("Save Entry", type="primary"):
                    res = push_row_to_google(tab_name, "add", vals)
                    if res.get("ok"):
                        pull_sheet_to_store(tab_name, force_refresh=True)
                        st.success(f"Saved to {tab_name}!")
                        st.rerun()

# ==============================================================================
# MAIN APP
# ==============================================================================
def main():
    init_auth_state()
    lookups = build_lookups()

    st.markdown(
        '<div class="app-header">'
        '<h2>Manufacturing ERP &bull; Live Production Control</h2>'
        '<p>Work Order → Process Master Sequence → Production Plan → Production Actual → Live Machine &amp; Assembly Line Board</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.markdown("### Role & User")
        role_sel = st.selectbox("Role", list(ROLE_PRESETS.keys()), index=list(ROLE_PRESETS.keys()).index(st.session_state["role"]))
        st.session_state["role"] = role_sel

        avail_depts = [d for d, pages in DEPARTMENTS.items() if any(can_access_page(p) for p in pages)]
        dept_sel = st.selectbox("Department", avail_depts, key="dept_sel")
        dept_pages = [p for p in DEPARTMENTS[dept_sel] if can_access_page(p)]
        page_sel = st.radio("Screen", dept_pages, format_func=lambda k: PAGE_LABELS.get(k, k), key="page_sel")

        st.divider()
        if st.button("Sync All Sheets Now", use_container_width=True):
            for t in DEFAULT_SCHEMAS.keys():
                pull_sheet_to_store(t, force_refresh=True)
            st.success("Synced!")
            st.rerun()

    if page_sel == "__OVERALL_DASHBOARD__":
        render_overall_dashboard(lookups)
    elif page_sel == "__DASHBOARD__":
        render_department_dashboard(dept_sel, lookups)
    elif page_sel == "__PRODUCTION_LIVE__":
        render_production_live_page(lookups)
    elif page_sel == "__SO_360__":
        render_wo_360_page(lookups)
    elif page_sel == "Production_Plan":
        render_production_plan_page(lookups)
    elif page_sel == "Production_Actual":
        render_production_actual_page(lookups)
    else:
        render_generic_master_page(page_sel, lookups)

if __name__ == "__main__":
    main()
