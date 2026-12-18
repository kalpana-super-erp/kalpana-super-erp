import calendar as py_cal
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
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components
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

PARENT_CHILD_MAP = {
    "SO_Master": ("SO_Items", ["SO Number", "SO_Number", "SO No", "SO Master ID"], "Sale Order"),
    "Invoice_Master": ("Invoice_Items", ["Invoice No", "Invoice_No", "Invoice Number", "Invoice ID", "Invoice_ID", "SO Number"], "Invoice"),
    "GRN_Master": ("GRN_Items", ["GRN_ID", "GRN ID", "GRN No", "GRN Number", "PO_ID", "PO ID"], "GRN"),
    "Shortage_Master": ("Shortage_Items", ["Shortage ID", "Shortage_ID", "Shortage Master ID", "SO Number", "SO_Number"], "Shortage"),
    "Purchase_Master": ("Purchase_Items", ["PO Number", "PO_ID", "PO ID", "Purchase ID", "Purchase_ID"], "Purchase"),
    "BOM_Header": ("BOM_Details", ["BOM ID", "BOM_ID"], "BOM & Details"),
    "PO_Master": ("PO_Items", ["PO_ID", "PO ID", "PO Number"], "Purchase & PO Items"),
    "Inward_Master": ("Inward_Items", ["Inward ID", "Inward_ID"], "Inward & Items"),
    "Work_Order_Master": ("WO_Material_Issue", ["WO_ID", "WO ID", "Work Order"], "Work Order & Issues"),
    "Job_Order_Master": ("Job_Work_DC", ["JO_ID", "Job Order", "Vendor"], "Job Order & DC"),
    "Job_Work_DC": ("Job_Work_DC_Items", ["DC_ID", "DC No", "DC Number"], "Job Work DC"),
    "ENGINEERING CHANGE REQUEST": ("ECR_Affected_Items", ["ECR_ID", "ECR ID"], "ECR & Affected Items"),
    "Kaizen_Master": ("Kaizen_Approval", ["Kaizen_ID", "Kaizen ID"], "Kaizen & Approval"),
    "MoM_Master": ("MoM_Items", ["MoM_ID", "MoM ID"], "MoM"),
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
    "Customer NC Register": "Customer NC Register",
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
    "record_id": "Record ID",
    "year": "Year",
    "department": "Department",
    "task_name": "Task Name",
    "target_plan": "Target Plan",
    "target_plan_display": "Target Plan Display",
    "responsible_person": "Responsible Person",
    "ytd_avg": "YTD Avg",
    "so_master_id": "SO Master ID",
    "so_number": "Sale Order Number",
    "so_no": "Sale Order Number",
    "sale_order_no": "Sale Order Number",
    "so_date": "Sale Order Date",
    "customer_name": "Customer Name",
    "customer_id": "Customer ID",
    "customer_code": "Customer Code",
    "so_status": "Sale Order Status",
    "overall_status": "Overall Status",
    "status": "Status",
    "order_recived_by": "Order Received By",
    "order_received_by": "Order Received By",
    "mail_ref": "Mail Reference",
    "so_items_count": "Total Items",
    "combined_items_count": "Total Items",
    "combined_item_code": "Item Code",
    "combined_item_name": "Part Name",
    "combined_item_details": "Item Code - Part Name & Qty",
    "combined_qty": "Shortage Qty",
    "combined_rate": "Unit Rate",
    "combined_amount": "Total Amount",
    "combined_delivery_date": "Delivery Date",
    "combined_motor_part_number": "Motor Part Number",
    "combined_motor_name": "Motor Name",
    "combined_order_qty": "Order Qty",
    "combined_cust_delivery_date": "Customer Delivery Date",
    "combined_total_amount": "Total Amount",
    "combined_rev_no": "Revision No",
    "motor_part_number": "Motor Part Number",
    "part_number": "Part Number",
    "part_no": "Part Number",
    "motor_name": "Motor Name",
    "order_qty": "Order Qty",
    "qty": "Shortage Qty",
    "req_qty": "Required Qty",
    "po_qty": "PO Qty",
    "received_qty": "Received Qty",
    "balance_qty": "Balance Qty",
    "pending_qty": "Pending Qty",
    "cust_delivery_date": "Customer Delivery Date",
    "delivery_date": "Delivery Date",
    "delivery_bucket": "Delivery Category",
    "rate": "Unit Rate",
    "unit_price": "Unit Price",
    "total_amount": "Total Amount",
    "line_total": "Line Total",
    "rev_no": "Revision No",
    "shortage_master_id": "Shortage Master ID",
    "shortage_items": "Shortage Items",
    "shortage_item": "Part Name",
    "shortage_qty_nos": "Shortage Qty",
    "shortage_updated_by": "Shortage Updated By",
    "total_orders": "Total Sale Orders",
    "total_lines": "Total Line Items",
    "open_lines": "Open Line Items",
    "po_id": "PO Number",
    "po_number": "PO Number",
    "po_date": "PO Date",
    "grn_id": "GRN Number",
    "grn_date": "GRN Date",
    "wo_id": "Work Order Number",
    "bom_id": "BOM ID",
    "ecr_id": "ECR Number",
    "capa_id": "CAPA Number",
    "kaizen_id": "Kaizen ID",
    "mom_id": "MoM ID",
    "dc_id": "DC Number",
    "dc_no": "DC Number",
    "invoice_no": "Invoice Number",
    "invoice_date": "Invoice Date",
    "supplier_name": "Supplier Name",
    "vendor_name": "Vendor Name",
    "item_code": "Item Code",
    "item_name": "Part Name",
    "date_time": "Date Time",
    "uom": "UOM",
    "remarks": "Remarks",
    "created_by": "Created By",
    "updated_by": "Updated By",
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
    .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin: 6px 0 6px 0; }
    .kpi-card { border-radius: 7px; padding: 9px 12px; color: #ffffff; box-shadow: 0 3px 8px rgba(15, 23, 42, 0.14); }
    .kpi-blue { background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%); }
    .kpi-crimson { background: linear-gradient(135deg, #b91c1c 0%, #e11d48 100%); }
    .kpi-emerald { background: linear-gradient(135deg, #047857 0%, #10b981 100%); }
    .kpi-amber { background: linear-gradient(135deg, #b45309 0%, #f59e0b 100%); }
    .kpi-purple { background: linear-gradient(135deg, #6d28d9 0%, #a855f7 100%); }
    .kpi-label { font-size: 0.66rem; text-transform: uppercase; font-weight: 800; }
    .kpi-val { font-size: 1.18rem; font-weight: 900; margin: 2px 0; }
    .kpi-detail { font-size: 0.68rem; font-weight: 600; }
    .highlights-strip { display: flex; flex-wrap: wrap; gap: 8px; background: #f0f9ff; border: 1px solid #bae6fd; border-left: 4px solid #0ea5e9; border-radius: 6px; padding: 7px 11px; margin: 6px 0 8px 0; font-size: 0.74rem; }
    .hl-pill { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 999px; padding: 3px 10px; font-weight: 700; }
    .hl-pill.alert-pill { background: #fee2e2; border-color: #fca5a5; color: #991b1b; }
    .hl-pill.ok-pill { background: #dcfce7; border-color: #86efac; color: #166534; }
    .screen-heading { font-size: 0.85rem; font-weight: 800; color: #1e3a8a; border-left: 4px solid #2563eb; background: #f8fafc; padding: 5px 10px; border-radius: 0 5px 5px 0; margin: 10px 0 6px 0; }
    .color-legend { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px 10px; margin: 4px 0 8px 0; font-size: 0.72rem; font-weight: 600; }
    .legend-swatch { width: 14px; height: 14px; border-radius: 3px; border: 1px solid rgba(15, 23, 42, 0.25); display: inline-block; }
    .sw-crossed { background: #fee2e2; } .sw-7days { background: #fef3c7; } .sw-upcoming { background: #dbeafe; }
    .sw-id { background: #e0f2fe; } .sw-code { background: #dcfce7; } .sw-shortage { background: #fee2e2; }
    .ov-panel { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 9px; padding: 10px 12px; margin-bottom: 10px; }
    .ov-panel-head { display: flex; justify-content: space-between; align-items: center; padding-bottom: 6px; margin-bottom: 8px; border-bottom: 2px solid #e2e8f0; }
    .ov-panel-title { font-size: 0.90rem; font-weight: 900; color: #0f172a; }
    .appsheet-obj-table { width: 100%; border-collapse: collapse; background: #ffffff; }
    .appsheet-obj-table th { background: #1e3a8a; color: #ffffff; font-size: 0.70rem; padding: 6px; border: 1px solid #cbd5e1; }
    .appsheet-obj-table td { border: 1px solid #cbd5e1; padding: 5px 6px; font-size: 0.71rem; }
    .obj-dept-banner td { background: #e0f2fe !important; color: #0c4a6e !important; font-weight: 900 !important; }
    .obj-st-bad { background: #fee2e2 !important; color: #991b1b !important; font-weight: 800 !important; text-align: center !important; }
    .obj-st-good { background: #dcfce7 !important; color: #166534 !important; font-weight: 800 !important; text-align: center !important; }
    .obj-st-warn { background: #fef3c7 !important; color: #92400e !important; font-weight: 800 !important; text-align: center !important; }
    .cal-grid-table { width: 100%; border-collapse: collapse; table-layout: fixed; background: #ffffff; }
    .cal-grid-table th { background: #1e3a8a; color: #ffffff; font-size: 0.72rem; padding: 6px 4px; border: 1px solid #cbd5e1; }
    .cal-day-cell { border: 1px solid #cbd5e1; height: 82px; vertical-align: top; padding: 3px 4px; }
    .cal-day-num { font-size: 0.72rem; font-weight: 800; text-align: right; }
    .cal-pill { font-size: 0.62rem; font-weight: 700; padding: 2px 4px; border-radius: 3px; margin-bottom: 2px; color: #fff; }
    .pill-upcoming { background: #2563eb; } .pill-crossed { background: #dc2626; } .pill-completed { background: #059669; }
    .badge-good { background: #dcfce7; color: #166534; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; }
    .badge-bad { background: #fee2e2; color: #991b1b; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; }
    .badge-warn { background: #fef3c7; color: #92400e; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; }
    .badge-blue { background: #dbeafe; color: #1e40af; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; }
    .qc-card { background: #ffffff; border: 1px solid #dce5ef; border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; }
    .qc-head { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #eef2f6; padding-bottom: 7px; margin-bottom: 9px; }
    .priority-badge { background: #d62839; color: #fff; padding: 2px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 800; }
    .login-box { max-width: 460px; margin: 28px auto; background: #ffffff; border: 1px solid #cbd5e1; border-top: 5px solid #1d4ed8; border-radius: 12px; padding: 22px 24px; }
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
    if not st.session_state.get("auth_user"):
        token = str(st.query_params.get("auth", "") or "")
        verified_user = _verify_session_token(token, users_db)
        if verified_user:
            _sync_user_session(verified_user)
            return
    if st.session_state.get("auth_user"):
        return

    st.markdown('<div class="erp-banner"><div class="erp-banner-title">KALPANA SUPER ERP</div><div class="erp-banner-sub">Single Sign-In &bull; Stay Signed In</div></div>', unsafe_allow_html=True)
    st.markdown('<div class="login-box">', unsafe_allow_html=True)
    st.markdown("### Sign In to ERP")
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
            st.session_state["active_dept"] = "Sales & Dispatch" if "Sales & Dispatch" in depts else (depts[0] if depts else "Manage App")
            log_audit("LOGIN_SUCCESS", f"Signed in as {rec.get('role')}")
            st.rerun()
        else:
            log_audit("LOGIN_FAILED", f"Failed login attempt for '{username}'")
            st.error("Invalid username, password, or inactive account.")
    st.markdown("</div>", unsafe_allow_html=True)
    st.stop()


# ================= CORE HELPERS =================
def normalize_text_key(val: str) -> str:
    return " ".join(str(val or "").split()).strip().lower()


def normalize_text_display(val: str) -> str:
    return " ".join(str(val or "").split()).strip()


def _looks_like_hex_id(val: str) -> bool:
    s = normalize_text_display(val)
    return bool(s and re.fullmatch(r"[0-9a-fA-F]{6,16}", s))


def format_professional_header(col_name: str, tab_name: str = "") -> str:
    raw = str(col_name or "").strip()
    low = raw.lower()
    if low == "id":
        return "Sl.No"
    if low in PROFESSIONAL_COLUMN_MAP:
        return PROFESSIONAL_COLUMN_MAP[low]
    clean = re.sub(r"^combined_", "", low)
    if clean in PROFESSIONAL_COLUMN_MAP:
        return PROFESSIONAL_COLUMN_MAP[clean]
    words = [w for w in clean.split("_") if w]
    acronyms = {"so", "po", "grn", "wo", "bom", "ecr", "capa", "mom", "dc", "id", "uom", "qty", "no", "hr", "qa", "gst", "pan", "ytd"}
    return " ".join(w.upper() if w in acronyms else w.capitalize() for w in words) or raw


def mask_cost_columns(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or has_action("view_costs"):
        return df
    cost_cols = [c for c in df.columns if any(k in str(c).lower() for k in ("rate", "amount", "price", "total", "invoice", "debit"))]
    return df.drop(columns=cost_cols, errors="ignore")


def apply_customer_name_mapping(df: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    if df.empty or not lookups:
        return df
    code_to_cust = lookups.get("customer_code_to_name", {})
    if not code_to_cust:
        return df
    out = df.copy()
    for col in out.columns:
        if "customer" in str(col).lower() and "name" in str(col).lower():
            out[col] = out[col].apply(lambda x: code_to_cust.get(normalize_text_key(x), normalize_text_display(x)))
    return out


def prepare_display_dataframe(df: pd.DataFrame, lookups: dict, tab_name: str = "") -> pd.DataFrame:
    if df.empty:
        return df
    clean_df = mask_cost_columns(df.drop(columns=["synced_at"], errors="ignore").copy())
    clean_df = apply_customer_name_mapping(clean_df, lookups)
    rename_map, used = {}, set()
    for c in clean_df.columns:
        nice = format_professional_header(c, tab_name)
        if nice in used:
            nice = f"{nice} ({c})"
        used.add(nice)
        rename_map[c] = nice
    return clean_df.rename(columns=rename_map)


def is_meaningful_shortage(val) -> bool:
    return normalize_text_display(val).upper() not in ("", "-", "NONE", "0", "0.0", "NAN", "NA", "NIL")


def extract_nos_from_text(text: str) -> float:
    s = str(text or "").strip()
    if not s:
        return 0.0
    m_unit = re.search(r"(\d+(?:\.\d+)?)\s*(?:nos|no\.?|pcs|pc|qty)\b", s, flags=re.IGNORECASE)
    if m_unit:
        try:
            return float(m_unit.group(1))
        except ValueError:
            pass
    return 0.0


def split_shortage_entries(raw_shortage: str):
    txt = str(raw_shortage or "").strip()
    if not is_meaningful_shortage(txt):
        return []
    return [(normalize_text_display(p), extract_nos_from_text(p)) for p in re.split(r"[\r\n]+|\s*;\s*|\s*\|\s*", txt) if normalize_text_display(p)]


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


def parse_to_date(val: str) -> date:
    s = (val or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    return date.today()


def try_parse_date(val: str):
    s = (val or "").strip()
    if not s or s == "-":
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    return None


def classify_delivery_3_categories(raw_date_val, today_dt: date = None):
    ref_today = today_dt or date.today()
    s = normalize_text_display(raw_date_val)
    if not s or s == "-":
        return ("NO_DATE", "No Date", None)
    parsed = None
    for part in s.split("|"):
        pd_obj = try_parse_date(part.strip())
        if pd_obj and (parsed is None or pd_obj < parsed):
            parsed = pd_obj
    if parsed is None:
        return ("NO_DATE", "No Date", None)
    diff_days = (parsed - ref_today).days
    if diff_days < 0:
        return ("CROSSED", f"Date Crossed ({abs(diff_days)}d ago)", diff_days)
    if diff_days <= 7:
        return ("WITHIN_7_DAYS", f"Within 7 Days ({'Today' if diff_days == 0 else f'In {diff_days}d'})", diff_days)
    return ("UPCOMING", f"Upcoming (In {diff_days}d)", diff_days)


def attach_delivery_category_column(df: pd.DataFrame, del_col: str, today_dt: date = None) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    ref_today = today_dt or date.today()
    codes, labels = [], []
    for _, r in out.iterrows():
        raw_d = r.get(del_col, "") if del_col and del_col in out.columns else ""
        c_code, c_lbl, _ = classify_delivery_3_categories(raw_d, ref_today)
        codes.append(c_code)
        labels.append(c_lbl)
    out["_del_cat_code"] = codes
    out["delivery_bucket"] = labels
    return out


def parse_float(val) -> float:
    try:
        cleaned = re.sub(r"[^0-9.\-]", "", str(val or ""))
        return float(cleaned) if cleaned else 0.0
    except Exception:
        return 0.0


def _parse_numeric_metric(val):
    s = normalize_text_display(val)
    if not s or s == "-":
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", s.replace("%", "").replace(",", "").strip())
    return float(m.group(0)) if m else None


def _recompute_ytd_from_months(row_dict: dict, headers_list: list) -> str:
    month_keys = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
    nums, has_pct = [], False
    for h in headers_list:
        hl = str(h or "").strip().lower()
        if any(mk in hl for mk in month_keys):
            raw_v = str(row_dict.get(h, "") or "")
            if "%" in raw_v:
                has_pct = True
            nv = _parse_numeric_metric(raw_v)
            if nv is not None and nv != 0.0:
                nums.append(nv)
    if not nums:
        return normalize_text_display(row_dict.get("YTD_Avg") or row_dict.get("YTD") or "")
    avg_val = sum(nums) / len(nums)
    return f"{avg_val:.1f}%" if has_pct else f"{avg_val:,.1f}"


def style_erp_dataframe(df: pd.DataFrame):
    if df.empty or len(df) > 120:
        return df

    def highlight_row(row):
        styles = [""] * len(row)
        row_cat = ""
        for col_name, val in row.items():
            if "delivery category" in str(col_name).lower():
                s_val = str(val).upper()
                if "DATE CROSSED" in s_val:
                    row_cat = "CROSSED"
                elif "WITHIN 7 DAYS" in s_val:
                    row_cat = "WITHIN_7_DAYS"
                elif "UPCOMING" in s_val:
                    row_cat = "UPCOMING"
        for i, (col_name, val) in enumerate(row.items()):
            c_low = str(col_name).lower()
            s_val = str(val).strip().upper()
            if "delivery category" in c_low:
                styles[i] = (
                    "background-color: #fee2e2; color: #991b1b; font-weight: 800;"
                    if row_cat == "CROSSED"
                    else "background-color: #fef3c7; color: #92400e; font-weight: 800;"
                    if row_cat == "WITHIN_7_DAYS"
                    else "background-color: #dbeafe; color: #1e40af; font-weight: 800;"
                )
            elif i == 0 or c_low in ("sl.no", "id"):
                styles[i] = "background-color: #e0f2fe; color: #0c4a6e; font-weight: 700; text-align: center;"
            elif "status" in c_low:
                if any(k in s_val for k in ("NOT ACHIEVED", "OPEN", "PENDING", "OVERDUE", "REJECTED")):
                    styles[i] = "background-color: #fee2e2; color: #991b1b; font-weight: 700;"
                elif any(k in s_val for k in ("ACHIEVED", "CLOSED", "COMPLETED", "APPROVED", "GOOD")):
                    styles[i] = "background-color: #dcfce7; color: #166534; font-weight: 700;"
        return styles

    return df.style.apply(highlight_row, axis=1)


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
        st.session_state[f"last_sync_{tab_name}"] = time.time()
        st.session_state[f"mem_df_{tab_name}"] = pd.DataFrame(columns=["id"])
        return 0, []
    raw_headers, data_rows = rows[0], rows[1:]
    seen, col_names = {}, []
    for i, h in enumerate(raw_headers):
        base = to_col_name(h, i)
        cnt = seen.get(base, 0) + 1
        seen[base] = cnt
        col_names.append(base if cnt == 1 else f"{base}_{cnt}")
    mem_records, row_num = [], 1
    for r in data_rows:
        vals = [
            normalize_display_date(str(r[i]).strip()) if (i < len(r) and "date" in col_names[i] and "updated" not in col_names[i]) else (str(r[i]).strip() if i < len(r) else "")
            for i in range(len(col_names))
        ]
        if any(vals):
            rec = {"id": str(row_num)}
            for c_i, c_name in enumerate(col_names):
                rec[c_name] = vals[c_i]
            mem_records.append(rec)
            row_num += 1
    st.session_state[f"mem_df_{tab_name}"] = pd.DataFrame(mem_records) if mem_records else pd.DataFrame(columns=["id"] + col_names)
    st.session_state[f"headers_{tab_name}"] = raw_headers
    st.session_state[f"last_sync_{tab_name}"] = time.time()
    return len(mem_records), raw_headers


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


def push_row_to_google(tab_name: str, action: str, data: dict, row_number: int = None):
    payload = {"key": SECRET_KEY, "action": action, "sheet": tab_name, "data": data}
    if row_number is not None:
        payload["rowNumber"] = row_number
    res = requests.post(WEB_APP_URL, json=payload, timeout=30, verify=False).json()
    if res.get("ok"):
        log_audit(f"SHEET_{action.upper()}", f"Row {row_number or 'new'} saved", sheet=tab_name)
    return res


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
            employees.append({"emp_id": eid, "name": nm, "dept": dept, "suggested_user": re.sub(r"[^a-z0-9]+", "_", nm.lower()).strip("_")})
    return employees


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
    sheet_xml = f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(rows_xml)}</sheetData></worksheet>'
    wb_xml = '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Export" sheetId="1" r:id="rId1"/></sheets></workbook>'
    wb_rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
    root_rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    ct_xml = '<Types xmlns="http://schemas.openxmlformats.org/package/types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
    mem = io.BytesIO()
    with zipfile.ZipFile(mem, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct_xml)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return mem.getvalue()


def build_reference_lookups():
    lookups = {"customers": [], "customer_code_to_name": {}, "customer_name_to_code": {}, "motors": [], "motor_uom_map": {}, "item_codes": [], "item_names": [], "code_to_name": {}, "code_to_uom": {}, "item_key_to_code": {}, "item_key_to_name": {}, "suppliers": []}
    df_c = load_local_df("Customer_Master", auto_pull_if_missing=False)
    if not df_c.empty:
        name_col = next((c for c in df_c.columns if "customer" in c and "name" in c), df_c.columns[min(1, len(df_c.columns) - 1)])
        code_cols = [c for c in df_c.columns if c not in ("id", "synced_at", name_col) and any(k in c for k in ("id", "code", "key", "no"))]
        uniq_c = {}
        for _, r in df_c.iterrows():
            disp = normalize_text_display(r.get(name_col, ""))
            if not disp:
                continue
            uniq_c.setdefault(normalize_text_key(disp), disp)
            for cc in code_cols:
                cv = normalize_text_display(r.get(cc, ""))
                if cv:
                    lookups["customer_code_to_name"][normalize_text_key(cv)] = disp
                    lookups["customer_name_to_code"].setdefault(normalize_text_key(disp), cv)
        lookups["customers"] = sorted(uniq_c.values(), key=str.lower)
    return lookups


def render_color_legend():
    st.markdown(
        '<div class="color-legend"><b>Colour Code:</b>'
        '<span><span class="legend-swatch sw-crossed"></span> Overdue</span>'
        '<span><span class="legend-swatch sw-7days"></span> &le;7 Days</span>'
        '<span><span class="legend-swatch sw-upcoming"></span> Upcoming</span>'
        '<span><span class="legend-swatch sw-id"></span> ID/Sl.No</span>'
        '<span><span class="legend-swatch sw-code"></span> Code</span>'
        '<span><span class="legend-swatch sw-shortage"></span> Shortage</span></div>',
        unsafe_allow_html=True,
    )


def render_employee_permissions_page():
    if not has_action("manage_app"):
        st.error("Permission Denied: Only Admin / Manage App users can set Employee Permissions.")
        return
    st.markdown('<div class="screen-heading">Employee Permissions — Pick from Employee_Master &amp; Set Access</div>', unsafe_allow_html=True)
    employees = get_employees_from_master()
    users_db = st.session_state["users_db"]

    if employees:
        labels = [f"{e['emp_id']} - {e['name']} ({e['dept']})" if e["emp_id"] else f"{e['name']} ({e['dept']})" for e in employees]
        idx = st.selectbox("Select Employee from Employee_Master", range(len(employees)), format_func=lambda i: labels[i])
        emp = employees[idx]
    else:
        emp = {"emp_id": "", "name": "", "dept": "", "suggested_user": ""}

    match_u = next((u for u, cfg in users_db.items() if cfg.get("name", "").lower() == emp["name"].lower() or u == emp["suggested_user"]), "")
    ex = users_db.get(match_u, {})

    with st.form("emp_perm_form"):
        c1, c2, c3, c4 = st.columns(4)
        emp_id = c1.text_input("Employee ID", value=ex.get("emp_id", emp["emp_id"]))
        emp_name = c2.text_input("Employee Name", value=ex.get("name", emp["name"]))
        username = c3.text_input("Login Username", value=match_u or emp["suggested_user"]).strip().lower()
        password = c4.text_input("Password (blank = keep)", type="password")
        c5, c6 = st.columns(2)
        role_preset = c5.selectbox("Role Preset", list(ROLE_PRESETS.keys()), index=list(ROLE_PRESETS.keys()).index(ex.get("role", "Operator")))
        is_active = c6.checkbox("Active", value=ex.get("active", True))
        base_p = ROLE_PRESETS[role_preset]
        depts_sel = st.multiselect("Departments", ALL_DEPT_NAMES, default=ex.get("departments", base_p["departments"]))
        pages_sel = st.multiselect("Pages / Sheets", ALL_PAGE_CODES, default=ex.get("pages", base_p["pages"]))
        cur_actions = set(ex.get("actions", base_p["actions"]))
        act_cols = st.columns(5)
        enabled_actions = [act for i, act in enumerate(ALL_ACTIONS) if act_cols[i % 5].checkbox(act, value=(act in cur_actions), key=f"emp_act_{act}")]
        if st.form_submit_button("Save Employee Credentials & Permissions", type="primary"):
            if username:
                salt = ex.get("salt") or uuid.uuid4().hex[:12]
                pw_hash = _hash_password(password, salt) if password else ex.get("pw_hash") or _hash_password("Emp@2026", salt)
                users_db[username] = {"emp_id": emp_id, "emp_name": emp_name, "name": emp_name or username.title(), "role": role_preset, "active": is_active, "salt": salt, "pw_hash": pw_hash, "departments": depts_sel, "pages": pages_sel, "actions": enabled_actions}
                log_audit("EMP_PERMISSIONS_SAVED", f"{emp_name} ({username}) actions={enabled_actions}", sheet="Employee_Master")
                st.success(f"Saved permissions for {emp_name} ({username}).")
                st.rerun()

    st.dataframe(
        pd.DataFrame([{"Emp ID": c.get("emp_id", ""), "Employee": c.get("name", ""), "Username": u, "Role": c.get("role", ""), "Active": "Yes" if c.get("active", True) else "Locked", "Departments": ", ".join(c.get("departments", [])), "Permissions": ", ".join(c.get("actions", []))} for u, c in users_db.items()]),
        use_container_width=True,
        hide_index=True,
    )


def render_manage_app_console():
    if not has_action("manage_app"):
        st.error("Permission Denied: Only Admin / Manage App users can access this console.")
        return
    st.markdown('<div class="screen-heading">Manage App Console</div>', unsafe_allow_html=True)
    t1, t2, t3 = st.tabs(["Employee Permissions", "App & Sync", "Audit Log"])
    with t1:
        render_employee_permissions_page()
    with t2:
        c1, c2 = st.columns(2)
        if c1.button("Clear Cache & Reload", type="primary", use_container_width=True):
            st.cache_data.clear()
            st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
            log_audit("CACHE_CLEARED", "Cleared cache")
            st.rerun()
        c2.download_button("Export Users JSON", data=json.dumps(st.session_state["users_db"], indent=2).encode("utf-8"), file_name="users_rights_config.json", mime="application/json", use_container_width=True)
    with t3:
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

if not st.session_state.get("masters_initialized"):
    for m in MASTER_TABS_PRELOAD:
        if m in all_tabs and load_local_df(m, auto_pull_if_missing=False).empty:
            try:
                pull_sheet_to_store(m)
            except Exception:
                pass
    st.session_state["masters_initialized"] = True

lookups = build_reference_lookups()
allowed_depts = [d for d in ALL_DEPT_NAMES if any(can_access_page(d, p) for p in DEPARTMENTS[d])]
if st.session_state.get("active_dept") not in allowed_depts:
    st.session_state["active_dept"] = "Sales & Dispatch" if "Sales & Dispatch" in allowed_depts else (allowed_depts[0] if allowed_depts else "Manage App")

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
hb1.markdown(f'<div class="erp-banner"><div class="erp-banner-title">KALPANA SUPER ERP</div><div class="erp-banner-sub">{escape(current_user["name"])} ({escape(current_user["role"])}) &bull; Stay Signed In</div></div>', unsafe_allow_html=True)
hb2.markdown("<div style='padding-top:8px;'></div>", unsafe_allow_html=True)
if hb2.button("Logout", key="erp_logout_btn", use_container_width=True):
    log_audit("LOGOUT", "Signed out")
    st.session_state["auth_user"] = None
    if "auth" in st.query_params:
        del st.query_params["auth"]
    st.rerun()

# Hover Menu (preserves ?auth= token)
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
if has_action("add") and not selected_page.startswith("__") and tb2.button("+ New", key="tb_new_btn", type="primary", use_container_width=True):
    st.session_state["quick_action_mode"] = "add"
    st.rerun()
if has_action("edit") and not selected_page.startswith("__") and tb3.button("Edit", key="tb_edit_btn", type="secondary", use_container_width=True):
    st.session_state["quick_action_mode"] = "edit"
    st.rerun()
if tb4.button("Refresh", key="tb_refresh_btn", type="secondary", use_container_width=True):
    st.session_state["masters_initialized"] = False
    if not selected_page.startswith("__"):
        pull_sheet_to_store(selected_page, force_refresh=True)
        if selected_page in PARENT_CHILD_MAP:
            pull_sheet_to_store(PARENT_CHILD_MAP[selected_page][0], force_refresh=True)
    else:
        st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
    st.rerun()
live_sync = tb5.toggle("Auto-Sync", value=False, disabled=not has_action("auto_sync"), key="top_live_sync")
st.markdown("</div>", unsafe_allow_html=True)

# Routing
if selected_page == "__MANAGE_APP__":
    render_manage_app_console()
elif selected_page == "__EMPLOYEE_PERMISSIONS__":
    render_employee_permissions_page()
elif selected_page == "__OVERALL_DASHBOARD__":
    df_live_ov = apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups)
    df_qo_ov = load_local_df("Quality_Objectives_History")
    if df_qo_ov.empty:
        df_qo_ov = load_local_df("Quality_Objectives_Master")
    t1, t2 = st.tabs(["Quality Objectives", "Live Delivery Tracking"])
    with t1:
        st.dataframe(style_erp_dataframe(prepare_display_dataframe(df_qo_ov, lookups, "Quality_Objectives_History")), use_container_width=True, hide_index=True, height=440)
    with t2:
        st.dataframe(style_erp_dataframe(prepare_display_dataframe(df_live_ov, lookups, "Live_Tracking")), use_container_width=True, hide_index=True, height=440)
elif selected_page in ("__DASHBOARD__", "__SO_360__"):
    df_live = attach_delivery_category_column(apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups), "cust_delivery_date")
    render_color_legend()
    disp = prepare_display_dataframe(df_live.drop(columns=["_del_cat_code"], errors="ignore"), lookups, "Live_Tracking")
    if not disp.empty and has_action("export"):
        st.download_button("Export Excel (.xlsx)", data=dataframe_to_xlsx_bytes(disp, screen_label), file_name=f"{screen_label}_{date.today()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=460)
elif selected_page == "__PERFORMANCE_CARD__":
    df_emp = load_local_df("Employee_Master")
    st.dataframe(style_erp_dataframe(prepare_display_dataframe(df_emp, lookups, "Employee_Master")), use_container_width=True, hide_index=True, height=460)
else:
    df = load_local_df(selected_page)
    disp = prepare_display_dataframe(df, lookups, selected_page)
    tab_names = ["List / View"]
    if has_action("add"):
        tab_names.append(PARENT_CHILD_MAP[selected_page][2] if selected_page in PARENT_CHILD_MAP else "Add Record")
    if has_action("edit"):
        tab_names.append("Edit Record")
    tabs = st.tabs(tab_names)
    with tabs[0]:
        render_color_legend()
        q = st.text_input("Search", key=f"q_{selected_page}")
        work = disp.copy()
        if q.strip() and not work.empty:
            ql = q.strip().lower()
            work = work[work.apply(lambda r: any(ql in str(v).lower() for v in r), axis=1)]
        if not work.empty and has_action("export"):
            st.download_button("Export Excel (.xlsx)", data=dataframe_to_xlsx_bytes(work, screen_label), file_name=f"{screen_label}_{date.today()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.dataframe(style_erp_dataframe(work), use_container_width=True, hide_index=True, height=460)
    idx_tab = 1
    if has_action("add"):
        with tabs[idx_tab]:
            headers_src = st.session_state.get(f"headers_{selected_page}") or pull_sheet_to_store(selected_page)[1]
            if headers_src:
                new_d, cols = {}, st.columns(2)
                for i, h in enumerate(headers_src):
                    if str(h).strip():
                        new_d[h] = cols[i % 2].text_input(h, key=f"add_{selected_page}_{h}")
                if st.button("Save Entry", type="primary", key=f"save_{selected_page}"):
                    r = push_row_to_google(selected_page, "add", new_d)
                    if r.get("ok"):
                        pull_sheet_to_store(selected_page, force_refresh=True)
                        st.success("Saved!")
                        st.rerun()
        idx_tab += 1
    if has_action("edit"):
        with tabs[idx_tab]:
            if not df.empty:
                chosen_id = st.selectbox("Select Sl.No", df["id"].tolist(), key=f"edit_id_{selected_page}")
                r_idx = df.index[df["id"] == chosen_id][0]
                headers_src = st.session_state.get(f"headers_{selected_page}") or pull_sheet_to_store(selected_page)[1]
                upd_d, cols = {}, st.columns(2)
                for i, h in enumerate(headers_src):
                    if str(h).strip():
                        col_db = to_col_name(h, i)
                        upd_d[h] = cols[i % 2].text_input(h, value=str(df.loc[r_idx, col_db] if col_db in df.columns else ""), key=f"edit_{selected_page}_{chosen_id}_{h}")
                c_u, c_d = st.columns(2)
                if c_u.button("Update Entry", type="primary", key=f"upd_{selected_page}"):
                    r = push_row_to_google(selected_page, "update", upd_d, row_number=int(r_idx) + 2)
                    if r.get("ok"):
                        pull_sheet_to_store(selected_page, force_refresh=True)
                        st.success("Updated!")
                        st.rerun()
                if has_action("delete") and c_d.button("Delete Entry", key=f"del_{selected_page}"):
                    r = push_row_to_google(selected_page, "delete", {}, row_number=int(r_idx) + 2)
                    if r.get("ok"):
                        pull_sheet_to_store(selected_page, force_refresh=True)
                        st.success("Deleted!")
                        st.rerun()

if live_sync and has_action("auto_sync"):
    time.sleep(AUTO_SYNC_SECONDS)
    st.rerun()
