import base64
import calendar as py_cal
import hashlib
import hmac
import io
import re
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

import pandas as pd
import requests
import streamlit as st
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(
    page_title="Super ERP",
    page_icon="K",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _get_secret(key: str, default: str) -> str:
    try:
        if "erp" in st.secrets and key in st.secrets["erp"]:
            return str(st.secrets["erp"][key])
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


# ================= CONFIGURATION =================
WEB_APP_URL = _get_secret(
    "WEB_APP_URL",
    "https://script.google.com/macros/s/AKfycbwiOvBxU1QfLDBxul390WTcZkBrzP_lAT_MsTv3__LnlF-erzAGyFC3XClFNPIkesvkzA/exec",
)
SECRET_KEY = _get_secret("SECRET_KEY", "SUPERAPP2026")
AUTO_SYNC_SECONDS = 60
IDLE_TIMEOUT_SECONDS = 30 * 60  # 30 minutes auto-logout on inactivity

DEFAULT_COMPANY_DETAILS = {
    "name": "KALPANA ENGINEERING WORKS",
    "print_name": "KALPANA ENGINEERING WORKS",
    "erp_title": "KALPANA SUPER ERP",
    "tagline": "Precision Electric Motors Portal",
    "billing_address": "68/3, Athipalayam Road, Chinnavedampatti, Coimbatore-641049",
    "delivery_address": "68/3, Athipalayam Road, Chinnavedampatti, Coimbatore-641049",
    "city": "Coimbatore",
    "state": "Tamil Nadu",
    "country": "India",
    "pincode": "641049",
    "phone_no": "0422-2331546,2332917,4376336",
    "fax": "0422-2330187",
    "mobile_no": "",
    "email": "kalpanamotors81@gmail.com",
    "website": "www.kalpanamotors.com",
    "currency": "Rs.",
    "finance_start": "01/04/2026",
    "finance_end": "31/03/2027",
    "book_from": "01/04/2026",
    "gstin": "33ALJPK2497D1Z5",
    "pan_it_no": "",
    "pf_no": "",
    "esi_no": "",
    "iec_no": "",
    "cin_no": "",
    "login_method": "User Name Password",
    "einv_user": "",
    "einv_pswd": "",
    "multiple_division": True,
    "lock_data": False,
    "since_year": 1981,
    "logo_data_uri": "",
    "iso_text": "",
}


def get_company_profile() -> dict:
    if "company_details" not in st.session_state or not isinstance(st.session_state["company_details"], dict):
        st.session_state["company_details"] = dict(DEFAULT_COMPANY_DETAILS)
    prof = st.session_state["company_details"]
    name = str(prof.get("name") or DEFAULT_COMPANY_DETAILS["name"]).strip() or DEFAULT_COMPANY_DETAILS["name"]
    print_name = str(prof.get("print_name") or name).strip() or name
    short_word = (name.split()[0] if name.split() else name).upper()
    erp_title = str(prof.get("erp_title") or f"{short_word} SUPER ERP").strip() or f"{short_word} SUPER ERP"
    try:
        since_year = int(prof.get("since_year") or 1981)
    except Exception:
        since_year = 1981
    years = max(1, date.today().year - since_year)
    return {
        **DEFAULT_COMPANY_DETAILS,
        **prof,
        "name": name,
        "print_name": print_name,
        "erp_title": erp_title,
        "since_year": since_year,
        "years": years,
        "since_text": f"SINCE {since_year} ({years}+ YRS)",
    }


COMPANY_NAME = "KALPANA ENGINEERING WORKS"
COMPANY_SINCE_YEAR = 1981
COMPANY_YEARS = max(1, date.today().year - COMPANY_SINCE_YEAR)
COMPANY_SINCE = f"SINCE {COMPANY_SINCE_YEAR} ({COMPANY_YEARS}+ YRS)"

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
        "BOM_Items",
        "ENGINEERING CHANGE REQUEST",
        "ECR_Affected_Items",
        "ECR_Sub_Items",
    ],
    "Master Planning": [
        "Work_Order_Master",
    ],
    "Sales & Dispatch": [
        "SO_Master",
        "Invoice_Master",
        "History",
    ],
    "Store": [
        "WO_Material_Issue",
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
        "__COMPANY_DETAILS__",
        "__EMPLOYEE_PERMISSIONS__",
    ],
}

ALL_DEPT_NAMES = list(DEPARTMENTS.keys())
NON_ADMIN_DEPTS = [d for d in ALL_DEPT_NAMES if d != "Manage App"]
ALL_PAGE_CODES = [p for pages in DEPARTMENTS.values() for p in pages]
VIEWER_PAGES = [p for d in NON_ADMIN_DEPTS for p in DEPARTMENTS[d]]

ROLE_PRESETS = {
    "Admin": {
        "departments": ALL_DEPT_NAMES,
        "pages": ALL_PAGE_CODES,
        "actions": list(ALL_ACTIONS),
    },
    "Manager": {
        "departments": NON_ADMIN_DEPTS,
        "pages": VIEWER_PAGES,
        "actions": ["view", "add", "edit", "delete", "approve", "export", "bulk_import", "view_costs", "auto_sync"],
    },
    "Operator": {
        "departments": ["Live Center", "Master Planning", "Sales & Dispatch", "Store", "Purchase", "Production", "Quality", "Maintenance"],
        "pages": [
            "__DASHBOARD__", "__SO_360__", "SO_Master", "GRN_Master", "Shortage_Master",
            "Inward_Master", "PO_Master", "Work_Order_Master", "WO_Material_Issue",
            "Production_Plan", "Job_Work_DC", "Production_Actual", "Customer NC Register",
            "CAPA_Log", "Breakdown Register",
        ],
        "actions": ["view", "add", "edit", "auto_sync"],
    },
    "Viewer": {
        "departments": NON_ADMIN_DEPTS,
        "pages": VIEWER_PAGES,
        "actions": ["view", "export"],
    },
}

