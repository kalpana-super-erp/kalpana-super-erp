import hashlib
import hmac
import io
import json
import re
import time
import uuid
import zipfile
from datetime import date, datetime
from urllib.parse import quote
from xml.sax.saxutils import escape

import pandas as pd
import requests
import streamlit as st
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(
    page_title="Kalpana Super ERP",
    page_icon="K",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ================= CONFIGURATION =================
def _get_secret(key: str, default: str) -> str:
    try:
        if "erp" in st.secrets and key in st.secrets["erp"]:
            return str(st.secrets["erp"][key])
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


WEB_APP_URL = _get_secret(
    "WEB_APP_URL",
    "https://script.google.com/macros/s/AKfycbwiOvBxU1QfLDBxul390WTcZkBrzP_lAT_MsTv3__LnlF-erzAGyFC3XClFNPIkesvkzA/exec",
)
SECRET_KEY = _get_secret("SECRET_KEY", "SUPERAPP2026")
AUTO_SYNC_SECONDS = 60
USERS_SHEET_TAB = "Users_Auth"
AUDIT_SHEET_TAB = "Audit_Log"

ALL_ACTIONS = [
    "view",
    "add",
    "edit",
    "delete",
    "approve",
    "export",
    "bulk_import",
    "view_costs",
    "auto_sync",
    "manage_app",
]
# =================================================

DEPARTMENTS = {
    "Live Center": ["__OVERALL_DASHBOARD__", "__DASHBOARD__", "__SO_360__"],
    "Masters": [
        "Customer_Master",
        "Items_Master",
        "Motor_Master",
        "Supplier Master",
        "Process_Master",
        "LIST OF MACHINERIES",
        "Employee_Master",
        "Quality_Objectives_Master",
        "Quality_Objectives_History",
    ],
    "Design": [
        "BOM_Header",
        "ENGINEERING CHANGE REQUEST",
        "ECR_Affected_Items",
        "ECR_Sub_Items",
    ],
    "Sales & Dispatch": [
        "SO_Master",
        "Invoice_Master",
        "History",
    ],
    "Store": [
        "GRN_Master",
        "Shortage_Master",
        "Inward_Master",
        "Inward_Items",
        "Stock_Adjustment_Master",
    ],
    "Purchase": [
        "PO_Master",
        "PO_Items",
        "Purchase_Master",
    ],
    "Production": [
        "Work_Order_Master",
        "WO_Material_Issue",
        "Job_Order_Master",
        "Job_Work_DC",
        "Production_Plan",
        "Production_Actual",
    ],
    "Quality": [
        "Customer NC Register",
        "CAPA_Log",
        "QA_Inward_Inspection",
        "QA_Inprocess_Inspection",
        "QA_Final_Inspection",
    ],
    "Maintenance": [
        "Breakdown Register",
    ],
    "HR": [
        "__PERFORMANCE_CARD__",
        "Manpower Requirments",
        "Leave_Requests",
        "Kaizen_Master",
        "Kaizen_Approval",
        "MoM_Master",
        "MoM_Attendees",
        "Projects_Master",
        "Project_Time_Plan",
        "Employee_Tasks",
    ],
    "Manage App": [
        "__MANAGE_APP__",
        "__EMPLOYEE_PERMISSIONS__",
    ],
}

ALL_DEPT_NAMES = list(DEPARTMENTS.keys())
ALL_PAGE_CODES = [p for pages in DEPARTMENTS.values() for p in pages]

ROLE_PRESETS = {
    "Admin": {
        "departments": ALL_DEPT_NAMES,
        "pages": ALL_PAGE_CODES,
        "actions": list(ALL_ACTIONS),
    },
    "Manager": {
        "departments": [d for d in ALL_DEPT_NAMES if d != "Manage App"],
        "pages": [p for p in ALL_PAGE_CODES if not p.startswith("__MANAGE") and not p.startswith("__EMPLOYEE_PERMISSIONS")],
        "actions": ["view", "add", "edit", "delete", "approve", "export", "bulk_import", "view_costs", "auto_sync"],
    },
    "Operator": {
        "departments": ["Live Center", "Sales & Dispatch", "Store", "Purchase", "Production", "Quality", "Maintenance"],
        "pages": [
            "__DASHBOARD__", "__SO_360__", "SO_Master", "GRN_Master", "Shortage_Master",
            "Inward_Master", "PO_Master", "Work_Order_Master", "Job_Work_DC",
            "Production_Actual", "Customer NC Register", "CAPA_Log", "Breakdown Register",
        ],
        "actions": ["view", "add", "edit", "auto_sync"],
    },
    "Viewer": {
        "departments": ["Live Center", "Sales & Dispatch", "Quality", "HR"],
        "pages": ["__OVERALL_DASHBOARD__", "__DASHBOARD__", "__SO_360__", "SO_Master", "Customer NC Register", "__PERFORMANCE_CARD__"],
        "actions": ["view", "export"],
    },
}

PAGE_LABELS = {
    "__OVERALL_DASHBOARD__": "Overall Dashboard",
    "__DASHBOARD__": "Live Sale Order",
    "__SO_360__": "360 Order Tracker",
    "__PERFORMANCE_CARD__": "Performance Card",
    "__MANAGE_APP__": "Manage App Console",
    "__EMPLOYEE_PERMISSIONS__": "Employee Permissions",
    "SO_Master": "Sale Order",
    "Invoice_Master": "Invoice",
    "GRN_Master": "GRN",
    "Shortage_Master": "Shortage",
    "Purchase_Master": "Purchase",
    "Job_Work_DC": "Job Work DC",
    "MoM_Master": "MoM",
}

MASTER_TABS_PRELOAD = [
    "Customer_Master",
    "Items_Master",
    "Motor_Master",
    "Supplier Master",
    "Employee_Master",
]

PROFESSIONAL_COLUMN_MAP = {
    "id": "Sl.No",
    "so_number": "Sale Order Number",
    "customer_name": "Customer Name",
    "overall_status": "Overall Status",
    "status": "Status",
    "delivery_bucket": "Delivery Category",
}

st.markdown(
    """
    <style>
    [data-testid="stHeader"] { background: transparent !important; height: 0px !important; min-height: 0px !important; }
    [data-testid="stToolbar"], [data-testid="stDecoration"] { display: none !important; }
    .block-container { padding-top: 0.45rem !important; padding-bottom: 1.4rem !important; max-width: 99.5% !important; font-size: 0.82rem !important; }
    .erp-banner {
        background: linear-gradient(90deg, #091e3a 0%, #163a70 55%, #0284c7 100%);
        color: #ffffff; padding: 9px 15px; border-radius: 7px; margin-bottom: 7px;
        border-bottom: 3px solid #38bdf8; box-shadow: 0 3px 10px rgba(9, 30, 58, 0.22);
        display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 6px;
    }
    .erp-banner-title { font-size: 1.05rem; font-weight: 800; letter-spacing: 0.5px; color: #ffffff; }
    .erp-banner-sub { font-size: 0.72rem; color: #e0f2fe; font-weight: 500; }
    .freedom-menubar {
        position: relative; z-index: 999;
        background: linear-gradient(180deg, #f8fafc 0%, #e2e8f0 100%);
        border: 1px solid #94a3b8; border-left: 4px solid #1d4ed8; border-radius: 6px;
        padding: 4px 8px; margin-bottom: 8px; display: flex; flex-wrap: wrap; gap: 4px;
    }
    .dept-hover-item { position: relative; display: inline-block; }
    .dept-trigger {
        display: inline-block; padding: 5px 10px; font-size: 0.75rem; font-weight: 700;
        color: #0f172a; background: #ffffff; border: 1px solid #cbd5e1; border-radius: 4px; cursor: pointer;
    }
    .dept-trigger.active-dept { background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%); color: #ffffff; border-color: #1d4ed8; }
    .dept-hover-item:hover .dept-trigger { background: linear-gradient(135deg, #0f766e 0%, #0284c7 100%); color: #ffffff; border-color: #0f766e; }
    .dept-submenu {
        display: none; position: absolute; top: 100%; left: 0; min-width: 245px; max-height: 360px;
        overflow-y: auto; background: #ffffff; border: 1px solid #64748b; border-top: 3px solid #0284c7;
        border-radius: 0 6px 6px 6px; box-shadow: 0 10px 24px rgba(15, 23, 42, 0.20); z-index: 1000; padding: 4px 0;
    }
    .dept-hover-item:hover .dept-submenu { display: block; }
    .dept-sublink {
        display: block; padding: 6px 12px; font-size: 0.74rem; font-weight: 600;
        color: #1e293b !important; text-decoration: none !important; border-bottom: 1px solid #f1f5f9;
    }
    .dept-sublink:hover { background: #e0f2fe; color: #0369a1 !important; padding-left: 15px; }
    .dept-sublink.active-page { background: #dbeafe; color: #1d4ed8 !important; font-weight: 700; }
    .erp-toolbar {
        background: linear-gradient(180deg, #eff6ff 0%, #dbeafe 100%);
        border: 1px solid #93c5fd; border-left: 4px solid #0284c7; border-radius: 6px; padding: 5px 10px; margin: 6px 0 8px 0;
    }
    .erp-screen-title { font-size: 0.84rem; font-weight: 700; color: #0f172a; text-transform: uppercase; padding-top: 6px; }
    .screen-heading {
        font-size: 0.86rem; font-weight: 800; color: #1e3a8a; border-left: 4px solid #2563eb;
        background: #f8fafc; padding: 6px 10px; border-radius: 0 5px 5px 0; margin: 8px 0 8px 0;
    }
    .login-box {
        max-width: 460px; margin: 28px auto; background: #ffffff; border: 1px solid #cbd5e1;
        border-top: 5px solid #1d4ed8; border-radius: 12px; padding: 22px 24px;
        box-shadow: 0 12px 28px rgba(15, 23, 42, 0.14);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ================= AUTH, SIGNED TOKEN, PERMISSIONS & AUDIT =================
def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def _sign_session_token(username: str, pw_hash: str) -> str:
    payload = f"{username}:{pw_hash[:16]}"
    sig = hmac.new(SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{username}.{sig}"


def _verify_session_token(token: str, users_db: dict) -> str:
    if not token or "." not in token:
        return ""
    username, sig = token.rsplit(".", 1)
    rec = users_db.get(username)
    if not rec or not rec.get("active", True):
        return ""
    expected_payload = f"{username}:{rec.get('pw_hash', '')[:16]}"
    expected_sig = hmac.new(SECRET_KEY.encode("utf-8"), expected_payload.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return username if hmac.compare_digest(sig, expected_sig) else ""


def _default_users_db() -> dict:
    presets = [
        ("admin", "System Administrator", "Admin", "Kalpana@2026", "kalpana_admin_salt_2026"),
        ("manager", "Plant Manager", "Manager", "Mgr@2026", "kalpana_mgr_salt_2026"),
        ("operator", "Shopfloor Operator", "Operator", "Op@2026", "kalpana_op_salt_2026"),
        ("viewer", "Read-Only Viewer", "Viewer", "View@2026", "kalpana_view_salt_2026"),
    ]
    db = {}
    for uname, name, role, pw, salt in presets:
        p = ROLE_PRESETS[role]
        db[uname] = {
            "emp_id": "",
            "emp_name": name,
            "name": name,
            "role": role,
            "active": True,
            "salt": salt,
            "pw_hash": _hash_password(pw, salt),
            "departments": list(p["departments"]),
            "pages": list(p["pages"]),
            "actions": list(p["actions"]),
        }
    return db


def init_auth_and_audit():
    if "users_db" not in st.session_state:
        db = _default_users_db()
        try:
            if "auth_users" in st.secrets:
                for uname, ucfg in st.secrets["auth_users"].items():
                    uk = str(uname).strip().lower()
                    role = str(ucfg.get("role", "Viewer"))
                    preset = ROLE_PRESETS.get(role, ROLE_PRESETS["Viewer"])
                    salt = str(ucfg.get("salt", f"secret_{uk}_salt"))
                    pw_hash = str(ucfg.get("pw_hash", ""))
                    if not pw_hash and ucfg.get("password"):
                        pw_hash = _hash_password(str(ucfg["password"]), salt)
                    db[uk] = {
                        "emp_id": str(ucfg.get("emp_id", "")),
                        "emp_name": str(ucfg.get("name", uk.title())),
                        "name": str(ucfg.get("name", uk.title())),
                        "role": role,
                        "active": bool(ucfg.get("active", True)),
                        "salt": salt,
                        "pw_hash": pw_hash,
                        "departments": list(ucfg.get("departments", preset["departments"])),
                        "pages": list(ucfg.get("pages", preset["pages"])),
                        "actions": list(ucfg.get("actions", preset["actions"])),
                    }
        except Exception:
            pass
        st.session_state["users_db"] = db

    if "auth_user" not in st.session_state:
        st.session_state["auth_user"] = None
    if "audit_logs" not in st.session_state:
        st.session_state["audit_logs"] = []


def _sync_user_session(username: str):
    rec = st.session_state["users_db"][username]
    st.session_state["auth_user"] = {
        "username": username,
        "emp_id": rec.get("emp_id", ""),
        "name": rec.get("name", username),
        "role": rec.get("role", "Viewer"),
        "departments": list(rec.get("departments", [])),
        "pages": list(rec.get("pages", [])),
        "actions": list(rec.get("actions", [])),
    }
    st.query_params["auth"] = _sign_session_token(username, rec.get("pw_hash", ""))


def log_audit(event: str, detail: str, sheet: str = ""):
    user = st.session_state.get("auth_user") or {}
    logs = st.session_state.get("audit_logs", [])
    logs.insert(0, {
        "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "user": user.get("username", "anonymous"),
        "role": user.get("role", "-"),
        "event": event,
        "sheet": sheet,
        "detail": detail,
    })
    st.session_state["audit_logs"] = logs[:500]


def has_action(action_name: str) -> bool:
    user = st.session_state.get("auth_user") or {}
    if user.get("role") == "Admin":
        return True
    return action_name in (user.get("actions") or [])


def can_access_page(dept_name: str, page_code: str) -> bool:
    user = st.session_state.get("auth_user") or {}
    if not user:
        return False
    if user.get("role") == "Admin":
        return True
    if page_code in ("__MANAGE_APP__", "__EMPLOYEE_PERMISSIONS__") and not has_action("manage_app"):
        return False
    return (dept_name in set(user.get("departments") or [])) and (page_code in set(user.get("pages") or []))


def render_login_gate():
    init_auth_and_audit()
    users_db = st.session_state["users_db"]

    # Restore session silently via signed query param (never re-prompts during work)
    if not st.session_state.get("auth_user"):
        token = str(st.query_params.get("auth", "") or "")
        verified_user = _verify_session_token(token, users_db)
        if verified_user:
            _sync_user_session(verified_user)
            return

    if st.session_state.get("auth_user"):
        return

    st.markdown(
        '<div class="erp-banner"><div class="erp-banner-title">KALPANA SUPER ERP</div>'
        '<div class="erp-banner-sub">Single Sign-In &bull; Employee Permissions &bull; Manage App</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="login-box">', unsafe_allow_html=True)
    st.markdown("### Sign In to ERP")
    st.caption("Login pannumbothu mattum username & password kekkum.")

    with st.form("erp_login_form", clear_on_submit=False):
        username = st.text_input("Username", placeholder="e.g. admin").strip().lower()
        password = st.text_input("Password", type="password", placeholder="Enter password")
        submitted = st.form_submit_button("Login", type="primary", use_container_width=True)

    if submitted:
        rec = users_db.get(username)
        expected = _hash_password(password, rec.get("salt", "")) if rec else ""
        if rec and rec.get("active", True) and rec.get("pw_hash") and expected == rec.get("pw_hash"):
            _sync_user_session(username)
            depts = st.session_state["auth_user"]["departments"]
            st.session_state["active_dept"] = "Live Center" if "Live Center" in depts else (depts[0] if depts else "Manage App")
            log_audit("LOGIN_SUCCESS", f"Signed in as {rec.get('role')}")
            st.rerun()
        else:
            log_audit("LOGIN_FAILED", f"Failed login attempt for '{username}'")
            st.error("Invalid username, password, or inactive account.")

    st.markdown("</div>", unsafe_allow_html=True)
    st.stop()


# ================= HELPERS & GOOGLE SHEET SYNC =================
def normalize_text_display(val) -> str:
    return " ".join(str(val or "").split()).strip()


def to_col_name(header: str, idx: int) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", str(header).strip().lower()).strip("_") or f"col_{idx + 1}"
    if clean[0].isdigit():
        clean = f"c_{clean}"
    return clean[:60]


def normalize_display_date(val: str) -> str:
    s = (val or "").strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s[:19], fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return s


@st.cache_data(ttl=120, show_spinner=False)
def cached_fetch_tabs():
    resp = requests.get(WEB_APP_URL, params={"key": SECRET_KEY}, timeout=15, verify=False)
    res = resp.json()
    return res.get("sheets", []) if res.get("ok") else []


@st.cache_data(ttl=120, show_spinner=False)
def cached_fetch_sheet_rows(tab_name: str, cache_bust: int = 0):
    resp = requests.get(WEB_APP_URL, params={"key": SECRET_KEY, "sheet": tab_name}, timeout=25, verify=False)
    res = resp.json()
    if not res.get("ok"):
        raise RuntimeError(res.get("error", f"Failed to sync {tab_name}"))
    return res.get("rows", [])


def pull_sheet_to_store(tab_name: str, force_refresh: bool = False):
    bust = int(st.session_state.get("cache_bust", 0))
    if force_refresh:
        bust += 1
        st.session_state["cache_bust"] = bust
    rows = cached_fetch_sheet_rows(tab_name, bust)
    if not rows:
        st.session_state[f"headers_{tab_name}"] = []
        st.session_state[f"mem_df_{tab_name}"] = pd.DataFrame(columns=["id"])
        return 0, []
    raw_headers, data_rows = rows[0], rows[1:]
    seen, col_names = {}, []
    for i, h in enumerate(raw_headers):
        base = to_col_name(h, i)
        cnt = seen.get(base, 0) + 1
        seen[base] = cnt
        col_names.append(base if cnt == 1 else f"{base}_{cnt}")
    records, row_num = [], 1
    for r in data_rows:
        vals = [normalize_display_date(str(r[i]).strip()) if (i < len(r) and "date" in col_names[i]) else (str(r[i]).strip() if i < len(r) else "") for i in range(len(col_names))]
        if any(vals):
            rec = {"id": str(row_num)}
            for c_i, c_name in enumerate(col_names):
                rec[c_name] = vals[c_i]
            records.append(rec)
            row_num += 1
    st.session_state[f"mem_df_{tab_name}"] = pd.DataFrame(records) if records else pd.DataFrame(columns=["id"] + col_names)
    st.session_state[f"headers_{tab_name}"] = raw_headers
    return len(records), raw_headers


def load_local_df(tab_name: str, auto_pull_if_missing: bool = True) -> pd.DataFrame:
    mem_key = f"mem_df_{tab_name}"
    if mem_key in st.session_state and not st.session_state[mem_key].empty:
        return st.session_state[mem_key]
    if auto_pull_if_missing:
        try:
            pull_sheet_to_store(tab_name)
            return st.session_state.get(mem_key, pd.DataFrame())
        except Exception:
            return pd.DataFrame()
    return st.session_state.get(mem_key, pd.DataFrame())


def get_employees_from_master() -> list:
    df_emp = load_local_df("Employee_Master", auto_pull_if_missing=True)
    employees = []
    if not df_emp.empty:
        name_col = next((c for c in df_emp.columns if "name" in c or "employee" in c), df_emp.columns[0])
        id_col = next((c for c in df_emp.columns if c in ("emp_id", "employee_id", "id", "code", "emp_code")), None)
        dept_col = next((c for c in df_emp.columns if "dept" in c or "department" in c), None)
        for _, r in df_emp.iterrows():
            nm = normalize_text_display(r.get(name_col, ""))
            if not nm:
                continue
            eid = normalize_text_display(r.get(id_col, "")) if id_col else ""
            dept = normalize_text_display(r.get(dept_col, "")) if dept_col else ""
            suggested_user = re.sub(r"[^a-z0-9]+", "_", nm.lower()).strip("_")
            employees.append({"emp_id": eid, "name": nm, "dept": dept, "suggested_user": suggested_user})
    return employees


def push_row_to_google(tab_name: str, action: str, data: dict, row_number: int = None):
    payload = {"key": SECRET_KEY, "action": action, "sheet": tab_name, "data": data}
    if row_number is not None:
        payload["rowNumber"] = row_number
    res = requests.post(WEB_APP_URL, json=payload, timeout=30, verify=False).json()
    if res.get("ok"):
        log_audit(f"SHEET_{action.upper()}", f"Row {row_number or 'new'} saved", sheet=tab_name)
    return res


def dataframe_to_xlsx_bytes(df: pd.DataFrame, sheet_name: str = "Export") -> bytes:
    if df.empty:
        df = pd.DataFrame({"Info": ["No records"]})
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
        return buf.getvalue()
    except Exception:
        pass
    cols = list(df.columns)
    rows_xml = ["<row r='1'>" + "".join(f"<c t='inlineStr'><is><t>{escape(str(c))}</t></is></c>" for c in cols) + "</row>"]
    for _, row in df.iterrows():
        rows_xml.append("<row>" + "".join(f"<c t='inlineStr'><is><t>{escape(str(row[c] or ''))}</t></is></c>" for c in cols) + "</row>")
    sheet_xml = f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(rows_xml)}</sheetData></worksheet>'
    wb_xml = '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Export" sheetId="1" r:id="rId1"/></sheets></workbook>'
    wb_rels = '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
    root_rels = '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    ct_xml = '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
    mem = io.BytesIO()
    with zipfile.ZipFile(mem, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct_xml)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return mem.getvalue()


def render_employee_permissions_page():
    if not has_action("manage_app"):
        st.error("Permission Denied: Only Admin / Manage App users can set Employee Permissions.")
        return

    st.markdown('<div class="screen-heading">Employee Permissions — Pick from Employee_Master &amp; Set Access</div>', unsafe_allow_html=True)
    employees = get_employees_from_master()
    users_db = st.session_state["users_db"]

    if employees:
        emp_labels = [f"{e['emp_id']} - {e['name']} ({e['dept']})" if e["emp_id"] else f"{e['name']} ({e['dept']})" for e in employees]
        sel_idx = st.selectbox("Select Employee from Employee_Master", range(len(employees)), format_func=lambda i: emp_labels[i])
        emp = employees[sel_idx]
        default_user = emp["suggested_user"] or f"emp_{sel_idx + 1}"
        default_name = emp["name"]
        default_emp_id = emp["emp_id"]
    else:
        st.info("Employee_Master sheet empty-aa irukku; manually entry pannalam.")
        emp = {"emp_id": "", "name": "", "dept": ""}
        default_user = ""
        default_name = ""
        default_emp_id = ""

    existing_match = next((u for u, cfg in users_db.items() if cfg.get("name", "").lower() == default_name.lower() or u == default_user), "")
    existing_cfg = users_db.get(existing_match, {})

    with st.form("emp_perm_form"):
        c1, c2, c3, c4 = st.columns(4)
        emp_id = c1.text_input("Employee ID", value=existing_cfg.get("emp_id", default_emp_id))
        emp_name = c2.text_input("Employee Name", value=existing_cfg.get("name", default_name))
        username = c3.text_input("Login Username", value=existing_match or default_user).strip().lower()
        password = c4.text_input("Password (blank = keep existing)", type="password")

        c5, c6 = st.columns(2)
        role_preset = c5.selectbox("Base Role Preset", list(ROLE_PRESETS.keys()), index=list(ROLE_PRESETS.keys()).index(existing_cfg.get("role", "Operator")))
        is_active = c6.checkbox("Login Active", value=existing_cfg.get("active", True))

        base_p = ROLE_PRESETS[role_preset]
        depts_sel = st.multiselect("Allowed Departments", ALL_DEPT_NAMES, default=existing_cfg.get("departments", base_p["departments"]))
        pages_sel = st.multiselect("Allowed Pages / Sheets", ALL_PAGE_CODES, default=existing_cfg.get("pages", base_p["pages"]))

        st.markdown("**Action & Feature Permissions (Toggle ON/OFF):**")
        cur_actions = set(existing_cfg.get("actions", base_p["actions"]))
        act_cols = st.columns(5)
        enabled_actions = []
        for i, act in enumerate(ALL_ACTIONS):
            if act_cols[i % 5].checkbox(act, value=(act in cur_actions), key=f"emp_act_{act}"):
                enabled_actions.append(act)

        if st.form_submit_button("Save Employee Credentials & Permissions", type="primary"):
            if not username:
                st.error("Username required.")
            else:
                salt = existing_cfg.get("salt") or uuid.uuid4().hex[:12]
                pw_hash = _hash_password(password, salt) if password else existing_cfg.get("pw_hash") or _hash_password("Emp@2026", salt)
                users_db[username] = {
                    "emp_id": emp_id,
                    "emp_name": emp_name,
                    "name": emp_name or username.title(),
                    "role": role_preset,
                    "active": is_active,
                    "salt": salt,
                    "pw_hash": pw_hash,
                    "departments": depts_sel,
                    "pages": pages_sel,
                    "actions": enabled_actions,
                }
                log_audit("EMP_PERMISSIONS_SAVED", f"{emp_name} ({username}) actions={enabled_actions}", sheet="Employee_Master")
                st.success(f"Saved login & permissions for {emp_name} ({username}).")
                st.rerun()

    st.markdown("#### Current Employee Logins & Permissions")
    summary = [
        {
            "Emp ID": cfg.get("emp_id", ""),
            "Employee": cfg.get("name", ""),
            "Username": u,
            "Role": cfg.get("role", ""),
            "Active": "Yes" if cfg.get("active", True) else "Locked",
            "Departments": ", ".join(cfg.get("departments", [])),
            "Permissions": ", ".join(cfg.get("actions", [])),
        }
        for u, cfg in users_db.items()
    ]
    st.dataframe(pd.DataFrame(summary), use_container_width=True, hide_index=True)


def render_manage_app_console():
    if not has_action("manage_app"):
        st.error("Permission Denied: Only Admin / Manage App users can access this console.")
        return
    st.markdown('<div class="screen-heading">Manage App Console</div>', unsafe_allow_html=True)
    m_tabs = st.tabs(["Employee Permissions", "App & Sheet Sync", "Audit Log"])
    with m_tabs[0]:
        render_employee_permissions_page()
    with m_tabs[1]:
        c1, c2 = st.columns(2)
        if c1.button("Clear Cache & Reload Masters", type="primary", use_container_width=True):
            st.cache_data.clear()
            st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
            log_audit("CACHE_CLEARED", "Cleared cache")
            st.success("Cache cleared.")
            st.rerun()
        c2.download_button(
            "Export Users & Rights JSON",
            data=json.dumps(st.session_state["users_db"], indent=2).encode("utf-8"),
            file_name="users_rights_config.json",
            mime="application/json",
            use_container_width=True,
        )
    with m_tabs[2]:
        logs = st.session_state.get("audit_logs", [])
        st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True) if logs else st.info("No audit logs yet.")


# ================= APP START =================
render_login_gate()
current_user = st.session_state["auth_user"]

if "tabs" not in st.session_state or not st.session_state["tabs"]:
    try:
        st.session_state["tabs"] = cached_fetch_tabs()
    except Exception:
        st.session_state["tabs"] = []

all_tabs = st.session_state["tabs"]
if not all_tabs:
    st.error("Unable to connect to Google Sheet Web App.")
    st.stop()

allowed_depts = [d for d in ALL_DEPT_NAMES if any(can_access_page(d, p) for p in DEPARTMENTS[d])]
if not allowed_depts:
    allowed_depts = ["Manage App"] if has_action("manage_app") else []

if st.session_state.get("active_dept") not in allowed_depts:
    st.session_state["active_dept"] = allowed_depts[0] if allowed_depts else "Live Center"

qp = st.query_params
qp_dept, qp_page = qp.get("dept"), qp.get("page")
if qp_dept in allowed_depts:
    st.session_state["active_dept"] = qp_dept
    avail_qp = [p for p in DEPARTMENTS[qp_dept] if can_access_page(qp_dept, p) and (p.startswith("__") or p in all_tabs)]
    if qp_page in avail_qp:
        st.session_state[f"active_page_{qp_dept}"] = qp_page
    for k in ("dept", "page"):
        if k in st.query_params:
            del st.query_params[k]

selected_dept = st.session_state["active_dept"]
dept_pages = [p for p in DEPARTMENTS[selected_dept] if can_access_page(selected_dept, p) and (p.startswith("__") or p in all_tabs)] or ["__DASHBOARD__"]
page_state_key = f"active_page_{selected_dept}"
if st.session_state.get(page_state_key) not in dept_pages:
    st.session_state[page_state_key] = dept_pages[0]
selected_page = st.session_state[page_state_key]
screen_label = PAGE_LABELS.get(selected_page, selected_page.replace("_", " "))

# Banner + Logout
hb1, hb2 = st.columns([5.2, 1.3])
hb1.markdown(
    f'<div class="erp-banner"><div class="erp-banner-title">KALPANA SUPER ERP</div>'
    f'<div class="erp-banner-sub">{escape(current_user["name"])} ({escape(current_user["role"])}) &bull; Stay Signed In</div></div>',
    unsafe_allow_html=True,
)
hb2.markdown("<div style='padding-top:8px;'></div>", unsafe_allow_html=True)
if hb2.button("Logout", key="erp_logout_btn", use_container_width=True):
    log_audit("LOGOUT", "Signed out")
    st.session_state["auth_user"] = None
    if "auth" in st.query_params:
        del st.query_params["auth"]
    st.rerun()

# Hover Menu (preserves ?auth= token so never re-prompts)
auth_tok = quote(str(st.query_params.get("auth", "") or ""))
menu_parts = ['<div class="freedom-menubar">']
for d_name in allowed_depts:
    d_pages = [p for p in DEPARTMENTS[d_name] if can_access_page(d_name, p) and (p.startswith("__") or p in all_tabs)]
    if not d_pages:
        continue
    active_cls = " active-dept" if d_name == selected_dept else ""
    menu_parts.append(f'<div class="dept-hover-item"><span class="dept-trigger{active_cls}">{escape(d_name)} &#9662;</span><div class="dept-submenu">')
    for idx, p_code in enumerate(d_pages, start=1):
        p_label = PAGE_LABELS.get(p_code, p_code.replace("_", " "))
        is_sel = " active-page" if (d_name == selected_dept and p_code == selected_page) else ""
        href = f"?auth={auth_tok}&dept={quote(d_name)}&page={quote(p_code)}" if auth_tok else f"?dept={quote(d_name)}&page={quote(p_code)}"
        menu_parts.append(f'<a class="dept-sublink{is_sel}" href="{href}" target="_self">{idx}. {escape(p_label)}</a>')
    menu_parts.append("</div></div>")
menu_parts.append("</div>")
st.markdown("".join(menu_parts), unsafe_allow_html=True)

# Toolbar
st.markdown('<div class="erp-toolbar">', unsafe_allow_html=True)
tb1, tb2, tb3, tb4, tb5 = st.columns([2.6, 0.9, 0.9, 1.0, 1.2])
tb1.markdown(f'<div class="erp-screen-title">{escape(selected_dept)} &#10140; {escape(screen_label)}</div>', unsafe_allow_html=True)
if has_action("add") and not selected_page.startswith("__"):
    if tb2.button("+ New", key="tb_new_btn", type="primary", use_container_width=True):
        st.session_state["quick_action_mode"] = "add"
else:
    tb2.empty()
if has_action("edit") and not selected_page.startswith("__"):
    if tb3.button("Edit", key="tb_edit_btn", type="secondary", use_container_width=True):
        st.session_state["quick_action_mode"] = "edit"
else:
    tb3.empty()
if tb4.button("Refresh", key="tb_refresh_btn", type="secondary", use_container_width=True):
    if not selected_page.startswith("__"):
        pull_sheet_to_store(selected_page, force_refresh=True)
    st.rerun()
live_sync = tb5.toggle("Auto-Sync", value=False, disabled=not has_action("auto_sync"), key="top_live_sync")
st.markdown("</div>", unsafe_allow_html=True)

# Routing
if selected_page == "__MANAGE_APP__":
    render_manage_app_console()
elif selected_page == "__EMPLOYEE_PERMISSIONS__":
    render_employee_permissions_page()
elif selected_page in ("__OVERALL_DASHBOARD__", "__DASHBOARD__", "__SO_360__"):
    df_live = load_local_df("Live_Tracking")
    if not has_action("view_costs") and not df_live.empty:
        cost_cols = [c for c in df_live.columns if any(k in c for k in ("rate", "amount", "price", "total", "invoice"))]
        df_live = df_live.drop(columns=cost_cols, errors="ignore")
    if not df_live.empty and has_action("export"):
        st.download_button(
            "Export Excel (.xlsx)",
            data=dataframe_to_xlsx_bytes(df_live, sheet_name=screen_label),
            file_name=f"{screen_label.replace(' ', '_')}_{date.today()}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    st.dataframe(df_live, use_container_width=True, hide_index=True, height=440)
else:
    df = load_local_df(selected_page)
    if not has_action("view_costs") and not df.empty:
        cost_cols = [c for c in df.columns if any(k in c for k in ("rate", "amount", "price", "total", "invoice"))]
        df = df.drop(columns=cost_cols, errors="ignore")

    tab_names = ["List / View"]
    if has_action("add"):
        tab_names.append("Add Record")
    if has_action("edit"):
        tab_names.append("Edit Record")

    tabs = st.tabs(tab_names)
    with tabs[0]:
        if not df.empty and has_action("export"):
            st.download_button(
                "Export Excel (.xlsx)",
                data=dataframe_to_xlsx_bytes(df, sheet_name=screen_label),
                file_name=f"{screen_label.replace(' ', '_')}_{date.today()}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        st.dataframe(df, use_container_width=True, hide_index=True, height=460)

    t_idx = 1
    if has_action("add"):
        with tabs[t_idx]:
            headers_src = st.session_state.get(f"headers_{selected_page}") or pull_sheet_to_store(selected_page)[1]
            if headers_src:
                new_data, cols = {}, st.columns(2)
                for i, h in enumerate(headers_src):
                    if str(h).strip():
                        new_data[h] = cols[i % 2].text_input(h, key=f"add_{selected_page}_{h}")
                if st.button("Save Entry", type="primary", key=f"save_{selected_page}"):
                    r = push_row_to_google(selected_page, "add", new_data)
                    if r.get("ok"):
                        pull_sheet_to_store(selected_page, force_refresh=True)
                        st.success("Saved!")
                        st.rerun()
                    else:
                        st.error(r.get("error", "Save failed"))
        t_idx += 1

    if has_action("edit"):
        with tabs[t_idx]:
            if df.empty:
                st.info("No records to edit.")
            else:
                row_ids = df["id"].tolist()
                chosen_id = st.selectbox("Select Sl.No", row_ids, key=f"edit_id_{selected_page}")
                row_idx = df.index[df["id"] == chosen_id][0]
                headers_src = st.session_state.get(f"headers_{selected_page}") or pull_sheet_to_store(selected_page)[1]
                upd_data, cols = {}, st.columns(2)
                for i, h in enumerate(headers_src):
                    if str(h).strip():
                        col_db = to_col_name(h, i)
                        cur_v = df.loc[row_idx, col_db] if col_db in df.columns else ""
                        upd_data[h] = cols[i % 2].text_input(h, value=str(cur_v), key=f"edit_{selected_page}_{chosen_id}_{h}")
                if st.button("Update Entry", type="primary", key=f"upd_{selected_page}"):
                    r = push_row_to_google(selected_page, "update", upd_data, row_number=int(row_idx) + 2)
                    if r.get("ok"):
                        pull_sheet_to_store(selected_page, force_refresh=True)
                        st.success("Updated!")
                        st.rerun()
                    else:
                        st.error(r.get("error", "Update failed"))

if live_sync and has_action("auto_sync"):
    time.sleep(AUTO_SYNC_SECONDS)
    st.rerun()
