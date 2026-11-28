import re
import time
import uuid
from datetime import date, datetime
import pandas as pd
import pymysql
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
MYSQL_HOST = "127.0.0.1"
MYSQL_PORT = 3306
MYSQL_USER = "root"
MYSQL_PASSWORD = "Password@123"  # <-- Ungal MySQL root password
MYSQL_DB = "freedom_temp"

WEB_APP_URL = "https://script.google.com/macros/s/AKfycbwiOvBxU1QfLDBxul390WTcZkBrzP_lAT_MsTv3__LnlF-erzAGyFC3XClFNPIkesvkzA/exec"
SECRET_KEY = "SUPERAPP2026"
AUTO_SYNC_SECONDS = 25
# =================================================

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.15rem; padding-bottom: 1.4rem; max-width: 98%; }
    .topbar-shell {
        background: linear-gradient(90deg, #0f172a 0%, #1e293b 65%, #1d4ed8 100%);
        color: #ffffff;
        padding: 14px 20px;
        border-radius: 10px;
        margin-bottom: 14px;
        border-bottom: 4px solid #38bdf8;
    }
    .brand-title {
        font-size: 1.28rem;
        font-weight: 700;
        color: #ffffff;
        letter-spacing: 0.4px;
        line-height: 1.3;
    }
    .brand-sub {
        font-size: 0.80rem;
        color: #bfdbfe;
        margin-top: 2px;
    }
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 14px;
        margin: 12px 0 18px 0;
    }
    .kpi-card {
        border-radius: 10px;
        padding: 15px 17px;
        color: #ffffff;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.14);
    }
    .kpi-blue { background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%); }
    .kpi-emerald { background: linear-gradient(135deg, #065f46 0%, #10b981 100%); }
    .kpi-amber { background: linear-gradient(135deg, #92400e 0%, #f59e0b 100%); }
    .kpi-purple { background: linear-gradient(135deg, #5b21b6 0%, #8b5cf6 100%); }
    .kpi-label { font-size: 0.76rem; text-transform: uppercase; letter-spacing: 0.5px; opacity: 0.95; font-weight: 700; }
    .kpi-val { font-size: 1.6rem; font-weight: 800; margin: 5px 0 3px 0; }
    .kpi-detail { font-size: 0.78rem; opacity: 0.94; }
    .screen-heading {
        font-size: 1.05rem;
        font-weight: 700;
        color: #0f172a;
        border-left: 4px solid #2563eb;
        padding-left: 10px;
        margin: 14px 0 10px 0;
    }
    @media (max-width: 900px) {
        .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DEPARTMENTS = {
    "Command Center": ["__DASHBOARD__", "__SO_360__"],
    "Sales & Dispatch": [
        "SO_Master",
        "SO_Items",
        "Live_Tracking",
        "Invoice_Master",
        "Invoice_Items",
        "Customer_Master",
        "History",
    ],
    "Store & BOM": [
        "BOM_Header",
        "BOM_Details",
        "Items_Master",
        "Motor_Master",
        "Shortage_Master",
        "Shortage_Items",
        "Inward_Master",
        "Inward_Items",
        "Stock_Adjustment_Master",
    ],
    "Purchase & GRN": [
        "PO_Master",
        "PO_Items",
        "GRN_Master",
        "GRN_Items",
        "Purchase_Master",
        "Purchase_Items",
        "Supplier Master",
    ],
    "Production": [
        "Work_Order_Master",
        "WO_Material_Issue",
        "Job_Order_Master",
        "Job_Work_DC",
        "Job_Work_DC_Items",
        "Production_Plan",
        "Production_Actual",
        "Process_Master",
    ],
    "Quality & ECR": [
        "ENGINEERING CHANGE REQUEST",
        "ECR_Affected_Items",
        "ECR_Sub_Items",
        "CAPA_Log",
        "QA_Inward_Inspection",
        "QA_Inprocess_Inspection",
        "QA_Final_Inspection",
        "Quality_Objectives_Master",
    ],
    "Maintenance & HR": [
        "Breakdown Register",
        "LIST OF MACHINERIES",
        "Employee_Master",
        "Manpower Requirments",
        "Leave_Requests",
        "Kaizen_Master",
        "Kaizen_Approval",
        "MoM_Master",
        "MoM_Items",
        "MoM_Attendees",
        "Projects_Master",
        "Project_Time_Plan",
        "Employee_Tasks",
    ],
}

# Parent -> (Child Tab, Link Key Candidate Headers, Proper Linked Tab Title)
PARENT_CHILD_MAP = {
    "SO_Master": ("SO_Items", ["SO Number", "SO_Number", "SO No", "SO Master ID"], "Order & SO Items"),
    "BOM_Header": ("BOM_Details", ["BOM ID", "BOM_ID"], "BOM & Details"),
    "PO_Master": ("PO_Items", ["PO_ID", "PO ID", "PO Number"], "Purchase & PO Items"),
    "GRN_Master": ("GRN_Items", ["GRN_ID", "GRN ID"], "Receipt & GRN Items"),
    "Purchase_Master": ("Purchase_Items", ["PO Number", "PO_ID", "Purchase ID"], "Purchase & Items"),
    "Inward_Master": ("Inward_Items", ["Inward ID", "Inward_ID"], "Inward & Items"),
    "Shortage_Master": ("Shortage_Items", ["Shortage ID", "Shortage_ID", "SO Number"], "Shortage & Items"),
    "Work_Order_Master": ("WO_Material_Issue", ["WO_ID", "WO ID", "Work Order"], "Work Order & Issues"),
    "Job_Order_Master": ("Job_Work_DC", ["JO_ID", "Job Order", "Vendor"], "Job Order & DC"),
    "Job_Work_DC": ("Job_Work_DC_Items", ["DC_ID", "DC No", "DC Number"], "DC & DC Items"),
    "ENGINEERING CHANGE REQUEST": ("ECR_Affected_Items", ["ECR_ID", "ECR ID"], "ECR & Affected Items"),
    "Kaizen_Master": ("Kaizen_Approval", ["Kaizen_ID", "Kaizen ID"], "Kaizen & Approval"),
    "MoM_Master": ("MoM_Items", ["MoM_ID", "MoM ID"], "MoM & Items"),
}

PAGE_LABELS = {
    "__DASHBOARD__": "Executive Dashboard",
    "__SO_360__": "360 Order Tracker",
}

MASTER_TABS_PRELOAD = [
    "Customer_Master",
    "Motor_Master",
    "Items_Master",
    "Supplier Master",
    "SO_Master",
    "SO_Items",
    "BOM_Header",
    "BOM_Details",
    "PO_Master",
    "PO_Items",
    "GRN_Master",
    "GRN_Items",
    "Work_Order_Master",
    "LIST OF MACHINERIES",
    "Employee_Master",
    "Projects_Master",
]


def get_financial_year_suffix(ref_date: date = None) -> str:
    d = ref_date or date.today()
    if d.month >= 4:
        start_y = d.year % 100
        end_y = (d.year + 1) % 100
    else:
        start_y = (d.year - 1) % 100
        end_y = d.year % 100
    return f"{start_y:02d}-{end_y:02d}"


def get_conn():
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DB,
        connect_timeout=5,
    )


def to_table_name(tab_name: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", tab_name.strip().lower()).strip("_")
    return f"sheet_{clean or 'tab'}"[:60]


def to_col_name(header: str, idx: int) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", str(header).strip().lower()).strip("_")
    if not clean:
        clean = f"col_{idx + 1}"
    if clean[0].isdigit():
        clean = f"c_{clean}"
    return clean[:60]


def normalize_display_date(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(s[:19], fmt)
            return dt.strftime("%d/%m/%Y")
        except ValueError:
            continue
    return s


def parse_to_date(val: str) -> date:
    s = (val or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    return date.today()


def parse_float(val) -> float:
    try:
        cleaned = re.sub(r"[^0-9.\-]", "", str(val or ""))
        return float(cleaned) if cleaned else 0.0
    except Exception:
        return 0.0


def generate_next_serial_number(tab_name: str, header_label: str) -> str:
    hl = header_label.strip().lower()
    fy = get_financial_year_suffix()

    prefix = "DOC"
    if "so " in hl or hl == "so_number":
        prefix = "SO"
    elif "po " in hl or hl == "po_id":
        prefix = "PO"
    elif "grn" in hl:
        prefix = "GRN"
    elif "wo " in hl or hl == "wo_id" or "work order" in hl:
        prefix = "WO"
    elif "capa" in hl:
        prefix = "CAPA"
    elif "ecr" in hl:
        prefix = "ECR"
    elif "kaizen" in hl:
        prefix = "KZN"
    elif "mom" in hl:
        prefix = "MOM"
    elif "invoice" in hl:
        prefix = "INV"
    elif "dc" in hl:
        prefix = "DC"

    max_num = 0
    df = load_local_df(tab_name, auto_pull_if_missing=False)
    if not df.empty:
        col_db = to_col_name(header_label, 0)
        target_cols = [col_db] if col_db in df.columns else [c for c in df.columns if c not in ("id", "synced_at")]
        for c in target_cols:
            for raw_val in df[c].tolist():
                s = str(raw_val or "").strip()
                matches = re.findall(rf"\b{re.escape(prefix)}[-_]?0*(\d+)\b", s, flags=re.IGNORECASE)
                for m in matches:
                    try:
                        n = int(m)
                        if n > max_num:
                            max_num = n
                    except ValueError:
                        pass

    return f"{prefix}-{max_num + 1:03d}/{fy}"


def fetch_google_tabs():
    resp = requests.get(WEB_APP_URL, params={"key": SECRET_KEY}, timeout=20, verify=False)
    res = resp.json()
    if not res.get("ok"):
        return []
    return res.get("sheets", [])


def pull_sheet_to_mysql(tab_name: str):
    resp = requests.get(
        WEB_APP_URL,
        params={"key": SECRET_KEY, "sheet": tab_name},
        timeout=30,
        verify=False,
    )
    res = resp.json()
    if not res.get("ok"):
        raise RuntimeError(res.get("error", f"Failed to sync {tab_name}"))

    rows = res.get("rows", [])
    if not rows:
        st.session_state[f"headers_{tab_name}"] = []
        st.session_state[f"last_sync_{tab_name}"] = time.time()
        return 0, []

    raw_headers = rows[0]
    data_rows = rows[1:]
    seen = {}
    col_names = []
    for i, h in enumerate(raw_headers):
        base = to_col_name(h, i)
        cnt = seen.get(base, 0) + 1
        seen[base] = cnt
        col_names.append(base if cnt == 1 else f"{base}_{cnt}")

    width = len(col_names)
    clean_rows = []
    for r in data_rows:
        vals = []
        for i in range(width):
            cell_val = str(r[i]).strip() if i < len(r) else ""
            if "date" in col_names[i] and "updated" not in col_names[i]:
                cell_val = normalize_display_date(cell_val)
            vals.append(cell_val)
        if any(vals):
            clean_rows.append(vals)

    table_name = to_table_name(tab_name)
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            col_defs = ", ".join([f"`{c}` TEXT" for c in col_names])
            cur.execute(f"DROP TABLE IF EXISTS `{table_name}`")
            cur.execute(
                f"""
                CREATE TABLE `{table_name}` (
                    `id` INT AUTO_INCREMENT PRIMARY KEY,
                    {col_defs},
                    `synced_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            if clean_rows:
                placeholders = ", ".join(["%s"] * width)
                cols_sql = ", ".join([f"`{c}`" for c in col_names])
                cur.executemany(
                    f"INSERT INTO `{table_name}` ({cols_sql}) VALUES ({placeholders})",
                    clean_rows,
                )
        conn.commit()
    finally:
        conn.close()

    st.session_state[f"headers_{tab_name}"] = raw_headers
    st.session_state[f"last_sync_{tab_name}"] = time.time()
    return len(clean_rows), raw_headers


def push_row_to_google(tab_name: str, action: str, data: dict, row_number: int = None):
    payload = {"key": SECRET_KEY, "action": action, "sheet": tab_name, "data": data}
    if row_number is not None:
        payload["rowNumber"] = row_number
    return requests.post(WEB_APP_URL, json=payload, timeout=30, verify=False).json()


def load_local_df(tab_name: str, auto_pull_if_missing: bool = True) -> pd.DataFrame:
    table_name = to_table_name(tab_name)
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM `{table_name}`")
            rows = cur.fetchall()
            cols = [str(d[0]) for d in cur.description] if cur.description else []
        if not rows:
            return pd.DataFrame(columns=cols)
        return pd.DataFrame([["" if v is None else str(v) for v in r] for r in rows], columns=cols)
    except Exception:
        if auto_pull_if_missing:
            try:
                pull_sheet_to_mysql(tab_name)
                return load_local_df(tab_name, auto_pull_if_missing=False)
            except Exception:
                return pd.DataFrame()
        return pd.DataFrame()
    finally:
        conn.close()


def ensure_masters_loaded(available_tabs):
    if st.session_state.get("masters_initialized"):
        return
    for m in MASTER_TABS_PRELOAD:
        if m in available_tabs:
            df_m = load_local_df(m, auto_pull_if_missing=False)
            if df_m.empty:
                try:
                    pull_sheet_to_mysql(m)
                except Exception:
                    pass
    st.session_state["masters_initialized"] = True


def build_reference_lookups():
    lookups = {
        "customers": [],
        "motors": [],
        "motor_uom_map": {},
        "item_codes": [],
        "item_names": [],
        "code_to_name": {},
        "name_to_code": {},
        "code_to_uom": {},
        "suppliers": [],
        "so_numbers": [],
        "po_numbers": [],
        "bom_ids": [],
        "wo_numbers": [],
        "machines": [],
        "employees": [],
        "projects": [],
    }

    df_c = load_local_df("Customer_Master", auto_pull_if_missing=False)
    if not df_c.empty:
        name_col = next((c for c in df_c.columns if "customer" in c and "name" in c), None) or (
            df_c.columns[2] if len(df_c.columns) > 2 else df_c.columns[1]
        )
        lookups["customers"] = sorted(list(set([x.strip() for x in df_c[name_col].tolist() if x.strip()])))

    df_m = load_local_df("Motor_Master", auto_pull_if_missing=False)
    if not df_m.empty:
        m_col = next((c for c in df_m.columns if "motor" in c and "name" in c), None) or df_m.columns[1]
        u_col = next((c for c in df_m.columns if "uom" in c or "unit" in c), None)
        lookups["motors"] = sorted(list(set([x.strip() for x in df_m[m_col].tolist() if x.strip()])))
        if u_col:
            for _, r in df_m.iterrows():
                if r[m_col].strip():
                    lookups["motor_uom_map"][r[m_col].strip()] = r[u_col].strip()

    df_i = load_local_df("Items_Master", auto_pull_if_missing=False)
    if not df_i.empty:
        c_col = next((c for c in df_i.columns if "code" in c or "part" in c), None) or df_i.columns[1]
        n_col = next((c for c in df_i.columns if "name" in c or "desc" in c), None) or (
            df_i.columns[2] if len(df_i.columns) > 2 else df_i.columns[1]
        )
        u_col = next((c for c in df_i.columns if "uom" in c or "unit" in c), None)
        codes, names = [], []
        for _, r in df_i.iterrows():
            ic = r[c_col].strip()
            iname = r[n_col].strip()
            iuom = r[u_col].strip() if u_col else ""
            if ic:
                codes.append(ic)
                lookups["code_to_name"][ic] = iname
                if iuom:
                    lookups["code_to_uom"][ic] = iuom
            if iname:
                names.append(iname)
                if ic:
                    lookups["name_to_code"][iname] = ic
        lookups["item_codes"] = sorted(list(set(codes)))
        lookups["item_names"] = sorted(list(set(names)))

    df_s = load_local_df("Supplier Master", auto_pull_if_missing=False)
    if not df_s.empty:
        s_col = next((c for c in df_s.columns if "supplier" in c and "name" in c), None) or (
            df_s.columns[2] if len(df_s.columns) > 2 else df_s.columns[1]
        )
        lookups["suppliers"] = sorted(list(set([x.strip() for x in df_s[s_col].tolist() if x.strip()])))

    df_so = load_local_df("SO_Master", auto_pull_if_missing=False)
    if not df_so.empty:
        so_col = next(
            (c for c in df_so.columns if ("so_number" in c or "so_no" in c) and "mail" not in c),
            None,
        )
        if so_col:
            vals = [
                x.strip()
                for x in df_so[so_col].tolist()
                if x.strip() and "mail" not in x.lower() and "cus " not in x.lower()
            ]
            lookups["so_numbers"] = sorted(list(set(vals)), reverse=True)

    df_po = load_local_df("PO_Master", auto_pull_if_missing=False)
    if not df_po.empty:
        po_col = next((c for c in df_po.columns if "po" in c and ("no" in c or "id" in c or "number" in c)), None)
        if po_col:
            lookups["po_numbers"] = sorted(list(set([x.strip() for x in df_po[po_col].tolist() if x.strip()])), reverse=True)

    df_b = load_local_df("BOM_Header", auto_pull_if_missing=False)
    if not df_b.empty:
        b_col = next((c for c in df_b.columns if "bom" in c and "id" in c), None) or df_b.columns[1]
        lookups["bom_ids"] = sorted(list(set([x.strip() for x in df_b[b_col].tolist() if x.strip()])))

    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=False)
    if not df_wo.empty:
        wo_col = next((c for c in df_wo.columns if "wo" in c or "work_order" in c), None)
        if wo_col:
            lookups["wo_numbers"] = sorted(list(set([x.strip() for x in df_wo[wo_col].tolist() if x.strip()])), reverse=True)

    df_mc = load_local_df("LIST OF MACHINERIES", auto_pull_if_missing=False)
    if not df_mc.empty:
        mc_col = next((c for c in df_mc.columns if "machine" in c), None) or df_mc.columns[1]
        lookups["machines"] = sorted(list(set([x.strip() for x in df_mc[mc_col].tolist() if x.strip()])))

    df_e = load_local_df("Employee_Master", auto_pull_if_missing=False)
    if not df_e.empty:
        e_col = next((c for c in df_e.columns if "name" in c), None) or (
            df_e.columns[2] if len(df_e.columns) > 2 else df_e.columns[1]
        )
        lookups["employees"] = sorted(list(set([x.strip() for x in df_e[e_col].tolist() if x.strip()])))

    df_pr = load_local_df("Projects_Master", auto_pull_if_missing=False)
    if not df_pr.empty:
        p_col = next((c for c in df_pr.columns if "project" in c), None) or df_pr.columns[1]
        lookups["projects"] = sorted(list(set([x.strip() for x in df_pr[p_col].tolist() if x.strip()])))

    return lookups


def is_auto_serial_field(header_label: str) -> bool:
    hl = header_label.strip().lower()
    return hl in (
        "so number",
        "so no",
        "sale order no",
        "po id",
        "po number",
        "po no",
        "grn_id",
        "grn id",
        "wo_id",
        "wo id",
        "capa_id",
        "capa id",
        "ecr_id",
        "ecr id",
        "kaizen_id",
        "mom_id",
        "invoice_no",
        "invoice no",
        "dc_no",
        "dc no",
    )


def smart_field_options(header_label: str, lookups: dict):
    hl = header_label.strip().lower()
    if "mail" in hl and "ref" in hl:
        return None
    if is_auto_serial_field(header_label):
        return None
    if "customer" in hl and "name" in hl:
        return lookups["customers"]
    if ("motor" in hl and "name" in hl) or hl in ("motor", "parent item", "assembly"):
        return lookups["motors"]
    if ("item" in hl and ("code" in hl or "part" in hl)) or hl in ("part number", "part no", "child item code"):
        return lookups["item_codes"]
    if ("item" in hl and ("name" in hl or "desc" in hl)) or hl in ("part name", "item_name"):
        return lookups["item_names"]
    if ("supplier" in hl or "vendor" in hl) and ("name" in hl or hl in ("supplier", "vendor", "vendor_name")):
        return lookups["suppliers"]
    if "work order" in hl or hl in ("wo id", "wo no"):
        return lookups["wo_numbers"]
    if "machine" in hl and "name" in hl:
        return lookups["machines"]
    if "employee" in hl and "name" in hl:
        return lookups["employees"]
    if "project" in hl and "name" in hl:
        return lookups["projects"]
    if "status" in hl:
        return ["OPEN", "PARTIAL", "CLOSED", "PENDING", "APPROVED", "REJECTED", "COMPLETED"]
    if hl in ("uom", "unit", "req uom"):
        return ["NOS", "Nos", "Kg", "Mtr", "Set", "Ltr", "Pair", "Box"]
    return None


def compute_appsheet_formula_value(header: str, current_vals: dict):
    hl = header.strip().lower()
    if hl in ("line_total", "line total", "total_amount", "total amount"):
        qty = parse_float(current_vals.get("Qty") or current_vals.get("Order Qty") or current_vals.get("Req Qty"))
        price = parse_float(current_vals.get("Unit_Price") or current_vals.get("Unit Price") or current_vals.get("Rate"))
        tax = parse_float(current_vals.get("Tax_Percent") or current_vals.get("Tax Percent") or current_vals.get("Tax"))
        if qty > 0 and price > 0:
            return f"{round(qty * price * (1 + tax / 100.0), 2):g}"
    if hl in ("balance_qty", "balance qty", "pending_qty", "pending qty"):
        po_q = parse_float(current_vals.get("PO_Qty") or current_vals.get("PO Qty") or current_vals.get("Order Qty"))
        rec_q = parse_float(current_vals.get("Received_Qty") or current_vals.get("Received Qty") or current_vals.get("Billed Qty"))
        if po_q > 0 or rec_q > 0:
            return f"{max(0.0, round(po_q - rec_q, 2)):g}"
    return None


def render_smart_input(
    col_ui,
    header: str,
    default_val: str,
    key_prefix: str,
    lookups: dict,
    form_state: dict,
    tab_name: str = "",
):
    hl = header.strip().lower()
    widget_key = f"{key_prefix}_{header}"
    is_add = key_prefix.startswith("add_") or key_prefix.startswith("md_p_") or key_prefix.startswith("md_c_")

    formula_val = compute_appsheet_formula_value(header, form_state.get("values_so_far", {}))
    if formula_val is not None and (is_add or not default_val):
        default_val = formula_val

    if is_add and not default_val and (
        hl.endswith(" id")
        or hl.endswith("_id")
        or hl in ("detail id", "capa id", "ecr id", "grn id", "po id", "inward id", "shortage id", "item_row_id", "grn_item_id")
    ):
        default_val = uuid.uuid4().hex[:8]

    if is_add and is_auto_serial_field(header) and not default_val:
        default_val = generate_next_serial_number(tab_name, header)

    selected_code = form_state.get("selected_item_code", "")
    if selected_code and is_add:
        if ("item" in hl and ("name" in hl or "desc" in hl)) and not default_val:
            default_val = lookups["code_to_name"].get(selected_code, "")
        elif ("uom" in hl or "unit" in hl) and not default_val:
            default_val = lookups["code_to_uom"].get(selected_code, "")

    selected_motor = form_state.get("selected_motor", "")
    if selected_motor and is_add and ("uom" in hl or "unit" in hl) and not default_val:
        default_val = lookups["motor_uom_map"].get(selected_motor, "NOS")

    if "date" in hl and "updated" not in hl:
        chosen_date = col_ui.date_input(
            header,
            value=parse_to_date(default_val),
            format="DD/MM/YYYY",
            key=widget_key,
        )
        formatted_dt = chosen_date.strftime("%d/%m/%Y") if isinstance(chosen_date, date) else str(chosen_date)
        form_state.setdefault("values_so_far", {})[header] = formatted_dt
        return formatted_dt

    options = smart_field_options(header, lookups)
    if options:
        opts = [""] + options
        if default_val and default_val not in opts:
            opts.insert(1, default_val)
        idx = opts.index(default_val) if default_val in opts else 0
        chosen = col_ui.selectbox(
            header,
            options=opts,
            index=idx,
            key=widget_key,
        )
        if ("item" in hl and ("code" in hl or "part" in hl)) or hl == "child item code":
            form_state["selected_item_code"] = chosen
        if "motor" in hl and "name" in hl:
            form_state["selected_motor"] = chosen
        form_state.setdefault("values_so_far", {})[header] = chosen
        return chosen

    val = col_ui.text_input(header, value=default_val, key=widget_key)
    form_state.setdefault("values_so_far", {})[header] = val
    return val


def render_colorful_screen_dashboard(df: pd.DataFrame, page_key: str, lookups: dict):
    total_rows = len(df)
    open_cnt = 0
    if not df.empty and "overall_status" in df.columns:
        open_cnt = int(df["overall_status"].str.upper().isin(["OPEN", "PARTIAL", "PENDING"]).sum())
    elif not df.empty:
        status_col = next((c for c in df.columns if "status" in c), None)
        if status_col:
            open_cnt = int(df[status_col].str.upper().isin(["OPEN", "PARTIAL", "PENDING"]).sum())

    shortage_cnt = 0
    if not df.empty and "shortage_items" in df.columns:
        shortage_cnt = int((~df["shortage_items"].isin(["", "-", "None", "NONE"])).sum())
    elif page_key in PARENT_CHILD_MAP:
        c_tab = PARENT_CHILD_MAP[page_key][0]
        shortage_cnt = len(load_local_df(c_tab, auto_pull_if_missing=False))

    master_summary = (
        f"Customers: {len(lookups['customers'])} | Items: {len(lookups['item_codes'])} | Vendors: {len(lookups['suppliers'])}"
    )
    sync_time = time.strftime("%I:%M:%S %p")
    third_label = "Shortage / Alert Count" if "shortage_items" in df.columns else "Linked Line Items"

    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card kpi-blue">
                <div class="kpi-label">Total Records ({page_key.replace('_', ' ')})</div>
                <div class="kpi-val">{total_rows:,}</div>
                <div class="kpi-detail">MySQL + Google Sheet Live Sync</div>
            </div>
            <div class="kpi-card kpi-emerald">
                <div class="kpi-label">Open / Active Status</div>
                <div class="kpi-val">{open_cnt:,}</div>
                <div class="kpi-detail">Last Refreshed: {sync_time}</div>
            </div>
            <div class="kpi-card kpi-amber">
                <div class="kpi-label">{third_label}</div>
                <div class="kpi-val">{shortage_cnt:,}</div>
                <div class="kpi-detail">Operational Tracking Metric</div>
            </div>
            <div class="kpi-card kpi-purple">
                <div class="kpi-label">Master Directory</div>
                <div class="kpi-val">{len(lookups['customers']) + len(lookups['item_codes']):,}</div>
                <div class="kpi-detail">{master_summary}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_master_detail_add_section(parent_tab: str, child_tab: str, link_keys: list, lookups: dict, mode_tag: str = "md"):
    st.markdown(
        f'<div class="screen-heading">{parent_tab.replace("_", " ")} & {child_tab.replace("_", " ")}</div>',
        unsafe_allow_html=True,
    )

    parent_headers = st.session_state.get(f"headers_{parent_tab}") or pull_sheet_to_mysql(parent_tab)[1]
    child_headers = st.session_state.get(f"headers_{child_tab}") or pull_sheet_to_mysql(child_tab)[1]

    if not parent_headers or not child_headers:
        st.warning(f"{parent_tab} or {child_tab} headers not found.")
        return

    st.markdown("**Main Record Details**")
    p_state = {"values_so_far": {}}
    parent_row = {}
    p_cols = st.columns(2)
    for idx, h in enumerate(parent_headers):
        if str(h).strip():
            parent_row[h] = render_smart_input(
                p_cols[idx % 2], h, "", f"{mode_tag}_p_{parent_tab}", lookups, p_state, tab_name=parent_tab
            )

    parent_link_val = ""
    for k in link_keys:
        if k in parent_row and str(parent_row[k]).strip():
            parent_link_val = str(parent_row[k]).strip()
            break
    if not parent_link_val:
        for h, v in parent_row.items():
            if any(x in h.lower() for x in ("number", "no", "id")) and str(v).strip():
                parent_link_val = str(v).strip()
                break

    st.markdown(f"**{child_tab.replace('_', ' ')} (Linked Ref: {parent_link_val})**")
    item_count_key = f"md_count_{parent_tab}_{child_tab}"
    if item_count_key not in st.session_state:
        st.session_state[item_count_key] = 1

    b1, b2, _ = st.columns([1.2, 1.4, 5.4])
    if b1.button("Add Item Row", key=f"add_row_{mode_tag}_{parent_tab}_{child_tab}"):
        st.session_state[item_count_key] += 1
        st.rerun()
    if b2.button("Remove Item Row", key=f"rm_row_{mode_tag}_{parent_tab}_{child_tab}") and st.session_state[item_count_key] > 1:
        st.session_state[item_count_key] -= 1
        st.rerun()

    child_rows = []
    for r_idx in range(st.session_state[item_count_key]):
        with st.container(border=True):
            st.markdown(f"**Item #{r_idx + 1}**")
            c_state = {"values_so_far": {}}
            c_row = {}
            c_cols = st.columns(3)
            for c_i, ch in enumerate(child_headers):
                if not str(ch).strip():
                    continue
                chl = ch.strip().lower()
                def_v = ""
                if chl in ("so number", "so_number", "so no", "po_id", "po id", "bom id", "bom_id", "grn_id", "mom_id"):
                    def_v = parent_link_val
                c_row[ch] = render_smart_input(
                    c_cols[c_i % 3], ch, def_v, f"{mode_tag}_c_{parent_tab}_{r_idx}", lookups, c_state, tab_name=child_tab
                )
            child_rows.append(c_row)

    if st.button(
        f"Save {parent_tab.replace('_', ' ')} & {len(child_rows)} Item(s)",
        type="primary",
        key=f"save_{mode_tag}_{parent_tab}",
    ):
        with st.spinner("Saving records live..."):
            res_p = push_row_to_google(parent_tab, "add", parent_row)
            if not res_p.get("ok"):
                st.error(f"{parent_tab} save failed: {res_p.get('error')}")
                return

            saved_children = 0
            for cr in child_rows:
                for ch_k in cr:
                    if any(lk.lower() == ch_k.lower() for lk in link_keys) and not str(cr[ch_k]).strip():
                        cr[ch_k] = parent_link_val
                if any(str(v).strip() for v in cr.values()):
                    res_c = push_row_to_google(child_tab, "add", cr)
                    if res_c.get("ok"):
                        saved_children += 1

            pull_sheet_to_mysql(parent_tab)
            pull_sheet_to_mysql(child_tab)
            st.session_state[item_count_key] = 1
            st.success(f"Saved {parent_tab} and {saved_children} {child_tab} item(s).")
            st.rerun()


# ================= STARTUP & CONNECTION =================
if "tabs" not in st.session_state or not st.session_state["tabs"]:
    try:
        st.session_state["tabs"] = fetch_google_tabs()
    except Exception:
        st.session_state["tabs"] = []

all_tabs = st.session_state["tabs"]
if not all_tabs:
    st.error("Google Sheet Web App URL connect aagala. app.py la WEB_APP_URL check pannunga.")
    st.stop()

ensure_masters_loaded(all_tabs)
lookups = build_reference_lookups()

# ================= FREEDOM-STYLE TOP NAVIGATION BAR =================
dept_list = list(DEPARTMENTS.keys())
if "active_dept" not in st.session_state or st.session_state["active_dept"] not in dept_list:
    st.session_state["active_dept"] = "Sales & Dispatch"

st.markdown(
    """
    <div class="topbar-shell">
        <div class="brand-title">KALPANA SUPER ERP</div>
        <div class="brand-sub">Enterprise Resource Planning • Freedom-Style Top Navigation • Live MySQL & AppSheet Sync</div>
    </div>
    """,
    unsafe_allow_html=True,
)

nav_col1, nav_col2, nav_col3 = st.columns([2.2, 1.2, 1.0])
selected_dept = nav_col1.selectbox(
    "Department",
    dept_list,
    index=dept_list.index(st.session_state["active_dept"]),
    key="top_dept_select",
)
st.session_state["active_dept"] = selected_dept

dept_pages = [p for p in DEPARTMENTS[selected_dept] if p.startswith("__") or p in all_tabs]
if not dept_pages:
    dept_pages = ["__DASHBOARD__"]

page_state_key = f"active_page_{selected_dept}"
if page_state_key not in st.session_state or st.session_state[page_state_key] not in dept_pages:
    st.session_state[page_state_key] = dept_pages[0]

live_sync = nav_col2.toggle("Auto-Sync (25s)", value=True, key="top_live_sync")
if nav_col3.button("Sync Now", use_container_width=True, key="top_sync_now"):
    st.session_state["masters_initialized"] = False
    cur_p = st.session_state[page_state_key]
    if not cur_p.startswith("__"):
        pull_sheet_to_mysql(cur_p)
    st.rerun()

st.caption(f"Pages in {selected_dept} — click any page to open:")
page_btn_cols = st.columns(min(len(dept_pages), 7))
for idx, p_code in enumerate(dept_pages):
    col_slot = page_btn_cols[idx % len(page_btn_cols)]
    p_label = PAGE_LABELS.get(p_code, p_code.replace("_", " "))
    is_active = st.session_state[page_state_key] == p_code
    if col_slot.button(
        p_label,
        key=f"btn_page_{selected_dept}_{p_code}",
        type="primary" if is_active else "secondary",
        use_container_width=True,
    ):
        st.session_state[page_state_key] = p_code
        st.rerun()

selected_page = st.session_state[page_state_key]
st.divider()

# ================= PAGE 1: EXECUTIVE DASHBOARD =================
if selected_page == "__DASHBOARD__":
    df_live = load_local_df("Live_Tracking")
    df_items = load_local_df("Items_Master")
    df_cust = load_local_df("Customer_Master")
    df_supp = load_local_df("Supplier Master")
    df_bd = load_local_df("Breakdown Register")

    open_so = (
        len(df_live[df_live["overall_status"].str.upper().isin(["OPEN", "PARTIAL"])])
        if not df_live.empty and "overall_status" in df_live.columns
        else len(df_live)
    )
    shortage_cnt = (
        len(df_live[~df_live["shortage_items"].isin(["", "-", "None"])])
        if not df_live.empty and "shortage_items" in df_live.columns
        else 0
    )

    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card kpi-blue">
                <div class="kpi-label">Active Sale Orders</div>
                <div class="kpi-val">{open_so:,}</div>
                <div class="kpi-detail">Total Orders: {len(df_live):,}</div>
            </div>
            <div class="kpi-card kpi-amber">
                <div class="kpi-label">Orders With Shortage</div>
                <div class="kpi-val">{shortage_cnt:,}</div>
                <div class="kpi-detail">Pending Material / Inward</div>
            </div>
            <div class="kpi-card kpi-emerald">
                <div class="kpi-label">Master Items & Breakdowns</div>
                <div class="kpi-val">{len(df_items):,}</div>
                <div class="kpi-detail">Breakdowns Logged: {len(df_bd):,}</div>
            </div>
            <div class="kpi-card kpi-purple">
                <div class="kpi-label">Customers & Suppliers</div>
                <div class="kpi-val">{len(df_cust)} / {len(df_supp)}</div>
                <div class="kpi-detail">Verified Active Directory</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="screen-heading">Live Sale Order & Shortage Summary</div>', unsafe_allow_html=True)
    if not df_live.empty:
        disp_cols = [c for c in df_live.columns if c not in ("synced_at",)]
        st.dataframe(df_live[disp_cols], use_container_width=True, hide_index=True)

# ================= PAGE 2: 360 ORDER INSPECTOR =================
elif selected_page == "__SO_360__":
    df_live = load_local_df("Live_Tracking")
    render_colorful_screen_dashboard(df_live, "SO_360_Inspector", lookups)

    if df_live.empty or "so_number" not in df_live.columns:
        st.info("Live_Tracking data loading...")
    else:
        so_list = sorted(list(set([x for x in df_live["so_number"].tolist() if x.strip()])), reverse=True)
        chosen_so = st.selectbox("Select Sale Order Number", so_list)
        sub_live = df_live[df_live["so_number"] == chosen_so]

        if not sub_live.empty:
            cust = sub_live.iloc[0].get("customer_name", "-")
            so_dt = normalize_display_date(sub_live.iloc[0].get("so_date", "-"))
            del_dt = normalize_display_date(sub_live.iloc[0].get("cust_delivery_date", "-"))
            st.info(f"Customer: {cust}  |  SO Date: {so_dt}  |  Delivery Date: {del_dt}  |  Line Items: {len(sub_live)}")

            st.markdown('<div class="screen-heading">Live Tracking Details</div>', unsafe_allow_html=True)
            st.dataframe(sub_live.drop(columns=["synced_at"], errors="ignore"), use_container_width=True, hide_index=True)

            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown('<div class="screen-heading">Shortage Items</div>', unsafe_allow_html=True)
                df_sh = load_local_df("Shortage_Items")
                sh_col = next((c for c in df_sh.columns if "so" in c), None)
                if not df_sh.empty and sh_col:
                    st.dataframe(
                        df_sh[df_sh[sh_col] == chosen_so].drop(columns=["synced_at"], errors="ignore"),
                        use_container_width=True,
                        hide_index=True,
                    )
            with col_b:
                st.markdown('<div class="screen-heading">Purchase & Inward Items</div>', unsafe_allow_html=True)
                df_pi = load_local_df("Purchase_Items")
                pi_col = next((c for c in df_pi.columns if "so" in c), None)
                if not df_pi.empty and pi_col:
                    st.dataframe(
                        df_pi[df_pi[pi_col] == chosen_so].drop(columns=["synced_at"], errors="ignore"),
                        use_container_width=True,
                        hide_index=True,
                    )

# ================= PAGE 3: DYNAMIC LINKED ERP MODULE =================
else:
    now = time.time()
    last_sync_ts = st.session_state.get(f"last_sync_{selected_page}", 0)
    if live_sync and (now - last_sync_ts) >= AUTO_SYNC_SECONDS:
        try:
            pull_sheet_to_mysql(selected_page)
        except Exception as e:
            st.sidebar.warning(f"Sync retry: {e}")

    df = load_local_df(selected_page)
    render_colorful_screen_dashboard(df, selected_page, lookups)

    has_child_pair = selected_page in PARENT_CHILD_MAP
    tab_names = ["View & Export", "Add Record", "Edit Record"]
    if has_child_pair:
        linked_tab_label = PARENT_CHILD_MAP[selected_page][2]
        tab_names.insert(1, linked_tab_label)

    tabs = st.tabs(tab_names)
    tab_view = tabs[0]
    if has_child_pair:
        tab_md = tabs[1]
        tab_add = tabs[2]
        tab_edit = tabs[3]
    else:
        tab_md = None
        tab_add = tabs[1]
        tab_edit = tabs[2]

    with tab_view:
        c1, c2, c3 = st.columns([2.2, 2, 1])
        q = c1.text_input("Search Records", placeholder="Customer, Part No, SO No, Status...", key=f"q_{selected_page}")

        filtered = df.drop(columns=["synced_at"], errors="ignore") if not df.empty else df
        if not filtered.empty and "overall_status" in filtered.columns:
            st_opts = ["ALL"] + sorted([x for x in filtered["overall_status"].unique().tolist() if x])
            sel_st = c2.selectbox("Filter Status", st_opts, key=f"st_{selected_page}")
            if sel_st != "ALL":
                filtered = filtered[filtered["overall_status"] == sel_st]
        else:
            c2.info(f"Showing {len(filtered):,} records")

        if not filtered.empty:
            csv_bytes = filtered.to_csv(index=False).encode("utf-8-sig")
            c3.download_button(
                "Export CSV",
                data=csv_bytes,
                file_name=f"{selected_page}_{date.today()}.csv",
                mime="text/csv",
                use_container_width=True,
            )

        if q.strip() and not filtered.empty:
            ql = q.strip().lower()
            mask = pd.Series(False, index=filtered.index)
            for col in filtered.columns:
                mask = mask | filtered[col].str.lower().str.contains(ql, na=False, regex=False)
            filtered = filtered[mask]

        st.dataframe(filtered, use_container_width=True, hide_index=True, height=480)

    if tab_md is not None:
        with tab_md:
            c_tab, l_keys, _ = PARENT_CHILD_MAP[selected_page]
            render_master_detail_add_section(selected_page, c_tab, l_keys, lookups, mode_tag="md")

    with tab_add:
        if has_child_pair:
            c_tab, l_keys, _ = PARENT_CHILD_MAP[selected_page]
            render_master_detail_add_section(selected_page, c_tab, l_keys, lookups, mode_tag="add_linked")
        else:
            st.markdown('<div class="screen-heading">Create New Entry</div>', unsafe_allow_html=True)
            real_headers = st.session_state.get(f"headers_{selected_page}")
            if real_headers is None:
                _, real_headers = pull_sheet_to_mysql(selected_page)

            if not real_headers:
                st.warning("Sheet headers not found.")
            else:
                form_state = {"values_so_far": {}}
                new_data = {}
                cols_ui = st.columns(2)
                for idx, h in enumerate(real_headers):
                    if str(h).strip():
                        new_data[h] = render_smart_input(
                            cols_ui[idx % 2], h, "", f"add_{selected_page}", lookups, form_state, tab_name=selected_page
                        )

                if st.button("Save Entry", type="primary"):
                    with st.spinner("Saving to Google Sheet, AppSheet & Local MySQL..."):
                        r = push_row_to_google(selected_page, "add", new_data)
                        if r.get("ok"):
                            pull_sheet_to_mysql(selected_page)
                            st.success("Record saved across AppSheet and local MySQL.")
                            st.rerun()
                        else:
                            st.error(f"Save failed: {r.get('error')}")

    with tab_edit:
        if df.empty:
            st.info("No records available to edit in this module.")
        else:
            row_ids = df["id"].tolist()
            chosen_id = st.selectbox("Select Record ID to Edit", row_ids, key=f"edit_id_{selected_page}")
            row_idx = df.index[df["id"] == chosen_id][0]
            sheet_row_number = int(row_idx) + 2

            real_headers = st.session_state.get(f"headers_{selected_page}")
            if real_headers is None:
                _, real_headers = pull_sheet_to_mysql(selected_page)

            form_state_edit = {"values_so_far": {}}
            updated_data = {}
            cols_ui = st.columns(2)
            for idx, h in enumerate(real_headers):
                if str(h).strip():
                    col_db = to_col_name(h, idx)
                    cur_val = df.loc[row_idx, col_db] if col_db in df.columns else ""
                    updated_data[h] = render_smart_input(
                        cols_ui[idx % 2],
                        h,
                        cur_val,
                        f"edit_{selected_page}_{chosen_id}",
                        lookups,
                        form_state_edit,
                        tab_name=selected_page,
                    )

            if st.button("Update Entry", type="primary"):
                with st.spinner("Updating record live..."):
                    r = push_row_to_google(selected_page, "update", updated_data, row_number=sheet_row_number)
                    if r.get("ok"):
                        pull_sheet_to_mysql(selected_page)
                        st.success("Record updated across AppSheet and local MySQL.")
                        st.rerun()
                    else:
                        st.error(f"Update failed: {r.get('error')}")

if live_sync:
    time.sleep(AUTO_SYNC_SECONDS)
    st.rerun()