PAGE_LABELS = {
    "__OVERALL_DASHBOARD__": "Overall Dashboard",
    "__DASHBOARD__": "Live Sale Order",
    "__SO_360__": "360 Order Tracker",
    "__PERFORMANCE_CARD__": "Performance Card",
    "__MANAGE_APP__": "Manage App Console",
    "__COMPANY_DETAILS__": "Company Details",
    "__EMPLOYEE_PERMISSIONS__": "Employee Permissions",
    "Work_Order_Master": "Work Order Master",
    "WO_Material_Issue": "WO Material Issue",
    "SO_Master": "Sale Order",
    "Invoice_Master": "Invoice",
    "GRN_Master": "GRN",
    "Shortage_Master": "Shortage",
    "Purchase_Master": "Purchase",
    "Job_Work_DC": "Job Work DC",
    "MoM_Master": "MoM",
    "Customer NC Register": "Customer NC Register",
}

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
    "wo_id": "WO ID",
    "wo_date": "WO Date",
    "wo_type": "WO Type",
    "motor_part_number": "Motor Part Number",
    "target_qty": "Target Qty",
    "due_date": "Due Date",
    "issue_id": "Issue ID",
    "item_code": "Item Code",
    "issued_qty": "Issued Qty",
    "issued_date": "Issued Date",
    "store_keeper_name": "Store Keeper Name",
    "reciver_name": "Receiver Name",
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
    .block-container { padding-top: 0.35rem !important; padding-bottom: 1.2rem !important; max-width: 99.5% !important; font-size: 0.82rem !important; }

    .erp-banner { background: linear-gradient(90deg, #091e3a 0%, #163a70 55%, #0284c7 100%); color: #ffffff; padding: 9px 15px; border-radius: 7px; margin-bottom: 7px; border-bottom: 3px solid #38bdf8; box-shadow: 0 3px 10px rgba(9, 30, 58, 0.22); display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 6px; }
    .erp-banner-title { font-size: 1.05rem; font-weight: 800; letter-spacing: 0.5px; color: #ffffff; }
    .erp-banner-sub { font-size: 0.72rem; color: #e0f2fe; font-weight: 500; }

    .freedom-menubar { position: relative; z-index: 999; background: linear-gradient(180deg, #f8fafc 0%, #e2e8f0 100%); border: 1px solid #94a3b8; border-left: 4px solid #1d4ed8; border-radius: 6px; padding: 4px 8px; margin-bottom: 8px; display: flex; flex-wrap: wrap; gap: 4px; }
    .dept-hover-item { position: relative; display: inline-block; }
    .dept-trigger { display: inline-block; padding: 5px 10px; font-size: 0.75rem; font-weight: 700; color: #0f172a; background: #ffffff; border: 1px solid #cbd5e1; border-radius: 4px; cursor: pointer; user-select: none; }
    .dept-trigger.active-dept { background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%); color: #ffffff; border-color: #1d4ed8; }
    .dept-hover-item:hover .dept-trigger { background: linear-gradient(135deg, #0f766e 0%, #0284c7 100%); color: #ffffff; border-color: #0f766e; }
    .dept-submenu { display: none; position: absolute; top: 100%; left: 0; min-width: 245px; max-height: 360px; overflow-y: auto; background: #ffffff; border: 1px solid #64748b; border-top: 3px solid #0284c7; border-radius: 0 6px 6px 6px; box-shadow: 0 10px 24px rgba(15, 23, 42, 0.20); z-index: 1000; padding: 4px 0; }
    .dept-hover-item:hover .dept-submenu { display: block; }
    .dept-sublink { display: block; padding: 6px 12px; font-size: 0.74rem; font-weight: 600; color: #1e293b !important; text-decoration: none !important; border-bottom: 1px solid #f1f5f9; }
    .dept-sublink:hover { background: #e0f2fe; color: #0369a1 !important; padding-left: 15px; }
    .dept-sublink.active-page { background: #dbeafe; color: #1d4ed8 !important; font-weight: 700; }

    .erp-toolbar { background: linear-gradient(180deg, #eff6ff 0%, #dbeafe 100%); border: 1px solid #93c5fd; border-left: 4px solid #0284c7; border-radius: 6px; padding: 5px 10px; margin: 6px 0 8px 0; }
    .erp-screen-title { font-size: 0.84rem; font-weight: 700; color: #0f172a; text-transform: uppercase; letter-spacing: 0.3px; padding-top: 6px; }

    .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin: 6px 0 6px 0; }
    .kpi-card { border-radius: 7px; padding: 9px 12px; color: #ffffff; box-shadow: 0 3px 8px rgba(15, 23, 42, 0.14); border: 1px solid rgba(255, 255, 255, 0.25); }
    .kpi-blue { background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%); }
    .kpi-crimson { background: linear-gradient(135deg, #b91c1c 0%, #e11d48 100%); }
    .kpi-emerald { background: linear-gradient(135deg, #047857 0%, #10b981 100%); }
    .kpi-amber { background: linear-gradient(135deg, #b45309 0%, #f59e0b 100%); }
    .kpi-purple { background: linear-gradient(135deg, #6d28d9 0%, #a855f7 100%); }
    .kpi-label { font-size: 0.66rem; text-transform: uppercase; letter-spacing: 0.45px; font-weight: 800; opacity: 0.96; }
    .kpi-val { font-size: 1.18rem; font-weight: 900; margin: 2px 0; line-height: 1.15; }
    .kpi-detail { font-size: 0.68rem; font-weight: 600; opacity: 0.96; }

    .screen-heading { font-size: 0.85rem; font-weight: 800; color: #1e3a8a; border-left: 4px solid #2563eb; background: #f8fafc; padding: 5px 10px; border-radius: 0 5px 5px 0; margin: 10px 0 6px 0; }

    .color-legend { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px 10px; margin: 4px 0 8px 0; font-size: 0.72rem; font-weight: 600; color: #1e293b; }
    .legend-title { font-weight: 800; color: #0f172a; margin-right: 4px; }
    .legend-item { display: inline-flex; align-items: center; gap: 5px; }
    .legend-swatch { width: 14px; height: 14px; border-radius: 3px; border: 1px solid rgba(15, 23, 42, 0.25); display: inline-block; }
    .sw-crossed { background: #fee2e2; } .sw-7days { background: #fef3c7; } .sw-upcoming { background: #dbeafe; }
    .sw-id { background: #e0f2fe; } .sw-code { background: #dcfce7; } .sw-shortage { background: #fee2e2; }

    .detail-drawer { background: linear-gradient(135deg, #ffffff 0%, #f0f9ff 100%); border: 2px solid #0284c7; border-left: 6px solid #1d4ed8; border-radius: 10px; padding: 12px 16px; margin: 8px 0 12px 0; box-shadow: 0 8px 24px rgba(15, 23, 42, 0.14); }
    .detail-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 8px; }
    .detail-cell { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; padding: 7px 10px; }
    .detail-cell-lbl { font-size: 0.65rem; font-weight: 800; text-transform: uppercase; color: #475569; }
    .detail-cell-val { font-size: 0.78rem; font-weight: 700; color: #0f172a; margin-top: 2px; word-break: break-word; }

    .ov-panel { background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%); border: 1px solid #cbd5e1; border-radius: 9px; padding: 10px 12px; margin-bottom: 10px; box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08); }
    .ov-panel-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; padding-bottom: 6px; margin-bottom: 8px; border-bottom: 2px solid #e2e8f0; }
    .ov-panel-title { font-size: 0.90rem; font-weight: 900; color: #0f172a; }

    .appsheet-obj-table { width: 100%; border-collapse: collapse; margin-top: 4px; background: #ffffff; }
    .appsheet-obj-table th { background: linear-gradient(180deg, #0f172a 0%, #1e3a8a 100%); color: #ffffff; font-size: 0.70rem; font-weight: 800; padding: 6px 6px; border: 1px solid #cbd5e1; text-align: left; }
    .appsheet-obj-table td { border: 1px solid #cbd5e1; padding: 5px 6px; font-size: 0.71rem; font-weight: 600; color: #0f172a; vertical-align: middle; }
    .obj-dept-banner td { background: linear-gradient(90deg, #e0f2fe 0%, #eff6ff 100%) !important; color: #0c4a6e !important; font-weight: 900 !important; font-size: 0.74rem !important; padding: 6px 8px !important; }
    .obj-task-cell { background: #f8fafc; font-weight: 800 !important; }
    .obj-target-cell { background: #fefce8; color: #78350f !important; font-weight: 700 !important; }
    .obj-num-cell { text-align: center !important; background: #f1f5f9; color: #1e293b !important; }
    .obj-num-active { text-align: center !important; background: #dbeafe !important; color: #1e3a8a !important; font-weight: 800 !important; }
    .obj-ytd-cell { text-align: center !important; background: #f3e8ff !important; color: #6b21a8 !important; font-weight: 800 !important; }
    .obj-st-bad { text-align: center !important; background: #fee2e2 !important; color: #991b1b !important; font-weight: 800 !important; }
    .obj-st-good { text-align: center !important; background: #dcfce7 !important; color: #166534 !important; font-weight: 800 !important; }
    .obj-st-warn { text-align: center !important; background: #fef3c7 !important; color: #92400e !important; font-weight: 800 !important; }

    .perm-card { background: linear-gradient(135deg, #ffffff 0%, #f0f9ff 100%); border: 1px solid #93c5fd; border-left: 5px solid #1d4ed8; border-radius: 10px; padding: 14px 16px; margin-bottom: 12px; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.08); }
    .company-hdr-bar { background: linear-gradient(90deg, #334155 0%, #475569 100%); color: #ffffff; text-align: center; font-weight: 800; letter-spacing: 0.8px; font-size: 0.96rem; padding: 8px 12px; border-radius: 8px 8px 0 0; margin-bottom: 10px; }
    .perm-table { width: 100%; border-collapse: collapse; background: #ffffff; border-radius: 8px; overflow: hidden; }
    .perm-table th { background: linear-gradient(90deg, #091e3a 0%, #1d4ed8 100%); color: #ffffff; font-size: 0.73rem; font-weight: 800; padding: 8px 8px; border: 1px solid #cbd5e1; text-align: left; }
    .perm-table td { border: 1px solid #cbd5e1; padding: 7px 8px; font-size: 0.72rem; font-weight: 600; color: #0f172a; vertical-align: middle; }
    .pill-admin { background: #dbeafe; color: #1e3a8a; border: 1px solid #60a5fa; padding: 2px 8px; border-radius: 999px; font-weight: 800; font-size: 0.69rem; }
    .pill-manager { background: #fef3c7; color: #92400e; border: 1px solid #fbbf24; padding: 2px 8px; border-radius: 999px; font-weight: 800; font-size: 0.69rem; }
    .pill-operator { background: #ede9fe; color: #5b21b6; border: 1px solid #a78bfa; padding: 2px 8px; border-radius: 999px; font-weight: 800; font-size: 0.69rem; }
    .pill-viewer { background: #dcfce7; color: #166534; border: 1px solid #4ade80; padding: 2px 8px; border-radius: 999px; font-weight: 800; font-size: 0.69rem; }
    .pw-chip { background: #fff7ed; color: #9a3412; border: 1px solid #fdba74; padding: 2px 7px; border-radius: 5px; font-family: monospace; font-weight: 800; font-size: 0.71rem; }

    .cal-grid-table { width: 100%; border-collapse: collapse; table-layout: fixed; background: #ffffff; }
    .cal-grid-table th { background: linear-gradient(180deg, #1e3a8a 0%, #0284c7 100%); color: #ffffff; font-size: 0.72rem; font-weight: 800; padding: 6px 4px; text-align: center; border: 1px solid #cbd5e1; }
    .cal-day-cell { border: 1px solid #cbd5e1; height: 98px; vertical-align: top; padding: 3px 4px; background: #ffffff; }
    .cal-day-cell.cal-muted { background: #f8fafc; color: #94a3b8; }
    .cal-day-cell.cal-today { background: #fefce8; border: 2px solid #eab308; }
    .cal-day-cell.cal-selected { outline: 2.5px solid #0f172a; box-shadow: inset 0 0 0 2px #38bdf8; }
    .cal-day-num { font-size: 0.72rem; font-weight: 800; color: #1e293b; text-align: right; margin-bottom: 2px; }
    .cal-box-link { display: block; text-decoration: none !important; color: inherit !important; width: 100%; height: 100%; }
    .cal-pill { font-size: 0.61rem; font-weight: 700; padding: 2px 4px; border-radius: 3px; margin-bottom: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .cal-pill.pill-upcoming { background: #2563eb; color: #ffffff; }
    .cal-pill.pill-crossed { background: #dc2626; color: #ffffff; }
    .cal-pill.pill-completed { background: #059669; color: #ffffff; }
    .cal-count-chip { display: inline-block; font-size: 0.60rem; font-weight: 800; background: #0f172a; color: #ffffff; border-radius: 999px; padding: 1px 6px; margin-top: 2px; }
    .cal-legend-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
    .cal-leg-pill { padding: 3px 10px; border-radius: 6px; font-size: 0.70rem; font-weight: 800; }
    .cal-leg-blue { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; }
    .cal-leg-red { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
    .cal-leg-green { background: #dcfce7; color: #166534; border: 1px solid #86efac; }

    .badge-good { background: #dcfce7; color: #166534; border: 1px solid #86efac; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .badge-blue { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .priority-badge { background: #d62839; color: #fff; padding: 2px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 800; }

    .qo-drill-drawer { background: linear-gradient(135deg, #ffffff 0%, #eff6ff 100%); border: 2px solid #1d4ed8; border-left: 6px solid #0f766e; border-radius: 10px; padding: 12px 16px; margin: 10px 0 12px 0; box-shadow: 0 10px 24px rgba(15, 23, 42, 0.14); }
    .qo-drill-sub { font-size: 0.74rem; font-weight: 700; color: #334155; margin-top: 2px; }

    .qc-panel { background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%); border: 2px solid #1e3a8a; border-left: 6px solid #0284c7; border-radius: 10px; padding: 14px 16px; margin: 12px 0; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.10); }
    .fishbone-wrap { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px; overflow-x: auto; margin-top: 8px; }
    .qc-result-box { background: #eff6ff; border: 1px solid #93c5fd; border-left: 5px solid #0f766e; border-radius: 8px; padding: 10px 14px; margin-top: 8px; font-size: 0.78rem; font-weight: 700; color: #0f172a; }

    .login-top-bar { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; background: linear-gradient(90deg, #fff7ed 0%, #eff6ff 55%, #fef3c7 100%); border: 1px solid #cbd5e1; border-bottom: 3px solid #d97706; border-radius: 12px; padding: 10px 16px; margin-bottom: 10px; }
    .login-brand-row { display: flex; align-items: center; gap: 12px; }
    .login-logo-box { width: 58px; height: 66px; object-fit: contain; border-radius: 6px; border: 1px solid #94a3b8; background: #ffffff; padding: 2px; }
    .login-company-h1 { font-size: 1.35rem; font-weight: 900; color: #091e3a; letter-spacing: 0.5px; line-height: 1.1; }
    .login-company-sub { font-size: 0.78rem; font-weight: 700; color: #0369a1; }
    .login-since-pill { display: inline-flex; align-items: center; gap: 8px; background: linear-gradient(135deg, #091e3a 0%, #1e3a8a 100%); color: #ffffff; font-weight: 900; font-size: 0.78rem; padding: 6px 14px; border-radius: 999px; border: 1px solid #f59e0b; }
    .login-years-chip { background: #f59e0b; color: #091e3a; font-weight: 900; font-size: 0.74rem; padding: 2px 8px; border-radius: 999px; }
    .login-side-card { background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%); border: 1px solid #cbd5e1; border-left: 4px solid #0284c7; border-radius: 10px; padding: 12px 14px; color: #0f172a; font-size: 0.78rem; line-height: 1.55; }
    .login-form-card { background: #ffffff; border: 1px solid #94a3b8; border-top: 4px solid #1d4ed8; border-radius: 12px; padding: 14px 18px 6px 18px; box-shadow: 0 8px 22px rgba(15, 23, 42, 0.10); }

    .motor-gallery-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-top: 12px; }
    .motor-card { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; overflow: hidden; box-shadow: 0 4px 12px rgba(15, 23, 42, 0.10); display: flex; flex-direction: column; }
    .motor-img-wrap { width: 100%; height: 190px; background: #ffffff; display: flex; align-items: center; justify-content: center; padding: 8px; overflow: hidden; }
    .motor-img-wrap img { width: 100%; height: 100%; object-fit: contain; display: block; }
    .motor-card-title { padding: 8px 10px; font-size: 0.78rem; font-weight: 800; color: #0f172a; text-align: center; background: linear-gradient(180deg, #f8fafc 0%, #e2e8f0 100%); border-top: 1px solid #cbd5e1; }
    .motor-card-sub { padding: 0 10px 8px 10px; font-size: 0.69rem; font-weight: 600; color: #475569; text-align: center; background: #e2e8f0; }
    .login-bottom-strip { margin-top: 10px; text-align: center; font-size: 0.82rem; font-weight: 800; color: #0f172a; background: #fff7ed; border: 1px solid #fed7aa; border-radius: 8px; padding: 7px 12px; }

    [data-testid="stDataFrame"] td, [data-testid="stDataFrame"] th { white-space: normal !important; word-wrap: break-word !important; overflow-wrap: anywhere !important; line-height: 1.35 !important; }
    @media (max-width: 900px) { .motor-gallery-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    @media (max-width: 768px) {
        .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
        .motor-gallery-grid { grid-template-columns: 1fr; }
        [data-testid="column"] { width: 100% !important; flex: 1 1 100% !important; min-width: 100% !important; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ================= AUTH, SIGNED TOKEN, 30-MIN IDLE TIMEOUT & AUDIT =================
def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def _sign_session_token(username: str, pw_hash: str, expires_at: int) -> str:
    payload = f"{username}.{expires_at}"
    sig = hmac.new(SECRET_KEY.encode("utf-8"), f"{payload}:{pw_hash[:16]}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{payload}.{sig}"


def _verify_session_token(token: str, users_db: dict) -> str:
    if not token:
        return ""
    parts = token.split(".")
    if len(parts) == 3:
        username, exp_str, sig = parts
        try:
            expires_at = int(exp_str)
        except ValueError:
            return ""
        if int(time.time()) > expires_at:
            return ""
        rec = users_db.get(username)
        if not rec or not rec.get("active", True):
            return ""
        expected = hmac.new(
            SECRET_KEY.encode("utf-8"),
            f"{username}.{expires_at}:{rec.get('pw_hash', '')[:16]}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[:24]
        return username if hmac.compare_digest(sig, expected) else ""
    if len(parts) == 2:
        username, sig = parts
        rec = users_db.get(username)
        if not rec or not rec.get("active", True):
            return ""
        expected = hmac.new(SECRET_KEY.encode("utf-8"), f"{username}:{rec.get('pw_hash', '')[:16]}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
        return username if hmac.compare_digest(sig, expected) else ""
    return ""


def _build_employee_password(emp_name: str) -> str:
    letters = re.sub(r"[^A-Za-z]", "", str(emp_name or "")).upper()
    prefix = (letters[:4] if letters else "USER").ljust(4, "X")
    return f"{prefix}@123"


def _build_employee_username(emp_name: str, emp_id: str, existing: set) -> str:
    slug = re.sub(r"[^a-z0-9]+", "", str(emp_name or "").lower())
    base = slug[:12] or re.sub(r"[^a-z0-9]+", "", str(emp_id or "").lower()) or "emp"
    if base not in existing:
        return base
    eid = re.sub(r"[^a-z0-9]+", "", str(emp_id or "").lower())
    if eid and f"{base}_{eid}" not in existing:
        return f"{base}_{eid}"
    i = 2
    while f"{base}{i}" in existing:
        i += 1
    return f"{base}{i}"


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
            "emp_id": "", "emp_name": name, "name": name, "role": role, "active": True,
            "default_password": pw, "salt": salt, "pw_hash": _hash_password(pw, salt),
            "departments": list(p["departments"]), "pages": list(p["pages"]), "actions": list(p["actions"]),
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
                    raw_pw = str(ucfg.get("password", ""))
                    pw_hash = str(ucfg.get("pw_hash", "")) or (_hash_password(raw_pw, salt) if raw_pw else "")
                    db[uk] = {
                        "emp_id": str(ucfg.get("emp_id", "")), "emp_name": str(ucfg.get("name", uk.title())),
                        "name": str(ucfg.get("name", uk.title())), "role": role, "active": bool(ucfg.get("active", True)),
                        "default_password": raw_pw or "Secret", "salt": salt, "pw_hash": pw_hash,
                        "departments": list(ucfg.get("departments", preset["departments"])),
                        "pages": list(ucfg.get("pages", preset["pages"])),
                        "actions": list(ucfg.get("actions", preset["actions"])),
                    }
        except Exception:
            pass
        st.session_state["users_db"] = db
    st.session_state.setdefault("auth_user", None)
    st.session_state.setdefault("_session_auth_token", "")
    st.session_state.setdefault("_session_expires_at", 0)
    st.session_state.setdefault("_last_activity_ts", 0.0)
    st.session_state.setdefault("_idle_logged_out_msg", False)
    st.session_state.setdefault("audit_logs", [])


def provision_employees_as_viewers(force: bool = False):
    df_emp = load_local_df("Employee_Master", auto_pull_if_missing=False)
    if df_emp.empty:
        return
    users_db = st.session_state.get("users_db", {})
    if not users_db:
        return
    if st.session_state.get("emp_users_provisioned") and not force:
        return

    id_col = next((c for c in df_emp.columns if "employee" in c and "id" in c), None) or next((c for c in df_emp.columns if c == "id"), None)
    name_col = next((c for c in df_emp.columns if "employee" in c and "name" in c), None) or next((c for c in df_emp.columns if "name" in c), None)
    if not name_col:
        return

    viewer_preset = ROLE_PRESETS["Viewer"]
    existing_keys = set(users_db.keys())
    emp_id_to_user = {str(v.get("emp_id", "")).strip(): k for k, v in users_db.items() if str(v.get("emp_id", "")).strip()}

    for _, row in df_emp.iterrows():
        emp_name = normalize_text_display(row.get(name_col, ""))
        if not emp_name:
            continue
        emp_id = normalize_text_display(row.get(id_col, "")) if id_col else ""
        pw = _build_employee_password(emp_name)
        salt = f"emp_salt_{re.sub(r'[^a-z0-9]', '', emp_name.lower())[:10]}"

        matched_u = emp_id_to_user.get(emp_id) if emp_id else None
        if not matched_u:
            for k, v in users_db.items():
                if normalize_text_key(v.get("name", "")) == normalize_text_key(emp_name):
                    matched_u = k
                    break

        if matched_u:
            rec = users_db[matched_u]
            rec["emp_id"] = emp_id or rec.get("emp_id", "")
            rec["emp_name"] = emp_name
            rec["name"] = emp_name
            rec["active"] = True
            if force or not rec.get("pw_hash"):
                stable_salt = rec.get("salt") or salt
                rec["role"] = "Viewer"
                rec["departments"] = list(viewer_preset["departments"])
                rec["pages"] = list(viewer_preset["pages"])
                rec["actions"] = ["view", "export"]
                rec["default_password"] = pw
                rec["salt"] = stable_salt
                rec["pw_hash"] = _hash_password(pw, stable_salt)
        else:
            uname = _build_employee_username(emp_name, emp_id, existing_keys)
            existing_keys.add(uname)
            users_db[uname] = {
                "emp_id": emp_id, "emp_name": emp_name, "name": emp_name, "role": "Viewer", "active": True,
                "default_password": pw, "salt": salt, "pw_hash": _hash_password(pw, salt),
                "departments": list(viewer_preset["departments"]), "pages": list(viewer_preset["pages"]), "actions": ["view", "export"],
            }
            if emp_id:
                emp_id_to_user[emp_id] = uname

    st.session_state["users_db"] = users_db
    st.session_state["emp_users_provisioned"] = True


def _clear_auth_session(idle_expired: bool = False):
    st.session_state["auth_user"] = None
    st.session_state["_session_auth_token"] = ""
    st.session_state["_session_expires_at"] = 0
    st.session_state["_last_activity_ts"] = 0.0
    st.session_state["_idle_logged_out_msg"] = bool(idle_expired)
    try:
        if "auth" in st.query_params:
            del st.query_params["auth"]
    except Exception:
        pass


def _sync_user_session(username: str):
    rec = st.session_state["users_db"][username]
    now_ts = int(time.time())
    expires_at = now_ts + IDLE_TIMEOUT_SECONDS
    st.session_state["auth_user"] = {
        "username": username, "emp_id": rec.get("emp_id", ""), "name": rec.get("name", username),
        "role": rec.get("role", "Viewer"), "departments": list(rec.get("departments", [])),
        "pages": list(rec.get("pages", [])), "actions": list(rec.get("actions", [])),
    }
    tok = _sign_session_token(username, rec.get("pw_hash", ""), expires_at)
    st.session_state["_session_auth_token"] = tok
    st.session_state["_session_expires_at"] = expires_at
    st.session_state["_last_activity_ts"] = float(now_ts)
    st.session_state["_idle_logged_out_msg"] = False
    try:
        st.query_params["auth"] = tok
    except Exception:
        pass


def log_audit(event: str, detail: str, sheet: str = ""):
    user = st.session_state.get("auth_user") or {}
    logs = st.session_state.get("audit_logs", [])
    logs.insert(0, {"timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"), "user": user.get("username", "anonymous"), "role": user.get("role", "-"), "event": event, "sheet": sheet, "detail": detail})
    st.session_state["audit_logs"] = logs[:500]


def has_action(action_name: str) -> bool:
    u = st.session_state.get("auth_user") or {}
    role = u.get("role", "Viewer")
    if role == "Admin":
        return True
    if role == "Viewer":
        return action_name in ("view", "export")
    return action_name in (u.get("actions") or [])


def can_access_page(dept_name: str, page_code: str) -> bool:
    u = st.session_state.get("auth_user") or {}
    if not u:
        return False
    role = u.get("role", "Viewer")
    if role == "Admin":
        return True
    if dept_name == "Manage App" or page_code in ("__MANAGE_APP__", "__COMPANY_DETAILS__", "__EMPLOYEE_PERMISSIONS__"):
        return False
    if role == "Viewer":
        return dept_name in NON_ADMIN_DEPTS and page_code in VIEWER_PAGES
    return dept_name in set(u.get("departments") or []) and page_code in set(u.get("pages") or [])


def _file_to_data_uri(path: Path, mime: str) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _load_logo_data_uri() -> str:
    prof = get_company_profile()
    if prof.get("logo_data_uri"):
        return str(prof["logo_data_uri"])
    for p in (Path("logo.png"), Path("assets/logo.png"), Path("static/logo.png")):
        if p.exists():
            try:
                return _file_to_data_uri(p, "image/png")
            except Exception:
                pass
    short_title = (prof["name"].split()[0] if prof["name"].split() else "ERP")[:10]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="90" height="104" viewBox="0 0 90 104">'
        '<defs><radialGradient id="kg" cx="50%" cy="45%" r="60%"><stop offset="0%" stop-color="#0ea5e9"/><stop offset="100%" stop-color="#1e1b6b"/></radialGradient></defs>'
        '<rect x="3" y="3" width="84" height="76" rx="6" fill="url(#kg)" stroke="#1e1b6b" stroke-width="2"/>'
        f'<text x="45" y="46" fill="#ffffff" font-family="Georgia,serif" font-style="italic" font-weight="bold" font-size="18" text-anchor="middle">{escape(short_title)}</text>'
        '<path d="M12 58 L78 46" stroke="#f1f5f9" stroke-width="3.2" stroke-linecap="round"/>'
        '<text x="45" y="73" fill="#7dd3fc" font-family="Arial,sans-serif" font-weight="bold" font-size="8" text-anchor="middle">SUPER ERP</text>'
        f'<text x="45" y="96" fill="#0f172a" font-family="Arial,sans-serif" font-weight="bold" font-size="11" text-anchor="middle">Since {prof["since_year"]}</text>'
        '</svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _get_clean_motor_cards() -> list:
    specs = [
        ("Standard Motors (0.25 HP - 20 HP)", "IE2 / IE3 Foot & Flange Induction", ["std_motor.jpg", "std_motor.jpeg", "std_motor.png", "std_motor.webp", "white_motor.jpg", "white_motor.jpeg"]),
        ("Vibrator Motors (Special)", "Double Side Shaft Screening & Compaction Drive", ["vibrator.jpg", "vibrator.jpeg", "vibrator.png", "vibrator.webp", "double_shaft.jpg", "double_shaft.jpeg"]),
        ("Long Shaft Motors", "Extended Shaft Blower & Mixer Builds", ["long_shaft.jpg", "long_shaft.jpeg", "long_shaft.png", "long_shaft.webp"]),
        ("OEM & Custom Assemblies", "Brake Motor & Special Voltage Builds", ["oem_motor.jpg", "oem_motor.jpeg", "oem_motor.png", "oem_motor.webp", "brake_motor.jpg", "brake_motor.jpeg"]),
    ]
    base_dir = Path(__file__).resolve().parent
    search_roots = [base_dir / "assets" / "motors", base_dir / "assets", base_dir, Path("assets/motors"), Path("assets"), Path(".")]
    out = []
    for title, sub, filenames in specs:
        img_src = ""
        for fname in filenames:
            for root in search_roots:
                p = root / fname
                if p.exists() and p.is_file() and p.stat().st_size > 0:
                    ext = p.suffix.lower()
                    mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
                    try:
                        img_src = _file_to_data_uri(p, mime)
                        break
                    except Exception:
                        pass
            if img_src:
                break
        out.append((title, sub, img_src))
    return out


def render_login_gate():
    init_auth_and_audit()
    users_db = st.session_state["users_db"]
    now_ts = float(time.time())

    if st.session_state.get("auth_user"):
        uname = st.session_state["auth_user"].get("username", "")
        last_act = float(st.session_state.get("_last_activity_ts", now_ts) or now_ts)
        if now_ts - last_act > IDLE_TIMEOUT_SECONDS:
            log_audit("SESSION_TIMEOUT", f"Auto-logged out {uname} after 30 mins idle")
            _clear_auth_session(idle_expired=True)
        elif uname in users_db and users_db[uname].get("active", True):
            if not st.query_params.get("auth") and st.session_state.get("_session_auth_token"):
                try:
                    st.query_params["auth"] = st.session_state["_session_auth_token"]
                except Exception:
                    pass
            st.session_state["_last_activity_ts"] = now_ts
            return

    if not st.session_state.get("auth_user"):
        tok_candidate = str(st.query_params.get("auth", "") or "") or str(st.session_state.get("_session_auth_token", "") or "")
        if tok_candidate:
            if not st.session_state.get("emp_users_provisioned"):
                try:
                    pull_sheet_to_store("Employee_Master")
                    users_db = st.session_state["users_db"]
                except Exception:
                    pass
            verified = _verify_session_token(tok_candidate, users_db)
            if verified:
                _sync_user_session(verified)
                return
            st.session_state["_idle_logged_out_msg"] = True

    prof = get_company_profile()
    logo_uri = _load_logo_data_uri()
    st.markdown(
        f'<div class="login-top-bar">'
        f'<div class="login-brand-row"><img class="login-logo-box" src="{logo_uri}" alt="Company Logo"/>'
        f'<div><div class="login-company-h1">{escape(prof["name"])}</div><div class="login-company-sub">{escape(prof["erp_title"])} &bull; {escape(prof["tagline"])}</div></div></div>'
        f'<div class="login-since-pill">SINCE {prof["since_year"]} <span class="login-years-chip">{prof["years"]}+ YEARS</span></div></div>',
        unsafe_allow_html=True,
    )
    if st.session_state.get("_idle_logged_out_msg"):
        st.warning("Session expired after 30 minutes of inactivity. Please sign in again.")

    col_l, col_m, col_r = st.columns([3.2, 4.6, 3.2], gap="medium")
    with col_l:
        st.markdown(
            '<div class="login-side-card">'
            '<div style="font-weight:900;color:#091e3a;margin-bottom:4px;">ERP Advantages</div>'
            '&bull; Live Sale Order &amp; Shortage Tracking<br/>'
            '&bull; WO-Driven Planning, Issue &amp; Actuals<br/>'
            '&bull; Role-Based Access &amp; Audit Trail<br/>'
            '&bull; Instant Excel Export &amp; Sheet Sync'
            '</div>',
            unsafe_allow_html=True,
        )
    with col_m:
        st.markdown('<div class="login-form-card"><div style="font-size:1.02rem;font-weight:900;color:#091e3a;text-align:center;margin-bottom:6px;">Sign In to ERP</div>', unsafe_allow_html=True)
        with st.form("erp_login_form", clear_on_submit=False):
            u = st.text_input("Username").strip().lower()
            p = st.text_input("Password", type="password")
            ok = st.form_submit_button("Login", type="primary", use_container_width=True)
        if ok:
            rec = users_db.get(u)
            if rec and rec.get("active", True) and rec.get("pw_hash") and _hash_password(p, rec.get("salt", "")) == rec.get("pw_hash"):
                _sync_user_session(u)
                depts = st.session_state["auth_user"]["departments"]
                st.session_state["active_dept"] = "Live Center" if "Live Center" in depts else (depts[0] if depts else "Manage App")
                log_audit("LOGIN_SUCCESS", f"Signed in as {rec.get('role')}")
                st.rerun()
            else:
                log_audit("LOGIN_FAILED", f"Failed login for '{u}'")
                st.error("Invalid credentials or inactive account.")
        st.markdown("</div>", unsafe_allow_html=True)
    with col_r:
        st.markdown(
            '<div class="login-side-card" style="border-left-color:#d97706;">'
            '<div style="font-weight:900;color:#091e3a;margin-bottom:4px;">Motor Range</div>'
            '&bull; Standard Motors: 0.25 HP - 20 HP<br/>'
            '&bull; Double Side Shaft Vibrator Motors<br/>'
            '&bull; Long Shaft Motors<br/>'
            '&bull; Brake Motors &amp; Custom OEM'
            '</div>',
            unsafe_allow_html=True,
        )

    cards_html = "".join(
        f'<div class="motor-card">'
        f'<div class="motor-img-wrap">'
        + (f'<img src="{escape(src)}" alt="{escape(title)}" loading="lazy"/>' if src else '')
        + f'</div>'
        f'<div class="motor-card-title">{escape(title)}</div>'
        f'<div class="motor-card-sub">{escape(sub)}</div>'
        f'</div>'
        for title, sub, src in _get_clean_motor_cards()
    )
    st.markdown(
        f'<div class="motor-gallery-grid">{cards_html}</div>'
        f'<div class="login-bottom-strip">{escape(prof["name"])} &bull; {escape(prof["since_text"])}</div>',
        unsafe_allow_html=True,
    )
    st.stop()


# ================= CORE HELPERS =================
def normalize_text_key(val: str) -> str:
    return " ".join(str(val or "").split()).strip().lower()


def normalize_text_display(val: str) -> str:
    return " ".join(str(val or "").split()).strip()


def _safe_float(val, default: float = 0.0) -> float:
    try:
        s = re.sub(r"[^0-9.\-]", "", str(val or "").strip())
        return float(s) if s not in ("", ".", "-") else default
    except Exception:
        return default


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
    drop_cols = [c for c in df.columns if any(k in str(c).lower() for k in ("rate", "amount", "price", "total", "invoice", "debit"))]
    return df.drop(columns=drop_cols, errors="ignore")


def apply_customer_name_mapping(df: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    if df.empty or not lookups:
        return df
    code_to_cust = lookups.get("customer_code_to_name", {})
    if not code_to_cust:
        return df
    out = df.copy()
    for col in out.columns:
        if "customer" in str(col).lower() and "name" in str(col).lower():
            out[col] = out[col].map(lambda x: code_to_cust.get(normalize_text_key(x), normalize_text_display(x)))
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
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:nos|no\.?|pcs|pc|qty)\b", s, flags=re.IGNORECASE) or re.search(r"(?:[-–:]|\s)\s*(\d+(?:\.\d+)?)\s*\)?\s*$", s)
    return float(m.group(1)) if m else 0.0


def split_shortage_entries(raw_shortage: str):
    txt = str(raw_shortage or "").strip()
    if not is_meaningful_shortage(txt):
        return []
    norm = re.sub(r"[\r\n]+|\s*\|\s*|\s*;\s*", " | ", txt)
    parts = []
    for chunk in norm.split(" | "):
        chunk = normalize_text_display(chunk)
        if not chunk:
            continue
        marked = re.sub(r"(\b\d+(?:\.\d+)?\s*(?:nos|no\.?|pcs|pc|qty))\s+(?=(?:[A-Z0-9]{2,}[\-_]?)?[A-Z0-9]{4,})", r"\1|||", chunk, flags=re.IGNORECASE)
        for tok in marked.split("|||"):
            t = normalize_text_display(tok)
            if is_meaningful_shortage(t):
                parts.append(t)
    parsed = []
    for p in parts:
        qty_nos = extract_nos_from_text(p)
        code_m = re.match(r"^([A-Za-z0-9\-_/]+)\s*[-–:]\s*(.+)$", p)
        parsed.append({"item_code": code_m.group(1).strip() if code_m else "-", "item_desc": code_m.group(2).strip() if code_m else p, "qty_nos": qty_nos, "raw": p})
    return parsed


def _clean_indic_month_date(val: str) -> str:
    s = normalize_text_display(val)
    if not s or s == "-":
        return s
    replacements = [
        (r"जन[^\s/-]*", "01"), (r"फर[^\s/-]*|फ़र[^\s/-]*", "02"), (r"मार[^\s/-]*", "03"),
        (r"अप्र[^\s/-]*", "04"), (r"मई[^\s/-]*", "05"), (r"जून[^\s/-]*", "06"),
        (r"जुला[^\s/-]*", "07"), (r"अग[^\s/-]*", "08"), (r"सित[^\s/-]*", "09"),
        (r"अक्त[^\s/-]*|अक्टूबर|अक्टू[^\s/-]*", "10"), (r"नव[^\s/-]*", "11"), (r"दिस[^\s/-]*", "12"),
    ]
    out = s
    for pat, m_num in replacements:
        out = re.sub(pat, m_num, out, flags=re.IGNORECASE)
    m = re.match(r"^(\d{1,2})\s*[-/. ]+\s*(\d{1,2})\s*[-/. ]+\s*(\d{2,4})$", out)
    if m:
        d_i, m_i, y_s = int(m.group(1)), int(m.group(2)), m.group(3)
        y_i = int(y_s) + 2000 if len(y_s) == 2 else int(y_s)
        if 1 <= d_i <= 31 and 1 <= m_i <= 12:
            return f"{d_i:02d}/{m_i:02d}/{y_i:04d}"
    return out


def normalize_display_date(val: str) -> str:
    s = _clean_indic_month_date(val)
    if not s or s == "-":
        return s
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d.%m.%Y"):
        try:
            return datetime.strptime(s[:19], fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    dt = pd.to_datetime(s, dayfirst=True, errors="coerce")
    return dt.strftime("%d/%m/%Y") if pd.notna(dt) else s


def try_parse_date(val: str):
    s = _clean_indic_month_date(val)
    if not s or s == "-":
        return None
    s_clean = s.split(" ")[0].strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%d.%m.%Y", "%d-%b-%y", "%d-%b-%Y", "%d-%B-%y", "%d-%B-%Y", "%d/%b/%y", "%d/%b/%Y"):
        try:
            return datetime.strptime(s_clean, fmt).date()
        except ValueError:
            continue
    try:
        dt = pd.to_datetime(s, dayfirst=True, errors="coerce")
        if pd.notna(dt):
            return dt.date()
    except Exception:
        pass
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
    diff = (parsed - ref_today).days
    if diff < 0:
        return ("CROSSED", f"Date Crossed ({abs(diff)}d ago)", diff)
    if diff <= 7:
        return ("WITHIN_7_DAYS", f"Within 7 Days ({'Today' if diff == 0 else f'In {diff}d'})", diff)
    return ("UPCOMING", f"Upcoming (In {diff}d)", diff)


def style_erp_dataframe(df: pd.DataFrame):
    if df.empty or len(df) > 250:
        return df

    def highlight_row(row):
        styles = [""] * len(row)
        has_shortage = any("shortage" in str(c).lower() and is_meaningful_shortage(v) for c, v in row.items())
        row_cat = ""
        for col_name, val in row.items():
            if "delivery category" in str(col_name).lower() or "delivery_bucket" in str(col_name).lower():
                sv = str(val).upper()
                row_cat = "CROSSED" if "DATE CROSSED" in sv else ("WITHIN_7_DAYS" if "WITHIN 7 DAYS" in sv else ("UPCOMING" if "UPCOMING" in sv else ""))
        for i, (col_name, val) in enumerate(row.items()):
            cl, sv = str(col_name).lower(), str(val).strip().upper()
            wrap = "white-space: normal; word-wrap: break-word; overflow-wrap: break-word; vertical-align: middle;"
            if "delivery category" in cl or "delivery_bucket" in cl:
                styles[i] = (
                    f"background-color: #fee2e2; color: #991b1b; font-weight: 800; {wrap}" if row_cat == "CROSSED"
                    else f"background-color: #fef3c7; color: #92400e; font-weight: 800; {wrap}" if row_cat == "WITHIN_7_DAYS"
                    else f"background-color: #dbeafe; color: #1e40af; font-weight: 800; {wrap}" if row_cat == "UPCOMING"
                    else f"background-color: #f1f5f9; color: #475569; {wrap}"
                )
            elif "delivery date" in cl:
                styles[i] = (
                    f"background-color: #fef2f2; color: #dc2626; font-weight: 800; {wrap}" if row_cat == "CROSSED"
                    else f"background-color: #fffbeb; color: #b45309; font-weight: 800; {wrap}" if row_cat == "WITHIN_7_DAYS"
                    else f"background-color: #eff6ff; color: #1d4ed8; font-weight: 800; {wrap}"
                )
            elif i == 0 or cl in ("id", "sl.no", "record id"):
                styles[i] = f"background-color: #e0f2fe; color: #0369a1; font-weight: 800; text-align: center; {wrap}"
            elif "wo id" in cl or "sale order number" in cl or "code" in cl:
                styles[i] = f"background-color: #ecfdf5; color: #047857; font-weight: 700; {wrap}"
            elif "shortage" in cl and is_meaningful_shortage(val):
                styles[i] = f"background-color: #fee2e2; color: #b91c1c; font-weight: 800; {wrap}"
            elif has_shortage:
                styles[i] = f"background-color: #fff1f2; color: #0f172a; {wrap}"
            elif "status" in cl:
                if any(k in sv for k in ("NOT ACHIEVED", "NOT MET", "OPEN", "PENDING", "OVERDUE", "REJECTED", "PARTIAL", "MISSING")):
                    styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 800; text-align: center; {wrap}"
                elif any(k in sv for k in ("ACHIEVED", "MET", "CLOSE", "CLOSED", "COMPLETED", "APPROVED", "GOOD", "READY")):
                    styles[i] = f"background-color: #dcfce7; color: #166534; font-weight: 800; text-align: center; {wrap}"
                else:
                    styles[i] = wrap
            else:
                styles[i] = wrap
        return styles

    return df.style.apply(highlight_row, axis=1)


def to_col_name(header: str, idx: int) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", str(header).strip().lower()).strip("_") or f"col_{idx + 1}"
    return f"c_{clean}" if clean[0].isdigit() else clean[:60]


@st.cache_data(ttl=180, show_spinner=False)
def cached_fetch_tabs():
    r = requests.get(WEB_APP_URL, params={"key": SECRET_KEY}, timeout=15, verify=False).json()
    return r.get("sheets", []) if r.get("ok") else []


@st.cache_data(ttl=180, show_spinner=False)
def cached_fetch_sheet_rows(tab_name: str, cache_bust: int = 0):
    r = requests.get(WEB_APP_URL, params={"key": SECRET_KEY, "sheet": tab_name}, timeout=25, verify=False).json()
    if not r.get("ok"):
        raise RuntimeError(r.get("error", f"Failed to sync {tab_name}"))
    return r.get("rows", [])


def pull_sheet_to_store(tab_name: str, force_refresh: bool = False):
    bust = int(st.session_state.get("cache_bust", 0)) + (1 if force_refresh else 0)
    if force_refresh:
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
    recs, rn = [], 1
    for r in data_rows:
        vals = [
            normalize_display_date(str(r[i]).strip()) if (i < len(r) and ("date" in col_names[i] or col_names[i] == "date") and "updated" not in col_names[i])
            else (str(r[i]).strip() if i < len(r) else "")
            for i in range(len(col_names))
        ]
        if any(vals):
            rec = {"id": str(rn)}
            rec.update({col_names[i]: vals[i] for i in range(len(col_names))})
            recs.append(rec)
            rn += 1
    st.session_state[f"mem_df_{tab_name}"] = pd.DataFrame(recs) if recs else pd.DataFrame(columns=["id"] + col_names)
    st.session_state[f"headers_{tab_name}"] = raw_headers
    st.session_state[f"last_sync_{tab_name}"] = time.time()
    if tab_name == "Employee_Master":
        provision_employees_as_viewers(force=False)
    return len(recs), raw_headers


def push_row_to_google(tab_name: str, action: str, data: dict, row_number: int = None):
    payload = {"key": SECRET_KEY, "action": action, "sheet": tab_name, "data": data}
    if row_number is not None:
        payload["rowNumber"] = row_number
    res = requests.post(WEB_APP_URL, json=payload, timeout=30, verify=False).json()
    if res.get("ok"):
        log_audit(f"SHEET_{action.upper()}", f"Row {row_number or 'new'}", sheet=tab_name)
    return res


def load_local_df(tab_name: str, auto_pull_if_missing: bool = True) -> pd.DataFrame:
    k = f"mem_df_{tab_name}"
    if k in st.session_state and not st.session_state[k].empty:
        return st.session_state[k]
    if auto_pull_if_missing:
        try:
            pull_sheet_to_store(tab_name)
            return st.session_state.get(k, pd.DataFrame())
        except Exception:
            return pd.DataFrame()
    return st.session_state.get(k, pd.DataFrame())


def _find_col(df: pd.DataFrame, candidates: list):
    if df is None or df.empty:
        return None
    cols = [str(c) for c in df.columns]
    for cand in candidates:
        c_low = cand.lower()
        if c_low in cols:
            return c_low
    for cand in candidates:
        c_low = cand.lower()
        for c in cols:
            if c_low in c:
                return c
    return None


def _get_fy_suffix(ref_date: date = None) -> str:
    d = ref_date or date.today()
    start_y = d.year if d.month >= 4 else d.year - 1
    end_y = start_y + 1
    return f"{start_y % 100:02d}-{end_y % 100:02d}"


def generate_next_wo_id(ref_date: date = None) -> str:
    fy = _get_fy_suffix(ref_date)
    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=False)
    max_seq = 0
    if not df_wo.empty:
        wo_col = _find_col(df_wo, ["wo_id", "work_order_no", "wo_no"])
        if wo_col:
            for val in df_wo[wo_col].tolist():
                m = re.search(r"WO/(\d+)-(\d{2}-\d{2})", str(val or "").strip(), flags=re.IGNORECASE)
                if m and m.group(2) == fy:
                    max_seq = max(max_seq, int(m.group(1)))
    return f"WO/{max_seq + 1:03d}-{fy}"


def _get_motor_options() -> list:
    df_m = load_local_df("Motor_Master", auto_pull_if_missing=True)
    opts = []
    if not df_m.empty:
        pn_col = _find_col(df_m, ["part_number", "motor_part_number", "part_no", "item_code"])
        nm_col = _find_col(df_m, ["part_name", "motor_name", "description", "item_name"])
        for _, r in df_m.iterrows():
            pn = normalize_text_display(r.get(pn_col, "")) if pn_col else ""
            nm = normalize_text_display(r.get(nm_col, "")) if nm_col else ""
            if pn:
                lbl = f"{pn} - {nm}" if nm else pn
                if lbl not in opts:
                    opts.append(lbl)
    if not opts:
        df_p = load_local_df("Process_Master", auto_pull_if_missing=False)
        if not df_p.empty:
            pn_col = _find_col(df_p, ["part_number", "part_no"])
            nm_col = _find_col(df_p, ["part_name", "description"])
            for _, r in df_p.iterrows():
                pn = normalize_text_display(r.get(pn_col, "")) if pn_col else ""
                nm = normalize_text_display(r.get(nm_col, "")) if nm_col else ""
                if pn:
                    lbl = f"{pn} - {nm}" if nm else pn
                    if lbl not in opts:
                        opts.append(lbl)
    return opts


def _extract_part_number(motor_selection: str) -> str:
    s = normalize_text_display(motor_selection)
    return s.split(" - ", 1)[0].strip() if " - " in s else s


def get_bom_items_for_part(part_number: str) -> list:
    """Returns list of dicts: {item_code, item_name, bom_qty, uom} from BOM sheets if available."""
    pn_key = normalize_text_key(_extract_part_number(part_number))
    if not pn_key:
        return []
    items = []
    for tab in ("BOM_Items", "BOM_Details", "BOM_Header"):
        df_b = load_local_df(tab, auto_pull_if_missing=False)
        if df_b.empty:
            continue
        p_col = _find_col(df_b, ["parent_item_code", "motor_part_number", "part_number", "bom_id"])
        ic_col = _find_col(df_b, ["item_code", "child_item_code", "component_code", "material_code"])
        in_col = _find_col(df_b, ["item_name", "component_name", "material_name", "description"])
        q_col = _find_col(df_b, ["bom_qty", "qty_per_unit", "req_qty", "qty", "quantity"])
        u_col = _find_col(df_b, ["uom", "unit"])
        if p_col and ic_col:
            for _, r in df_b.iterrows():
                if normalize_text_key(r.get(p_col, "")) == pn_key:
                    ic = normalize_text_display(r.get(ic_col, ""))
                    if ic:
                        items.append({
                            "item_code": ic,
                            "item_name": normalize_text_display(r.get(in_col, ic)) if in_col else ic,
                            "bom_qty": max(0.0, _safe_float(r.get(q_col, 1.0), 1.0)) if q_col else 1.0,
                            "uom": normalize_text_display(r.get(u_col, "NOS")) if u_col else "NOS",
                        })
        if items:
            break
    return items


def get_store_stock_map() -> dict:
    stock = {}
    for tab in ("Items_Master", "Store_Stock", "Stock_Adjustment_Master"):
        df_s = load_local_df(tab, auto_pull_if_missing=False)
        if df_s.empty:
            continue
        ic_col = _find_col(df_s, ["item_code", "part_number", "code"])
        q_col = _find_col(df_s, ["closing_stock", "current_stock", "stock_qty", "balance_qty", "qty"])
        if ic_col and q_col:
            for _, r in df_s.iterrows():
                k = normalize_text_key(r.get(ic_col, ""))
                if k:
                    stock[k] = _safe_float(r.get(q_col, 0.0), 0.0)
    return stock


def deduct_store_stock_local(item_code: str, qty: float):
    k = normalize_text_key(item_code)
    rem = float(qty)
    for tab in ("Items_Master", "Store_Stock"):
        df_s = load_local_df(tab, auto_pull_if_missing=False)
        if df_s.empty:
            continue
        ic_col = _find_col(df_s, ["item_code", "part_number", "code"])
        q_col = _find_col(df_s, ["closing_stock", "current_stock", "stock_qty", "balance_qty", "qty"])
        if ic_col and q_col:
            out = df_s.copy()
            for idx, r in out.iterrows():
                if normalize_text_key(r.get(ic_col, "")) == k:
                    cur = _safe_float(r.get(q_col, 0.0), 0.0)
                    out.at[idx, q_col] = str(max(0.0, cur - rem))
            st.session_state[f"mem_df_{tab}"] = out


def get_wo_issued_totals(wo_id: str) -> dict:
    """Returns dict of {item_code_key: total_issued_qty}."""
    df_iss = load_local_df("WO_Material_Issue", auto_pull_if_missing=False)
    totals = {}
    if df_iss.empty:
        return totals
    wo_col = _find_col(df_iss, ["wo_id", "work_order_no"])
    ic_col = _find_col(df_iss, ["item_code", "part_number"])
    q_col = _find_col(df_iss, ["issued_qty", "qty"])
    if not (wo_col and ic_col and q_col):
        return totals
    w_key = normalize_text_key(wo_id)
    for _, r in df_iss.iterrows():
        if normalize_text_key(r.get(wo_col, "")) == w_key:
            ik = normalize_text_key(r.get(ic_col, ""))
            totals[ik] = totals.get(ik, 0.0) + _safe_float(r.get(q_col, 0.0), 0.0)
    return totals


def get_wo_actual_produced_qty(wo_id: str) -> float:
    df_act = load_local_df("Production_Actual", auto_pull_if_missing=False)
    df_plan = load_local_df("Production_Plan", auto_pull_if_missing=False)
    if df_act.empty:
        return 0.0
    plan_to_wo = {}
    if not df_plan.empty:
        pid_col = _find_col(df_plan, ["plan_id"])
        wo_col = _find_col(df_plan, ["work_order_no", "wo_id"])
        if pid_col and wo_col:
            for _, r in df_plan.iterrows():
                plan_to_wo[normalize_text_key(r.get(pid_col, ""))] = normalize_text_key(r.get(wo_col, ""))

    act_wo_col = _find_col(df_act, ["work_order_no", "wo_id"])
    act_pid_col = _find_col(df_act, ["plan_id"])
    act_q_col = _find_col(df_act, ["actual_qty", "qty"])
    if not act_q_col:
        return 0.0
    w_key = normalize_text_key(wo_id)
    total = 0.0
    for _, r in df_act.iterrows():
        row_wo = normalize_text_key(r.get(act_wo_col, "")) if act_wo_col else ""
        if not row_wo and act_pid_col:
            row_wo = plan_to_wo.get(normalize_text_key(r.get(act_pid_col, "")), "")
        if row_wo == w_key:
            total += _safe_float(r.get(act_q_col, 0.0), 0.0)
    return total


def check_wo_material_issue_complete(wo_id: str, motor_part_number: str, target_qty: float) -> tuple:
    """Returns (is_complete: bool, missing_items: list[str])."""
    bom = get_bom_items_for_part(motor_part_number)
    if not bom:
        # If no BOM items are defined in sheet, allow only if at least one issue exists for WO
        issued_map = get_wo_issued_totals(wo_id)
        if sum(issued_map.values()) <= 0:
            return False, [f"No material issued yet for {wo_id} (BOM not found for {motor_part_number})"]
        return True, []
    issued_map = get_wo_issued_totals(wo_id)
    missing = []
    for b in bom:
        req = b["bom_qty"] * max(0.0, float(target_qty))
        iss = issued_map.get(normalize_text_key(b["item_code"]), 0.0)
        if iss + 1e-6 < req:
            missing.append(f"{b['item_code']} (Req: {req:g}, Issued: {iss:g})")
    return (len(missing) == 0), missing


def compute_wo_status(wo_id: str, target_qty: float) -> str:
    actual_qty = get_wo_actual_produced_qty(wo_id)
    tgt = max(0.0, float(target_qty))
    if tgt > 0 and actual_qty + 1e-6 >= tgt:
        return "Completed"
    if actual_qty > 0:
        return "Partial"
    return "Pending"


def sync_wo_status_to_sheet_and_mem(wo_id: str):
    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=False)
    if df_wo.empty:
        return
    wo_col = _find_col(df_wo, ["wo_id", "work_order_no"])
    qty_col = _find_col(df_wo, ["target_qty", "qty"])
    st_col = _find_col(df_wo, ["status"])
    if not (wo_col and st_col):
        return
    w_key = normalize_text_key(wo_id)
    headers = st.session_state.get("headers_Work_Order_Master") or list(df_wo.columns)
    out = df_wo.copy()
    for idx, r in out.iterrows():
        if normalize_text_key(r.get(wo_col, "")) == w_key:
            tgt = _safe_float(r.get(qty_col, 0.0), 0.0) if qty_col else 0.0
            new_st = compute_wo_status(wo_id, tgt)
            out.at[idx, st_col] = new_st
            row_data = {h: str(out.at[idx, to_col_name(h, i)] if to_col_name(h, i) in out.columns else "") for i, h in enumerate(headers) if str(h).strip()}
            row_data["Status"] = new_st
            try:
                push_row_to_google("Work_Order_Master", "update", row_data, row_number=int(idx) + 2)
            except Exception:
                pass
    st.session_state["mem_df_Work_Order_Master"] = out


def build_reference_lookups():
    lookups = {"customers": [], "customer_code_to_name": {}, "customer_name_to_code": {}}
    df_c = load_local_df("Customer_Master", auto_pull_if_missing=False)
    if not df_c.empty:
        name_col = next((c for c in df_c.columns if "customer" in c and "name" in c), df_c.columns[min(1, len(df_c.columns) - 1)])
        code_cols = [c for c in df_c.columns if c not in ("id", "synced_at", name_col) and any(k in c for k in ("id", "code", "key", "no"))]
        uniq = {}
        for _, r in df_c.iterrows():
            disp = normalize_text_display(r.get(name_col, ""))
            if not disp:
                continue
            dk = normalize_text_key(disp)
            uniq.setdefault(dk, disp)
            for cc in code_cols:
                cv = normalize_text_display(r.get(cc, ""))
                if cv:
                    lookups["customer_code_to_name"][normalize_text_key(cv)] = disp
                    lookups["customer_name_to_code"].setdefault(dk, cv)
        lookups["customers"] = sorted(uniq.values(), key=str.lower)
    return lookups


def _get_employee_options() -> list:
    df_emp = load_local_df("Employee_Master", auto_pull_if_missing=True)
    names = []
    if not df_emp.empty:
        name_col = next((c for c in df_emp.columns if "employee" in c and "name" in c), None) or next((c for c in df_emp.columns if "name" in c), None)
        if name_col:
            for v in df_emp[name_col].tolist():
                s = normalize_text_display(v)
                if s and s not in names:
                    names.append(s)
    default_owner = "SATHIS KUMAR .M"
    if default_owner not in names:
        names.insert(0, default_owner)
    return names


def dataframe_to_xlsx_bytes(df: pd.DataFrame, sheet_name: str = "Export"):
    if df is None or df.empty:
        df = pd.DataFrame({"Sl.No": [1], "Info": ["No records"]})
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            df.to_excel(w, index=False, sheet_name=re.sub(r"[\\/*?:\[\]]", "_", sheet_name)[:31] or "Sheet1")
        data = buf.getvalue()
        if data[:2] == b"PK":
            return data, "xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    except Exception:
        pass
    safe_sheet = escape(re.sub(r"[\\/*?:\[\]]", "_", sheet_name)[:31] or "Sheet1")
    cols = [escape(str(c)) for c in df.columns]
    header_xml = "<Row>" + "".join(f'<Cell><Data ss:Type="String">{c}</Data></Cell>' for c in cols) + "</Row>"
    body_rows = []
    for _, row in df.iterrows():
        cells = []
        for c in df.columns:
            v = row[c]
            if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == "":
                cells.append('<Cell><Data ss:Type="String"></Data></Cell>')
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                cells.append(f'<Cell><Data ss:Type="Number">{v}</Data></Cell>')
            else:
                cells.append(f'<Cell><Data ss:Type="String">{escape(str(v))}</Data></Cell>')
        body_rows.append("<Row>" + "".join(cells) + "</Row>")
    xml_doc = (
        '<?xml version="1.0"?>'
        '<?mso-application progid="Excel.Sheet"?>'
        '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">'
        f'<Worksheet ss:Name="{safe_sheet}"><Table>{header_xml}{"".join(body_rows)}</Table></Worksheet></Workbook>'
    )
    return xml_doc.encode("utf-8"), "xls", "application/vnd.ms-excel"


def _download_table_button(label: str, df: pd.DataFrame, sheet_name: str, base_filename: str, key: str, use_container_width: bool = False):
    payload, ext, mime = dataframe_to_xlsx_bytes(df, sheet_name)
    st.download_button(label=label, data=payload, file_name=f"{base_filename}_{date.today()}.{ext}", mime=mime, key=key, use_container_width=use_container_width)


def render_color_legend():
    st.markdown(
        '<div class="color-legend"><span class="legend-title">Colour Code Meaning:</span>'
        '<span class="legend-item"><span class="legend-swatch sw-crossed"></span>Date Crossed (Overdue)</span>'
        '<span class="legend-item"><span class="legend-swatch sw-7days"></span>Within 7 Days (Urgent)</span>'
        '<span class="legend-item"><span class="legend-swatch sw-upcoming"></span>Upcoming (&gt; 7 Days)</span>'
        '<span class="legend-item"><span class="legend-swatch sw-id"></span>Sl.No / Serial ID</span>'
        '<span class="legend-item"><span class="legend-swatch sw-code"></span>Sale Order / Part Code</span>'
        '<span class="legend-item"><span class="legend-swatch sw-shortage"></span>Shortage Alert</span></div>',
        unsafe_allow_html=True,
    )


def render_colorful_screen_dashboard(df: pd.DataFrame, page_key: str, lookups: dict):
    display_key = PAGE_LABELS.get(page_key, page_key.replace("_", " "))
    total_rows = len(df)
    open_cnt = closed_cnt = date_cross_cnt = 0
    today_dt = date.today()
    if not df.empty:
        status_col = "overall_status" if "overall_status" in df.columns else next((c for c in df.columns if "status" in c), None)
        if status_col:
            st_up = df[status_col].astype(str).str.strip().str.upper()
            open_cnt = int(st_up.isin(["OPEN", "PARTIAL", "PENDING", "NOT ACHIEVED", "NOT MET"]).sum())
            closed_cnt = int(st_up.isin(["CLOSE", "CLOSED", "COMPLETED", "APPROVED", "ACHIEVED", "MET", "GOOD"]).sum())
        date_cols = [c for c in df.columns if "date" in c and "updated" not in c and "synced" not in c]
        target_d_col = next((c for c in date_cols if any(k in c for k in ("delivery", "due", "target", "plan"))), None) or (date_cols[0] if date_cols else None)
        if target_d_col:
            date_cross_cnt = sum(1 for v in df[target_d_col].tolist() if classify_delivery_3_categories(v, today_dt)[0] == "CROSSED")
    open_pct = round((open_cnt / total_rows) * 100, 1) if total_rows else 0.0
    closed_pct = round((closed_cnt / total_rows) * 100, 1) if total_rows else 0.0
    cross_pct = round((date_cross_cnt / total_rows) * 100, 1) if total_rows else 0.0
    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Total ({escape(display_key)})</div><div class="kpi-val">{total_rows:,}</div><div class="kpi-detail">Live Sheet</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Open / Active</div><div class="kpi-val">{open_cnt:,} ({open_pct}%)</div><div class="kpi-detail">{time.strftime("%I:%M:%S %p")}</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Date Crossed</div><div class="kpi-val">{date_cross_cnt:,} ({cross_pct}%)</div><div class="kpi-detail">Overdue Records</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Closed / Achieved</div><div class="kpi-val">{closed_cnt:,} ({closed_pct}%)</div><div class="kpi-detail">Completed</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ================= WORK ORDER / MATERIAL ISSUE / PLAN / ACTUAL WORKFLOWS =================
def _get_wo_records_map() -> dict:
    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=True)
    res = {}
    if df_wo.empty:
        return res
    wo_c = _find_col(df_wo, ["wo_id", "work_order_no"])
    dt_c = _find_col(df_wo, ["wo_date"])
    tp_c = _find_col(df_wo, ["wo_type"])
    mp_c = _find_col(df_wo, ["motor_part_number", "part_number"])
    tq_c = _find_col(df_wo, ["target_qty"])
    dd_c = _find_col(df_wo, ["due_date"])
    st_c = _find_col(df_wo, ["status"])
    for idx, r in df_wo.iterrows():
        wo_id = normalize_text_display(r.get(wo_c, "")) if wo_c else ""
        if not wo_id:
            continue
        mp_raw = normalize_text_display(r.get(mp_c, "")) if mp_c else ""
        pn = _extract_part_number(mp_raw)
        pname = mp_raw.split(" - ", 1)[1].strip() if " - " in mp_raw else pn
        res[wo_id] = {
            "row_number": int(idx) + 2,
            "wo_id": wo_id,
            "wo_date": normalize_text_display(r.get(dt_c, "")) if dt_c else "",
            "wo_type": normalize_text_display(r.get(tp_c, "")) if tp_c else "",
            "motor_part_number_raw": mp_raw,
            "part_number": pn,
            "part_name": pname,
            "target_qty": _safe_float(r.get(tq_c, 0.0), 0.0) if tq_c else 0.0,
            "due_date": normalize_text_display(r.get(dd_c, "")) if dd_c else "",
            "status": normalize_text_display(r.get(st_c, "Pending")) or "Pending",
        }
    return res


def render_work_order_master_page(lookups: dict):
    tab_name = "Work_Order_Master"
    df_wo = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_wo, tab_name, lookups)
    render_color_legend()

    wo_map = _get_wo_records_map()
    tabs = ["List / View", "Status Tracker"]
    if has_action("add"):
        tabs.append("Add Record")
    if has_action("edit") and not df_wo.empty:
        tabs.append("Edit Record")
    t_objs = st.tabs(tabs)

    with t_objs[0]:
        disp = prepare_display_dataframe(df_wo, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Work Orders", disp, "Work_Order_Master", "Work_Order_Master", "dl_wo_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    with t_objs[1]:
        if not wo_map:
            st.info("No Work Orders created yet.")
        else:
            tracker_rows = []
            for i, (wo_id, info) in enumerate(wo_map.items(), 1):
                actual_q = get_wo_actual_produced_qty(wo_id)
                issued_total = sum(get_wo_issued_totals(wo_id).values())
                bom_ok, missing = check_wo_material_issue_complete(wo_id, info["part_number"], info["target_qty"])
                live_status = compute_wo_status(wo_id, info["target_qty"])
                stage = "Completed & Locked" if live_status == "Completed" else ("Production Actual" if actual_q > 0 else ("Material Issued" if issued_total > 0 else "Master Planning"))
                tracker_rows.append({
                    "Sl.No": i,
                    "WO ID": wo_id,
                    "WO Type": info["wo_type"],
                    "Motor Part Number": info["motor_part_number_raw"],
                    "Target Qty": info["target_qty"],
                    "Issued Qty Sum": issued_total,
                    "Actual Qty": actual_q,
                    "Balance Qty": max(0.0, info["target_qty"] - actual_q),
                    "BOM Issue Ready": "READY" if bom_ok else f"PENDING ({len(missing)})",
                    "Status": live_status,
                    "Current Location": stage,
                    "Due Date": info["due_date"],
                })
            st.dataframe(style_erp_dataframe(pd.DataFrame(tracker_rows)), use_container_width=True, hide_index=True, height=380)

    t_idx = 2
    if has_action("add"):
        with t_objs[t_idx]:
            auto_wo_id = generate_next_wo_id()
            motor_opts = _get_motor_options()
            with st.form("wo_master_add_form"):
                c1, c2 = st.columns(2)
                wo_id_val = c1.text_input("WO_ID (Auto)", value=auto_wo_id, disabled=True)
                wo_date_val = c2.date_input("WO_Date", value=date.today())
                c3, c4 = st.columns(2)
                wo_type_val = c3.selectbox("WO_Type", ["Inventory WO Order", "SO WO Order", "Labour Work Order"])
                motor_val = c4.selectbox("Motor_Part_Number", motor_opts if motor_opts else ["No Motor_Master items found"])
                c5, c6 = st.columns(2)
                target_qty_val = c5.number_input("Target_Qty", min_value=1.0, step=1.0, value=10.0)
                due_date_val = c6.date_input("Due_Date", value=date.today())
                status_val = st.text_input("Status (Auto - Locked)", value="Pending", disabled=True)
                submitted = st.form_submit_button("Save Entry", type="primary")
            if submitted:
                final_wo_id = generate_next_wo_id(wo_date_val)
                row_data = {
                    "WO_ID": final_wo_id,
                    "WO_Date": wo_date_val.strftime("%d/%m/%Y"),
                    "WO_Type": wo_type_val,
                    "Motor_Part_Number": motor_val,
                    "Target_Qty": str(target_qty_val),
                    "Due_Date": due_date_val.strftime("%d/%m/%Y"),
                    "Status": "Pending",
                }
                res = push_row_to_google(tab_name, "add", row_data)
                if res.get("ok"):
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    st.success(f"Work Order {final_wo_id} saved with Status = Pending.")
                    st.rerun()
        t_idx += 1

    if has_action("edit") and not df_wo.empty:
        with t_objs[t_idx]:
            wo_ids = list(wo_map.keys())
            sel_wo = st.selectbox("Select WO_ID to Edit", wo_ids, key="wo_edit_sel")
            info = wo_map[sel_wo]
            if info["status"].strip().lower() == "completed":
                st.error(f"Work Order {sel_wo} is COMPLETED. Status is locked and cannot be edited.")
            else:
                motor_opts = _get_motor_options()
                def_m_idx = motor_opts.index(info["motor_part_number_raw"]) if info["motor_part_number_raw"] in motor_opts else 0
                with st.form("wo_master_edit_form"):
                    c1, c2 = st.columns(2)
                    st.text_input("WO_ID", value=sel_wo, disabled=True)
                    ed_date = c2.date_input("WO_Date", value=try_parse_date(info["wo_date"]) or date.today())
                    c3, c4 = st.columns(2)
                    types = ["Inventory WO Order", "SO WO Order", "Labour Work Order"]
                    ed_type = c3.selectbox("WO_Type", types, index=types.index(info["wo_type"]) if info["wo_type"] in types else 0)
                    ed_motor = c4.selectbox("Motor_Part_Number", motor_opts if motor_opts else [info["motor_part_number_raw"]], index=def_m_idx if motor_opts else 0)
                    c5, c6 = st.columns(2)
                    ed_qty = c5.number_input("Target_Qty", min_value=1.0, step=1.0, value=max(1.0, info["target_qty"]))
                    ed_due = c6.date_input("Due_Date", value=try_parse_date(info["due_date"]) or date.today())
                    st.text_input("Status (Auto - Locked)", value=info["status"], disabled=True)
                    upd_ok = st.form_submit_button("Update Entry", type="primary")
                if upd_ok:
                    auto_st = compute_wo_status(sel_wo, ed_qty)
                    row_data = {
                        "WO_ID": sel_wo,
                        "WO_Date": ed_date.strftime("%d/%m/%Y"),
                        "WO_Type": ed_type,
                        "Motor_Part_Number": ed_motor,
                        "Target_Qty": str(ed_qty),
                        "Due_Date": ed_due.strftime("%d/%m/%Y"),
                        "Status": auto_st,
                    }
                    res = push_row_to_google(tab_name, "update", row_data, row_number=info["row_number"])
                    if res.get("ok"):
                        pull_sheet_to_store(tab_name, force_refresh=True)
                        st.rerun()


def render_wo_material_issue_page(lookups: dict):
    tab_name = "WO_Material_Issue"
    df_iss = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_iss, tab_name, lookups)
    render_color_legend()

    wo_map = _get_wo_records_map()
    tabs = ["List / View"] + (["Add Record"] if has_action("add") else [])
    t_objs = st.tabs(tabs)

    with t_objs[0]:
        disp = prepare_display_dataframe(df_iss, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export WO Material Issues", disp, "WO_Material_Issue", "WO_Material_Issue", "dl_wo_iss_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    if has_action("add"):
        with t_objs[1]:
            if not wo_map:
                st.warning("Create a Work Order in Master Planning → Work Order Master first.")
                return
            sel_wo = st.selectbox("Select WO_ID", list(wo_map.keys()), key="wo_iss_wo_sel")
            wo_info = wo_map[sel_wo]
            st.info(f"Motor: **{wo_info['motor_part_number_raw']}** | Target Qty: **{wo_info['target_qty']:g}** | Status: **{wo_info['status']}**")

            bom_items = get_bom_items_for_part(wo_info["part_number"])
            issued_totals = get_wo_issued_totals(sel_wo)
            stock_map = get_store_stock_map()

            if bom_items:
                bom_rows = []
                for b in bom_items:
                    req_qty = b["bom_qty"] * wo_info["target_qty"]
                    prev_iss = issued_totals.get(normalize_text_key(b["item_code"]), 0.0)
                    rem_allow = max(0.0, req_qty - prev_iss)
                    avail_stock = stock_map.get(normalize_text_key(b["item_code"]), 0.0)
                    bom_rows.append({
                        "Item Code": b["item_code"],
                        "Item Name": b["item_name"],
                        "BOM Qty / Unit": b["bom_qty"],
                        "Required Qty": req_qty,
                        "Already Issued": prev_iss,
                        "Max Allowed Now": rem_allow,
                        "Store Stock": avail_stock,
                    })
                st.dataframe(style_erp_dataframe(pd.DataFrame(bom_rows)), use_container_width=True, hide_index=True, height=230)
                item_choices = [f"{b['item_code']} - {b['item_name']}" for b in bom_items]
                picked_item = st.selectbox("Select BOM Item_Code", item_choices, key="wo_iss_bom_item")
                picked_bom = bom_items[item_choices.index(picked_item)]
                item_code_val = picked_bom["item_code"]
                max_allowed = max(0.0, picked_bom["bom_qty"] * wo_info["target_qty"] - issued_totals.get(normalize_text_key(item_code_val), 0.0))
            else:
                st.warning("No BOM items found for this Motor Part Number in BOM sheets. Enter Item_Code manually.")
                item_code_val = st.text_input("Item_Code", key="wo_iss_manual_item").strip()
                max_allowed = max(0.0, wo_info["target_qty"])

            with st.form("wo_material_issue_form"):
                c1, c2 = st.columns(2)
                issue_id = c1.text_input("Issue_ID", value=f"ISS-{int(time.time()) % 100000:05d}")
                issued_qty = c2.number_input("Issued_Qty", min_value=0.0, step=1.0, value=min(1.0, max_allowed))
                c3, c4 = st.columns(2)
                issued_date = c3.date_input("Issued_Date", value=date.today())
                store_keeper = c4.text_input("Store_Keeper_Name", value=st.session_state["auth_user"]["name"])
                receiver_name = st.text_input("Reciver Name", value="")
                save_iss = st.form_submit_button("Save Entry", type="primary")

            if save_iss:
                if not item_code_val:
                    st.error("Item_Code is required.")
                elif issued_qty <= 0:
                    st.error("Issued_Qty must be greater than 0.")
                elif bom_items and issued_qty > max_allowed + 1e-6:
                    st.error(f"Cannot issue {issued_qty:g}. Max allowed (BOM Qty × WO Qty minus already issued) is {max_allowed:g}.")
                else:
                    row_data = {
                        "Issue_ID": issue_id.strip(),
                        "WO_ID": sel_wo,
                        "Item_Code": item_code_val,
                        "Issued_Qty": str(issued_qty),
                        "Issued_Date": issued_date.strftime("%d/%m/%Y"),
                        "Store_Keeper_Name": store_keeper.strip(),
                        "Reciver Name": receiver_name.strip(),
                    }
                    res = push_row_to_google(tab_name, "add", row_data)
                    if res.get("ok"):
                        deduct_store_stock_local(item_code_val, issued_qty)
                        pull_sheet_to_store(tab_name, force_refresh=True)
                        st.success(f"Issued {issued_qty:g} of {item_code_val} against {sel_wo} and deducted from Store stock.")
                        st.rerun()


def render_production_plan_page(lookups: dict):
    tab_name = "Production_Plan"
    df_p = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_p, tab_name, lookups)
    render_color_legend()

    wo_map = _get_wo_records_map()
    tabs = ["List / View"] + (["Add Record"] if has_action("add") else [])
    t_objs = st.tabs(tabs)

    with t_objs[0]:
        disp = prepare_display_dataframe(df_p, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Production Plan", disp, "Production_Plan", "Production_Plan", "dl_pp_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    if has_action("add"):
        with t_objs[1]:
            if not wo_map:
                st.warning("No Work Orders found. Create one in Master Planning → Work Order Master.")
                return
            sel_wo = st.selectbox("Work_Order_No", list(wo_map.keys()), key="pp_wo_sel")
            wo_info = wo_map[sel_wo]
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

            with st.form("pp_add_form"):
                c1, c2 = st.columns(2)
                plan_id = c1.text_input("Plan_ID", value=f"PP-{int(time.time()) % 1000:03d}/{_get_fy_suffix()}")
                plan_date = c2.date_input("Date", value=date.today())
                c3, c4 = st.columns(2)
                part_no = c3.text_input("Part_Number", value=wo_info["part_number"], disabled=True)
                part_name = c4.text_input("Part_Name", value=wo_info["part_name"], disabled=True)
                c5, c6 = st.columns(2)
                proc_from = c5.text_input("Process_Name_From", value="Cutting")
                proc_to = c6.text_input("Process_Name_To", value="Store Inward")
                c7, c8 = st.columns(2)
                machine = c7.text_input("Machine_Name", value="KMTC-01")
                plan_qty = c8.number_input("Plan_Qty", min_value=1.0, max_value=max(1.0, wo_info["target_qty"]), value=min(10.0, max(1.0, wo_info["target_qty"])))
                emp = st.text_input("Planned_Employee", value="EMP-0001")
                save_pp = st.form_submit_button("Save Entry", type="primary")

            if save_pp:
                if missing_bom_items and not accept_missing:
                    st.error("Blocked: Cannot save Production Plan because BOM items are missing/short. Accept override above to proceed.")
                else:
                    row_data = {
                        "Plan_ID": plan_id.strip(),
                        "Date": plan_date.strftime("%d/%m/%Y"),
                        "Work_Order_No": sel_wo,
                        "Part_Number": part_no,
                        "Part_Name": part_name,
                        "Process_Name_From": proc_from.strip(),
                        "Process_Name_To": proc_to.strip(),
                        "Machine_Name": machine.strip(),
                        "Planned_Employee": emp.strip(),
                        "Plan_Qty": str(plan_qty),
                        "Plan_Status (Normal/Contingency)": "Contingency" if missing_bom_items else "Normal",
                        "Contingency_Reason": "; ".join(missing_bom_items) if missing_bom_items else "",
                    }
                    res = push_row_to_google(tab_name, "add", row_data)
                    if res.get("ok"):
                        pull_sheet_to_store(tab_name, force_refresh=True)
                        st.success(f"Production Plan {plan_id} saved for {sel_wo}.")
                        st.rerun()


def render_production_actual_page(lookups: dict):
    tab_name = "Production_Actual"
    df_a = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_a, tab_name, lookups)
    render_color_legend()

    wo_map = _get_wo_records_map()
    df_p = load_local_df("Production_Plan", auto_pull_if_missing=True)
    tabs = ["List / View"] + (["Add Record"] if has_action("add") else [])
    t_objs = st.tabs(tabs)

    with t_objs[0]:
        disp = prepare_display_dataframe(df_a, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Production Actual", disp, "Production_Actual", "Production_Actual", "dl_pa_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    if has_action("add"):
        with t_objs[1]:
            if not wo_map:
                st.warning("No Work Orders available.")
                return
            sel_wo = st.selectbox("Select Work Order", list(wo_map.keys()), key="pa_wo_sel")
            wo_info = wo_map[sel_wo]
            issue_ok, missing_issues = check_wo_material_issue_complete(sel_wo, wo_info["part_number"], wo_info["target_qty"])

            plan_ids = []
            if not df_p.empty:
                pid_c = _find_col(df_p, ["plan_id"])
                wo_c = _find_col(df_p, ["work_order_no", "wo_id"])
                if pid_c:
                    for _, r in df_p.iterrows():
                        if not wo_c or normalize_text_key(r.get(wo_c, "")) == normalize_text_key(sel_wo):
                            pv = normalize_text_display(r.get(pid_c, ""))
                            if pv:
                                plan_ids.append(pv)
            if not plan_ids:
                plan_ids = ["NO-PLAN"]

            if not issue_ok:
                st.error("Production Entry Blocked: All BOM items must be issued in Store → WO Material Issue first. Pending: " + "; ".join(missing_issues))
                return

            with st.form("pa_add_form"):
                c1, c2 = st.columns(2)
                act_id = c1.text_input("Actual_ID", value=f"ACT-{int(time.time()) % 100000:05d}")
                act_date = c2.date_input("Date", value=date.today())
                c3, c4 = st.columns(2)
                plan_id_sel = c3.selectbox("Plan_ID", plan_ids)
                part_no = c4.text_input("Part_Number", value=wo_info["part_number"], disabled=True)
                c5, c6 = st.columns(2)
                part_name = c5.text_input("Part_Name", value=wo_info["part_name"], disabled=True)
                plan_qty = c6.number_input("Plan_Qty", min_value=0.0, value=wo_info["target_qty"], disabled=True)
                c7, c8 = st.columns(2)
                actual_qty = c7.number_input("Actual_Qty", min_value=0.0, step=1.0, value=1.0)
                rej_qty = c8.number_input("Rejection_Qty", min_value=0.0, step=1.0, value=0.0)
                logged_by = st.text_input("Logged_By", value=st.session_state["auth_user"]["name"])
                save_pa = st.form_submit_button("Save Entry", type="primary")

            if save_pa:
                row_data = {
                    "Actual_ID": act_id.strip(),
                    "Date": act_date.strftime("%d/%m/%Y"),
                    "Plan_ID": plan_id_sel,
                    "Work_Order_No": sel_wo,
                    "Part_Number": part_no,
                    "Part_Name": part_name,
                    "Plan_Qty": str(plan_qty),
                    "Actual_Qty": str(actual_qty),
                    "Rejection_Qty": str(rej_qty),
                    "Logged_By": logged_by.strip(),
                }
                res = push_row_to_google(tab_name, "add", row_data)
                if res.get("ok"):
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    sync_wo_status_to_sheet_and_mem(sel_wo)
                    st.success(f"Production Actual {act_id} saved and {sel_wo} status updated.")
                    st.rerun()


# ================= EXISTING DASHBOARD / QC / ADMIN HELPERS =================
def _filter_live_sale_orders_open_partial_pending(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    status_cols = [c for c in df.columns if "status" in str(c).lower()]
    if not status_cols:
        return df
    closed_tokens = ("CLOSED", "CLOSE", "COMPLETED", "DISPATCHED", "DELIVERED", "CANCELLED")
    open_tokens = ("PARTIAL", "OPEN", "PENDING")

    def _keep(row) -> bool:
        vals = [str(row.get(c, "")).strip().upper() for c in status_cols]
        if any(v in closed_tokens for v in vals):
            return False
        return any(any(t in v for t in open_tokens) for v in vals if v)

    return df[df.apply(_keep, axis=1)].copy()


def _build_pending_so_shortage_materials_df(df_filtered: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    cols = ["Sl.No", "Customer Name", "Sale Order Number", "Sale Order Status", "Customer Delivery Date", "Item Code", "Shortage Material", "Shortage Qty (Nos)", "Shortage Updated By"]
    if df_filtered.empty:
        return pd.DataFrame(columns=cols)
    df_mapped = apply_customer_name_mapping(df_filtered, lookups)
    cust_c = next((c for c in df_mapped.columns if "customer" in c and "name" in c), None)
    so_c = next((c for c in df_mapped.columns if "so_number" in c or "so_no" in c or "sale_order" in c), None)
    st_c = "overall_status" if "overall_status" in df_mapped.columns else next((c for c in df_mapped.columns if "status" in c), None)
    del_c = next((c for c in df_mapped.columns if "delivery" in c and "date" in c), None)
    sh_c = next((c for c in df_mapped.columns if "shortage" in c and "item" in c), None)
    upd_c = next((c for c in df_mapped.columns if "shortage" in c and "updated" in c), None)
    rows, sl = [], 1
    for _, r in df_mapped.iterrows():
        for ent in split_shortage_entries(r.get(sh_c, "") if sh_c else ""):
            q = ent["qty_nos"]
            rows.append({
                "Sl.No": sl,
                "Customer Name": normalize_text_display(r.get(cust_c, "-")) if cust_c else "-",
                "Sale Order Number": normalize_text_display(r.get(so_c, "-")) if so_c else "-",
                "Sale Order Status": normalize_text_display(r.get(st_c, "-")) if st_c else "-",
                "Customer Delivery Date": normalize_text_display(r.get(del_c, "-")) if del_c else "-",
                "Item Code": ent["item_code"],
                "Shortage Material": ent["item_desc"],
                "Shortage Qty (Nos)": int(round(q)) if q > 0 else "",
                "Shortage Updated By": normalize_text_display(r.get(upd_c, "-")) if upd_c else "-",
            })
            sl += 1
    return pd.DataFrame(rows, columns=cols) if rows else pd.DataFrame(columns=cols)


def render_sale_order_detail_drawer(df_records: pd.DataFrame, lookups: dict, state_key: str = "so_detail_idx"):
    idx = st.session_state.get(state_key)
    if idx is None or df_records.empty or idx < 0 or idx >= len(df_records):
        return
    row = df_records.iloc[idx]
    disp_row = prepare_display_dataframe(pd.DataFrame([row]), lookups, "Live_Tracking").iloc[0]
    so_no = str(disp_row.get("Sale Order Number", row.get("so_number", f"Order #{idx + 1}")))
    cust_n = str(disp_row.get("Customer Name", "-"))
    del_cat = str(disp_row.get("Delivery Category", ""))
    head_badge = '<span class="priority-badge">DATE CROSSED</span>' if "CROSSED" in del_cat.upper() else ('<span class="badge-blue">WITHIN 7 DAYS</span>' if "7 DAYS" in del_cat.upper() else '<span class="badge-good">UPCOMING</span>')
    st.markdown('<div class="detail-drawer">', unsafe_allow_html=True)
    h1, h2, h3, h4 = st.columns([5.2, 1.3, 1.3, 1.4])
    h1.markdown(f'<div><span style="font-size:0.95rem;font-weight:900;color:#0f172a;">Order Full Details: {escape(so_no)}</span> <span style="font-size:0.80rem;font-weight:700;color:#0369a1;">&bull; {escape(cust_n)} ({idx + 1} / {len(df_records)})</span> {head_badge}</div>', unsafe_allow_html=True)
    if h2.button("Prev", key=f"{state_key}_prev", disabled=(idx <= 0), use_container_width=True):
        st.session_state[state_key] = idx - 1
        st.rerun()
    if h3.button("Next", key=f"{state_key}_next", disabled=(idx >= len(df_records) - 1), use_container_width=True):
        st.session_state[state_key] = idx + 1
        st.rerun()
    if h4.button("Hide / Close", key=f"{state_key}_close", type="primary", use_container_width=True):
        st.session_state[state_key] = None
        st.rerun()
    cells_html = [f'<div class="detail-cell"><div class="detail-cell-lbl">{escape(str(col_lbl))}</div><div class="detail-cell-val">{escape(normalize_text_display(val) or "-")}</div></div>' for col_lbl, val in disp_row.items() if not str(col_lbl).startswith("_") and "shortage items" not in str(col_lbl).lower()]
    st.markdown(f'<div class="detail-grid">{"".join(cells_html)}</div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)


def _find_month_column(df: pd.DataFrame, month_num: int):
    full_m, short_m = py_cal.month_name[month_num].lower(), py_cal.month_abbr[month_num].lower()
    return next((c for c in df.columns if str(c).strip().lower() in (full_m, short_m) or str(c).strip().lower().startswith(short_m + "_")), None)


def _classify_delivery_state(del_dt: date, status_str: str, today_dt: date) -> str:
    up = normalize_text_display(status_str).upper()
    if any(k in up for k in ("CLOSE", "CLOSED", "COMPLETED", "DISPATCHED", "DELIVERED")):
        return "completed"
    return "crossed" if (del_dt and del_dt < today_dt) else "upcoming"


def _render_delivery_calendar_panel(schedule_records: list, events_by_date: dict, today_dt: date):
    st.markdown('<div class="ov-panel"><div class="ov-panel-head"><div class="ov-panel-title">Delivery Motor Plan Calendar</div><span class="badge-blue">Click Any Date Box for Orders</span></div>', unsafe_allow_html=True)
    cur_y, cur_m = int(st.session_state["ov_cal_year"]), int(st.session_state["ov_cal_month"])
    sel_iso = st.session_state.get("ov_cal_selected_date", "")
    auth_tok = quote(str(st.session_state.get("_session_auth_token") or st.query_params.get("auth", "") or ""))
    cal_matrix = py_cal.Calendar(firstweekday=0).monthdatescalendar(cur_y, cur_m)

    html = ['<table class="cal-grid-table"><thead><tr><th>Mon</th><th>Tue</th><th>Wed</th><th>Thu</th><th>Fri</th><th>Sat</th><th>Sun</th></tr></thead><tbody>']
    for week in cal_matrix:
        html.append("<tr>")
        for d in week:
            d_iso = d.isoformat()
            cls = "cal-day-cell" + (" cal-muted" if d.month != cur_m else "") + (" cal-today" if d == today_dt else "") + (" cal-selected" if d_iso == sel_iso else "")
            day_items = events_by_date.get(d, [])
            pills = "".join(f'<div class="cal-pill pill-{it["state"]}">{escape(it["pill_label"])}</div>' for it in day_items[:2])
            extra = f'<div class="cal-count-chip">+{len(day_items) - 2} more ({len(day_items)} total)</div>' if len(day_items) > 2 else (f'<div class="cal-count-chip">{len(day_items)} order(s)</div>' if day_items else "")
            href = f"?auth={auth_tok}&dept=Live%20Center&page=__OVERALL_DASHBOARD__&cal_date={quote(d_iso)}" if auth_tok else f"?dept=Live%20Center&page=__OVERALL_DASHBOARD__&cal_date={quote(d_iso)}"
            html.append(f'<td class="{cls}"><a class="cal-box-link" href="{href}" target="_self"><div class="cal-day-num">{d.day}</div>{pills}{extra}</a></td>')
        html.append("</tr>")
    html.append("</tbody></table></div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def render_overall_dashboard_calendar_view(df_live: pd.DataFrame, lookups: dict):
    today_dt = date.today()
    st.session_state.setdefault("ov_cal_year", today_dt.year)
    st.session_state.setdefault("ov_cal_month", today_dt.month)
    st.session_state.setdefault("ov_cal_selected_date", "")
    del_col = next((c for c in df_live.columns if "delivery" in c and "date" in c), None) if not df_live.empty else None
    st_col = ("overall_status" if "overall_status" in df_live.columns else next((c for c in df_live.columns if "status" in c), None)) if not df_live.empty else None
    so_col = next((c for c in df_live.columns if "so_number" in c or "so_no" in c), None) if not df_live.empty else None
    motor_col = next((c for c in df_live.columns if "motor_name" in c or "motor" in c), None) if not df_live.empty else None
    recs, by_date = [], {}
    if not df_live.empty and del_col:
        for _, r in df_live.iterrows():
            for dp in str(r.get(del_col, "")).split("|"):
                pd_obj = try_parse_date(dp.strip())
                if not pd_obj:
                    continue
                state = _classify_delivery_state(pd_obj, str(r.get(st_col, "")), today_dt)
                rec = {"state": state, "pill_label": f"{normalize_text_display(r.get(so_col, '-'))} • {normalize_text_display(r.get(motor_col, '-'))}"}
                recs.append(rec)
                by_date.setdefault(pd_obj, []).append(rec)
    _render_delivery_calendar_panel(recs, by_date, today_dt)


def render_company_details_page(show_header_bar: bool = True):
    if (st.session_state.get("auth_user") or {}).get("role") != "Admin":
        st.error("Permission Denied.")
        return
    prof = get_company_profile()
    if show_header_bar:
        st.markdown('<div class="company-hdr-bar">COMPANY DETAILS</div>', unsafe_allow_html=True)
    with st.form("company_details_form"):
        c_name = st.text_input("Name", value=prof["name"])
        c_erp_title = st.text_input("ERP Banner Title", value=prof["erp_title"])
        save_company = st.form_submit_button("Save", type="primary")
    if save_company:
        st.session_state["company_details"]["name"] = c_name.strip() or prof["name"]
        st.session_state["company_details"]["erp_title"] = c_erp_title.strip() or prof["erp_title"]
        st.success("Company Details saved.")
        st.rerun()


def render_employee_permissions_page(show_header_card: bool = True):
    if (st.session_state.get("auth_user") or {}).get("role") != "Admin":
        st.error("Permission Denied.")
        return
    users_db = st.session_state["users_db"]
    rows_html = [
        f"<tr><td><b>{escape(u)}</b></td><td>{escape(c.get('name', u))}</td><td>{escape(c.get('role', 'Viewer'))}</td><td>{escape(', '.join(c.get('departments', [])))}</td></tr>"
        for u, c in users_db.items()
    ]
    st.markdown('<table class="perm-table"><thead><tr><th>Username</th><th>Name</th><th>Role</th><th>Departments</th></tr></thead><tbody>' + "".join(rows_html) + "</tbody></table>", unsafe_allow_html=True)


def render_manage_app_console():
    t1, t2, t3 = st.tabs(["Company Details", "Employee Permissions", "Audit Log"])
    with t1:
        render_company_details_page(True)
    with t2:
        render_employee_permissions_page(True)
    with t3:
        logs = st.session_state.get("audit_logs", [])
        st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True) if logs else st.info("No audit logs.")


def render_add_edit_tabs(selected_page: str, df: pd.DataFrame, lookups: dict):
    headers = st.session_state.get(f"headers_{selected_page}") or pull_sheet_to_store(selected_page)[1]
    tab_labels = ["List / View"]
    if has_action("add") and headers:
        tab_labels.append("Add Record")
    if has_action("edit") and headers and not df.empty:
        tab_labels.append("Edit Record")
    return st.tabs(tab_labels), headers


# ================= APP START =================
render_login_gate()
current_user = st.session_state["auth_user"]
company_prof = get_company_profile()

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
    for preload_tab in ("Customer_Master", "Employee_Master", "Motor_Master", "BOM_Header", "BOM_Items", "Items_Master", "Work_Order_Master", "WO_Material_Issue"):
        if preload_tab in all_tabs:
            try:
                pull_sheet_to_store(preload_tab)
            except Exception:
                pass
    provision_employees_as_viewers(force=False)
    st.session_state["masters_initialized"] = True
lookups = build_reference_lookups()

allowed_depts = [d for d in ALL_DEPT_NAMES if any(can_access_page(d, p) for p in DEPARTMENTS[d])]
if st.session_state.get("active_dept") not in allowed_depts:
    st.session_state["active_dept"] = "Live Center" if "Live Center" in allowed_depts else allowed_depts[0]

qp = st.query_params
if qp.get("dept") in allowed_depts:
    st.session_state["active_dept"] = qp["dept"]
    avail = [p for p in DEPARTMENTS[qp["dept"]] if can_access_page(qp["dept"], p) and (p.startswith("__") or p in all_tabs or p in ("Work_Order_Master", "WO_Material_Issue", "BOM_Items"))]
    if qp.get("page") in avail:
        st.session_state[f"active_page_{qp['dept']}"] = qp["page"]
    try:
        for k in ("dept", "page"):
            if k in st.query_params:
                del st.query_params[k]
        if st.session_state.get("_session_auth_token") and not st.query_params.get("auth"):
            st.query_params["auth"] = st.session_state["_session_auth_token"]
    except Exception:
        pass

selected_dept = st.session_state["active_dept"]
dept_pages = [
    p for p in DEPARTMENTS[selected_dept]
    if can_access_page(selected_dept, p) and (p.startswith("__") or p in all_tabs or p in ("Work_Order_Master", "WO_Material_Issue", "BOM_Items"))
] or ["__DASHBOARD__"]
p_key = f"active_page_{selected_dept}"
if st.session_state.get(p_key) not in dept_pages:
    st.session_state[p_key] = dept_pages[0]
selected_page = st.session_state[p_key]
screen_label = PAGE_LABELS.get(selected_page, selected_page.replace("_", " "))

rem_mins = max(0, int((float(st.session_state.get("_last_activity_ts", time.time())) + IDLE_TIMEOUT_SECONDS - time.time()) // 60))

hb1, hb2 = st.columns([5.2, 1.3])
hb1.markdown(f'<div class="erp-banner"><div class="erp-banner-title">{escape(company_prof["erp_title"])}</div><div class="erp-banner-sub">{escape(current_user["name"])} ({escape(current_user["role"])}) &bull; Idle Timeout: {rem_mins}m &bull; {escape(company_prof["name"])} &bull; {escape(company_prof["since_text"])}</div></div>', unsafe_allow_html=True)
hb2.markdown("<div style='padding-top:8px;'></div>", unsafe_allow_html=True)
if hb2.button("Logout", key="logout_btn", use_container_width=True):
    log_audit("LOGOUT", "Signed out")
    _clear_auth_session(idle_expired=False)
    st.rerun()

auth_tok = quote(str(st.session_state.get("_session_auth_token") or st.query_params.get("auth", "") or ""))
menu = ['<div class="freedom-menubar">']
for d_name in allowed_depts:
    d_pages = [
        p for p in DEPARTMENTS[d_name]
        if can_access_page(d_name, p) and (p.startswith("__") or p in all_tabs or p in ("Work_Order_Master", "WO_Material_Issue", "BOM_Items"))
    ]
    if not d_pages:
        continue
    act_cls = " active-dept" if d_name == selected_dept else ""
    menu.append(f'<div class="dept-hover-item"><span class="dept-trigger{act_cls}">{escape(d_name)} &#9662;</span><div class="dept-submenu">')
    for i, p_code in enumerate(d_pages, 1):
        lbl = PAGE_LABELS.get(p_code, p_code.replace("_", " "))
        sel = " active-page" if (d_name == selected_dept and p_code == selected_page) else ""
        href = f"?auth={auth_tok}&dept={quote(d_name)}&page={quote(p_code)}" if auth_tok else f"?dept={quote(d_name)}&page={quote(p_code)}"
        menu.append(f'<a class="dept-sublink{sel}" href="{href}" target="_self">{i}. {escape(lbl)}</a>')
    menu.append("</div></div>")
menu.append("</div>")
st.markdown("".join(menu), unsafe_allow_html=True)

st.markdown('<div class="erp-toolbar">', unsafe_allow_html=True)
tb1, tb2, tb3, tb4 = st.columns([3.4, 1.0, 1.0, 1.2])
tb1.markdown(f'<div class="erp-screen-title">{escape(selected_dept)} &#10140; {escape(screen_label)}</div>', unsafe_allow_html=True)
if tb3.button("Refresh", key="tb_ref", use_container_width=True):
    st.session_state["masters_initialized"] = False
    st.cache_data.clear()
    if not selected_page.startswith("__") and selected_page in all_tabs:
        pull_sheet_to_store(selected_page, force_refresh=True)
    else:
        st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
    st.rerun()
live_sync = tb4.toggle("Auto-Sync", value=False, disabled=not has_action("auto_sync"), key="top_live_sync")
st.markdown("</div>", unsafe_allow_html=True)

if selected_page == "__MANAGE_APP__":
    render_manage_app_console()
elif selected_page == "__COMPANY_DETAILS__":
    render_company_details_page(show_header_bar=True)
elif selected_page == "__EMPLOYEE_PERMISSIONS__":
    render_employee_permissions_page(show_header_card=True)
elif selected_page == "__OVERALL_DASHBOARD__":
    render_overall_dashboard_calendar_view(apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups), lookups)
elif selected_page == "__DASHBOARD__":
    df_live = _filter_live_sale_orders_open_partial_pending(apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups))
    disp = prepare_display_dataframe(df_live, lookups, "Live_Tracking")
    st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=390)
elif selected_page == "Work_Order_Master":
    render_work_order_master_page(lookups)
elif selected_page == "WO_Material_Issue":
    render_wo_material_issue_page(lookups)
elif selected_page == "Production_Plan":
    render_production_plan_page(lookups)
elif selected_page == "Production_Actual":
    render_production_actual_page(lookups)
else:
    df = load_local_df(selected_page)
    render_colorful_screen_dashboard(df, selected_page, lookups)
    render_color_legend()
    tabs, headers = render_add_edit_tabs(selected_page, df, lookups)
    with tabs[0]:
        disp = prepare_display_dataframe(df, lookups, selected_page)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Excel", disp, screen_label, f"{screen_label}", f"dl_{selected_page}")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=460)
    t_idx = 1
    if has_action("add") and headers:
        with tabs[t_idx]:
            new_row = {}
            cols_ui = st.columns(2)
            for hi, hn in enumerate(headers):
                if str(hn).strip():
                    new_row[hn] = cols_ui[hi % 2].text_input(hn, key=f"add_{selected_page}_{hn}")
            if st.button("Save Entry", type="primary", key=f"save_{selected_page}"):
                r = push_row_to_google(selected_page, "add", new_row)
                if r.get("ok"):
                    pull_sheet_to_store(selected_page, force_refresh=True)
                    st.rerun()
        t_idx += 1
    if has_action("edit") and headers and not df.empty:
        with tabs[t_idx]:
            chosen_id = st.selectbox("Select Sl.No", df["id"].tolist(), key=f"edit_id_{selected_page}")
            row_idx = df.index[df["id"] == chosen_id][0]
            upd_row = {}
            cols_ui = st.columns(2)
            for hi, hn in enumerate(headers):
                if str(hn).strip():
                    cdb = to_col_name(hn, hi)
                    upd_row[hn] = cols_ui[hi % 2].text_input(hn, value=str(df.loc[row_idx, cdb]) if cdb in df.columns else "", key=f"ed_{selected_page}_{chosen_id}_{hn}")
            b1, b2 = st.columns(2)
            if b1.button("Update Entry", type="primary", key=f"upd_{selected_page}"):
                r = push_row_to_google(selected_page, "update", upd_row, row_number=int(row_idx) + 2)
                if r.get("ok"):
                    pull_sheet_to_store(selected_page, force_refresh=True)
                    st.rerun()
            if has_action("delete") and b2.button("Delete Entry", key=f"del_{selected_page}"):
                r = push_row_to_google(selected_page, "delete", {}, row_number=int(row_idx) + 2)
                if r.get("ok"):
                    pull_sheet_to_store(selected_page, force_refresh=True)
                    st.rerun()

if live_sync and has_action("auto_sync"):
    last_auto = float(st.session_state.get("_last_auto_sync_ts", 0.0))
    if time.time() - last_auto >= AUTO_SYNC_SECONDS:
        st.session_state["_last_auto_sync_ts"] = time.time()
        st.cache_data.clear()
        st.rerun()
