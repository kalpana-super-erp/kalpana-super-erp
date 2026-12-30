import base64
import calendar as py_cal
import hashlib
import hmac
import html
from concurrent.futures import ThreadPoolExecutor, as_completed
import io
import re
import time
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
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
    "Live Center": ["__OVERALL_DASHBOARD__", "__DASHBOARD__", "__SO_360__", "__LIVE_PRODUCTION__"],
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
    "Master Planning": [
        "Work_Order_Master",
    ],
    "Sales & Dispatch": [
        "SO_Master",
        "Invoice_Master",
        "History",
    ],
    "Store": [
        "__STOCK_SUMMARY__",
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
    "ERP Guide": [
        "__ERP_GUIDE__",
    ],
}

VIRTUAL_SHEET_PAGES = {"Work_Order_Master", "WO_Material_Issue", "BOM_Items", "BOM_Details"}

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
        "departments": ["Live Center", "Master Planning", "Sales & Dispatch", "Store", "Purchase", "Production", "Quality", "Maintenance", "ERP Guide"],
        "pages": [
            "__DASHBOARD__", "__SO_360__", "__ERP_GUIDE__", "SO_Master", "GRN_Master", "Shortage_Master",
            "Inward_Master", "PO_Master", "Work_Order_Master", "WO_Material_Issue", "Job_Order_Master",
            "Job_Work_DC", "Production_Plan", "Production_Actual", "Customer NC Register",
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
    "__LIVE_PRODUCTION__": "Live Production",
    "__ERP_GUIDE__": "ERP Flow & Safety Guide",
    "__PERFORMANCE_CARD__": "Performance Card",
    "__MANAGE_APP__": "Manage App Console",
    "__COMPANY_DETAILS__": "Company Details",
    "__EMPLOYEE_PERMISSIONS__": "Employee Permissions",
    "Work_Order_Master": "Work Order Master",
    "__STOCK_SUMMARY__": "Stock Summary (All Stages)",
    "WO_Material_Issue": "WO Material Issue",
    "SO_Master": "Sale Order",
    "Invoice_Master": "Invoice",
    "GRN_Master": "GRN",
    "Shortage_Master": "Shortage",
    "Purchase_Master": "Purchase",
    "Job_Work_DC": "Job Work DC",
    "MoM_Master": "MoM",
    "Customer NC Register": "Customer NC Register",
    "BOM_Header": "BOM Builder & Tree",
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
    "process_items": "Process Items (BOM)",
    "process_count": "Process Count",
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
    "wo_id": "Work Order ID",
    "wo_date": "WO Date",
    "wo_type": "WO Type",
    "target_qty": "Target Qty",
    "due_date": "Due Date",
    "issue_id": "Issue ID",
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
    .login-logo-box { width: 58px; height: 68px; object-fit: cover; object-position: center; border-radius: 7px; border: 1.5px solid #1e3a8a; background: #ffffff; padding: 0; display: block; flex-shrink: 0; }
    .login-company-h1 { font-size: 1.35rem; font-weight: 900; color: #091e3a; letter-spacing: 0.5px; line-height: 1.1; }
    .login-company-sub { font-size: 0.78rem; font-weight: 700; color: #0369a1; }
    .login-since-pill { display: inline-flex; align-items: center; gap: 8px; background: linear-gradient(135deg, #091e3a 0%, #1e3a8a 100%); color: #ffffff; font-weight: 900; font-size: 0.78rem; padding: 6px 14px; border-radius: 999px; border: 1px solid #f59e0b; }
    .login-years-chip { background: #f59e0b; color: #091e3a; font-weight: 900; font-size: 0.74rem; padding: 2px 8px; border-radius: 999px; }
    .login-side-card { background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%); border: 1px solid #cbd5e1; border-left: 4px solid #0284c7; border-radius: 10px; padding: 12px 14px; color: #0f172a; font-size: 0.78rem; line-height: 1.55; }
    .login-form-card { background: #ffffff; border: 1px solid #94a3b8; border-top: 4px solid #1d4ed8; border-radius: 12px; padding: 14px 18px 6px 18px; box-shadow: 0 8px 22px rgba(15, 23, 42, 0.10); }

    .motor-gallery-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-top: 12px; }
    .motor-card { background: #ffffff; border: 2px solid #93c5fd; border-radius: 12px; overflow: hidden; box-shadow: 0 8px 20px rgba(15, 23, 42, 0.14); display: flex; flex-direction: column; transition: transform 0.28s ease, box-shadow 0.28s ease; }
    .motor-card:hover { transform: perspective(800px) rotateY(4deg) translateY(-6px) scale(1.03); box-shadow: 0 16px 30px rgba(29, 78, 216, 0.26); }
    .motor-img-wrap { width: 100%; height: 190px; background: #ffffff; display: flex; align-items: center; justify-content: center; padding: 8px; overflow: hidden; }
    .motor-img-wrap img { width: 100%; height: 100%; object-fit: contain; display: block; }
    .motor-card-title { padding: 8px 10px; font-size: 0.78rem; font-weight: 800; color: #0f172a; text-align: center; background: linear-gradient(180deg, #f8fafc 0%, #e2e8f0 100%); border-top: 1px solid #cbd5e1; }
    .motor-card-sub { padding: 0 10px 8px 10px; font-size: 0.69rem; font-weight: 600; color: #475569; text-align: center; background: #e2e8f0; }
    .login-bottom-strip { margin-top: 10px; text-align: center; font-size: 0.82rem; font-weight: 800; color: #0f172a; background: #fff7ed; border: 1px solid #fed7aa; border-radius: 8px; padding: 7px 12px; }

    /* ===== GLOBAL 3D ANIMATED LOOK FOR ALL PAGES ===== */
    @keyframes gShimmer {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }
    @keyframes gFloat {
        0%, 100% { transform: translateY(0px); }
        50% { transform: translateY(-4px); }
    }
    @keyframes gFadeUp {
        from { opacity: 0.72; transform: translateY(8px); }
        to { opacity: 1; transform: translateY(0px); }
    }
    .erp-banner {
        background: linear-gradient(120deg, #091e3a, #1d4ed8, #0284c7, #0f766e, #4f46e5) !important;
        background-size: 300% 300% !important;
        animation: gShimmer 14s ease infinite !important;
        padding: 10px 18px !important;
        border-radius: 12px !important;
        border: 1.5px solid rgba(255,255,255,0.28) !important;
        border-bottom: 3px solid #38bdf8 !important;
        box-shadow: 0 8px 22px rgba(9, 30, 58, 0.24) !important;
    }
    .erp-banner-logo {
        width: 48px; height: 56px; object-fit: cover; object-position: center; background: #ffffff;
        border-radius: 8px; padding: 0; border: 2px solid #f59e0b; display: block; flex-shrink: 0;
        box-shadow: 0 5px 14px rgba(0,0,0,0.25);
        animation: gFloat 4.2s ease-in-out infinite;
    }
    
    /* ===== FULL-WIDTH EDGE-TO-EDGE DESKTOP + ZERO WASTED SPACE + MOBILE RESPONSIVE ===== */
    .main .block-container,
    div[data-testid="stAppViewBlockContainer"],
    div[data-testid="stMainBlockContainer"],
    .stMainBlockContainer,
    section[data-testid="stMain"] > div,
    section.main > div.block-container {
        max-width: 100% !important;
        width: 100% !important;
        padding-left: 0.55rem !important;
        padding-right: 0.55rem !important;
        padding-top: 0.35rem !important;
        padding-bottom: 0.60rem !important;
        margin-left: 0 !important;
        margin-right: 0 !important;
    }
    header[data-testid="stHeader"] { height: 0.4rem !important; min-height: 0.4rem !important; background: transparent !important; }
    .erp-banner { padding: 7px 14px !important; margin-bottom: 4px !important; gap: 8px !important; flex-wrap: wrap !important; }
    .freedom-menubar { margin-top: 2px !important; margin-bottom: 4px !important; }
    div[data-testid="stHorizontalBlock"] { gap: 0.45rem !important; }
    div[data-testid="stDataFrame"] { width: 100% !important; }

    @media (max-width: 768px) {
        .main .block-container, div[data-testid="stAppViewBlockContainer"] {
            padding-left: 0.35rem !important;
            padding-right: 0.35rem !important;
            padding-top: 0.28rem !important;
        }
        .erp-banner { padding: 8px 10px !important; border-radius: 10px !important; }
        .erp-banner-title { font-size: 0.98rem !important; }
        .erp-banner-sub { font-size: 0.64rem !important; }
        .erp-banner-logo { width: 40px !important; height: 46px !important; }
        .login-company-h1 { font-size: 1.05rem !important; }
        .login-top-bar { padding: 8px 10px !important; }
        .freedom-menubar { overflow-x: auto !important; flex-wrap: nowrap !important; -webkit-overflow-scrolling: touch !important; padding: 4px !important; }
        .motor-gallery-grid { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; gap: 8px !important; }
        .motor-img-wrap { height: 130px !important; }
        .cmd-pills-bar { flex-wrap: wrap !important; padding: 5px 7px !important; }
    }

    .erp-banner-user-pill {
        background: rgba(255,255,255,0.18);
        border: 1px solid rgba(255,255,255,0.42);
        border-radius: 999px;
        padding: 5px 13px;
        font-size: 0.78rem;
        font-weight: 800;
        color: #ffffff;
    }
    .freedom-menubar {
        background: linear-gradient(180deg, #ffffff 0%, #e0f2fe 100%) !important;
        border: 1.5px solid #60a5fa !important;
        border-left: 5px solid #1d4ed8 !important;
        border-radius: 10px !important;
        padding: 6px 9px !important;
        box-shadow: 0 5px 14px rgba(29, 78, 216, 0.12) !important;
    }
    .dept-trigger {
        border-radius: 7px !important;
        font-size: 0.77rem !important;
        font-weight: 800 !important;
        padding: 6px 11px !important;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.10) !important;
        transition: transform 0.18s ease, box-shadow 0.18s ease !important;
    }
    .dept-hover-item:hover .dept-trigger {
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 14px rgba(2, 132, 199, 0.30) !important;
    }
    .dept-trigger.erp-guide-pill {
        background: linear-gradient(135deg, #7c3aed 0%, #ec4899 100%) !important;
        color: #ffffff !important;
        border-color: #6d28d9 !important;
        text-decoration: none !important;
        box-shadow: 0 4px 12px rgba(124, 58, 237, 0.32) !important;
    }
    .dept-trigger.erp-guide-pill:hover {
        background: linear-gradient(135deg, #6d28d9 0%, #db2777 100%) !important;
        transform: translateY(-2px) scale(1.03) !important;
    }
    .kpi-grid {
        perspective: 1100px !important;
        animation: gFadeUp 0.35s ease !important;
    }
    .kpi-card {
        border-radius: 13px !important;
        padding: 13px 15px !important;
        border: 1.5px solid rgba(255,255,255,0.34) !important;
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.16) !important;
        transform-style: preserve-3d !important;
        transition: transform 0.25s ease, box-shadow 0.25s ease !important;
    }
    .kpi-card:hover {
        transform: perspective(850px) translateY(-5px) rotateX(4deg) scale(1.02) !important;
        box-shadow: 0 15px 30px rgba(15, 23, 42, 0.24) !important;
    }
    .ov-panel, .detail-drawer, .perm-card, .qc-panel, .qo-drill-drawer {
        border-radius: 14px !important;
        box-shadow: 0 8px 22px rgba(15, 23, 42, 0.10) !important;
        animation: gFadeUp 0.35s ease !important;
        transition: transform 0.24s ease, box-shadow 0.24s ease !important;
    }
    .ov-panel:hover, .qc-panel:hover {
        box-shadow: 0 12px 28px rgba(29, 78, 216, 0.15) !important;
    }
    .color-legend {
        background: linear-gradient(90deg, #ffffff 0%, #eff6ff 100%) !important;
        border: 1.5px solid #93c5fd !important;
        border-radius: 9px !important;
        padding: 7px 12px !important;
        font-size: 0.78rem !important;
        box-shadow: 0 3px 9px rgba(15, 23, 42, 0.07) !important;
    }
    .page-3d-strip {
        background: linear-gradient(125deg, #0f172a, #1e3a8a, #0284c7, #0d9488);
        background-size: 260% 260%;
        animation: gShimmer 13s ease infinite, gFadeUp 0.32s ease;
        color: #ffffff;
        border-radius: 12px;
        padding: 10px 16px;
        margin: 2px 0 8px 0;
        border: 1.5px solid rgba(255,255,255,0.28);
        box-shadow: 0 7px 18px rgba(15, 23, 42, 0.18);
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 10px;
    }
    .page-3d-left { display: flex; align-items: center; gap: 11px; }
    .page-3d-thumb {
        width: 40px; height: 40px; object-fit: contain; background: #ffffff;
        border-radius: 9px; padding: 3px; border: 1.5px solid #fbbf24;
        box-shadow: 0 4px 10px rgba(0,0,0,0.22);
    }
    .page-3d-title { font-size: 1.00rem; font-weight: 900; color: #ffffff; line-height: 1.15; }
    .page-3d-sub { font-size: 0.74rem; color: #dbeafe; font-weight: 600; }
    .page-3d-badge {
        background: rgba(255,255,255,0.20);
        border: 1px solid rgba(255,255,255,0.45);
        border-radius: 999px;
        padding: 4px 12px;
        font-size: 0.72rem;
        font-weight: 800;
        color: #ffffff;
    }
    /* ===== BRIGHT, COLORFUL & HIGH-READABILITY GLOBAL THEME ===== */
    .stApp {
        background: linear-gradient(180deg, #f0f9ff 0%, #f8fafc 45%, #eef2ff 100%) !important;
        color: #0f172a !important;
    }
    .block-container {
        font-size: 0.90rem !important;
        color: #0f172a !important;
    }
    label, .stSelectbox label, .stTextInput label, .stNumberInput label,
    .stDateInput label, .stMultiSelect label, .stTextArea label, .stRadio label,
    [data-testid="stWidgetLabel"] p {
        color: #0f172a !important;
        font-weight: 800 !important;
        font-size: 0.84rem !important;
    }
    input, textarea, [data-baseweb="select"] > div, [data-baseweb="input"] > div {
        background-color: #ffffff !important;
        color: #0f172a !important;
        font-weight: 600 !important;
        border-color: #60a5fa !important;
    }
    /* Crisp highlighted buttons across ALL pages */
    .stButton > button, .stFormSubmitButton > button {
        background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%) !important;
        color: #1e3a8a !important;
        border: 2px solid #2563eb !important;
        border-radius: 8px !important;
        font-weight: 800 !important;
        font-size: 0.83rem !important;
        padding: 0.42rem 0.85rem !important;
        box-shadow: 0 3px 8px rgba(37, 99, 235, 0.16) !important;
        transition: all 0.15s ease !important;
    }
    .stButton > button:hover, .stFormSubmitButton > button:hover {
        background: linear-gradient(135deg, #2563eb 0%, #0284c7 100%) !important;
        color: #ffffff !important;
        border-color: #1d4ed8 !important;
        transform: translateY(-1px) !important;
        box-shadow: 0 5px 14px rgba(29, 78, 216, 0.28) !important;
    }
    /* Primary action buttons (Save / Login / Open) */
    .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"],
    button[data-testid="baseButton-primary"] {
        background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%) !important;
        color: #ffffff !important;
        border: 2px solid #1e40af !important;
        box-shadow: 0 4px 12px rgba(29, 78, 216, 0.30) !important;
    }
    .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover,
    button[data-testid="baseButton-primary"]:hover {
        background: linear-gradient(135deg, #1e40af 0%, #0369a1 100%) !important;
        color: #ffffff !important;
    }
    /* Export / Download buttons in bright emerald green */
    .stDownloadButton > button {
        background: linear-gradient(135deg, #059669 0%, #10b981 100%) !important;
        color: #ffffff !important;
        border: 2px solid #047857 !important;
        border-radius: 8px !important;
        font-weight: 800 !important;
        font-size: 0.83rem !important;
        padding: 0.42rem 0.90rem !important;
        box-shadow: 0 4px 10px rgba(5, 150, 105, 0.24) !important;
        transition: all 0.15s ease !important;
    }
    .stDownloadButton > button:hover {
        background: linear-gradient(135deg, #047857 0%, #059669 100%) !important;
        color: #ffffff !important;
        transform: translateY(-1px) !important;
    }
    /* Disabled buttons remain clearly readable */
    .stButton > button:disabled {
        background: #e2e8f0 !important;
        color: #475569 !important;
        border: 1.5px solid #94a3b8 !important;
        opacity: 0.85 !important;
        box-shadow: none !important;
    }
    /* Bright, crisp Pill Tabs */
    [data-baseweb="tab-list"] {
        gap: 6px !important;
        background: #e2e8f0 !important;
        padding: 5px 6px !important;
        border-radius: 10px !important;
        border: 1px solid #cbd5e1 !important;
    }
    [data-baseweb="tab"] {
        background: #ffffff !important;
        color: #0f172a !important;
        font-weight: 800 !important;
        font-size: 0.82rem !important;
        border-radius: 7px !important;
        padding: 6px 14px !important;
        border: 1px solid #cbd5e1 !important;
    }
    [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%) !important;
        color: #ffffff !important;
        border-color: #1e40af !important;
        box-shadow: 0 3px 8px rgba(29, 78, 216, 0.25) !important;
    }
    /* Brighter Expander headers */
    [data-testid="stExpander"] details summary {
        background: linear-gradient(90deg, #eff6ff 0%, #e0f2fe 100%) !important;
        color: #0f172a !important;
        font-weight: 800 !important;
        border: 1.5px solid #93c5fd !important;
        border-radius: 8px !important;
    }
    /* Sharper headings & banner text */
    .erp-screen-title {
        font-size: 0.96rem !important;
        font-weight: 900 !important;
        color: #0c4a6e !important;
    }
    .screen-heading {
        font-size: 0.93rem !important;
        font-weight: 900 !important;
        color: #0f172a !important;
        background: linear-gradient(90deg, #dbeafe 0%, #f0f9ff 100%) !important;
        border-left: 5px solid #1d4ed8 !important;
        padding: 6px 12px !important;
    }
    .kpi-label { font-size: 0.72rem !important; font-weight: 800 !important; }
    .kpi-val { font-size: 1.32rem !important; font-weight: 900 !important; }
    .kpi-detail { font-size: 0.74rem !important; font-weight: 700 !important; }
    [data-testid="stDataFrame"] {
        border: 1.5px solid #93c5fd !important;
        border-radius: 8px !important;
        overflow: hidden !important;
        box-shadow: 0 3px 10px rgba(15, 23, 42, 0.08) !important;
    }
    [data-testid="stDataFrame"] td, [data-testid="stDataFrame"] th { white-space: normal !important; word-wrap: break-word !important; overflow-wrap: anywhere !important; line-height: 1.42 !important; font-size: 0.84rem !important; font-weight: 600 !important; color: #0f172a !important; }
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
    if role == "Admin" or dept_name == "ERP Guide" or page_code == "__ERP_GUIDE__":
        return True
    if dept_name == "Manage App" or page_code in ("__MANAGE_APP__", "__COMPANY_DETAILS__", "__EMPLOYEE_PERMISSIONS__"):
        return False
    if role == "Viewer":
        return dept_name in NON_ADMIN_DEPTS and page_code in VIEWER_PAGES
    return dept_name in set(u.get("departments") or []) and page_code in set(u.get("pages") or [])


def _file_to_data_uri(path: Path, mime: str) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


_BUILTIN_KALPANA_LOGO_URI = "data:image/jpeg;base64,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"
_BUILTIN_ISO_LOGO_URI = "data:image/png;base64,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ZsXxKaVG4lssJ6PH4y0rKzOZTNFoBJFUV1cvWbKkqKjI4XCcfvrpv8SU03jPhvbtt9/u27cvIyOjb9++Z5111r59+xYsWOD3+z/66KO77rrLKNZF2mQ91ZMNSuOD6bq+cOFCQ10YMWJEcnIy57x9+/bbt2/fvXv3l19+8ac/3aTr7ETsBwAwm80PPPBAeXl5QUHBvn379u3bBwDt2rVLTExMSEgYPnzEpZdekpube0KlrrVr1/79738H4IqiaJpeVVWVn5+v6/q4cePGjBnzS7LRDVvE+vXrN27cSClNSEjo2rVrSkqKkUK0d+/eV1555aqrrsrKyopzSjjUttLw9ddLGGOJiYmzZs0yshOvuuqqffv2bd26dfHixddee11zC9+vPofevXt/9dVX//nP859++ml9fYPX6y0rKysrKwOAFStWLF369RtvvN679wnEZVFRUZPabpzm7dq1Gzp06KOPPtqKpTbGtzOsv99//73b7Z40adLgwUMAYPToUSNHnl5UVFReXr5hw/p27doZ9521QXWHnGREEkJ0XV+xYkVx8QHOeVZWFiGkrKysvLzc6XTabDZCyP79BxYuXCgILZdO/eUx6sbjDodjzpy/b9y4af78+ffdd9+IESPS09MdDockSevXr5848RyjNtUJWooOHXKuv/66M888My0tTRTFnJychx9+6P333/+FlQuMPDifz7dlyxZCiCEoRyLhsrKyUChsWM4JIS+++JJx6fmJe8HfDac09qXP51u8eLFhPNu8efNhF70LgrB9e8ELL7wwbdo0wxN4WCeyLFsslliS/E0msyCIR84hGo36/f7q6qr09AyXy9W/f//+/fvfdtttPp/v2WeffemllyorK61Wi9frcTicJ2gpJk48+7HHHrfbHatWrbr11ls3b978wAMPcM6nTbtYkn5+nSPj7H7vvbnffvstY+zAgQO333777bff3ryNKIrLli0rLCzMzMxsm8c3OclsEgB27y40LkECALfbbUhybrc7KSnJkL4BoL6+fseOHUb9k8M4XHNQGsmvhBxy7WZTKaLExMTm9e6bLiS9/vrrU1NTc3P7fPrpp8ZwnHNN0xwOx5QpU3r27Mk5j0Si+/cXn7ijLRJRNE0HgCFDBk+bNi0pKWn37j1PPfX09u0Fv5xDf/vtco/HIwiCLMtJSUlutzuhkaCxpsOiRYsaGhpar+R96nPKJja5ZMmSLVu2UErHjBk9fvwEWZZ1XeMcBEGoqalZtWrVjz/+uG3btueff/6FF15o7kYzNKS0tLSm+z7y8ra89957M2bMCIfDRk2zwsLCwsJCw6/YsWNH41LO5tgSRbFHjx42m83v9z/zzDMjR47s3r27cW18MBjcvr2gtrYWEUVRyM7OOqEiV+MeM82aNaugoGDevHmbN2/+97///c47bxPyczLCjLX67rvvjD2fnp5+3nmTevXqbZR4MJSngoKCxYsXV1RUfPTRRzNnzhw4cOBhPtg/oqJjmIgjkYgsy3ffPWfEiBHGYnHOEYmqRjMz25WVle3du3fdunXhcPgwR62BkkGDBiUmJjY0NJSXl99777179+457bShgiAcOHDg448/XrNmjVE/sn///klJSZqmNT/rZVmeMGH8ggUL1q1bt2vXrltvvXX69Ok9e/bUNO2HH354//33d+7cCQAjR450udzHLOzWlJ4boyBotDeoCUnp6emzZ8/es2fPunXr1q5d+/XXX5977qSj2WtoMzrSa0ApXb58ueEpHTZs2J13/jUzM9O4PN1oU1tbu3379qqqKp/Pt3r16u7du1ssljZnG+JHIeOGmB07dkydOiU/P5//MjKcK6FQ6MUXXzR07ZSUFKMc1GG0cePG4cOHA4AkSQ899I/midhGP4wxv98/d+5c49IuQww1iggYJQIBoGPHjtddd92ePXuaXqQ5qary7rvvnnbaaUZjm82WmpqampraVP3nmmuuLizcFcsbff75500r+dFHHxk/Np9w81xyxthXX31llIybNm1aXV0d59xYBI/H889//tOog9C7d+/i4uIWhystLb388suN4W688camx5vuUtm9e/cZZ5xhNHj88cebHmxOt9xyi9Fg8ODBW7Zsad7JiaY9e/ZccMEFBQUFLX6XJjqpnNKoxzxmzBiTyTRgwIDDLmA09mv79u0vuugiY383leb/SQQmxIDRxRdf7HQ6lyz5uqamuqSkxLhj1GazJScnpaSkDh8+Yvz4s42whiM5iiCI06ZNc7vdS5cuLSoqamho8Pv9iqJ06tQpOzu7T58+kydP7tKla+tnd9MdUxdccIHdbtc0ralyy5FPNf2SkpI8adKkkpKSwYMHG355oyK6w+GYPHlyJBIx+PQPP/xwmB2xqejrgAEDQqGQLMvGpmo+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depUQghj7MMPP/T7/VdeeaXL5TrIkk8WnSjjufEOgiAOGDDg/PPPDwSC69dv6N69x8SJE10u1/Ll3/7www+6cas1Y/Pnzy8oKBAEIS8vLz8/3+hhy5Yt9913X69evY782IhYXFw8b9681157fcmSJQCg63pxcfHChQs9Hq/RrKamZv78+XV1devWrZs374MRI0bcfvvtOTk5r7zyytatW4cPHz516tSMjHYLFy7KyMiYOnVqr1691qxZs3Xr1kmTJl166aVjx47Ny8t7/vnnQ6HQjh3bt23bFolEAGDPnt0ffPDBAw88sGjRImPco+1JQkgoFHrrrbcWL/5i4sSJV199ta7r//73v8vKSisqKl588aX+/Qdccskl48ePHzNmTMeOHXfu3LVz586BAwdOnjz53HPPraioeOaZp6PR6HnnnTd48JDvv19bX98wadJ5p512miBQQ1Osrq5+/fXXly1bNmzYsJkzZ5599tkfffTRO++8AwBr166dN2/e4sWL6+vrAaCuru6LL7547bXXgsFAScmB5557vmvXrldddVVOTs5XX321dOnSYDC4fv36jRs3GnueEJKfn//jjz8arISf3PLBJ5Yzi6I4ZswYRNyxY3tNTc3QoUMHDBhQVlaWkJBosVgM4CKicYgMHDhw/fr1K1euOOuss3SdrVmzJikpaeDAgQZLaCb/6JTSDz74wOVy3XzzzQsXLrzyyivbt29vtVqNrd8oEdGEhASHw7Fx48bt27d36NChR48eaWnpWVlZFotl0KBBxtD/+9//Tj/99MGDBxucxu12n3766WazORqN7tix48knnwwGg1arraHBY3T71VdfTp48OTExcf78T2+55RZCaItcRNM0URSXL1++evXqadOmTZo0CREzMzM///xzAM45T0lJGTZsWLdu3Zoeb2ioT0xMuPDCKS6X0+jhsssuS0hIGDRoUHFx8eeff96/f/9zzjnHkFUa923e3Llzn3322bPPPhsROeeMMeOvhgyTl5e3b9++xMTEdevWFRQUGEydc9a5c+cRI0b06tXLarWuWbNm9+7dgwYNtFqtdru9ifETQvA3Kqx1wsUFA0+kkQwoEEKabz5EVFUtKyurc+dOBw6U6Lq+ZcuWpUuXPvDAA4etC2NMkiTG2OLFi/v37//cc89dfvnlCxYsuPXWWw/b0IioaVp1dfWsWbMWLVo0duzYkSNPz83NnTJlapcuXYxum89KVdXU1NQVK1ZMmTIlOztLUdSVK1ded911VquVc845lySpvLx8+/YdN9xww4QJE/72t7/Nmzdv+vTpuq4fTerKz89njA0dOtRATFpa2vTp081mM+fc5/NdfPHF6enpJSUlw4cPv+eee3r06Llo0f8uumhqhw4dZNn0448/jhs3LiMjw1guTdM454IgGF0dlNerqhMSEvr0yUXEffv2VVVVOZ1OxpghUmdmZnbr1m3VqlV9+/YtLS1NT88IhUKIaLXaamtrL7vssnbt2m3fvr13794XXnhhampaKBR68MEHFyxYoCiKJEl5eXlXXHGFLMunICgNTsAbqekXs9lknH26rttsNkRwOOwjRpy+b99769at27Jly44dO66+etZhbNI4u9esWVNYWFhZWfnXv/51/fr1siyFQkHOucPh4Jzrum6cnogYDoetVuuCBQvWr1+/Y8eODz/88L///fCzzz4bMWKEMZOmWRFCAoGA3W6fOHHiunXr3n///TvuuGPOnDlNHXLOCwt3bdmS9/jjj+fk5KxZsyY5OXnGjBns6MmmqqoaE9Z13XgRu91ubBhK6dVXX52dnV1cXJyT0yEpKXHbtm2EkMGDB4dCoaeffnry5MlvvfVWE+83JsAYay7CGksny7KmaQsXLpwzZ46mad26dV+69GvOebdu3Xr16rVq1aq8vLyqqspRo84QBIIIlFLG2IwZM4YNG7Zp06YPPvjg7bffvuaaayRJHD9+/PXXX2+1WhoaPO+++y5jTFXVUxCUTfySUmrwJ2NR9uzZaxwxhvjSt29fADJgwIBly5Y98cQTADB58mSz2dJcaDPQjIhffPFFbm7umWeeKUnSsGHDtmzJX758RVJSktfrNZlMRrfV1dWCIGRkpP/734/X1tY/9tijo0ePPuuss/7xj3/MnTt34MCBhkGg6ZASRTEQCLRr1+6qq66aNm1aZmbm22+/fd1113bs2AkRTSZTOBxesGBBly5dBwwY0KVLlz179nz99dcFBQU9evQ48gQ3/tmnT5/Vq78rKCjo2bMnpbS2tvahhx4aO3asrusJCQlTpkxp37590yMVFeXt2mXMmjXL6XQOGDBg9uzZ33777bnnntviYWrsupSUlB9++GH79h2nn376VVddNW7cuOXLl7/55hseT4MoirIsjx492hBvrr56Vs+evX744QdE9Pl8GRkZF110Uffu3ceNG+fz+crKykpKSmw2+5AhWZMmTTL637BhQ2lpqa7rpywoFSUaCoUMpuJ2u8eOHfvYY4+98MIL/fv3X7lyBQCMHTtWliVCTKNGjXrttdfMZvPChQsP+9gGnygoKPjss88uuuiiW265xTigX3jhhS+//OKGG27Mzc19/vnnzznnHJvNduedd06YMGHQoEE//vjjW2+9abNZx44dm5+fX11dfeGFFxrAZYxFo1FjVpxzVVUB0Gw2OxyOm2+++csvv5g584pPPvlE0zRCyJo1a/bt2z9lytSLLppmNpt79ux5++23P/nkk2+++eaROjghRNf1sWPHfvPNN3fddRcAJCYmzp377vLlK2bPvqahoaGkpGTBggU5OR18Ph+ltEePnpFIhFIqy3JSUtLll1/+1Vdf3XTTTZ07dzbkzkgkomlac8QDwJAhQy6//PJbb7314osvPvPMM+vq6lasWOF0ujIy2vl8vmAw0LVrV0OV6dOnr9vtqq9v0HUmSVJR0b6PPvpo0KBBe/fu2bBh/YgRIxITE8LhcJM9CBFDoVAoFOK/xQ0pQoxH8M+bnIEqxliHDjmRiGK32znnsixfcMEFdXV1X3/99cqVKznnN954w/jx4w1Bs3v37hdccIEkSb169eKcIf4kfRrT2LNnz6hRo84991ybzQYALpfrwgsnf/zxx5zzG2+88a233vrkk09UVR05cuTNN99stdquvPIqSZIXL168efNmSsno0aOnTJlCKeWcWyyWrl27WiwWzrmmqT169PD7/aFQ0Gazp6WlvfzyK3fcccd3332Xnp4uCEJZWdnw4cNHjx7ldrsB4LTTTps9e/bXX38VCPgtFuth62O8td1uv+mmmygl8+a9LwiiLMuPPvqv3Nw++/btHz161I8/ri0o2Ob3+ykVEUlqaprP5zfMhwDwr3/96+qrr16xYkWHDh2sVkufPn3S09N0XTdWyZCIEhMTH3jg/hdffGnt2rXr16/XNC0xMfGaa65xOBzZ2dmpqSmEkLPOOsvv92dlZZnN5s6dO4milJqaesYZI/Pz88vLS4PB8GmnDb300uk2mzUrK8uwNBmT79KlS1JSkiRJTULXryLLxWS6OWaOzr333nPffffn5ub+ktnU1taGw+Hk5OQmIUlRlB9//LGhoaF9+6wePbqZTOam36uqqiilGRkZLXZVVlaGiKmpqcbnIYT4/f79+4vbt890uVwHDhzYu3dvJBIdNGhgcnJyo2ynbdiwvqamJj09PTc3t2kOgUCguLg4OzvbZrMZTJcxPS0tvUlxyc/fQghNTk4OhUKqqtpstpSUFEop50AI1tfXl5aWdOvWTZZNrbx7OBz+/vs10ajStWu3zp07AUBlZWVdXZ3f72tcf2zXLsNkMoVCoeTkZKvVajy4a9euaDTas2cvRCgpKTGbzcnJKeSIyBXG+ObNmyoqKhwOR48ePYy33rt3LyJ27NjR6/UaVnRJkgoLd3fu3CkUClVVVXq9Pl3XbDZ7Tk6O3W5XFLWiopxSmpmZ2ShOVOi6np6eTn9xnEMTFRUV3XnnnQ8//HDrOTo/CfuHkaHubd++/cILJ2/dutUQ1fWfRYzpTd0av2iaeuRwxp84Z40ttcMGNP7ZJPIf9ovxyKF9qrquq+rhY+l601g/zappXM6NUbUjHzx0XO2wl2qRVFU5Ykoab5WOWCJmGHqaRj+0f7XZzLkhhDS9WvN3PKzZYY80/bVphKON+LMxoOv6rl27zj333IKCgiaAtUjCMRWUQCC4YsWKPXt24y+4GtBY1ubSOmOMMZ1zQxUliKRpkxhCXiueksO6Mj4bIbTxr4xzQ7Uihiuu+VhNNqDGsXRCDA3s4LiEkKb0Lk3TDdWq0Y0EiIe9AhME2nqQgfFdmyxQxuF4mM5uTOmw99I0zdDTAbiuM2PyLfZvrIkxPaMHY0RDp2xKZjVe1uit+dDGmcMYQwRjGZvWuWkNf7EzBTiHkpLSUCh0TNYrtO6ScbvdI0aMqK6u9vt9R4YrxClOsYcHIUI4HGkSyluxzB9VpmzSUfx+vxGjEF/ZOP1y57PZbLLbHU3q2vGBMk5x+q3o2CahOGrj9Kvzy59pEopTnH4r+n95EDgkcpAzMAAAAABJRU5ErkJggg=="


def _load_logo_data_uri() -> str:
    prof = get_company_profile()
    if prof.get("logo_data_uri"):
        return str(prof["logo_data_uri"])
    _base_dir = Path(__file__).resolve().parent
    for p in (
        _base_dir / "assets" / "company_logo.png",
        _base_dir / "assets" / "logo.png",
        _base_dir / "logo.png",
        _base_dir / "static" / "logo.png",
        Path("assets/company_logo.png"),
        Path("logo.png"),
        Path("assets/logo.png"),
        Path("static/logo.png"),
    ):
        if p.exists():
            try:
                return _file_to_data_uri(p, "image/png")
            except Exception:
                pass
    return _BUILTIN_KALPANA_LOGO_URI


def _load_iso_logo_data_uri() -> str:
    prof = get_company_profile()
    if prof.get("iso_logo_data_uri"):
        return str(prof["iso_logo_data_uri"])
    _base_dir = Path(__file__).resolve().parent
    for folder in (_base_dir / "assets", _base_dir, Path("assets"), Path(".")):
        for fname in ("iso_tuv.png", "iso_tuv.jpg", "iso_tuv.jpeg", "tuv_austria.png", "tuv_austria.jpg", "iso_logo.png"):
            fp = folder / fname
            if fp.exists() and fp.is_file():
                try:
                    ext = fp.suffix.lower().lstrip(".")
                    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
                    return _file_to_data_uri(fp, mime)
                except Exception:
                    pass
    return _BUILTIN_ISO_LOGO_URI


def _load_iso_badge_html(compact: bool = False) -> str:
    """Display official TÜV AUSTRIA EN ISO 9001 logo cleanly aligned inside header bars."""
    uri = _load_iso_logo_data_uri()
    h = 44 if compact else 56
    return (
        f'<div style="display:inline-flex;align-items:center;justify-content:center;background:#ffffff;'
        f'border-radius:8px;padding:2px 5px;border:1.5px solid #e2e8f0;'
        f'box-shadow:0 3px 10px rgba(15,23,42,0.18);overflow:hidden;flex-shrink:0;">'
        f'<img src="{uri}" alt="TÜV AUSTRIA EN ISO 9001" '
        f'style="height:{h}px;width:auto;max-width:110px;object-fit:contain;display:block;"/>'
        f'</div>'
    )

def _get_clean_motor_cards() -> list:
    specs = [
        (
            "Standard Motors (0.25 HP - 20 HP)",
            "IE2 / IE3 Foot & Flange Induction",
            ["std_motor.jpg", "std_motor.jpeg", "std_motor.png", "std_motor.webp", "white_motor.jpg", "white_motor.jpeg"],
        ),
        (
            "Vibrator Motors (Special)",
            "Double Side Shaft Screening & Compaction Drive",
            ["vibrator.jpg", "vibrator.jpeg", "vibrator.png", "vibrator.webp", "double_shaft.jpg", "double_shaft.jpeg"],
        ),
        (
            "Long Shaft Motors",
            "Extended Shaft Blower & Mixer Builds",
            ["long_shaft.jpg", "long_shaft.jpeg", "long_shaft.png", "long_shaft.webp"],
        ),
        (
            "OEM & Custom Assemblies",
            "Brake Motor & Special Voltage Builds",
            ["oem_motor.jpg", "oem_motor.jpeg", "oem_motor.png", "oem_motor.webp", "brake_motor.jpg", "brake_motor.jpeg"],
        ),
    ]

    base_dir = Path(__file__).resolve().parent
    search_roots = [
        base_dir / "assets" / "motors",
        base_dir / "motors",
        base_dir / "assets",
        base_dir,
        Path("assets/motors"),
        Path("motors"),
        Path("assets"),
        Path("."),
    ]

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
        f'<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">'
        f'{_load_iso_badge_html(compact=False)}'
        f'<div class="login-since-pill">SINCE {prof["since_year"]} <span class="login-years-chip">{prof["years"]}+ YEARS</span></div></div></div>',
        unsafe_allow_html=True,
    )
    if st.session_state.get("_idle_logged_out_msg"):
        st.warning("Session expired after 30 minutes of inactivity. Please sign in again.")

    col_l, col_m, col_r = st.columns([3.3, 4.4, 3.3], gap="medium")
    with col_l:
        st.markdown(
            f"""
            <style>
            @keyframes mascotBreathe {{
                0%, 100% {{ transform: translateY(0px) rotate(0deg) scale(1); }}
                50% {{ transform: translateY(-4px) rotate(1.2deg) scale(1.03); }}
            }}
            .login-mascot-card {{
                background: linear-gradient(145deg, #eff6ff 0%, #ffffff 55%, #ecfdf5 100%);
                border: 2px solid #93c5fd;
                border-radius: 14px;
                padding: 12px 14px;
                box-shadow: 0 8px 20px rgba(29,78,216,0.12);
                text-align: center;
                height: 100%;
            }}
            .login-mascot-bubble {{
                position: relative;
                background: #ffffff;
                border: 1.5px solid #2563eb;
                border-radius: 12px;
                padding: 8px 10px;
                margin-top: 8px;
                text-align: left;
                box-shadow: 0 4px 12px rgba(37,99,235,0.10);
            }}
            .login-mascot-title {{ font-size: 0.88rem; font-weight: 900; color: #1d4ed8; margin-bottom: 3px; }}
            .login-mascot-msg {{ font-size: 0.78rem; font-weight: 600; color: #0f172a; line-height: 1.38; }}
            .login-mascot-tip {{ font-size: 0.72rem; font-weight: 700; color: #047857; margin-top: 5px; border-top: 1px dashed #cbd5e1; padding-top: 4px; }}
            </style>
            <div class="login-mascot-card">
                <div style="display:flex;justify-content:center;">{_human_mascot_html(size_px=112)}</div>
                <div class="login-mascot-bubble">
                    <div class="login-mascot-title">👋 Welcome to Kalpana Super ERP!</div>
                    <div class="login-mascot-msg">
                        Enter your <b>Username &amp; Password</b> to sign in and keep your password saved securely.<br/>
                        After login, use the <b>🤖 Chat Bot</b> for instant live orders, pages &amp; help.
                    </div>
                    <div class="login-mascot-tip">🔐 Safe Login &bull; 30-Min Auto-Logout Guard</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_m:
        st.markdown('<div class="login-form-card"><div style="font-size:1.02rem;font-weight:900;color:#091e3a;text-align:center;margin-bottom:6px;">Sign In to ERP</div>', unsafe_allow_html=True)
        with st.form("erp_login_form", clear_on_submit=False):
            u = st.text_input("Username").strip().lower()
            p = st.text_input("Password", type="password")
            ok = st.form_submit_button("Login", type="primary", use_container_width=True)
        if ok:
            if u not in users_db and not st.session_state.get("emp_users_provisioned"):
                try:
                    pull_sheet_to_store("Employee_Master")
                    users_db = st.session_state["users_db"]
                except Exception:
                    pass
            rec = users_db.get(u)
            if rec and rec.get("active", True) and rec.get("pw_hash") and _hash_password(p, rec.get("salt", "")) == rec.get("pw_hash"):
                _sync_user_session(u)
                depts = st.session_state["auth_user"]["departments"]
                st.session_state["active_dept"] = "Live Center" if "Live Center" in depts else (depts[0] if depts else "Manage App")
                st.session_state["_motivate_event"] = {"sheet": "WELCOME", "action": "login", "ts": time.time()}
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
            '<div style="margin-top:10px;padding-top:8px;border-top:1px solid #e2e8f0;">'
            '<div style="font-weight:900;color:#1d4ed8;margin-bottom:4px;">Quick Access &amp; Security</div>'
            '&bull; Role-Based Access &amp; Audit Trail<br/>'
            '&bull; Live Google Sheet Sync<br/>'
            '&bull; <b>Tip:</b> Always log out on shared PCs'
            '</div>'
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
        (r"जन[^\s/-]*", "01"),
        (r"फर[^\s/-]*|फ़र[^\s/-]*", "02"),
        (r"मार[^\s/-]*", "03"),
        (r"अप्र[^\s/-]*", "04"),
        (r"मई[^\s/-]*", "05"),
        (r"जून[^\s/-]*", "06"),
        (r"जुला[^\s/-]*", "07"),
        (r"अग[^\s/-]*", "08"),
        (r"सित[^\s/-]*", "09"),
        (r"अक्त[^\s/-]*|अक्टूबर|अक्टू[^\s/-]*", "10"),
        (r"नव[^\s/-]*", "11"),
        (r"दिस[^\s/-]*", "12"),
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


def attach_delivery_category_column(df: pd.DataFrame, del_col: str, today_dt: date = None) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    ref_today = today_dt or date.today()
    series_vals = out[del_col].tolist() if (del_col and del_col in out.columns) else [""] * len(out)
    classified = [classify_delivery_3_categories(v, ref_today) for v in series_vals]
    out["_del_cat_code"] = [c[0] for c in classified]
    out["delivery_bucket"] = [c[1] for c in classified]
    return out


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
                row_cat = "CROSSED" if "DATE CROSSED" in sv else ("WITHIN 7 DAYS" if "WITHIN 7 DAYS" in sv else ("UPCOMING" if "UPCOMING" in sv else ""))
        for i, (col_name, val) in enumerate(row.items()):
            cl, sv = str(col_name).lower(), str(val).strip().upper()
            wrap = "white-space: normal; word-wrap: break-word; overflow-wrap: break-word; vertical-align: middle;"
            if "delivery category" in cl or "delivery_bucket" in cl:
                styles[i] = (
                    f"background-color: #fee2e2; color: #991b1b; font-weight: 800; {wrap}" if row_cat == "CROSSED"
                    else f"background-color: #fef3c7; color: #92400e; font-weight: 800; {wrap}" if row_cat == "WITHIN 7 DAYS"
                    else f"background-color: #dbeafe; color: #1e40af; font-weight: 800; {wrap}" if row_cat == "UPCOMING"
                    else f"background-color: #f1f5f9; color: #475569; {wrap}"
                )
            elif "delivery date" in cl:
                styles[i] = (
                    f"background-color: #fef2f2; color: #dc2626; font-weight: 800; {wrap}" if row_cat == "CROSSED"
                    else f"background-color: #fffbeb; color: #b45309; font-weight: 800; {wrap}" if row_cat == "WITHIN 7 DAYS"
                    else f"background-color: #eff6ff; color: #1d4ed8; font-weight: 800; {wrap}"
                )
            elif i == 0 or cl in ("id", "sl.no", "record id"):
                styles[i] = f"background-color: #e0f2fe; color: #0369a1; font-weight: 800; text-align: center; {wrap}"
            elif "sale order number" in cl or "work order id" in cl or "code" in cl:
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


@st.cache_resource
def _get_http_session():
    s = requests.Session()
    adapter = requests.adapters.HTTPAdapter(pool_connections=24, pool_maxsize=24)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    return s


# ================= ZERO-HANG MULTI-USER SHARED RAM BUS & SILENT BACKGROUND SYNC =================
_BG_SYNC_CORE_TABS = (
    "Live_Tracking",
    "Production_Plan",
    "Production_Actual",
    "Work_Order_Master",
    "SO_Master",
    "Customer NC Register",
    "Breakdown Register",
    "Leave_Requests",
)


@st.cache_resource
def _get_shared_erp_bus():
    """Single thread-safe in-memory store shared by ALL LAN users & browser tabs (0 DB lag)."""
    return {
        "lock": threading.Lock(),
        "tables": {},         # tab_name -> (df, raw_headers, updated_ts)
        "versions": {},       # tab_name -> int version counter
        "presence": {},       # username -> {"name": str, "role": str, "page": str, "ts": float}
        "activity": [],       # recent cross-user save events (max 15)
        "daemon_started": False,
        "last_bg_sync_ts": 0.0,
        "bg_sync_ok_count": 0,
        "bg_sync_err": "",
        "broadcast": None,    # {"msg": str, "by": str, "ts": float, "level": str}
    }


def _parse_rows_to_df(rows: list):
    if not rows:
        return pd.DataFrame(columns=["id"]), []
    raw_headers, data_rows = rows[0], rows[1:]
    seen, col_names = {}, []
    for i, h in enumerate(raw_headers):
        base = to_col_name(h, i)
        cnt = seen.get(base, 0) + 1
        seen[base] = cnt
        col_names.append(base if cnt == 1 else f"{base}_{cnt}")
    date_flags = [("date" in c and "updated" not in c) for c in col_names]
    ncols = len(col_names)
    recs, rn = [], 1
    for r in data_rows:
        rlen = len(r)
        vals = [
            normalize_display_date(str(r[i]).strip()) if (i < rlen and date_flags[i])
            else (str(r[i]).strip() if i < rlen else "")
            for i in range(ncols)
        ]
        if any(vals):
            rec = {"id": str(rn)}
            rec.update(zip(col_names, vals))
            recs.append(rec)
            rn += 1
    df = pd.DataFrame(recs) if recs else pd.DataFrame(columns=["id"] + col_names)
    return df, raw_headers


def _bg_fetch_single_tab(tab_name: str, bus: dict):
    """Fetch a single sheet into shared RAM silently without touching any user UI thread."""
    try:
        sess = _get_http_session()
        r = sess.get(WEB_APP_URL, params={"key": SECRET_KEY, "sheet": tab_name}, timeout=20, verify=False).json()
        if not r.get("ok"):
            return False
        df, raw_headers = _parse_rows_to_df(r.get("rows", []))
        now = time.time()
        with bus["lock"]:
            bus["tables"][tab_name] = (df, raw_headers, now)
            bus["versions"][tab_name] = int(bus["versions"].get(tab_name, 0)) + 1
            bus["last_bg_sync_ts"] = now
            bus["bg_sync_ok_count"] = int(bus.get("bg_sync_ok_count", 0)) + 1
            bus["bg_sync_err"] = ""
        return True
    except Exception as ex:
        with bus["lock"]:
            bus["bg_sync_err"] = str(ex)[:120]
        return False


def _bg_sync_loop(bus: dict):
    """Silent daemon loop refreshing core sheets in staggered intervals (never rate-limits GAS)."""
    time.sleep(8)  # Let initial user request settle first
    while True:
        try:
            for tab in _BG_SYNC_CORE_TABS:
                _bg_fetch_single_tab(tab, bus)
                time.sleep(1.5)
        except Exception:
            pass
        time.sleep(max(45, int(AUTO_SYNC_SECONDS)))


def _ensure_bg_sync_daemon():
    """Start the single server-wide background sync thread exactly once."""
    bus = _get_shared_erp_bus()
    with bus["lock"]:
        if bus.get("daemon_started"):
            return
        bus["daemon_started"] = True
    t = threading.Thread(target=_bg_sync_loop, args=(bus,), daemon=True, name="kalpana-bg-sync")
    t.start()


def _trigger_async_tab_refresh(tab_name: str):
    """Kick off an instant non-blocking background refresh for one sheet after a save."""
    bus = _get_shared_erp_bus()
    threading.Thread(
        target=_bg_fetch_single_tab,
        args=(tab_name, bus),
        daemon=True,
        name=f"kalpana-ref-{tab_name[:12]}",
    ).start()


def _record_user_presence(active_page: str):
    """Track active LAN users in shared RAM (zero DB cost)."""
    auth = st.session_state.get("auth_user") or {}
    uname = str(auth.get("username", "")).strip()
    if not uname:
        return
    bus = _get_shared_erp_bus()
    now = time.time()
    page_lbl = PAGE_LABELS.get(active_page, str(active_page).replace("_", " ").title())
    with bus["lock"]:
        bus["presence"][uname] = {
            "name": str(auth.get("name", uname)),
            "role": str(auth.get("role", "User")),
            "page": page_lbl,
            "ts": now,
        }
        # Prune idle entries > 5 mins
        stale = [u for u, info in bus["presence"].items() if now - float(info.get("ts", 0)) > 300]
        for u in stale:
            bus["presence"].pop(u, None)


def _record_shared_activity(tab_name: str, action: str):
    auth = st.session_state.get("auth_user") or {}
    nm = str(auth.get("name", "User")).split()[0]
    lbl = PAGE_LABELS.get(tab_name, str(tab_name).replace("_", " "))
    bus = _get_shared_erp_bus()
    with bus["lock"]:
        bus["activity"].insert(0, {
            "user": nm,
            "action": action.upper(),
            "sheet": lbl,
            "ts": time.time(),
        })
        bus["activity"] = bus["activity"][:15]


@st.cache_data(ttl=1800, show_spinner=False)
def cached_fetch_tabs(bust: int = 0):
    sess = _get_http_session()
    r = sess.get(WEB_APP_URL, params={"key": SECRET_KEY}, timeout=15, verify=False).json()
    return r.get("sheets", []) if r.get("ok") else []


@st.cache_data(ttl=1800, show_spinner=False)
def cached_fetch_sheet_rows(tab_name: str, cache_bust: int = 0):
    sess = _get_http_session()
    r = sess.get(WEB_APP_URL, params={"key": SECRET_KEY, "sheet": tab_name}, timeout=25, verify=False).json()
    if not r.get("ok"):
        raise RuntimeError(r.get("error", f"Failed to sync {tab_name}"))
    return r.get("rows", [])


@st.cache_data(ttl=1800, show_spinner=False)
def cached_parse_sheet_df(tab_name: str, cache_bust: int = 0):
    rows = cached_fetch_sheet_rows(tab_name, cache_bust)
    if not rows:
        return pd.DataFrame(columns=["id"]), []
    raw_headers, data_rows = rows[0], rows[1:]
    seen, col_names = {}, []
    for i, h in enumerate(raw_headers):
        base = to_col_name(h, i)
        cnt = seen.get(base, 0) + 1
        seen[base] = cnt
        col_names.append(base if cnt == 1 else f"{base}_{cnt}")
    date_flags = [("date" in c and "updated" not in c) for c in col_names]
    ncols = len(col_names)
    recs, rn = [], 1
    for r in data_rows:
        rlen = len(r)
        vals = [
            normalize_display_date(str(r[i]).strip()) if (i < rlen and date_flags[i])
            else (str(r[i]).strip() if i < rlen else "")
            for i in range(ncols)
        ]
        if any(vals):
            rec = {"id": str(rn)}
            rec.update(zip(col_names, vals))
            recs.append(rec)
            rn += 1
    df = pd.DataFrame(recs) if recs else pd.DataFrame(columns=["id"] + col_names)
    return df, raw_headers


def _get_sheet_bust(tab_name: str) -> int:
    return int(st.session_state.get(f"cache_bust_{tab_name}", st.session_state.get("cache_bust", 0)))


def pull_sheet_to_store(tab_name: str, force_refresh: bool = False):
    bus = _get_shared_erp_bus()
    if not force_refresh:
        with bus["lock"]:
            shared = bus["tables"].get(tab_name)
        if shared is not None:
            df_sh, hdr_sh, upd_ts = shared
            st.session_state[f"mem_df_{tab_name}"] = df_sh
            st.session_state[f"headers_{tab_name}"] = hdr_sh
            st.session_state[f"last_sync_{tab_name}"] = upd_ts
            if tab_name == "Items_Master":
                st.session_state.pop("_memo_items_opts", None)
            elif tab_name == "Process_Master":
                st.session_state.pop("_memo_proc_index", None)
            if tab_name == "Employee_Master":
                provision_employees_as_viewers(force=False)
            return len(df_sh), hdr_sh
    bust = _get_sheet_bust(tab_name)
    if force_refresh:
        bust += 1
        st.session_state[f"cache_bust_{tab_name}"] = bust
    df, raw_headers = cached_parse_sheet_df(tab_name, bust)
    now = time.time()
    with bus["lock"]:
        bus["tables"][tab_name] = (df, raw_headers, now)
        bus["versions"][tab_name] = int(bus["versions"].get(tab_name, 0)) + 1
    st.session_state[f"mem_df_{tab_name}"] = df
    st.session_state[f"headers_{tab_name}"] = raw_headers
    st.session_state[f"last_sync_{tab_name}"] = now
    # Invalidate derived lookup caches for ONLY this tab
    if tab_name == "Items_Master":
        st.session_state.pop("_memo_items_opts", None)
    elif tab_name == "Process_Master":
        st.session_state.pop("_memo_proc_index", None)
    if tab_name == "Employee_Master":
        provision_employees_as_viewers(force=False)
    return len(df), raw_headers


CRITICAL_ALERT_SHEETS = {"Customer NC Register", "Breakdown Register", "Leave_Requests"}


def push_row_to_google(tab_name: str, action: str, data: dict, row_number: int = None):
    # Auto-align data keys case-insensitively to live Google Sheet headers (e.g. Process_Name_To -> Process_Name_TO)
    live_headers = st.session_state.get(f"headers_{tab_name}") or []
    aligned_data = dict(data) if isinstance(data, dict) else data
    if isinstance(data, dict) and live_headers:
        hdr_norm = {re.sub(r"[^a-z0-9]+", "", str(h).lower()): h for h in live_headers}
        aligned_data = {}
        for k, v in data.items():
            kn = re.sub(r"[^a-z0-9]+", "", str(k).lower())
            target_k = hdr_norm.get(kn, k)
            aligned_data[target_k] = v
    payload = {"key": SECRET_KEY, "action": action, "sheet": tab_name, "data": aligned_data}
    if row_number is not None:
        payload["rowNumber"] = row_number
    if action == "add" and tab_name in CRITICAL_ALERT_SHEETS:
        payload["notify"] = True
    sess = _get_http_session()
    res = sess.post(WEB_APP_URL, json=payload, timeout=25, verify=False).json()
    if res.get("ok"):
        # Optimistic instant RAM update (avoids waiting 3-5s for a full blocking pull_sheet_to_store after save!)
        if action == "add" and isinstance(aligned_data, dict):
            try:
                cur_df = st.session_state.get(f"mem_df_{tab_name}")
                cols = list(live_headers) if live_headers else (list(cur_df.columns) if isinstance(cur_df, pd.DataFrame) and not cur_df.empty else list(aligned_data.keys()))
                new_row = {c: str(aligned_data.get(c, "")) for c in cols}
                for ek, ev in aligned_data.items():
                    if ek not in new_row:
                        new_row[ek] = str(ev)
                if isinstance(cur_df, pd.DataFrame) and not cur_df.empty:
                    new_df = pd.concat([cur_df, pd.DataFrame([new_row])], ignore_index=True)
                else:
                    new_df = pd.DataFrame([new_row])
                now_ts = time.time()
                st.session_state[f"mem_df_{tab_name}"] = new_df
                st.session_state[f"last_sync_{tab_name}"] = now_ts
                bus = _get_shared_erp_bus()
                with bus["lock"]:
                    bus["tables"][tab_name] = (new_df, list(new_df.columns), now_ts)
            except Exception:
                pass
        log_audit(f"SHEET_{action.upper()}", f"Row {row_number or 'new'}", sheet=tab_name)
        _record_shared_activity(tab_name, action)
        _trigger_async_tab_refresh(tab_name)
        st.session_state["_motivate_event"] = {
            "sheet": tab_name,
            "action": action,
            "ts": time.time(),
        }
    return res


def load_local_df(tab_name: str, auto_pull_if_missing: bool = True) -> pd.DataFrame:
    k = f"mem_df_{tab_name}"
    bus = _get_shared_erp_bus()
    with bus["lock"]:
        shared = bus["tables"].get(tab_name)
    if shared is not None:
        df_sh, hdr_sh, upd_ts = shared
        if float(upd_ts) > float(st.session_state.get(f"last_sync_{tab_name}", 0.0)):
            st.session_state[k] = df_sh
            st.session_state[f"headers_{tab_name}"] = hdr_sh
            st.session_state[f"last_sync_{tab_name}"] = upd_ts
            return df_sh
    if k in st.session_state:
        return st.session_state[k]
    if auto_pull_if_missing:
        try:
            pull_sheet_to_store(tab_name)
            return st.session_state.get(k, pd.DataFrame())
        except Exception:
            return pd.DataFrame()
    return st.session_state.get(k, pd.DataFrame())



# ================= LIVE PRODUCTION COMMAND CENTER (ALL MACHINES, FREE STACK) =================
IST_TZ = timezone(timedelta(hours=5, minutes=30))


def _lp_norm_key(value) -> str:
    """Normalize machine codes & Plan IDs so 'KALT- 55' matches 'KALT-55'."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return re.sub(r"\s+", "", str(value).strip().upper())


def _lp_find_col(df: pd.DataFrame, candidates: list):
    """Case/space/underscore-insensitive column lookup (works with snake_case mem_df_*)."""
    if df is None or df.empty:
        return None
    lookup = {re.sub(r"[\s_]+", "", str(c).strip().lower()): c for c in df.columns}
    for cand in candidates:
        key = re.sub(r"[\s_]+", "", cand.strip().lower())
        if key in lookup:
            return lookup[key]
    return None


def _lp_to_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0.0)


def _lp_parse_sheet_date(series: pd.Series) -> pd.Series:
    """Parse DD/MM/YYYY, YYYY-MM-DD, and Indic month dates using ERP's try_parse_date."""
    return series.map(lambda v: try_parse_date(str(v)) if pd.notna(v) else None)


def _lp_clean_str(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    s = str(val).strip()
    return "" if s.lower() in ("nan", "none", "null") else s


def _lp_format_process(proc_from: str, proc_to: str) -> str:
    f_val = _lp_clean_str(proc_from)
    t_val = _lp_clean_str(proc_to)
    if f_val and t_val:
        if f_val.lower() == t_val.lower():
            return f_val
        return f"{f_val} → {t_val}"
    return f_val or t_val


def _lp_detect_machine_category(code: str, description: str) -> str:
    text = f"{code} {description}".upper()
    if "ASSEMBLY LINE" in text:
        return "Assembly Line"
    if any(k in text for k in ["CNC", "LATHE", "KMTC", "KMTL"]):
        return "CNC & Lathe"
    if any(k in text for k in ["DRILL", "KMDR", "KADR", "KAHD"]):
        return "Drilling"
    if any(k in text for k in ["PRESS", "GRIND", "BALANC", "CUTTING", "KAHP", "KMHP", "KAMP", "KMCG", "KMBG", "KMRB", "KMCM", "KAPP"]):
        return "Press & Grinding"
    if any(k in text for k in ["WINDING", "STATOR", "OVEN", "VACUUM", "COIL", "KACF", "KAPI", "KACS", "KABO", "KAVI", "KACL"]):
        return "Winding & Oven"
    if any(k in text for k in ["TEST", "DYNAMO", "KATP", "KALT", "KATT"]):
        return "Testing Panels"
    return "Utility & Support"


_LP_STATUS_STYLES = {
    "COMPLETED": {
        "bg": "linear-gradient(135deg, #059669 0%, #10b981 55%, #34d399 100%)",
        "badge_bg": "#ecfdf5",
        "badge_fg": "#065f46",
        "label": "COMPLETED",
    },
    "RUNNING": {
        "bg": "linear-gradient(135deg, #1d4ed8 0%, #2563eb 55%, #0ea5e9 100%)",
        "badge_bg": "#eff6ff",
        "badge_fg": "#1e3a8a",
        "label": "RUNNING",
    },
    "PLANNED": {
        "bg": "linear-gradient(135deg, #b45309 0%, #f59e0b 65%, #fbbf24 100%)",
        "badge_bg": "#fffbeb",
        "badge_fg": "#78350f",
        "label": "PLANNED",
    },
    "STANDBY": {
        "bg": "linear-gradient(135deg, #312e81 0%, #4338ca 55%, #0f766e 100%)",
        "badge_bg": "#f1f5f9",
        "badge_fg": "#1e293b",
        "label": "STANDBY",
    },
}

_LP_ASSEMBLY_LINES = [
    ("ASSEMBLYLINEA", "Assembly Line A", "ASSEMBLY LINE A (Final Motor Assembly)"),
    ("ASSEMBLYLINEB", "Assembly Line B", "ASSEMBLY LINE B (Final Motor Assembly)"),
    ("ASSEMBLYLINEC", "Assembly Line C", "ASSEMBLY LINE C (Final Motor Assembly)"),
]


def build_live_machine_dataframe(
    machinery_df: pd.DataFrame,
    plan_df: pd.DataFrame,
    actual_df: pd.DataFrame,
    target_date: date,
    include_assembly_lines: bool = True,
):
    """Join LIST OF MACHINERIES (+ Assembly Line A, B, C) + Production_Plan + Production_Actual (via Plan_ID)."""
    m_code_col = _lp_find_col(machinery_df, ["MACHINE CODE", "machine_code", "Code"])
    m_desc_col = _lp_find_col(machinery_df, ["MACHINE DESCRIPTION", "machine_description", "Machine_Name", "Description"])
    m_make_col = _lp_find_col(machinery_df, ["MAKE", "make", "Brand"])

    machines = []
    seen_keys = set()

    if machinery_df is not None and not machinery_df.empty and m_code_col:
        for _, row in machinery_df.iterrows():
            raw_code = _lp_clean_str(row.get(m_code_col, ""))
            if not raw_code:
                continue
            key = _lp_norm_key(raw_code)
            if not key or key in seen_keys:
                continue
            seen_keys.add(key)
            desc = _lp_clean_str(row.get(m_desc_col, "")) if m_desc_col else raw_code
            make = _lp_clean_str(row.get(m_make_col, "")) if m_make_col else ""
            machines.append(
                {
                    "Key": key,
                    "Machine Code": raw_code,
                    "Description": desc or raw_code,
                    "Make": make or "-",
                    "Category": _lp_detect_machine_category(raw_code, desc),
                }
            )

    if include_assembly_lines:
        for a_key, a_code, a_desc in _LP_ASSEMBLY_LINES:
            if a_key not in seen_keys:
                machines.append(
                    {
                        "Key": a_key,
                        "Machine Code": a_code,
                        "Description": a_desc,
                        "Make": "IN-HOUSE",
                        "Category": "Assembly Line",
                    }
                )
                seen_keys.add(a_key)

    master_df = pd.DataFrame(machines, columns=["Key", "Machine Code", "Description", "Make", "Category"])

    p_id_col = _lp_find_col(plan_df, ["Plan_ID", "plan_id", "Plan ID"])
    p_date_col = _lp_find_col(plan_df, ["Date", "date", "Plan_Date"])
    p_mach_col = _lp_find_col(plan_df, ["Machine_Name", "machine_name", "Machine", "Machine_Code"])
    p_qty_col = _lp_find_col(plan_df, ["Plan_Qty", "plan_qty", "Planned_Qty", "Qty"])
    p_wo_col = _lp_find_col(plan_df, ["Work_Order_No", "work_order_no", "WO_No", "Work Order"])
    p_part_name_col = _lp_find_col(plan_df, ["Part_Name", "part_name", "Item_Name", "item_name", "Part"])
    p_part_no_col = _lp_find_col(plan_df, ["Part_Number", "part_number", "Item_Code", "item_code"])
    p_proc_from_col = _lp_find_col(plan_df, ["Process_Name_From", "process_name_from", "From_Process", "Process_From"])
    p_proc_to_col = _lp_find_col(plan_df, ["Process_Name_TO", "process_name_to", "Process_Name_To", "To_Process", "Process_To", "Process"])
    p_emp_col = _lp_find_col(plan_df, ["Planned_Employee", "planned_employee", "Operator", "Employee"])
    p_sup_col = _lp_find_col(plan_df, ["Planned_Supervisor", "planned_supervisor", "Supervisor"])

    if plan_df is not None and not plan_df.empty and p_mach_col:
        p = plan_df.copy()
        p["_plan_key"] = p[p_id_col].map(_lp_norm_key) if p_id_col else ""
        def _resolve_mkey(raw_val):
            full_k = _lp_norm_key(raw_val)
            if not full_k:
                return ""
            if full_k in seen_keys:
                return full_k
            raw_s = _lp_clean_str(raw_val)
            if " - " in raw_s:
                prefix_k = _lp_norm_key(raw_s.split(" - ", 1)[0])
                if prefix_k in seen_keys:
                    return prefix_k
            for sk in sorted(seen_keys, key=len, reverse=True):
                if sk and full_k.startswith(sk):
                    return sk
            return full_k

        p["_mach_key"] = p[p_mach_col].map(_resolve_mkey)
        p["_plan_date"] = _lp_parse_sheet_date(p[p_date_col]) if p_date_col else None
        p["_plan_qty"] = _lp_to_num(p[p_qty_col]) if p_qty_col else 0.0
        p["_wo"] = p[p_wo_col].map(_lp_clean_str) if p_wo_col else ""
        part_names = p[p_part_name_col].map(_lp_clean_str) if p_part_name_col else pd.Series([""] * len(p), index=p.index)
        part_nos = p[p_part_no_col].map(_lp_clean_str) if p_part_no_col else pd.Series([""] * len(p), index=p.index)
        p["_part_no"] = part_nos
        p["_item_name"] = [nm if nm else no for nm, no in zip(part_names, part_nos)]
        proc_from_s = p[p_proc_from_col].map(_lp_clean_str) if p_proc_from_col else pd.Series([""] * len(p), index=p.index)
        proc_to_s = p[p_proc_to_col].map(_lp_clean_str) if p_proc_to_col else pd.Series([""] * len(p), index=p.index)
        p["_process"] = [_lp_format_process(f, t) for f, t in zip(proc_from_s, proc_to_s)]
        p["_emp"] = p[p_emp_col].map(_lp_clean_str) if p_emp_col else ""
        p["_sup"] = p[p_sup_col].map(_lp_clean_str) if p_sup_col else ""
        p_today = p[p["_plan_date"] == target_date].copy() if p_date_col else p.copy()
    else:
        p_today = pd.DataFrame(
            columns=[
                "_plan_key", "_mach_key", "_plan_date", "_plan_qty", "_wo",
                "_part_no", "_item_name", "_process", "_emp", "_sup",
            ]
        )

    a_pid_col = _lp_find_col(actual_df, ["Plan_ID", "plan_id", "Plan ID"])
    a_date_col = _lp_find_col(actual_df, ["Date", "date", "Actual_Date"])
    a_act_col = _lp_find_col(actual_df, ["Actual_Qty", "actual_qty", "Actual Qty"])
    a_rej_col = _lp_find_col(actual_df, ["Rejection_Qty", "rejection_qty", "Reject_Qty"])
    a_rew_col = _lp_find_col(actual_df, ["Rework_Qty", "rework_qty", "Rework Qty"])
    a_shr_col = _lp_find_col(actual_df, ["Shortage_Qty", "shortage_qty", "Shortage Qty"])
    a_rsn_col = _lp_find_col(actual_df, ["Gap_Reason", "gap_reason", "Reason"])
    a_usr_col = _lp_find_col(actual_df, ["Logged_By", "logged_by", "Updated_By"])
    a_time_col = _lp_find_col(actual_df, ["Entry_Time", "entry_time", "Update_Time", "Last_Updated", "Timestamp", "Time"])

    if actual_df is not None and not actual_df.empty and a_pid_col:
        a = actual_df.copy()
        a["_plan_key"] = a[a_pid_col].map(_lp_norm_key)
        a["_actual_date"] = _lp_parse_sheet_date(a[a_date_col]) if a_date_col else None
        a["_actual_qty"] = _lp_to_num(a[a_act_col]) if a_act_col else 0.0
        a["_reject_qty"] = _lp_to_num(a[a_rej_col]) if a_rej_col else 0.0
        a["_rework_qty"] = _lp_to_num(a[a_rew_col]) if a_rew_col else 0.0
        a["_shortage_qty"] = _lp_to_num(a[a_shr_col]) if a_shr_col else 0.0
        a["_reason"] = a[a_rsn_col].map(_lp_clean_str) if a_rsn_col else ""
        a["_logged_by"] = a[a_usr_col].map(_lp_clean_str) if a_usr_col else ""
        a["_entry_time"] = a[a_time_col].map(_lp_clean_str) if a_time_col else ""

        def _last_nonempty(s):
            vals = [x for x in s if x]
            return vals[-1] if vals else ""

        def _last_qty(s):
            vals = list(s)
            return float(vals[-1]) if vals else 0.0

        a_grouped = (
            a.groupby("_plan_key", as_index=False)
            .agg(
                Actual_Qty=("_actual_qty", "sum"),
                Rejection_Qty=("_reject_qty", "sum"),
                Rework_Qty=("_rework_qty", "sum"),
                Shortage_Qty=("_shortage_qty", "sum"),
                Gap_Reason=("_reason", lambda s: " | ".join(sorted({x for x in s if x}))),
                Logged_By=("_logged_by", lambda s: ", ".join(sorted({x for x in s if x}))),
                Last_Update=("_entry_time", _last_nonempty),
                Last_Qty=("_actual_qty", _last_qty),
                Entry_Count=("_actual_qty", "count"),
            )
        )
    else:
        a_grouped = pd.DataFrame(
            columns=["_plan_key", "Actual_Qty", "Rejection_Qty", "Rework_Qty", "Shortage_Qty", "Gap_Reason", "Logged_By", "Last_Update", "Last_Qty", "Entry_Count"]
        )

    if not p_today.empty:
        detail_df = p_today.merge(a_grouped, on="_plan_key", how="left")
        for col in ["Actual_Qty", "Rejection_Qty", "Rework_Qty", "Shortage_Qty", "Last_Qty", "Entry_Count"]:
            detail_df[col] = detail_df[col].fillna(0.0)
        for col in ["Gap_Reason", "Logged_By", "Last_Update"]:
            detail_df[col] = detail_df[col].fillna("")
        detail_df["Balance_Qty"] = (detail_df["_plan_qty"] - detail_df["Actual_Qty"]).clip(lower=0.0)
        detail_df["Achievement %"] = detail_df.apply(
            lambda r: round((r["Actual_Qty"] / r["_plan_qty"] * 100.0), 1) if r["_plan_qty"] > 0 else 0.0,
            axis=1,
        )
    else:
        detail_df = pd.DataFrame(
            columns=[
                "_plan_key", "_mach_key", "_plan_qty", "_wo", "_part_no", "_item_name", "_process",
                "_emp", "_sup", "Actual_Qty", "Rejection_Qty", "Rework_Qty", "Shortage_Qty",
                "Gap_Reason", "Logged_By", "Last_Update", "Last_Qty", "Entry_Count", "Balance_Qty", "Achievement %",
            ]
        )

    if not detail_df.empty:
        agg_df = (
            detail_df.groupby("_mach_key", as_index=False)
            .agg(
                Plan_Qty=("_plan_qty", "sum"),
                Actual_Qty=("Actual_Qty", "sum"),
                Rejection_Qty=("Rejection_Qty", "sum"),
                Rework_Qty=("Rework_Qty", "sum"),
                Shortage_Qty=("Shortage_Qty", "sum"),
                Work_Orders=("_wo", lambda s: ", ".join(sorted({x for x in s if x}))),
                Parts=("_item_name", lambda s: ", ".join(sorted({x for x in s if x}))),
                Processes=("_process", lambda s: ", ".join(sorted({x for x in s if x}))),
                Operators=("_emp", lambda s: ", ".join(sorted({x for x in s if x}))),
                Supervisors=("_sup", lambda s: ", ".join(sorted({x for x in s if x}))),
                Last_Update=("Last_Update", lambda s: ([x for x in s if x][-1] if [x for x in s if x] else "")),
                Last_Qty=("Last_Qty", "sum"),
                Entry_Count=("Entry_Count", "sum"),
            )
            .rename(columns={"_mach_key": "Key"})
        )
    else:
        agg_df = pd.DataFrame(
            columns=[
                "Key", "Plan_Qty", "Actual_Qty", "Rejection_Qty", "Rework_Qty",
                "Shortage_Qty", "Work_Orders", "Parts", "Processes", "Operators", "Supervisors",
                "Last_Update", "Last_Qty", "Entry_Count",
            ]
        )

    summary_df = master_df.merge(agg_df, on="Key", how="left")
    for col in ["Plan_Qty", "Actual_Qty", "Rejection_Qty", "Rework_Qty", "Shortage_Qty", "Last_Qty", "Entry_Count"]:
        summary_df[col] = summary_df[col].fillna(0.0)
    for col in ["Work_Orders", "Parts", "Processes", "Operators", "Supervisors"]:
        summary_df[col] = summary_df[col].fillna("-").replace("", "-")
    summary_df["Last_Update"] = summary_df["Last_Update"].fillna("")

    summary_df["Balance_Qty"] = (summary_df["Plan_Qty"] - summary_df["Actual_Qty"]).clip(lower=0.0)
    summary_df["Achievement %"] = summary_df.apply(
        lambda r: round((r["Actual_Qty"] / r["Plan_Qty"] * 100.0), 1) if r["Plan_Qty"] > 0 else 0.0,
        axis=1,
    )

    def _calc_status(r):
        if r["Plan_Qty"] <= 0 and r["Actual_Qty"] <= 0:
            return "STANDBY"
        if r["Plan_Qty"] > 0 and r["Actual_Qty"] >= r["Plan_Qty"]:
            return "COMPLETED"
        if r["Actual_Qty"] > 0:
            return "RUNNING"
        return "PLANNED"

    summary_df["Status"] = summary_df.apply(_calc_status, axis=1)
    order_map = {"RUNNING": 0, "PLANNED": 1, "COMPLETED": 2, "STANDBY": 3}
    summary_df["_sort"] = summary_df["Status"].map(order_map).fillna(9)
    summary_df = summary_df.sort_values(["_sort", "Machine Code"]).drop(columns=["_sort"]).reset_index(drop=True)

    if not detail_df.empty:
        detail_display = detail_df.rename(
            columns={
                "_plan_key": "Plan ID",
                "_mach_key": "Machine Code",
                "_wo": "Work Order",
                "_part_no": "Part Number",
                "_item_name": "Item Name",
                "_process": "Process",
                "_emp": "Operator",
                "_sup": "Supervisor",
                "_plan_qty": "Plan Qty",
                "Actual_Qty": "Actual Qty",
                "Balance_Qty": "Balance Qty",
                "Rejection_Qty": "Reject Qty",
                "Rework_Qty": "Rework Qty",
                "Shortage_Qty": "Shortage Qty",
                "Gap_Reason": "Gap Reason",
                "Logged_By": "Logged By",
            }
        )[
            [
                "Plan ID", "Machine Code", "Work Order", "Part Number", "Item Name",
                "Process", "Operator", "Plan Qty", "Actual Qty", "Balance Qty",
                "Reject Qty", "Rework Qty", "Achievement %", "Last_Update", "Last_Qty", "Gap Reason", "Logged By",
            ]
        ].reset_index(drop=True)
    else:
        detail_display = pd.DataFrame()

    return summary_df, detail_display


def _inject_live_prod_css() -> None:
    st.markdown(
        """
        <style>
        .lp-hero {
            background: linear-gradient(120deg, #0f172a 0%, #1d4ed8 48%, #0d9488 100%);
            color: #ffffff;
            padding: 18px 24px;
            border-radius: 16px;
            margin-bottom: 14px;
            box-shadow: 0 10px 24px rgba(15, 23, 42, 0.18);
        }
        .lp-hero h2 { margin: 0; font-size: 1.4rem; font-weight: 800; letter-spacing: 0.3px; color: #ffffff; }
        .lp-hero p  { margin: 4px 0 0 0; font-size: 0.86rem; opacity: 0.92; color: #e2e8f0; }

        .lp-kpi-card {
            border-radius: 14px;
            padding: 14px 16px;
            color: #ffffff;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.12);
            margin-bottom: 10px;
        }
        .lp-kpi-label { font-size: 0.72rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.7px; opacity: 0.92; }
        .lp-kpi-value { font-size: 1.5rem; font-weight: 800; line-height: 1.2; margin: 4px 0; }
        .lp-kpi-sub   { font-size: 0.75rem; opacity: 0.92; }

        .lp-m-card {
            border-radius: 16px;
            padding: 14px 16px;
            color: #ffffff;
            margin-bottom: 14px;
            box-shadow: 0 8px 20px rgba(15, 23, 42, 0.14);
            min-height: 222px;
        }
        .lp-m-top {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 8px;
        }
        .lp-m-code { font-size: 1.02rem; font-weight: 800; margin: 0; color: #ffffff; }
        .lp-m-desc { font-size: 0.73rem; opacity: 0.92; margin: 2px 0 6px 0; min-height: 24px; color: #f8fafc; }
        .lp-m-badge {
            padding: 3px 9px;
            border-radius: 999px;
            font-size: 0.66rem;
            font-weight: 800;
            letter-spacing: 0.5px;
            white-space: nowrap;
        }
        .lp-m-meta {
            background: rgba(255, 255, 255, 0.12);
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 9px;
            padding: 5px 8px;
            margin: 4px 0 8px 0;
            font-size: 0.70rem;
            line-height: 1.35;
        }
        .lp-m-meta div {
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .lp-m-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 6px;
            margin: 6px 0 9px 0;
        }
        .lp-m-cell {
            background: rgba(255, 255, 255, 0.16);
            border: 1px solid rgba(255, 255, 255, 0.24);
            border-radius: 10px;
            padding: 6px 4px;
            text-align: center;
        }
        .lp-m-cell-lbl { font-size: 0.61rem; font-weight: 700; opacity: 0.9; text-transform: uppercase; }
        .lp-m-cell-val { font-size: 0.93rem; font-weight: 800; margin-top: 2px; }
        .lp-m-bar-wrap {
            background: rgba(255, 255, 255, 0.24);
            border-radius: 999px;
            height: 7px;
            overflow: hidden;
            margin-bottom: 7px;
        }
        .lp-m-bar-fill {
            background: #ffffff;
            height: 100%;
            border-radius: 999px;
        }
        .lp-m-foot {
            display: flex;
            justify-content: space-between;
            font-size: 0.71rem;
            opacity: 0.95;
            gap: 8px;
        }
        /* Mobile-friendly responsive polish */
        @media (max-width: 768px) {
            .lp-hero { padding: 14px 16px; border-radius: 12px; }
            .lp-hero h2 { font-size: 1.15rem; }
            .lp-hero p { font-size: 0.78rem; }
            .lp-kpi-card { padding: 12px 14px; margin-bottom: 8px; }
            .lp-kpi-value { font-size: 1.25rem; }
            .lp-m-card { min-height: auto; padding: 12px 14px; }
            .lp-m-grid { grid-template-columns: repeat(2, 1fr); gap: 6px; }
            .stButton > button, .stDownloadButton > button {
                min-height: 44px;
                font-weight: 700;
                border-radius: 10px;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_live_production_page(
    machinery_df: pd.DataFrame,
    plan_df: pd.DataFrame,
    actual_df: pd.DataFrame,
) -> None:
    _inject_live_prod_css()
    today_ist = datetime.now(IST_TZ).date()
    tv_mode = st.toggle("📺 Shopfloor TV Kiosk Mode (Auto-Refresh every 60s)", value=bool(st.session_state.get("lp_tv_kiosk_mode", False)), key="lp_tv_kiosk_mode")
    if tv_mode:
        st.markdown(
            """
            <style>
            .freedom-menubar, .erp-banner, [data-testid="stToolbar"] { display: none !important; }
            .block-container { padding-top: 0.4rem !important; max-width: 100% !important; }
            </style>
            <script>
            setTimeout(function() { window.location.reload(); }, 60000);
            </script>
            <div style="background:linear-gradient(90deg,#059669,#0284c7);color:#fff;padding:6px 14px;border-radius:9px;font-weight:800;font-size:0.80rem;margin-bottom:8px;text-align:center;">
            📺 LIVE TV WALLBOARD MODE ACTIVE &bull; Auto-Refreshing Every 60 Seconds
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        f"""
        <div class="lp-hero">
            <h2>Live Production Command Center — All Machines</h2>
            <p>LIST OF MACHINERIES + Assembly Line A, B, C • Live Plan vs Actual (joined by Plan_ID) • {today_ist.strftime('%d %b %Y')} (IST)</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_date, c_cat, c_status, c_search = st.columns([1.2, 1.3, 1.2, 1.6])
    with c_date:
        target_date = st.date_input("Production Date", value=today_ist, key="lp_date")
    with c_cat:
        categories = [
            "All Categories",
            "CNC & Lathe",
            "Drilling",
            "Press & Grinding",
            "Winding & Oven",
            "Testing Panels",
            "Assembly Line",
            "Utility & Support",
        ]
        sel_cat = st.selectbox("Department / Category", categories, key="lp_cat")
    with c_status:
        sel_status = st.selectbox(
            "Status Filter",
            ["All Status", "RUNNING", "PLANNED", "COMPLETED", "STANDBY"],
            key="lp_status",
        )
    with c_search:
        search_txt = st.text_input(
            "Search Machine / Item / Process / WO",
            placeholder="e.g. KMTC-01, Assembly Line A, Winding...",
            key="lp_search",
        )

    summary_df, detail_df = build_live_machine_dataframe(
        machinery_df=machinery_df,
        plan_df=plan_df,
        actual_df=actual_df,
        target_date=target_date,
        include_assembly_lines=True,
    )

    all_codes = summary_df["Machine Code"].tolist()
    assembly_codes = [c for c in ["Assembly Line A", "Assembly Line B", "Assembly Line C"] if c in all_codes]

    if "lp_selected_machines" not in st.session_state:
        st.session_state["lp_selected_machines"] = all_codes
    else:
        # Cleanly migrate old session state that still referenced "Assembly Line 3"
        prev_sel = st.session_state["lp_selected_machines"]
        if "Assembly Line 3" in prev_sel:
            migrated = [c for c in prev_sel if c != "Assembly Line 3" and c in all_codes]
            for ac in assembly_codes:
                if ac not in migrated:
                    migrated.append(ac)
            st.session_state["lp_selected_machines"] = migrated or all_codes

    b1, b2, b3, b4 = st.columns([1, 1.2, 1.2, 1.1])
    if b1.button("Show All Machines", use_container_width=True, key="lp_btn_all"):
        st.session_state["lp_selected_machines"] = all_codes
        st.session_state["lp_multiselect"] = all_codes
        st.rerun()
    if b2.button("Active Today Only", use_container_width=True, key="lp_btn_active"):
        active_codes = summary_df[summary_df["Status"] != "STANDBY"]["Machine Code"].tolist()
        chosen = active_codes or all_codes
        st.session_state["lp_selected_machines"] = chosen
        st.session_state["lp_multiselect"] = chosen
        st.rerun()
    if b3.button("Assembly Lines A / B / C", use_container_width=True, key="lp_btn_asm_abc"):
        chosen = assembly_codes or all_codes
        st.session_state["lp_selected_machines"] = chosen
        st.session_state["lp_multiselect"] = chosen
        st.rerun()
    if b4.button("Clear Selection", use_container_width=True, key="lp_btn_clear"):
        st.session_state["lp_selected_machines"] = []
        st.session_state["lp_multiselect"] = []
        st.rerun()

    # Hidden by default inside an expander so the 60+ red tags don't clutter the dashboard
    sel_count = len([c for c in st.session_state.get("lp_selected_machines", all_codes) if c in all_codes])
    with st.expander(f"Choose Specific Machines / Lines ({sel_count} / {len(all_codes)} selected) — Click to Show / Hide", expanded=False):
        valid_default = [c for c in st.session_state.get("lp_selected_machines", all_codes) if c in all_codes]
        selected_codes = st.multiselect(
            "Select Machines / Lines (All List of Machineries + Assembly Line A, B, C included by default)",
            options=all_codes,
            default=valid_default,
            key="lp_multiselect",
        )
        st.session_state["lp_selected_machines"] = selected_codes

    selected_codes = [c for c in st.session_state.get("lp_selected_machines", all_codes) if c in all_codes]

    view_df = summary_df.copy()
    if selected_codes:
        view_df = view_df[view_df["Machine Code"].isin(selected_codes)]
    else:
        view_df = view_df.iloc[0:0]

    if sel_cat != "All Categories":
        view_df = view_df[view_df["Category"] == sel_cat]
    if sel_status != "All Status":
        view_df = view_df[view_df["Status"] == sel_status]
    if search_txt.strip():
        q = search_txt.strip().lower()
        mask = (
            view_df["Machine Code"].str.lower().str.contains(q, na=False)
            | view_df["Description"].str.lower().str.contains(q, na=False)
            | view_df["Parts"].str.lower().str.contains(q, na=False)
            | view_df["Processes"].str.lower().str.contains(q, na=False)
            | view_df["Work_Orders"].str.lower().str.contains(q, na=False)
        )
        view_df = view_df[mask]

    total_shown = len(view_df)
    running_cnt = int((view_df["Status"] == "RUNNING").sum())
    completed_cnt = int((view_df["Status"] == "COMPLETED").sum())
    total_plan = float(view_df["Plan_Qty"].sum())
    total_actual = float(view_df["Actual_Qty"].sum())
    total_balance = float(view_df["Balance_Qty"].sum())
    total_reject = float(view_df["Rejection_Qty"].sum())
    overall_ach = (total_actual / total_plan * 100.0) if total_plan > 0 else 0.0

    k1, k2, k3, k4, k5 = st.columns(5)
    kpis = [
        (k1, "linear-gradient(135deg,#0284c7,#2563eb)", "MACHINES SHOWN", f"{total_shown} / {len(summary_df)}", f"Active: {running_cnt + completed_cnt}"),
        (k2, "linear-gradient(135deg,#d97706,#f59e0b)", "TODAY PLAN QTY", f"{total_plan:,.0f}", f"Date: {target_date.strftime('%d/%m/%Y')}"),
        (k3, "linear-gradient(135deg,#059669,#10b981)", "TODAY ACTUAL QTY", f"{total_actual:,.0f}", f"Completed: {completed_cnt}"),
        (k4, "linear-gradient(135deg,#e11d48,#f43f5e)", "BALANCE / REJECT", f"{total_balance:,.0f} / {total_reject:,.0f}", "Pending / Scrap"),
        (k5, "linear-gradient(135deg,#7c3aed,#a855f7)", "ACHIEVEMENT", f"{overall_ach:.1f}%", f"Running: {running_cnt}"),
    ]
    for col, bg, label, val, sub in kpis:
        col.markdown(
            f"""
            <div class="lp-kpi-card" style="background:{bg};">
                <div class="lp-kpi-label">{label}</div>
                <div class="lp-kpi-value">{val}</div>
                <div class="lp-kpi-sub">{sub}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    tab_cards, tab_chart, tab_table, tab_detail = st.tabs(
        ["Live Machine Boxes", "Plan vs Actual Chart", "Summary & Export", "Today's Plan Entries"]
    )

    with tab_cards:
        if view_df.empty:
            st.info("No machines match the current filter. Click **Show All Machines** above.")
        else:
            cards_per_row = 4
            chunks = [view_df.iloc[i : i + cards_per_row] for i in range(0, len(view_df), cards_per_row)]
            for chunk in chunks:
                cols = st.columns(cards_per_row)
                for col, (_, r) in zip(cols, chunk.iterrows()):
                    style = _LP_STATUS_STYLES.get(r["Status"], _LP_STATUS_STYLES["STANDBY"])
                    pct_bar = min(max(float(r["Achievement %"]), 0.0), 100.0)
                    item_txt = html.escape(str(r["Parts"]))
                    proc_txt = html.escape(str(r["Processes"]))
                    op_txt = html.escape(str(r["Operators"])[:18])
                    col.markdown(
                        f"""
                        <div class="lp-m-card" style="background:{style['bg']};">
                            <div class="lp-m-top">
                                <div>
                                    <div class="lp-m-code">{html.escape(str(r['Machine Code']))}</div>
                                    <div class="lp-m-desc">{html.escape(str(r['Description'])[:46])}</div>
                                </div>
                                <span class="lp-m-badge" style="background:{style['badge_bg']};color:{style['badge_fg']};">
                                    {style['label']}
                                </span>
                            </div>
                            <div class="lp-m-meta">
                                <div title="{item_txt}"><strong>Item:</strong> {item_txt}</div>
                                <div title="{proc_txt}"><strong>Process:</strong> {proc_txt}</div>
                            </div>
                            <div class="lp-m-grid">
                                <div class="lp-m-cell"><div class="lp-m-cell-lbl">Plan</div><div class="lp-m-cell-val">{r['Plan_Qty']:,.0f}</div></div>
                                <div class="lp-m-cell"><div class="lp-m-cell-lbl">Actual</div><div class="lp-m-cell-val">{r['Actual_Qty']:,.0f}</div></div>
                                <div class="lp-m-cell"><div class="lp-m-cell-lbl">Bal</div><div class="lp-m-cell-val">{r['Balance_Qty']:,.0f}</div></div>
                                <div class="lp-m-cell"><div class="lp-m-cell-lbl">Rej</div><div class="lp-m-cell-val">{r['Rejection_Qty']:,.0f}</div></div>
                            </div>
                            <div style="font-size:0.72rem;background:rgba(15,23,42,0.22);padding:4px 8px;border-radius:8px;margin-bottom:6px;display:flex;justify-content:space-between;align-items:center;">
                                <span>🕒 {('Last: <strong>' + html.escape(str(r['Last_Update'])) + '</strong>') if str(r.get('Last_Update', '')).strip() else ('No hourly time yet' if int(r.get('Entry_Count', 0)) == 0 else f"<strong>{int(r.get('Entry_Count', 0))}</strong> update(s) logged")}</span>
                                <span>{f"<strong>+{float(r.get('Last_Qty', 0)):,.0f}</strong> Nos" if float(r.get('Last_Qty', 0)) > 0 else ""}</span>
                            </div>
                            <div class="lp-m-bar-wrap"><div class="lp-m-bar-fill" style="width:{pct_bar:.1f}%;"></div></div>
                            <div class="lp-m-foot">
                                <span>{html.escape(str(r['Work_Orders'])[:20])}</span>
                                <span><strong>{r['Achievement %']:.1f}%</strong> • {op_txt}</span>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    with tab_chart:
        chart_df = view_df[(view_df["Plan_Qty"] > 0) | (view_df["Actual_Qty"] > 0)][
            ["Machine Code", "Plan_Qty", "Actual_Qty", "Rejection_Qty"]
        ].copy()
        if chart_df.empty:
            st.warning(f"No Plan or Actual entries found for {target_date.strftime('%d %b %Y')}. Try switching the Production Date above.")
        else:
            st.bar_chart(chart_df.set_index("Machine Code"), height=360)

    with tab_table:
        export_cols = [
            "Machine Code", "Description", "Category", "Status",
            "Parts", "Processes", "Plan_Qty", "Actual_Qty", "Balance_Qty",
            "Rejection_Qty", "Rework_Qty", "Achievement %", "Last_Update", "Last_Qty", "Work_Orders", "Operators",
        ]
        export_df = view_df[export_cols].rename(
            columns={"Parts": "Item Name", "Processes": "Process"}
        ).copy()
        st.dataframe(export_df, use_container_width=True, hide_index=True)
        d1, d2 = st.columns([1, 1])
        csv_bytes = export_df.to_csv(index=False).encode("utf-8")
        d1.download_button(
            "Download Live Production CSV",
            data=csv_bytes,
            file_name=f"kalpana_live_production_{target_date.isoformat()}.csv",
            mime="text/csv",
            key="lp_dl_csv",
        )
        if not export_df.empty and "dataframe_to_xlsx_bytes" in globals():
            try:
                xlsx_res = dataframe_to_xlsx_bytes(export_df, "Live_Production")
                if isinstance(xlsx_res, tuple) and len(xlsx_res) == 3:
                    xlsx_bytes, xlsx_ext, xlsx_mime = xlsx_res
                else:
                    xlsx_bytes = xlsx_res
                    xlsx_ext = "xlsx"
                    xlsx_mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                d2.download_button(
                    "Download Live Production Excel",
                    data=xlsx_bytes,
                    file_name=f"kalpana_live_production_{target_date.isoformat()}.{xlsx_ext}",
                    mime=xlsx_mime,
                    key="lp_dl_xlsx",
                )
            except Exception as _xlsx_err:
                d2.caption(f"Excel export unavailable: {_xlsx_err}")

    with tab_detail:
        if detail_df.empty:
            st.info(f"No individual Production_Plan rows found for {target_date.strftime('%d %b %Y')}.")
        else:
            st.dataframe(detail_df, use_container_width=True, hide_index=True)

# ================= BOM BUILDER & MULTI-LEVEL TREE EXPLORER =================
def _build_items_master_map() -> dict:
    df_items = load_local_df("Items_Master", auto_pull_if_missing=True)
    out = {}
    if df_items.empty:
        return out
    code_c = _find_col(df_items, ["item_part_number", "part_number", "item_code", "code"])
    name_c = _find_col(df_items, ["item_name", "part_name", "description", "name"])
    uom_c = _find_col(df_items, ["uom", "unit"])
    if not code_c:
        return out
    for _, r in df_items.iterrows():
        code = normalize_text_display(r.get(code_c, ""))
        if not code:
            continue
        out[normalize_text_key(code)] = {
            "code": code,
            "name": normalize_text_display(r.get(name_c, "")) if name_c else code,
            "uom": normalize_text_display(r.get(uom_c, "Nos")) if uom_c else "Nos",
        }
    return out


def _generate_next_bom_id() -> str:
    df_hdr = load_local_df("BOM_Header", auto_pull_if_missing=True)
    max_num = 0
    if not df_hdr.empty:
        b_col = _find_col(df_hdr, ["bom_id", "bomid", "id"])
        if b_col:
            for v in df_hdr[b_col].tolist():
                m = re.search(r"BOM[-_]?(\d+)", str(v or ""), flags=re.IGNORECASE)
                if m:
                    max_num = max(max_num, int(m.group(1)))
    return f"BOM-{max_num + 1:04d}"


def _load_bom_indexes() -> tuple:
    df_hdr = load_local_df("BOM_Header", auto_pull_if_missing=True)
    df_det = load_local_df("BOM_Details", auto_pull_if_missing=True)

    hdr_by_bom = {}
    boms_by_parent = {}
    if not df_hdr.empty:
        b_c = _find_col(df_hdr, ["bom_id", "bomid"])
        p_c = _find_col(df_hdr, ["parent_item_code", "parent_code", "item_code"])
        r_c = _find_col(df_hdr, ["revision_no", "rev_no", "revision"])
        d_c = _find_col(df_hdr, ["revision_details", "details", "remarks"])
        u_c = _find_col(df_hdr, ["updated_date", "date"])
        by_c = _find_col(df_hdr, ["updated_by", "user"])
        for _, r in df_hdr.iterrows():
            bid = normalize_text_display(r.get(b_c, "")) if b_c else ""
            parent = normalize_text_display(r.get(p_c, "")) if p_c else ""
            if not bid:
                continue
            rec = {
                "bom_id": bid,
                "parent_code": parent,
                "rev_no": normalize_text_display(r.get(r_c, "REV-01")) if r_c else "REV-01",
                "rev_details": normalize_text_display(r.get(d_c, "")) if d_c else "",
                "updated_date": normalize_text_display(r.get(u_c, "")) if u_c else "",
                "updated_by": normalize_text_display(r.get(by_c, "")) if by_c else "",
            }
            hdr_by_bom[normalize_text_key(bid)] = rec
            if parent:
                boms_by_parent.setdefault(normalize_text_key(parent), []).append(rec)

    details_by_bom = {}
    if not df_det.empty:
        b_c = _find_col(df_det, ["bom_id", "bomid"])
        ch_c = _find_col(df_det, ["child_item_code", "child_code", "item_code"])
        rq_c = _find_col(df_det, ["req_qty", "qty"])
        ru_c = _find_col(df_det, ["req_uom", "uom"])
        sq_c = _find_col(df_det, ["scrap_qty"])
        rp_c = _find_col(df_det, ["rp_qty"])
        for _, r in df_det.iterrows():
            bid = normalize_text_display(r.get(b_c, "")) if b_c else ""
            child = normalize_text_display(r.get(ch_c, "")) if ch_c else ""
            if not bid or not child:
                continue
            details_by_bom.setdefault(normalize_text_key(bid), []).append({
                "child_code": child,
                "req_qty": normalize_text_display(r.get(rq_c, "0")) or "0",
                "req_uom": normalize_text_display(r.get(ru_c, "Nos")) or "Nos",
                "scrap_qty": normalize_text_display(r.get(sq_c, "0")) or "0",
                "rp_qty": normalize_text_display(r.get(rp_c, "0")) or "0",
            })

    return df_hdr, df_det, hdr_by_bom, boms_by_parent, details_by_bom
def _build_process_map(process_df) -> dict:
    """Builds a dict mapping normalized Part Number -> sorted list of processes & formatted flow string."""
    proc_map = {}
    if process_df is None or process_df.empty:
        return proc_map

    # Column names matching your Process_Master sheet
    col_part = "Part Number"
    col_seq = "Sequence NO"
    col_name = "Process Name"
    col_time = "Cycle Time Sec"

    temp = {}
    for _, r in process_df.iterrows():
        p_raw = str(r.get(col_part, "")).strip()
        if not p_raw:
            continue
        p_key = normalize_text_key(p_raw)
        try:
            seq_val = float(r.get(col_seq, 0) or 0)
        except Exception:
            seq_val = 0.0
        proc_name = str(r.get(col_name, "")).strip()
        try:
            cyc_val = float(r.get(col_time, 0) or 0)
        except Exception:
            cyc_val = 0.0

        temp.setdefault(p_key, []).append({
            "seq": int(seq_val) if seq_val.is_integer() else seq_val,
            "name": proc_name,
            "cycle_sec": cyc_val,
        })

    for p_key, steps in temp.items():
        steps_sorted = sorted(steps, key=lambda x: x["seq"])
        flow_str = " → ".join(
            f"{s['seq']}. {s['name']} ({int(s['cycle_sec'])}s)" if s["cycle_sec"] > 0 else f"{s['seq']}. {s['name']}"
            for s in steps_sorted
        )
        total_sec = sum(s["cycle_sec"] for s in steps_sorted)
        proc_map[p_key] = {
            "steps": steps_sorted,
            "flow": flow_str,
            "total_sec": int(total_sec) if total_sec.is_integer() else round(total_sec, 1),
        }
    return proc_map


def _flatten_bom_tree(
    part_code: str,
    boms_by_parent: dict,
    details_by_bom: dict,
    items_map: dict,
    process_map: dict = None,
    depth: int = 0,
    visited: set = None,
    bom_ref: str = "",
    qty_label: str = "1",
    uom_label: str = "Nos",
    scrap_label: str = "0",
    rp_label: str = "0",
) -> list:
    if visited is None:
        visited = set()
    if process_map is None:
        process_map = {}

    p_key = normalize_text_key(part_code)
    meta = items_map.get(p_key, {})
    part_name = meta.get("name") or part_code
    linked_boms = boms_by_parent.get(p_key, [])
    has_sub_bom = len(linked_boms) > 0

    proc_info = process_map.get(p_key, {})
    process_flow = proc_info.get("flow", "-")
    total_cycle = proc_info.get("total_sec", 0)

    node_type = "MAIN" if depth == 0 else ("SUB_PARENT" if has_sub_bom else "CHILD")
    row = {
        "depth": depth,
        "node_type": node_type,
        "bom_id": bom_ref or (linked_boms[0]["bom_id"] if linked_boms else "-"),
        "part_code": part_code,
        "part_name": part_name,
        "req_qty": qty_label,
        "req_uom": uom_label or meta.get("uom", "Nos"),
        "scrap_qty": scrap_label,
        "rp_qty": rp_label,
        "process_flow": process_flow,
        "total_cycle_sec": total_cycle,
        "rev_no": linked_boms[0]["rev_no"] if linked_boms else "",
        "cycle": p_key in visited,
    }
    rows = [row]

    if p_key in visited or depth >= 8:
        return rows

    next_visited = set(visited) | {p_key}
    direct_children = []
    sub_assemblies = []

    for b_rec in linked_boms:
        bid_key = normalize_text_key(b_rec["bom_id"])
        for ch in details_by_bom.get(bid_key, []):
            ch_key = normalize_text_key(ch["child_code"])
            if len(boms_by_parent.get(ch_key, [])) > 0:
                sub_assemblies.append((b_rec["bom_id"], ch))
            else:
                direct_children.append((b_rec["bom_id"], ch))

    for b_id, ch in direct_children + sub_assemblies:
        rows.extend(
            _flatten_bom_tree(
                part_code=ch["child_code"],
                boms_by_parent=boms_by_parent,
                details_by_bom=details_by_bom,
                items_map=items_map,
                process_map=process_map,
                depth=depth + 1,
                visited=next_visited,
                bom_ref=b_id,
                qty_label=ch["req_qty"],
                uom_label=ch["req_uom"],
                scrap_label=ch["scrap_qty"],
                rp_label=ch["rp_qty"],
            )
        )
    return rows


def _render_bom_tree_html(tree_rows: list) -> str:
    palette = {
        "MAIN": ("#eff6ff", "#1d4ed8", "#1e3a8a", "MAIN PART"),
        "SUB_PARENT": ("#fefce8", "#d97706", "#92400e", "SUB-ASSEMBLY"),
        "CHILD": ("#f0fdf4", "#16a34a", "#166534", "CHILD ITEM"),
    }
    html = [
        '<div style="border:1px solid #cbd5e1;border-radius:10px;background:#ffffff;padding:10px;overflow-x:auto;">',
        '<table style="width:100%;border-collapse:collapse;font-size:0.74rem;">',
        '<thead><tr style="background:linear-gradient(90deg,#0f172a,#1e3a8a);color:#fff;">'
        '<th style="padding:7px 8px;text-align:left;">BOM Tree (Main &rarr; Parent/Sub &rarr; Child)</th>'
        '<th style="padding:7px 8px;text-align:left;">BOM ID</th>'
        '<th style="padding:7px 8px;text-align:left;">Item Name (Items_Master)</th>'
        '<th style="padding:7px 8px;text-align:right;">Req Qty</th>'
        '<th style="padding:7px 8px;text-align:center;">UOM</th>'
        '<th style="padding:7px 8px;text-align:right;">Scrap</th>'
        '<th style="padding:7px 8px;text-align:right;">RP Qty</th>'
        '<th style="padding:7px 8px;text-align:left;">Process Flow (Process_Master)</th>'
        '<th style="padding:7px 8px;text-align:right;">Cycle (s)</th>'
        '</tr></thead><tbody>',
    ]
    for r in tree_rows:
        bg, border_c, badge_fg, badge_txt = palette.get(r["node_type"], ("#f8fafc", "#64748b", "#334155", "ITEM"))
        indent = r["depth"] * 22
        connector = "&#9492;&#9472; " if r["depth"] > 0 else "&#9670; "
        cyc_note = ' <span style="color:#dc2626;font-weight:800;">[CYCLE]</span>' if r["cycle"] else ""
        proc_flow = r.get("process_flow", "-") or "-"
        cyc_sec = r.get("total_cycle_sec", 0)
        html.append(
            f'<tr style="background:{bg};border-bottom:1px solid #e2e8f0;">'
            f'<td style="padding:6px 8px;padding-left:{10 + indent}px;border-left:4px solid {border_c};font-weight:800;color:#0f172a;">'
            f'<span style="color:{border_c};">{connector}</span>{escape(r["part_code"])}'
            f' <span style="background:#fff;color:{badge_fg};border:1px solid {border_c};border-radius:999px;padding:1px 6px;font-size:0.62rem;margin-left:4px;">{badge_txt}</span>{cyc_note}</td>'
            f'<td style="padding:6px 8px;font-weight:700;color:#0369a1;">{escape(r["bom_id"])}</td>'
            f'<td style="padding:6px 8px;color:#1e293b;">{escape(r["part_name"])}</td>'
            f'<td style="padding:6px 8px;text-align:right;font-weight:800;">{escape(r["req_qty"])}</td>'
            f'<td style="padding:6px 8px;text-align:center;">{escape(r["req_uom"])}</td>'
            f'<td style="padding:6px 8px;text-align:right;color:#b45309;">{escape(r["scrap_qty"])}</td>'
            f'<td style="padding:6px 8px;text-align:right;color:#6d28d9;">{escape(r["rp_qty"])}</td>'
            f'<td style="padding:6px 8px;color:#0f172a;">{escape(proc_flow)}</td>'
            f'<td style="padding:6px 8px;text-align:right;font-weight:700;color:#1e3a8a;">{escape(str(cyc_sec))}</td>'
            f'</tr>'
        )
    html.append("</tbody></table></div>")
    return "".join(html)



def render_bom_explorer_page(lookups: dict):
    df_hdr, df_det, hdr_by_bom, boms_by_parent, details_by_bom = _load_bom_indexes()
    items_map = _build_items_master_map()
    df_proc = load_local_df("Process_Master", auto_pull_if_missing=True)
    process_map = _build_process_map(df_proc)

    total_boms = len(hdr_by_bom)
    total_lines = len(df_det) if not df_det.empty else 0
    sub_parents = sum(1 for k in boms_by_parent if k in {normalize_text_key(x["child_code"]) for v in details_by_bom.values() for x in v})
    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">BOM Headers</div><div class="kpi-val">{total_boms}</div><div class="kpi-detail">Linked Parent Parts</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">BOM Child Lines</div><div class="kpi-val">{total_lines}</div><div class="kpi-detail">BOM_Details Rows</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Multi-Level Sub-BOMs</div><div class="kpi-val">{sub_parents}</div><div class="kpi-detail">Parent &rarr; Child Links</div></div>'
        f'<div class="kpi-card kpi-purple"><div class="kpi-label">Items Master Pool</div><div class="kpi-val">{len(items_map):,}</div><div class="kpi-detail">Ready for New BOM</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    tab_labels = ["Tree Explorer (Visual)", "BOM Header Table"]
    if has_action("add"):
        tab_labels.append("Create New BOM (From Items_Master)")
    tabs = st.tabs(tab_labels)

    with tabs[0]:
        if df_hdr.empty:
            st.info("No BOM_Header records found.")
        else:
            parent_codes = sorted({r["parent_code"] for r in hdr_by_bom.values() if r["parent_code"]})
            labels = [
                f"{p} - {items_map.get(normalize_text_key(p), {}).get('name', '')} ({', '.join(x['bom_id'] for x in boms_by_parent.get(normalize_text_key(p), []))})"
                for p in parent_codes
            ]
            c_sel, c_flt = st.columns([4.2, 1.8])
            q_filter = c_flt.text_input("Filter Main Part", "", key="bom_tree_filter").strip().lower()
            if q_filter:
                filtered_pairs = [(p, l) for p, l in zip(parent_codes, labels) if q_filter in l.lower()]
                if filtered_pairs:
                    parent_codes, labels = zip(*filtered_pairs)
                    parent_codes, labels = list(parent_codes), list(labels)
            picked_lbl = c_sel.selectbox("Select Main / Parent Item Code", labels, key="bom_tree_pick")
            picked_parent = parent_codes[labels.index(picked_lbl)]

            tree_rows = _flatten_bom_tree(
                picked_parent,
                boms_by_parent,
                details_by_bom,
                items_map,
                process_map=process_map,
            )
            st.markdown(_render_bom_tree_html(tree_rows), unsafe_allow_html=True)

            df_tree_exp = pd.DataFrame([
                {
                    "Level": r["depth"],
                    "Type": r["node_type"],
                    "BOM ID": r["bom_id"],
                    "Item Code": r["part_code"],
                    "Item Name": r["part_name"],
                    "Req Qty": r["req_qty"],
                    "UOM": r["req_uom"],
                    "Scrap Qty": r["scrap_qty"],
                    "RP Qty": r["rp_qty"],
                    "Process Flow": r.get("process_flow", "-"),
                    "Cycle Time (sec)": r.get("total_cycle_sec", 0),
                }
                for r in tree_rows
            ])
            if has_action("export"):
                _download_table_button(
                    "Export BOM Tree Excel",
                    df_tree_exp,
                    "BOM_Tree",
                    f"BOM_Tree_{picked_parent}",
                    "dl_bom_tree_xlsx",
                )


    with tabs[1]:
        disp_hdr = prepare_display_dataframe(df_hdr, lookups, "BOM_Header")
        if not disp_hdr.empty and has_action("export"):
            _download_table_button("Export BOM Headers", disp_hdr, "BOM_Header", "BOM_Header", "dl_bom_hdr_xlsx")
        st.dataframe(style_erp_dataframe(disp_hdr), use_container_width=True, hide_index=True, height=420)

    if has_action("add"):
        with tabs[2]:
            item_options = [f"{v['code']} - {v['name']}" for v in items_map.values()]
            if not item_options:
                st.warning("Items_Master is empty. Load Items_Master first.")
            else:
                next_bom_id = _generate_next_bom_id()
                st.markdown('<div class="screen-heading">Step 1: BOM Header (Main / Sub-Assembly Part)</div>', unsafe_allow_html=True)
                h1, h2, h3 = st.columns([1.4, 3.0, 1.4])
                h1.text_input("BOM ID (Auto)", value=next_bom_id, disabled=True, key="new_bom_id_disp")
                main_pick = h2.selectbox("Main / Parent Item (from Items_Master)", item_options, key="new_bom_parent_pick")
                rev_no = h3.text_input("Revision No", value="REV-01", key="new_bom_rev")

                d1, d2 = st.columns([3.2, 1.6])
                rev_details = d1.text_input("Revision Details", value="Created from Super ERP BOM Builder", key="new_bom_rev_det")
                line_count = d2.number_input("Child / Sub-Assembly Rows", min_value=1, max_value=30, value=3, step=1, key="new_bom_row_cnt")

                st.markdown('<div class="screen-heading">Step 2: Add Multiple Child / Sub-Assembly Items (One Main Part &rarr; Many Sub-Parents / Children)</div>', unsafe_allow_html=True)
                child_entries = []
                for idx in range(int(line_count)):
                    rc1, rc2, rc3, rc4, rc5 = st.columns([3.2, 1.0, 0.9, 0.9, 0.9])
                    c_pick = rc1.selectbox(f"Child / Sub-Part #{idx + 1}", item_options, key=f"bom_ch_pick_{idx}")
                    c_code = c_pick.split(" - ", 1)[0].strip()
                    def_uom = items_map.get(normalize_text_key(c_code), {}).get("uom", "Nos")
                    c_qty = rc2.text_input("Req Qty", value="1", key=f"bom_ch_qty_{idx}")
                    c_uom = rc3.text_input("UOM", value=def_uom, key=f"bom_ch_uom_{idx}")
                    c_scrap = rc4.text_input("Scrap", value="0", key=f"bom_ch_scrap_{idx}")
                    c_rp = rc5.text_input("RP Qty", value="0", key=f"bom_ch_rp_{idx}")
                    child_entries.append((c_code, c_qty, c_uom, c_scrap, c_rp))

                if st.button("Save BOM Header + All Child Items", type="primary", key="save_full_bom_btn"):
                    parent_code = main_pick.split(" - ", 1)[0].strip()
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    user_email = (st.session_state.get("auth_user") or {}).get("username", "admin")

                    hdr_payload = {
                        "BOM ID": next_bom_id,
                        "Parent Item Code": parent_code,
                        "Revision No": rev_no.strip() or "REV-01",
                        "Revision Details": rev_details.strip(),
                        "Updated Date": now_str,
                        "Updated By": user_email,
                    }
                    res_h = push_row_to_google("BOM_Header", "add", hdr_payload)
                    if not res_h.get("ok"):
                        st.error(f"BOM_Header save failed: {res_h.get('error', 'Unknown error')}")
                    else:
                        saved_lines = 0
                        for idx, (c_code, c_qty, c_uom, c_scrap, c_rp) in enumerate(child_entries, 1):
                            det_payload = {
                                "Detail ID": f"{next_bom_id.lower()}-{idx:02d}-{int(time.time()) % 10000}",
                                "BOM ID": next_bom_id,
                                "Child Item Code": c_code,
                                "Req Qty": c_qty.strip() or "0",
                                "Req UOM": c_uom.strip() or "Nos",
                                "Scrap Qty": c_scrap.strip() or "0",
                                "RP Qty": c_rp.strip() or "0",
                            }
                            res_d = push_row_to_google("BOM_Details", "add", det_payload)
                            if res_d.get("ok"):
                                saved_lines += 1
                        pull_sheet_to_store("BOM_Header", force_refresh=True)
                        pull_sheet_to_store("BOM_Details", force_refresh=True)
                        st.success(f"Saved {next_bom_id} for {parent_code} with {saved_lines} child line(s).")
                        st.rerun()


# ================= WO / BOM / PROCESS / MACHINE / EMP / PLAN / ACTUAL HELPERS =================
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
    """Return ONLY direct child parts & sub-assemblies from BOM_Header -> BOM_Details (never parent itself)."""
    pn_key = normalize_text_key(_extract_part_number(part_number))
    if not pn_key:
        return []

    items_map = {}
    try:
        items_map = _build_items_master_map()
    except Exception:
        items_map = {}

    items = []
    seen_child_keys = set()

    # Primary: join BOM_Header (parent_item_code -> bom_id) with BOM_Details (bom_id -> child_item_code)
    try:
        _df_hdr, _df_det, _hdr_by_bom, boms_by_parent, details_by_bom = _load_bom_indexes()
        parent_boms = boms_by_parent.get(pn_key, [])
        if parent_boms:
            # Use latest BOM revision for this parent (last entry)
            sel_bom = parent_boms[-1]
            bid_key = normalize_text_key(sel_bom.get("bom_id", ""))
            det_rows = details_by_bom.get(bid_key, [])
            for dr in det_rows:
                cc = normalize_text_display(dr.get("child_code", ""))
                cc_key = normalize_text_key(cc)
                if not cc or not cc_key or cc_key == pn_key or cc_key in seen_child_keys:
                    continue
                seen_child_keys.add(cc_key)
                meta = items_map.get(cc_key, {}) if isinstance(items_map, dict) else {}
                item_name = meta.get("name") or meta.get("part_name") or cc
                uom = normalize_text_display(dr.get("req_uom", "")) or meta.get("uom") or "NOS"
                is_sub_assy = cc_key in boms_by_parent
                items.append({
                    "item_code": cc,
                    "item_name": item_name,
                    "bom_qty": max(0.0, _safe_float(dr.get("req_qty", 1.0), 1.0)),
                    "uom": uom,
                    "part_type": "Sub-Assembly" if is_sub_assy else "Child Part",
                    "bom_id": sel_bom.get("bom_id", ""),
                })
    except Exception:
        pass

    # Fallback ONLY to BOM_Items if it has explicit child_item_code != parent_item_code (never BOM_Header!)
    if not items:
        df_bi = load_local_df("BOM_Items", auto_pull_if_missing=False)
        if not df_bi.empty:
            p_col = _find_col(df_bi, ["parent_item_code", "motor_part_number", "part_number"])
            ic_col = _find_col(df_bi, ["child_item_code", "item_code", "component_code", "material_code"])
            in_col = _find_col(df_bi, ["item_name", "component_name", "material_name", "description"])
            q_col = _find_col(df_bi, ["bom_qty", "qty_per_unit", "req_qty", "qty", "quantity"])
            u_col = _find_col(df_bi, ["uom", "unit"])
            if p_col and ic_col:
                for _, r in df_bi.iterrows():
                    if normalize_text_key(r.get(p_col, "")) == pn_key:
                        ic = normalize_text_display(r.get(ic_col, ""))
                        ic_key = normalize_text_key(ic)
                        if not ic or not ic_key or ic_key == pn_key or ic_key in seen_child_keys:
                            continue
                        seen_child_keys.add(ic_key)
                        meta = items_map.get(ic_key, {}) if isinstance(items_map, dict) else {}
                        nm = (normalize_text_display(r.get(in_col, "")) if in_col else "") or meta.get("name") or meta.get("part_name") or ic
                        items.append({
                            "item_code": ic,
                            "item_name": nm,
                            "bom_qty": max(0.0, _safe_float(r.get(q_col, 1.0), 1.0)) if q_col else 1.0,
                            "uom": (normalize_text_display(r.get(u_col, "NOS")) if u_col else "NOS") or "NOS",
                            "part_type": "Child Part",
                            "bom_id": "",
                        })
    return items


def compute_wo_max_buildable_qty(wo_id: str, part_number: str, target_qty: float) -> tuple:
    """
    Returns (max_buildable_from_issued, bottleneck_desc, readiness_rows).
    If a motor needs multiple BOM child parts/sub-assemblies, max buildable units
    is the MINIMUM floor(issued_qty / bom_qty) across ALL direct BOM items.
    """
    import math
    bom_items = get_bom_items_for_part(part_number)
    if not bom_items:
        return float(target_qty), "No BOM defined", []

    issued_totals = get_wo_issued_totals(wo_id)
    stock_map = get_store_stock_map()
    rows = []
    min_buildable = None
    bottleneck = ""

    for b in bom_items:
        per_unit = float(b["bom_qty"] or 0.0)
        if per_unit <= 0:
            continue
        ckey = normalize_text_key(b["item_code"])
        req_total = round(per_unit * float(target_qty), 4)
        issued_q = round(issued_totals.get(ckey, 0.0), 4)
        store_q = max(0.0, round(stock_map.get(ckey, 0.0), 4))
        buildable = float(math.floor((issued_q + 1e-9) / per_unit))
        if min_buildable is None or buildable < min_buildable:
            min_buildable = buildable
            bottleneck = f"{b['item_code']} ({b['item_name']}) — Issued {issued_q:g} / Need {per_unit:g} per unit → Max {int(buildable)}"
        rows.append({
            "Type": b.get("part_type", "Child Part"),
            "Item Code": b["item_code"],
            "Item Name": b["item_name"],
            "BOM / Unit": per_unit,
            "WO Required": req_total,
            "Issued Qty": issued_q,
            "Store Stock": store_q,
            "Buildable Units": int(buildable),
        })

    if min_buildable is None:
        return float(target_qty), "No positive BOM qty", rows
    return float(min_buildable), bottleneck, rows

def _get_process_list_options() -> list:
    df_p = load_local_df("Process_Master", auto_pull_if_missing=True)
    opts = []
    if not df_p.empty:
        name_col = _find_col(df_p, ["process_name", "process", "operation_name", "name", "description"])
        code_col = _find_col(df_p, ["process_code", "code", "process_id"])
        for _, r in df_p.iterrows():
            nm = normalize_text_display(r.get(name_col, "")) if name_col else ""
            cd = normalize_text_display(r.get(code_col, "")) if code_col else ""
            val = nm or cd
            if val and val not in opts:
                opts.append(val)
    for fallback in ("Cutting", "Turning", "Winding", "Assembly", "Testing", "Painting", "Store Inward"):
        if fallback not in opts:
            opts.append(fallback)
    return opts


def _get_items_master_part_options() -> list:
    """Fast memoized 'Item Part Number - Part Name' options from Items_Master (6,000+ rows)."""
    sync_ts = st.session_state.get("last_sync_Items_Master", 0)
    memo = st.session_state.get("_memo_items_opts")
    if memo and memo[0] == sync_ts:
        return memo[1]
    df_i = load_local_df("Items_Master", auto_pull_if_missing=True)
    opts = []
    seen = set()
    if not df_i.empty:
        pn_col = _find_col(df_i, ["item_part_number", "part_number", "part_no", "item_code"])
        nm_col = _find_col(df_i, ["part_name", "item_name", "description"])
        if pn_col:
            pns = df_i[pn_col].astype(str).tolist()
            nms = df_i[nm_col].astype(str).tolist() if nm_col else [""] * len(pns)
            for raw_pn, raw_nm in zip(pns, nms):
                pn = raw_pn.strip()
                if not pn or pn == "-" or pn.lower() == "nan":
                    continue
                key = _lp_norm_key(pn)
                if not key or key in seen:
                    continue
                seen.add(key)
                nm = raw_nm.strip()
                lbl = f"{pn} - {nm}" if (nm and nm != "-" and nm.lower() != "nan") else pn
                opts.append(lbl)
    if not opts:
        return _get_motor_options()
    st.session_state["_memo_items_opts"] = (sync_ts, opts)
    return opts


def _get_processes_for_part(part_val: str) -> list:
    """Fast O(1) indexed lookup returning ONLY the ordered Process_Master rows for the given Part Number."""
    target_pn = _extract_part_number(part_val)
    target_key = _lp_norm_key(target_pn)
    if not target_key:
        return []
    sync_ts = st.session_state.get("last_sync_Process_Master", 0)
    memo = st.session_state.get("_memo_proc_index")
    if memo and memo[0] == sync_ts:
        return memo[1].get(target_key, [])

    df_p = load_local_df("Process_Master", auto_pull_if_missing=True)
    if df_p.empty:
        return []
    pn_col = _find_col(df_p, ["part_number", "part_no", "item_part_number", "item_code"])
    seq_col = _find_col(df_p, ["sequence_no", "seq_no", "sequence", "sl_no"])
    proc_col = _find_col(df_p, ["process_name", "process", "operation_name", "name"])
    ct_col = _find_col(df_p, ["cycle_time_sec", "cycle_time", "cycle_sec"])
    pnm_col = _find_col(df_p, ["part_name", "item_name", "description"])
    if not pn_col or not proc_col:
        return []

    idx_map = {}
    pns = df_p[pn_col].astype(str).tolist()
    procs = df_p[proc_col].astype(str).tolist()
    seqs = df_p[seq_col].astype(str).tolist() if seq_col else [""] * len(pns)
    cts = df_p[ct_col].astype(str).tolist() if ct_col else ["0"] * len(pns)
    pnms = df_p[pnm_col].astype(str).tolist() if pnm_col else [""] * len(pns)

    for i, (r_pn, r_proc, r_seq, r_ct, r_pnm) in enumerate(zip(pns, procs, seqs, cts, pnms)):
        pk = _lp_norm_key(r_pn)
        proc_name = r_proc.strip()
        if not pk or not proc_name or proc_name == "-" or proc_name.lower() == "nan":
            continue
        seq_num = _safe_float(r_seq, float(i + 1)) if r_seq.strip() else float(i + 1)
        ct_val = _safe_float(r_ct, 0.0)
        seq_lbl = f"{int(seq_num)}" if seq_num == int(seq_num) else f"{seq_num:g}"
        ct_part = f" ({ct_val:g}s)" if ct_val > 0 else ""
        idx_map.setdefault(pk, []).append({
            "seq": seq_num,
            "seq_label": seq_lbl,
            "process_name": proc_name,
            "cycle_time_sec": ct_val,
            "part_name": r_pnm.strip(),
            "label": f"Seq {seq_lbl}: {proc_name}{ct_part}",
        })
    for pk in idx_map:
        idx_map[pk].sort(key=lambda x: (x["seq"], x["process_name"].lower()))
    st.session_state["_memo_proc_index"] = (sync_ts, idx_map)
    return idx_map.get(target_key, [])


def _build_wo_item_process_bom_choices(part_val: str) -> tuple:
    """Return (choices_list, proc_rows, bom_items) strictly scoped to the selected Part Number."""
    proc_rows = _get_processes_for_part(part_val)
    bom_items = get_bom_items_for_part(_extract_part_number(part_val))
    choices = []
    for pr in proc_rows:
        if pr["label"] not in choices:
            choices.append(pr["label"])
    for b in bom_items:
        lbl = f"BOM: {b['item_code']} - {b['item_name']} (Qty: {b['bom_qty']:g} {b['uom']})"
        if lbl not in choices:
            choices.append(lbl)
    return choices, proc_rows, bom_items


def _get_machine_code_name_options() -> list:
    df_m = load_local_df("LIST OF MACHINERIES", auto_pull_if_missing=True)
    if df_m.empty:
        df_m = load_local_df("Machine_Master", auto_pull_if_missing=False)
    opts = []
    if not df_m.empty:
        code_col = _find_col(df_m, ["machine_code", "code", "machine_id", "asset_code", "sl_no"])
        name_col = _find_col(df_m, ["machine_name", "machinery_name", "name", "description"])
        for _, r in df_m.iterrows():
            cd = normalize_text_display(r.get(code_col, "")) if code_col else ""
            nm = normalize_text_display(r.get(name_col, "")) if name_col else ""
            if cd and nm:
                lbl = f"{cd} - {nm}" if not nm.lower().startswith(cd.lower()) else nm
            else:
                lbl = cd or nm
            if lbl and lbl not in opts:
                opts.append(lbl)
    for asm_lbl in ["Assembly Line A", "Assembly Line B", "Assembly Line C"]:
        if asm_lbl not in opts:
            opts.insert(0, asm_lbl)
    if not opts:
        opts = ["KMTC-01 - Standard Machine"]
    return opts


def _get_employee_code_name_options() -> list:
    df_emp = load_local_df("Employee_Master", auto_pull_if_missing=True)
    opts = []
    if not df_emp.empty:
        code_col = _find_col(df_emp, ["employee_id", "emp_id", "emp_code", "code"])
        name_col = _find_col(df_emp, ["employee_name", "emp_name", "name"])
        for _, r in df_emp.iterrows():
            cd = normalize_text_display(r.get(code_col, "")) if code_col else ""
            nm = normalize_text_display(r.get(name_col, "")) if name_col else ""
            if cd and nm:
                lbl = f"{cd} - {nm}" if not nm.lower().startswith(cd.lower()) else nm
            else:
                lbl = cd or nm
            if lbl and lbl not in opts:
                opts.append(lbl)
    if not opts:
        opts = ["EMP-0001 - SATHIS KUMAR .M"]
    return opts


def get_store_stock_map() -> dict:
    cache_sig = (
        float(st.session_state.get("last_sync_Items_Master", 0.0)),
        float(st.session_state.get("last_sync_Store_Stock", 0.0)),
        float(st.session_state.get("last_sync_Stock_Adjustment_Master", 0.0)),
    )
    memo = st.session_state.get("_memo_store_stock_map")
    if memo and memo[0] == cache_sig:
        return memo[1]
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
    st.session_state["_memo_store_stock_map"] = (cache_sig, stock)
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
    bom = get_bom_items_for_part(motor_part_number)
    issued_map = get_wo_issued_totals(wo_id)
    if not bom:
        if sum(issued_map.values()) <= 0:
            return False, [f"No material issued yet for {wo_id}"]
        return True, []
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


def _get_wo_records_map() -> dict:
    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=True)
    res = {}
    if df_wo.empty:
        return res
    wo_c = _find_col(df_wo, ["wo_id", "work_order_no"])
    dt_c = _find_col(df_wo, ["wo_date"])
    tp_c = _find_col(df_wo, ["wo_type"])
    mp_c = _find_col(df_wo, ["motor_part_number", "part_number"])
    pi_c = _find_col(df_wo, ["process_items", "bom_items", "selected_items"])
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
            "process_items": normalize_text_display(r.get(pi_c, "")) if pi_c else "",
            "target_qty": _safe_float(r.get(tq_c, 0.0), 0.0) if tq_c else 0.0,
            "due_date": normalize_text_display(r.get(dd_c, "")) if dd_c else "",
            "status": normalize_text_display(r.get(st_c, "Pending")) or "Pending",
        }
    return res


def _get_wo_all_rows() -> list:
    """Return ALL Work_Order_Master rows (never collapses duplicate WO_IDs shared by parent + BOM child items!)."""
    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=True)
    rows = []
    if df_wo.empty:
        return rows
    wo_c = _find_col(df_wo, ["wo_id", "work_order_no"])
    dt_c = _find_col(df_wo, ["wo_date"])
    tp_c = _find_col(df_wo, ["wo_type"])
    mp_c = _find_col(df_wo, ["motor_part_number", "part_number"])
    pi_c = _find_col(df_wo, ["process_items", "bom_items", "selected_items"])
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
        rows.append({
            "row_number": int(idx) + 2,
            "key": f"{wo_id}||{pn}||{int(idx) + 2}",
            "wo_id": wo_id,
            "wo_date": normalize_text_display(r.get(dt_c, "")) if dt_c else "",
            "wo_type": normalize_text_display(r.get(tp_c, "")) if tp_c else "",
            "motor_part_number_raw": mp_raw,
            "part_number": pn,
            "part_name": pname,
            "process_items": normalize_text_display(r.get(pi_c, "")) if pi_c else "",
            "target_qty": _safe_float(r.get(tq_c, 0.0), 0.0) if tq_c else 0.0,
            "due_date": normalize_text_display(r.get(dd_c, "")) if dd_c else "",
            "status": normalize_text_display(r.get(st_c, "Pending")) or "Pending",
        })
    return rows


def _format_wo_label(wo_id: str, wo_map: dict) -> str:
    """Display Work Order ID together with Part Number, Part Name & Target Qty for easy selection."""
    info = wo_map.get(wo_id) if isinstance(wo_map, dict) else None
    if not info:
        return str(wo_id)
    part_raw = str(info.get("motor_part_number_raw", "") or "").strip()
    qty = info.get("target_qty", 0)
    qty_txt = f"{float(qty):g}" if qty else "0"
    if part_raw:
        return f"{wo_id} — {part_raw} (Qty: {qty_txt})"
    return f"{wo_id} (Qty: {qty_txt})"


def _get_process_master_part_options() -> list:
    """Return ONLY unique 'Part Number - Part Name' items defined in Process_Master."""
    memo = st.session_state.get("_memo_pm_part_opts")
    if memo is not None:
        return memo
    df_pm = load_local_df("Process_Master", auto_pull_if_missing=True)
    if df_pm is None or df_pm.empty:
        return []
    pn_col = _find_col(df_pm, ["part_number", "part_no", "item_code"])
    nm_col = _find_col(df_pm, ["part_name", "item_name", "description"])
    if not pn_col:
        return []
    seen = {}
    for _, r in df_pm.iterrows():
        pn = normalize_text_display(r.get(pn_col, ""))
        if not pn:
            continue
        k = normalize_text_key(pn)
        if k not in seen:
            nm = normalize_text_display(r.get(nm_col, "")) if nm_col else ""
            seen[k] = f"{pn} - {nm}" if nm else pn
    opts = sorted(seen.values(), key=str.lower)
    st.session_state["_memo_pm_part_opts"] = opts
    return opts


def _collect_recursive_bom_process_items(root_pn: str, max_depth: int = 8) -> list:
    """Recursively walk ALL levels of BOM (L1 -> L2 -> L3 -> ...) and return every linked item in Process_Master."""
    root_clean = _extract_part_number(root_pn)
    root_key = normalize_text_key(root_clean)
    if not root_key:
        return []

    found = {}  # key -> row dict
    order = []

    def _walk(parent_pn: str, parent_mult: float, depth: int, path_keys: set):
        if depth > max_depth:
            return
        children = get_bom_items_for_part(parent_pn)
        if not children:
            return
        for b in children:
            b_code = str(b.get("item_code", "")).strip()
            b_key = normalize_text_key(b_code)
            if not b_key or b_key == root_key or b_key in path_keys:
                continue
            b_qty = float(b.get("bom_qty", 1.0) or 1.0)
            cum_qty = round(parent_mult * b_qty, 6)
            ch_procs = _get_processes_for_part(b_code)
            if ch_procs:
                if b_key not in found:
                    found[b_key] = {
                        "Tick": True,
                        "Level": f"L{depth}",
                        "Parent": parent_pn,
                        "Part Number": b_code,
                        "Part Name": str(b.get("item_name", "")).strip(),
                        "BOM Qty / Unit": cum_qty,
                        "UOM": str(b.get("uom", "Nos")).strip(),
                        "Process Steps": len(ch_procs),
                        "_depth": depth,
                        "_proc_labels": [pr["label"] for pr in ch_procs],
                    }
                    order.append(b_key)
                else:
                    found[b_key]["BOM Qty / Unit"] = round(float(found[b_key]["BOM Qty / Unit"]) + cum_qty, 6)
                    if depth < found[b_key]["_depth"]:
                        found[b_key]["_depth"] = depth
                        found[b_key]["Level"] = f"L{depth}"
                        found[b_key]["Parent"] = parent_pn
            # Always recurse deeper even if intermediate sub-assembly has no direct Process_Master row
            _walk(b_code, cum_qty, depth + 1, path_keys | {b_key})

    _walk(root_clean, 1.0, 1, {root_key})
    return [{k: v for k, v in found[k].items() if k != "_depth"} for k in order]


def render_work_order_master_page(lookups: dict):
    tab_name = "Work_Order_Master"
    df_wo = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_wo, tab_name, lookups)
    render_color_legend()
    wo_map = _get_wo_records_map()

    tab_labels = ["List / View", "Status Tracker"]
    if has_action("add"):
        tab_labels.append("Add Record")
    if has_action("edit") and not df_wo.empty:
        tab_labels.append("Edit Record")
    t_objs = st.tabs(tab_labels)

    with t_objs[0]:
        disp = prepare_display_dataframe(df_wo, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Work Orders", disp, "Work_Order_Master", "Work_Order_Master", "dl_wo_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    with t_objs[1]:
        if not wo_map:
            st.info("No Work Orders created yet.")
        else:
            df_pp_all = load_local_df("Production_Plan", auto_pull_if_missing=True)
            df_pa_all = load_local_df("Production_Actual", auto_pull_if_missing=True)
            pp_qty_by_wo = {}
            if not df_pp_all.empty:
                pp_wo_c = _find_col(df_pp_all, ["work_order_no", "wo_id"])
                pp_q_c = _find_col(df_pp_all, ["plan_qty"])
                if pp_wo_c and pp_q_c:
                    for _, pr in df_pp_all.iterrows():
                        wk = _lp_norm_key(pr.get(pp_wo_c, ""))
                        if wk:
                            pp_qty_by_wo[wk] = pp_qty_by_wo.get(wk, 0.0) + _safe_float(pr.get(pp_q_c, 0.0), 0.0)
            pa_rej_by_wo = {}
            if not df_pa_all.empty:
                pa_wo_c = _find_col(df_pa_all, ["work_order_no", "wo_id"])
                pa_r_c = _find_col(df_pa_all, ["rejection_qty", "rej_qty"])
                if pa_wo_c and pa_r_c:
                    for _, ar in df_pa_all.iterrows():
                        wk = _lp_norm_key(ar.get(pa_wo_c, ""))
                        if wk:
                            pa_rej_by_wo[wk] = pa_rej_by_wo.get(wk, 0.0) + _safe_float(ar.get(pa_r_c, 0.0), 0.0)

            tracker_rows = []
            cnt_pending_iss = cnt_issued = cnt_planned_prod = cnt_completed = 0
            for i, (wo_id, info) in enumerate(wo_map.items(), 1):
                wk = _lp_norm_key(wo_id)
                actual_q = get_wo_actual_produced_qty(wo_id)
                rej_q = pa_rej_by_wo.get(wk, 0.0)
                planned_q = pp_qty_by_wo.get(wk, 0.0)
                issued_total = sum(get_wo_issued_totals(wo_id).values())
                bom_ok, missing = check_wo_material_issue_complete(wo_id, info["part_number"], info["target_qty"])
                live_status = compute_wo_status(wo_id, info["target_qty"])
                if live_status == "Completed" or (info["target_qty"] > 0 and (actual_q + rej_q) >= info["target_qty"]):
                    stage = "5. Completed"
                    cnt_completed += 1
                elif actual_q > 0 or rej_q > 0:
                    stage = "4. In Production"
                    cnt_planned_prod += 1
                elif planned_q > 0:
                    stage = "3. Planned"
                    cnt_planned_prod += 1
                elif issued_total > 0 or bom_ok:
                    stage = "2. Material Issued"
                    cnt_issued += 1
                else:
                    stage = "1. Pending Issue"
                    cnt_pending_iss += 1

                tracker_rows.append({
                    "Sl.No": i,
                    "WO ID": wo_id,
                    "WO Type": info["wo_type"],
                    "Item Part Number": info["motor_part_number_raw"],
                    "Process / BOM": info["process_items"] or "All BOM Items",
                    "Target Qty": info["target_qty"],
                    "Issued Qty": issued_total,
                    "Planned Qty": planned_q,
                    "Actual Qty": actual_q,
                    "Rejection Qty": rej_q,
                    "Balance Qty": max(0.0, info["target_qty"] - actual_q - rej_q),
                    "Material Issue": "ISSUED" if bom_ok else f"PENDING ({len(missing)})",
                    "Status": live_status,
                    "ERP Stage": stage,
                    "Due Date": info["due_date"],
                })

            st.markdown(
                f'<div class="kpi-grid">'
                f'<div class="kpi-card kpi-crimson"><div class="kpi-label">1. Pending Issue</div><div class="kpi-val">{cnt_pending_iss}</div><div class="kpi-detail">Waiting at Store</div></div>'
                f'<div class="kpi-card kpi-blue"><div class="kpi-label">2. Material Issued</div><div class="kpi-val">{cnt_issued}</div><div class="kpi-detail">Ready for Plan</div></div>'
                f'<div class="kpi-card kpi-amber"><div class="kpi-label">3-4. Planned / Running</div><div class="kpi-val">{cnt_planned_prod}</div><div class="kpi-detail">Active Shopfloor</div></div>'
                f'<div class="kpi-card kpi-emerald"><div class="kpi-label">5. Completed</div><div class="kpi-val">{cnt_completed}</div><div class="kpi-detail">All Stages Done</div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            df_tracker = pd.DataFrame(tracker_rows)
            stage_filter = st.selectbox(
                "Filter by ERP Stage (All Work Orders remain visible here)",
                ["All Stages", "1. Pending Issue", "2. Material Issued", "3. Planned", "4. In Production", "5. Completed"],
                key="wo_tracker_stage_filter",
            )
            if stage_filter != "All Stages":
                df_tracker = df_tracker[df_tracker["ERP Stage"] == stage_filter].reset_index(drop=True)
            if not df_tracker.empty and has_action("export"):
                _download_table_button("Export WO Status Tracker", df_tracker, "WO_Status_Tracker", "WO_Status_Tracker", "dl_wo_trk_xlsx")
            st.dataframe(style_erp_dataframe(df_tracker), use_container_width=True, hide_index=True, height=400)
            st.markdown('<div class="screen-heading">🖨️ Printable Work Order Job Card (PDF-Ready with Code Bars)</div>', unsafe_allow_html=True)
            jc1, jc2 = st.columns([3.5, 2.0])
            sel_jc_wo = jc1.selectbox("Select Work Order for Job Card", list(wo_map.keys()), format_func=lambda w: _format_wo_label(w, wo_map), key="wo_jc_pick")
            jc_html = _build_wo_job_card_html(wo_map[sel_jc_wo])
            jc2.markdown("<div style='padding-top:22px;'></div>", unsafe_allow_html=True)
            jc2.download_button(
                "🖨️ Download Printable Job Card",
                data=jc_html.encode("utf-8"),
                file_name=f"JobCard_{re.sub(r'[^A-Za-z0-9_-]+', '_', sel_jc_wo)}.html",
                mime="text/html",
                key="dl_wo_job_card",
                use_container_width=True,
            )

    t_idx = 2
    if has_action("add"):
        with t_objs[t_idx]:
            if st.session_state.get("wo_last_saved_msg"):
                st.success(st.session_state.pop("wo_last_saved_msg"))
            _wo_ver = int(st.session_state.get("wo_form_ver", 0))
            auto_wo_id = generate_next_wo_id()
            pm_opts = _get_process_master_part_options()
            sel_placeholder = "-- Select Process Item --"
            dd_opts = [sel_placeholder] + pm_opts if pm_opts else ["No Process_Master items found"]
            c1, c2 = st.columns(2)
            wo_date_val = c2.date_input("WO_Date", value=date.today(), key=f"wo_add_date_{_wo_ver}")
            c1.text_input("WO_ID (Auto)", value=auto_wo_id, disabled=True, key=f"wo_add_id_{_wo_ver}")
            c3, c4 = st.columns(2)
            wo_type_val = c3.selectbox("WO_Type", ["Inventory WO Order", "SO WO Order", "Labour Work Order"], key=f"wo_add_type_{_wo_ver}")
            motor_val = c4.selectbox(
                "Item Part Number (Process Master Only)",
                dd_opts,
                index=0,
                key=f"wo_add_motor_{_wo_ver}",
            )

            is_valid_sel = motor_val not in (sel_placeholder, "No Process_Master items found", "")
            sel_pn_clean = _extract_part_number(motor_val) if is_valid_sel else ""
            if is_valid_sel:
                wo_choices, proc_rows, bom_items = _build_wo_item_process_bom_choices(motor_val)
                if proc_rows or bom_items:
                    st.caption(
                        f"Matched for **{sel_pn_clean}**: **{len(proc_rows)}** Process_Master step(s) • **{len(bom_items)}** BOM item(s)"
                    )
                else:
                    st.info(f"No Process_Master steps or BOM items found for **{sel_pn_clean}**.")
                select_all_bom = st.checkbox(
                    "Select All Process / BOM Items for this Part Number",
                    value=True,
                    key=f"wo_add_sel_all_{_wo_ver}_{_lp_norm_key(sel_pn_clean)}",
                )
                selected_process_items = st.multiselect(
                    "Process / BOM Items to Include in Work Order (Only Selected Item's Process Master & BOM)",
                    wo_choices,
                    default=wo_choices if select_all_bom else [],
                    key=f"wo_add_proc_items_{_wo_ver}_{_lp_norm_key(sel_pn_clean)}_{int(select_all_bom)}",
                )
            else:
                wo_choices, proc_rows, bom_items, selected_process_items = [], [], [], []
                st.caption("Select a Part Number from **Process_Master** above to load its Process steps & BOM items.")

            # Auto-detect ALL multi-level BOM Child items (L1 -> L2 -> L3 -> ...) that exist in Process_Master (SAME WO ID release!)
            child_proc_rows = _collect_recursive_bom_process_items(sel_pn_clean) if is_valid_sel else []

            ticked_child_rows = []
            if child_proc_rows:
                st.markdown(
                    f'<div style="background:#eff6ff;border:1.5px solid #93c5fd;border-left:5px solid #1d4ed8;border-radius:9px;padding:7px 12px;margin:8px 0 4px 0;font-size:0.82rem;font-weight:800;color:#1e3a8a;">'
                    f'🔗 Found <b>{len(child_proc_rows)}</b> Multi-Level BOM Process Item(s) (L1, L2, L3…) — Tick the items to auto-release with the <b>SAME Work Order ID</b>!'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                df_ch_edit = pd.DataFrame([
                    {k: v for k, v in r.items() if k != "_proc_labels"} for r in child_proc_rows
                ])
                edited_ch = st.data_editor(
                    df_ch_edit,
                    use_container_width=True,
                    hide_index=True,
                    disabled=["Level", "Parent", "Part Number", "Part Name", "BOM Qty / Unit", "UOM", "Process Steps"],
                    column_config={"Tick": st.column_config.CheckboxColumn("Release?", default=True)},
                    key=f"wo_child_proc_tbl_{_wo_ver}_{_lp_norm_key(sel_pn_clean)}",
                    height=min(320, 48 + 35 * len(df_ch_edit)),
                )
                for i_c, r_ed in edited_ch.iterrows():
                    if bool(r_ed.get("Tick", False)):
                        ticked_child_rows.append(child_proc_rows[i_c])
            elif is_valid_sel:
                st.caption("ℹ️ No linked child process items in BOM — saving will release **only** this single Work Order.")

            with st.form(f"wo_master_add_form_{_wo_ver}"):
                c5, c6 = st.columns(2)
                target_qty_val = c5.number_input("Target_Qty", min_value=1.0, step=1.0, value=10.0)
                due_date_val = c6.date_input("Due_Date", value=date.today())
                st.text_input("Status (Auto - Locked)", value="Pending", disabled=True)
                submitted = st.form_submit_button("Save Entry", type="primary")
            if submitted:
                if not is_valid_sel:
                    st.error("Please select a valid Part Number from Process_Master first.")
                else:
                    final_wo_id = generate_next_wo_id(wo_date_val)
                    proc_joined = " | ".join(selected_process_items) if selected_process_items else "All BOM Items"
                    row_data = {
                        "WO_ID": final_wo_id,
                        "WO_Date": wo_date_val.strftime("%d/%m/%Y"),
                        "WO_Type": wo_type_val,
                        "Motor_Part_Number": motor_val,
                        "Process_Items": proc_joined,
                        "Process_Count": str(len(selected_process_items)),
                        "Target_Qty": str(target_qty_val),
                        "Due_Date": due_date_val.strftime("%d/%m/%Y"),
                        "Status": "Pending",
                    }
                    res = push_row_to_google(tab_name, "add", row_data)
                    if res.get("ok"):
                        released_children = 0
                        for ch in ticked_child_rows:
                            ch_qty = max(1.0, round(float(target_qty_val) * float(ch.get("BOM Qty / Unit", 1.0) or 1.0), 3))
                            ch_part_raw = f"{ch['Part Number']} - {ch['Part Name']}" if ch.get("Part Name") else ch["Part Number"]
                            ch_procs = ch.get("_proc_labels") or []
                            ch_row = {
                                "WO_ID": final_wo_id,
                                "WO_Date": wo_date_val.strftime("%d/%m/%Y"),
                                "WO_Type": wo_type_val,
                                "Motor_Part_Number": ch_part_raw,
                                "Process_Items": " | ".join(ch_procs) if ch_procs else "All BOM Items",
                                "Process_Count": str(len(ch_procs)),
                                "Target_Qty": f"{ch_qty:g}",
                                "Due_Date": due_date_val.strftime("%d/%m/%Y"),
                                "Status": "Pending",
                            }
                            try:
                                r_ch = push_row_to_google(tab_name, "add", ch_row)
                                if r_ch.get("ok"):
                                    released_children += 1
                            except Exception:
                                pass
                        pull_sheet_to_store(tab_name, force_refresh=True)
                        st.session_state["wo_form_ver"] = _wo_ver + 1
                        extra = f" + {released_children} linked BOM process item(s) released with same WO ID!" if released_children else ""
                        st.session_state["wo_last_saved_msg"] = f"Work Order {final_wo_id} saved for {sel_pn_clean}{extra} Form reset for next entry."
                        st.rerun()
        t_idx += 1

    if has_action("edit") and not df_wo.empty:
        with t_objs[t_idx]:
            wo_ids = list(wo_map.keys())
            sel_wo = st.selectbox("Select WO_ID to Edit", wo_ids, format_func=lambda w: _format_wo_label(w, wo_map), key="wo_edit_sel")
            info = wo_map[sel_wo]
            if info["status"].strip().lower() == "completed":
                st.error(f"Work Order {sel_wo} is COMPLETED. Status is locked and cannot be edited.")
            else:
                item_opts = _get_process_master_part_options()
                if info["motor_part_number_raw"] and info["motor_part_number_raw"] not in item_opts:
                    item_opts = [info["motor_part_number_raw"]] + item_opts
                def_m_idx = item_opts.index(info["motor_part_number_raw"]) if info["motor_part_number_raw"] in item_opts else 0
                ed_motor = st.selectbox(
                    "Item Part Number (Process Master Only)",
                    item_opts if item_opts else [info["motor_part_number_raw"]],
                    index=def_m_idx if item_opts else 0,
                    key=f"wo_ed_motor_{sel_wo}",
                )
                ed_pn_clean = _extract_part_number(ed_motor)
                wo_ed_choices, ed_proc_rows, ed_bom_items = _build_wo_item_process_bom_choices(ed_motor)
                existing_proc = [x.strip() for x in str(info.get("process_items", "")).split(" | ") if x.strip()]
                valid_defaults = [x for x in existing_proc if x in wo_ed_choices] or wo_ed_choices
                ed_proc_items = st.multiselect(
                    f"Process / BOM Items for {ed_pn_clean} ({len(ed_proc_rows)} Process, {len(ed_bom_items)} BOM)",
                    wo_ed_choices,
                    default=valid_defaults,
                    key=f"wo_ed_proc_items_{sel_wo}_{_lp_norm_key(ed_pn_clean)}",
                )

                with st.form("wo_master_edit_form"):
                    c1, c2 = st.columns(2)
                    c1.text_input("WO_ID", value=sel_wo, disabled=True)
                    ed_date = c2.date_input("WO_Date", value=try_parse_date(info["wo_date"]) or date.today())
                    c3, c4 = st.columns(2)
                    types = ["Inventory WO Order", "SO WO Order", "Labour Work Order"]
                    ed_type = c3.selectbox("WO_Type", types, index=types.index(info["wo_type"]) if info["wo_type"] in types else 0)
                    ed_qty = c4.number_input("Target_Qty", min_value=1.0, step=1.0, value=max(1.0, info["target_qty"]))
                    c5, c6 = st.columns(2)
                    ed_due = c5.date_input("Due_Date", value=try_parse_date(info["due_date"]) or date.today())
                    c6.text_input("Status (Auto - Locked)", value=info["status"], disabled=True)
                    upd_ok = st.form_submit_button("Update Entry", type="primary")
                if upd_ok:
                    auto_st = compute_wo_status(sel_wo, ed_qty)
                    row_data = {
                        "WO_ID": sel_wo,
                        "WO_Date": ed_date.strftime("%d/%m/%Y"),
                        "WO_Type": ed_type,
                        "Motor_Part_Number": ed_motor,
                        "Process_Items": " | ".join(ed_proc_items) if ed_proc_items else "All BOM Items",
                        "Process_Count": str(len(ed_proc_items)),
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

    tab_labels = ["List / View"] + (["Add Record (BOM Tick & Issue)"] if has_action("add") else [])
    t_objs = st.tabs(tab_labels)

    if st.session_state.get("last_issue_slip_html"):
        st.download_button(
            f"🖨️ Print Last Issue Slip ({st.session_state.get('last_issue_slip_id', 'SLIP')})",
            data=st.session_state["last_issue_slip_html"].encode("utf-8"),
            file_name=f"IssueSlip_{st.session_state.get('last_issue_slip_id', 'SLIP')}.html",
            mime="text/html",
            key="dl_last_iss_slip_top",
        )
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

            # Build Pending & Partial list across ALL Work Order rows (parent + ALL BOM child process items!)
            all_wo_rows = _get_wo_all_rows()
            pending_wo_map = {}
            pending_wo_keys = []
            for winfo in all_wo_rows:
                if str(winfo.get("status", "")).strip().lower() == "completed":
                    continue
                wid = winfo["wo_id"]
                bom_ok, _missing = check_wo_material_issue_complete(wid, winfo["part_number"], winfo["target_qty"])
                issued_sum = sum(get_wo_issued_totals(wid).values())
                if not bom_ok or issued_sum <= 0:
                    k_row = winfo["key"]
                    pending_wo_map[k_row] = winfo
                    pending_wo_keys.append(k_row)

            if not pending_wo_keys:
                st.success("All Work Orders have their materials issued! You can track every Work Order in **Master Planning → Work Order Master → Status Tracker**.")
                return

            def _fmt_pending_wo(k_row: str) -> str:
                wi = pending_wo_map[k_row]
                q_txt = f"{float(wi['target_qty']):g}" if wi.get("target_qty") else "0"
                st_lbl = str(wi.get("status", "Pending")).upper()
                return f"{wi['wo_id']} — {wi['motor_part_number_raw']} (Qty: {q_txt}) [{st_lbl}]"

            sel_wo_key = st.selectbox(
                f"Select Pending / Partial Work Order to Issue ({len(pending_wo_keys)} item(s))",
                pending_wo_keys,
                format_func=_fmt_pending_wo,
                key="wo_iss_wo_sel",
            )
            wo_info = pending_wo_map[sel_wo_key]
            sel_wo = wo_info["wo_id"]
            st.markdown(
                f"""
                <div style="background:linear-gradient(120deg,#1e3a8a,#0f766e);color:#fff;padding:12px 16px;border-radius:12px;margin-bottom:12px;">
                    <div style="font-size:1rem;font-weight:800;">WO: {html.escape(str(sel_wo))} • {html.escape(str(wo_info['motor_part_number_raw']))}</div>
                    <div style="font-size:0.84rem;opacity:0.93;">Target Qty: <strong>{wo_info['target_qty']:g}</strong> • Status: <strong>{html.escape(str(wo_info['status']))}</strong> • Process: {html.escape(str(wo_info.get('process_items') or 'All BOM Items'))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            emp_opts = _get_employee_code_name_options()
            if not emp_opts:
                emp_opts = [st.session_state["auth_user"]["name"]]
            cur_user_name = str(st.session_state["auth_user"].get("name", "")).strip()
            default_sk_idx = next((i for i, e in enumerate(emp_opts) if cur_user_name and cur_user_name.lower() in e.lower()), 0)

            bom_items = get_bom_items_for_part(wo_info["part_number"])
            issued_totals = get_wo_issued_totals(sel_wo)
            stock_map = get_store_stock_map()

            if bom_items:
                editor_rows = []
                low_stock_items = []
                for b in bom_items:
                    req_qty = round(b["bom_qty"] * wo_info["target_qty"], 4)
                    prev_iss = round(issued_totals.get(normalize_text_key(b["item_code"]), 0.0), 4)
                    rem_allow = max(0.0, round(req_qty - prev_iss, 4))
                    avail_stock = max(0.0, round(stock_map.get(normalize_text_key(b["item_code"]), 0.0), 4))
                    max_can_issue = round(min(rem_allow, avail_stock), 4)
                    if rem_allow <= 0:
                        stock_status = "ISSUED FULL"
                    elif rem_allow > avail_stock:
                        low_stock_items.append(f"{b['item_code']} (Need {rem_allow:g}, Stock {avail_stock:g})")
                        stock_status = "LOW STOCK / PARTIAL" if prev_iss > 0 else "LOW STOCK"
                    elif prev_iss > 0:
                        stock_status = "PARTIAL ISSUED"
                    else:
                        stock_status = "PENDING"
                    editor_rows.append({
                        "Tick": bool(max_can_issue > 0),
                        "Type": b.get("part_type", "Child Part"),
                        "Item Code": b["item_code"],
                        "Item Name": b["item_name"],
                        "UOM": b.get("uom", "Nos"),
                        "BOM / Unit": b["bom_qty"],
                        "Required Qty": req_qty,
                        "Already Issued": prev_iss,
                        "Balance Qty": rem_allow,
                        "Store Stock": avail_stock,
                        "Max Allowed": max_can_issue,
                        "Stock Status": stock_status,
                        "Issue Qty": max_can_issue,
                    })
                if low_stock_items:
                    st.warning("Store Stock Shortfall (cannot issue more than available stock): " + " | ".join(low_stock_items))

                df_bom_edit = pd.DataFrame(editor_rows)
                st.caption("Tick the BOM items to issue. **Issue Qty** cannot exceed **Store Stock** or **Required Qty**.")
                edited_bom = st.data_editor(
                    df_bom_edit,
                    use_container_width=True,
                    hide_index=True,
                    key=f"wo_iss_editor_{sel_wo}",
                    column_config={
                        "Tick": st.column_config.CheckboxColumn("Tick", default=True, help="Select item to issue"),
                        "Type": st.column_config.TextColumn("Type", disabled=True),
                        "Item Code": st.column_config.TextColumn("Item Code", disabled=True),
                        "Item Name": st.column_config.TextColumn("Item Name", disabled=True),
                        "UOM": st.column_config.TextColumn("UOM", disabled=True),
                        "BOM / Unit": st.column_config.NumberColumn("BOM / Unit", disabled=True),
                        "Required Qty": st.column_config.NumberColumn("Required Qty", disabled=True),
                        "Already Issued": st.column_config.NumberColumn("Already Issued", disabled=True),
                        "Balance Qty": st.column_config.NumberColumn("Balance Qty", disabled=True),
                        "Store Stock": st.column_config.NumberColumn("Store Stock", disabled=True),
                        "Max Allowed": st.column_config.NumberColumn("Max Allowed", disabled=True),
                        "Stock Status": st.column_config.TextColumn("Stock Status", disabled=True),
                        "Issue Qty": st.column_config.NumberColumn("Issue Qty", min_value=0.0, step=1.0),
                    },
                )
                c1, c2, c3 = st.columns(3)
                issued_date = c1.date_input("Issued_Date", value=date.today(), key="wo_iss_batch_date")
                store_keeper = c2.selectbox(
                    "Store_Keeper_Name (Employee Master)",
                    emp_opts,
                    index=default_sk_idx,
                    key="wo_iss_batch_keeper",
                )
                receiver_name = c3.selectbox(
                    "Receiver Name (Employee Master)",
                    ["-- Select Receiver --"] + emp_opts,
                    index=0,
                    key="wo_iss_batch_recv",
                )

                if st.button("Save Selected Material Issues", type="primary", use_container_width=True, key="wo_iss_batch_save"):
                    ticked = edited_bom[edited_bom["Tick"] == True].copy()
                    if ticked.empty:
                        st.error("Please tick at least one BOM item to issue.")
                    elif receiver_name == "-- Select Receiver --":
                        st.error("Please select **Receiver Name** from the Employee Master dropdown.")
                    else:
                        errors = []
                        valid_rows = []
                        for _, r in ticked.iterrows():
                            ic = str(r["Item Code"]).strip()
                            iq = float(r["Issue Qty"] or 0.0)
                            stk = float(r["Store Stock"] or 0.0)
                            mx = float(r["Max Allowed"] or 0.0)
                            if iq <= 0:
                                errors.append(f"{ic}: Issue Qty must be > 0")
                            elif iq > stk + 1e-6:
                                errors.append(f"{ic}: Insufficient Store Stock! Available: {stk:g}, Trying to issue: {iq:g}")
                            elif iq > mx + 1e-6:
                                errors.append(f"{ic}: {iq:g} exceeds Max Allowed {mx:g}")
                            else:
                                valid_rows.append((ic, iq))
                        if errors:
                            st.error("Blocked: " + " | ".join(errors))
                        else:
                            saved_cnt = 0
                            base_ts = int(time.time()) % 100000
                            for idx_r, (ic, iq) in enumerate(valid_rows, 1):
                                issue_id = f"ISS-{base_ts:05d}-{idx_r}"
                                row_data = {
                                    "Issue_ID": issue_id,
                                    "WO_ID": sel_wo,
                                    "Item_Code": ic,
                                    "Issued_Qty": str(iq),
                                    "Issued_Date": issued_date.strftime("%d/%m/%Y"),
                                    "Store_Keeper_Name": store_keeper.strip(),
                                    "Reciver Name": receiver_name.strip(),
                                }
                                res = push_row_to_google(tab_name, "add", row_data)
                                if res.get("ok"):
                                    deduct_store_stock_local(ic, iq)
                                    saved_cnt += 1
                            pull_sheet_to_store(tab_name, force_refresh=True)
                            if saved_cnt:
                                st.success(f"Saved {saved_cnt} Material Issue item(s) against {sel_wo}.")
                                st.rerun()
            else:
                st.warning(
                    f"No Sub-Assembly / Child Part BOM rows found for **{wo_info['part_number']}** in **BOM_Header + BOM_Details**. "
                    "Do NOT issue the finished parent part itself — either add its child BOM in **Design → BOM Explorer** or enter the exact **Child Item Code** manually below."
                )
                item_code_val = st.text_input("Item_Code", key="wo_iss_manual_item").strip()
                avail_manual_stock = max(0.0, stock_map.get(normalize_text_key(item_code_val), 0.0)) if item_code_val else 0.0
                prev_manual_issued = round(issued_totals.get(normalize_text_key(item_code_val), 0.0), 4) if item_code_val else 0.0
                rem_wo_balance = max(0.0, round(wo_info["target_qty"] - prev_manual_issued, 4))
                max_allowed = min(rem_wo_balance, avail_manual_stock) if avail_manual_stock > 0 else rem_wo_balance
                if item_code_val:
                    st.caption(
                        f"WO Target: **{wo_info['target_qty']:g}** | Already Issued: **{prev_manual_issued:g}** | "
                        f"Balance Allowed: **{rem_wo_balance:g}** | Store Stock: **{avail_manual_stock:g}**"
                    )
                if item_code_val and rem_wo_balance <= 0:
                    st.success(f"{item_code_val} is already 100% issued ({prev_manual_issued:g} / {wo_info['target_qty']:g}) for {sel_wo}.")
                with st.form("wo_material_issue_manual_form"):
                    c1, c2 = st.columns(2)
                    issue_id = c1.text_input("Issue_ID", value=f"ISS-{int(time.time()) % 100000:05d}")
                    issued_qty = c2.number_input(
                        f"Issued_Qty (Max Balance: {max_allowed:g})",
                        min_value=0.0,
                        max_value=max(0.0, max_allowed),
                        step=1.0,
                        value=min(1.0, max_allowed) if max_allowed > 0 else 0.0,
                    )
                    c3, c4 = st.columns(2)
                    issued_date = c3.date_input("Issued_Date", value=date.today())
                    store_keeper = c4.selectbox("Store_Keeper_Name (Employee Master)", emp_opts, index=default_sk_idx)
                    receiver_name = st.selectbox("Receiver Name (Employee Master)", ["-- Select Receiver --"] + emp_opts, index=0)
                    save_iss = st.form_submit_button("Save Entry", type="primary")
                if save_iss:
                    if not item_code_val:
                        st.error("Item_Code is required.")
                    elif rem_wo_balance <= 0:
                        st.error(f"Blocked! {item_code_val} already fully issued ({prev_manual_issued:g} / {wo_info['target_qty']:g}).")
                    elif issued_qty <= 0:
                        st.error("Issued_Qty must be greater than 0.")
                    elif issued_qty > rem_wo_balance + 1e-6:
                        st.error(f"Blocked! Cannot issue {issued_qty:g}. WO Target Balance is only **{rem_wo_balance:g}** (Target {wo_info['target_qty']:g} - Already Issued {prev_manual_issued:g}).")
                    elif receiver_name == "-- Select Receiver --":
                        st.error("Please select Receiver Name from the Employee Master dropdown.")
                    elif avail_manual_stock > 0 and issued_qty > avail_manual_stock + 1e-6:
                        st.error(f"Insufficient Store Stock! Available: {avail_manual_stock:g}, Trying to issue: {issued_qty:g}")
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
                            dest_lbl = "Assembly Stock" if normalize_text_key(item_code_val) == normalize_text_key(wo_info.get("part_number", "")) else "Machine Shop"
                            slip_html = _build_issue_slip_html(
                                issue_id.strip(), sel_wo, wo_info["motor_part_number_raw"],
                                [{"item_code": item_code_val, "item_name": item_code_val, "qty": f"{issued_qty:g}", "dest": dest_lbl}],
                                issued_date.strftime("%d/%m/%Y"), store_keeper.strip(), receiver_name.strip()
                            )
                            st.session_state["last_issue_slip_html"] = slip_html
                            st.session_state["last_issue_slip_id"] = issue_id.strip()
                            st.success(f"Issued {issued_qty:g} of {item_code_val} → {dest_lbl} against {sel_wo}.")
                            st.rerun()

def _expand_plan_process_range(part_procs: list, proc_from: str, proc_to: str) -> list:
    """Return ordered list of process names covered by (proc_from -> proc_to)."""
    pf = normalize_text_display(proc_from or "")
    pt = normalize_text_display(proc_to or "")
    if not pf and not pt:
        return []
    if not pt or normalize_text_key(pf) == normalize_text_key(pt):
        return [pf or pt]
    if not pf:
        return [pt]
    norm_list = [normalize_text_key(p) for p in part_procs]
    k_f = normalize_text_key(pf)
    k_t = normalize_text_key(pt)
    if k_f in norm_list and k_t in norm_list:
        i_f = norm_list.index(k_f)
        i_t = norm_list.index(k_t)
        lo, hi = (i_f, i_t) if i_f <= i_t else (i_t, i_f)
        return part_procs[lo : hi + 1]
    return [pf, pt]


def _get_planned_by_wo_part_proc(df_plan: pd.DataFrame) -> tuple:
    """Return (planned_qty_map, planned_machines_map, total_qty_by_wo_part).
    Keys:
      planned_qty_map[(wo_key, part_key, proc_key)] = float
      planned_machines_map[(wo_key, part_key, proc_key)] = set[str]
      total_qty_by_wo_part[(wo_key, part_key)] = float  (fallback when part has no Process_Master rows)
    """
    qty_map = {}
    mc_map = {}
    tot_map = {}
    if df_plan is None or df_plan.empty:
        return qty_map, mc_map, tot_map
    wo_c = _find_col(df_plan, ["work_order_no", "wo_id"])
    pn_c = _find_col(df_plan, ["part_number"])
    pf_c = _find_col(df_plan, ["process_name_from"])
    pt_c = _find_col(df_plan, ["process_name_to"])
    mc_c = _find_col(df_plan, ["machine_name"])
    pq_c = _find_col(df_plan, ["plan_qty"])
    if not (wo_c and pq_c):
        return qty_map, mc_map, tot_map

    proc_cache = {}
    for _, pr in df_plan.iterrows():
        wk = _lp_norm_key(pr.get(wo_c, ""))
        if not wk:
            continue
        pn_raw = normalize_text_display(pr.get(pn_c, "")) if pn_c else ""
        pk = _lp_norm_key(_extract_part_number(pn_raw)) if pn_raw else ""
        q = _safe_float(pr.get(pq_c, 0.0), 0.0)
        if q <= 0:
            continue
        tot_map[(wk, pk)] = tot_map.get((wk, pk), 0.0) + q
        if pk not in proc_cache:
            proc_cache[pk] = [p["process_name"] for p in _get_processes_for_part(pn_raw)] if pn_raw else []
        p_from = normalize_text_display(pr.get(pf_c, "")) if pf_c else ""
        p_to = normalize_text_display(pr.get(pt_c, "")) if pt_c else ""
        mc_nm = normalize_text_display(pr.get(mc_c, "")) if mc_c else ""
        covered = _expand_plan_process_range(proc_cache[pk], p_from, p_to)
        for pnm in covered:
            prk = _lp_norm_key(pnm)
            if not prk:
                continue
            key3 = (wk, pk, prk)
            qty_map[key3] = round(qty_map.get(key3, 0.0) + q, 4)
            if mc_nm:
                mc_map.setdefault(key3, set()).add(mc_nm)
    return qty_map, mc_map, tot_map


def render_production_plan_page(lookups: dict):
    tab_name = "Production_Plan"
    df_p = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_p, tab_name, lookups)
    render_color_legend()
    wo_rows_all = _get_wo_all_rows()

    tabs, headers = render_add_edit_tabs(tab_name, df_p, lookups)
    with tabs[0]:
        disp = prepare_display_dataframe(df_p, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Production Plan", disp, "Production_Plan", "Production_Plan", "dl_pp_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    if has_action("add") and headers:
        with tabs[1]:
            if not wo_rows_all:
                st.warning("Create a Work Order in Master Planning → Work Order Master first.")
            else:
                # Always ensure WO_Material_Issue is loaded in RAM (fixes false "waiting for Issue Slip" after refresh!)
                load_local_df("WO_Material_Issue", auto_pull_if_missing=True)
                planned_qty_map, planned_mc_map, planned_tot_map = _get_planned_by_wo_part_proc(df_p)

                # Filter Work Order + Part rows:
                # 1) Must have Material Issued (for its BOM items, max_buildable > 0; or WO has issue slip if no BOM)
                # 2) Must have at least ONE Process_Master step with Balance Qty > 0 (or target balance > 0 if no Process_Master rows)
                eligible_keys = []
                wo_item_map = {}
                wo_eval_cache = {}
                blocked_no_issue = []
                blocked_fully_planned = []

                for w_info in wo_rows_all:
                    w_id = w_info["wo_id"]
                    w_pn = w_info["part_number"]
                    wk = _lp_norm_key(w_id)
                    pk = _lp_norm_key(w_pn)
                    uniq_k = f"{w_id}||{w_pn}||{w_info.get('row_number', '')}"
                    issued_totals = get_wo_issued_totals(w_id)
                    total_issued = sum(float(v or 0.0) for v in issued_totals.values())
                    b_items = get_bom_items_for_part(w_pn)
                    mb, b_desc, r_rows = compute_wo_max_buildable_qty(w_id, w_pn, w_info["target_qty"])

                    lbl_short = f"{w_id} — {w_pn}"
                    if (total_issued <= 0) or (b_items and mb <= 0):
                        blocked_no_issue.append(lbl_short)
                        continue

                    part_proc_rows = _get_processes_for_part(w_pn)
                    if part_proc_rows:
                        proc_status_rows = []
                        pending_procs = []
                        for pr in part_proc_rows:
                            pr_nm = pr["process_name"]
                            prk = _lp_norm_key(pr_nm)
                            pl_q = planned_qty_map.get((wk, pk, prk), 0.0)
                            bal_q = max(0.0, round(w_info["target_qty"] - pl_q, 4))
                            mcs = ", ".join(sorted(planned_mc_map.get((wk, pk, prk), set()))) or "-"
                            if bal_q <= 0:
                                st_lbl = "PLANNED"
                            elif pl_q > 0:
                                st_lbl = "PARTIAL"
                                pending_procs.append((pr_nm, pl_q, bal_q))
                            else:
                                st_lbl = "PENDING"
                                pending_procs.append((pr_nm, pl_q, bal_q))
                            proc_status_rows.append({
                                "Seq": pr["seq_label"],
                                "Process Name": pr_nm,
                                "Target Qty": w_info["target_qty"],
                                "Planned Qty": pl_q,
                                "Balance Qty": bal_q,
                                "Planned Machine(s)": mcs,
                                "Status": st_lbl,
                            })
                        if not pending_procs:
                            blocked_fully_planned.append(lbl_short)
                            continue
                        eligible_keys.append(uniq_k)
                        wo_item_map[uniq_k] = w_info
                        wo_eval_cache[uniq_k] = (b_items, mb, b_desc, r_rows, proc_status_rows, pending_procs, part_proc_rows)
                    else:
                        ap = planned_tot_map.get((wk, pk), 0.0)
                        rem_tgt = max(0.0, round(w_info["target_qty"] - ap, 4))
                        cap_now = max(0.0, round(min(rem_tgt, mb - ap), 4)) if b_items else rem_tgt
                        if cap_now <= 0:
                            blocked_fully_planned.append(lbl_short)
                            continue
                        eligible_keys.append(uniq_k)
                        wo_item_map[uniq_k] = w_info
                        wo_eval_cache[uniq_k] = (b_items, mb, b_desc, r_rows, [], [], [])

                if blocked_no_issue or blocked_fully_planned:
                    msg_parts = []
                    if blocked_no_issue:
                        msg_parts.append(f"🔒 **{len(blocked_no_issue)} item(s) waiting for Issue Slip:** " + ", ".join(blocked_no_issue[:6]) + ("..." if len(blocked_no_issue) > 6 else ""))
                    if blocked_fully_planned:
                        msg_parts.append(f"✅ **{len(blocked_fully_planned)} item(s) fully planned (all processes):** " + ", ".join(blocked_fully_planned[:6]) + ("..." if len(blocked_fully_planned) > 6 else ""))
                    st.info(" | ".join(msg_parts))

                if not eligible_keys:
                    st.error("Production Plan Blocked: No issued Work Order items have remaining unplanned processes. Issue material in **Store → WO Material Issue** first.")
                else:
                    def _fmt_pp_wo_opt(k):
                        wi = wo_item_map[k]
                        _bi, _mb, _bd, _rr, ps_rows, pend_ps, _ppr = wo_eval_cache[k]
                        proc_tag = f" • Pending: {len(pend_ps)}/{len(ps_rows)} Proc" if ps_rows else ""
                        return f"{wi['wo_id']} — {wi['motor_part_number_raw']} (Target: {wi['target_qty']:g}{proc_tag})"

                    sel_wo_key = st.selectbox(
                        f"Work_Order_No (Issued & Pending Processes Only — {len(eligible_keys)} item(s))",
                        eligible_keys,
                        format_func=_fmt_pp_wo_opt,
                        key="pp_wo_sel",
                    )
                    wo_info = wo_item_map[sel_wo_key]
                    sel_wo = wo_info["wo_id"]
                    bom_items, max_buildable, bottleneck_desc, readiness_rows, proc_status_rows, pending_procs, part_proc_rows = wo_eval_cache[sel_wo_key]

                    if proc_status_rows:
                        st.markdown(
                            '<div style="background:#eff6ff;border:1.5px solid #93c5fd;border-left:5px solid #1d4ed8;border-radius:9px;padding:7px 12px;margin:4px 0 6px 0;font-size:0.81rem;font-weight:800;color:#1e3a8a;">'
                            '⚙️ Process-Wise Plan Tracker — Already planned processes are hidden from dropdown to avoid duplicates. '
                            'Plan remaining processes on another machine anytime; shopfloor <b>Actual Entry</b> runs sequentially!'
                            '</div>',
                            unsafe_allow_html=True,
                        )
                        st.dataframe(style_erp_dataframe(pd.DataFrame(proc_status_rows)), use_container_width=True, hide_index=True, height=min(240, 46 + 34 * len(proc_status_rows)))

                    if bom_items:
                        st.markdown(
                            f"""
                            <div style="background:linear-gradient(120deg,#1e293b,#1d4ed8,#059669);color:#fff;padding:11px 16px;border-radius:12px;margin:6px 0 8px 0;">
                                <div style="font-size:0.93rem;font-weight:800;">Material Readiness for {html.escape(str(sel_wo))} • {html.escape(str(wo_info['part_number']))}</div>
                                <div style="font-size:0.83rem;margin-top:3px;">WO Target: <strong>{wo_info['target_qty']:g}</strong> | Max Buildable (Issued BOM): <strong>{max_buildable:g}</strong> | Pending Processes: <strong>{len(pending_procs) if proc_status_rows else '-'}</strong></div>
                                <div style="font-size:0.76rem;opacity:0.92;margin-top:2px;">Bottleneck Child Part: {html.escape(bottleneck_desc)}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        if readiness_rows:
                            st.dataframe(pd.DataFrame(readiness_rows), use_container_width=True, hide_index=True, height=160)

                    # ONLY show unplanned/partial processes so the SAME process cannot be double-planned!
                    all_part_proc_names = [pr["process_name"] for pr in part_proc_rows]
                    if pending_procs:
                        avail_proc_opts = [p[0] for p in pending_procs]
                        bal_by_proc_key = {_lp_norm_key(p[0]): p[2] for p in pending_procs}
                    else:
                        avail_proc_opts = _get_process_list_options()
                        bal_by_proc_key = {}

                    machine_opts = _get_machine_code_name_options()
                    emp_opts = _get_employee_code_name_options()

                    wk_sel = _lp_norm_key(sel_wo)
                    pk_sel = _lp_norm_key(wo_info["part_number"])
                    max_build_cap = float(max_buildable) if bom_items else float(wo_info["target_qty"])

                    with st.form(f"pp_add_form_{wk_sel}_{pk_sel}"):
                        c1, c2 = st.columns(2)
                        plan_id = c1.text_input("Plan_ID", value=f"PP-{int(time.time()) % 1000:03d}/{_get_fy_suffix()}")
                        plan_date = c2.date_input("Date", value=date.today())
                        c3, c4 = st.columns(2)
                        part_no = c3.text_input("Part_Number", value=wo_info["part_number"], disabled=True)
                        part_name = c4.text_input("Part_Name", value=wo_info["part_name"], disabled=True)
                        c5, c6 = st.columns(2)
                        proc_from = c5.selectbox("Process_Name_From (Pending Only)", avail_proc_opts, index=0)
                        proc_to = c6.selectbox("Process_Name_To (Pending Only)", avail_proc_opts, index=0)
                        c7, c8 = st.columns(2)
                        machine = c7.selectbox("Machine_Name (Code - Machine Name)", machine_opts)
                        def_plan_qty = min(
                            max_build_cap,
                            bal_by_proc_key.get(_lp_norm_key(avail_proc_opts[0]), max_build_cap) if bal_by_proc_key else max_build_cap,
                        )
                        plan_qty = c8.number_input(
                            f"Plan_Qty (Max Buildable: {max_build_cap:g})",
                            min_value=0.0,
                            max_value=max(0.0, max_build_cap),
                            step=1.0,
                            value=max(0.0, def_plan_qty),
                        )
                        emp = st.selectbox("Planned_Employee (Code - Employee Name)", emp_opts)
                        save_pp = st.form_submit_button("Save Entry", type="primary")
                    if save_pp:
                        if plan_qty <= 0:
                            st.error("Plan_Qty must be greater than 0. Issue required child parts in Store → WO Material Issue first.")
                        elif bom_items and plan_qty > max_build_cap + 1e-6:
                            st.error(f"Blocked! Issued child materials only support **{max_build_cap:g}** unit(s). Bottleneck: {bottleneck_desc}")
                        else:
                            # Validate process sequence & duplicate block across full range [proc_from .. proc_to]
                            dup_err = ""
                            if all_part_proc_names:
                                norm_all = [_lp_norm_key(x) for x in all_part_proc_names]
                                kf = _lp_norm_key(proc_from)
                                kt = _lp_norm_key(proc_to)
                                if kf in norm_all and kt in norm_all and norm_all.index(kt) < norm_all.index(kf):
                                    dup_err = f"Invalid sequence order: **{proc_to}** comes before **{proc_from}** in Process_Master! Select From → To in order."
                                else:
                                    covered_check = _expand_plan_process_range(all_part_proc_names, proc_from, proc_to)
                                    for cp in covered_check:
                                        cpk = _lp_norm_key(cp)
                                        alr_q = planned_qty_map.get((wk_sel, pk_sel, cpk), 0.0)
                                        rem_q = max(0.0, round(wo_info["target_qty"] - alr_q, 4))
                                        if plan_qty > rem_q + 1e-6:
                                            mcs_txt = ", ".join(sorted(planned_mc_map.get((wk_sel, pk_sel, cpk), set()))) or "existing plan"
                                            dup_err = (
                                                f"Duplicate Process Blocked! **{cp}** for `{sel_wo} / {wo_info['part_number']}` "
                                                f"already has **{alr_q:g}** planned on **{mcs_txt}** (Balance left: **{rem_q:g}**)."
                                            )
                                            break
                            if dup_err:
                                st.error(dup_err)
                            else:
                                row_data = {
                                    "Plan_ID": plan_id.strip(),
                                    "Date": plan_date.strftime("%d/%m/%Y"),
                                    "Work_Order_No": sel_wo,
                                    "Part_Number": part_no,
                                    "Part_Name": part_name,
                                    "Process_Name_From": proc_from,
                                    (_find_col(df_p, ["process_name_to"]) or "Process_Name_TO"): proc_to,
                                    "Machine_Name": machine,
                                    "Planned_Employee": emp,
                                    "Plan_Qty": str(plan_qty),
                                    "Plan_Status (Normal/Contingency)": "Partial" if (bom_items and max_buildable < wo_info["target_qty"]) else "Normal",
                                    "Contingency_Reason": bottleneck_desc if (bom_items and max_buildable < wo_info["target_qty"]) else "",
                                }
                                res = push_row_to_google(tab_name, "add", row_data)
                                if res.get("ok"):
                                    st.success(f"Saved! {plan_id.strip()} planned ({proc_from} → {proc_to}, Qty {plan_qty:g}) on {machine}.")
                                    st.rerun()


def _build_plan_vs_actual_df(df_plan: pd.DataFrame, df_act: pd.DataFrame) -> pd.DataFrame:
    plan_agg = {}
    if not df_plan.empty:
        pid_c = _find_col(df_plan, ["plan_id"])
        wo_c = _find_col(df_plan, ["work_order_no", "wo_id"])
        pn_c = _find_col(df_plan, ["part_number"])
        nm_c = _find_col(df_plan, ["part_name"])
        pf_c = _find_col(df_plan, ["process_name_from"])
        pt_c = _find_col(df_plan, ["process_name_to"])
        mc_c = _find_col(df_plan, ["machine_name"])
        em_c = _find_col(df_plan, ["planned_employee"])
        pq_c = _find_col(df_plan, ["plan_qty"])
        for _, r in df_plan.iterrows():
            pid = normalize_text_display(r.get(pid_c, "")) if pid_c else ""
            wo = normalize_text_display(r.get(wo_c, "")) if wo_c else ""
            key = pid or f"{wo}|{normalize_text_display(r.get(pf_c, ''))}"
            if not key:
                continue
            rec = plan_agg.setdefault(key, {
                "Plan ID": pid or "-",
                "WO No": wo or "-",
                "Part Number": normalize_text_display(r.get(pn_c, "")) if pn_c else "-",
                "Part Name": normalize_text_display(r.get(nm_c, "")) if nm_c else "-",
                "Process From": normalize_text_display(r.get(pf_c, "")) if pf_c else "-",
                "Process To": normalize_text_display(r.get(pt_c, "")) if pt_c else "-",
                "Machine": normalize_text_display(r.get(mc_c, "")) if mc_c else "-",
                "Employee": normalize_text_display(r.get(em_c, "")) if em_c else "-",
                "Plan Qty": 0.0,
                "Actual Qty": 0.0,
                "Rejection Qty": 0.0,
            })
            rec["Plan Qty"] += _safe_float(r.get(pq_c, 0.0), 0.0) if pq_c else 0.0

    if not df_act.empty:
        pid_c = _find_col(df_act, ["plan_id"])
        wo_c = _find_col(df_act, ["work_order_no", "wo_id"])
        aq_c = _find_col(df_act, ["actual_qty", "qty"])
        rq_c = _find_col(df_act, ["rejection_qty", "rej_qty"])
        for _, r in df_act.iterrows():
            pid = normalize_text_display(r.get(pid_c, "")) if pid_c else ""
            wo = normalize_text_display(r.get(wo_c, "")) if wo_c else ""
            key = pid if pid in plan_agg else next((k for k, v in plan_agg.items() if wo and v["WO No"] == wo), pid or wo)
            rec = plan_agg.setdefault(key, {
                "Plan ID": pid or "-",
                "WO No": wo or "-",
                "Part Number": "-",
                "Part Name": "-",
                "Process From": "-",
                "Process To": "-",
                "Machine": "-",
                "Employee": "-",
                "Plan Qty": 0.0,
                "Actual Qty": 0.0,
                "Rejection Qty": 0.0,
            })
            rec["Actual Qty"] += _safe_float(r.get(aq_c, 0.0), 0.0) if aq_c else 0.0
            rec["Rejection Qty"] += _safe_float(r.get(rq_c, 0.0), 0.0) if rq_c else 0.0

    rows = []
    for i, rec in enumerate(plan_agg.values(), 1):
        p_q = rec["Plan Qty"]
        a_q = rec["Actual Qty"]
        r_q = rec["Rejection Qty"]
        var_q = a_q - p_q
        ach_pct = round((a_q / p_q) * 100, 1) if p_q > 0 else (100.0 if a_q > 0 else 0.0)
        status = "Achieved" if (p_q > 0 and a_q >= p_q) else ("Partial" if a_q > 0 else "Pending")
        rows.append({
            "Sl.No": i,
            "Plan ID": rec["Plan ID"],
            "WO No": rec["WO No"],
            "Part Number": rec["Part Number"],
            "Part Name": rec["Part Name"],
            "Process From": rec["Process From"],
            "Process To": rec["Process To"],
            "Machine": rec["Machine"],
            "Employee": rec["Employee"],
            "Plan Qty": p_q,
            "Actual Qty": a_q,
            "Variance": var_q,
            "Rejection Qty": r_q,
            "Achievement %": f"{ach_pct}%",
            "Status": status,
        })
    return pd.DataFrame(rows)


def render_production_actual_page(lookups: dict):
    tab_name = "Production_Actual"
    df_a = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_a, tab_name, lookups)
    render_color_legend()
    wo_map = _get_wo_records_map()
    df_p = load_local_df("Production_Plan", auto_pull_if_missing=True)

    headers = st.session_state.get(f"headers_{tab_name}") or pull_sheet_to_store(tab_name)[1]
    tab_labels = ["List / View", "Plan vs Actual Analysis"]
    if has_action("add") and headers:
        tab_labels.append("Add Record")
    if has_action("edit") and headers and not df_a.empty:
        tab_labels.append("Edit Record")
    tabs = st.tabs(tab_labels)

    with tabs[0]:
        disp = prepare_display_dataframe(df_a, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Production Actual", disp, "Production_Actual", "Production_Actual", "dl_pa_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    with tabs[1]:
        df_pva = _build_plan_vs_actual_df(df_p, df_a)
        if df_pva.empty:
            st.info("No Plan / Actual records available for analysis.")
        else:
            tot_p = df_pva["Plan Qty"].sum()
            tot_a = df_pva["Actual Qty"].sum()
            tot_r = df_pva["Rejection Qty"].sum()
            ach = round((tot_a / tot_p) * 100, 1) if tot_p > 0 else 0.0
            st.markdown(
                f'<div class="kpi-grid">'
                f'<div class="kpi-card kpi-blue"><div class="kpi-label">Total Plan Qty</div><div class="kpi-val">{tot_p:g}</div><div class="kpi-detail">Production_Plan</div></div>'
                f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Total Actual Qty</div><div class="kpi-val">{tot_a:g}</div><div class="kpi-detail">Achievement: {ach}%</div></div>'
                f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Total Rejection</div><div class="kpi-val">{tot_r:g}</div><div class="kpi-detail">Scrap / Rework</div></div>'
                f'<div class="kpi-card kpi-amber"><div class="kpi-label">Net Variance</div><div class="kpi-val">{(tot_a - tot_p):+g}</div><div class="kpi-detail">Actual - Plan</div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            if has_action("export"):
                _download_table_button("Export Plan vs Actual", df_pva, "Plan_vs_Actual", "Plan_vs_Actual_Analysis", "dl_pva_xlsx")
            st.dataframe(style_erp_dataframe(df_pva), use_container_width=True, hide_index=True, height=380)

    t_idx = 2
    if has_action("add") and headers:
        with tabs[t_idx]:
            if not wo_map:
                st.warning("No Work Orders available.")
            else:
                # Aggregate logged Actual + Rejection per Plan_ID
                logged_by_plan = {}
                if not df_a.empty:
                    a_pid_c0 = _find_col(df_a, ["plan_id"])
                    a_act_c0 = _find_col(df_a, ["actual_qty"])
                    a_rej_c0 = _find_col(df_a, ["rejection_qty"])
                    if a_pid_c0:
                        for _, ar0 in df_a.iterrows():
                            pk0 = normalize_text_key(ar0.get(a_pid_c0, ""))
                            if pk0:
                                tot0 = (
                                    (_safe_float(ar0.get(a_act_c0, 0.0), 0.0) if a_act_c0 else 0.0)
                                    + (_safe_float(ar0.get(a_rej_c0, 0.0), 0.0) if a_rej_c0 else 0.0)
                                )
                                logged_by_plan[pk0] = logged_by_plan.get(pk0, 0.0) + tot0

                # Build pending plans grouped by Work Order (Actual + Reject < Plan_Qty ONLY)
                pending_plans_by_wo = {}
                completed_plan_count = 0
                if not df_p.empty:
                    pid_c = _find_col(df_p, ["plan_id"])
                    wo_c = _find_col(df_p, ["work_order_no", "wo_id"])
                    pq_c = _find_col(df_p, ["plan_qty"])
                    mc_c = _find_col(df_p, ["machine_name"])
                    pn_c = _find_col(df_p, ["part_number"])
                    nm_c = _find_col(df_p, ["part_name"])
                    pf_c = _find_col(df_p, ["process_name_from"])
                    pt_c = _find_col(df_p, ["process_name_to"])
                    if pid_c:
                        for _, r in df_p.iterrows():
                            pv = normalize_text_display(r.get(pid_c, ""))
                            if not pv:
                                continue
                            w_raw = normalize_text_display(r.get(wo_c, "")) if wo_c else ""
                            w_match = next((k for k in wo_map.keys() if normalize_text_key(k) == normalize_text_key(w_raw)), w_raw)
                            if not w_match or w_match not in wo_map:
                                continue
                            w_info_tmp = wo_map[w_match]
                            p_qty_tmp = _safe_float(r.get(pq_c, 0.0), 0.0) if pq_c else w_info_tmp["target_qty"]
                            done_tmp = logged_by_plan.get(normalize_text_key(pv), 0.0)
                            if round(p_qty_tmp - done_tmp, 4) <= 0:
                                completed_plan_count += 1
                                continue
                            _pf_raw = normalize_text_display(r.get(pf_c, "")) if pf_c else ""
                            _pt_raw = normalize_text_display(r.get(pt_c, "")) if pt_c else ""
                            pending_plans_by_wo.setdefault(w_match, {})[pv] = {
                                "plan_qty": p_qty_tmp,
                                "machine": normalize_text_display(r.get(mc_c, "")) if mc_c else "-",
                                "part_no": normalize_text_display(r.get(pn_c, "")) if pn_c else w_info_tmp["part_number"],
                                "part_name": normalize_text_display(r.get(nm_c, "")) if nm_c else w_info_tmp["part_name"],
                                "proc_from": _pf_raw,
                                "proc_to": _pt_raw,
                                "process": _lp_format_process(_pf_raw, _pt_raw) or "-",
                            }

                if completed_plan_count > 0:
                    st.info(f"✅ **{completed_plan_count} completed Plan(s)** hidden automatically so only pending plans show.")

                eligible_actual_wos = list(pending_plans_by_wo.keys())
                if not eligible_actual_wos:
                    st.success("All Production Plans are completed (or no pending Production Plan exists yet). Create a Production Plan first.")
                else:
                    sel_wo = st.selectbox("Select Work Order (Pending Plan Only)", eligible_actual_wos, key="pa_wo_sel")
                    wo_info = wo_map[sel_wo]
                    plan_records = pending_plans_by_wo.get(sel_wo, {})
                    if not plan_records:
                        st.warning("No pending Production_Plan found for this Work Order.")
                    else:
                        plan_id_sel = st.selectbox(
                            "Select Plan_ID (Pending Only)",
                            list(plan_records.keys()),
                            format_func=lambda pid: f"{pid} — {plan_records[pid]['part_no']} | {plan_records[pid]['process']} | {plan_records[pid]['machine']}",
                            key=f"pa_plan_sel_{sel_wo}",
                        )
                        p_info = plan_records[plan_id_sel]

                        # STRICT SEQUENTIAL PROCESS CHECK (Machine 2 actual ONLY after Machine 1 actual is logged!)
                        seq_block_msg = ""
                        seq_max_cap = None
                        try:
                            _part_procs_seq = _get_processes_for_part(p_info["part_no"])
                            _p_names_seq = [pr["process_name"] for pr in _part_procs_seq]
                            _norm_seq = [_lp_norm_key(x) for x in _p_names_seq]
                            _cur_pf_k = _lp_norm_key(p_info.get("proc_from", ""))
                            if _cur_pf_k and _norm_seq and _cur_pf_k in _norm_seq:
                                _cur_idx = _norm_seq.index(_cur_pf_k)
                                if _cur_idx > 0:
                                    # Build actual good qty completed per (WO, Part, Process)
                                    _done_by_proc = {}
                                    if not df_p.empty and not df_a.empty:
                                        _p_pid_c = _find_col(df_p, ["plan_id"])
                                        _p_wo_c = _find_col(df_p, ["work_order_no", "wo_id"])
                                        _p_pn_c = _find_col(df_p, ["part_number"])
                                        _p_pf_c = _find_col(df_p, ["process_name_from"])
                                        _p_pt_c = _find_col(df_p, ["process_name_to"])
                                        _a_pid_c2 = _find_col(df_a, ["plan_id"])
                                        _a_act_c2 = _find_col(df_a, ["actual_qty"])
                                        _a_rej_c2 = _find_col(df_a, ["rejection_qty"])
                                        if _p_pid_c and _a_pid_c2 and _a_act_c2:
                                            _act_by_pid = {}
                                            for _, _ar2 in df_a.iterrows():
                                                _apk = normalize_text_key(_ar2.get(_a_pid_c2, ""))
                                                if _apk:
                                                    _act_by_pid[_apk] = _act_by_pid.get(_apk, 0.0) + _safe_float(_ar2.get(_a_act_c2, 0.0), 0.0)
                                            _wk_cur = _lp_norm_key(sel_wo)
                                            _pk_cur = _lp_norm_key(_extract_part_number(p_info["part_no"]))
                                            for _, _pr2 in df_p.iterrows():
                                                if _p_wo_c and _lp_norm_key(_pr2.get(_p_wo_c, "")) != _wk_cur:
                                                    continue
                                                if _p_pn_c and _lp_norm_key(_extract_part_number(str(_pr2.get(_p_pn_c, "")))) != _pk_cur:
                                                    continue
                                                _ppk = normalize_text_key(_pr2.get(_p_pid_c, ""))
                                                _aq2 = _act_by_pid.get(_ppk, 0.0)
                                                if _aq2 <= 0:
                                                    continue
                                                _cov2 = _expand_plan_process_range(
                                                    _p_names_seq,
                                                    normalize_text_display(_pr2.get(_p_pf_c, "")) if _p_pf_c else "",
                                                    normalize_text_display(_pr2.get(_p_pt_c, "")) if _p_pt_c else "",
                                                )
                                                for _cnm in _cov2:
                                                    _ck = _lp_norm_key(_cnm)
                                                    _done_by_proc[_ck] = _done_by_proc.get(_ck, 0.0) + _aq2
                                    _prev_proc_nm = _p_names_seq[_cur_idx - 1]
                                    _prev_seq_lbl = _part_procs_seq[_cur_idx - 1]["seq_label"]
                                    _cur_seq_lbl = _part_procs_seq[_cur_idx]["seq_label"]
                                    _prev_done = _done_by_proc.get(_lp_norm_key(_prev_proc_nm), 0.0)
                                    _cur_done_total = _done_by_proc.get(_cur_pf_k, 0.0)
                                    _avail_from_prev = max(0.0, round(_prev_done - _cur_done_total, 4))
                                    if _prev_done <= 0:
                                        seq_block_msg = (
                                            f"⛔ Previous Process Entry Required! Enter **Actual Qty** for "
                                            f"**Seq {_prev_seq_lbl}: {_prev_proc_nm}** first before logging **Seq {_cur_seq_lbl}: {p_info.get('proc_from', '')}**."
                                        )
                                    elif _avail_from_prev <= 0:
                                        seq_block_msg = (
                                            f"⛔ Waiting for Previous Process Output! **Seq {_prev_seq_lbl}: {_prev_proc_nm}** completed qty is **{_prev_done:g}** "
                                            f"(already transferred **{_cur_done_total:g}** to this process). Log more actual in **{_prev_proc_nm}** first."
                                        )
                                    else:
                                        seq_max_cap = _avail_from_prev
                        except Exception:
                            pass
                        # Compute already logged Actual + Rejection against this Plan_ID
                        prev_act = 0.0
                        prev_rej = 0.0
                        if not df_a.empty:
                            a_pid_c = _find_col(df_a, ["plan_id"])
                            a_act_c = _find_col(df_a, ["actual_qty"])
                            a_rej_c = _find_col(df_a, ["rejection_qty"])
                            if a_pid_c:
                                p_key = normalize_text_key(plan_id_sel)
                                for _, ar in df_a.iterrows():
                                    if normalize_text_key(ar.get(a_pid_c, "")) == p_key:
                                        prev_act += _safe_float(ar.get(a_act_c, 0.0), 0.0) if a_act_c else 0.0
                                        prev_rej += _safe_float(ar.get(a_rej_c, 0.0), 0.0) if a_rej_c else 0.0
                        plan_qty_val = float(p_info["plan_qty"])
                        remaining_qty = max(0.0, round(plan_qty_val - prev_act - prev_rej, 4))
                        st.markdown(
                            f"""
                            <div style="background:linear-gradient(120deg,#0f172a,#1d4ed8,#059669);color:#fff;padding:12px 16px;border-radius:12px;margin-bottom:10px;">
                                <div style="font-size:0.95rem;font-weight:800;">{html.escape(str(plan_id_sel))} • {html.escape(str(p_info['machine']))}</div>
                                <div style="font-size:0.83rem;opacity:0.94;">Item: <strong>{html.escape(str(p_info['part_name']))}</strong> • Process: <strong>{html.escape(str(p_info['process']))}</strong></div>
                                <div style="font-size:0.84rem;margin-top:4px;">Plan: <strong>{plan_qty_val:g}</strong> | Done Actual: <strong>{prev_act:g}</strong> | Reject: <strong>{prev_rej:g}</strong> | Remaining Allowed: <strong>{remaining_qty:g}</strong></div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        if remaining_qty <= 0:
                            st.success(f"Plan {plan_id_sel} is already 100% logged ({prev_act:g} Actual + {prev_rej:g} Reject = {plan_qty_val:g}). Extra entry blocked.")
                        elif seq_block_msg:
                            st.error(seq_block_msg)
                        else:
                            if seq_max_cap is not None:
                                remaining_qty = min(remaining_qty, seq_max_cap)
                                st.info(f"ℹ️ Previous process ready — You can log up to **{remaining_qty:g}** unit(s) now (matches previous process completed qty).")
                            with st.form("pa_add_form"):
                                c1, c2 = st.columns(2)
                                act_id = c1.text_input("Actual_ID", value=f"ACT-{int(time.time()) % 100000:05d}")
                                act_date = c2.date_input("Date", value=date.today())
                                c3, c4 = st.columns(2)
                                actual_qty = c3.number_input(
                                    f"Actual_Qty (Good Qty • Max {remaining_qty:g})",
                                    min_value=0.0,
                                    max_value=remaining_qty,
                                    step=1.0,
                                    value=min(1.0, remaining_qty),
                                )
                                rej_qty = c4.number_input(
                                    f"Rejection_Qty (Reject Qty • Max {remaining_qty:g})",
                                    min_value=0.0,
                                    max_value=remaining_qty,
                                    step=1.0,
                                    value=0.0,
                                )
                                c5, c6 = st.columns(2)
                                gap_reason = c5.text_input("Rejection / Gap Reason", placeholder="Optional if no rejection")
                                logged_by = c6.selectbox("Logged_By (Code - Employee Name)", _get_employee_code_name_options())
                                save_pa = st.form_submit_button("Save Production Actual", type="primary")
                            if save_pa:
                                entered_total = float(actual_qty) + float(rej_qty)
                                if entered_total <= 0:
                                    st.error("Enter Actual_Qty or Rejection_Qty greater than 0.")
                                elif entered_total > remaining_qty + 1e-6:
                                    st.error(
                                        f"Blocked! Total (Actual {actual_qty:g} + Reject {rej_qty:g} = {entered_total:g}) "
                                        f"exceeds Remaining Plan Qty ({remaining_qty:g}). Extra quantity entry is not allowed."
                                    )
                                else:
                                    shortage = max(0.0, round(remaining_qty - entered_total, 4))
                                    gap_pct = round(((plan_qty_val - (prev_act + actual_qty)) / plan_qty_val) * 100.0, 1) if plan_qty_val > 0 else 0.0
                                    perf_status = "Achieved" if (prev_act + actual_qty) >= plan_qty_val else ("Rejected" if actual_qty == 0 and rej_qty > 0 else "Partial")
                                    row_data = {
                                        "Actual_ID": act_id.strip(),
                                        "Date": act_date.strftime("%d/%m/%Y"),
                                        "Plan_ID": plan_id_sel,
                                        "Work_Order_No": sel_wo,
                                        "Part_Number": p_info["part_no"],
                                        "Part_Name": p_info["part_name"],
                                        "Plan_Qty": str(plan_qty_val),
                                        "Actual_Qty": str(actual_qty),
                                        "Rejection_Qty": str(rej_qty),
                                        "Shortage_Qty": str(shortage),
                                        "Gap_Percentage": f"{gap_pct}%",
                                        "Performance_Status": perf_status,
                                        "Gap_Reason": gap_reason.strip(),
                                        "Logged_By": logged_by.strip(),
                                        "Entry_Time": datetime.now(IST_TZ).strftime("%I:%M %p"),
                                    }
                                    res = push_row_to_google(tab_name, "add", row_data)
                                    if res.get("ok"):
                                        pull_sheet_to_store(tab_name, force_refresh=True)
                                        sync_wo_status_to_sheet_and_mem(sel_wo)
                                        st.success(f"Saved {actual_qty:g} Actual + {rej_qty:g} Reject for {plan_id_sel}.")
                                        st.rerun()
        t_idx += 1

    if has_action("edit") and headers and not df_a.empty:
        with tabs[t_idx]:
            chosen_id = st.selectbox("Select Sl.No", df_a["id"].tolist(), key=f"edit_id_{tab_name}")
            row_idx = df_a.index[df_a["id"] == chosen_id][0]
            upd_row = {}
            cols_ui = st.columns(2)
            for hi, hn in enumerate(headers):
                if str(hn).strip():
                    cdb = to_col_name(hn, hi)
                    upd_row[hn] = cols_ui[hi % 2].text_input(hn, value=str(df_a.loc[row_idx, cdb]) if cdb in df_a.columns else "", key=f"ed_{tab_name}_{chosen_id}_{hn}")
            if st.button("Update Entry", type="primary", key=f"upd_{tab_name}"):
                r = push_row_to_google(tab_name, "update", upd_row, row_number=int(row_idx) + 2)
                if r.get("ok"):
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    st.rerun()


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
    if h2.button("⬅ Prev", key=f"{state_key}_prev", disabled=(idx <= 0), use_container_width=True):
        st.session_state[state_key] = idx - 1
        if state_key == "so_detail_idx":
            st.session_state["so_tbl_ver"] = int(st.session_state.get("so_tbl_ver", 0)) + 1
            st.session_state["_so_last_tbl_sel"] = None
        st.rerun()
    if h3.button("Next ➡", key=f"{state_key}_next", disabled=(idx >= len(df_records) - 1), use_container_width=True):
        st.session_state[state_key] = idx + 1
        if state_key == "so_detail_idx":
            st.session_state["so_tbl_ver"] = int(st.session_state.get("so_tbl_ver", 0)) + 1
            st.session_state["_so_last_tbl_sel"] = None
        st.rerun()
    if h4.button("Hide / Close", key=f"{state_key}_close", type="primary", use_container_width=True):
        st.session_state[state_key] = None
        if state_key == "so_detail_idx":
            st.session_state["so_tbl_ver"] = int(st.session_state.get("so_tbl_ver", 0)) + 1
            st.session_state["_so_last_tbl_sel"] = None
        st.rerun()
    cells_html = [f'<div class="detail-cell"><div class="detail-cell-lbl">{escape(str(col_lbl))}</div><div class="detail-cell-val">{escape(normalize_text_display(val) or "-")}</div></div>' for col_lbl, val in disp_row.items() if not str(col_lbl).startswith("_") and "shortage items" not in str(col_lbl).lower()]
    st.markdown(f'<div class="detail-grid">{"".join(cells_html)}</div>', unsafe_allow_html=True)

    sh_col = next((c for c in df_records.columns if "shortage" in c and "item" in c), None)
    if sh_col:
        entries = split_shortage_entries(row.get(sh_col, ""))
        if entries:
            st.markdown('<div class="screen-heading">Shortage Material Breakdown for this Sale Order</div>', unsafe_allow_html=True)
            df_so_sh = pd.DataFrame([
                {
                    "Sl.No": i,
                    "Item Code": ent["item_code"],
                    "Shortage Material": ent["item_desc"],
                    "Shortage Qty (Nos)": int(round(ent["qty_nos"])) if ent["qty_nos"] > 0 else "",
                }
                for i, ent in enumerate(entries, 1)
            ])
            st.dataframe(style_erp_dataframe(df_so_sh), use_container_width=True, hide_index=True, height=min(240, 42 + 35 * len(df_so_sh)))

    del_dt_txt = str(disp_row.get("Customer Delivery Date", disp_row.get("Delivery Date", "-")))
    so_status_txt = str(disp_row.get("Overall Status", disp_row.get("Sale Order Status", "-")))
    motor_txt = str(disp_row.get("Motor Name", "-"))
    qty_txt = str(disp_row.get("Order Qty", "-"))
    sh_summary = f"{len(split_shortage_entries(row.get(sh_col, '')))} material shortage item(s) pending." if (sh_col and split_shortage_entries(row.get(sh_col, ""))) else "No material shortage — ready for execution."
    wa_msg = (
        f"KALPANA ENGINEERING WORKS — Order Status Update\n"
        f"SO Number: {so_no}\n"
        f"Customer: {cust_n}\n"
        f"Item: {motor_txt} (Qty: {qty_txt})\n"
        f"Delivery Date: {del_dt_txt}\n"
        f"Status: {so_status_txt}\n"
        f"Note: {sh_summary}"
    )
    with st.expander("💬 1-Click WhatsApp / Email Status Message (Copy & Send)", expanded=False):
        st.code(wa_msg, language=None)
    st.markdown("</div>", unsafe_allow_html=True)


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


def _find_month_column(df: pd.DataFrame, month_num: int):
    full_m, short_m = py_cal.month_name[month_num].lower(), py_cal.month_abbr[month_num].lower()
    return next((c for c in df.columns if str(c).strip().lower() in (full_m, short_m) or str(c).strip().lower().startswith(short_m + "_")), None)


def _classify_delivery_state(del_dt: date, status_str: str, today_dt: date) -> str:
    up = normalize_text_display(status_str).upper()
    if any(k in up for k in ("CLOSE", "CLOSED", "COMPLETED", "DISPATCHED", "DELIVERED")):
        return "completed"
    return "crossed" if (del_dt and del_dt < today_dt) else "upcoming"


def _sync_customer_complaint_counts_from_nc(df_qo: pd.DataFrame) -> pd.DataFrame:
    df_nc = load_local_df("Customer NC Register", auto_pull_if_missing=True)
    if df_nc.empty or df_qo.empty:
        return df_qo
    date_cols = [c for c in df_nc.columns if "date" in str(c).lower()]
    pref_cols = [c for c in date_cols if "complaint" in str(c).lower()] + [c for c in date_cols if "complaint" not in str(c).lower()]
    counts = {}
    for _, r in df_nc.iterrows():
        parsed_dt = next((try_parse_date(str(r.get(dc, ""))) for dc in pref_cols if try_parse_date(str(r.get(dc, "")))), None)
        if parsed_dt:
            key = (str(parsed_dt.year), parsed_dt.month)
            counts[key] = counts.get(key, 0) + 1
    if not counts:
        return df_qo
    tsk_c = next((c for c in df_qo.columns if "task_name" in c or "objective" in c), None)
    yr_c = next((c for c in df_qo.columns if c == "year" or c.endswith("_year")), None)
    ytd_c = next((c for c in df_qo.columns if "ytd" in c), None)
    st_c = next((c for c in df_qo.columns if "status" in c), None)
    if not tsk_c:
        return df_qo
    out = df_qo.copy()
    m_cols = {m: _find_month_column(out, m) for m in range(1, 13)}
    for idx, row in out.iterrows():
        if normalize_text_key(row.get(tsk_c, "")) != "customer complaint":
            continue
        yr_val = normalize_text_display(row.get(yr_c, "")) if yr_c else str(date.today().year)
        month_vals, total_yr_complaints = [], 0
        for m in range(1, 13):
            mc = m_cols.get(m)
            if not mc:
                continue
            cnt = counts.get((yr_val, m))
            if cnt is not None:
                out.at[idx, mc] = str(cnt)
                month_vals.append(float(cnt))
                total_yr_complaints += cnt
            else:
                existing = normalize_text_display(row.get(mc, ""))
                if existing not in ("", "-"):
                    try:
                        fv = float(existing)
                        month_vals.append(fv)
                        total_yr_complaints += int(fv)
                    except ValueError:
                        pass
        if ytd_c and month_vals:
            out.at[idx, ytd_c] = f"{sum(month_vals) / len(month_vals):.1f}"
        if st_c and month_vals:
            out.at[idx, st_c] = "Not Achieved" if total_yr_complaints > 0 else "Achieved"
    return out


def _ensure_customer_complaint_objective(df_qo_src: pd.DataFrame) -> pd.DataFrame:
    cur_year = str(date.today().year)
    defaults = [
        {"year": "2025", "record_id": "QOH-2025-CC", "objective_key": "CC-2025", "task_name": "Customer Complaint", "department": "Quality Assurance", "target_plan": "0 Number per Month", "responsible_person": "SATHIS KUMAR .M", "status": "-"},
        {"year": "2026", "record_id": "QOH-2026-CC", "objective_key": "CC-2026", "task_name": "Customer Complaint", "department": "Quality Assurance", "target_plan": "0 Number per Month", "responsible_person": "SATHIS KUMAR .M", "status": "Achieved"},
        {"year": "2027", "record_id": "QOH-2027-CC", "objective_key": "CC-2027", "task_name": "Customer Complaint", "department": "Quality Assurance", "target_plan": "0 Number per Month", "responsible_person": "SATHIS KUMAR .M", "status": "-"},
    ]
    if df_qo_src.empty:
        base_cols = ["id", "year", "record_id", "objective_key", "task_name", "department", "target_plan", "responsible_person", "status"] + [py_cal.month_abbr[m].lower() for m in range(1, 13)] + ["ytd_avg"]
        rows = [{"id": str(i), **d, **{py_cal.month_abbr[m].lower(): "-" for m in range(1, 13)}, "ytd_avg": "-"} for i, d in enumerate(defaults, 1)]
        return _sync_customer_complaint_counts_from_nc(pd.DataFrame(rows, columns=base_cols))
    tsk_c = next((c for c in df_qo_src.columns if "task_name" in c or "objective" in c), None)
    yr_c = next((c for c in df_qo_src.columns if c == "year" or c.endswith("_year")), None)
    out = df_qo_src.copy()
    existing_pairs = {(normalize_text_key(r.get(tsk_c, "")), normalize_text_display(r.get(yr_c, "")) if yr_c else cur_year) for _, r in out.iterrows()} if tsk_c else set()
    added = []
    for d in defaults:
        if ("customer complaint", d["year"]) not in existing_pairs:
            new_r = {c: "" for c in out.columns}
            new_r["id"] = str(len(out) + len(added) + 1)
            for k, v in d.items():
                match_col = next((c for c in out.columns if c == k or c.endswith("_" + k)), None)
                if match_col:
                    new_r[match_col] = v
            added.append(new_r)
    if added:
        out = pd.concat([out, pd.DataFrame(added)], ignore_index=True)
    return _sync_customer_complaint_counts_from_nc(out)


def _build_ontime_delivery_customer_summary(lookups: dict) -> tuple:
    today_dt = date.today()
    sources = []
    for tab in ("Live_Tracking", "SO_Master", "Invoice_Master"):
        df_t = load_local_df(tab, auto_pull_if_missing=False)
        if not df_t.empty:
            sources.append((tab, apply_customer_name_mapping(df_t, lookups)))

    if not sources:
        return pd.DataFrame(), pd.DataFrame()

    rows = []
    for tab, df_t in sources:
        cust_c = next((c for c in df_t.columns if "customer" in c and "name" in c), None) or next((c for c in df_t.columns if "customer" in c), None)
        so_c = next((c for c in df_t.columns if "so_number" in c or "so_no" in c or "sale_order" in c or "invoice_no" in c), None)
        del_c = next((c for c in df_t.columns if "delivery" in c and "date" in c), None) or next((c for c in df_t.columns if "due" in c and "date" in c), None)
        st_c = "overall_status" if "overall_status" in df_t.columns else next((c for c in df_t.columns if "status" in c), None)
        if not cust_c and not del_c:
            continue
        for _, r in df_t.iterrows():
            cust = normalize_text_display(r.get(cust_c, "")) if cust_c else "Unknown Customer"
            if not cust:
                cust = "Unknown Customer"
            so_no = normalize_text_display(r.get(so_c, "-")) if so_c else "-"
            del_raw = normalize_text_display(r.get(del_c, "")) if del_c else ""
            st_val = normalize_text_display(r.get(st_c, "-")) if st_c else "-"
            st_up = st_val.upper()
            is_closed = any(k in st_up for k in ("CLOSE", "CLOSED", "COMPLETED", "DISPATCHED", "DELIVERED"))
            cat_code, _, _ = classify_delivery_3_categories(del_raw, today_dt)
            if is_closed:
                bucket = "Closed / Dispatched"
            elif cat_code == "CROSSED":
                bucket = "Date Crossed (Overdue)"
            elif cat_code == "WITHIN_7_DAYS":
                bucket = "Within 7 Days (Urgent)"
            elif cat_code == "UPCOMING":
                bucket = "Upcoming (On-Track)"
            else:
                bucket = "No Date"
            rows.append({
                "Source": tab,
                "Customer Name": cust,
                "Order / Doc No": so_no,
                "Delivery Date": del_raw or "-",
                "Status": st_val,
                "Delivery Bucket": bucket,
                "_is_closed": is_closed,
                "_is_crossed": (not is_closed and cat_code == "CROSSED"),
                "_is_ontime": (is_closed or cat_code in ("WITHIN_7_DAYS", "UPCOMING")),
            })

    if not rows:
        return pd.DataFrame(), pd.DataFrame()

    df_detail = pd.DataFrame(rows)
    prio = {"Live_Tracking": 0, "SO_Master": 1, "Invoice_Master": 2}
    df_detail["_p"] = df_detail["Source"].map(lambda s: prio.get(s, 9))
    df_detail = df_detail.sort_values(["_p", "Customer Name"]).drop(columns=["_p"])
    if "Order / Doc No" in df_detail.columns:
        non_dash = df_detail[df_detail["Order / Doc No"] != "-"].drop_duplicates(subset=["Customer Name", "Order / Doc No"], keep="first")
        dash_rows = df_detail[df_detail["Order / Doc No"] == "-"]
        df_detail = pd.concat([non_dash, dash_rows], ignore_index=True)

    summary_rows = []
    for cust, grp in df_detail.groupby("Customer Name", sort=True):
        tot = len(grp)
        closed_n = int(grp["_is_closed"].sum())
        crossed_n = int(grp["_is_crossed"].sum())
        ontime_n = int(grp["_is_ontime"].sum())
        pct = round((ontime_n / tot) * 100, 1) if tot else 0.0
        summary_rows.append({
            "Customer Name": cust,
            "Total Orders": tot,
            "On-Time / Tracked": ontime_n,
            "Closed / Dispatched": closed_n,
            "Date Crossed (Overdue)": crossed_n,
            "On-Time %": f"{pct}%",
        })

    df_summary = pd.DataFrame(summary_rows)
    if not df_summary.empty:
        df_summary = df_summary.sort_values(["Date Crossed (Overdue)", "Total Orders"], ascending=[False, False]).reset_index(drop=True)
        df_summary.insert(0, "Sl.No", range(1, len(df_summary) + 1))

    disp_detail = df_detail.drop(columns=["_is_closed", "_is_crossed", "_is_ontime"]).reset_index(drop=True)
    disp_detail.insert(0, "Sl.No", range(1, len(disp_detail) + 1))
    return df_summary, disp_detail


def _render_qo_drilldown_drawer(qo_row: dict, lookups: dict, qo_source_name: str):
    task_name = normalize_text_display(qo_row.get("task_name", "Quality Objective"))
    dept_name = normalize_text_display(qo_row.get("department", "-"))
    year_val = normalize_text_display(qo_row.get("year", "-"))
    target_val = normalize_text_display(qo_row.get("target_plan", "-"))
    owner_val = normalize_text_display(qo_row.get("responsible_person", "-"))
    status_val = normalize_text_display(qo_row.get("status", "-"))
    ytd_val = normalize_text_display(qo_row.get("ytd_avg", "-"))
    t_key = normalize_text_key(task_name)

    st.markdown('<div class="qo-drill-drawer">', unsafe_allow_html=True)
    h1, h2 = st.columns([6.8, 1.4])
    h1.markdown(
        f'<div style="font-size:0.98rem;font-weight:900;color:#0f172a;">'
        f'Objective Details: {escape(task_name)} <span class="badge-blue">{escape(dept_name)}</span></div>'
        f'<div class="qo-drill-sub">Year: {escape(year_val)} &bull; Target: {escape(target_val)} &bull; Owner: {escape(owner_val)} &bull; Status: {escape(status_val)} &bull; YTD Avg: {escape(ytd_val)}</div>',
        unsafe_allow_html=True,
    )
    h2.markdown("<div style='padding-top:4px;'></div>", unsafe_allow_html=True)
    if h2.button("Close", key="qo_drill_close_btn", type="primary", use_container_width=True):
        st.session_state["ov_qo_selected_key"] = None
        st.session_state["ov_qo_table_sel_reset"] = int(st.session_state.get("ov_qo_table_sel_reset", 0)) + 1
        st.rerun()

    month_pairs = [(py_cal.month_abbr[m], normalize_text_display(qo_row.get(py_cal.month_abbr[m].lower(), "-")) or "-") for m in range(1, 13)]
    st.markdown(
        '<div class="detail-grid" style="margin-top:8px;">'
        + "".join(f'<div class="detail-cell"><div class="detail-cell-lbl">{lbl}</div><div class="detail-cell-val">{escape(val)}</div></div>' for lbl, val in month_pairs)
        + "</div>",
        unsafe_allow_html=True,
    )

    if "on time delivery" in t_key or "otd" in t_key:
        st.markdown('<div class="screen-heading">Customer-Wise On-Time Delivery Breakdown</div>', unsafe_allow_html=True)
        df_sum, df_det = _build_ontime_delivery_customer_summary(lookups)
        if df_sum.empty:
            st.info("No order / delivery records found in Live_Tracking, SO_Master, or Invoice_Master.")
        else:
            cust_opts = ["ALL CUSTOMERS"] + df_sum["Customer Name"].tolist()
            sel_c = st.selectbox("Filter Customer", cust_opts, key="otd_cust_filter")
            if has_action("export"):
                _download_table_button("Export Customer-Wise OTD", df_sum, "OTD_Customer_Wise", "On_Time_Delivery_Customer_Wise", "dl_otd_cust_xlsx")
            st.dataframe(df_sum, use_container_width=True, hide_index=True, height=260)
            det_view = df_det if sel_c == "ALL CUSTOMERS" else df_det[df_det["Customer Name"] == sel_c].reset_index(drop=True)
            st.markdown(f'<div class="screen-heading">Order-Level Delivery Records ({escape(sel_c)})</div>', unsafe_allow_html=True)
            st.dataframe(style_erp_dataframe(det_view), use_container_width=True, hide_index=True, height=260)
    elif "customer complaint" in t_key or "nc" in t_key:
        st.markdown('<div class="screen-heading">Customer Complaint Register (NC Details)</div>', unsafe_allow_html=True)
        df_nc = load_local_df("Customer NC Register", auto_pull_if_missing=True)
        if df_nc.empty:
            st.info("No Customer NC Register records available.")
        else:
            disp_nc = prepare_display_dataframe(df_nc, lookups, "Customer NC Register")
            if has_action("export"):
                _download_table_button("Export Customer Complaints", disp_nc, "Customer_Complaints", "Customer_Complaint_Details", "dl_qo_nc_xlsx")
            st.dataframe(style_erp_dataframe(disp_nc), use_container_width=True, hide_index=True, height=300)
    elif "break down" in t_key or "breakdown" in t_key:
        st.markdown('<div class="screen-heading">Breakdown Register Details</div>', unsafe_allow_html=True)
        df_bd = load_local_df("Breakdown Register", auto_pull_if_missing=True)
        if df_bd.empty:
            st.info("No Breakdown Register records available.")
        else:
            disp_bd = prepare_display_dataframe(df_bd, lookups, "Breakdown Register")
            if has_action("export"):
                _download_table_button("Export Breakdown Register", disp_bd, "Breakdown_Register", "Breakdown_Details", "dl_qo_bd_xlsx")
            st.dataframe(style_erp_dataframe(disp_bd), use_container_width=True, hide_index=True, height=280)
    elif "manpower" in t_key or "leave" in t_key or "headcount" in t_key:
        st.markdown('<div class="screen-heading">Manpower Shortage — Requirements &amp; Leave Details</div>', unsafe_allow_html=True)
        df_mp = load_local_df("Manpower Requirments", auto_pull_if_missing=True)
        if df_mp.empty:
            df_mp = load_local_df("Manpower Requirements", auto_pull_if_missing=True)
        if not df_mp.empty:
            disp_mp = prepare_display_dataframe(df_mp, lookups, "Manpower Requirments")
            if has_action("export"):
                _download_table_button("Export Manpower Requirements", disp_mp, "Manpower_Requirments", "Manpower_Requirements_Details", "dl_qo_mp_xlsx")
            st.dataframe(style_erp_dataframe(disp_mp), use_container_width=True, hide_index=True, height=240)
        else:
            st.info("No Manpower Requirements records found.")
        df_lv = load_local_df("Leave_Requests", auto_pull_if_missing=True)
        if not df_lv.empty:
            st.markdown('<div class="screen-heading">Leave Requests</div>', unsafe_allow_html=True)
            disp_lv = prepare_display_dataframe(df_lv, lookups, "Leave_Requests")
            if has_action("export"):
                _download_table_button("Export Leave Requests", disp_lv, "Leave_Requests", "Leave_Requests_Details", "dl_qo_lv_xlsx")
            st.dataframe(style_erp_dataframe(disp_lv), use_container_width=True, hide_index=True, height=220)
        df_emp = load_local_df("Employee_Master", auto_pull_if_missing=True)
        if not df_emp.empty:
            st.markdown('<div class="screen-heading">Employee Master Roster</div>', unsafe_allow_html=True)
            disp_emp = prepare_display_dataframe(df_emp, lookups, "Employee_Master")
            st.dataframe(style_erp_dataframe(disp_emp), use_container_width=True, hide_index=True, height=200)
    elif "shortage" in t_key:
        st.markdown('<div class="screen-heading">Material Shortage Details</div>', unsafe_allow_html=True)
        df_sh = load_local_df("Shortage_Master", auto_pull_if_missing=True)
        if df_sh.empty:
            df_sh = load_local_df("Shortage_Items", auto_pull_if_missing=True)
        if df_sh.empty:
            st.info("No Shortage records available.")
        else:
            disp_sh = prepare_display_dataframe(df_sh, lookups, "Shortage_Master")
            if has_action("export"):
                _download_table_button("Export Shortage Details", disp_sh, "Shortage_Details", "Material_Shortage_Details", "dl_qo_sh_xlsx")
            st.dataframe(style_erp_dataframe(disp_sh), use_container_width=True, hide_index=True, height=280)
    elif "kaizen" in t_key:
        st.markdown('<div class="screen-heading">Kaizen Master Details</div>', unsafe_allow_html=True)
        df_kz = load_local_df("Kaizen_Master", auto_pull_if_missing=True)
        if df_kz.empty:
            st.info("No Kaizen records available.")
        else:
            disp_kz = prepare_display_dataframe(df_kz, lookups, "Kaizen_Master")
            if has_action("export"):
                _download_table_button("Export Kaizen Details", disp_kz, "Kaizen_Details", "Kaizen_Master_Details", "dl_qo_kz_xlsx")
            st.dataframe(style_erp_dataframe(disp_kz), use_container_width=True, hide_index=True, height=280)
    else:
        st.markdown('<div class="screen-heading">Objective History Rows</div>', unsafe_allow_html=True)
        df_qh = load_local_df(qo_source_name, auto_pull_if_missing=False)
        if not df_qh.empty:
            tsk_c = next((c for c in df_qh.columns if "task_name" in c or "objective" in c), None)
            sub_df = df_qh[df_qh[tsk_c].apply(normalize_text_key) == t_key] if tsk_c else df_qh
            disp_qh = prepare_display_dataframe(sub_df, lookups, qo_source_name)
            st.dataframe(style_erp_dataframe(disp_qh), use_container_width=True, hide_index=True, height=260)

    st.markdown("</div>", unsafe_allow_html=True)


def _render_quality_objectives_panel(df_qo_src: pd.DataFrame, qo_source_name: str, lookups: dict = None):
    lookups = lookups or build_reference_lookups()
    st.markdown('<div class="ov-panel"><div class="ov-panel-head"><div class="ov-panel-title">Quality Objectives (AppSheet Table View)</div><span class="badge-blue">Department-Wise &bull; Click Row for Details</span></div>', unsafe_allow_html=True)
    df_qo_src = _ensure_customer_complaint_objective(df_qo_src)
    yr_c = next((c for c in df_qo_src.columns if c == "year" or c.endswith("_year")), None)
    dp_c = next((c for c in df_qo_src.columns if "department" in c or c == "dept"), None)
    rec_c = next((c for c in df_qo_src.columns if "record_id" in c), None)
    key_c = next((c for c in df_qo_src.columns if "objective_key" in c), None)
    tsk_c = next((c for c in df_qo_src.columns if "task_name" in c or "objective" in c), None)
    tgt_c = next((c for c in df_qo_src.columns if "target_plan" in c or "target" in c), None)
    rsp_c = next((c for c in df_qo_src.columns if "responsible_person" in c or "owner" in c), None)
    st_c = next((c for c in df_qo_src.columns if "status" in c), None)
    ytd_c = next((c for c in df_qo_src.columns if "ytd" in c), None)

    qf1, qf2, qf3 = st.columns([1.4, 1.6, 1.8])
    sel_yr = qf1.selectbox("Year", ["ALL YEARS"] + (sorted({normalize_text_display(x) for x in df_qo_src[yr_c] if normalize_text_display(x)}, reverse=True) if yr_c else []), key="ov_qo_yr")
    sel_dp = qf2.selectbox("Department", ["ALL DEPTS"] + (sorted({normalize_text_display(x) for x in df_qo_src[dp_c] if normalize_text_display(x)}, key=str.lower) if dp_c else []), key="ov_qo_dp")
    qo_work = df_qo_src.copy()
    if yr_c and sel_yr != "ALL YEARS":
        qo_work = qo_work[qo_work[yr_c].apply(normalize_text_display) == sel_yr]
    if dp_c and sel_dp != "ALL DEPTS":
        qo_work = qo_work[qo_work[dp_c].apply(normalize_text_display) == sel_dp]

    st.session_state.setdefault("ov_qo_edit_open", False)
    if has_action("edit"):
        qf3.markdown("<div style='padding-top:22px;'></div>", unsafe_allow_html=True)
        if qf3.button("Quick Update Objective", key="ov_qo_upd_btn", type="primary", use_container_width=True):
            st.session_state["ov_qo_edit_open"] = not st.session_state["ov_qo_edit_open"]
            st.rerun()

    if st.session_state.get("ov_qo_edit_open") and has_action("edit"):
        emp_opts = _get_employee_options()
        with st.form("qo_quick_update_form"):
            c1, c2, c3, c4 = st.columns(4)
            f_task = c1.text_input("Task Name", value="Customer Complaint")
            f_dept = c2.text_input("Department", value="Quality Assurance")
            f_year = c3.text_input("Year", value=str(date.today().year))
            f_target = c4.text_input("Target Plan", value="0 Number per Month")
            c5, c6, c7, c8 = st.columns(4)
            f_owner = c5.selectbox("Responsible Person", emp_opts, index=emp_opts.index("SATHIS KUMAR .M") if "SATHIS KUMAR .M" in emp_opts else 0)
            f_status = c6.selectbox("Status", ["Achieved", "Not Achieved", "In Progress", "-"])
            f_month = c7.selectbox("Month", [py_cal.month_abbr[m] for m in range(1, 13)], index=date.today().month - 1)
            f_val = c8.text_input("Qty / Value", value="0")
            save_qo = st.form_submit_button("Save Objective", type="primary")
        if save_qo:
            res = push_row_to_google(qo_source_name, "add", {"Task_Name": f_task.strip(), "Department": f_dept.strip(), "Year": f_year.strip(), "Target_Plan": f_target.strip(), "Responsible_Person": f_owner.strip(), "Status": f_status, f_month: f_val.strip()})
            if res.get("ok"):
                pull_sheet_to_store(qo_source_name, force_refresh=True)
                st.session_state["ov_qo_edit_open"] = False
                st.rerun()

    m_cols = [(m, _find_month_column(qo_work, m)) for m in range(1, 13) if _find_month_column(qo_work, m)]
    tbl = ['<div style="overflow-x:auto;"><table class="appsheet-obj-table"><thead><tr><th>Task_Name</th><th>Objective_Key</th><th>Record_ID</th><th>Year</th><th>Target_Plan</th><th>Responsible_Person</th><th>Status</th>'] + [f'<th style="text-align:center;">{py_cal.month_abbr[m]}</th>' for m, _ in m_cols] + ['<th style="text-align:center;">YTD_Avg</th></tr></thead><tbody>']
    grp_col = dp_c or "_grp"
    if grp_col == "_grp":
        qo_work = qo_work.copy()
        qo_work["_grp"] = "General"
    span = 8 + len(m_cols)
    flat_rows = []
    for dept_val, grp in qo_work.groupby(grp_col, sort=True):
        dept_lbl = normalize_text_display(dept_val) or "General"
        tbl.append(f'<tr class="obj-dept-banner"><td colspan="{span}">{escape(dept_lbl)} ({len(grp)})</td></tr>')
        for _, qr in grp.iterrows():
            task_lbl = normalize_text_display(qr.get(tsk_c, "-")) if tsk_c else "-"
            yr_lbl = normalize_text_display(qr.get(yr_c, "-")) if yr_c else "-"
            rec_lbl = normalize_text_display(qr.get(rec_c, "-")) if rec_c else "-"
            key_lbl = normalize_text_display(qr.get(key_c, "-")) if key_c else "-"
            tgt_lbl = normalize_text_display(qr.get(tgt_c, "-")) if tgt_c else "-"
            rsp_lbl = normalize_text_display(qr.get(rsp_c, "-")) if rsp_c else "-"
            stv = normalize_text_display(qr.get(st_c, "-")) if st_c else "-"
            ytd_lbl = normalize_text_display(qr.get(ytd_c, "-")) if ytd_c else "-"
            st_cls = "obj-st-bad" if any(k in stv.upper() for k in ("NOT ACHIEVED", "NOT MET", "OVERDUE")) else ("obj-st-good" if any(k in stv.upper() for k in ("ACHIEVED", "MET", "GOOD", "CLOSED")) else "obj-st-warn")
            row_dict = {
                "Department": dept_lbl,
                "Task_Name": task_lbl,
                "Objective_Key": key_lbl,
                "Record_ID": rec_lbl,
                "Year": yr_lbl,
                "Target_Plan": tgt_lbl,
                "Responsible_Person": rsp_lbl,
                "Status": stv,
                "YTD_Avg": ytd_lbl,
                "task_name": task_lbl,
                "department": dept_lbl,
                "year": yr_lbl,
                "target_plan": tgt_lbl,
                "responsible_person": rsp_lbl,
                "status": stv,
                "ytd_avg": ytd_lbl,
            }
            tbl.append(
                f'<tr><td class="obj-task-cell">{escape(task_lbl)}</td>'
                f'<td>{escape(key_lbl)}</td>'
                f'<td>{escape(rec_lbl)}</td>'
                f'<td>{escape(yr_lbl)}</td>'
                f'<td class="obj-target-cell">{escape(tgt_lbl)}</td>'
                f'<td>{escape(rsp_lbl)}</td>'
                f'<td class="{st_cls}">{escape(stv)}</td>'
            )
            for m, mc in m_cols:
                mv = normalize_text_display(qr.get(mc, "")) or "-"
                row_dict[py_cal.month_abbr[m]] = mv
                row_dict[py_cal.month_abbr[m].lower()] = mv
                cls = "obj-num-active" if (mv not in ("-", "0", "0.0")) else "obj-num-cell"
                tbl.append(f'<td class="{cls}">{escape(mv)}</td>')
            tbl.append(f'<td class="obj-ytd-cell">{escape(ytd_lbl)}</td></tr>')
            flat_rows.append(row_dict)
    tbl.append("</tbody></table></div>")
    st.markdown("".join(tbl), unsafe_allow_html=True)

    if flat_rows:
        st.session_state.setdefault("ov_qo_selected_key", None)
        sel_reset = int(st.session_state.get("ov_qo_table_sel_reset", 0))
        df_pick = pd.DataFrame([{k: r.get(k, "-") for k in ["Department", "Task_Name", "Year", "Target_Plan", "Responsible_Person", "Status", "YTD_Avg"]} for r in flat_rows])
        ev = st.dataframe(
            df_pick,
            use_container_width=True,
            hide_index=True,
            height=175,
            key=f"ov_qo_pick_table_{sel_reset}",
            on_select="rerun",
            selection_mode="single-row",
        )
        sel_rows = (ev.selection.rows if ev and getattr(ev, "selection", None) else [])
        if sel_rows:
            chosen = flat_rows[int(sel_rows[0])]
            st.session_state["ov_qo_selected_key"] = f"{chosen['Department']}|{chosen['Task_Name']}|{chosen['Year']}|{chosen['Record_ID']}"

        q_cols = st.columns([2.0, 2.0, 2.0, 2.6, 1.4])
        if q_cols[0].button("On Time Delivery Details", key="btn_qo_otd", use_container_width=True):
            match = next((r for r in flat_rows if "on time delivery" in normalize_text_key(r["Task_Name"])), flat_rows[0])
            st.session_state["ov_qo_selected_key"] = f"{match['Department']}|{match['Task_Name']}|{match['Year']}|{match['Record_ID']}"
            st.rerun()
        if q_cols[1].button("Customer Complaint Details", key="btn_qo_cc", use_container_width=True):
            match = next((r for r in flat_rows if "customer complaint" in normalize_text_key(r["Task_Name"])), flat_rows[0])
            st.session_state["ov_qo_selected_key"] = f"{match['Department']}|{match['Task_Name']}|{match['Year']}|{match['Record_ID']}"
            st.rerun()
        if q_cols[2].button("Manpower Shortage Details", key="btn_qo_mp", use_container_width=True):
            match = next((r for r in flat_rows if "manpower" in normalize_text_key(r["Task_Name"])), flat_rows[0])
            st.session_state["ov_qo_selected_key"] = f"{match['Department']}|{match['Task_Name']}|{match['Year']}|{match['Record_ID']}"
            st.rerun()
        labels = [f"{r['Task_Name']} ({r['Department']} - {r['Year']})" for r in flat_rows]
        keys = [f"{r['Department']}|{r['Task_Name']}|{r['Year']}|{r['Record_ID']}" for r in flat_rows]
        cur_k = st.session_state.get("ov_qo_selected_key")
        def_idx = keys.index(cur_k) if cur_k in keys else 0
        picked_lbl = q_cols[3].selectbox("Inspect Objective", labels, index=def_idx, label_visibility="collapsed", key="ov_qo_inspect_sel")
        if q_cols[4].button("Open", key="btn_qo_open", type="primary", use_container_width=True):
            st.session_state["ov_qo_selected_key"] = keys[labels.index(picked_lbl)]
            st.rerun()

        active_k = st.session_state.get("ov_qo_selected_key")
        if active_k and active_k in keys:
            _render_qo_drilldown_drawer(flat_rows[keys.index(active_k)], lookups, qo_source_name)

    st.markdown("</div>", unsafe_allow_html=True)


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
    html.append("</tbody></table><div class='cal-legend-row'><span class='cal-leg-pill cal-leg-blue'>Upcoming = Blue</span><span class='cal-leg-pill cal-leg-red'>Crossed = Red</span><span class='cal-leg-pill cal-leg-green'>Completed = Green</span></div></div>")
    st.markdown("".join(html), unsafe_allow_html=True)

    if sel_iso:
        sel_dt = try_parse_date(sel_iso)
        day_recs = events_by_date.get(sel_dt, []) if sel_dt else []
        st.markdown('<div class="detail-drawer">', unsafe_allow_html=True)
        h1, h2 = st.columns([6.5, 1.5])
        h1.markdown(f'<div style="font-size:0.95rem;font-weight:900;color:#0f172a;">Orders Scheduled on {escape(sel_dt.strftime("%d/%m/%Y") if sel_dt else sel_iso)} ({len(day_recs)} Order(s))</div>', unsafe_allow_html=True)
        if h2.button("Clear Date", key="ov_cal_clear_date", type="primary", use_container_width=True):
            st.session_state["ov_cal_selected_date"] = ""
            try:
                if "cal_date" in st.query_params:
                    del st.query_params["cal_date"]
            except Exception:
                pass
            st.rerun()
        if day_recs:
            df_day = pd.DataFrame([
                {
                    "Sl.No": i,
                    "Sale Order No": r.get("so_number", "-"),
                    "Customer Name": r.get("customer_name", "-"),
                    "Motor Model": r.get("motor_name", "-"),
                    "Delivery Date": r.get("delivery_date", "-"),
                    "Status": r.get("status", "-"),
                    "State": r.get("state", "").upper(),
                }
                for i, r in enumerate(day_recs, 1)
            ])
            if has_action("export"):
                _download_table_button("Export Date Orders", df_day, "Calendar_Date_Orders", f"Orders_{sel_iso}", "dl_cal_day_xlsx")
            st.dataframe(style_erp_dataframe(df_day), use_container_width=True, hide_index=True, height=min(320, 46 + 35 * len(df_day)))
        else:
            st.info("No delivery orders scheduled on this date.")
        st.markdown("</div>", unsafe_allow_html=True)


def render_overall_dashboard_calendar_view(df_live: pd.DataFrame, lookups: dict):
    today_dt = date.today()
    st.session_state.setdefault("ov_cal_year", today_dt.year)
    st.session_state.setdefault("ov_cal_month", today_dt.month)
    st.session_state.setdefault("ov_cal_selected_date", "")

    cal_qp = str(st.query_params.get("cal_date", "") or "").strip()
    if cal_qp:
        parsed_qp = try_parse_date(cal_qp)
        if parsed_qp:
            st.session_state["ov_cal_selected_date"] = parsed_qp.isoformat()
            st.session_state["ov_cal_year"] = parsed_qp.year
            st.session_state["ov_cal_month"] = parsed_qp.month

    del_col = next((c for c in df_live.columns if "delivery" in c and "date" in c), None) if not df_live.empty else None
    st_col = ("overall_status" if "overall_status" in df_live.columns else next((c for c in df_live.columns if "status" in c), None)) if not df_live.empty else None
    so_col = next((c for c in df_live.columns if "so_number" in c or "so_no" in c), None) if not df_live.empty else None
    cust_col = next((c for c in df_live.columns if "customer" in c and "name" in c), None) if not df_live.empty else None
    motor_col = next((c for c in df_live.columns if "motor_name" in c or "motor" in c), None) if not df_live.empty else None
    recs, by_date = [], {}
    up = cr = done = 0
    if not df_live.empty and del_col:
        for _, r in df_live.iterrows():
            for dp in str(r.get(del_col, "")).split("|"):
                pd_obj = try_parse_date(dp.strip())
                if not pd_obj:
                    continue
                state = _classify_delivery_state(pd_obj, str(r.get(st_col, "")), today_dt)
                up += int(state == "upcoming")
                cr += int(state == "crossed")
                done += int(state == "completed")
                so_v = normalize_text_display(r.get(so_col, "-")) if so_col else "-"
                cust_v = normalize_text_display(r.get(cust_col, "-")) if cust_col else "-"
                mot_v = normalize_text_display(r.get(motor_col, "-")) if motor_col else "-"
                st_v = normalize_text_display(r.get(st_col, "-")) if st_col else "-"
                rec = {
                    "state": state,
                    "pill_label": f"{so_v} • {mot_v}",
                    "so_number": so_v,
                    "customer_name": cust_v,
                    "motor_name": mot_v,
                    "delivery_date": pd_obj.strftime("%d/%m/%Y"),
                    "status": st_v,
                }
                recs.append(rec)
                by_date.setdefault(pd_obj, []).append(rec)
    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Upcoming Delivery Plan</div><div class="kpi-val">{up}</div><div class="kpi-detail">Blue Calendar &bull; Scheduled / Future</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Date Crossed / Overdue</div><div class="kpi-val">{cr}</div><div class="kpi-detail">Red Calendar &bull; Past Due Action</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Completed / Dispatched</div><div class="kpi-val">{done}</div><div class="kpi-detail">Green Calendar &bull; Closed / Done</div></div>'
        f'<div class="kpi-card kpi-purple"><div class="kpi-label">Total Scheduled Plans</div><div class="kpi-val">{len(recs)}</div><div class="kpi-detail">Calendar + AppSheet Objectives Table</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    df_qo = load_local_df("Quality_Objectives_History")
    qo_src = "Quality_Objectives_History"
    if df_qo.empty:
        df_qo = load_local_df("Quality_Objectives_Master")
        qo_src = "Quality_Objectives_Master"
    default_mode = "Delivery Calendar" if cal_qp else "Quality Objectives"
    mode = st.radio("Dashboard Display Mode", ["Quality Objectives", "Delivery Calendar", "Both (Split View)"], index=["Quality Objectives", "Delivery Calendar", "Both (Split View)"].index(default_mode), horizontal=True, key="ov_mode")
    if mode == "Quality Objectives":
        _render_quality_objectives_panel(df_qo, qo_src, lookups)
    elif mode == "Delivery Calendar":
        _render_delivery_calendar_panel(recs, by_date, today_dt)
    else:
        c1, c2 = st.columns([5.2, 6.8])
        with c1:
            _render_quality_objectives_panel(df_qo, qo_src, lookups)
        with c2:
            _render_delivery_calendar_panel(recs, by_date, today_dt)


def _build_fishbone_svg(effect_title: str, ribs: dict, highlighted_cat: str) -> str:
    cats = [
        ("Man", 140, 65, 210, 220),
        ("Machine", 360, 65, 430, 220),
        ("Material", 580, 65, 650, 220),
        ("Method", 140, 375, 210, 220),
        ("Measurement", 360, 375, 430, 220),
        ("Environment", 580, 375, 650, 220),
    ]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="440" viewBox="0 0 1060 440" style="background:#ffffff;font-family:Arial,sans-serif;">',
        '<polygon points="18,175 72,220 18,265" fill="#0284c7" stroke="#0f172a" stroke-width="2.5"/>',
        '<line x1="72" y1="220" x2="825" y2="220" stroke="#0f172a" stroke-width="6"/>',
        '<path d="M825,220 C875,155 965,165 1035,220 C965,275 875,285 825,220 Z" fill="#091e3a" stroke="#0284c7" stroke-width="3"/>',
        '<circle cx="978" cy="204" r="9" fill="#ffffff"/><circle cx="981" cy="204" r="4.5" fill="#091e3a"/>',
        f'<text x="928" y="226" fill="#ffffff" font-size="11" font-weight="bold" text-anchor="middle">{escape(effect_title[:24])}</text>',
    ]
    for cat, bx, by, sx, sy in cats:
        is_sel = (cat == highlighted_cat)
        stroke_c = "#dc2626" if is_sel else "#1d4ed8"
        fill_c = "#fee2e2" if is_sel else "#eff6ff"
        svg.append(f'<line x1="{bx}" y1="{by}" x2="{sx}" y2="{sy}" stroke="{stroke_c}" stroke-width="3.2"/>')
        rect_y = by - 36 if by < 220 else by + 12
        svg.append(f'<rect x="{bx - 65}" y="{rect_y}" width="130" height="24" rx="5" fill="{fill_c}" stroke="{stroke_c}" stroke-width="2"/>')
        svg.append(f'<text x="{bx}" y="{rect_y + 16}" fill="#0f172a" font-size="11" font-weight="bold" text-anchor="middle">{escape(cat)}</text>')
        causes = ribs.get(cat, [])[:2]
        for idx_c, c_txt in enumerate(causes):
            t_y = (by + 28 + idx_c * 18) if by < 220 else (by - 14 - idx_c * 18)
            t_x = bx + (22 if by < 220 else 20)
            svg.append(f'<text x="{t_x}" y="{t_y}" fill="#334155" font-size="10">{escape(str(c_txt)[:28])}</text>')
    svg.append("</svg>")
    return "".join(svg)


def render_7_qc_tools_panel(df_nc: pd.DataFrame, lookups: dict):
    st.markdown('<div class="qc-panel"><div class="ov-panel-head"><div class="ov-panel-title">7 QC Tools Analysis &amp; Downloads</div><span class="badge-blue">Ishikawa Fishbone &bull; Pareto &bull; Check Sheet &bull; Histogram &bull; Control &bull; Scatter &bull; Stratification</span></div>', unsafe_allow_html=True)
    tool = st.selectbox(
        "Select QC Tool",
        [
            "1. Fishbone (Ishikawa) Diagram",
            "2. Pareto Chart (80/20)",
            "3. Check Sheet",
            "4. Histogram",
            "5. Control Chart (X-bar)",
            "6. Scatter Diagram",
            "7. Stratification",
        ],
        key="qc_7_tool_sel",
    )

    nc_mapped = apply_customer_name_mapping(df_nc, lookups) if not df_nc.empty else pd.DataFrame()
    part_c = next((c for c in nc_mapped.columns if "part" in c and "name" in c), None) if not nc_mapped.empty else None
    comp_c = next((c for c in nc_mapped.columns if "complaint" in c), None) if not nc_mapped.empty else None
    cust_c = next((c for c in nc_mapped.columns if "customer" in c and "name" in c), None) if not nc_mapped.empty else None
    reg_c = next((c for c in nc_mapped.columns if "reg" in c or "nc" in c), None) if not nc_mapped.empty else None

    if tool == "1. Fishbone (Ishikawa) Diagram":
        nc_opts = [f"{normalize_text_display(r.get(reg_c, f'NC-{i+1}'))} — {normalize_text_display(r.get(part_c, '-'))}" for i, (_, r) in enumerate(nc_mapped.iterrows())] if not nc_mapped.empty else ["Sample NC — 850W Motor"]
        sel_nc = st.selectbox("Select NC Record to Assess", nc_opts, key="fb_nc_sel")
        nc_idx = nc_opts.index(sel_nc) if not nc_mapped.empty else 0
        row = nc_mapped.iloc[nc_idx] if not nc_mapped.empty else pd.Series()
        effect_def = normalize_text_display(row.get(comp_c, "Customer NC Defect")) if (not nc_mapped.empty and comp_c) else "Customer NC Defect"

        c1, c2, c3 = st.columns(3)
        man_c = c1.text_input("Man (Cause)", "Operator skill / setting", key="fb_man")
        mac_c = c2.text_input("Machine (Cause)", "Test rig / fixture calibration", key="fb_mac")
        mat_c = c3.text_input("Material (Cause)", "Lamination / winding batch", key="fb_mat")
        c4, c5, c6 = st.columns(3)
        met_c = c4.text_input("Method (Cause)", "Load test SOP gap", key="fb_met")
        mea_c = c5.text_input("Measurement (Cause)", "OD gauge / meter tolerance", key="fb_mea")
        env_c = c6.text_input("Environment (Cause)", "Shopfloor temp / dust", key="fb_env")

        ribs = {
            "Man": [man_c],
            "Machine": [mac_c],
            "Material": [mat_c],
            "Method": [met_c],
            "Measurement": [mea_c],
            "Environment": [env_c],
        }
        assess_cat = st.selectbox("Assess Primary Root Cause Category", list(ribs.keys()), key="fb_assess_cat")
        svg_code = _build_fishbone_svg(effect_def, ribs, assess_cat)
        st.markdown(f'<div class="fishbone-wrap">{svg_code}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="qc-result-box">Assessment Result: Primary Root Cause = <b>{escape(assess_cat)}</b> '
            f'({escape(ribs[assess_cat][0])}) &rarr; Recommended CAPA: Verify {escape(assess_cat.lower())} standard &amp; re-test sample before dispatch.</div>',
            unsafe_allow_html=True,
        )
        df_fb = pd.DataFrame([{"NC": sel_nc, "Effect": effect_def, "Category": k, "Cause": v[0], "Primary_Root_Cause": "YES" if k == assess_cat else "NO"} for k, v in ribs.items()])
        d1, d2 = st.columns(2)
        with d1:
            _download_table_button("Download Fishbone Excel", df_fb, "Fishbone_7QC", "Fishbone_Analysis", "dl_fb_xlsx", use_container_width=True)
        with d2:
            st.download_button("Download Fishbone SVG", data=svg_code.encode("utf-8"), file_name=f"Fishbone_Diagram_{date.today()}.svg", mime="image/svg+xml", key="dl_fb_svg", use_container_width=True)
    else:
        if nc_mapped.empty:
            st.info("No NC rows available for QC analysis.")
        else:
            grp_col = comp_c or part_c or cust_c or nc_mapped.columns[0]
            counts = nc_mapped[grp_col].fillna("Unspecified").astype(str).map(normalize_text_display).value_counts()
            df_qc = pd.DataFrame({"Factor": counts.index, "Defect_Count": counts.values})
            df_qc["Cumulative_%"] = (df_qc["Defect_Count"].cumsum() / max(1, df_qc["Defect_Count"].sum()) * 100).round(1)
            st.bar_chart(df_qc.set_index("Factor")["Defect_Count"], height=230)
            st.dataframe(df_qc, use_container_width=True, hide_index=True, height=200)
            _download_table_button(f"Download {tool} Excel", df_qc, "QC_Tool", re.sub(r"[^A-Za-z0-9]+", "_", tool), f"dl_qc_{tool[:1]}")

    st.markdown("</div>", unsafe_allow_html=True)


def render_customer_nc_register_page(lookups: dict):
    tab_name = "Customer NC Register"
    df_nc = load_local_df(tab_name, auto_pull_if_missing=True)
    total_nc = len(df_nc)
    cust_col = next((c for c in df_nc.columns if "customer" in c and "name" in c), None) if not df_nc.empty else None
    ca_col = next((c for c in df_nc.columns if "corrective" in c or "action" in c or "capa" in c), None) if not df_nc.empty else None
    open_nc = int(df_nc[ca_col].apply(lambda v: not is_meaningful_shortage(v)).sum()) if (not df_nc.empty and ca_col) else total_nc
    closed_nc = max(0, total_nc - open_nc)
    uniq_cust = df_nc[cust_col].nunique() if (not df_nc.empty and cust_col) else 0
    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Total NC Complaints</div><div class="kpi-val">{total_nc}</div><div class="kpi-detail">Customer NC Register</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Open / Action Pending</div><div class="kpi-val">{open_nc}</div><div class="kpi-detail">Needs Corrective Action</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Action Taken / Closed</div><div class="kpi-val">{closed_nc}</div><div class="kpi-detail">CAPA Updated</div></div>'
        f'<div class="kpi-card kpi-purple"><div class="kpi-label">Affected Customers</div><div class="kpi-val">{uniq_cust}</div><div class="kpi-detail">Unique Accounts</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    render_color_legend()
    if df_nc.empty:
        st.info("Customer NC Register is empty.")
        return
    disp_nc = prepare_display_dataframe(df_nc, lookups, tab_name)
    if not disp_nc.empty and has_action("export"):
        _download_table_button("Export NC Register", disp_nc, "Customer_NC_Register", "Customer_NC_Register", "dl_nc_xlsx")
    st.dataframe(style_erp_dataframe(disp_nc), use_container_width=True, hide_index=True, height=340)
    render_7_qc_tools_panel(df_nc, lookups)


def render_company_details_page(show_header_bar: bool = True):
    if (st.session_state.get("auth_user") or {}).get("role") != "Admin":
        st.error("Permission Denied. Only Admin can edit Company Details.")
        return

    prof = get_company_profile()
    logo_disk_path = Path(__file__).resolve().parent / "assets" / "company_logo.png"

    if show_header_bar:
        st.markdown('<div class="company-hdr-bar">COMPANY DETAILS</div>', unsafe_allow_html=True)

    with st.form("company_details_form"):
        c_name = st.text_input("Name", value=prof["name"])
        c_print_name = st.text_input("Print Name", value=prof["print_name"])

        col_l, col_r, col_logo = st.columns([4.2, 4.2, 2.0], gap="medium")
        with col_l:
            c_bill = st.text_area("Billing Address", value=prof["billing_address"], height=82)
            c_city = st.text_input("City", value=prof["city"])
            c_state = st.text_input("State", value=prof["state"])
            c_country = st.text_input("Country", value=prof["country"])
            c_pincode = st.text_input("Pincode", value=prof["pincode"])
            c_phone = st.text_input("Phone No.", value=prof["phone_no"])
            c_fax = st.text_input("Fax", value=prof["fax"])
            c_mobile = st.text_input("Mobile No.", value=prof["mobile_no"])
            c_email = st.text_input("E-mail", value=prof["email"])
            c_currency = st.text_input("Currency", value=prof["currency"])
            fy1, fy2 = st.columns(2)
            c_fy_start = fy1.text_input("Finance Start", value=prof["finance_start"])
            c_fy_end = fy2.text_input("End", value=prof["finance_end"])
            c_book_from = st.text_input("Book From", value=prof["book_from"])
            c_gstin = st.text_input("GSTIN", value=prof["gstin"])
            c_einv_user = st.text_input("E-inv user", value=prof["einv_user"])
            c_einv_pswd = st.text_input("E-inv pswd", value=prof["einv_pswd"], type="password")

        with col_r:
            c_del = st.text_area("Delivery Address", value=prof["delivery_address"], height=82)
            c_website = st.text_input("Website", value=prof["website"])
            c_pan = st.text_input("PAN / IT No.", value=prof["pan_it_no"])
            c_pf = st.text_input("PF No.", value=prof["pf_no"])
            c_esi = st.text_input("ESI No.", value=prof["esi_no"])
            c_iec = st.text_input("Import Export Code", value=prof["iec_no"])
            c_cin = st.text_input("CIN No.", value=prof["cin_no"])
            login_opts = ["User Name Password", "OTP Login", "SSO Login"]
            lm_idx = login_opts.index(prof["login_method"]) if prof["login_method"] in login_opts else 0
            c_login_method = st.selectbox("Login Method", login_opts, index=lm_idx)
            c_erp_title = st.text_input("ERP Banner Title (leave blank for auto)", value=prof["erp_title"])
            c_tagline = st.text_input("Tagline", value=prof["tagline"])
            c_since_year = st.number_input("Since Year", min_value=1900, max_value=date.today().year, value=int(prof["since_year"]), step=1)
            c_iso_text = st.text_input("ISO Certification (optional)", value=prof["iso_text"])

        with col_logo:
            st.markdown("**Company Logo**")
            st.markdown(
                f'<div style="text-align:center;border:1px solid #cbd5e1;border-radius:8px;padding:4px;background:#ffffff;margin-bottom:6px;overflow:hidden;">'
                f'<img src="{_load_logo_data_uri()}" style="width:100px;height:112px;object-fit:cover;border-radius:6px;"/></div>',
                unsafe_allow_html=True,
            )
            up_logo = st.file_uploader("Upload Company Logo", type=["png", "jpg", "jpeg", "webp"], key="comp_logo_upload")
            clear_logo = st.checkbox("Reset default logo", value=False)
            st.markdown("**ISO / TÜV AUSTRIA Logo**")
            st.markdown(
                f'<div style="text-align:center;border:1px solid #dc2626;border-radius:8px;padding:4px;background:#ffffff;margin-bottom:6px;">'
                f'<img src="{_load_iso_logo_data_uri()}" style="max-width:115px;max-height:95px;object-fit:contain;"/></div>',
                unsafe_allow_html=True,
            )
            up_iso = st.file_uploader("Upload ISO / TÜV Logo", type=["png", "jpg", "jpeg", "webp"], key="comp_iso_logo_upload")
            clear_iso = st.checkbox("Reset default ISO logo", value=False)

        b1, b2, b3 = st.columns([2.2, 2.2, 2.0])
        c_multi_div = b1.checkbox("Multiple Division", value=bool(prof["multiple_division"]))
        c_lock_data = b2.checkbox("Lock data", value=bool(prof["lock_data"]))
        save_company = b3.form_submit_button("Save", type="primary", use_container_width=True)

    if save_company:
        final_name = c_name.strip() or DEFAULT_COMPANY_DETAILS["name"]
        final_print = c_print_name.strip() or final_name
        short_w = (final_name.split()[0] if final_name.split() else final_name).upper()
        final_erp_title = c_erp_title.strip() or f"{short_w} SUPER ERP"
        if prof["name"] != final_name and c_erp_title.strip() == prof["erp_title"]:
            final_erp_title = f"{short_w} SUPER ERP"

        logo_uri = "" if clear_logo else str(prof.get("logo_data_uri") or "")
        if clear_logo:
            try:
                if logo_disk_path.exists():
                    logo_disk_path.unlink()
            except Exception:
                pass

        if up_logo is not None:
            raw_bytes = up_logo.getvalue()
            ext = Path(up_logo.name).suffix.lower()
            mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
            logo_uri = f"data:{mime};base64,{base64.b64encode(raw_bytes).decode('ascii')}"
            try:
                logo_disk_path.parent.mkdir(parents=True, exist_ok=True)
                logo_disk_path.write_bytes(raw_bytes)
            except Exception:
                pass

        iso_disk_path = Path(__file__).resolve().parent / "assets" / "iso_tuv.png"
        iso_logo_uri_val = "" if clear_iso else str(prof.get("iso_logo_data_uri") or "")
        if clear_iso:
            try:
                if iso_disk_path.exists():
                    iso_disk_path.unlink()
            except Exception:
                pass
        if up_iso is not None:
            iso_raw = up_iso.getvalue()
            iext = Path(up_iso.name).suffix.lower()
            imime = "image/png" if iext == ".png" else ("image/webp" if iext == ".webp" else "image/jpeg")
            iso_logo_uri_val = f"data:{imime};base64,{base64.b64encode(iso_raw).decode('ascii')}"
            try:
                iso_disk_path.parent.mkdir(parents=True, exist_ok=True)
                iso_disk_path.write_bytes(iso_raw)
            except Exception:
                pass

        updated_profile = {
            "name": final_name,
            "print_name": final_print,
            "erp_title": final_erp_title,
            "tagline": c_tagline.strip(),
            "billing_address": c_bill.strip(),
            "delivery_address": c_del.strip(),
            "city": c_city.strip(),
            "state": c_state.strip(),
            "country": c_country.strip(),
            "pincode": c_pincode.strip(),
            "phone_no": c_phone.strip(),
            "fax": c_fax.strip(),
            "mobile_no": c_mobile.strip(),
            "email": c_email.strip(),
            "website": c_website.strip(),
            "currency": c_currency.strip() or "Rs.",
            "finance_start": c_fy_start.strip(),
            "finance_end": c_fy_end.strip(),
            "book_from": c_book_from.strip(),
            "gstin": c_gstin.strip(),
            "pan_it_no": c_pan.strip(),
            "pf_no": c_pf.strip(),
            "esi_no": c_esi.strip(),
            "iec_no": c_iec.strip(),
            "cin_no": c_cin.strip(),
            "login_method": c_login_method,
            "einv_user": c_einv_user.strip(),
            "einv_pswd": c_einv_pswd,
            "multiple_division": bool(c_multi_div),
            "lock_data": bool(c_lock_data),
            "since_year": int(c_since_year),
            "logo_data_uri": logo_uri,
            "iso_logo_data_uri": iso_logo_uri_val,
            "iso_text": c_iso_text.strip(),
        }

        st.session_state["company_details"] = updated_profile

        try:
            sheet_tabs = st.session_state.get("tabs") or []
            if "Company_Config" in sheet_tabs:
                sync_payload = {k: v for k, v in updated_profile.items() if k != "logo_data_uri"}
                sync_payload["Updated_At"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                push_row_to_google("Company_Config", "add", sync_payload)
        except Exception:
            pass

        log_audit("COMPANY_UPDATE", f"Updated company profile to '{final_name}'")
        st.success(f"Company Details saved! ERP branding updated to {final_name}.")
        st.rerun()


def render_employee_permissions_page(show_header_card: bool = True):
    if (st.session_state.get("auth_user") or {}).get("role") != "Admin":
        st.error("Permission Denied. Only Admin can manage employee permissions.")
        return
    provision_employees_as_viewers(force=False)
    users_db = st.session_state["users_db"]

    total_users = len(users_db)
    viewer_cnt = sum(1 for v in users_db.values() if v.get("role") == "Viewer")
    active_cnt = sum(1 for v in users_db.values() if v.get("active", True))
    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Total Accounts</div><div class="kpi-val">{total_users}</div><div class="kpi-detail">Employee_Master Synced</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Viewer Accounts</div><div class="kpi-val">{viewer_cnt}</div><div class="kpi-detail">View &amp; Download Only</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Password Policy</div><div class="kpi-val">ABCD@123</div><div class="kpi-detail">First 4 Letters + @123</div></div>'
        f'<div class="kpi-card kpi-purple"><div class="kpi-label">Active Users</div><div class="kpi-val">{active_cnt}</div><div class="kpi-detail">Ready to Sign In</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if show_header_card:
        st.markdown('<div class="perm-card"><div style="font-size:0.95rem;font-weight:900;color:#0f172a;">Set Employee Permissions</div><div style="font-size:0.75rem;color:#334155;">Select any employee below to update Username, Role, Password, Departments, Pages, and Actions.</div></div>', unsafe_allow_html=True)

    c_re1, _ = st.columns([2, 6])
    if c_re1.button("Reset All Employees to Viewer", type="secondary", use_container_width=True):
        provision_employees_as_viewers(force=True)
        log_audit("RESET_VIEWERS", "All employees set to Viewer (view, export)")
        st.success("All employees set to Viewer with View & Export only.")
        st.rerun()

    usernames = list(users_db.keys())
    sel_u = st.selectbox("Select Employee / User", usernames, format_func=lambda k: f"{users_db[k].get('name', k)} ({k}) — {users_db[k].get('role', 'Viewer')}", key="perm_sel_user")
    rec = users_db[sel_u]

    with st.form("edit_employee_permission_form"):
        f1, f2, f3, f4 = st.columns([1.8, 1.8, 1.8, 1.0])
        new_username = f1.text_input("Username", value=sel_u).strip().lower()
        new_role = f2.selectbox(
            "Role",
            ["Viewer", "Operator", "Manager", "Admin"],
            index=["Viewer", "Operator", "Manager", "Admin"].index(rec.get("role", "Viewer"))
            if rec.get("role", "Viewer") in ["Viewer", "Operator", "Manager", "Admin"]
            else 0,
        )
        new_pw = f3.text_input(
            "Password (First 4 letters + @123)",
            value=rec.get("default_password") or _build_employee_password(rec.get("name", sel_u)),
        )
        new_active = f4.checkbox("Active", value=bool(rec.get("active", True)))

        preset = ROLE_PRESETS.get(new_role, ROLE_PRESETS["Viewer"])
        default_depts = preset["departments"] if new_role == "Viewer" else rec.get("departments", preset["departments"])
        default_actions = ["view", "export"] if new_role == "Viewer" else rec.get("actions", preset["actions"])

        new_depts = st.multiselect("Allowed Departments", ALL_DEPT_NAMES, default=[d for d in default_depts if d in ALL_DEPT_NAMES])
        new_actions = st.multiselect("Allowed Actions", ALL_ACTIONS, default=[a for a in default_actions if a in ALL_ACTIONS])
        save_perm = st.form_submit_button("Save Permissions", type="primary")

    if save_perm:
        target_u = re.sub(r"[^a-z0-9_.-]", "", new_username) or sel_u
        if target_u != sel_u and target_u in users_db:
            st.error(f"Username '{target_u}' already exists.")
            st.stop()

        if new_role == "Viewer":
            final_actions = ["view", "export"]
            final_depts = [d for d in new_depts if d != "Manage App"] or list(NON_ADMIN_DEPTS)
            final_pages = [p for d in final_depts for p in DEPARTMENTS[d]]
        elif new_role == "Admin":
            final_actions = list(ALL_ACTIONS)
            final_depts = list(ALL_DEPT_NAMES)
            final_pages = list(ALL_PAGE_CODES)
        else:
            final_actions = [a for a in new_actions if a != "manage_app"]
            final_depts = [d for d in new_depts if d != "Manage App"]
            final_pages = [p for d in final_depts for p in DEPARTMENTS[d]]

        salt = rec.get("salt") or f"salt_{target_u}"
        rec["role"] = new_role
        rec["active"] = bool(new_active)
        rec["departments"] = final_depts
        rec["pages"] = final_pages
        rec["actions"] = final_actions
        if new_pw.strip():
            rec["default_password"] = new_pw.strip()
            rec["pw_hash"] = _hash_password(new_pw.strip(), salt)

        if target_u != sel_u:
            users_db.pop(sel_u, None)
        users_db[target_u] = rec
        st.session_state["users_db"] = users_db
        if (st.session_state.get("auth_user") or {}).get("username") == sel_u:
            _sync_user_session(target_u)
        log_audit("PERM_UPDATE", f"Updated {sel_u} -> user={target_u}, role={new_role}, actions={final_actions}")
        st.success(f"Permissions saved for {rec.get('name', target_u)} ({target_u}).")
        st.rerun()

    rows_html = []
    for u, c in users_db.items():
        role = c.get("role", "Viewer")
        pill_cls = "pill-admin" if role == "Admin" else ("pill-manager" if role == "Manager" else ("pill-operator" if role == "Operator" else "pill-viewer"))
        pw_disp = c.get("default_password") or _build_employee_password(c.get("name", u))
        acts_disp = "view, export" if role == "Viewer" else ", ".join(c.get("actions", []))
        rows_html.append(
            f"<tr><td><b>{escape(u)}</b></td><td>{escape(c.get('emp_id', '-'))}</td><td>{escape(c.get('name', u))}</td>"
            f"<td><span class='{pill_cls}'>{escape(role)}</span></td><td><span class='pw-chip'>{escape(pw_disp)}</span></td>"
            f"<td>{escape(', '.join(c.get('departments', [])))}</td><td><b>{escape(acts_disp)}</b></td></tr>"
        )
    st.markdown(
        '<div style="overflow-x:auto;margin-top:10px;"><table class="perm-table"><thead><tr>'
        '<th>Username</th><th>Emp ID</th><th>Employee Name</th><th>Role</th><th>Password</th><th>Departments</th><th>Actions</th>'
        '</tr></thead><tbody>' + "".join(rows_html) + "</tbody></table></div>",
        unsafe_allow_html=True,
    )


def render_manage_app_console():
    if (st.session_state.get("auth_user") or {}).get("role") != "Admin":
        st.error("Permission Denied.")
        return
    t1, t2, t3, t4 = st.tabs(["Company Details", "Employee Permissions", "App & Sync", "Audit Log"])
    with t1:
        render_company_details_page(show_header_bar=True)
    with t2:
        render_employee_permissions_page(show_header_card=False)
    with t3:
        st.markdown('<div class="perm-card"><div style="font-weight:900;color:#0f172a;">Cache &amp; Google Sheet Sync</div></div>', unsafe_allow_html=True)
        if st.button("Clear Cache & Reload All Sheets", type="primary"):
            st.cache_data.clear()
            st.session_state["masters_initialized"] = False
            st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
            st.session_state.pop("_memo_items_opts", None)
            st.session_state.pop("_memo_proc_index", None)
            for _k in [k for k in list(st.session_state.keys()) if k.startswith("cache_bust_") or k.startswith("mem_df_")]:
                st.session_state.pop(_k, None)
            st.rerun()
    with t4:
        logs = st.session_state.get("audit_logs", [])
        if logs:
            st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True, height=380)
        else:
            st.info("No audit entries yet.")


def render_add_edit_tabs(tab_name: str, df: pd.DataFrame, lookups: dict):
    headers = st.session_state.get(f"headers_{tab_name}") or pull_sheet_to_store(tab_name)[1]
    labels = ["List / View"]
    if has_action("add") and headers:
        labels.append("Add Record")
    if has_action("edit") and headers and not df.empty:
        labels.append("Edit Record")
    return st.tabs(labels), headers


def render_generic_sheet_page(tab_name: str, lookups: dict):
    if tab_name == "BOM_Header":
        render_bom_explorer_page(lookups)
        return
    if tab_name == "Work_Order_Master":
        render_work_order_master_page(lookups)
        return
    if tab_name == "WO_Material_Issue":
        render_wo_material_issue_page(lookups)
        return
    if tab_name == "Production_Plan":
        render_production_plan_page(lookups)
        return
    if tab_name == "Production_Actual":
        render_production_actual_page(lookups)
        return
    if tab_name == "Customer NC Register":
        render_customer_nc_register_page(lookups)
        return
    df = load_local_df(tab_name)
    render_colorful_screen_dashboard(df, tab_name, lookups)
    render_color_legend()
    tabs, headers = render_add_edit_tabs(tab_name, df, lookups)
    with tabs[0]:
        disp = prepare_display_dataframe(df, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button(f"Export {PAGE_LABELS.get(tab_name, tab_name)}", disp, tab_name, tab_name, f"dl_{tab_name}")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)
    if has_action("add") and headers:
        with tabs[1]:
            with st.form(f"add_form_{tab_name}"):
                row_data = {}
                cols_ui = st.columns(2)
                for hi, hn in enumerate(headers):
                    if str(hn).strip():
                        row_data[hn] = cols_ui[hi % 2].text_input(hn, key=f"add_{tab_name}_{hn}")
                if st.form_submit_button("Save Entry", type="primary"):
                    r = push_row_to_google(tab_name, "add", row_data)
                    if r.get("ok"):
                        pull_sheet_to_store(tab_name, force_refresh=True)
                        st.rerun()
    if has_action("edit") and headers and not df.empty:
        with tabs[2]:
            chosen_id = st.selectbox("Select Sl.No", df["id"].tolist(), key=f"edit_id_{tab_name}")
            row_idx = df.index[df["id"] == chosen_id][0]
            upd_row = {}
            cols_ui = st.columns(2)
            for hi, hn in enumerate(headers):
                if str(hn).strip():
                    cdb = to_col_name(hn, hi)
                    upd_row[hn] = cols_ui[hi % 2].text_input(hn, value=str(df.loc[row_idx, cdb]) if cdb in df.columns else "", key=f"ed_{tab_name}_{chosen_id}_{hn}")
            if st.button("Update Entry", type="primary", key=f"upd_{tab_name}"):
                r = push_row_to_google(tab_name, "update", upd_row, row_number=int(row_idx) + 2)
                if r.get("ok"):
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    st.rerun()


# ================= HR EMPLOYEE PERFORMANCE & RANK CARD CENTER =================

def _pc_grade(score: float):
    if score >= 90:
        return "A+", "linear-gradient(135deg,#059669 0%,#10b981 55%,#34d399 100%)", "#ecfdf5", "#065f46"
    if score >= 80:
        return "A", "linear-gradient(135deg,#1d4ed8 0%,#2563eb 55%,#0ea5e9 100%)", "#eff6ff", "#1e3a8a"
    if score >= 70:
        return "B+", "linear-gradient(135deg,#7c3aed 0%,#8b5cf6 55%,#a855f7 100%)", "#f5f3ff", "#4c1d95"
    if score >= 60:
        return "B", "linear-gradient(135deg,#b45309 0%,#f59e0b 65%,#fbbf24 100%)", "#fffbeb", "#78350f"
    return "C", "linear-gradient(135deg,#be123c 0%,#e11d48 60%,#fb7185 100%)", "#fff1f2", "#881337"


def _pc_match_emp_key(raw_val: str, code_to_key: dict, name_to_key: dict) -> str:
    s = _lp_clean_str(raw_val)
    if not s:
        return ""
    if " - " in s:
        left = _lp_norm_key(s.split(" - ", 1)[0])
        right = _lp_norm_key(s.split(" - ", 1)[1])
        if left in code_to_key:
            return code_to_key[left]
        if right in name_to_key:
            return name_to_key[right]
    full_k = _lp_norm_key(s)
    if full_k in code_to_key:
        return code_to_key[full_k]
    if full_k in name_to_key:
        return name_to_key[full_k]
    # Soft substring match on exact employee name
    low_s = s.lower()
    for nm_k, emp_k in name_to_key.items():
        if len(nm_k) >= 4 and nm_k.lower() in re.sub(r"\s+", "", low_s):
            return emp_k
    return ""


def build_hr_performance_data(
    emp_df: pd.DataFrame,
    leave_df: pd.DataFrame,
    plan_df: pd.DataFrame,
    actual_df: pd.DataFrame,
    kaizen_df: pd.DataFrame,
    task_df: pd.DataFrame,
    nc_df: pd.DataFrame,
    start_date: date = None,
    end_date: date = None,
    working_days: int = 26,
):
    """Aggregate Attendance, Production, Quality, Tasks, Kaizen & NC into individual Employee Rank Cards."""
    code_col = _lp_find_col(emp_df, ["emp_code", "employee_code", "employee_id", "emp_id", "code", "id"])
    name_col = _lp_find_col(emp_df, ["employee_name", "emp_name", "name", "full_name"])
    dept_col = _lp_find_col(emp_df, ["department", "dept"])
    desig_col = _lp_find_col(emp_df, ["designation", "role", "position"])

    employees = {}
    code_to_key = {}
    name_to_key = {}

    if emp_df is not None and not emp_df.empty:
        for _, r in emp_df.iterrows():
            nm = _lp_clean_str(r.get(name_col, "")) if name_col else ""
            cd = _lp_clean_str(r.get(code_col, "")) if code_col else ""
            if not nm and not cd:
                continue
            ek = _lp_norm_key(cd or nm)
            if ek in employees:
                continue
            dept = _lp_clean_str(r.get(dept_col, "")) if dept_col else "General"
            desig = _lp_clean_str(r.get(desig_col, "")) if desig_col else "-"
            employees[ek] = {
                "emp_key": ek,
                "emp_code": cd or "-",
                "emp_name": nm or cd,
                "department": dept or "General",
                "designation": desig or "-",
                "leave_days": 0.0,
                "leave_count": 0,
                "permission_count": 0,
                "permission_hours": 0.0,
                "plan_qty": 0.0,
                "actual_qty": 0.0,
                "reject_qty": 0.0,
                "rework_qty": 0.0,
                "shortage_qty": 0.0,
                "kaizen_total": 0,
                "kaizen_done": 0,
                "tasks_total": 0,
                "tasks_done": 0,
                "nc_count": 0,
            }
            if cd:
                code_to_key[_lp_norm_key(cd)] = ek
            if nm:
                name_to_key[_lp_norm_key(nm)] = ek

    def _in_range(raw_dt):
        if start_date is None or end_date is None:
            return True
        d = try_parse_date(str(raw_dt)) if raw_dt is not None else None
        if d is None:
            return True
        return start_date <= d <= end_date

    # 1) Leave_Requests -> Leave Days & Permission Count/Hours
    if leave_df is not None and not leave_df.empty:
        l_emp_c = _lp_find_col(leave_df, ["employee_name", "emp_name", "employee", "emp_code", "requested_by", "name"])
        l_typ_c = _lp_find_col(leave_df, ["leave_type", "type", "request_type", "category"])
        l_day_c = _lp_find_col(leave_df, ["days", "no_of_days", "total_days", "duration", "hours"])
        l_dt_c = _lp_find_col(leave_df, ["from_date", "leave_date", "date", "request_date"])
        l_st_c = _lp_find_col(leave_df, ["status", "approval_status"])
        if l_emp_c:
            for _, r in leave_df.iterrows():
                if l_dt_c and not _in_range(r.get(l_dt_c, "")):
                    continue
                st_val = _lp_clean_str(r.get(l_st_c, "")).lower() if l_st_c else ""
                if "reject" in st_val or "cancel" in st_val:
                    continue
                ek = _pc_match_emp_key(r.get(l_emp_c, ""), code_to_key, name_to_key)
                if not ek or ek not in employees:
                    continue
                typ_val = _lp_clean_str(r.get(l_typ_c, "")).lower() if l_typ_c else ""
                qty_val = _safe_float(r.get(l_day_c, 1.0), 1.0) if l_day_c else 1.0
                if "perm" in typ_val or "hour" in typ_val or "short" in typ_val:
                    employees[ek]["permission_count"] += 1
                    employees[ek]["permission_hours"] += max(0.0, qty_val)
                else:
                    employees[ek]["leave_count"] += 1
                    employees[ek]["leave_days"] += max(0.5, qty_val) if qty_val > 0 else 1.0

    # 2) Production_Plan -> Plan Qty by Planned_Employee + Plan_ID -> Employee map
    plan_to_emp = {}
    if plan_df is not None and not plan_df.empty:
        p_id_c = _lp_find_col(plan_df, ["plan_id"])
        p_emp_c = _lp_find_col(plan_df, ["planned_employee", "operator", "employee"])
        p_qty_c = _lp_find_col(plan_df, ["plan_qty"])
        p_dt_c = _lp_find_col(plan_df, ["date", "plan_date"])
        if p_emp_c:
            for _, r in plan_df.iterrows():
                if p_dt_c and not _in_range(r.get(p_dt_c, "")):
                    continue
                ek = _pc_match_emp_key(r.get(p_emp_c, ""), code_to_key, name_to_key)
                if not ek or ek not in employees:
                    continue
                pid_k = _lp_norm_key(r.get(p_id_c, "")) if p_id_c else ""
                if pid_k:
                    plan_to_emp[pid_k] = ek
                employees[ek]["plan_qty"] += _safe_float(r.get(p_qty_c, 0.0), 0.0) if p_qty_c else 0.0

    # 3) Production_Actual -> Actual, Rejection, Rework, Shortage (join via Plan_ID or Logged_By)
    if actual_df is not None and not actual_df.empty:
        a_pid_c = _lp_find_col(actual_df, ["plan_id"])
        a_usr_c = _lp_find_col(actual_df, ["logged_by", "operator", "employee"])
        a_act_c = _lp_find_col(actual_df, ["actual_qty"])
        a_rej_c = _lp_find_col(actual_df, ["rejection_qty", "reject_qty"])
        a_rew_c = _lp_find_col(actual_df, ["rework_qty"])
        a_shr_c = _lp_find_col(actual_df, ["shortage_qty"])
        a_dt_c = _lp_find_col(actual_df, ["date", "actual_date"])
        for _, r in actual_df.iterrows():
            if a_dt_c and not _in_range(r.get(a_dt_c, "")):
                continue
            pid_k = _lp_norm_key(r.get(a_pid_c, "")) if a_pid_c else ""
            ek = plan_to_emp.get(pid_k, "")
            if not ek and a_usr_c:
                ek = _pc_match_emp_key(r.get(a_usr_c, ""), code_to_key, name_to_key)
            if not ek or ek not in employees:
                continue
            employees[ek]["actual_qty"] += _safe_float(r.get(a_act_c, 0.0), 0.0) if a_act_c else 0.0
            employees[ek]["reject_qty"] += _safe_float(r.get(a_rej_c, 0.0), 0.0) if a_rej_c else 0.0
            employees[ek]["rework_qty"] += _safe_float(r.get(a_rew_c, 0.0), 0.0) if a_rew_c else 0.0
            employees[ek]["shortage_qty"] += _safe_float(r.get(a_shr_c, 0.0), 0.0) if a_shr_c else 0.0

    # 4) Kaizen_Master -> Improvement Ideas
    if kaizen_df is not None and not kaizen_df.empty:
        k_emp_c = _lp_find_col(kaizen_df, ["submitted_by", "employee_name", "emp_name", "proposed_by", "owner", "name"])
        k_st_c = _lp_find_col(kaizen_df, ["status", "approval_status"])
        k_dt_c = _lp_find_col(kaizen_df, ["date", "submitted_date"])
        if k_emp_c:
            for _, r in kaizen_df.iterrows():
                if k_dt_c and not _in_range(r.get(k_dt_c, "")):
                    continue
                ek = _pc_match_emp_key(r.get(k_emp_c, ""), code_to_key, name_to_key)
                if not ek or ek not in employees:
                    continue
                employees[ek]["kaizen_total"] += 1
                st_val = _lp_clean_str(r.get(k_st_c, "")).lower() if k_st_c else ""
                if any(w in st_val for w in ("approv", "implement", "complet", "closed", "done")):
                    employees[ek]["kaizen_done"] += 1

    # 5) Employee_Tasks -> Assigned & Completed Tasks
    if task_df is not None and not task_df.empty:
        t_emp_c = _lp_find_col(task_df, ["assigned_to", "employee_name", "emp_name", "owner", "employee", "name"])
        t_st_c = _lp_find_col(task_df, ["status", "task_status"])
        t_dt_c = _lp_find_col(task_df, ["due_date", "date", "assigned_date"])
        if t_emp_c:
            for _, r in task_df.iterrows():
                if t_dt_c and not _in_range(r.get(t_dt_c, "")):
                    continue
                ek = _pc_match_emp_key(r.get(t_emp_c, ""), code_to_key, name_to_key)
                if not ek or ek not in employees:
                    continue
                employees[ek]["tasks_total"] += 1
                st_val = _lp_clean_str(r.get(t_st_c, "")).lower() if t_st_c else ""
                if any(w in st_val for w in ("complet", "closed", "done")):
                    employees[ek]["tasks_done"] += 1

    # 6) Customer NC Register -> NC count
    if nc_df is not None and not nc_df.empty:
        n_emp_c = _lp_find_col(nc_df, ["responsible", "owner", "employee_name", "assigned_to", "reported_by"])
        n_dt_c = _lp_find_col(nc_df, ["date", "nc_date"])
        if n_emp_c:
            for _, r in nc_df.iterrows():
                if n_dt_c and not _in_range(r.get(n_dt_c, "")):
                    continue
                ek = _pc_match_emp_key(r.get(n_emp_c, ""), code_to_key, name_to_key)
                if not ek or ek not in employees:
                    continue
                employees[ek]["nc_count"] += 1

    # Compute individual scores & rank
    rows = []
    wd = max(1.0, float(working_days))
    for emp in employees.values():
        # Attendance % (leave days + 0.25 per permission counted against working days)
        eff_absent = emp["leave_days"] + (emp["permission_count"] * 0.25)
        att_pct = max(0.0, min(100.0, round(((wd - eff_absent) / wd) * 100.0, 1)))

        # Production %
        has_prod = (emp["plan_qty"] > 0 or emp["actual_qty"] > 0)
        prod_pct = min(100.0, round((emp["actual_qty"] / emp["plan_qty"]) * 100.0, 1)) if emp["plan_qty"] > 0 else (100.0 if emp["actual_qty"] > 0 else None)

        # Quality %
        tot_out = emp["actual_qty"] + emp["reject_qty"] + emp["rework_qty"]
        has_qual = (tot_out > 0 or emp["nc_count"] > 0)
        if tot_out > 0:
            qual_pct = max(0.0, min(100.0, round((emp["actual_qty"] / tot_out) * 100.0 - (emp["nc_count"] * 5.0), 1)))
        elif emp["nc_count"] > 0:
            qual_pct = max(0.0, round(100.0 - (emp["nc_count"] * 10.0), 1))
        else:
            qual_pct = None

        # Tasks & Kaizen %
        has_task = emp["tasks_total"] > 0
        task_pct = round((emp["tasks_done"] / emp["tasks_total"]) * 100.0, 1) if has_task else None
        kaizen_bonus = min(15.0, emp["kaizen_total"] * 3.0 + emp["kaizen_done"] * 2.0)

        # Weighted overall score over active metrics
        weighted_sum = att_pct * 0.25
        weight_tot = 0.25
        if has_prod and prod_pct is not None:
            weighted_sum += prod_pct * 0.30
            weight_tot += 0.30
        if has_qual and qual_pct is not None:
            weighted_sum += qual_pct * 0.25
            weight_tot += 0.25
        if has_task and task_pct is not None:
            weighted_sum += task_pct * 0.20
            weight_tot += 0.20
        overall = min(100.0, round((weighted_sum / weight_tot) + kaizen_bonus, 1))
        grade, _bg, _bbg, _bfg = _pc_grade(overall)

        rows.append({
            "Emp Key": emp["emp_key"],
            "Emp Code": emp["emp_code"],
            "Employee Name": emp["emp_name"],
            "Department": emp["department"],
            "Designation": emp["designation"],
            "Overall %": overall,
            "Grade": grade,
            "Attendance %": att_pct,
            "Leaves": emp["leave_days"],
            "Permissions": emp["permission_count"],
            "Production %": prod_pct if prod_pct is not None else -1.0,
            "Plan Qty": emp["plan_qty"],
            "Actual Qty": emp["actual_qty"],
            "Quality %": qual_pct if qual_pct is not None else -1.0,
            "Rejection Qty": emp["reject_qty"],
            "Rework Qty": emp["rework_qty"],
            "NC Count": emp["nc_count"],
            "Tasks Done": emp["tasks_done"],
            "Tasks Total": emp["tasks_total"],
            "Task %": task_pct if task_pct is not None else -1.0,
            "Kaizen Total": emp["kaizen_total"],
            "Kaizen Done": emp["kaizen_done"],
        })

    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(
            ["Overall %", "Actual Qty", "Kaizen Total", "Employee Name"],
            ascending=[False, False, False, True],
        ).reset_index(drop=True)
        df_out.insert(0, "Rank", range(1, len(df_out) + 1))
    return df_out


def render_hr_performance_card_page(lookups: dict):
    _inject_live_prod_css()
    st.markdown(
        """
        <style>
        .pc-card {
            border-radius: 18px;
            padding: 16px 18px;
            color: #ffffff;
            margin-bottom: 16px;
            box-shadow: 0 10px 24px rgba(15, 23, 42, 0.16);
        }
        .pc-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
        .pc-rank { font-size: 0.72rem; font-weight: 800; background: rgba(255,255,255,0.22); padding: 3px 9px; border-radius: 999px; display: inline-block; margin-bottom: 4px; }
        .pc-name { font-size: 1.08rem; font-weight: 800; margin: 0; color: #ffffff; }
        .pc-sub  { font-size: 0.74rem; opacity: 0.92; margin: 2px 0 8px 0; color: #f8fafc; }
        .pc-grade { font-size: 1.35rem; font-weight: 900; padding: 6px 12px; border-radius: 12px; text-align: center; line-height: 1.05; }
        .pc-score-row { display: flex; justify-content: space-between; font-size: 0.80rem; font-weight: 700; margin: 4px 0 5px 0; }
        .pc-bar-bg { background: rgba(255,255,255,0.25); height: 8px; border-radius: 999px; overflow: hidden; margin-bottom: 10px; }
        .pc-bar-fg { background: #ffffff; height: 100%; border-radius: 999px; }
        .pc-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
        .pc-box {
            background: rgba(255,255,255,0.16);
            border: 1px solid rgba(255,255,255,0.22);
            border-radius: 11px;
            padding: 8px 10px;
        }
        .pc-box-title { font-size: 0.65rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.5px; opacity: 0.9; }
        .pc-box-main  { font-size: 1.02rem; font-weight: 800; margin: 2px 0; }
        .pc-box-sub   { font-size: 0.68rem; opacity: 0.93; line-height: 1.25; }
        @media (max-width: 768px) {
            .pc-grid { grid-template-columns: 1fr; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    today_ist = datetime.now(IST_TZ).date()
    st.markdown(
        f"""
        <div class="lp-hero">
            <h2>HR Employee Performance &amp; Rank Card Center</h2>
            <p>Live Attendance • Production Plan vs Actual • Quality (Rejection &amp; Rework) • Tasks • Kaizen • {today_ist.strftime('%b %Y')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    emp_df = load_local_df("Employee_Master", auto_pull_if_missing=True)
    leave_df = load_local_df("Leave_Requests", auto_pull_if_missing=True)
    plan_df = load_local_df("Production_Plan", auto_pull_if_missing=True)
    actual_df = load_local_df("Production_Actual", auto_pull_if_missing=True)
    kaizen_df = load_local_df("Kaizen_Master", auto_pull_if_missing=True)
    task_df = load_local_df("Employee_Tasks", auto_pull_if_missing=True)
    nc_df = load_local_df("Customer NC Register", auto_pull_if_missing=True)

    c1, c2, c3, c4 = st.columns([1.2, 1.1, 1.2, 1.5])
    with c1:
        period_mode = st.selectbox("Period", ["This Month", "All Time", "Custom Range"], key="pc_period")
    if period_mode == "This Month":
        s_dt = today_ist.replace(day=1)
        e_dt = today_ist
        wd_default = max(1, today_ist.day)
    elif period_mode == "All Time":
        s_dt, e_dt = None, None
        wd_default = 26
    else:
        s_dt = c2.date_input("From Date", value=today_ist.replace(day=1), key="pc_from")
        e_dt = c3.date_input("To Date", value=today_ist, key="pc_to")
        wd_default = max(1, (e_dt - s_dt).days + 1)

    with c2 if period_mode != "Custom Range" else st.container():
        working_days = st.number_input("Working Days (for Att %)", min_value=1, max_value=366, value=wd_default, step=1, key="pc_wd")

    df_perf = build_hr_performance_data(
        emp_df, leave_df, plan_df, actual_df, kaizen_df, task_df, nc_df,
        start_date=s_dt, end_date=e_dt, working_days=int(working_days),
    )

    if df_perf.empty:
        st.info("No employees found in **Employee_Master** yet. Add employees in **Masters → Employee_Master** to generate Rank Cards.")
        return

    dept_list = ["All Departments"] + sorted({str(x) for x in df_perf["Department"].tolist() if str(x).strip()})
    sel_dept = c3.selectbox("Department", dept_list, key="pc_dept") if period_mode != "Custom Range" else st.selectbox("Department", dept_list, key="pc_dept_c")
    search_emp = c4.text_input("Search Employee Name / Code", placeholder="e.g. Kumar, EMP-001...", key="pc_search")

    view_df = df_perf.copy()
    if sel_dept != "All Departments":
        view_df = view_df[view_df["Department"] == sel_dept]
    if search_emp.strip():
        q = search_emp.strip().lower()
        view_df = view_df[
            view_df["Employee Name"].str.lower().str.contains(q, na=False)
            | view_df["Emp Code"].str.lower().str.contains(q, na=False)
            | view_df["Designation"].str.lower().str.contains(q, na=False)
        ]

    # Top KPI Strip
    avg_overall = float(view_df["Overall %"].mean()) if not view_df.empty else 0.0
    avg_att = float(view_df["Attendance %"].mean()) if not view_df.empty else 0.0
    tot_leaves = float(view_df["Leaves"].sum()) if not view_df.empty else 0.0
    tot_perms = int(view_df["Permissions"].sum()) if not view_df.empty else 0
    tot_act = float(view_df["Actual Qty"].sum()) if not view_df.empty else 0.0
    tot_rej = float(view_df["Rejection Qty"].sum()) if not view_df.empty else 0.0
    tot_kzn = int(view_df["Kaizen Total"].sum()) if not view_df.empty else 0

    k1, k2, k3, k4, k5 = st.columns(5)
    for col, bg, lbl, val, sub in [
        (k1, "linear-gradient(135deg,#0284c7,#2563eb)", "EMPLOYEES SHOWN", f"{len(view_df)} / {len(df_perf)}", f"Dept: {sel_dept}"),
        (k2, "linear-gradient(135deg,#7c3aed,#a855f7)", "AVG OVERALL SCORE", f"{avg_overall:.1f}%", "Weighted Rank Score"),
        (k3, "linear-gradient(135deg,#059669,#10b981)", "AVG ATTENDANCE", f"{avg_att:.1f}%", f"Leaves: {tot_leaves:g} • Perm: {tot_perms}"),
        (k4, "linear-gradient(135deg,#d97706,#f59e0b)", "PROD ACTUAL / REJ", f"{tot_act:,.0f} / {tot_rej:,.0f}", "Good / Scrap Qty"),
        (k5, "linear-gradient(135deg,#e11d48,#f43f5e)", "KAIZEN IDEAS", f"{tot_kzn}", f"Done: {int(view_df['Kaizen Done'].sum()) if not view_df.empty else 0}"),
    ]:
        col.markdown(
            f'<div class="lp-kpi-card" style="background:{bg};"><div class="lp-kpi-label">{lbl}</div><div class="lp-kpi-value">{val}</div><div class="lp-kpi-sub">{sub}</div></div>',
            unsafe_allow_html=True,
        )

    st.caption("Score Formula: **Attendance (25%)** + **Production (30%)** + **Quality (25%)** + **Tasks (20%)** + **Kaizen Bonus** (auto-adjusted when a role has no Production/Task entries).")

    tab_cards, tab_tbl, tab_chart = st.tabs(["Individual Rank Cards", "Leaderboard Table & Export", "Score Comparison Chart"])

    with tab_cards:
        if view_df.empty:
            st.info("No employees match your filter.")
        else:
            emp_pick_list = ["All Employees (Grid View)"] + [
                f"#{int(r['Rank'])} • {r['Emp Code']} - {r['Employee Name']} ({r['Overall %']:.1f}%)"
                for _, r in view_df.iterrows()
            ]
            picked_emp = st.selectbox("View Single Employee Rank Card or All", emp_pick_list, key="pc_pick_emp")
            if picked_emp != "All Employees (Grid View)":
                sel_idx = emp_pick_list.index(picked_emp) - 1
                cards_df = view_df.iloc[[sel_idx]]
            else:
                cards_df = view_df

            cards_per_row = 1 if len(cards_df) == 1 else 3
            chunks = [cards_df.iloc[i : i + cards_per_row] for i in range(0, len(cards_df), cards_per_row)]
            for chunk in chunks:
                cols = st.columns(cards_per_row)
                for col, (_, r) in zip(cols, chunk.iterrows()):
                    grade, bg, bbg, bfg = _pc_grade(float(r["Overall %"]))
                    pct_bar = min(max(float(r["Overall %"]), 0.0), 100.0)
                    prod_txt = f"{r['Production %']:.1f}%" if r["Production %"] >= 0 else "N/A"
                    qual_txt = f"{r['Quality %']:.1f}%" if r["Quality %"] >= 0 else "N/A"
                    task_txt = f"{r['Task %']:.1f}%" if r["Task %"] >= 0 else "N/A"
                    medal = {1: "🥇 ", 2: "🥈 ", 3: "🥉 "}.get(int(r["Rank"]), "")
                    _badges = []
                    if float(r["Overall %"]) >= 90: _badges.append("⭐ Star")
                    if float(r["Rejection Qty"]) == 0 and float(r["Actual Qty"]) > 0: _badges.append("🛡️ Zero Defect")
                    if int(r["Kaizen Total"]) >= 1: _badges.append("💡 Kaizen")
                    if float(r["Production %"]) >= 100: _badges.append("🚀 Target Hit")
                    badge_strip = " ".join(f'<span style="background:rgba(255,255,255,0.24);border-radius:999px;padding:1px 7px;font-size:0.62rem;font-weight:800;margin-right:3px;">{b}</span>' for b in _badges)
                    col.markdown(
                        f"""
                        <div class="pc-card" style="background:{bg};">
                            <div class="pc-top">
                                <div>
                                    <span class="pc-rank">{medal}RANK #{int(r['Rank'])} • {html.escape(str(r['Emp Code']))}</span><div style="margin-top:3px;">{badge_strip}</div>
                                    <div class="pc-name">{html.escape(str(r['Employee Name']))}</div>
                                    <div class="pc-sub">{html.escape(str(r['Department']))} • {html.escape(str(r['Designation']))}</div>
                                </div>
                                <div class="pc-grade" style="background:{bbg};color:{bfg};">
                                    {grade}<div style="font-size:0.62rem;font-weight:700;">GRADE</div>
                                </div>
                            </div>
                            <div class="pc-score-row">
                                <span>OVERALL PERFORMANCE</span>
                                <span>{r['Overall %']:.1f}%</span>
                            </div>
                            <div class="pc-bar-bg"><div class="pc-bar-fg" style="width:{pct_bar:.1f}%;"></div></div>
                            <div class="pc-grid">
                                <div class="pc-box">
                                    <div class="pc-box-title">Attendance</div>
                                    <div class="pc-box-main">{r['Attendance %']:.1f}%</div>
                                    <div class="pc-box-sub">Leave: {r['Leaves']:g} day(s)<br>Permission: {int(r['Permissions'])}</div>
                                </div>
                                <div class="pc-box">
                                    <div class="pc-box-title">Quality</div>
                                    <div class="pc-box-main">{qual_txt}</div>
                                    <div class="pc-box-sub">Reject: {r['Rejection Qty']:g} • Rework: {r['Rework Qty']:g}<br>Cust NC: {int(r['NC Count'])}</div>
                                </div>
                                <div class="pc-box">
                                    <div class="pc-box-title">Production</div>
                                    <div class="pc-box-main">{prod_txt}</div>
                                    <div class="pc-box-sub">Plan: {r['Plan Qty']:,.0f}<br>Actual: {r['Actual Qty']:,.0f}</div>
                                </div>
                                <div class="pc-box">
                                    <div class="pc-box-title">Tasks &amp; Kaizen</div>
                                    <div class="pc-box-main">{task_txt}</div>
                                    <div class="pc-box-sub">Tasks: {int(r['Tasks Done'])}/{int(r['Tasks Total'])}<br>Kaizen: {int(r['Kaizen Total'])} (Done {int(r['Kaizen Done'])})</div>
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    with tab_tbl:
        disp_cols = [
            "Rank", "Emp Code", "Employee Name", "Department", "Designation",
            "Overall %", "Grade", "Attendance %", "Leaves", "Permissions",
            "Plan Qty", "Actual Qty", "Rejection Qty", "Rework Qty", "NC Count",
            "Tasks Done", "Tasks Total", "Kaizen Total", "Kaizen Done",
        ]
        exp_df = view_df[disp_cols].copy()
        st.dataframe(exp_df, use_container_width=True, hide_index=True, height=420)
        d1, d2 = st.columns(2)
        d1.download_button(
            "Download Performance Rank Card CSV",
            data=exp_df.to_csv(index=False).encode("utf-8"),
            file_name=f"kalpana_hr_rank_cards_{today_ist.isoformat()}.csv",
            mime="text/csv",
            key="pc_dl_csv",
        )
        if not exp_df.empty and "dataframe_to_xlsx_bytes" in globals():
            try:
                x_res = dataframe_to_xlsx_bytes(exp_df, "HR_Performance")
                xb, xe, xm = x_res if (isinstance(x_res, tuple) and len(x_res) == 3) else (x_res, "xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                d2.download_button(
                    "Download Performance Rank Card Excel",
                    data=xb,
                    file_name=f"kalpana_hr_rank_cards_{today_ist.isoformat()}.{xe}",
                    mime=xm,
                    key="pc_dl_xlsx",
                )
            except Exception as _xe:
                d2.caption(f"Excel export unavailable: {_xe}")

    with tab_chart:
        top_chart = view_df.head(15)[["Employee Name", "Overall %", "Attendance %"]].copy()
        if top_chart.empty:
            st.info("No data available to plot.")
        else:
            st.bar_chart(top_chart.set_index("Employee Name"), height=360)


# ================= 3D HUMAN MOTIVATION MASCOT (ZERO LAG SVG/CSS), TARGET METER & EXCEPTION REPORT =================
_MOTIVATION_QUOTES = [
    "Super work! Every single entry builds Kalpana excellence!",
    "Semma speed! Quality + Speed = World-Class Motors!",
    "Awesome teamwork! Small daily wins create big results!",
    "Zero defect mindset! Proud of your accuracy today!",
    "Keep shining! Today's hard work powers tomorrow's growth!",
    "Target crusher! Great job updating live ERP data!",
]


def _human_mascot_3d_svg() -> str:
    """Ultra-lightweight pure inline SVG 3D-shaded waving engineer mascot (0 KB network, <1 ms render)."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="84" height="92" viewBox="0 0 84 92">'
        '<defs>'
        '<radialGradient id="skin3d" cx="35%" cy="30%" r="65%"><stop offset="0%" stop-color="#ffe4c4"/><stop offset="100%" stop-color="#f1b47b"/></radialGradient>'
        '<linearGradient id="suit3d" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#1d4ed8"/></linearGradient>'
        '<linearGradient id="hat3d" x1="0%" y1="0%" x2="0%" y2="100%"><stop offset="0%" stop-color="#fde047"/><stop offset="100%" stop-color="#d97706"/></linearGradient>'
        '</defs>'
        '<ellipse cx="42" cy="86" rx="22" ry="4" fill="rgba(15,23,42,0.22)"/>'
        # Waving arm
        '<g class="mascot-arm">'
        '<path d="M58 53 Q72 42 75 28" stroke="#1d4ed8" stroke-width="10" stroke-linecap="round" fill="none"/>'
        '<circle cx="75" cy="26" r="6" fill="url(#skin3d)" stroke="#b45309" stroke-width="0.8"/>'
        '</g>'
        # Left arm
        '<path d="M26 53 Q14 60 15 70" stroke="#1d4ed8" stroke-width="10" stroke-linecap="round" fill="none"/>'
        '<circle cx="15" cy="72" r="5.5" fill="url(#skin3d)" stroke="#b45309" stroke-width="0.8"/>'
        # Body / Jacket
        '<path d="M22 82 L26 48 Q42 42 58 48 L62 82 Z" fill="url(#suit3d)" stroke="#091e3a" stroke-width="1.4"/>'
        '<rect x="37" y="50" width="10" height="22" rx="4" fill="#ffffff" opacity="0.9"/>'
        '<circle cx="42" cy="58" r="2.2" fill="#f59e0b"/>'
        # Head
        '<circle cx="42" cy="32" r="15" fill="url(#skin3d)" stroke="#9a3412" stroke-width="0.9"/>'
        # Eyes + Smile
        '<circle cx="37" cy="30" r="2.1" fill="#0f172a"/>'
        '<circle cx="47" cy="30" r="2.1" fill="#0f172a"/>'
        '<circle cx="37.8" cy="29.3" r="0.7" fill="#ffffff"/>'
        '<circle cx="47.8" cy="29.3" r="0.7" fill="#ffffff"/>'
        '<path d="M35 37 Q42 43 49 37" stroke="#991b1b" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
        # Hardhat (3D engineer look)
        '<path d="M25 26 Q42 9 59 26 Z" fill="url(#hat3d)" stroke="#92400e" stroke-width="1.2"/>'
        '<rect x="23" y="24" width="38" height="4.5" rx="2.2" fill="#f59e0b" stroke="#92400e" stroke-width="0.9"/>'
        '<circle cx="42" cy="18" r="3.2" fill="#ffffff" opacity="0.85"/>'
        # Star badge
        '<text x="68" y="16" font-size="13">⭐</text>'
        '</svg>'
    )


_BUILTIN_MASCOT_DATA_URI = "data:image/jpeg;base64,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"


def _load_mascot_data_uri() -> str:
    """Load real 3D engineer mascot image from local disk if present, else use built-in crisp 3D mascot."""
    cached = st.session_state.get("_mascot_uri_cached")
    if cached:
        return cached
    base_dir = Path(__file__).resolve().parent
    candidates = []
    for folder in (base_dir / "assets", base_dir / "motors", base_dir, Path("assets"), Path("motors"), Path(".")):
        for name in ("mascot_3d.png", "mascot_3d.jpg", "mascot_3d.jpeg", "mascot_3d.webp", "mascot.png", "mascot.jpg"):
            candidates.append(folder / name)
    for fp in candidates:
        try:
            if fp.exists() and fp.is_file():
                ext = fp.suffix.lower().lstrip(".")
                mime = "jpeg" if ext in ("jpg", "jpeg") else ext
                uri = f"data:image/{mime};base64,{base64.b64encode(fp.read_bytes()).decode('ascii')}"
                st.session_state["_mascot_uri_cached"] = uri
                return uri
        except Exception:
            continue
    return _BUILTIN_MASCOT_DATA_URI


def _human_mascot_html(size_px: int = 84, extra_style: str = "", rounded: bool = True) -> str:
    """Render realistic 3D animated engineer mascot (local image with CSS 3D motion, SVG fallback)."""
    uri = _load_mascot_data_uri()
    if uri:
        rad = "50%" if rounded else "14px"
        return (
            f'<img src="{uri}" alt="ERP 3D Assistant" '
            f'style="width:{size_px}px;height:{size_px}px;object-fit:cover;object-position:top center;'
            f'border-radius:{rad};border:2.5px solid #93c5fd;'
            f'box-shadow:0 8px 20px rgba(29,78,216,0.22);background:#ffffff;'
            f'animation:mascotBreathe 3.2s ease-in-out infinite;{extra_style}"/>'
        )
    scale = round(size_px / 84.0, 2)
    return (
        f'<div style="width:{size_px}px;height:{size_px}px;display:flex;align-items:center;'
        f'justify-content:center;overflow:hidden;flex-shrink:0;{extra_style}">'
        f'<div style="transform:scale({scale});transform-origin:center center;">{_human_mascot_3d_svg()}</div></div>'
    )


def render_motivation_toast():
    """Show zero-lag 3D waving human mascot popup on login or after any saved entry."""
    ev = st.session_state.get("_motivate_event")
    if not ev:
        return
    if time.time() - float(ev.get("ts", 0)) > 12:
        st.session_state.pop("_motivate_event", None)
        return
    user_nm = str((st.session_state.get("auth_user") or {}).get("name", "Champion")).split()[0]
    quote = _MOTIVATION_QUOTES[int(ev.get("ts", 0)) % len(_MOTIVATION_QUOTES)]
    if ev.get("action") == "login":
        heading = f"Welcome, {escape(user_nm)}!"
        sub = "Ready to rock today's targets!"
    else:
        sh_lbl = PAGE_LABELS.get(ev.get("sheet", ""), str(ev.get("sheet", "ERP")).replace("_", " "))
        heading = f"Awesome, {escape(user_nm)}! Entry Saved!"
        sub = f"{escape(sh_lbl)} updated live."

    st.markdown(
        f"""
        <style>
        @keyframes mascotPop {{
            0% {{ transform: translateY(40px) scale(0.72); opacity: 0; }}
            12% {{ transform: translateY(-6px) scale(1.04); opacity: 1; }}
            20% {{ transform: translateY(0px) scale(1); opacity: 1; }}
            86% {{ transform: translateY(0px) scale(1); opacity: 1; }}
            100% {{ transform: translateY(24px) scale(0.92); opacity: 0; pointer-events: none; }}
        }}
        @keyframes armWave {{
            0%, 100% {{ transform: rotate(0deg); transform-origin: 58px 53px; }}
            50% {{ transform: rotate(-16deg); transform-origin: 58px 53px; }}
        }}
        .mascot-arm {{ animation: armWave 0.65s ease-in-out infinite; }}
        .mascot-toast {{
            position: fixed;
            bottom: 20px;
            right: 22px;
            z-index: 99999;
            display: flex;
            align-items: center;
            gap: 10px;
            background: linear-gradient(135deg, #091e3a 0%, #1d4ed8 48%, #059669 100%);
            color: #ffffff;
            padding: 10px 16px 10px 10px;
            border-radius: 18px;
            border: 2px solid #fde047;
            box-shadow: 0 14px 36px rgba(9, 30, 58, 0.38);
            max-width: 340px;
            animation: mascotPop 5.2s ease forwards;
        }}
        .mascot-title {{ font-size: 0.92rem; font-weight: 900; color: #fde047; line-height: 1.2; }}
        .mascot-sub {{ font-size: 0.76rem; font-weight: 700; color: #e0f2fe; margin-top: 2px; }}
        .mascot-quote {{ font-size: 0.72rem; font-style: italic; color: #ffffff; margin-top: 3px; opacity: 0.95; }}
        </style>
        <div class="mascot-toast">
            <div>{_human_mascot_html(size_px=72)}</div>
            <div>
                <div class="mascot-title">🎉 {heading}</div>
                <div class="mascot-sub">{sub}</div>
                <div class="mascot-quote">"{escape(quote)}"</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.session_state.pop("_motivate_event", None)


def render_daily_target_thermometer():
    """Compact live Factory Daily Production Goal bar (reads cached mem_df_* only — 0 lag!)."""
    df_p = st.session_state.get("mem_df_Production_Plan")
    df_a = st.session_state.get("mem_df_Production_Actual")
    if (df_p is None or df_p.empty) and (df_a is None or df_a.empty):
        return
    today_ist = datetime.now(IST_TZ).date()
    tot_p = tot_a = 0.0
    if df_p is not None and not df_p.empty:
        p_dt_c = _lp_find_col(df_p, ["date", "plan_date"])
        p_q_c = _lp_find_col(df_p, ["plan_qty"])
        if p_q_c:
            sub_p = df_p[df_p[p_dt_c].map(lambda v: try_parse_date(str(v)) == today_ist)] if p_dt_c else df_p
            tot_p = float(_lp_to_num(sub_p[p_q_c]).sum())
    if df_a is not None and not df_a.empty:
        a_dt_c = _lp_find_col(df_a, ["date", "actual_date"])
        a_q_c = _lp_find_col(df_a, ["actual_qty"])
        if a_q_c:
            sub_a = df_a[df_a[a_dt_c].map(lambda v: try_parse_date(str(v)) == today_ist)] if a_dt_c else df_a
            tot_a = float(_lp_to_num(sub_a[a_q_c]).sum())
    if tot_p <= 0 and tot_a <= 0:
        return
    pct = round((tot_a / tot_p) * 100.0, 1) if tot_p > 0 else 100.0
    bar_w = min(100.0, max(0.0, pct))
    bar_clr = "linear-gradient(90deg,#059669,#34d399)" if pct >= 85 else ("linear-gradient(90deg,#d97706,#fbbf24)" if pct >= 50 else "linear-gradient(90deg,#dc2626,#fb7185)")
    st.markdown(
        f'<div style="background:#ffffff;border:1.5px solid #93c5fd;border-radius:10px;padding:7px 12px;margin:4px 0 8px 0;box-shadow:0 3px 10px rgba(15,23,42,0.08);">'
        f'<div style="display:flex;justify-content:space-between;font-size:0.78rem;font-weight:800;color:#0f172a;margin-bottom:4px;">'
        f'<span>🎯 Today Factory Production Goal ({today_ist.strftime("%d %b %Y")})</span>'
        f'<span>{tot_a:,.0f} / {tot_p:,.0f} Nos ({pct:.1f}%)</span></div>'
        f'<div style="background:#e2e8f0;height:11px;border-radius:999px;overflow:hidden;">'
        f'<div style="background:{bar_clr};width:{bar_w:.1f}%;height:100%;border-radius:999px;transition:width 0.4s ease;"></div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )


def render_exception_fast_report(lookups: dict):
    """10-Second Exception-Only Report + 30-Day Production vs Rejection Trend (cached, ultra-fast)."""
    with st.expander("⚡ 10-Second Exception Report & 30-Day Production Trend", expanded=False):
        df_l = load_local_df("Live_Tracking", auto_pull_if_missing=False)
        df_op = _filter_live_sale_orders_open_partial_pending(df_l) if not df_l.empty else pd.DataFrame()
        del_c = next((c for c in df_op.columns if "delivery" in c and "date" in c), None) if not df_op.empty else None
        sh_c = next((c for c in df_op.columns if "shortage" in c and "item" in c), None) if not df_op.empty else None
        over_sh = 0
        if not df_op.empty and del_c and sh_c:
            td = date.today()
            over_sh = int(sum(
                1 for _, r in df_op.iterrows()
                if classify_delivery_3_categories(r.get(del_c, ""), td)[0] == "CROSSED"
                and len(split_shortage_entries(r.get(sh_c, ""))) > 0
            ))
        df_nc = load_local_df("Customer NC Register", auto_pull_if_missing=False)
        df_bd = load_local_df("Breakdown Register", auto_pull_if_missing=False)
        df_a = load_local_df("Production_Actual", auto_pull_if_missing=False)

        e1, e2, e3, e4 = st.columns(4)
        e1.markdown(f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Overdue + Shortage SOs</div><div class="kpi-val">{over_sh}</div><div class="kpi-detail">Immediate Action</div></div>', unsafe_allow_html=True)
        e2.markdown(f'<div class="kpi-card kpi-amber"><div class="kpi-label">Customer NC Entries</div><div class="kpi-val">{len(df_nc)}</div><div class="kpi-detail">Quality Review</div></div>', unsafe_allow_html=True)
        e3.markdown(f'<div class="kpi-card kpi-purple"><div class="kpi-label">Breakdown Records</div><div class="kpi-val">{len(df_bd)}</div><div class="kpi-detail">Maintenance Check</div></div>', unsafe_allow_html=True)
        e4.markdown(f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Production Log Rows</div><div class="kpi-val">{len(df_a)}</div><div class="kpi-detail">Last Synced</div></div>', unsafe_allow_html=True)

        if df_a is not None and not df_a.empty:
            a_dt_c = _lp_find_col(df_a, ["date", "actual_date"])
            a_act_c = _lp_find_col(df_a, ["actual_qty"])
            a_rej_c = _lp_find_col(df_a, ["rejection_qty", "reject_qty"])
            if a_dt_c and a_act_c:
                tr = df_a.copy()
                tr["_dt"] = tr[a_dt_c].map(lambda v: try_parse_date(str(v)))
                tr = tr[tr["_dt"].notna()].copy()
                cutoff = date.today() - timedelta(days=30)
                tr = tr[tr["_dt"] >= cutoff]
                if not tr.empty:
                    tr["_act"] = _lp_to_num(tr[a_act_c])
                    tr["_rej"] = _lp_to_num(tr[a_rej_c]) if a_rej_c else 0.0
                    daily = tr.groupby("_dt", as_index=True)[["_act", "_rej"]].sum().rename(columns={"_act": "Actual Qty", "_rej": "Rejection Qty"})
                    st.markdown("**📈 Last 30 Days — Production Actual vs Rejection Trend**")
                    st.line_chart(daily, height=240)
                else:
                    st.info("No Production_Actual rows in the last 30 days.")


# ================= SMART INTELLIGENCE SUITE (ALERTS, SEARCH, MD REPORT, JOB CARD, PRIORITY) =================
def _build_common_shortage_priority_df(df_sh_pending: pd.DataFrame) -> pd.DataFrame:
    """Group Pending SO Shortage Materials by Item Code / Material to show Purchase Priority."""
    cols = ["Priority Rank", "Item Code", "Shortage Material", "Affected SO Count", "Total Shortage Qty", "Affected Customers", "Sale Order Numbers"]
    if df_sh_pending is None or df_sh_pending.empty:
        return pd.DataFrame(columns=cols)
    work = df_sh_pending.copy()
    work["_qty_num"] = pd.to_numeric(work["Shortage Qty (Nos)"], errors="coerce").fillna(0.0)
    work["_grp_key"] = work.apply(
        lambda r: normalize_text_key(r["Item Code"]) if str(r.get("Item Code", "-")).strip() not in ("", "-") else normalize_text_key(r.get("Shortage Material", "")),
        axis=1,
    )
    rows = []
    for _, grp in work.groupby("_grp_key"):
        item_code = str(grp["Item Code"].iloc[0] or "-")
        mat_name = str(grp["Shortage Material"].iloc[0] or "-")
        so_list = sorted({str(x).strip() for x in grp["Sale Order Number"].tolist() if str(x).strip() and str(x).strip() != "-"})
        cust_list = sorted({str(x).strip() for x in grp["Customer Name"].tolist() if str(x).strip() and str(x).strip() != "-"})
        tot_qty = float(grp["_qty_num"].sum())
        rows.append({
            "Item Code": item_code,
            "Shortage Material": mat_name,
            "Affected SO Count": len(so_list),
            "Total Shortage Qty": int(round(tot_qty)) if tot_qty > 0 else 0,
            "Affected Customers": ", ".join(cust_list[:4]) + (f" (+{len(cust_list)-4})" if len(cust_list) > 4 else ""),
            "Sale Order Numbers": ", ".join(so_list[:6]) + (f" (+{len(so_list)-6})" if len(so_list) > 6 else ""),
        })
    df_out = pd.DataFrame(rows)
    if not df_out.empty:
        df_out = df_out.sort_values(["Affected SO Count", "Total Shortage Qty"], ascending=[False, False]).reset_index(drop=True)
        df_out.insert(0, "Priority Rank", range(1, len(df_out) + 1))
    return df_out


def _build_md_morning_report_html(lookups: dict) -> str:
    """Comprehensive Executive Overall MD Report (printable HTML / Save as PDF, 100% offline-ready)."""
    prof = get_company_profile()
    now_ist = datetime.now(IST_TZ)
    now_str = now_ist.strftime("%d %b %Y, %I:%M %p IST")
    logo_uri = _load_logo_data_uri()
    iso_uri = _load_iso_logo_data_uri()

    # --- 1. Live Sale Order & Shortage Metrics ---
    df_live = load_local_df("Live_Tracking", auto_pull_if_missing=False)
    df_open = _filter_live_sale_orders_open_partial_pending(df_live) if not df_live.empty else pd.DataFrame()
    df_mapped = apply_customer_name_mapping(df_open, lookups) if not df_open.empty else pd.DataFrame()
    del_col = next((c for c in df_mapped.columns if "delivery" in c and "date" in c), None) if not df_mapped.empty else None
    df_cat = attach_delivery_category_column(df_mapped, del_col) if not df_mapped.empty else pd.DataFrame()

    n_all = len(df_cat)
    n_cr = int((df_cat["_del_cat_code"] == "CROSSED").sum()) if n_all else 0
    n_7d = int((df_cat["_del_cat_code"] == "WITHIN_7_DAYS").sum()) if n_all else 0
    n_up = int((df_cat["_del_cat_code"] == "UPCOMING").sum()) if n_all else 0
    cr_pct = round((n_cr / n_all) * 100, 1) if n_all else 0.0

    df_sh = _build_pending_so_shortage_materials_df(df_open, lookups) if not df_open.empty else pd.DataFrame()
    df_prio = _build_common_shortage_priority_df(df_sh)
    sh_col = next((c for c in df_open.columns if "shortage" in c and "item" in c), None) if not df_open.empty else None
    pur_col = next((c for c in df_open.columns if "purchase" in c and "item" in c), None) if not df_open.empty else None
    sh_orders_cnt = int(df_open[sh_col].apply(lambda v: len(split_shortage_entries(v)) > 0).sum()) if (not df_open.empty and sh_col) else 0
    sh_pct = round((sh_orders_cnt / n_all) * 100, 1) if n_all else 0.0

    # Purchase Pending: Orders with shortage items where Purchase Items is still blank
    pur_pending_rows = []
    if not df_open.empty and sh_col:
        so_c0 = next((c for c in df_open.columns if "so_number" in c or "so_no" in c or "sale_order" in c), None)
        cu_c0 = next((c for c in df_open.columns if "customer" in c and "name" in c), None)
        mot_c0 = next((c for c in df_open.columns if "motor" in c), None)
        del_c0 = next((c for c in df_open.columns if "delivery" in c and "date" in c), None)
        for _, rw in df_open.iterrows():
            ents = split_shortage_entries(rw.get(sh_col, ""))
            if not ents:
                continue
            pv = str(rw.get(pur_col, "")).strip() if pur_col else ""
            if not pv or pv in ("-", "—", "nan", "None"):
                pur_pending_rows.append((
                    str(rw.get(so_c0, "-")).strip() if so_c0 else "-",
                    str(rw.get(cu_c0, "-")).strip() if cu_c0 else "-",
                    str(rw.get(mot_c0, "-")).strip() if mot_c0 else "-",
                    str(rw.get(del_c0, "-")).strip() if del_c0 else "-",
                    len(ents),
                ))
    n_pur_pend = len(pur_pending_rows)

    # --- 2. Overdue Sale Orders Table (Top 25) ---
    cr_rows_html = ""
    if n_cr > 0:
        so_c = next((c for c in df_cat.columns if "so_number" in c or "so_no" in c or "sale_order" in c), None)
        cu_c = next((c for c in df_cat.columns if "customer" in c and "name" in c), None)
        mt_c = next((c for c in df_cat.columns if "motor" in c), None)
        qt_c = next((c for c in df_cat.columns if "qty" in c or "quantity" in c), None)
        sh_c = next((c for c in df_cat.columns if "shortage" in c and "item" in c), None)
        sub_cr = df_cat[df_cat["_del_cat_code"] == "CROSSED"].head(25)
        for i, (_, rw) in enumerate(sub_cr.iterrows(), 1):
            sh_n = len(split_shortage_entries(rw.get(sh_c, ""))) if sh_c else 0
            sh_badge = f'<span class="tag-red">{sh_n} Short</span>' if sh_n else '<span class="tag-ok">Ready</span>'
            cr_rows_html += (
                f"<tr><td>{i}</td>"
                f"<td><b>{escape(str(rw.get(so_c, '-')))}</b></td>"
                f"<td>{escape(str(rw.get(cu_c, '-')))}</td>"
                f"<td>{escape(str(rw.get(mt_c, '-'))[:48])}</td>"
                f"<td style='text-align:center'>{escape(str(rw.get(qt_c, '-')))}</td>"
                f"<td style='color:#b91c1c;font-weight:700'>{escape(str(rw.get(del_col, '-')))}</td>"
                f"<td style='text-align:center'>{sh_badge}</td></tr>"
            )
    else:
        cr_rows_html = "<tr><td colspan='7' style='text-align:center;color:#059669;font-weight:700;'>No Date Crossed orders!</td></tr>"

    # --- 3. Common Shortage / Purchase Priority Table (Top 20) ---
    prio_html = ""
    if not df_prio.empty:
        for i, (_, rw) in enumerate(df_prio.head(20).iterrows(), 1):
            vals = [escape(str(v)) for v in rw.tolist()]
            prio_html += "<tr>" + "".join(f"<td>{v}</td>" for v in vals) + "</tr>"
        prio_hdr = "<tr>" + "".join(f"<th>{escape(str(c))}</th>" for c in df_prio.columns) + "</tr>"
    else:
        prio_hdr = "<tr><th>Info</th></tr>"
        prio_html = "<tr><td style='text-align:center;color:#059669;'>No pending shortage materials found in loaded cache.</td></tr>"

    # --- 4. Purchase Pending Table (Top 15) ---
    pur_html = ""
    if pur_pending_rows:
        for i, (so_v, cu_v, mt_v, dl_v, cnt_v) in enumerate(pur_pending_rows[:15], 1):
            pur_html += (
                f"<tr><td>{i}</td><td><b>{escape(so_v)}</b></td><td>{escape(cu_v)}</td>"
                f"<td>{escape(mt_v[:44])}</td><td>{escape(dl_v)}</td>"
                f"<td style='text-align:center'><span class='tag-amber'>{cnt_v} Pending</span></td></tr>"
            )
    else:
        pur_html = "<tr><td colspan='6' style='text-align:center;color:#059669;font-weight:700;'>All shortage orders have Purchase updates!</td></tr>"

    # --- 5. Production vs Rejection 30-Day Trend SVG Chart ---
    df_act = st.session_state.get("mem_df_Production_Actual", pd.DataFrame())
    trend_svg = "<div style='color:#64748b;font-size:12px;padding:12px;'>Open Production Actual once to populate the 30-day trend chart.</div>"
    total_act_30 = total_rej_30 = 0
    if df_act is not None and not df_act.empty:
        dt_c = next((c for c in df_act.columns if "date" in c), None)
        ac_c = next((c for c in df_act.columns if "actual" in c or "produced" in c or "ok_qty" in c or c == "qty"), None)
        rj_c = next((c for c in df_act.columns if "reject" in c or "rej" in c), None)
        if dt_c and ac_c:
            tmp = df_act.copy()
            tmp["_d"] = pd.to_datetime(tmp[dt_c], errors="coerce", dayfirst=True)
            tmp["_a"] = pd.to_numeric(tmp[ac_c], errors="coerce").fillna(0)
            tmp["_r"] = pd.to_numeric(tmp[rj_c], errors="coerce").fillna(0) if rj_c else 0
            cutoff = pd.Timestamp.now() - pd.Timedelta(days=30)
            tmp = tmp[tmp["_d"] >= cutoff]
            if not tmp.empty:
                grp = tmp.groupby(tmp["_d"].dt.strftime("%d %b"), sort=False)[["_a", "_r"]].sum().tail(15)
                total_act_30 = int(grp["_a"].sum())
                total_rej_30 = int(grp["_r"].sum())
                max_v = max(1.0, float(grp["_a"].max()))
                bw = max(14, int(580 / max(1, len(grp))) - 8)
                bars = []
                for idx_b, (lbl_b, rb) in enumerate(grp.iterrows()):
                    x = 46 + idx_b * (bw + 8)
                    h_a = int((float(rb["_a"]) / max_v) * 115)
                    h_r = int((float(rb["_r"]) / max_v) * 115)
                    bars.append(
                        f'<rect x="{x}" y="{135 - h_a}" width="{bw}" height="{h_a}" rx="3" fill="#0284c7"/>'
                        f'<rect x="{x + 2}" y="{135 - h_r}" width="{max(4, bw - 4)}" height="{h_r}" rx="2" fill="#dc2626"/>'
                        f'<text x="{x + bw/2}" y="150" font-size="8.5" text-anchor="middle" fill="#334155">{escape(str(lbl_b))}</text>'
                    )
                trend_svg = (
                    f'<svg viewBox="0 0 680 165" width="100%" style="max-height:175px;background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;">'
                    f'<line x1="38" y1="20" x2="38" y2="136" stroke="#94a3b8"/>'
                    f'<line x1="38" y1="136" x2="665" y2="136" stroke="#94a3b8"/>'
                    + "".join(bars) +
                    f'<text x="46" y="14" font-size="10" font-weight="bold" fill="#0284c7">■ Output: {total_act_30:,}</text>'
                    f'<text x="175" y="14" font-size="10" font-weight="bold" fill="#dc2626">■ Rejection: {total_rej_30:,}</text>'
                    f'</svg>'
                )

    # --- 6. Manpower / Leave & Quality NC & Breakdown Snapshot ---
    df_lv = st.session_state.get("mem_df_Leave_Requests", pd.DataFrame())
    df_nc = st.session_state.get("mem_df_Customer NC Register", pd.DataFrame())
    df_bd = st.session_state.get("mem_df_Breakdown Register", pd.DataFrame())
    n_lv = len(df_lv) if df_lv is not None else 0
    n_nc = len(df_nc) if df_nc is not None else 0
    n_bd = len(df_bd) if df_bd is not None else 0

    lv_pend = 0
    if df_lv is not None and not df_lv.empty:
        st_c = next((c for c in df_lv.columns if "status" in c), None)
        if st_c:
            lv_pend = int(df_lv[st_c].astype(str).str.lower().str.contains("pend|open|wait", na=False).sum())

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/><title>Kalpana Overall MD Report - {escape(now_str)}</title>
<style>
@page {{ size: A4 landscape; margin: 10mm; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif; background: #f1f5f9; color: #0f172a; margin: 0; padding: 14px; }}
.sheet {{ max-width: 1120px; margin: 0 auto; background: #ffffff; border-radius: 12px; padding: 18px 22px; box-shadow: 0 10px 28px rgba(15,23,42,0.12); }}
.hdr {{ display: flex; align-items: center; justify-content: space-between; border-bottom: 3px solid #1d4ed8; padding-bottom: 10px; margin-bottom: 14px; }}
.hdr-left {{ display: flex; align-items: center; gap: 12px; }}
.hdr-logo {{ width: 52px; height: 60px; object-fit: cover; border-radius: 7px; border: 1.5px solid #1e3a8a; }}
.hdr-iso {{ height: 48px; width: auto; object-fit: contain; }}
.h1 {{ font-size: 20px; font-weight: 900; color: #091e3a; margin: 0; }}
.sub {{ font-size: 11.5px; color: #0369a1; font-weight: 700; margin-top: 2px; }}
.kpis {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 8px; margin-bottom: 14px; }}
.kpi {{ border-radius: 9px; padding: 10px; color: #ffffff; box-shadow: 0 3px 10px rgba(15,23,42,0.12); }}
.k-lbl {{ font-size: 9.5px; font-weight: 800; opacity: 0.92; text-transform: uppercase; }}
.k-val {{ font-size: 20px; font-weight: 900; margin: 3px 0 1px 0; }}
.k-sub {{ font-size: 9.5px; opacity: 0.9; font-weight: 600; }}
h2 {{ font-size: 13.5px; font-weight: 900; color: #091e3a; background: #eff6ff; border-left: 5px solid #1d4ed8; padding: 5px 10px; border-radius: 5px; margin: 14px 0 6px 0; }}
table {{ width: 100%; border-collapse: collapse; font-size: 10.5px; }}
th {{ background: #0f172a; color: #ffffff; padding: 5px 6px; text-align: left; font-weight: 800; }}
td {{ border-bottom: 1px solid #e2e8f0; padding: 4px 6px; vertical-align: top; }}
tr:nth-child(even) td {{ background: #f8fafc; }}
.tag-red {{ background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; padding: 1px 6px; border-radius: 999px; font-weight: 800; font-size: 9.5px; }}
.tag-amber {{ background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; padding: 1px 6px; border-radius: 999px; font-weight: 800; font-size: 9.5px; }}
.tag-ok {{ background: #dcfce7; color: #166534; border: 1px solid #86efac; padding: 1px 6px; border-radius: 999px; font-weight: 800; font-size: 9.5px; }}
.two-col {{ display: grid; grid-template-columns: 1.3fr 1fr; gap: 12px; }}
.sign-row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-top: 22px; padding-top: 12px; border-top: 1.5px dashed #cbd5e1; text-align: center; font-size: 11px; font-weight: 800; color: #334155; }}
.sign-box {{ padding-top: 24px; border-top: 1px solid #64748b; margin: 0 24px; }}
@media print {{ body {{ background: #ffffff; padding: 0; }} .sheet {{ box-shadow: none; padding: 8px; }} .no-print {{ display: none; }} }}
</style></head><body>
<div class="sheet">
<div class="hdr">
  <div class="hdr-left">
    <img class="hdr-logo" src="{logo_uri}" alt="Logo"/>
    <div>
      <div class="h1">{escape(prof["name"])} — OVERALL MANAGEMENT (MD) REPORT</div>
      <div class="sub">Sale Orders &bull; Shortages &bull; Purchase Pending &bull; Overdue &bull; Production Trend &bull; Manpower / Quality &bull; Generated: {escape(now_str)}</div>
    </div>
  </div>
  <div style="display:flex;align-items:center;gap:10px;">
    <img class="hdr-iso" src="{iso_uri}" alt="ISO"/>
    <button class="no-print" onclick="window.print()" style="background:#1d4ed8;color:#fff;border:none;border-radius:7px;padding:7px 14px;font-weight:800;cursor:pointer;">🖨 Print / Save PDF</button>
  </div>
</div>

<div class="kpis">
  <div class="kpi" style="background:linear-gradient(135deg,#0284c7,#1d4ed8);"><div class="k-lbl">Open Sale Orders</div><div class="k-val">{n_all:,}</div><div class="k-sub">{n_7d} Due ≤7d &bull; {n_up} Upcoming</div></div>
  <div class="kpi" style="background:linear-gradient(135deg,#dc2626,#991b1b);"><div class="k-lbl">Date Crossed</div><div class="k-val">{n_cr:,}</div><div class="k-sub">{cr_pct}% of Open Orders</div></div>
  <div class="kpi" style="background:linear-gradient(135deg,#d97706,#b45309);"><div class="k-lbl">Shortage Materials</div><div class="k-val">{len(df_sh):,}</div><div class="k-sub">Across {sh_orders_cnt} SOs ({sh_pct}%)</div></div>
  <div class="kpi" style="background:linear-gradient(135deg,#7c3aed,#5b21b6);"><div class="k-lbl">Purchase Pending</div><div class="k-val">{n_pur_pend:,}</div><div class="k-sub">Shortage SOs w/o PO Update</div></div>
  <div class="kpi" style="background:linear-gradient(135deg,#059669,#047857);"><div class="k-lbl">Manpower / Leave</div><div class="k-val">{lv_pend or n_lv:,}</div><div class="k-sub">{lv_pend} Pending / {n_lv} Total</div></div>
  <div class="kpi" style="background:linear-gradient(135deg,#be123c,#881337);"><div class="k-lbl">Quality &amp; Breakdown</div><div class="k-val">{n_nc} / {n_bd}</div><div class="k-sub">NC Records / Breakdowns</div></div>
</div>

<h2>1. Date Crossed (Overdue) Sale Orders — Top 25 Priority</h2>
<table><thead><tr><th>#</th><th>SO Number</th><th>Customer</th><th>Motor</th><th style="text-align:center">Qty</th><th>Delivery Date</th><th style="text-align:center">Shortage</th></tr></thead><tbody>{cr_rows_html}</tbody></table>

<div class="two-col">
  <div>
    <h2>2. 30-Day Production Output vs Rejection Trend</h2>
    {trend_svg}
  </div>
  <div>
    <h2>3. Manpower, Quality &amp; Maintenance Snapshot</h2>
    <table><thead><tr><th>Area</th><th>Count</th><th>Status / Action</th></tr></thead><tbody>
      <tr><td><b>Leave / Manpower Requests</b></td><td><b>{n_lv}</b> ({lv_pend} pending)</td><td>Re-balance operators for overdue SOs</td></tr>
      <tr><td><b>Customer NC Register</b></td><td><b>{n_nc}</b></td><td>Review CAPA &amp; root cause</td></tr>
      <tr><td><b>Machine Breakdown Register</b></td><td><b>{n_bd}</b></td><td>Verify PM closure &amp; downtime</td></tr>
      <tr><td><b>Purchase Pending SOs</b></td><td><b>{n_pur_pend}</b></td><td>Escalate to Purchase immediately</td></tr>
    </tbody></table>
  </div>
</div>

<h2>4. Common Shortage Materials — Purchase Priority Aggregator (Top 20)</h2>
<table><thead>{prio_hdr}</thead><tbody>{prio_html}</tbody></table>

<h2>5. Purchase Pending — Shortage SOs Awaiting Purchase Update (Top 15)</h2>
<table><thead><tr><th>#</th><th>SO Number</th><th>Customer</th><th>Motor</th><th>Delivery Date</th><th style="text-align:center">Items</th></tr></thead><tbody>{pur_html}</tbody></table>

<div class="sign-row">
  <div><div class="sign-box">Prepared By (ERP / PPC)</div></div>
  <div><div class="sign-box">Production &amp; Purchase Head</div></div>
  <div><div class="sign-box">MD Review &amp; Sign-Off</div></div>
</div>
</div></body></html>"""

def _build_wo_job_card_html(wo_info: dict) -> str:
    """Build a crisp printable HTML Shopfloor Job Card with inline SVG code bars (no external packages)."""
    prof = get_company_profile()
    wo_id = str(wo_info.get("wo_id", "WO"))
    # Deterministic visual barcode SVG from WO ID characters
    bars = []
    x = 8
    for ch in wo_id:
        code = ord(ch)
        w1 = 2 + (code % 3)
        w2 = 1 + ((code // 3) % 3)
        bars.append(f'<rect x="{x}" y="6" width="{w1}" height="42" fill="#0f172a"/>')
        x += w1 + 2
        bars.append(f'<rect x="{x}" y="6" width="{w2}" height="42" fill="#0f172a"/>')
        x += w2 + 3
    barcode_svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{x + 8}" height="58" viewBox="0 0 {x + 8} 58">{"".join(bars)}<text x="{(x+8)//2}" y="56" font-size="9" font-family="monospace" text-anchor="middle" fill="#0f172a">{escape(wo_id)}</text></svg>'

    bom_items = get_bom_items_for_part(wo_info.get("part_number", ""))
    bom_rows = ""
    for i, b in enumerate(bom_items, 1):
        req = round(float(b["bom_qty"]) * float(wo_info.get("target_qty", 0)), 3)
        bom_rows += f"<tr><td>{i}</td><td><b>{escape(str(b['item_code']))}</b></td><td>{escape(str(b['item_name']))}</td><td style='text-align:right;'>{b['bom_qty']:g}</td><td style='text-align:right;'><b>{req:g}</b></td><td>{escape(str(b['uom']))}</td><td></td></tr>"
    if not bom_rows:
        bom_rows = "<tr><td colspan='7' style='text-align:center;color:#64748b;'>No direct BOM items defined.</td></tr>"

    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'/>"
        f"<title>Job Card - {escape(wo_id)}</title>"
        "<style>"
        "body{font-family:Segoe UI,Arial,sans-serif;margin:20px;color:#0f172a;}"
        ".card{border:2.5px solid #0f172a;border-radius:10px;padding:16px;}"
        ".top{display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #1d4ed8;padding-bottom:10px;margin-bottom:12px;}"
        ".grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:12px;}"
        ".cell{border:1px solid #94a3b8;border-radius:6px;padding:7px 10px;background:#f8fafc;}"
        ".lbl{font-size:10px;font-weight:700;color:#475569;text-transform:uppercase;} .val{font-size:13px;font-weight:800;margin-top:2px;}"
        "table{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px;}"
        "th{background:#1e3a8a;color:#fff;padding:6px;text-align:left;} td{border:1px solid #94a3b8;padding:6px;}"
        ".sign{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:26px;text-align:center;font-size:11px;font-weight:700;}"
        ".sign div{border-top:1px solid #0f172a;padding-top:5px;}"
        "@media print{.noprint{display:none;}}"
        "</style></head><body>"
        "<div class='noprint' style='margin-bottom:10px;'><button onclick='window.print()' style='background:#1d4ed8;color:#fff;border:none;padding:8px 16px;border-radius:7px;font-weight:700;cursor:pointer;'>Print Job Card / Save PDF</button></div>"
        "<div class='card'>"
        "<div class='top'>"
        f"<div><div style='font-size:18px;font-weight:900;color:#091e3a;'>{escape(prof['name'])}</div>"
        "<div style='font-size:12px;font-weight:700;color:#0284c7;'>SHOPFLOOR WORK ORDER JOB CARD</div></div>"
        f"<div>{barcode_svg}</div></div>"
        "<div class='grid'>"
        f"<div class='cell'><div class='lbl'>Work Order ID</div><div class='val'>{escape(wo_id)}</div></div>"
        f"<div class='cell'><div class='lbl'>WO Date</div><div class='val'>{escape(str(wo_info.get('wo_date', '-')))}</div></div>"
        f"<div class='cell'><div class='lbl'>Due Date</div><div class='val'>{escape(str(wo_info.get('due_date', '-')))}</div></div>"
        f"<div class='cell'><div class='lbl'>WO Type</div><div class='val'>{escape(str(wo_info.get('wo_type', '-')))}</div></div>"
        f"<div class='cell'><div class='lbl'>Target Qty</div><div class='val'>{wo_info.get('target_qty', 0):g} Nos</div></div>"
        f"<div class='cell'><div class='lbl'>Status</div><div class='val'>{escape(str(wo_info.get('status', 'Pending')))}</div></div>"
        "</div>"
        f"<div class='cell' style='margin-bottom:10px;'><div class='lbl'>Part Number / Motor Model</div><div class='val'>{escape(str(wo_info.get('motor_part_number_raw', '-')))}</div></div>"
        f"<div class='cell' style='margin-bottom:12px;'><div class='lbl'>Processes / BOM Scope</div><div class='val'>{escape(str(wo_info.get('process_items', 'All BOM Items') or 'All BOM Items'))}</div></div>"
        "<table><thead><tr><th>#</th><th>Item Code</th><th>Part Name</th><th>BOM / Unit</th><th>Total Req</th><th>UOM</th><th>Issued Tick</th></tr></thead>"
        f"<tbody>{bom_rows}</tbody></table>"
        "<div class='sign'><div>Store Keeper Sign</div><div>Production Operator Sign</div><div>Quality Inspector Sign</div></div>"
        "</div></body></html>"
    )



def _is_admin_user() -> bool:
    return str((st.session_state.get("auth_user") or {}).get("role", "")).strip().lower() == "admin"


def _live_sync_and_presence_badges_html() -> str:
    bus = _get_shared_erp_bus()
    now = time.time()
    with bus["lock"]:
        last_ts = float(bus.get("last_bg_sync_ts", 0.0) or 0.0)
        online_cnt = sum(1 for info in bus.get("presence", {}).values() if now - float(info.get("ts", 0)) <= 300)
    if last_ts > 0:
        ago = max(0, int(now - last_ts))
        sync_txt = f"{ago}s ago" if ago < 90 else f"{ago // 60}m ago"
        sync_badge = f'<span style="background:#dcfce7;color:#166534;border:1px solid #86efac;border-radius:999px;padding:2px 8px;font-size:0.71rem;font-weight:800;">🟢 Auto-Sync {sync_txt}</span>'
    else:
        sync_badge = '<span style="background:#e0f2fe;color:#075985;border:1px solid #7dd3fc;border-radius:999px;padding:2px 8px;font-size:0.71rem;font-weight:800;">⚡ Fast RAM Ready</span>'
    if _is_admin_user():
        onl_badge = f'<span style="background:#f0f9ff;color:#1d4ed8;border:1px solid #93c5fd;border-radius:999px;padding:2px 8px;font-size:0.71rem;font-weight:800;">👥 {max(1, online_cnt)} Online</span>'
        return sync_badge + onl_badge
    return sync_badge


_BUILTIN_DOCTOR_3D_URI = "data:image/jpeg;base64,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"


def render_walking_doctor_wellness():
    """Zero-lag client-side 3D Doctor walking in every 10 mins (right -> center pause -> right).
    Attaches directly to parent.document.body with pointer-events:none so it NEVER disturbs work."""
    if st.session_state.get("_doc_wellness_injected"):
        return
    st.session_state["_doc_wellness_injected"] = True
    html_js = r"""
    <script>
    (function() {
        try {
            const P = window.parent;
            const D = P.document;
            if (P.__kalpanaDocInstalled) return;
            P.__kalpanaDocInstalled = true;

            if (!D.getElementById("kalpana-doc-styles")) {
                const st = D.createElement("style");
                st.id = "kalpana-doc-styles";
                st.textContent = `
                    @keyframes docWalkStroll {
                        0%   { transform: translate(-50%, 0) translateX(100vw); opacity: 0; }
                        4%   { opacity: 1; }
                        20%  { transform: translate(-50%, 0) translateX(0vw); opacity: 1; }
                        78%  { transform: translate(-50%, 0) translateX(0vw); opacity: 1; }
                        95%  { opacity: 1; }
                        100% { transform: translate(-50%, 0) translateX(100vw); opacity: 0; }
                    }
                    @keyframes docStepBob {
                        0%, 100% { transform: translateY(0px) rotate(-1.5deg); }
                        50%      { transform: translateY(-7px) rotate(1.5deg); }
                    }
                    @keyframes docBubbleGlow {
                        0%, 100% { box-shadow: 0 12px 30px rgba(14, 116, 144, 0.28); }
                        50%      { box-shadow: 0 16px 38px rgba(16, 185, 129, 0.42); }
                    }
                    #kalpana-doc-walker {
                        position: fixed;
                        bottom: 18px;
                        left: 50%;
                        z-index: 99998;
                        display: none;
                        align-items: flex-end;
                        gap: 12px;
                        pointer-events: none;
                        max-width: 92vw;
                    }
                    #kalpana-doc-walker.active {
                        display: flex;
                        animation: docWalkStroll 15s cubic-bezier(0.25, 0.85, 0.35, 1) forwards;
                    }
                    #kalpana-doc-walker .doc-fig {
                        width: 112px;
                        height: 112px;
                        border-radius: 50%;
                        object-fit: cover;
                        object-position: top center;
                        border: 3px solid #0ea5e9;
                        background: #ffffff;
                        box-shadow: 0 10px 26px rgba(15, 23, 42, 0.26);
                        animation: docStepBob 0.72s ease-in-out infinite;
                        flex-shrink: 0;
                    }
                    #kalpana-doc-walker .doc-bubble {
                        background: linear-gradient(135deg, #ffffff 0%, #ecfeff 60%, #ecfdf5 100%);
                        border: 2.5px solid #0284c7;
                        border-radius: 18px 18px 18px 4px;
                        padding: 12px 18px;
                        max-width: 390px;
                        animation: docBubbleGlow 2.4s ease-in-out infinite;
                        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
                    }
                    #kalpana-doc-walker .doc-ttl {
                        font-size: 14px;
                        font-weight: 900;
                        color: #0369a1;
                        margin-bottom: 3px;
                    }
                    #kalpana-doc-walker .doc-msg {
                        font-size: 13px;
                        font-weight: 700;
                        color: #0f172a;
                        line-height: 1.42;
                    }
                    #kalpana-doc-walker .doc-sub {
                        font-size: 11px;
                        font-weight: 800;
                        color: #059669;
                        margin-top: 5px;
                    }
                `;
                D.head.appendChild(st);
            }

            let box = D.getElementById("kalpana-doc-walker");
            if (!box) {
                box = D.createElement("div");
                box.id = "kalpana-doc-walker";
                box.innerHTML = `
                    <div class="doc-bubble">
                        <div class="doc-ttl" id="kdoc-ttl"></div>
                        <div class="doc-msg" id="kdoc-msg"></div>
                        <div class="doc-sub">🩺 Dr. Kalpana Wellness Buddy &bull; Every 10 mins</div>
                    </div>
                    <img class="doc-fig" src="__DOC_URI__" alt="Smart Doctor Wellness Buddy"/>
                `;
                D.body.appendChild(box);
            }

            const tips = [
                { t: "💧 Hydration Check!", m: "Have you had a glass of water recently? Take a quick sip to stay fresh & focused!" },
                { t: "👀 Eye Care Break!", m: "Blink 10 times gently and look at something 20 feet away for 20 seconds." },
                { t: "🧘 Stretch & Relax!", m: "Roll your shoulders back, loosen your neck, and take 3 slow deep breaths." },
                { t: "🚶 Quick Break Reminder!", m: "Need a restroom break or a 1-minute walk? Stepping away boosts focus & energy!" },
                { t: "🪑 Posture Check!", m: "Sit upright with relaxed shoulders and keep your screen comfortably at eye level." },
                { t: "😊 Wellness Check-In!", m: "Great work today! Drink water, blink your eyes, and smile — your health comes first." }
            ];

            function triggerWalk() {
                const idx = parseInt(P.localStorage.getItem("kalpana_doc_idx") || "0", 10) % tips.length;
                P.localStorage.setItem("kalpana_doc_idx", String((idx + 1) % tips.length));
                P.localStorage.setItem("kalpana_doc_last_ts", String(Date.now()));
                const elT = D.getElementById("kdoc-ttl");
                const elM = D.getElementById("kdoc-msg");
                if (elT) elT.textContent = tips[idx].t;
                if (elM) elM.textContent = tips[idx].m;
                box.classList.remove("active");
                void box.offsetWidth;
                box.classList.add("active");
                setTimeout(() => box.classList.remove("active"), 15400);
            }

            const TEN_MIN = 10 * 60 * 1000;
            const last = parseInt(P.localStorage.getItem("kalpana_doc_last_ts") || "0", 10);
            const elapsed = Date.now() - last;
            if (!last || elapsed >= TEN_MIN) {
                setTimeout(triggerWalk, 10000);
            }
            P.__kalpanaDocInterval = setInterval(triggerWalk, TEN_MIN);
        } catch (e) {}
    })();
    </script>
    """.replace("__DOC_URI__", _BUILTIN_DOCTOR_3D_URI)
    components.html(html_js, height=0, width=0)


def _get_ist_greeting_and_shift() -> tuple:
    now_ist = datetime.now(IST_TZ)
    hr = now_ist.hour
    if 5 <= hr < 12:
        greet, icon, shift = "Good Morning! Have a Nice Day!", "🌅", "Morning Shift"
    elif 12 <= hr < 17:
        greet, icon, shift = "Good Afternoon! Have a Productive Day!", "☀️", "General Shift"
    elif 17 <= hr < 21:
        greet, icon, shift = "Good Evening! Wrap Up Strong!", "🌆", "Evening Shift"
    else:
        greet, icon, shift = "Good Night! Stay Safe & Sharp!", "🌙", "Night Shift"
    return greet, icon, shift, now_ist.strftime("%I:%M %p IST")


def render_broadcast_notice_banner():
    """3D Glowing Auto Time-Greeting + Live Shift + Highlighted Admin Flash Notice across ALL LAN PCs."""
    bus = _get_shared_erp_bus()
    with bus["lock"]:
        bc = bus.get("broadcast")
    greet, g_icon, shift_lbl, time_lbl = _get_ist_greeting_and_shift()

    has_msg = bool(bc and str(bc.get("msg", "")).strip())
    lvl = str(bc.get("level", "info")) if has_msg else "default"

    themes = {
        "urgent":  ("linear-gradient(120deg,#991b1b,#dc2626,#ef4444,#b91c1c)", "#fde047", "rgba(220,38,38,0.42)", "🚨"),
        "warning": ("linear-gradient(120deg,#92400e,#d97706,#f59e0b,#b45309)", "#fef9c3", "rgba(217,119,6,0.42)", "⚠️"),
        "success": ("linear-gradient(120deg,#065f46,#059669,#10b981,#047857)", "#fef08a", "rgba(5,150,105,0.40)", "🎉"),
        "info":    ("linear-gradient(120deg,#1e3a8a,#1d4ed8,#0284c7,#4f46e5)", "#fde047", "rgba(29,78,216,0.42)", "📢"),
        "default": ("linear-gradient(120deg,#0f172a,#1e3a8a,#0369a1,#0f766e)", "#fde047", "rgba(14,165,233,0.32)", g_icon),
    }
    bg, accent, glow, badge_icon = themes.get(lvl, themes["info"])

    if has_msg:
        notice_html = (
            f'<span style="display:inline-flex;align-items:center;gap:6px;background:rgba(255,255,255,0.16);'
            f'border:1px solid {accent};border-radius:999px;padding:2px 11px;margin-left:8px;font-weight:900;color:#ffffff;">'
            f'{badge_icon} <span style="color:{accent};">ADMIN NOTICE:</span> {escape(str(bc["msg"]))}'
            f'</span>'
        )
        right_txt = f'— {escape(str(bc.get("by", "Admin")))} &bull; {shift_lbl} &bull; {time_lbl}'
    else:
        notice_html = ""
        right_txt = f'🕒 {shift_lbl} &bull; {time_lbl}'

    st.markdown(
        f"""
        <style>
        @keyframes noticeShimmer3D {{
            0% {{ background-position: 0% 50%; }}
            50% {{ background-position: 100% 50%; }}
            100% {{ background-position: 0% 50%; }}
        }}
        @keyframes noticePulseGlow {{
            0%, 100% {{ box-shadow: 0 7px 18px {glow}, inset 0 1px 0 rgba(255,255,255,0.35); transform: perspective(900px) translateY(0px); }}
            50% {{ box-shadow: 0 11px 26px {glow}, inset 0 1px 0 rgba(255,255,255,0.5); transform: perspective(900px) translateY(-1px); }}
        }}
        .erp-notice-3d {{
            background: {bg};
            background-size: 260% 260%;
            animation: noticeShimmer3D 9s ease infinite, noticePulseGlow 3.2s ease-in-out infinite;
            color: #ffffff;
            border: 1.5px solid {accent};
            border-bottom: 3.5px solid {accent};
            border-radius: 12px;
            padding: 8px 15px;
            margin: 3px 0 5px 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px;
            font-size: 0.88rem;
            font-weight: 800;
            text-shadow: 0 1px 3px rgba(0,0,0,0.28);
        }}
        </style>
<div class="erp-notice-3d"><div style="display:flex;align-items:center;flex-wrap:wrap;gap:4px;"><span style="color:{accent};font-weight:900;">{g_icon} {escape(greet)}</span>{notice_html}</div><div style="font-size:0.74rem;font-weight:800;background:rgba(15,23,42,0.32);border:1px solid rgba(255,255,255,0.25);padding:2px 9px;border-radius:999px;white-space:nowrap;">{right_txt}</div></div>
        """,
        unsafe_allow_html=True,
    )


def render_quick_favorites_bar(active_page: str, active_dept: str):
    """Per-user 1-click Pinned Favorite Pages drawer (opens cleanly from ⭐ Pins button)."""
    if not st.session_state.get("erp_pins_open", False):
        return
    favs = st.session_state.setdefault("user_pinned_pages", [
        {"dept": "Live Center", "page": "__DASHBOARD__", "label": "Live Sale Order"},
        {"dept": "Live Center", "page": "__OVERALL_DASHBOARD__", "label": "Overall Dashboard"},
    ])
    cur_lbl = PAGE_LABELS.get(active_page, str(active_page).replace("_", " ").title())
    is_pinned = any(x["page"] == active_page for x in favs)

    cols = st.columns([1.2] + [1.65] * min(len(favs), 5) + [1.35])
    cols[0].markdown('<div style="padding-top:6px;font-size:0.76rem;font-weight:900;color:#1d4ed8;">⭐ Quick Pin:</div>', unsafe_allow_html=True)
    for i, item in enumerate(favs[:5]):
        if cols[i + 1].button(f"📌 {item['label'][:18]}", key=f"fav_go_{i}_{item['page']}", use_container_width=True):
            st.session_state["active_dept"] = item["dept"]
            st.session_state["active_page"] = item["page"]
            try:
                st.query_params["dept"] = item["dept"]
                st.query_params["page"] = item["page"]
            except Exception:
                pass
            st.rerun()
    btn_txt = "✖ Unpin" if is_pinned else "➕ Pin Page"
    if cols[-1].button(btn_txt, key="fav_toggle_cur", use_container_width=True):
        if is_pinned:
            st.session_state["user_pinned_pages"] = [x for x in favs if x["page"] != active_page]
        else:
            if len(favs) >= 5:
                favs.pop(0)
            favs.append({"dept": active_dept, "page": active_page, "label": cur_lbl})
            st.session_state["user_pinned_pages"] = favs
        st.rerun()


def render_team_live_pulse_expander():
    """Admin-ONLY Who's Online, Cross-PC Activity Feed & Live Broadcast Notice Sender (drawer)."""
    if not _is_admin_user() or not st.session_state.get("erp_admin_pulse_open", False):
        return
    bus = _get_shared_erp_bus()
    now = time.time()
    with bus["lock"]:
        pres = [dict(v, username=k) for k, v in bus.get("presence", {}).items() if now - float(v.get("ts", 0)) <= 300]
        acts = list(bus.get("activity", [])[:8])
        cur_bc = bus.get("broadcast")
    with st.expander(f"🛡️ Admin Panel: Live Team Pulse — {len(pres)} Online Now | {len(acts)} Recent Update(s)", expanded=True):
        cp1, cp2 = st.columns(2)
        with cp1:
            st.markdown("**Active Users on LAN**")
            if not pres:
                st.caption("No active sessions yet.")
            for info in sorted(pres, key=lambda x: x.get("ts", 0), reverse=True):
                sec = max(0, int(now - float(info.get("ts", 0))))
                tstr = f"{sec}s ago" if sec < 60 else f"{sec // 60}m ago"
                st.markdown(f"- **{info['name']}** ({info['role']}) → `{info['page']}` · *{tstr}*")
        with cp2:
            st.markdown("**Live Activity Feed (All PCs)**")
            if not acts:
                st.caption("No edits saved in this server session yet.")
            for a in acts:
                sec = max(0, int(now - float(a.get("ts", 0))))
                tstr = f"{sec}s ago" if sec < 60 else f"{sec // 60}m ago"
                st.markdown(f"- **{a['user']}** `{a['action']}` on **{a['sheet']}** · *{tstr}*")
        st.markdown("---") if False else st.write("")
        st.markdown("**📢 Broadcast Flash Notice to ALL Online PCs (Instant)**")
        with st.form("admin_broadcast_form", clear_on_submit=True):
            bc1, bc2, bc3 = st.columns([6.4, 2.0, 1.6])
            bmsg = bc1.text_input("Notice", placeholder="Type message ONLY (Good Morning/Afternoon/Evening auto-added!) e.g., 4 PM dispatch cut-off!", label_visibility="collapsed")
            blvl = bc2.selectbox("Type", ["info", "warning", "urgent", "success"], label_visibility="collapsed")
            bsend = bc3.form_submit_button("📢 Send", type="primary", use_container_width=True)
        if bsend and bmsg.strip():
            with bus["lock"]:
                bus["broadcast"] = {
                    "msg": bmsg.strip(),
                    "level": blvl,
                    "by": str((st.session_state.get("auth_user") or {}).get("name", "Admin")),
                    "ts": time.time(),
                }
            st.rerun()
        if cur_bc and st.button("🧹 Clear Active Broadcast Notice", key="admin_clr_bc"):
            with bus["lock"]:
                bus["broadcast"] = None
            st.rerun()


def render_top_smart_bar(lookups: dict, active_page: str = "", active_dept: str = ""):
    """Ultra-clean SINGLE-LINE Smart Command Bar (zero clutter, instant access to everything)."""
    df_l = st.session_state.get("mem_df_Live_Tracking", pd.DataFrame())
    n_cr = n_7d = n_sh = 0
    if df_l is not None and not df_l.empty:
        df_op = _filter_live_sale_orders_open_partial_pending(df_l)
        del_c = next((c for c in df_op.columns if "delivery" in c and "date" in c), None) if not df_op.empty else None
        sh_c = next((c for c in df_op.columns if "shortage" in c and "item" in c), None) if not df_op.empty else None
        if not df_op.empty and del_c:
            today_d = date.today()
            for v in df_op[del_c].tolist():
                code = classify_delivery_3_categories(v, today_d)[0]
                if code == "CROSSED":
                    n_cr += 1
                elif code == "WITHIN_7_DAYS":
                    n_7d += 1
        if not df_op.empty and sh_c:
            n_sh = int(df_op[sh_c].apply(lambda v: len(split_shortage_entries(v)) > 0).sum())

    is_adm = _is_admin_user()
    can_exp = has_action("export")
    bus = _get_shared_erp_bus()
    now = time.time()
    with bus["lock"]:
        last_ts = float(bus.get("last_bg_sync_ts", 0.0) or 0.0)
        online_cnt = sum(1 for info in bus.get("presence", {}).values() if now - float(info.get("ts", 0)) <= 300)
    if last_ts > 0:
        ago = max(0, int(now - last_ts))
        sync_txt = f"{ago}s" if ago < 90 else f"{ago // 60}m"
        sync_pill = f'<span style="background:#dcfce7;color:#166534;border:1px solid #86efac;border-radius:999px;padding:2px 7px;font-size:0.70rem;font-weight:800;white-space:nowrap;">🟢 {sync_txt}</span>'
    else:
        sync_pill = '<span style="background:#e0f2fe;color:#075985;border:1px solid #7dd3fc;border-radius:999px;padding:2px 7px;font-size:0.70rem;font-weight:800;white-space:nowrap;">⚡ RAM</span>'

    # Inject tight, neat command-bar styling once
    st.markdown(
        """
        <style>
        .cmd-pills-bar {
            display: flex; align-items: center; flex-wrap: nowrap; gap: 5px; overflow-x: auto;
            background: linear-gradient(90deg, #ffffff 0%, #f8fafc 100%);
            border: 1.5px solid #93c5fd; border-radius: 10px; padding: 6px 10px;
            box-shadow: 0 2px 8px rgba(15,23,42,0.06); min-height: 38px;
        }
        .cmd-pills-bar::-webkit-scrollbar { height: 0px; }
        div[data-testid="stVerticalBlock"] { gap: 0.42rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    col_spec = [4.0, 2.7, 0.88, 0.88]
    if is_adm:
        col_spec.append(0.96)
    if can_exp:
        col_spec.append(1.05)
    cols = st.columns(col_spec)
    c_alert, c_srch, c_bot, c_pin = cols[0], cols[1], cols[2], cols[3]
    idx = 4
    c_adm = cols[idx] if is_adm else None
    if is_adm:
        idx += 1
    c_md = cols[idx] if can_exp else None

    c_alert.markdown(
        f'<div class="cmd-pills-bar">'
        f'<span style="background:#fee2e2;color:#991b1b;border:1px solid #fca5a5;border-radius:999px;padding:2px 8px;font-size:0.71rem;font-weight:800;white-space:nowrap;">🔴 {n_cr} Overdue</span>'
        f'<span style="background:#fef3c7;color:#92400e;border:1px solid #fcd34d;border-radius:999px;padding:2px 8px;font-size:0.71rem;font-weight:800;white-space:nowrap;">🟡 {n_7d} ≤7d</span>'
        f'<span style="background:#ede9fe;color:#5b21b6;border:1px solid #c4b5fd;border-radius:999px;padding:2px 8px;font-size:0.71rem;font-weight:800;white-space:nowrap;">📦 {n_sh} Short</span>'
        f'{sync_pill}'
        f'</div>',
        unsafe_allow_html=True,
    )
    gq = c_srch.text_input(
        "Global Search",
        placeholder="🔎 Search SO / WO / Customer / Part...",
        label_visibility="collapsed",
        key="global_smart_search_q",
    ).strip()

    bot_open = bool(st.session_state.get("erp_chatbot_open", False))
    if c_bot.button("✖ Bot" if bot_open else "🤖 Bot", key="top_toggle_erp_chatbot", use_container_width=True, help="Open Smart ERP Chat Bot"):
        st.session_state["erp_chatbot_open"] = not bot_open
        st.rerun()

    pin_open = bool(st.session_state.get("erp_pins_open", False))
    if c_pin.button("✖ Pins" if pin_open else "⭐ Pins", key="top_toggle_pins", use_container_width=True, help="Quick Pin Favorite Pages"):
        st.session_state["erp_pins_open"] = not pin_open
        st.rerun()

    if is_adm and c_adm is not None:
        adm_open = bool(st.session_state.get("erp_admin_pulse_open", False))
        lbl_adm = f"✖ ({max(1, online_cnt)})" if adm_open else f"🛡️ {max(1, online_cnt)}"
        if c_adm.button(lbl_adm, key="top_toggle_admin_pulse", use_container_width=True, help="Admin Panel: Live Team Pulse & Broadcast Notice"):
            st.session_state["erp_admin_pulse_open"] = not adm_open
            st.rerun()

    if can_exp and c_md is not None:
        md_html = _build_md_morning_report_html(lookups)
        c_md.download_button(
            "📥 MD Rpt",
            data=md_html.encode("utf-8"),
            file_name=f"Kalpana_MD_Report_{date.today().isoformat()}.html",
            mime="text/html",
            key="top_dl_md_report",
            use_container_width=True,
            help="Download Today's Printable MD Morning Report",
        )

    if gq:
        ql = gq.lower()
        search_sheets = [
            "Live_Tracking", "SO_Master", "Work_Order_Master",
            "Production_Plan", "Production_Actual", "Customer NC Register",
            "LIST OF MACHINERIES", "BOM_Header",
        ]
        found_any = False
        with st.expander(f"🔎 Global Search Results for '{gq}'", expanded=True):
            for sh in search_sheets:
                df_s = st.session_state.get(f"mem_df_{sh}")
                if df_s is None or df_s.empty:
                    continue
                mask = df_s.astype(str).apply(lambda col: col.str.lower().str.contains(re.escape(ql), na=False)).any(axis=1)
                sub = df_s[mask].head(10)
                if not sub.empty:
                    found_any = True
                    st.markdown(f"**{PAGE_LABELS.get(sh, sh.replace('_', ' '))}** — `{int(mask.sum())}` match(es)")
                    st.dataframe(prepare_display_dataframe(sub, lookups, sh), use_container_width=True, hide_index=True, height=min(210, 44 + 34 * len(sub)))
            if not found_any:
                st.info(f"No matches found in loaded sheets for '{gq}'. Open that module once or click Reload All to index more sheets.")


# ================= 3D HUMAN CONTEXT GUIDE + SMART ERP CHATBOT (ZERO-LAG, ENGLISH) =================
_PAGE_3D_GUIDE_TIPS = {
    "__OVERALL_DASHBOARD__": ("📊 Overall Dashboard", "View the 10-second exception report & 30-day trend here. Ask the 🤖 Chat Bot above for any live order or page details."),
    "__DASHBOARD__": ("📦 Live Sale Order", "Prioritize Date Crossed orders & check Shortage %. The common shortage purchase list aggregates automatically below."),
    "__SO_360__": ("🔎 Sale Order 360°", "Inspect complete status, BOM, Store Issue & Dispatch progress for any single Sale Order in one screen."),
    "__ERP_GUIDE__": ("✨ ERP Guide", "Open to all roles including Viewers. Process flow, highlights, safety controls & module map stay auto-synced with the code."),
    "__MANAGE_APP__": ("⚙️ Manage App", "Safely configure company profile, logo, theme & admin settings here."),
    "__EMPLOYEE_PERMISSIONS__": ("🔐 Employee Permissions", "Admin console to manage Viewer / Operator / Manager roles, passwords & department access."),
    "Work_Order_Master": ("📋 Work Order Master", "Download printable SVG-barcode WO Job Cards directly from the Status Tracker tab."),
    "Live_Production": ("🏭 Live Production", "Enable TV Kiosk Mode for a full-screen shopfloor monitor with 60-second auto-refresh."),
    "Production_Plan": ("🗓️ Production Plan", "Unlocks after Store Material Issue to prevent unbacked over-production."),
    "Production_Actual": ("✅ Production Actual", "Saving entries triggers the 3D celebration mascot & updates the Daily Target Thermometer live."),
    "Customer NC Register": ("🚨 Customer NC Register", "Saving an entry here triggers the instant email alert hook for fast quality follow-up."),
    "Breakdown Register": ("🔧 Breakdown Register", "Saving a breakdown record triggers the instant maintenance alert hook."),
    "Leave_Requests": ("📝 Leave Requests", "Saving a leave request triggers the instant notification hook for faster HR approval."),
}


def render_3d_page_guide_strip(active_page: str):
    """Compact zero-lag 3D animated human guide tip for the active page (English)."""
    if active_page in ("__ERP_GUIDE__",):
        return
    if active_page in _PAGE_3D_GUIDE_TIPS:
        title, tip = _PAGE_3D_GUIDE_TIPS[active_page]
    else:
        lbl = PAGE_LABELS.get(active_page, str(active_page).replace("_", " ").title())
        title = f"🧭 {lbl}"
        tip = f"Saving an entry in {lbl} updates live data & shows the 3D mascot. Need help? Click 🤖 Chat Bot above."
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:8px;background:linear-gradient(90deg,#eff6ff 0%,#ffffff 65%,#f0fdf4 100%);
        border:1px solid #bfdbfe;border-left:4px solid #2563eb;border-radius:9px;padding:3px 10px;margin:1px 0 4px 0;
        box-shadow:0 2px 6px rgba(15,23,42,0.04);">
            {_human_mascot_html(size_px=28)}
            <div style="line-height:1.25;font-size:0.77rem;">
                <span style="font-weight:900;color:#1d4ed8;">{escape(title)}:</span>
                <span style="font-weight:600;color:#1e293b;"> {escape(tip)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _live_erp_metrics(lookups: dict) -> dict:
    """Compute instant metrics from cached mem_df_* without any network call."""
    out = {
        "open_so": 0, "overdue": 0, "due_7d": 0, "shortage_so": 0, "shortage_items": 0,
        "overdue_list": [], "shortage_list": [],
        "nc_count": 0, "bd_count": 0, "leave_count": 0,
    }
    df_l = st.session_state.get("mem_df_Live_Tracking", pd.DataFrame())
    if df_l is not None and not df_l.empty:
        df_op = _filter_live_sale_orders_open_partial_pending(df_l)
        out["open_so"] = len(df_op)
        if not df_op.empty:
            del_c = next((c for c in df_op.columns if "delivery" in c and "date" in c), None)
            sh_c = next((c for c in df_op.columns if "shortage" in c and "item" in c), None)
            so_c = next((c for c in df_op.columns if "so_number" in c or "so_no" in c or "sale_order" in c), None)
            cu_c = next((c for c in df_op.columns if "customer" in c and "name" in c), None)
            today_d = date.today()
            for _, row in df_op.iterrows():
                so_v = str(row.get(so_c, "")).strip() if so_c else "-"
                cu_v = str(row.get(cu_c, "")).strip() if cu_c else "-"
                if del_c:
                    code = classify_delivery_3_categories(row.get(del_c, ""), today_d)[0]
                    if code == "CROSSED":
                        out["overdue"] += 1
                        if len(out["overdue_list"]) < 5:
                            out["overdue_list"].append(f"`{so_v}` — {cu_v} ({row.get(del_c, '')})")
                    elif code == "WITHIN_7_DAYS":
                        out["due_7d"] += 1
                if sh_c:
                    items = split_shortage_entries(row.get(sh_c, ""))
                    if items:
                        out["shortage_so"] += 1
                        out["shortage_items"] += len(items)
                        if len(out["shortage_list"]) < 5:
                            out["shortage_list"].append(f"`{so_v}` — {cu_v} ({len(items)} item(s))")
    df_nc = st.session_state.get("mem_df_Customer NC Register")
    if df_nc is not None and not df_nc.empty:
        out["nc_count"] = len(df_nc)
    df_bd = st.session_state.get("mem_df_Breakdown Register")
    if df_bd is not None and not df_bd.empty:
        out["bd_count"] = len(df_bd)
    df_lv = st.session_state.get("mem_df_Leave_Requests")
    if df_lv is not None and not df_lv.empty:
        out["leave_count"] = len(df_lv)
    return out


def _find_matching_pages(ql: str) -> list:
    hits = []
    for dept, pages in DEPARTMENTS.items():
        for pg in pages:
            lbl = PAGE_LABELS.get(pg, pg.replace("_", " "))
            hay = f"{dept} {pg} {lbl}".lower()
            if any(tok in hay for tok in ql.split() if len(tok) >= 3):
                hits.append((dept, lbl, pg))
    seen = set()
    uniq = []
    for h in hits:
        if h[2] not in seen:
            seen.add(h[2])
            uniq.append(h)
    return uniq[:8]


def _answer_erp_chatbot(user_q: str, lookups: dict) -> str:
    q = str(user_q or "").strip()
    ql = q.lower()
    if not ql:
        return "Ask me anything — e.g., *Live summary*, *Overdue orders*, *Shortages*, *Where is Quality?*, or *Password tips*."

    m = _live_erp_metrics(lookups)

    # Greetings
    if any(w in ql.split() for w in ("hi", "hello", "hey", "vanakkam", "hai")) and len(ql.split()) <= 3:
        return (
            "Hello! 🤖 I'm your **Kalpana Super ERP Assistant**.\n"
            "You can ask me for:\n"
            "- **Live Numbers** (*Live summary*, *Overdue orders*, *Shortages*)\n"
            "- **Page Finder** (*Where is Quality?*, *Work order*, *BOM*, *HR*)\n"
            "- **How-To & Security** (*Password tips*, *Auto mail*, *Job card*, *TV Kiosk*)\n"
            "- **Direct Search** (type any SO number, customer name, or part code!)"
        )

    # Live Summary
    if any(k in ql for k in ("summary", "status", "live count", "overall", "today", "innaiku")):
        pct_sh = (m["shortage_so"] / m["open_so"] * 100.0) if m["open_so"] else 0.0
        pct_ov = (m["overdue"] / m["open_so"] * 100.0) if m["open_so"] else 0.0
        return (
            f"📊 **Live ERP Summary (Loaded Cache):**\n"
            f"- Open / Partial Sale Orders: **{m['open_so']}**\n"
            f"- Date Crossed (Overdue): **{m['overdue']} ({pct_ov:.1f}%)**\n"
            f"- Due within 7 Days: **{m['due_7d']}**\n"
            f"- Orders With Shortage: **{m['shortage_so']} ({pct_sh:.1f}%)** — **{m['shortage_items']}** pending shortage item(s)\n"
            f"- Loaded NC Records: **{m['nc_count']}** | Breakdowns: **{m['bd_count']}** | Leave Requests: **{m['leave_count']}**"
        )

    # Overdue / Date Crossed
    if any(k in ql for k in ("overdue", "crossed", "date cross", "late", "delay")):
        if not m["open_so"]:
            return "Live_Tracking isn't loaded yet. Open **Live Center → Live Sale Order** once and ask me again!"
        pct = (m["overdue"] / m["open_so"] * 100.0) if m["open_so"] else 0.0
        lines = [f"🔴 **Date Crossed (Overdue) Orders: {m['overdue']} / {m['open_so']} ({pct:.1f}%)**"]
        if m["overdue_list"]:
            lines.append("Top overdue orders:")
            lines += [f"- {x}" for x in m["overdue_list"]]
        lines.append("👉 Full list: **Live Center → Live Sale Order → Date Crossed** tab.")
        return "\n".join(lines)

    # Shortages
    if any(k in ql for k in ("shortage", "pending material", "material shortage", "purchase priority")):
        if not m["open_so"]:
            return "Open **Live Center → Live Sale Order** once to load live shortage counts!"
        pct = (m["shortage_so"] / m["open_so"] * 100.0) if m["open_so"] else 0.0
        lines = [f"📦 **Pending SO Shortage Materials: {m['shortage_items']}** across **{m['shortage_so']} / {m['open_so']} ({pct:.1f}%)** orders."]
        if m["shortage_list"]:
            lines.append("Top affected orders:")
            lines += [f"- {x}" for x in m["shortage_list"]]
        lines.append("👉 Consolidated buy list: **Live Center → Live Sale Order → Purchase Priority Table**.")
        return "\n".join(lines)

    # Password / Login / Logout / Safety
    if any(k in ql for k in ("password", "login", "logout", "safe", "security", "permission", "role", "viewer")):
        return (
            "🔐 **Login & Security Guidelines:**\n"
            "- Save your password securely in your browser and never share it with others.\n"
            "- Always click **Logout** on shared office PCs (**30-minute idle auto-logout** is active).\n"
            "- Viewers automatically have cost/rate columns hidden and edit/delete actions blocked.\n"
            "- For password resets or access changes, contact Admin (**Manage App → Employee Permissions**)."
        )

    # Auto Mail
    if any(k in ql for k in ("mail", "email", "auto mail", "trigger")):
        return (
            "📧 **Automated Email Setup:**\n"
            "- Saving in `Customer NC Register`, `Breakdown Register`, or `Leave_Requests` triggers the instant email alert hook.\n"
            "- For daily **9:00 AM MD Report** & **6:30 PM Production Report**, add `auto_mail_apps_script.gs` in Google Sheet → Extensions → Apps Script and run `setupKalpanaTriggers()` once."
        )

    # Barcode / Job Card / Kiosk / MD Report / WhatsApp
    if any(k in ql for k in ("job card", "barcode", "wo card", "print")):
        return "🏷️ **Printable WO Job Card:** Open **Master Planning → Work Order Master → Status Tracker** to download a printable Job Card with an inline SVG barcode."
    if any(k in ql for k in ("kiosk", "tv mode", "tv")):
        return "📺 **Shopfloor TV Kiosk Mode:** Open **Production → Live Production** and enable the Kiosk toggle for a 60-second auto-refresh monitor view."
    if any(k in ql for k in ("md report", "morning report", "fast report")):
        return "📥 **Today's MD Report:** Click **Today's MD Report** in the top bar to download a printable HTML summary (requires export permission)."
    if any(k in ql for k in ("whatsapp", "copy")):
        return "📲 **1-Click WhatsApp Copy:** Open any row in **Live Sale Order** to use the ready-to-share WhatsApp/Email summary box."

    # Page / Department Finder
    if any(k in ql for k in ("page", "where", "enga", "department", "menu", "module", "find", "guide")):
        hits = _find_matching_pages(ql)
        if hits:
            lines = ["🧭 **Matching ERP Pages:**"]
            for dept, lbl, _ in hits:
                lines.append(f"- **{dept} → {lbl}**")
            return "\n".join(lines)
        depts_str = ", ".join(list(DEPARTMENTS.keys()))
        return f"🏢 **All Departments:** {depts_str}\n👉 For the visual process flow & full module map, click **✨ ERP Guide** at the end of the top menu bar."

    # Direct search across loaded sheets
    search_sheets = [
        "Live_Tracking", "SO_Master", "Work_Order_Master",
        "Production_Plan", "Production_Actual", "Customer NC Register",
        "Breakdown Register", "LIST OF MACHINERIES", "BOM_Header",
    ]
    found_lines = []
    for sh in search_sheets:
        df_s = st.session_state.get(f"mem_df_{sh}")
        if df_s is None or df_s.empty:
            continue
        try:
            mask = df_s.astype(str).apply(lambda col: col.str.lower().str.contains(re.escape(ql), na=False)).any(axis=1)
            cnt = int(mask.sum())
            if cnt > 0:
                lbl = PAGE_LABELS.get(sh, sh.replace("_", " "))
                found_lines.append(f"- **{lbl}**: `{cnt}` match(es)")
        except Exception:
            continue

    page_hits = _find_matching_pages(ql)
    if found_lines or page_hits:
        parts = [f"🔎 **Results for '{q}':**"]
        if found_lines:
            parts.append("**Loaded Data Matches:**")
            parts.extend(found_lines)
            parts.append("👉 Use the **Quick Search** box above to view the matching rows.")
        if page_hits:
            parts.append("**Matching Pages:**")
            for dept, lbl, _ in page_hits[:5]:
                parts.append(f"- **{dept} → {lbl}**")
        return "\n".join(parts)

    return (
        f"No exact match found for '{q}' in currently loaded sheets.\n"
        "- Open that module once or click **Reload All** to load more sheets.\n"
        "- Or try: *Live summary*, *Overdue orders*, *Shortages*, *Where is Quality?*, or *Password tips*."
    )


def render_erp_chatbot_panel(lookups: dict):
    """Interactive zero-lag ERP Chatbot drawer inside the app (English)."""
    if not st.session_state.get("erp_chatbot_open", False):
        return
    if "erp_chat_history" not in st.session_state:
        user_nm = str((st.session_state.get("auth_user") or {}).get("name", "Team")).split()[0]
        st.session_state["erp_chat_history"] = [
            {
                "role": "bot",
                "text": f"Hello **{user_nm}**! 👋 I'm your **Kalpana 3D ERP Assistant**. Ask me about any page, department, live order count, shortage, or security tip!",
            }
        ]

    with st.container():
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:12px;background:linear-gradient(120deg,#091e3a 0%,#1d4ed8 55%,#7c3aed 100%);
            color:#ffffff;padding:8px 14px;border-radius:14px 14px 0 0;border:2px solid #93c5fd;border-bottom:none;">
                {_human_mascot_html(size_px=46)}
                <div>
                    <div style="font-weight:900;font-size:0.95rem;color:#fde047;">🤖 Kalpana Smart ERP Chat Bot</div>
                    <div style="font-size:0.74rem;color:#e0f2fe;font-weight:700;">Instant Live Cache Answers &bull; Zero Lag &bull; Pages, Data &amp; Guides</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            qc1, qc2, qc3, qc4, qc5, qc6 = st.columns(6)
            quick_q = None
            if qc1.button("📊 Live Summary", key="cb_q_sum", use_container_width=True):
                quick_q = "Live summary"
            if qc2.button("🔴 Overdue", key="cb_q_ov", use_container_width=True):
                quick_q = "Overdue orders"
            if qc3.button("📦 Shortages", key="cb_q_sh", use_container_width=True):
                quick_q = "Shortages"
            if qc4.button("🧭 Pages", key="cb_q_pg", use_container_width=True):
                quick_q = "All departments & pages"
            if qc5.button("🔐 Security", key="cb_q_sf", use_container_width=True):
                quick_q = "Password & security tips"
            if qc6.button("🧹 Clear", key="cb_q_clr", use_container_width=True):
                st.session_state["erp_chat_history"] = [st.session_state["erp_chat_history"][0]]
                st.rerun()

            if quick_q:
                ans = _answer_erp_chatbot(quick_q, lookups)
                st.session_state["erp_chat_history"].append({"role": "user", "text": quick_q})
                st.session_state["erp_chat_history"].append({"role": "bot", "text": ans})
                st.session_state["erp_chat_history"] = st.session_state["erp_chat_history"][-12:]

            for msg in st.session_state["erp_chat_history"][-8:]:
                if msg["role"] == "user":
                    st.markdown(
                        f'<div style="display:flex;justify-content:flex-end;margin:4px 0;">'
                        f'<div style="background:#dbeafe;color:#0f172a;border:1px solid #93c5fd;border-radius:14px 14px 2px 14px;'
                        f'padding:7px 12px;max-width:78%;font-size:0.84rem;font-weight:700;">🧑 {escape(msg["text"])}</div></div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.info(msg["text"], icon="🤖")

            with st.form("erp_chatbot_form", clear_on_submit=True):
                fc1, fc2 = st.columns([8.5, 1.5])
                typed_q = fc1.text_input(
                    "Ask ERP Bot",
                    placeholder="Ask: 'Overdue orders', 'Where is Quality?', 'SO 26100583', 'Auto mail'...",
                    label_visibility="collapsed",
                )
                send_ok = fc2.form_submit_button("Send ➤", type="primary", use_container_width=True)
            if send_ok and typed_q.strip():
                ans = _answer_erp_chatbot(typed_q.strip(), lookups)
                st.session_state["erp_chat_history"].append({"role": "user", "text": typed_q.strip()})
                st.session_state["erp_chat_history"].append({"role": "bot", "text": ans})
                st.session_state["erp_chat_history"] = st.session_state["erp_chat_history"][-12:]
                st.rerun()



# ================= STORE STOCK SUMMARY (6-STAGE LEDGER & ITEM HISTORY) + PRINTABLE ISSUE SLIP =================
def _build_issue_slip_html(issue_id: str, wo_id: str, motor_part: str, issued_rows: list, issued_date: str, store_keeper: str, receiver: str) -> str:
    prof = get_company_profile()
    logo_uri = _load_logo_data_uri()
    iso_uri = _load_iso_logo_data_uri()
    rows_html = ""
    for i, r in enumerate(issued_rows, 1):
        dest = str(r.get("dest", "Machine Shop"))
        badge_bg = "#dbeafe" if dest == "Machine Shop" else "#ede9fe"
        badge_fg = "#1d4ed8" if dest == "Machine Shop" else "#5b21b6"
        rows_html += (
            f"<tr><td>{i}</td><td><b>{escape(str(r.get('item_code', '-')))}</b></td>"
            f"<td>{escape(str(r.get('item_name', '-')))}</td>"
            f"<td style='text-align:center;font-weight:800'>{escape(str(r.get('qty', '0')))}</td>"
            f"<td style='text-align:center'><span style='background:{badge_bg};color:{badge_fg};padding:2px 8px;border-radius:999px;font-weight:800;font-size:10px;'>{escape(dest)}</span></td></tr>"
        )
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/><title>Issue Slip {escape(issue_id)}</title>
<style>
body{{font-family:'Segoe UI',Arial,sans-serif;background:#f1f5f9;margin:0;padding:16px;color:#0f172a;}}
.card{{max-width:820px;margin:0 auto;background:#fff;border-radius:10px;padding:18px 22px;border:2px solid #1d4ed8;}}
.hdr{{display:flex;align-items:center;justify-content:space-between;border-bottom:2px solid #1d4ed8;padding-bottom:10px;margin-bottom:12px;}}
.meta{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;background:#eff6ff;padding:10px;border-radius:8px;font-size:12px;margin-bottom:12px;}}
table{{width:100%;border-collapse:collapse;font-size:12px;}}
th{{background:#0f172a;color:#fff;padding:7px;text-align:left;}}
td{{border-bottom:1px solid #e2e8f0;padding:7px;}}
.sign{{display:grid;grid-template-columns:1fr 1fr;gap:40px;margin-top:34px;text-align:center;font-size:12px;font-weight:700;}}
.sline{{border-top:1px solid #475569;padding-top:6px;}}
@media print{{body{{background:#fff;padding:0;}}.no-print{{display:none;}}.card{{border:1px solid #94a3b8;}}}}
</style></head><body><div class="card">
<div class="hdr">
  <div style="display:flex;align-items:center;gap:10px;">
    <img src="{logo_uri}" style="width:46px;height:52px;object-fit:cover;border-radius:6px;"/>
    <div><div style="font-size:17px;font-weight:900;color:#091e3a;">{escape(prof['name'])}</div><div style="font-size:11px;font-weight:800;color:#0369a1;">STORE MATERIAL ISSUE SLIP</div></div>
  </div>
  <div style="display:flex;align-items:center;gap:8px;">
    <img src="{iso_uri}" style="height:40px;object-fit:contain;"/>
    <button class="no-print" onclick="window.print()" style="background:#1d4ed8;color:#fff;border:none;border-radius:6px;padding:6px 12px;font-weight:800;cursor:pointer;">🖨 Print Slip</button>
  </div>
</div>
<div class="meta">
  <div><b>Issue ID:</b> {escape(issue_id)}</div><div><b>Work Order:</b> {escape(wo_id)}</div><div><b>Date:</b> {escape(issued_date)}</div>
  <div><b>Motor / Part:</b> {escape(motor_part)}</div><div><b>Store Keeper:</b> {escape(store_keeper)}</div><div><b>Receiver:</b> {escape(receiver)}</div>
</div>
<table><thead><tr><th>#</th><th>Item Code</th><th>Material Name</th><th style="text-align:center">Issued Qty</th><th style="text-align:center">Routed To</th></tr></thead><tbody>{rows_html}</tbody></table>
<div class="sign"><div><div class="sline">Issued By ({escape(store_keeper)})</div></div><div><div class="sline">Received By ({escape(receiver)})</div></div></div>
</div></body></html>"""


def render_stock_summary_page(lookups: dict):
    """Store → Stock Summary: Live 6-Stage Stock Ledger & Item-Wise Full Movement History."""
    st.markdown(
        '<div style="background:linear-gradient(120deg,#0f172a,#1d4ed8,#059669);color:#fff;padding:12px 18px;border-radius:12px;margin-bottom:10px;box-shadow:0 6px 18px rgba(15,23,42,0.18);">'
        '<div style="font-size:1.15rem;font-weight:900;">📦 Store Stock Summary — All-Stage Live Ledger &amp; History</div>'
        '<div style="font-size:0.78rem;opacity:0.92;font-weight:700;">Store RM &bull; Machine Shop WIP &bull; Assembly Stock &bull; Inspection Pending &bull; Accepted FG &bull; Rejection Stock</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    df_inw = load_local_df("Inward_Items", auto_pull_if_missing=True)
    df_iss = load_local_df("WO_Material_Issue", auto_pull_if_missing=True)
    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=True)
    df_pln = load_local_df("Production_Plan", auto_pull_if_missing=True)
    df_act = load_local_df("Production_Actual", auto_pull_if_missing=True)
    df_inp = load_local_df("QA_Inprocess_Inspection", auto_pull_if_missing=False)
    df_fin = load_local_df("QA_Final_Inspection", auto_pull_if_missing=False)

    # Identify final motor part numbers from Work_Order_Master
    final_motor_parts = set()
    if not df_wo.empty:
        mp_c = _find_col(df_wo, ["motor_part_number", "part_number"])
        if mp_c:
            for v in df_wo[mp_c].tolist():
                pn = _extract_part_number(str(v))
                if pn:
                    final_motor_parts.add(normalize_text_key(pn))

    ledger = {}  # item_key -> dict
    def _ensure_item(code_raw: str, name_raw: str = ""):
        k = normalize_text_key(code_raw)
        if not k:
            return None
        if k not in ledger:
            ledger[k] = {
                "Part Number": code_raw.strip(),
                "Item Name": name_raw.strip() if name_raw else "",
                "Store IN": 0.0,
                "Machine Shop WIP": 0.0,
                "Assembly Stock": 0.0,
                "Produced OK": 0.0,
                "Prod Rejection": 0.0,
                "QC Accepted": 0.0,
                "QC Rejection": 0.0,
            }
        elif name_raw and not ledger[k]["Item Name"]:
            ledger[k]["Item Name"] = name_raw.strip()
        return k

    # 1. Store IN (Inward_Items)
    if not df_inw.empty:
        ic = _find_col(df_inw, ["item_code", "part_number", "part_no"])
        nm = _find_col(df_inw, ["item_name", "part_name", "description"])
        qc = _find_col(df_inw, ["received_qty", "inward_qty", "qty", "accepted_qty"])
        if ic and qc:
            for _, r in df_inw.iterrows():
                k = _ensure_item(str(r.get(ic, "")), str(r.get(nm, "")) if nm else "")
                if k:
                    ledger[k]["Store IN"] += _safe_float(r.get(qc, 0.0), 0.0)

    # 2. WO Material Issue (Store OUT -> Machine Shop WIP or Assembly Stock)
    if not df_iss.empty:
        ic = _find_col(df_iss, ["item_code", "part_number", "part_no"])
        nm = _find_col(df_iss, ["item_name", "part_name"])
        qc = _find_col(df_iss, ["issued_qty", "qty"])
        if ic and qc:
            for _, r in df_iss.iterrows():
                c_raw = str(r.get(ic, "")).strip()
                k = _ensure_item(c_raw, str(r.get(nm, "")) if nm else "")
                if k:
                    qv = _safe_float(r.get(qc, 0.0), 0.0)
                    if k in final_motor_parts or c_raw.upper().startswith("FG"):
                        ledger[k]["Assembly Stock"] += qv
                    else:
                        ledger[k]["Machine Shop WIP"] += qv

    # 3. Production Actual (Produced / Rejection)
    if not df_act.empty:
        ic = _find_col(df_act, ["part_number", "item_code", "part_no"])
        nm = _find_col(df_act, ["part_name", "item_name"])
        aq = _find_col(df_act, ["actual_qty", "ok_qty", "produced_qty"])
        rq = _find_col(df_act, ["rejection_qty", "rej_qty"])
        if ic:
            for _, r in df_act.iterrows():
                k = _ensure_item(str(r.get(ic, "")), str(r.get(nm, "")) if nm else "")
                if k:
                    if aq:
                        ledger[k]["Produced OK"] += _safe_float(r.get(aq, 0.0), 0.0)
                    if rq:
                        ledger[k]["Prod Rejection"] += _safe_float(r.get(rq, 0.0), 0.0)

    # 4. Quality Inspection (In-Process & Final)
    for df_q in (df_inp, df_fin):
        if df_q is not None and not df_q.empty:
            ic = _find_col(df_q, ["part_number", "item_code", "part_no"])
            ac = _find_col(df_q, ["accepted_qty", "accept_qty", "ok_qty"])
            rc = _find_col(df_q, ["rejected_qty", "reject_qty", "rej_qty"])
            if ic:
                for _, r in df_q.iterrows():
                    k = _ensure_item(str(r.get(ic, "")))
                    if k:
                        if ac:
                            ledger[k]["QC Accepted"] += _safe_float(r.get(ac, 0.0), 0.0)
                        if rc:
                            ledger[k]["QC Rejection"] += _safe_float(r.get(rc, 0.0), 0.0)

    rows = []
    tot_store = tot_ms = tot_assy = tot_insp = tot_acc = tot_rej = 0.0
    for rec in ledger.values():
        issued_total = rec["Machine Shop WIP"] + rec["Assembly Stock"]
        store_bal = max(0.0, rec["Store IN"] - issued_total)
        ms_bal = max(0.0, rec["Machine Shop WIP"] - rec["Produced OK"] - rec["Prod Rejection"])
        insp_pend = max(0.0, rec["Produced OK"] - rec["QC Accepted"] - rec["QC Rejection"])
        rej_tot = rec["Prod Rejection"] + rec["QC Rejection"]
        tot_store += store_bal
        tot_ms += ms_bal
        tot_assy += rec["Assembly Stock"]
        tot_insp += insp_pend
        tot_acc += rec["QC Accepted"]
        tot_rej += rej_tot
        rows.append({
            "Part Number": rec["Part Number"],
            "Item Name": rec["Item Name"] or "-",
            "Store IN": round(rec["Store IN"], 1),
            "Store Balance": round(store_bal, 1),
            "Machine Shop WIP": round(ms_bal, 1),
            "Assembly Stock": round(rec["Assembly Stock"], 1),
            "Inspection Pending": round(insp_pend, 1),
            "Accepted FG": round(rec["QC Accepted"], 1),
            "Rejection Stock": round(rej_tot, 1),
        })

    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Store Balance</div><div class="kpi-val">{tot_store:,.0f}</div><div class="kpi-detail">Available RM / Parts</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Machine Shop WIP</div><div class="kpi-val">{tot_ms:,.0f}</div><div class="kpi-detail">Issued, In Process</div></div>'
        f'<div class="kpi-card kpi-purple"><div class="kpi-label">Assembly Stock</div><div class="kpi-val">{tot_assy:,.0f}</div><div class="kpi-detail">Final Motor Issues</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Rej / Insp Pend</div><div class="kpi-val">{tot_rej:,.0f} / {tot_insp:,.0f}</div><div class="kpi-detail">Rejection | Awaiting QC</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    df_led = pd.DataFrame(rows)
    if df_led.empty:
        st.info("No stock movements found in loaded sheets yet. Open Inward Items, WO Material Issue or Production Actual once to populate.")
        return

    sq = st.text_input("🔎 Search Part Number or Item Name", placeholder="e.g., 22CMIDEAL, NW3235, 11CMIDEAL...", key="stk_sum_q").strip().lower()
    if sq:
        df_led = df_led[df_led["Part Number"].str.lower().str.contains(re.escape(sq), na=False) | df_led["Item Name"].str.lower().str.contains(re.escape(sq), na=False)].reset_index(drop=True)
    df_led.insert(0, "Sl.No", range(1, len(df_led) + 1))

    if has_action("export"):
        _download_table_button("Export Stock Summary", df_led, "Stock_Summary", "Stock_Summary_All_Stages", "dl_stk_sum_xlsx")
    st.dataframe(style_erp_dataframe(df_led), use_container_width=True, hide_index=True, height=340)

    # Item-Wise Full Movement History Drill-Down
    st.markdown('<div class="screen-heading">🕒 Item-Wise Full Stage Movement History</div>', unsafe_allow_html=True)
    part_opts = sorted(df_led["Part Number"].dropna().unique().tolist())
    sel_part = st.selectbox("Select Part Number to Trace Complete History", part_opts, key="stk_hist_part")
    if sel_part:
        pk = normalize_text_key(sel_part)
        hist = []
        for label_st, df_src, col_p, col_q, col_dt, col_ref in [
            ("1. Store IN (Inward)", df_inw, ["item_code", "part_number"], ["received_qty", "qty"], ["date", "inward_date"], ["inward_id", "grn_no"]),
            ("2. Work Order Released", df_wo, ["motor_part_number", "part_number"], ["target_qty"], ["wo_date"], ["wo_id", "work_order_no"]),
            ("3. Material Issued (Store OUT)", df_iss, ["item_code", "part_number"], ["issued_qty"], ["issued_date"], ["issue_id", "wo_id"]),
            ("4. Production Plan", df_pln, ["part_number", "item_code"], ["plan_qty"], ["date"], ["plan_id", "machine_name"]),
            ("5. Production Actual", df_act, ["part_number", "item_code"], ["actual_qty"], ["date"], ["actual_id", "plan_id"]),
            ("6. QA In-Process Insp", df_inp, ["part_number", "item_code"], ["accepted_qty", "ok_qty"], ["date"], ["inspection_id", "wo_id"]),
            ("7. QA Final Insp", df_fin, ["part_number", "item_code"], ["accepted_qty", "ok_qty"], ["date"], ["inspection_id", "wo_id"]),
        ]:
            if df_src is None or df_src.empty:
                continue
            cp = _find_col(df_src, col_p)
            if not cp:
                continue
            cq = _find_col(df_src, col_q)
            cd = _find_col(df_src, col_dt)
            cr = _find_col(df_src, col_ref)
            for _, rw in df_src.iterrows():
                if normalize_text_key(str(rw.get(cp, ""))) == pk:
                    hist.append({
                        "Stage": label_st,
                        "Reference": str(rw.get(cr, "-")) if cr else "-",
                        "Date": str(rw.get(cd, "-")) if cd else "-",
                        "Qty": str(rw.get(cq, "-")) if cq else "-",
                    })
        if hist:
            st.dataframe(style_erp_dataframe(pd.DataFrame(hist)), use_container_width=True, hide_index=True, height=260)
        else:
            st.info(f"No movement records found yet for `{sel_part}`.")




# ================= 3D ANIMATED ERP PROCESS FLOW, HIGHLIGHTS & SAFETY GUIDE =================
def render_erp_guide_3d_page():
    prof = get_company_profile()
    logo_uri = _load_logo_data_uri()
    motor_cards = _get_clean_motor_cards()

    # Auto-detect live code metadata (auto-updates whenever app.py changes!)
    app_file = Path(__file__).resolve()
    try:
        st_info = app_file.stat()
        last_mod_str = datetime.fromtimestamp(st_info.st_mtime, tz=IST_TZ).strftime("%d %b %Y, %I:%M %p IST")
        code_size_kb = f"{st_info.st_size / 1024:.1f} KB"
    except Exception:
        last_mod_str = datetime.now(IST_TZ).strftime("%d %b %Y, %I:%M %p IST")
        code_size_kb = "-"

    total_depts = len(DEPARTMENTS)
    total_pages = len(ALL_PAGE_CODES)
    total_actions = len(ALL_ACTIONS)
    total_roles = len(ROLE_PRESETS)
    idle_mins = int(IDLE_TIMEOUT_SECONDS // 60)
    auto_sync_s = int(AUTO_SYNC_SECONDS)
    audit_cnt = len(st.session_state.get("audit_logs", []))

    st.markdown(
        """
        <style>
        @keyframes erpFloat3D {
            0%, 100% { transform: translateY(0px) rotateX(0deg); }
            50% { transform: translateY(-6px) rotateX(2deg); }
        }
        @keyframes erpShimmer {
            0% { background-position: 0% 50%; }
            50% { background-position: 100% 50%; }
            100% { background-position: 0% 50%; }
        }
        @keyframes erpArrowPulse {
            0%, 100% { transform: translateX(0px) scale(1); opacity: 0.78; }
            50% { transform: translateX(5px) scale(1.18); opacity: 1; }
        }
        @keyframes erpGlowPulse {
            0%, 100% { box-shadow: 0 10px 26px rgba(14, 165, 233, 0.25); }
            50% { box-shadow: 0 14px 34px rgba(56, 189, 248, 0.48); }
        }
        .eg-hero {
            background: linear-gradient(125deg, #091e3a, #1d4ed8, #0284c7, #059669, #7c3aed);
            background-size: 320% 320%;
            animation: erpShimmer 12s ease infinite, erpGlowPulse 5s ease-in-out infinite;
            color: #ffffff;
            padding: 22px 26px;
            border-radius: 18px;
            margin-bottom: 14px;
            border: 2px solid rgba(255,255,255,0.28);
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 14px;
        }
        .eg-hero-left { display: flex; align-items: center; gap: 16px; }
        .eg-logo-3d {
            width: 68px; height: 76px; object-fit: contain; background: #fff;
            border-radius: 12px; padding: 4px; border: 2px solid #f59e0b;
            box-shadow: 0 10px 22px rgba(0,0,0,0.28);
            animation: erpFloat3D 4.5s ease-in-out infinite;
        }
        .eg-hero-title { font-size: 1.55rem; font-weight: 900; letter-spacing: 0.4px; margin: 0; color: #fff; }
        .eg-hero-sub { font-size: 0.88rem; color: #e0f2fe; font-weight: 600; margin-top: 3px; }
        .eg-live-pill {
            background: rgba(255,255,255,0.18);
            border: 1.5px solid rgba(255,255,255,0.45);
            backdrop-filter: blur(8px);
            border-radius: 12px;
            padding: 9px 14px;
            font-size: 0.78rem;
            font-weight: 800;
            color: #ffffff;
            text-align: right;
            line-height: 1.45;
        }
        .eg-stat-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 10px;
            margin-bottom: 14px;
            perspective: 1000px;
        }
        .eg-stat-card {
            border-radius: 14px;
            padding: 14px 14px;
            color: #ffffff;
            text-align: center;
            border: 1.5px solid rgba(255,255,255,0.32);
            box-shadow: 0 8px 20px rgba(15, 23, 42, 0.16);
            transform-style: preserve-3d;
            transition: transform 0.28s ease, box-shadow 0.28s ease;
        }
        .eg-stat-card:hover {
            transform: translateY(-6px) rotateX(6deg) scale(1.03);
            box-shadow: 0 16px 30px rgba(15, 23, 42, 0.26);
        }
        .eg-stat-num { font-size: 1.75rem; font-weight: 900; line-height: 1.1; }
        .eg-stat-lbl { font-size: 0.72rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.5px; margin-top: 4px; opacity: 0.95; }

        .eg-flow-wrap {
            background: linear-gradient(135deg, #ffffff 0%, #eff6ff 55%, #f5f3ff 100%);
            border: 2px solid #93c5fd;
            border-radius: 16px;
            padding: 18px 16px;
            margin: 10px 0 16px 0;
            box-shadow: 0 10px 26px rgba(15, 23, 42, 0.10);
            perspective: 1200px;
        }
        .eg-sec-title {
            font-size: 1.06rem;
            font-weight: 900;
            color: #0f172a;
            margin-bottom: 12px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px;
        }
        .eg-auto-badge {
            background: linear-gradient(135deg, #059669, #10b981);
            color: #fff; font-size: 0.70rem; font-weight: 800;
            padding: 3px 10px; border-radius: 999px;
        }
        .eg-flow-row {
            display: flex;
            align-items: stretch;
            justify-content: space-between;
            gap: 6px;
            flex-wrap: wrap;
        }
        .eg-step-card {
            flex: 1 1 140px;
            min-width: 135px;
            border-radius: 14px;
            padding: 13px 11px;
            color: #ffffff;
            position: relative;
            border: 1.5px solid rgba(255,255,255,0.35);
            box-shadow: 0 10px 22px rgba(15,23,42,0.18);
            transform-style: preserve-3d;
            transition: transform 0.30s ease, box-shadow 0.30s ease;
        }
        .eg-step-card:hover {
            transform: perspective(800px) rotateY(-6deg) rotateX(4deg) translateY(-7px) scale(1.03);
            box-shadow: 0 18px 34px rgba(15,23,42,0.30);
        }
        .eg-step-num {
            display: inline-block;
            background: rgba(255,255,255,0.24);
            border: 1px solid rgba(255,255,255,0.5);
            border-radius: 999px;
            font-size: 0.66rem;
            font-weight: 900;
            padding: 2px 8px;
            margin-bottom: 6px;
        }
        .eg-step-icon { font-size: 1.45rem; margin-bottom: 3px; }
        .eg-step-name { font-size: 0.88rem; font-weight: 900; line-height: 1.2; margin-bottom: 4px; }
        .eg-step-desc { font-size: 0.72rem; line-height: 1.32; opacity: 0.96; font-weight: 600; }
        .eg-step-count {
            margin-top: 7px;
            font-size: 0.66rem;
            font-weight: 800;
            background: rgba(15,23,42,0.26);
            border-radius: 6px;
            padding: 2px 6px;
            display: inline-block;
        }
        .eg-arrow {
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.35rem;
            font-weight: 900;
            color: #1d4ed8;
            animation: erpArrowPulse 1.6s ease-in-out infinite;
            user-select: none;
        }

        .eg-cards-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(255px, 1fr));
            gap: 12px;
            perspective: 1100px;
        }
        .eg-hl-card {
            background: #ffffff;
            border: 1.5px solid #cbd5e1;
            border-top: 5px solid #2563eb;
            border-radius: 14px;
            padding: 14px 15px;
            box-shadow: 0 7px 18px rgba(15,23,42,0.09);
            transition: transform 0.25s ease, box-shadow 0.25s ease;
        }
        .eg-hl-card:hover {
            transform: translateY(-5px) rotateX(3deg);
            box-shadow: 0 14px 28px rgba(37,99,235,0.20);
        }
        .eg-hl-title { font-size: 0.92rem; font-weight: 900; color: #0f172a; margin-bottom: 5px; }
        .eg-hl-body { font-size: 0.80rem; font-weight: 600; color: #334155; line-height: 1.45; }

        .eg-safe-card {
            background: linear-gradient(135deg, #ffffff 0%, #f0fdf4 100%);
            border: 1.5px solid #86efac;
            border-left: 6px solid #059669;
            border-radius: 13px;
            padding: 13px 15px;
            box-shadow: 0 6px 16px rgba(5,150,105,0.10);
            transition: transform 0.25s ease, box-shadow 0.25s ease;
        }
        .eg-safe-card:hover {
            transform: translateY(-4px) scale(1.02);
            box-shadow: 0 12px 24px rgba(5,150,105,0.22);
        }
        .eg-safe-title { font-size: 0.90rem; font-weight: 900; color: #065f46; margin-bottom: 4px; }
        .eg-safe-body { font-size: 0.79rem; font-weight: 600; color: #1e293b; line-height: 1.42; }

        .eg-dept-card {
            background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
            border: 1.5px solid #93c5fd;
            border-radius: 13px;
            padding: 12px 14px;
            box-shadow: 0 6px 14px rgba(15,23,42,0.08);
            transition: transform 0.24s ease;
        }
        .eg-dept-card:hover { transform: translateY(-4px); }
        .eg-dept-head {
            font-size: 0.88rem; font-weight: 900; color: #1e3a8a;
            border-bottom: 2px solid #dbeafe; padding-bottom: 5px; margin-bottom: 7px;
            display: flex; justify-content: space-between; align-items: center;
        }
        .eg-page-chip {
            display: inline-block;
            background: #eff6ff; color: #0f172a;
            border: 1px solid #93c5fd;
            border-radius: 999px;
            font-size: 0.71rem; font-weight: 700;
            padding: 2px 9px; margin: 2px 3px 2px 0;
        }
        .eg-motor-3d {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 12px;
            margin-top: 10px;
            perspective: 1100px;
        }
        .eg-motor-card {
            background: #ffffff;
            border: 2px solid #93c5fd;
            border-radius: 14px;
            overflow: hidden;
            box-shadow: 0 10px 22px rgba(15,23,42,0.12);
            transition: transform 0.32s ease, box-shadow 0.32s ease;
        }
        .eg-motor-card:hover {
            transform: perspective(800px) rotateY(5deg) translateY(-7px) scale(1.03);
            box-shadow: 0 18px 32px rgba(29,78,216,0.28);
        }
        .eg-motor-img {
            height: 165px; display: flex; align-items: center; justify-content: center;
            padding: 8px; background: linear-gradient(180deg, #ffffff 0%, #f0f9ff 100%);
        }
        .eg-motor-img img { max-width: 100%; max-height: 100%; object-fit: contain; }
        .eg-motor-lbl {
            background: linear-gradient(135deg, #091e3a, #1d4ed8);
            color: #ffffff; text-align: center; padding: 8px;
            font-size: 0.78rem; font-weight: 800;
        }
        .eg-motor-sub { font-size: 0.68rem; font-weight: 600; color: #dbeafe; margin-top: 2px; }
        @media (max-width: 900px) {
            .eg-stat-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
            .eg-motor-3d { grid-template-columns: repeat(2, minmax(0, 1fr)); }
            .eg-arrow { display: none; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # HERO BANNER
    st.markdown(
        f'<div class="eg-hero">'
        f'<div class="eg-hero-left">'
        f'<img class="eg-logo-3d" src="{logo_uri}" alt="Logo"/>'
        f'<div><div class="eg-hero-title">{escape(prof["erp_title"])} — Process Flow &amp; Safety Guide</div>'
        f'<div class="eg-hero-sub">{escape(prof["name"])} &bull; {escape(prof["since_text"])} &bull; Auto-Synced Live Architecture</div></div></div>'
        f'<div class="eg-live-pill">AUTO-UPDATED FROM CODE<br/>Last Update: {escape(last_mod_str)}<br/>App Size: {escape(code_size_kb)}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # LIVE AUTO-COUNTED STAT STRIP
    st.markdown(
        f'<div class="eg-stat-grid">'
        f'<div class="eg-stat-card" style="background:linear-gradient(135deg,#1d4ed8,#0284c7);"><div class="eg-stat-num">{total_depts}</div><div class="eg-stat-lbl">Departments</div></div>'
        f'<div class="eg-stat-card" style="background:linear-gradient(135deg,#059669,#10b981);"><div class="eg-stat-num">{total_pages}</div><div class="eg-stat-lbl">Live Modules / Pages</div></div>'
        f'<div class="eg-stat-card" style="background:linear-gradient(135deg,#d97706,#f59e0b);"><div class="eg-stat-num">{total_roles}</div><div class="eg-stat-lbl">Access Roles</div></div>'
        f'<div class="eg-stat-card" style="background:linear-gradient(135deg,#7c3aed,#a855f7);"><div class="eg-stat-num">{total_actions}</div><div class="eg-stat-lbl">Security Controls</div></div>'
        f'<div class="eg-stat-card" style="background:linear-gradient(135deg,#be123c,#e11d48);"><div class="eg-stat-num">{idle_mins}m</div><div class="eg-stat-lbl">Auto-Logout Safety</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # 3D ANIMATED END-TO-END PROCESS FLOW DIAGRAM
    flow_stages = [
        ("STEP 1", "📋", "Sales & Order Entry", "SO_Master & Live_Tracking capture customer orders, delivery dates & shortages.", "linear-gradient(135deg,#1d4ed8,#0284c7)", len(DEPARTMENTS.get("Sales & Dispatch", []))),
        ("STEP 2", "🧬", "Design & BOM Tree", "Multi-level BOM Builder links Parent → Sub-Assembly → Child + Process Flow.", "linear-gradient(135deg,#7c3aed,#6366f1)", len(DEPARTMENTS.get("Design", []))),
        ("STEP 3", "🗂️", "Master Planning (WO)", "Work Order auto-ID, Process/BOM selection & live 5-stage Status Tracker.", "linear-gradient(135deg,#0f766e,#0d9488)", len(DEPARTMENTS.get("Master Planning", []))),
        ("STEP 4", "🏬", "Store Material Issue", "BOM tick & issue with Store Stock check — blocks over-issue automatically.", "linear-gradient(135deg,#b45309,#f59e0b)", len(DEPARTMENTS.get("Store", []))),
        ("STEP 5", "⚙️", "Production Plan", "Unlocked only after Material Issue! Caps Plan Qty by buildable BOM qty.", "linear-gradient(135deg,#0369a1,#2563eb)", len(DEPARTMENTS.get("Production", []))),
        ("STEP 6", "📊", "Actual & Live Floor", "Plan vs Actual entry logs output, reject & timestamp across 61+ machines.", "linear-gradient(135deg,#059669,#10b981)", len(DEPARTMENTS.get("Live Center", []))),
        ("STEP 7", "✅", "Quality & 7 QC Tools", "NC Register, CAPA, Fishbone Ishikawa SVG, Pareto, Check Sheet & Control.", "linear-gradient(135deg,#be123c,#e11d48)", len(DEPARTMENTS.get("Quality", []))),
        ("STEP 8", "🏆", "HR Rank & Dashboard", "Attendance, Output, Quality, Tasks & Kaizen feed Employee Rank Cards.", "linear-gradient(135deg,#6d28d9,#ec4899)", len(DEPARTMENTS.get("HR", []))),
    ]
    flow_html_parts = []
    for i, (snum, icon, sname, sdesc, sbg, scnt) in enumerate(flow_stages):
        flow_html_parts.append(
            f'<div class="eg-step-card" style="background:{sbg};">'
            f'<div class="eg-step-num">{snum}</div>'
            f'<div class="eg-step-icon">{icon}</div>'
            f'<div class="eg-step-name">{escape(sname)}</div>'
            f'<div class="eg-step-desc">{escape(sdesc)}</div>'
            f'<div class="eg-step-count">{scnt} Live Screen(s)</div>'
            f'</div>'
        )
        if i < len(flow_stages) - 1:
            flow_html_parts.append('<div class="eg-arrow">&#10148;</div>')

    st.markdown(
        f'<div class="eg-flow-wrap">'
        f'<div class="eg-sec-title"><span>🔄 3D End-to-End ERP Process Flow Diagram</span>'
        f'<span class="eg-auto-badge">AUTO-SYNCED: {total_pages} SCREENS</span></div>'
        f'<div class="eg-flow-row">{"".join(flow_html_parts)}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # TABS: Highlights | Safety & Security | Auto Module Map | Motor Gallery
    t_hl, t_safe, t_map, t_motors = st.tabs([
        "🌟 ERP Highlights",
        "🛡️ Safety & Security Points",
        f"🧩 Auto-Updated Module Map ({total_depts} Depts)",
        "⚙️ Product Showcase (3D)",
    ])

    with t_hl:
        _g = globals()
        highlights = [
            ("#1d4ed8", "📊 Live Sale Order & Shortage %", "Tracks only Open/Partial orders with dynamic KPI cards: Total Orders, Pending SO Shortage Materials, Date Crossed % & Orders With Shortage %."),
            ("#059669", "🏭 Live Production Command Center", "Real-time machine boxes (61+ List of Machineries + Assembly Lines A, B, C) showing Plan, Actual, Balance, Reject, Achievement % & TV Kiosk Mode (60s auto-refresh)."),
            ("#7c3aed", "🧬 Multi-Level BOM Explorer", "Visual tree view (Main → Sub-Assembly → Child) merged with Process_Master cycle times, scrap & RP qty with Excel export."),
            ("#d97706", "📅 Delivery Motor Plan Calendar", "Color-coded monthly calendar (Upcoming Blue, Crossed Red, Completed Green) — click any date box to inspect scheduled orders."),
            ("#be123c", "🎯 Quality Objectives & 7 QC Tools", "Department-wise Quality Objectives drill-down plus interactive Ishikawa Fishbone (SVG download), Pareto, Check Sheet & Control analysis."),
            ("#0284c7", "🏆 HR Employee Rank Cards & Badges", "Auto-computes weighted score (Attendance 25%, Production 30%, Quality 25%, Tasks 20% + Kaizen bonus) with Star, Zero Defect, Kaizen & Target Hit badges."),
        ]
        # Auto-detected live enhancements (appear automatically when present in app.py!)
        if "render_erp_chatbot_panel" in _g:
            highlights.append(("#7c3aed", "🤖 Smart ERP Chat Bot (🤖 Bot)", "Click '🤖 Bot' in the top command bar to ask live counts, overdue orders, shortages, page locations, or security tips with instant cached answers."))
        if "_human_mascot_html" in _g:
            highlights.append(("#2563eb", "🧑‍🔧 Realistic 3D Engineer Mascot", "Built-in animated 3D engineer guide on the Login page, page guidance ribbons, Chat Bot header, and celebration popup on every saved entry (zero lag)."))
        if "render_quick_favorites_bar" in _g:
            highlights.append(("#d97706", "⭐ Quick Pin Favorite Pages (⭐ Pins)", "Pin up to 5 frequently used pages from any department for 1-click navigation right from the top command bar."))
        if "render_broadcast_notice_banner" in _g and "render_team_live_pulse_expander" in _g:
            highlights.append(("#dc2626", "📢 Admin Team Pulse & Flash Notice", "Admin-only panel ('🛡️' button) showing who is online on LAN, real-time cross-PC activity feed & instant flash announcements across all PCs."))
        if "_get_shared_erp_bus" in _g and "_ensure_bg_sync_daemon" in _g:
            highlights.append(("#0f766e", "⚡ Shared RAM Bus & Silent Auto-Sync", f"All LAN PCs share one thread-safe RAM copy while a background daemon silently syncs core sheets every ~{auto_sync_s}s — zero hangs, zero spinners."))
        if "render_exception_fast_report" in _g or "_build_md_morning_report_html" in _g:
            highlights.append(("#0369a1", "📥 MD Report & 10-Sec Fast Analytics", "1-click printable '📥 MD Rpt' download, 10-second Exception Report, 30-day Production vs Rejection trend chart & Daily Target Thermometer."))
        if "_build_wo_job_card_html" in _g or "CRITICAL_ALERT_SHEETS" in _g:
            highlights.append(("#9333ea", "🏷️ Barcode Job Card & Auto-Mail Hooks", "Printable SVG-barcode WO Job Cards, 1-click WhatsApp order summary copy, Purchase Priority aggregator & instant alert hooks (NC, Breakdown, Leave)."))
        if "render_walking_doctor_wellness" in _g:
            highlights.append(("#0891b2", "🩺 3D Wellness Doctor Companion (Every 10m)", "A friendly 3D doctor walks in from the right every 10 minutes (zero lag, click-through non-blocking) reminding staff to drink water, blink eyes, stretch & take short breaks."))
        if "render_stock_summary_page" in _g:
            highlights.append(("#0f766e", "📦 Store Stock Summary & Printable Issue Slip", "Live 6-stage stock ledger (Store RM → Machine Shop WIP → Assembly → Inspection → FG → Rejection) with item-wise full movement history & printable Issue Slips."))
        highlights.append(("#6d28d9", "🔄 Zero-Touch Auto-Updating Guide", "Reads live DEPARTMENTS, PAGE_LABELS, ROLE_PRESETS, ALL_ACTIONS, active feature hooks & app.py metadata — future code updates appear here automatically!"))

        st.markdown(
            '<div class="eg-cards-grid">'
            + "".join(
                f'<div class="eg-hl-card" style="border-top-color:{clr};">'
                f'<div class="eg-hl-title">{escape(ttl)}</div>'
                f'<div class="eg-hl-body">{escape(body)}</div></div>'
                for clr, ttl, body in highlights
            )
            + '</div>',
            unsafe_allow_html=True,
        )

    with t_safe:
        safety_points = [
            ("🔐 SHA-256 Salted Password Security", "Passwords are never compared in plain text — every account verifies using salted SHA-256 cryptographic hashing."),
            ("🎫 HMAC-SHA256 Signed Session Tokens", "Browser URL sessions are cryptographically signed with HMAC-SHA256 using SECRET_KEY and auto-expire if tampered or timed out."),
            (f"⏱️ {idle_mins}-Minute Auto-Logout Guard", f"Inactive user sessions automatically log out after {idle_mins} minutes, protecting shopfloor & office PCs from unauthorized use."),
            ("👥 Role-Based Access Control (RBAC)", f"Supports {total_roles} preset roles ({', '.join(ROLE_PRESETS.keys())}) with department, page & {total_actions} granular action checks (view, add, edit, delete, approve, export, etc.)."),
            ("💰 Cost & Rate Column Masking", "Users without 'view_costs' permission (including Viewers) automatically have rate, amount, price, total, invoice & debit columns hidden."),
            ("🛑 Production & Material Gatekeeping", "WO Material Issue blocks over-issue beyond Store Stock / WO Target. Production Plan blocks planning without Material Issue. Production Actual blocks exceeding Plan Qty."),
            ("📝 Live Audit Trail Logging", f"Logs login attempts, timeouts, permission changes & Google Sheet edits (up to 500 recent entries in Admin Audit Log). Current session entries: {audit_cnt}."),
            ("🌐 Local Network (LAN) Isolation", "Runs internally on local IP (0.0.0.0:8502) without exposing the ERP to the public internet, controlled by Windows & K7 Firewall."),
            ("☁️ Live Google Sheet Backup", "All transactions write directly to Google Sheets via Apps Script backend — local PC restarts never lose business records."),
            ("👁️ Read-Only Safe Viewer Mode", "All Employee_Master staff default to safe Viewer access (view + export only), preventing accidental edits or deletions."),
            ("🛡️ Admin-Only Team Pulse & Broadcast", "Live online user lists, cross-PC activity feeds & Broadcast Flash Notice controls are strictly locked to Admin logins only."),
            ("⚡ Pooled Non-Blocking Sync Guard", "Uses keep-alive HTTP connection pooling and staggered background refreshes to prevent multi-PC freezes and Google Apps Script rate limits."),
        ]
        st.markdown(
            '<div class="eg-cards-grid">'
            + "".join(
                f'<div class="eg-safe-card">'
                f'<div class="eg-safe-title">{escape(ttl)}</div>'
                f'<div class="eg-safe-body">{escape(body)}</div></div>'
                for ttl, body in safety_points
            )
            + '</div>',
            unsafe_allow_html=True,
        )

    with t_map:
        st.caption(f"Live auto-generated directly from `DEPARTMENTS` in `app.py` — **{total_depts} Departments** &bull; **{total_pages} Modules**. Any new tab added to the code appears here automatically!")
        dept_cards = []
        for d_name, p_list in DEPARTMENTS.items():
            chips = "".join(
                f'<span class="eg-page-chip">{escape(PAGE_LABELS.get(pc, pc.replace("_", " ")))}</span>'
                for pc in p_list
            )
            dept_cards.append(
                f'<div class="eg-dept-card">'
                f'<div class="eg-dept-head"><span>{escape(d_name)}</span><span class="eg-auto-badge">{len(p_list)}</span></div>'
                f'<div>{chips}</div></div>'
            )
        st.markdown(f'<div class="eg-cards-grid">{"".join(dept_cards)}</div>', unsafe_allow_html=True)

    with t_motors:
        st.caption("Auto-loaded live from `C:\\SuperApp\\motors\\` via `_get_clean_motor_cards()`. Add or replace images anytime!")
        m_html = "".join(
            f'<div class="eg-motor-card">'
            f'<div class="eg-motor-img">'
            + (f'<img src="{escape(src)}" alt="{escape(title)}"/>' if src else '<span style="color:#64748b;font-weight:700;">Image Not Found</span>')
            + f'</div>'
            f'<div class="eg-motor-lbl">{escape(title)}<div class="eg-motor-sub">{escape(sub)}</div></div>'
            f'</div>'
            for title, sub, src in motor_cards
        )
        st.markdown(f'<div class="eg-motor-3d">{m_html}</div>', unsafe_allow_html=True)


# ================= MAIN APP EXECUTION =================
render_login_gate()

st.session_state.setdefault("tabs", [])
st.session_state.setdefault("masters_initialized", False)
st.session_state.setdefault("active_dept", "Live Center")
st.session_state.setdefault("active_page", "__OVERALL_DASHBOARD__")
st.session_state.setdefault("so_detail_idx", None)
st.session_state.setdefault("cache_bust", 0)

qp = st.query_params
qp_dept = str(qp.get("dept", "") or "").strip()
qp_page = str(qp.get("page", "") or "").strip()
if qp_dept in DEPARTMENTS and qp_page in DEPARTMENTS[qp_dept] and can_access_page(qp_dept, qp_page):
    st.session_state["active_dept"] = qp_dept
    st.session_state["active_page"] = qp_page

if not st.session_state["masters_initialized"]:
    _init_bust = int(st.session_state.get("cache_bust", 0))
    # Load ONLY core tabs in parallel at startup; other tabs lazy-load on first visit!
    _core_tabs = [
        "Employee_Master",
        "Customer_Master",
        "Live_Tracking",
        "SO_Master",
    ]
    with st.spinner("Fast-loading ERP data in parallel..."):
        try:
            st.session_state["tabs"] = cached_fetch_tabs(_init_bust)
        except Exception:
            st.session_state["tabs"] = []

        def _fetch_one(tab_n):
            return tab_n, cached_parse_sheet_df(tab_n, _init_bust)

        with ThreadPoolExecutor(max_workers=6) as _ex:
            _futs = {_ex.submit(_fetch_one, t): t for t in _core_tabs}
            for _fut in as_completed(_futs):
                _tn = _futs[_fut]
                try:
                    _tn, (_df, _hdrs) = _fut.result()
                    st.session_state[f"mem_df_{_tn}"] = _df
                    st.session_state[f"headers_{_tn}"] = _hdrs
                    st.session_state[f"last_sync_{_tn}"] = time.time()
                except Exception:
                    pass
    provision_employees_as_viewers(force=False)
    st.session_state["masters_initialized"] = True

active_user = st.session_state["auth_user"]
allowed_depts = [d for d in ALL_DEPT_NAMES if any(can_access_page(d, p) for p in DEPARTMENTS[d])]
if st.session_state["active_dept"] not in allowed_depts:
    st.session_state["active_dept"] = allowed_depts[0] if allowed_depts else "Live Center"
active_dept = st.session_state["active_dept"]
dept_pages = [p for p in DEPARTMENTS[active_dept] if can_access_page(active_dept, p)]
if st.session_state["active_page"] not in dept_pages:
    st.session_state["active_page"] = dept_pages[0] if dept_pages else "__OVERALL_DASHBOARD__"
active_page = st.session_state["active_page"]

prof = get_company_profile()
_global_logo_uri = _load_logo_data_uri()
st.markdown(
    f'<div class="erp-banner">'
    f'<div style="display:flex;align-items:center;gap:12px;">'
    f'<img class="erp-banner-logo" src="{_global_logo_uri}" alt="Logo"/>'
    f'<div><div class="erp-banner-title">{escape(prof["erp_title"])}</div>'
    f'<div class="erp-banner-sub">{escape(prof["name"])} &bull; {escape(prof["since_text"])} &bull; {int(IDLE_TIMEOUT_SECONDS // 60)}-Min Auto Logout</div></div></div>'
    f'<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">'
    f'{_load_iso_badge_html(compact=True)}'
    f'<div class="erp-banner-user-pill">👤 {escape(active_user["name"])} &bull; {escape(active_user["role"])}</div></div></div>',
    unsafe_allow_html=True,
)

auth_tok = quote(str(st.session_state.get("_session_auth_token") or qp.get("auth", "") or ""))
menu_html = ['<div class="freedom-menubar">']
for dept in allowed_depts:
    if dept == "ERP Guide":
        g_href = f"?auth={auth_tok}&dept={quote(dept)}&page=__ERP_GUIDE__" if auth_tok else f"?dept={quote(dept)}&page=__ERP_GUIDE__"
        g_cls = "dept-trigger erp-guide-pill active-dept" if active_page == "__ERP_GUIDE__" else "dept-trigger erp-guide-pill"
        menu_html.append(f'<div class="dept-hover-item"><a class="{g_cls}" href="{g_href}" target="_self">✨ ERP Guide</a></div>')
        continue
    d_cls = "dept-trigger active-dept" if dept == active_dept else "dept-trigger"
    subs = []
    for p in DEPARTMENTS[dept]:
        if not can_access_page(dept, p):
            continue
        lbl = PAGE_LABELS.get(p, p.replace("_", " "))
        p_cls = "dept-sublink active-page" if (dept == active_dept and p == active_page) else "dept-sublink"
        href = f"?auth={auth_tok}&dept={quote(dept)}&page={quote(p)}" if auth_tok else f"?dept={quote(dept)}&page={quote(p)}"
        subs.append(f'<a class="{p_cls}" href="{href}" target="_self">{escape(lbl)}</a>')
    menu_html.append(f'<div class="dept-hover-item"><span class="{d_cls}">{escape(dept)} &#9662;</span><div class="dept-submenu">{"".join(subs)}</div></div>')
menu_html.append("</div>")
st.markdown("".join(menu_html), unsafe_allow_html=True)

tb1, tb2, tb3, tb4 = st.columns([5.2, 1.4, 1.4, 1.2])
tb1.markdown(f'<div class="erp-screen-title">{escape(active_dept)} &rarr; {escape(PAGE_LABELS.get(active_page, active_page))}</div>', unsafe_allow_html=True)
if tb2.button("Sync Sheet", use_container_width=True, disabled=not has_action("auto_sync")):
    try:
        if active_page not in VIRTUAL_SHEET_PAGES and not active_page.startswith("__"):
            _bus = _get_shared_erp_bus()
            with _bus["lock"]:
                _bus["tables"].pop(active_page, None)
            st.cache_data.clear()
            st.session_state.pop(f"mem_df_{active_page}", None)
            st.session_state.pop(f"last_sync_{active_page}", None)
            if active_page == "Process_Master":
                st.session_state.pop("_memo_pm_part_opts", None)
            pull_sheet_to_store(active_page, force_refresh=True)
        st.rerun()
    except Exception as e:
        st.error(str(e))
if tb3.button("Reload All", use_container_width=True, disabled=not has_action("auto_sync")):
    st.cache_data.clear()
    _bus = _get_shared_erp_bus()
    with _bus["lock"]:
        _bus["tables"].clear()
        _bus["versions"].clear()
        _bus["last_bg_sync_ts"] = 0.0
    st.session_state["masters_initialized"] = False
    st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
    st.session_state.pop("_memo_items_opts", None)
    st.session_state.pop("_memo_pm_part_opts", None)
    st.session_state.pop("_memo_proc_index", None)
    for _k in [k for k in list(st.session_state.keys()) if k.startswith("cache_bust_") or k.startswith("mem_df_") or k.startswith("last_sync_")]:
        st.session_state.pop(_k, None)
    st.rerun()
if tb4.button("Logout", type="secondary", use_container_width=True):
    log_audit("LOGOUT", "Signed out")
    _clear_auth_session(idle_expired=False)
    st.rerun()

_ensure_bg_sync_daemon()
_record_user_presence(active_page)
lookups = build_reference_lookups()
render_motivation_toast()
render_walking_doctor_wellness()
if not st.session_state.get("lp_tv_kiosk_mode", False):
    render_broadcast_notice_banner()
    render_top_smart_bar(lookups, active_page, str(st.session_state.get("active_dept", "Live Center")))
    render_quick_favorites_bar(active_page, str(st.session_state.get("active_dept", "Live Center")))
    render_erp_chatbot_panel(lookups)
    render_team_live_pulse_expander()
    if active_page in ("__OVERALL_DASHBOARD__", "Live_Production", "Production_Actual", "Production_Plan"):
        render_daily_target_thermometer()
    render_3d_page_guide_strip(active_page)
df_live = load_local_df("Live_Tracking") if active_page in ("__OVERALL_DASHBOARD__", "__DASHBOARD__", "__SO_360__") else pd.DataFrame()

if active_page == "__OVERALL_DASHBOARD__":
    render_exception_fast_report(lookups)
    render_overall_dashboard_calendar_view(df_live, lookups)
elif active_page == "__MANAGE_APP__":
    render_manage_app_console()
elif active_page == "__COMPANY_DETAILS__":
    render_company_details_page(show_header_bar=True)
elif active_page == "__EMPLOYEE_PERMISSIONS__":
    render_employee_permissions_page(show_header_card=True)
elif active_page == "__DASHBOARD__":
    df_live_open = _filter_live_sale_orders_open_partial_pending(df_live)

    df_mapped_open = apply_customer_name_mapping(df_live_open, lookups) if not df_live_open.empty else pd.DataFrame()
    cust_col = next((c for c in df_mapped_open.columns if "customer" in c and "name" in c), None) if not df_mapped_open.empty else None
    so_col = next((c for c in df_mapped_open.columns if "so_number" in c or "so_no" in c or "sale_order" in c), None) if not df_mapped_open.empty else None
    del_col = next((c for c in df_mapped_open.columns if "delivery" in c and "date" in c), None) if not df_mapped_open.empty else None
    st_col = ("overall_status" if "overall_status" in df_mapped_open.columns else next((c for c in df_mapped_open.columns if "status" in c), None)) if not df_mapped_open.empty else None
    mot_col = next((c for c in df_mapped_open.columns if "motor_name" in c or "motor" in c), None) if not df_mapped_open.empty else None
    sh_col = next((c for c in df_mapped_open.columns if "shortage" in c and "item" in c), None) if not df_mapped_open.empty else None

    cust_opts = ["ALL CUSTOMERS"]
    if cust_col:
        cust_opts += sorted({normalize_text_display(x) for x in df_mapped_open[cust_col].tolist() if normalize_text_display(x)}, key=str.lower)

    # Render KPI placeholder at top so cards stay above filters & update dynamically with Customer/Search filters
    dash_kpi_slot = st.empty()
    render_color_legend()

    fc1, fc2, fc3 = st.columns([3.0, 2.6, 1.4])
    sel_customer = fc1.selectbox("Filter by Customer", cust_opts, key="live_so_cust_filter")
    search_q = fc2.text_input("Search SO / Customer / Motor / Shortage", "", key="live_so_search").strip().lower()
    if fc3.button("Reset Filters", key="live_so_reset_btn", use_container_width=True):
        st.session_state["live_so_cust_filter"] = "ALL CUSTOMERS"
        st.session_state["live_so_search"] = ""
        st.session_state["so_detail_idx"] = None
        st.rerun()

    df_cust_view = df_live_open.copy()
    if not df_live_open.empty:
        mask = pd.Series(True, index=df_live_open.index)
        if sel_customer != "ALL CUSTOMERS" and cust_col:
            mask &= df_mapped_open[cust_col].map(normalize_text_display) == sel_customer
        if search_q:
            cols_to_check = [c for c in (cust_col, so_col, mot_col, sh_col, st_col) if c]
            q_mask = pd.Series(False, index=df_live_open.index)
            for c in cols_to_check:
                q_mask |= df_mapped_open[c].astype(str).str.lower().str.contains(re.escape(search_q), na=False)
            mask &= q_mask
        df_cust_view = df_live_open[mask].copy()

    filter_sig = f"{sel_customer}|{search_q}"
    if st.session_state.get("live_so_filter_sig") != filter_sig:
        st.session_state["live_so_filter_sig"] = filter_sig
        st.session_state["so_detail_idx"] = None

    df_cat = attach_delivery_category_column(df_cust_view, del_col) if not df_cust_view.empty else pd.DataFrame()
    n_all = len(df_cat)
    n_cr = int((df_cat["_del_cat_code"] == "CROSSED").sum()) if n_all else 0
    n_7d = int((df_cat["_del_cat_code"] == "WITHIN_7_DAYS").sum()) if n_all else 0
    n_up = int((df_cat["_del_cat_code"] == "UPCOMING").sum()) if n_all else 0

    df_sh_pending_kpi = _build_pending_so_shortage_materials_df(df_cust_view, lookups)
    sh_mat_cnt = len(df_sh_pending_kpi)
    if not df_cust_view.empty and sh_col and sh_col in df_cust_view.columns:
        sh_orders_cnt = int(df_cust_view[sh_col].apply(lambda v: len(split_shortage_entries(v)) > 0).sum())
    else:
        sh_orders_cnt = 0
    sh_orders_pct = round((sh_orders_cnt / n_all) * 100, 1) if n_all else 0.0
    cross_pct = round((n_cr / n_all) * 100, 1) if n_all else 0.0
    dash_scope_lbl = "Live Sheet" if (sel_customer == "ALL CUSTOMERS" and not search_q) else "Filtered View"
    dash_kpi_slot.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Total (Live Sale Order)</div><div class="kpi-val">{n_all:,}</div><div class="kpi-detail">{escape(dash_scope_lbl)} &bull; {time.strftime("%I:%M:%S %p")}</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Pending SO Shortage Materials</div><div class="kpi-val">{sh_mat_cnt:,}</div><div class="kpi-detail">Across {sh_orders_cnt:,} Order(s)</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Date Crossed</div><div class="kpi-val">{n_cr:,} ({cross_pct}%)</div><div class="kpi-detail">Overdue Records</div></div>'
        f'<div class="kpi-card kpi-purple"><div class="kpi-label">Orders With Shortage</div><div class="kpi-val">{sh_orders_cnt:,} ({sh_orders_pct}%)</div><div class="kpi-detail">{sh_orders_cnt:,} / {n_all:,} Orders Affected</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if not df_mapped_open.empty and cust_col:
        with st.expander("Customer-Wise Live Order Summary", expanded=False):
            df_m_cat = attach_delivery_category_column(df_mapped_open, del_col)
            sum_rows = []
            for cname, grp in df_m_cat.groupby(cust_col, sort=True):
                c_disp = normalize_text_display(cname) or "Unknown Customer"
                sum_rows.append({
                    "Customer Name": c_disp,
                    "Open / Partial Orders": len(grp),
                    "Date Crossed": int((grp["_del_cat_code"] == "CROSSED").sum()),
                    "Within 7 Days": int((grp["_del_cat_code"] == "WITHIN_7_DAYS").sum()),
                    "Upcoming": int((grp["_del_cat_code"] == "UPCOMING").sum()),
                })
            df_cust_sum = pd.DataFrame(sum_rows)
            if not df_cust_sum.empty:
                df_cust_sum = df_cust_sum.sort_values(["Date Crossed", "Open / Partial Orders"], ascending=[False, False]).reset_index(drop=True)
                df_cust_sum.insert(0, "Sl.No", range(1, len(df_cust_sum) + 1))
                st.dataframe(style_erp_dataframe(df_cust_sum), use_container_width=True, hide_index=True, height=230)

    t1, t2, t3, t4 = st.tabs([
        f"All Open/Partial ({n_all})",
        f"Date Crossed ({n_cr})",
        f"Within 7 Days ({n_7d})",
        f"Upcoming ({n_up})",
    ])
    for tab_obj, code_filter, tag in [
        (t1, None, "all"),
        (t2, "CROSSED", "cr"),
        (t3, "WITHIN_7_DAYS", "7d"),
        (t4, "UPCOMING", "up"),
    ]:
        with tab_obj:
            sub = df_cat if code_filter is None else df_cat[df_cat["_del_cat_code"] == code_filter].copy()
            sub = sub.drop(columns=["_del_cat_code"], errors="ignore").reset_index(drop=True)
            if sub.empty:
                st.info("No records in this delivery category.")
            else:
                disp = prepare_display_dataframe(sub, lookups, "Live_Tracking")
                # Prepend Motor Part Number to Motor Name (PART_NO - Motor Name) when available
                try:
                    m_disp_col = next((c for c in disp.columns if "motor" in c.lower() and "name" in c.lower()), None)
                    if m_disp_col:
                        # Build lookup maps from cached SO_Master and Items_Master (0 API calls)
                        so_part_map = {}
                        df_som = st.session_state.get("mem_df_SO_Master")
                        if df_som is not None and not df_som.empty:
                            som_so = next((c for c in df_som.columns if "so_number" in c or "so_no" in c or "sale_order" in c), None)
                            som_pn = next((c for c in df_som.columns if ("part" in c or "motor" in c or "item" in c) and ("no" in c or "num" in c or "code" in c)), None)
                            if som_so and som_pn:
                                for _, r_so in df_som.iterrows():
                                    k_so = str(r_so.get(som_so, "")).strip()
                                    v_pn = str(r_so.get(som_pn, "")).strip()
                                    if k_so and v_pn and k_so not in so_part_map:
                                        so_part_map[k_so] = v_pn
                        item_name_to_code = {}
                        df_itm = st.session_state.get("mem_df_Items_Master")
                        if df_itm is not None and not df_itm.empty:
                            ic_col = next((c for c in df_itm.columns if "item" in c and "code" in c), None) or next((c for c in df_itm.columns if "part" in c and ("no" in c or "code" in c)), None)
                            in_col = next((c for c in df_itm.columns if "item" in c and "name" in c), None) or next((c for c in df_itm.columns if "motor" in c and "name" in c), None)
                            if ic_col and in_col:
                                for _, r_it in df_itm.iterrows():
                                    nm_k = str(r_it.get(in_col, "")).strip().lower()
                                    cd_v = str(r_it.get(ic_col, "")).strip()
                                    if nm_k and cd_v and nm_k not in item_name_to_code:
                                        item_name_to_code[nm_k] = cd_v
                        sub_pn_col = next((c for c in sub.columns if ("part" in c or "motor" in c or "item" in c) and ("no" in c or "num" in c or "code" in c)), None)
                        sub_so_col = next((c for c in sub.columns if "so_number" in c or "so_no" in c or "sale_order" in c), None)
                        new_names = []
                        for idx_r in range(len(disp)):
                            cur_nm = str(disp.iloc[idx_r][m_disp_col]).strip()
                            pn = ""
                            if sub_pn_col and idx_r < len(sub):
                                pn = str(sub.iloc[idx_r].get(sub_pn_col, "")).strip()
                            if not pn and sub_so_col and idx_r < len(sub):
                                pn = so_part_map.get(str(sub.iloc[idx_r].get(sub_so_col, "")).strip(), "")
                            if not pn and cur_nm:
                                pn = item_name_to_code.get(cur_nm.lower(), "")
                            if pn and cur_nm and not cur_nm.lower().startswith(pn.lower()):
                                new_names.append(f"{pn} - {cur_nm}")
                            else:
                                new_names.append(cur_nm)
                        disp[m_disp_col] = new_names
                except Exception:
                    pass
                if has_action("export"):
                    _download_table_button(f"Export {tag.upper()}", disp, "Live_SO", f"Live_SO_{tag}", f"dl_live_{tag}")
                _tbl_ver = int(st.session_state.get("so_tbl_ver", 0))
                _active_idx = st.session_state.get("so_detail_idx")
                _active_tag = st.session_state.get("so_detail_tag")
                _styled_disp = style_erp_dataframe(disp)
                if _active_idx is not None and _active_tag == tag and 0 <= int(_active_idx) < len(disp):
                    _pos = int(_active_idx)
                    def _hl_active_so_row(row):
                        if row.name == disp.index[_pos]:
                            return ["background-color: #bfdbfe; color: #091e3a; font-weight: 800;"] * len(row)
                        return [""] * len(row)
                    try:
                        _styled_disp = _styled_disp.apply(_hl_active_so_row, axis=1)
                    except Exception:
                        pass
                ev = st.dataframe(
                    _styled_disp,
                    use_container_width=True,
                    hide_index=True,
                    height=360,
                    key=f"live_so_tbl_{tag}_{filter_sig}_{_tbl_ver}",
                    on_select="rerun",
                    selection_mode="single-row",
                )
                sel_rows = (ev.selection.rows if ev and getattr(ev, "selection", None) else [])
                if sel_rows:
                    new_sel = (tag, int(sel_rows[0]))
                    if st.session_state.get("_so_last_tbl_sel") != new_sel:
                        st.session_state["_so_last_tbl_sel"] = new_sel
                        st.session_state["so_detail_idx"] = int(sel_rows[0])
                        st.session_state["so_detail_tag"] = tag
                        st.session_state["live_so_drawer_df"] = sub
                        st.rerun()

    # Moved outside the tab loop to prevent StreamlitDuplicateElementKey
    if st.session_state.get("so_detail_idx") is not None and st.session_state.get("live_so_drawer_df") is not None:
        render_sale_order_detail_drawer(st.session_state["live_so_drawer_df"], lookups, "so_detail_idx")

    df_sh_pending = df_sh_pending_kpi
    st.markdown(f'<div class="screen-heading">Pending SO Shortage Materials ({len(df_sh_pending)})</div>', unsafe_allow_html=True)
    if not df_sh_pending.empty and has_action("export"):
        _download_table_button("Export Pending SO Shortage Materials", df_sh_pending, "Pending_SO_Shortage", "Pending_SO_Shortage_Materials", "dl_pending_so_sh")
    st.dataframe(style_erp_dataframe(df_sh_pending), use_container_width=True, hide_index=True, height=280)

    df_prio_sh = _build_common_shortage_priority_df(df_sh_pending)
    if not df_prio_sh.empty:
        st.markdown(f'<div class="screen-heading">🛒 Purchase Priority — Common Shortage Aggregator ({len(df_prio_sh)} Unique Materials)</div>', unsafe_allow_html=True)
        if has_action("export"):
            _download_table_button("Export Purchase Priority List", df_prio_sh, "Shortage_Priority", "Purchase_Priority_Shortage", "dl_prio_sh_xlsx")
        st.dataframe(style_erp_dataframe(df_prio_sh), use_container_width=True, hide_index=True, height=260)
elif active_page == "__PERFORMANCE_CARD__":
    render_hr_performance_card_page(lookups)
elif active_page == "__LIVE_PRODUCTION__":
    render_live_production_page(
        load_local_df("LIST OF MACHINERIES", auto_pull_if_missing=True),
        load_local_df("Production_Plan", auto_pull_if_missing=True),
        load_local_df("Production_Actual", auto_pull_if_missing=True),
    )
elif active_page == "__ERP_GUIDE__":
    render_erp_guide_3d_page()
elif active_page == "__STOCK_SUMMARY__":
    render_stock_summary_page(lookups)
elif active_page == "__SO_360__":
    render_colorful_screen_dashboard(df_live, "__SO_360__", lookups)
    render_color_legend()
    so_list = sorted({str(x).strip() for x in df_live.get("so_number", pd.Series(dtype=str)).tolist() if str(x).strip()}) if not df_live.empty else []
    if so_list:
        sel_so = st.selectbox("Select Sale Order", so_list, key="so_360_pick")
        sub_so = df_live[df_live["so_number"].astype(str).str.strip() == sel_so].reset_index(drop=True)
        st.session_state["so_360_idx"] = 0
        render_sale_order_detail_drawer(sub_so, lookups, "so_360_idx")
        st.dataframe(style_erp_dataframe(prepare_display_dataframe(sub_so, lookups, "SO_360")), use_container_width=True, hide_index=True)
else:
    _pg_lbl = PAGE_LABELS.get(active_page, active_page.replace("_", " "))
    _m_thumbs = [src for _, _, src in _get_clean_motor_cards() if src]
    _thumb_uri = _m_thumbs[abs(hash(active_page)) % len(_m_thumbs)] if _m_thumbs else _global_logo_uri
    st.markdown(
        f'<div class="page-3d-strip">'
        f'<div class="page-3d-left">'
        f'<img class="page-3d-thumb" src="{escape(_thumb_uri)}" alt="Module Icon"/>'
        f'<div><div class="page-3d-title">{escape(_pg_lbl)}</div>'
        f'<div class="page-3d-sub">{escape(active_dept)} &bull; {escape(prof["name"])} &bull; Live Connected Sheet</div></div></div>'
        f'<span class="page-3d-badge">⚡ 3D LIVE MODULE</span>'
        f'</div>',
        unsafe_allow_html=True,
    )
    render_generic_sheet_page(active_page, lookups)
