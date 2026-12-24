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
        "departments": ["Live Center", "Master Planning", "Sales & Dispatch", "Store", "Purchase", "Production", "Quality", "Maintenance"],
        "pages": [
            "__DASHBOARD__", "__SO_360__", "__LIVE_PRODUCTION__", "SO_Master", "GRN_Master", "Shortage_Master",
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

    /* ================= LIVE PRODUCTION INDIVIDUAL COLORFUL BOXES ================= */
    .lp-selector-bar { background: linear-gradient(135deg, #f0f9ff 0%, #fefce8 50%, #fdf2f8 100%); border: 1px solid #93c5fd; border-left: 5px solid #0284c7; border-radius: 10px; padding: 10px 14px; margin: 6px 0 10px 0; box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08); }
    .lp-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 10px 0 14px 0; }
    .lp-card { border-radius: 12px; padding: 13px 15px; color: #ffffff; position: relative; overflow: hidden; box-shadow: 0 8px 20px rgba(15, 23, 42, 0.16); border: 1px solid rgba(255, 255, 255, 0.32); transition: transform 0.15s ease; }
    .lp-card:hover { transform: translateY(-2px); }
    .lp-theme-0 { background: linear-gradient(135deg, #0f172a 0%, #1d4ed8 55%, #06b6d4 100%); }
    .lp-theme-1 { background: linear-gradient(135deg, #064e3b 0%, #059669 55%, #34d399 100%); }
    .lp-theme-2 { background: linear-gradient(135deg, #7c2d12 0%, #ea580c 55%, #fbbf24 100%); }
    .lp-theme-3 { background: linear-gradient(135deg, #4c1d95 0%, #7c3aed 55%, #ec4899 100%); }
    .lp-theme-4 { background: linear-gradient(135deg, #881337 0%, #e11d48 55%, #fb7185 100%); }
    .lp-theme-5 { background: linear-gradient(135deg, #134e4a 0%, #0d9488 55%, #38bdf8 100%); }
    .lp-theme-line3 { background: linear-gradient(135deg, #1e1b4b 0%, #4338ca 45%, #0284c7 80%, #10b981 100%); border: 2px solid #fde047; }
    .lp-card-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; border-bottom: 1px solid rgba(255, 255, 255, 0.25); padding-bottom: 7px; margin-bottom: 8px; }
    .lp-machine-title { font-size: 0.98rem; font-weight: 900; letter-spacing: 0.2px; line-height: 1.2; }
    .lp-machine-sub { font-size: 0.70rem; opacity: 0.92; font-weight: 600; margin-top: 2px; }
    .lp-status-pill { font-size: 0.66rem; font-weight: 900; padding: 3px 9px; border-radius: 999px; background: rgba(255, 255, 255, 0.94); color: #0f172a; white-space: nowrap; }
    .lp-metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; margin-bottom: 8px; }
    .lp-metric-box { background: rgba(15, 23, 42, 0.28); border: 1px solid rgba(255, 255, 255, 0.22); border-radius: 8px; padding: 6px 6px; text-align: center; }
    .lp-metric-lbl { font-size: 0.60rem; text-transform: uppercase; font-weight: 700; opacity: 0.9; }
    .lp-metric-val { font-size: 0.95rem; font-weight: 900; line-height: 1.15; margin-top: 2px; }
    .lp-prog-track { width: 100%; height: 8px; border-radius: 999px; background: rgba(255, 255, 255, 0.28); overflow: hidden; margin-bottom: 7px; }
    .lp-prog-fill { height: 100%; border-radius: 999px; background: #fde047; }
    .lp-card-foot { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; font-size: 0.70rem; font-weight: 700; opacity: 0.96; }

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
    @media (max-width: 1100px) { .lp-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    @media (max-width: 900px) { .motor-gallery-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    @media (max-width: 768px) {
        .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
        .lp-grid { grid-template-columns: 1fr; }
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
        base_dir / "assets",
        base_dir,
        Path("assets/motors"),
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
            '&bull; Department-Wise Quality Objectives<br/>'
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


@st.cache_data(ttl=180, show_spinner=False)
def cached_fetch_tabs():
    r = requests.get(WEB_APP_URL, params={"key": SECRET_KEY}, timeout=15, verify=False).json()
    return r.get("sheets", []) if r.get("ok") else []


@st.cache_data(ttl=180, show_spinner=False)
def cached_fetch_sheet_rows(tab_name: str, cache_bust: int = 0):
    r = requests.get(WEB_APP_URL, params={"key": SECRET_KEY, "sheet": tab_name}, timeout=25, verify=False).json()
    if not r.get("ok"):
        err = str(r.get("error", ""))
        if "not found" in err.lower():
            return []
        raise RuntimeError(err or f"Failed to sync {tab_name}")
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
    proc_map = {}
    if process_df is None or process_df.empty:
        return proc_map
    col_part = _find_col(process_df, ["part_number", "part_no"]) or "Part Number"
    col_seq = _find_col(process_df, ["sequence_no", "seq_no"]) or "Sequence NO"
    col_name = _find_col(process_df, ["process_name", "process"]) or "Process Name"
    col_time = _find_col(process_df, ["cycle_time_sec", "cycle_time"]) or "Cycle Time Sec"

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
    if "Assembly Line 3" not in opts:
        opts.append("Assembly Line 3")
    if not opts:
        opts = ["KMTC-01 - Standard Machine", "Assembly Line 3"]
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


# ================= LIVE PRODUCTION (INDIVIDUAL COLORFUL MACHINE BOXES + SELECTOR + ASSEMBLY LINE 3) =================
def _build_live_machine_cards(df_plan: pd.DataFrame, df_act: pd.DataFrame) -> list:
    cards = {}

    def _ensure_card(machine_label: str, line_type: str = "Machine"):
        lbl = normalize_text_display(machine_label) or "Assembly Line 3"
        k = normalize_text_key(lbl)
        if k not in cards:
            cards[k] = {
                "key": k,
                "machine": lbl,
                "line_type": line_type,
                "plan_qty": 0.0,
                "actual_qty": 0.0,
                "rej_qty": 0.0,
                "wo_nos": [],
                "parts": [],
                "employees": [],
                "processes": [],
                "plan_ids": set(),
            }
        return cards[k]

    # Always ensure Assembly Line 3 exists as a selectable box
    _ensure_card("Assembly Line 3", "Assembly Line")

    # Seed from LIST OF MACHINERIES
    df_mach = load_local_df("LIST OF MACHINERIES", auto_pull_if_missing=False)
    if not df_mach.empty:
        cd_c = _find_col(df_mach, ["machine_code", "code", "machine_id", "sl_no"])
        nm_c = _find_col(df_mach, ["machine_name", "machinery_name", "name", "description"])
        for _, r in df_mach.iterrows():
            cd = normalize_text_display(r.get(cd_c, "")) if cd_c else ""
            nm = normalize_text_display(r.get(nm_c, "")) if nm_c else ""
            lbl = f"{cd} - {nm}" if (cd and nm and not nm.lower().startswith(cd.lower())) else (nm or cd)
            if lbl:
                _ensure_card(lbl, "Machine")

    plan_to_machine = {}
    if not df_plan.empty:
        pid_c = _find_col(df_plan, ["plan_id"])
        wo_c = _find_col(df_plan, ["work_order_no", "wo_id"])
        mc_c = _find_col(df_plan, ["machine_name", "machine", "line_name", "assembly_line"])
        pq_c = _find_col(df_plan, ["plan_qty", "target_qty"])
        pn_c = _find_col(df_plan, ["part_number", "part_name"])
        em_c = _find_col(df_plan, ["planned_employee", "employee", "operator"])
        pf_c = _find_col(df_plan, ["process_name_from", "process_name", "process"])
        for _, r in df_plan.iterrows():
            m_val = normalize_text_display(r.get(mc_c, "")) if mc_c else ""
            if not m_val:
                m_val = "Assembly Line 3"
            c = _ensure_card(m_val, "Assembly Line" if "line" in m_val.lower() else "Machine")
            c["plan_qty"] += _safe_float(r.get(pq_c, 0.0), 0.0) if pq_c else 0.0
            pid = normalize_text_display(r.get(pid_c, "")) if pid_c else ""
            if pid:
                c["plan_ids"].add(normalize_text_key(pid))
                plan_to_machine[normalize_text_key(pid)] = c["key"]
            wo = normalize_text_display(r.get(wo_c, "")) if wo_c else ""
            if wo and wo not in c["wo_nos"]:
                c["wo_nos"].append(wo)
            pt = normalize_text_display(r.get(pn_c, "")) if pn_c else ""
            if pt and pt not in c["parts"]:
                c["parts"].append(pt)
            emp = normalize_text_display(r.get(em_c, "")) if em_c else ""
            if emp and emp not in c["employees"]:
                c["employees"].append(emp)
            pr = normalize_text_display(r.get(pf_c, "")) if pf_c else ""
            if pr and pr not in c["processes"]:
                c["processes"].append(pr)

    if not df_act.empty:
        pid_c = _find_col(df_act, ["plan_id"])
        wo_c = _find_col(df_act, ["work_order_no", "wo_id"])
        mc_c = _find_col(df_act, ["machine_name", "machine", "line_name"])
        aq_c = _find_col(df_act, ["actual_qty", "qty"])
        rq_c = _find_col(df_act, ["rejection_qty", "rej_qty"])
        em_c = _find_col(df_act, ["logged_by", "operator", "employee"])
        for _, r in df_act.iterrows():
            m_val = normalize_text_display(r.get(mc_c, "")) if mc_c else ""
            pid_k = normalize_text_key(r.get(pid_c, "")) if pid_c else ""
            target_key = normalize_text_key(m_val) if m_val else plan_to_machine.get(pid_k, "assembly line 3")
            c = cards.get(target_key) or _ensure_card(m_val or "Assembly Line 3", "Assembly Line")
            c["actual_qty"] += _safe_float(r.get(aq_c, 0.0), 0.0) if aq_c else 0.0
            c["rej_qty"] += _safe_float(r.get(rq_c, 0.0), 0.0) if rq_c else 0.0
            wo = normalize_text_display(r.get(wo_c, "")) if wo_c else ""
            if wo and wo not in c["wo_nos"]:
                c["wo_nos"].append(wo)
            emp = normalize_text_display(r.get(em_c, "")) if em_c else ""
            if emp and emp not in c["employees"]:
                c["employees"].append(emp)

    out = []
    for idx, c in enumerate(cards.values()):
        p_q = c["plan_qty"]
        a_q = c["actual_qty"]
        r_q = c["rej_qty"]
        bal_q = max(0.0, p_q - a_q)
        ach_pct = round((a_q / p_q) * 100.0, 1) if p_q > 0 else (100.0 if a_q > 0 else 0.0)
        if p_q > 0 and a_q >= p_q:
            status_lbl = "TARGET MET"
        elif a_q > 0:
            status_lbl = "RUNNING LIVE"
        elif p_q > 0:
            status_lbl = "PLANNED"
        else:
            status_lbl = "STANDBY"
        is_line3 = "assembly line 3" in c["key"] or "line 3" in c["key"]
        theme_cls = "lp-theme-line3" if is_line3 else f"lp-theme-{idx % 6}"
        out.append({
            **c,
            "balance_qty": bal_q,
            "ach_pct": ach_pct,
            "status_lbl": status_lbl,
            "theme_cls": theme_cls,
            "is_line3": is_line3,
        })

    # Put Assembly Line 3 first, then active/planned machines, then standby
    out.sort(key=lambda x: (0 if x["is_line3"] else 1, -(x["plan_qty"] + x["actual_qty"]), x["machine"].lower()))
    return out


def render_live_production_page(lookups: dict):
    df_plan = load_local_df("Production_Plan", auto_pull_if_missing=True)
    df_act = load_local_df("Production_Actual", auto_pull_if_missing=True)
    all_cards = _build_live_machine_cards(df_plan, df_act)

    machine_names = [c["machine"] for c in all_cards]
    line3_name = next((m for m in machine_names if "assembly line 3" in m.lower() or "line 3" in m.lower()), "Assembly Line 3")

    st.session_state.setdefault("lp_selected_machines", list(machine_names))
    # Keep selection synced with available machines while preserving user's explicit picks
    valid_prev = [m for m in st.session_state["lp_selected_machines"] if m in machine_names]
    if not valid_prev and "lp_cleared_explicitly" not in st.session_state:
        valid_prev = list(machine_names)
    st.session_state["lp_selected_machines"] = valid_prev

    st.markdown('<div class="lp-selector-bar">', unsafe_allow_html=True)
    st.markdown(
        '<div style="font-size:0.92rem;font-weight:900;color:#0f172a;margin-bottom:6px;">'
        'Live Production Machine Box Selector &bull; Choose Only Machines to Display (Assembly Line 3 Included)'
        '</div>',
        unsafe_allow_html=True,
    )
    b1, b2, b3, b4 = st.columns([1.6, 1.8, 1.6, 5.0])
    if b1.button("Select All", key="lp_btn_all", use_container_width=True):
        st.session_state.pop("lp_cleared_explicitly", None)
        st.session_state["lp_selected_machines"] = list(machine_names)
        st.session_state["lp_ms_widget"] = list(machine_names)
        st.rerun()
    if b2.button("Assembly Line 3 Only", key="lp_btn_line3", type="primary", use_container_width=True):
        st.session_state.pop("lp_cleared_explicitly", None)
        st.session_state["lp_selected_machines"] = [line3_name]
        st.session_state["lp_ms_widget"] = [line3_name]
        st.rerun()
    if b3.button("Clear Boxes", key="lp_btn_clear", use_container_width=True):
        st.session_state["lp_cleared_explicitly"] = True
        st.session_state["lp_selected_machines"] = []
        st.session_state["lp_ms_widget"] = []
        st.rerun()

    status_filter = b4.selectbox(
        "Status Filter",
        ["All Status", "RUNNING LIVE", "TARGET MET", "PLANNED", "STANDBY"],
        key="lp_status_filter",
    )

    if "lp_ms_widget" not in st.session_state:
        st.session_state["lp_ms_widget"] = list(st.session_state["lp_selected_machines"])
    else:
        st.session_state["lp_ms_widget"] = [m for m in st.session_state["lp_ms_widget"] if m in machine_names]

    picked_machines = st.multiselect(
        "Select Machines / Lines to Display as Individual Colorful Boxes",
        options=machine_names,
        key="lp_ms_widget",
    )
    st.session_state["lp_selected_machines"] = list(picked_machines)
    if picked_machines:
        st.session_state.pop("lp_cleared_explicitly", None)
    st.markdown("</div>", unsafe_allow_html=True)

    shown_cards = [c for c in all_cards if c["machine"] in set(picked_machines)]
    if status_filter != "All Status":
        shown_cards = [c for c in shown_cards if c["status_lbl"] == status_filter]

    tot_plan = sum(c["plan_qty"] for c in shown_cards)
    tot_act = sum(c["actual_qty"] for c in shown_cards)
    tot_bal = sum(c["balance_qty"] for c in shown_cards)
    tot_rej = sum(c["rej_qty"] for c in shown_cards)
    tot_ach = round((tot_act / tot_plan) * 100.0, 1) if tot_plan > 0 else 0.0

    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Selected Machines</div><div class="kpi-val">{len(shown_cards)} / {len(all_cards)}</div><div class="kpi-detail">Assembly Line 3 Ready</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Total Plan Qty</div><div class="kpi-val">{tot_plan:g}</div><div class="kpi-detail">Production_Plan</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Total Actual Qty</div><div class="kpi-val">{tot_act:g}</div><div class="kpi-detail">Achievement: {tot_ach}%</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Balance / Rejection</div><div class="kpi-val">{tot_bal:g} / {tot_rej:g}</div><div class="kpi-detail">Pending / Scrap Qty</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if not shown_cards:
        st.info("No machine boxes selected. Select one or more machines above (or click **Assembly Line 3 Only** / **Select All**).")
        return

    cards_html = []
    for c in shown_cards:
        pct_bar = min(100.0, max(0.0, c["ach_pct"]))
        wo_txt = ", ".join(c["wo_nos"][:2]) if c["wo_nos"] else "No Active WO"
        part_txt = ", ".join(c["parts"][:2]) if c["parts"] else "General / Ready"
        emp_txt = ", ".join(c["employees"][:2]) if c["employees"] else "Unassigned"
        line_badge = "ASSEMBLY LINE 3" if c["is_line3"] else c["line_type"].upper()
        cards_html.append(
            f'<div class="lp-card {c["theme_cls"]}">'
            f'<div class="lp-card-top">'
            f'<div><div class="lp-machine-title">{escape(c["machine"])}</div>'
            f'<div class="lp-machine-sub">{escape(line_badge)} &bull; WO: {escape(wo_txt)}</div></div>'
            f'<span class="lp-status-pill">{escape(c["status_lbl"])}</span>'
            f'</div>'
            f'<div class="lp-metrics">'
            f'<div class="lp-metric-box"><div class="lp-metric-lbl">Plan</div><div class="lp-metric-val">{c["plan_qty"]:g}</div></div>'
            f'<div class="lp-metric-box"><div class="lp-metric-lbl">Actual</div><div class="lp-metric-val">{c["actual_qty"]:g}</div></div>'
            f'<div class="lp-metric-box"><div class="lp-metric-lbl">Balance</div><div class="lp-metric-val">{c["balance_qty"]:g}</div></div>'
            f'<div class="lp-metric-box"><div class="lp-metric-lbl">Reject</div><div class="lp-metric-val">{c["rej_qty"]:g}</div></div>'
            f'</div>'
            f'<div class="lp-prog-track"><div class="lp-prog-fill" style="width:{pct_bar}%;"></div></div>'
            f'<div class="lp-card-foot">'
            f'<span>Part: {escape(part_txt)}</span>'
            f'<span>{c["ach_pct"]}% &bull; {escape(emp_txt)}</span>'
            f'</div>'
            f'</div>'
        )
    st.markdown(f'<div class="lp-grid">{"".join(cards_html)}</div>', unsafe_allow_html=True)

    df_summary = pd.DataFrame([
        {
            "Sl.No": i,
            "Machine / Line": c["machine"],
            "Status": c["status_lbl"],
            "Plan Qty": c["plan_qty"],
            "Actual Qty": c["actual_qty"],
            "Balance Qty": c["balance_qty"],
            "Rejection Qty": c["rej_qty"],
            "Achievement %": f"{c['ach_pct']}%",
            "Work Orders": ", ".join(c["wo_nos"]) if c["wo_nos"] else "-",
            "Operator(s)": ", ".join(c["employees"]) if c["employees"] else "-",
        }
        for i, c in enumerate(shown_cards, 1)
    ])
    st.markdown('<div class="screen-heading">Selected Machines Live Summary</div>', unsafe_allow_html=True)
    if has_action("export"):
        _download_table_button("Export Selected Machines", df_summary, "Live_Production", "Live_Production_Selected", "dl_lp_sel_xlsx")
    st.dataframe(style_erp_dataframe(df_summary), use_container_width=True, hide_index=True, height=280)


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
                    "Process Items (BOM)": info["process_items"] or "All BOM Items",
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
            c1, c2 = st.columns(2)
            wo_date_val = c2.date_input("WO_Date", value=date.today(), key="wo_add_date")
            c1.text_input("WO_ID (Auto)", value=auto_wo_id, disabled=True, key="wo_add_id")
            c3, c4 = st.columns(2)
            wo_type_val = c3.selectbox("WO_Type", ["Inventory WO Order", "SO WO Order", "Labour Work Order"], key="wo_add_type")
            motor_val = c4.selectbox("Motor_Part_Number", motor_opts if motor_opts else ["No Motor_Master items found"], key="wo_add_motor")

            bom_items = get_bom_items_for_part(motor_val)
            bom_choices = [f"{b['item_code']} - {b['item_name']} (BOM: {b['bom_qty']:g} {b['uom']})" for b in bom_items]
            if not bom_choices:
                bom_choices = [f"{p} (Process Master)" for p in _get_process_list_options()]
            select_all_bom = st.checkbox("Select All BOM / Process Items for this Part Number", value=True, key="wo_add_sel_all_bom")
            selected_process_items = st.multiselect(
                "Process / BOM Items to Include in Work Order (Select any or all)",
                bom_choices,
                default=bom_choices if select_all_bom else [],
                key="wo_add_proc_items",
            )

            with st.form("wo_master_add_form"):
                c5, c6 = st.columns(2)
                target_qty_val = c5.number_input("Target_Qty", min_value=1.0, step=1.0, value=10.0)
                due_date_val = c6.date_input("Due_Date", value=date.today())
                st.text_input("Status (Auto - Locked)", value="Pending", disabled=True)
                submitted = st.form_submit_button("Save Entry", type="primary")
            if submitted:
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
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    st.success(f"Work Order {final_wo_id} saved with {len(selected_process_items)} process item(s).")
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
                ed_motor = st.selectbox("Motor_Part_Number", motor_opts if motor_opts else [info["motor_part_number_raw"]], index=def_m_idx if motor_opts else 0, key="wo_ed_motor")
                bom_items = get_bom_items_for_part(ed_motor)
                bom_choices = [f"{b['item_code']} - {b['item_name']} (BOM: {b['bom_qty']:g} {b['uom']})" for b in bom_items] or [f"{p} (Process Master)" for p in _get_process_list_options()]
                existing_proc = [x.strip() for x in str(info.get("process_items", "")).split(" | ") if x.strip()]
                valid_defaults = [x for x in existing_proc if x in bom_choices] or bom_choices
                ed_proc_items = st.multiselect("Process / BOM Items", bom_choices, default=valid_defaults, key="wo_ed_proc_items")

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

    tab_labels = ["List / View"] + (["Add Record"] if has_action("add") else [])
    t_objs = st.tabs(tab_labels)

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
                st.dataframe(style_erp_dataframe(pd.DataFrame(bom_rows)), use_container_width=True, hide_index=True, height=220)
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
                        st.success(f"Issued {issued_qty:g} of {item_code_val} against {sel_wo}.")
                        st.rerun()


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
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    if has_action("add") and headers:
        with tabs[1]:
            if not wo_map:
                st.warning("Create a Work Order in Master Planning → Work Order Master first.")
            else:
                sel_wo = st.selectbox("Work_Order_No", list(wo_map.keys()), key="pp_wo_sel")
                wo_info = wo_map[sel_wo]
                if wo_info.get("process_items"):
                    st.info(f"WO Process Items: **{wo_info['process_items']}**")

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

                proc_opts = _get_process_list_options()
                machine_opts = _get_machine_code_name_options()
                emp_opts = _get_employee_code_name_options()

                with st.form("pp_add_form"):
                    c1, c2 = st.columns(2)
                    plan_id = c1.text_input("Plan_ID", value=f"PP-{int(time.time()) % 1000:03d}/{_get_fy_suffix()}")
                    plan_date = c2.date_input("Date", value=date.today())
                    c3, c4 = st.columns(2)
                    part_no = c3.text_input("Part_Number", value=wo_info["part_number"], disabled=True)
                    part_name = c4.text_input("Part_Name", value=wo_info["part_name"], disabled=True)
                    c5, c6 = st.columns(2)
                    proc_from = c5.selectbox("Process_Name_From (Process Master)", proc_opts, index=0)
                    def_to = proc_opts.index("Store Inward") if "Store Inward" in proc_opts else min(1, len(proc_opts) - 1)
                    proc_to = c6.selectbox("Process_Name_To (Process Master)", proc_opts, index=def_to)
                    c7, c8 = st.columns(2)
                    def_m_idx = machine_opts.index("Assembly Line 3") if "Assembly Line 3" in machine_opts else 0
                    machine = c7.selectbox("Machine_Name (Code - Machine Name)", machine_opts, index=def_m_idx)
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
                sel_wo = st.selectbox("Select Work Order", list(wo_map.keys()), key="pa_wo_sel")
                wo_info = wo_map[sel_wo]
                issue_ok, missing_issues = check_wo_material_issue_complete(sel_wo, wo_info["part_number"], wo_info["target_qty"])
                if not issue_ok:
                    st.error("Production Entry Blocked: Issue all BOM items in Store → WO Material Issue first. Pending: " + "; ".join(missing_issues))
                else:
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
                        logged_by = st.selectbox("Logged_By (Code - Employee Name)", _get_employee_code_name_options())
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
        '<path d="M825,220 C875,155 965,165 1035,220 C965,275 875,285 825,220 Z" fill="#1e3a8a" stroke="#0f172a" stroke-width="2.5"/>',
        '<text x="930" y="212" fill="#ffffff" font-size="12" font-weight="bold" text-anchor="middle">PROBLEM / EFFECT</text>',
        f'<text x="930" y="234" fill="#fde047" font-size="12" font-weight="bold" text-anchor="middle">{escape(effect_title[:24])}</text>',
    ]
    for name, x1, y1, x2, y2 in cats:
        hi = (name == highlighted_cat)
        stroke = "#dc2626" if hi else "#1d4ed8"
        box_fill = "#fee2e2" if hi else "#eff6ff"
        txt_col = "#991b1b" if hi else "#0f172a"
        svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="3.5"/>')
        box_y = y1 - 32 if y1 < 220 else y1 + 8
        svg.append(f'<rect x="{x1 - 68}" y="{box_y}" width="136" height="28" rx="6" fill="{box_fill}" stroke="{stroke}" stroke-width="2"/>')
        svg.append(f'<text x="{x1}" y="{box_y + 18}" fill="{txt_col}" font-size="12" font-weight="bold" text-anchor="middle">{escape(name)}</text>')
        items = ribs.get(name, [])[:3]
        for idx, it in enumerate(items):
            ty = (y1 + 26 + idx * 24) if y1 < 220 else (y1 - 22 - idx * 24)
            svg.append(f'<text x="{x1 - 54}" y="{ty}" fill="#0f172a" font-size="10.5" font-weight="bold">&bull; {escape(str(it)[:28])}</text>')
    svg.append("</svg>")
    return "".join(svg)


def render_qc_tools_workspace(df_nc: pd.DataFrame, lookups: dict):
    st.markdown('<div class="qc-panel"><div style="font-size:0.96rem;font-weight:900;color:#0f172a;">Quality Control 7 Tools Workspace (Fishbone / Ishikawa &bull; Pareto &bull; 5-Why &bull; Control Chart)</div>', unsafe_allow_html=True)
    if df_nc.empty:
        st.info("No NC records available for QC analysis.")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    nc_col = _find_col(df_nc, ["nc_no", "nc_id", "complaint_no"])
    cust_col = _find_col(df_nc, ["customer_name", "customer"])
    part_col = _find_col(df_nc, ["part_number", "motor_part_number", "item_code"])
    def_col = _find_col(df_nc, ["defect_type", "defect", "nature_of_complaint", "category", "remarks"])
    qty_col = _find_col(df_nc, ["qty", "nc_qty", "rejected_qty"])

    labels = [f"{r.get(nc_col, f'NC-{i+1}')} | {r.get(cust_col, '-')} | {r.get(part_col, '-')}" for i, (_, r) in enumerate(df_nc.iterrows())]
    sel_idx = st.selectbox("Select NC / Complaint Record for Analysis", range(len(labels)), format_func=lambda i: labels[i], key="qc_nc_pick")
    rec = df_nc.iloc[sel_idx]
    effect_def = normalize_text_display(rec.get(def_col, "Customer Complaint / NC")) if def_col else "Customer Complaint / NC"

    tool = st.radio(
        "Select QC Tool",
        ["Fishbone (Ishikawa 6M)", "Pareto (80/20)", "5-Why Root Cause", "Check Sheet", "Histogram", "Scatter Plot", "Control Chart (X-bar)"],
        horizontal=True,
        key="qc_tool_radio",
    )

    if tool == "Fishbone (Ishikawa 6M)":
        st.session_state.setdefault("qc_fb_ribs", {
            "Man": ["Operator training gap", "Shift handover miss"],
            "Machine": ["Fixture wear / runout", "Calibration drift"],
            "Material": ["Incoming batch variation", "Storage handling"],
            "Method": ["SOP step skipped", "Torque spec unclear"],
            "Measurement": ["Gauge zero error", "Sampling miss"],
            "Environment": ["Dust / humidity", "Poor lighting"],
        })
        ribs = st.session_state["qc_fb_ribs"]
        c_cat, c_cause = st.columns([2, 4])
        cat_pick = c_cat.selectbox("6M Category", ["Man", "Machine", "Material", "Method", "Measurement", "Environment"], key="qc_fb_cat")
        new_cause = c_cause.text_input("Add Cause to Rib", placeholder="e.g., Winding insulation nick during insertion", key="qc_fb_cause_in")
        if st.button("Add Cause & Highlight Rib", key="qc_fb_add_btn"):
            if new_cause.strip():
                ribs.setdefault(cat_pick, []).insert(0, new_cause.strip())
                st.session_state["qc_fb_ribs"] = ribs
                st.rerun()
        svg_html = _build_fishbone_svg(effect_def, ribs, cat_pick)
        st.markdown(f'<div class="fishbone-wrap">{svg_html}</div>', unsafe_allow_html=True)
        root_cause = st.text_input("Confirmed Root Cause (for CAPA)", value=ribs.get(cat_pick, [""])[0] if ribs.get(cat_pick) else "", key="qc_fb_root")
        if st.button("Save Fishbone Root Cause to CAPA_Log", type="primary", key="qc_fb_save_capa"):
            res = push_row_to_google("CAPA_Log", "add", {
                "NC_Ref": str(rec.get(nc_col, "")),
                "Effect": effect_def,
                "Category_6M": cat_pick,
                "Root_Cause": root_cause.strip(),
                "Tool": "Fishbone (6M)",
                "Date": date.today().strftime("%d/%m/%Y"),
                "Status": "Open",
            })
            if res.get("ok"):
                pull_sheet_to_store("CAPA_Log", force_refresh=True)
                st.success("Saved to CAPA_Log.")
    elif tool == "Pareto (80/20)":
        grp_c = def_col or cust_col or df_nc.columns[1]
        counts = df_nc[grp_c].fillna("Unspecified").astype(str).str.strip().replace("", "Unspecified").value_counts()
        df_p = pd.DataFrame({"Category": counts.index, "Count": counts.values})
        df_p["Cumulative %"] = (df_p["Count"].cumsum() / max(1, df_p["Count"].sum()) * 100).round(1)
        st.bar_chart(df_p.set_index("Category")["Count"], height=260)
        st.dataframe(df_p, use_container_width=True, hide_index=True)
    elif tool == "5-Why Root Cause":
        whys = [st.text_input(f"Why {i}", key=f"qc_w_{i}") for i in range(1, 6)]
        if st.button("Generate 5-Why Summary", type="primary", key="qc_w_btn"):
            final_w = next((w for w in reversed(whys) if w.strip()), effect_def)
            st.markdown(f'<div class="qc-result-box">Root Cause (5-Why): {escape(final_w)}</div>', unsafe_allow_html=True)
    elif tool == "Check Sheet":
        cats = ["Man", "Machine", "Material", "Method", "Measurement", "Environment"]
        df_cs = pd.DataFrame({"6M Factor": cats, "Defect Count": [int((df_nc.get(def_col, pd.Series()).astype(str).str.lower().str.contains(c.lower())).sum()) if def_col else 0 for c in cats]})
        st.dataframe(df_cs, use_container_width=True, hide_index=True)
    elif tool == "Histogram":
        vals = pd.to_numeric(df_nc[qty_col], errors="coerce").dropna() if qty_col else pd.Series(dtype=float)
        if vals.empty:
            st.info("No numeric quantity column found in NC Register.")
        else:
            st.bar_chart(vals.value_counts().sort_index(), height=260)
    elif tool == "Scatter Plot":
        nums = df_nc.select_dtypes(include=["number"])
        if nums.shape[1] >= 2:
            st.scatter_chart(nums.iloc[:, :2], height=260)
        else:
            st.info("Need at least 2 numeric columns for Scatter Plot.")
    elif tool == "Control Chart (X-bar)":
        series = pd.to_numeric(df_nc[qty_col], errors="coerce").fillna(1) if qty_col else pd.Series([1] * len(df_nc))
        mean_v = float(series.mean())
        df_cc = pd.DataFrame({"NC": series.values, "UCL": mean_v * 1.25, "Mean": mean_v, "LCL": max(0.0, mean_v * 0.75)})
        st.line_chart(df_cc, height=260)
    st.markdown("</div>", unsafe_allow_html=True)


def render_add_edit_tabs(tab_name, df, lookups):
    headers = st.session_state.get(f"headers_{tab_name}") or pull_sheet_to_store(tab_name)[1]
    labels = ["List / View"] + (["Add Record"] if has_action("add") and headers else []) + (["Edit Record"] if has_action("edit") and headers and not df.empty else [])
    tabs = st.tabs(labels)
    if has_action("add") and headers:
        with tabs[1]:
            if tab_name == "Customer NC Register":
                render_qc_tools_workspace(df, lookups)
            with st.form(f"add_{tab_name}"):
                new_row, cols_ui = {}, st.columns(2)
                for hi, hn in enumerate(headers):
                    hl = str(hn).strip()
                    if not hl:
                        continue
                    h_low = hl.lower()
                    if "customer" in h_low and "name" in h_low and lookups.get("customers"):
                        new_row[hl] = cols_ui[hi % 2].selectbox(hl, [""] + lookups["customers"], key=f"add_c_{tab_name}_{hi}")
                    elif "responsible" in h_low or "owner" in h_low:
                        emps = _get_employee_options()
                        new_row[hl] = cols_ui[hi % 2].selectbox(hl, emps, index=emps.index("SATHIS KUMAR .M") if "SATHIS KUMAR .M" in emps else 0, key=f"add_e_{tab_name}_{hi}")
                    else:
                        new_row[hl] = cols_ui[hi % 2].text_input(hl, key=f"add_{tab_name}_{hi}")
                if st.form_submit_button("Save Entry", type="primary"):
                    r = push_row_to_google(tab_name, "add", new_row)
                    if r.get("ok"):
                        pull_sheet_to_store(tab_name, force_refresh=True)
                        if tab_name == "Customer NC Register":
                            try:
                                pull_sheet_to_store("Quality_Objectives_History", force_refresh=True)
                            except Exception:
                                pass
                        st.rerun()
                    else:
                        st.error(r.get("error", "Save failed"))
    if has_action("edit") and headers and not df.empty:
        with tabs[-1]:
            chosen_id = st.selectbox("Select Sl.No", df["id"].tolist(), key=f"edit_id_{tab_name}")
            row_idx = df.index[df["id"] == chosen_id][0]
            upd_row, cols_ui = {}, st.columns(2)
            for hi, hn in enumerate(headers):
                if str(hn).strip():
                    cdb = to_col_name(hn, hi)
                    upd_row[hn] = cols_ui[hi % 2].text_input(hn, value=str(df.loc[row_idx, cdb]) if cdb in df.columns else "", key=f"ed_{tab_name}_{chosen_id}_{hn}")
            if st.button("Update Entry", type="primary", key=f"upd_{tab_name}"):
                r = push_row_to_google(tab_name, "update", upd_row, row_number=int(row_idx) + 2)
                if r.get("ok"):
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    st.rerun()
    return tabs, headers


def render_live_dashboard(lookups):
    df_raw = load_local_df("Live_Tracking", auto_pull_if_missing=True)
    if df_raw.empty:
        df_raw = load_local_df("SO_Master", auto_pull_if_missing=True)
    df = _filter_live_sale_orders_open_partial_pending(df_raw)
    del_col = next((c for c in df.columns if "delivery" in c and "date" in c), None) if not df.empty else None
    df = attach_delivery_category_column(df, del_col, date.today())
    render_colorful_screen_dashboard(df, "__DASHBOARD__", lookups)
    render_color_legend()
    if df.empty:
        st.info("No Open / Partial / Pending Sale Orders found.")
        return

    st.session_state.setdefault("so_detail_idx", None)
    st.session_state.setdefault("so_cat_filter", "ALL")

    c_all, c_cross, c_7, c_up, c_clr = st.columns([1.5, 1.8, 1.8, 1.8, 1.3])
    cnt_cross = int((df["_del_cat_code"] == "CROSSED").sum())
    cnt_7 = int((df["_del_cat_code"] == "WITHIN_7_DAYS").sum())
    cnt_up = int((df["_del_cat_code"] == "UPCOMING").sum())
    if c_all.button(f"All ({len(df)})", key="so_f_all", use_container_width=True):
        st.session_state["so_cat_filter"] = "ALL"
        st.rerun()
    if c_cross.button(f"Date Crossed ({cnt_cross})", key="so_f_cross", use_container_width=True):
        st.session_state["so_cat_filter"] = "CROSSED"
        st.rerun()
    if c_7.button(f"Within 7 Days ({cnt_7})", key="so_f_7", use_container_width=True):
        st.session_state["so_cat_filter"] = "WITHIN_7_DAYS"
        st.rerun()
    if c_up.button(f"Upcoming ({cnt_up})", key="so_f_up", use_container_width=True):
        st.session_state["so_cat_filter"] = "UPCOMING"
        st.rerun()
    if c_clr.button("Hide Details", key="so_f_hide", use_container_width=True):
        st.session_state["so_detail_idx"] = None
        st.rerun()

    cat_f = st.session_state.get("so_cat_filter", "ALL")
    df_view = df if cat_f == "ALL" else df[df["_del_cat_code"] == cat_f].copy()
    df_view = df_view.reset_index(drop=True)

    render_sale_order_detail_drawer(df_view, lookups, "so_detail_idx")

    disp = prepare_display_dataframe(df_view.drop(columns=["_del_cat_code"], errors="ignore"), lookups, "Live_Tracking")
    if not disp.empty and has_action("export"):
        _download_table_button("Export Live Sale Orders", disp, "Live_Sale_Orders", "Live_Sale_Orders", "dl_live_so_xlsx")

    ev = st.dataframe(
        style_erp_dataframe(disp),
        use_container_width=True,
        hide_index=True,
        height=390,
        key="live_so_table",
        on_select="rerun",
        selection_mode="single-row",
    )
    sel_rows = (ev.selection.rows if ev and getattr(ev, "selection", None) else [])
    if sel_rows:
        st.session_state["so_detail_idx"] = int(sel_rows[0])
        st.rerun()

    df_sh_mat = _build_pending_so_shortage_materials_df(df_view, lookups)
    st.markdown(f'<div class="screen-heading">Pending Sale Order — Shortage Materials List ({len(df_sh_mat)} Items)</div>', unsafe_allow_html=True)
    if df_sh_mat.empty:
        st.info("No shortage materials found in the currently displayed Open / Partial / Pending Sale Orders.")
    else:
        if has_action("export"):
            _download_table_button("Export Pending SO Shortage Materials", df_sh_mat, "Pending_SO_Shortage", "Pending_SO_Shortage_Materials", "dl_pend_so_sh_xlsx")
        st.dataframe(style_erp_dataframe(df_sh_mat), use_container_width=True, hide_index=True, height=320)


def render_so_360_tracker(lookups):
    df_so = load_local_df("SO_Master", auto_pull_if_missing=True)
    if df_so.empty:
        df_so = load_local_df("Live_Tracking", auto_pull_if_missing=True)
    del_col = next((c for c in df_so.columns if "delivery" in c and "date" in c), None) if not df_so.empty else None
    df_so = attach_delivery_category_column(df_so, del_col, date.today())
    render_colorful_screen_dashboard(df_so, "__SO_360__", lookups)
    render_color_legend()
    if df_so.empty:
        st.info("No Sale Order records available.")
        return

    st.session_state.setdefault("so360_detail_idx", None)
    q_txt = st.text_input("Search SO Number / Customer / Motor", "", key="so360_search").strip().lower()
    df_v = df_so.copy()
    if q_txt:
        mask = df_v.apply(lambda r: q_txt in " ".join(str(v).lower() for v in r.values), axis=1)
        df_v = df_v[mask]
    df_v = df_v.reset_index(drop=True)

    render_sale_order_detail_drawer(df_v, lookups, "so360_detail_idx")
    disp = prepare_display_dataframe(df_v.drop(columns=["_del_cat_code"], errors="ignore"), lookups, "SO_360")
    if not disp.empty and has_action("export"):
        _download_table_button("Export 360 Orders", disp, "SO_360", "SO_360_Tracker", "dl_so360_xlsx")
    ev = st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=430, key="so360_table", on_select="rerun", selection_mode="single-row")
    sel_rows = (ev.selection.rows if ev and getattr(ev, "selection", None) else [])
    if sel_rows:
        st.session_state["so360_detail_idx"] = int(sel_rows[0])
        st.rerun()


def render_performance_card(lookups):
    df_emp = load_local_df("Employee_Master", auto_pull_if_missing=True)
    df_t = load_local_df("Employee_Tasks", auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_t, "__PERFORMANCE_CARD__", lookups)
    if df_emp.empty:
        st.info("Employee_Master is empty.")
        return
    name_col = next((c for c in df_emp.columns if "employee" in c and "name" in c), df_emp.columns[0])
    emps = sorted({normalize_text_display(v) for v in df_emp[name_col] if normalize_text_display(v)}, key=str.lower)
    sel_emp = st.selectbox("Select Employee", emps, key="perf_emp_sel")
    if df_t.empty:
        st.info("No Employee_Tasks records found.")
        return
    emp_col = next((c for c in df_t.columns if "employee" in c or "assignee" in c or "owner" in c), None)
    sub = df_t[df_t[emp_col].apply(normalize_text_key) == normalize_text_key(sel_emp)] if emp_col else df_t
    disp = prepare_display_dataframe(sub, lookups, "Employee_Tasks")
    st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)


def render_company_details_page():
    prof = get_company_profile()
    st.markdown('<div class="company-hdr-bar">COMPANY DETAILS &amp; ERP PROFILE</div>', unsafe_allow_html=True)
    with st.form("company_details_form"):
        c1, c2 = st.columns(2)
        name = c1.text_input("Company Name", value=prof["name"])
        erp_title = c2.text_input("ERP Title", value=prof["erp_title"])
        c3, c4 = st.columns(2)
        tagline = c3.text_input("Tagline", value=prof["tagline"])
        since_year = c4.number_input("Since Year", min_value=1900, max_value=date.today().year, value=int(prof["since_year"]))
        addr = st.text_area("Billing / Factory Address", value=prof["billing_address"], height=70)
        c5, c6, c7 = st.columns(3)
        phone = c5.text_input("Phone", value=prof["phone_no"])
        email = c6.text_input("Email", value=prof["email"])
        gstin = c7.text_input("GSTIN", value=prof["gstin"])
        logo_file = st.file_uploader("Upload Company Logo (PNG/JPG)", type=["png", "jpg", "jpeg"])
        save_btn = st.form_submit_button("Save Company Profile", type="primary")
    if save_btn:
        updated = dict(prof)
        updated.update({
            "name": name.strip() or DEFAULT_COMPANY_DETAILS["name"],
            "print_name": name.strip() or DEFAULT_COMPANY_DETAILS["name"],
            "erp_title": erp_title.strip() or DEFAULT_COMPANY_DETAILS["erp_title"],
            "tagline": tagline.strip(),
            "since_year": int(since_year),
            "billing_address": addr.strip(),
            "delivery_address": addr.strip(),
            "phone_no": phone.strip(),
            "email": email.strip(),
            "gstin": gstin.strip(),
        })
        if logo_file is not None:
            mime = logo_file.type or "image/png"
            updated["logo_data_uri"] = f"data:{mime};base64," + base64.b64encode(logo_file.getvalue()).decode("ascii")
        st.session_state["company_details"] = updated
        log_audit("COMPANY_PROFILE_UPDATED", updated["name"], sheet="Company_Details")
        st.success("Company profile updated.")
        st.rerun()


def render_employee_permissions_page():
    provision_employees_as_viewers(force=False)
    users_db = st.session_state.get("users_db", {})
    st.markdown('<div class="perm-card"><div style="font-size:1.02rem;font-weight:900;color:#0f172a;">Employee Permissions &amp; Credentials</div></div>', unsafe_allow_html=True)
    rows = []
    for uname, rec in sorted(users_db.items()):
        role = rec.get("role", "Viewer")
        pill = f"pill-{role.lower()}" if role.lower() in ("admin", "manager", "operator", "viewer") else "pill-viewer"
        rows.append(
            f'<tr><td>{escape(rec.get("emp_id", "-"))}</td><td><b>{escape(uname)}</b></td><td>{escape(rec.get("name", "-"))}</td>'
            f'<td><span class="{pill}">{escape(role)}</span></td>'
            f'<td><span class="pw-chip">{escape(rec.get("default_password", "-"))}</span></td>'
            f'<td>{"Active" if rec.get("active", True) else "Disabled"}</td></tr>'
        )
    st.markdown(
        '<div style="overflow-x:auto;"><table class="perm-table"><thead><tr>'
        '<th>Emp ID</th><th>Username</th><th>Name</th><th>Role</th><th>Default Password</th><th>Status</th>'
        f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="screen-heading">Update User Role / Access</div>', unsafe_allow_html=True)
    u_list = sorted(users_db.keys())
    with st.form("perm_update_form"):
        c1, c2, c3 = st.columns(3)
        sel_u = c1.selectbox("Username", u_list)
        sel_role = c2.selectbox("Role", list(ROLE_PRESETS.keys()), index=list(ROLE_PRESETS.keys()).index(users_db[sel_u].get("role", "Viewer")) if users_db[sel_u].get("role") in ROLE_PRESETS else 3)
        is_act = c3.checkbox("Active", value=bool(users_db[sel_u].get("active", True)))
        new_pw = st.text_input("Reset Password (leave blank to keep current)", type="password")
        ok = st.form_submit_button("Apply Permissions", type="primary")
    if ok:
        preset = ROLE_PRESETS[sel_role]
        rec = users_db[sel_u]
        rec["role"] = sel_role
        rec["active"] = is_act
        rec["departments"] = list(preset["departments"])
        rec["pages"] = list(preset["pages"])
        rec["actions"] = list(preset["actions"])
        if new_pw.strip():
            salt = rec.get("salt") or f"salt_{sel_u}"
            rec["salt"] = salt
            rec["default_password"] = new_pw.strip()
            rec["pw_hash"] = _hash_password(new_pw.strip(), salt)
        st.session_state["users_db"] = users_db
        log_audit("PERMISSION_UPDATED", f"{sel_u} -> {sel_role}", sheet="Permissions")
        st.success(f"Updated permissions for {sel_u}.")
        st.rerun()


def render_manage_app_console():
    st.markdown('<div class="screen-heading">Manage App Console &amp; Audit Trail</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    if c1.button("Pull All Core Sheets Now", type="primary", use_container_width=True):
        for s in ["Live_Tracking", "SO_Master", "Work_Order_Master", "WO_Material_Issue", "Production_Plan", "Production_Actual", "LIST OF MACHINERIES", "Employee_Master", "Quality_Objectives_History"]:
            try:
                pull_sheet_to_store(s, force_refresh=True)
            except Exception:
                pass
        st.success("Synced core sheets.")
        st.rerun()
    if c2.button("Re-Provision Employee Viewers", use_container_width=True):
        provision_employees_as_viewers(force=True)
        st.success("Employee viewers re-provisioned.")
        st.rerun()

    logs = st.session_state.get("audit_logs", [])
    if logs:
        st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True, height=340)
    else:
        st.info("No audit logs yet.")


def render_generic_sheet_page(tab_name: str, lookups: dict):
    df = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df, tab_name, lookups)
    render_color_legend()
    tabs, _ = render_add_edit_tabs(tab_name, df, lookups)
    with tabs[0]:
        q_txt = st.text_input("Search Records", "", key=f"search_{tab_name}").strip().lower()
        df_v = df
        if not df.empty and q_txt:
            df_v = df[df.apply(lambda r: q_txt in " ".join(str(v).lower() for v in r.values), axis=1)]
        disp = prepare_display_dataframe(df_v, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button(f"Export {tab_name}", disp, tab_name, tab_name, f"dl_{tab_name}_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=440)


# ================= MAIN SHELL =================
render_login_gate()
provision_employees_as_viewers(force=False)
lookups = build_reference_lookups()
prof = get_company_profile()
auth_user = st.session_state["auth_user"]

qp_dept = str(st.query_params.get("dept", "") or "").strip()
qp_page = str(st.query_params.get("page", "") or "").strip()
if qp_dept in DEPARTMENTS and qp_page in DEPARTMENTS[qp_dept] and can_access_page(qp_dept, qp_page):
    st.session_state["active_dept"] = qp_dept
    st.session_state["active_page"] = qp_page

allowed_depts = [d for d in DEPARTMENTS if any(can_access_page(d, p) for p in DEPARTMENTS[d])]
active_dept = st.session_state.get("active_dept")
if active_dept not in allowed_depts:
    active_dept = "Live Center" if "Live Center" in allowed_depts else (allowed_depts[0] if allowed_depts else "Manage App")
    st.session_state["active_dept"] = active_dept

allowed_pages_in_dept = [p for p in DEPARTMENTS.get(active_dept, []) if can_access_page(active_dept, p)]
active_page = st.session_state.get("active_page")
if active_page not in allowed_pages_in_dept:
    active_page = allowed_pages_in_dept[0] if allowed_pages_in_dept else "__OVERALL_DASHBOARD__"
    st.session_state["active_page"] = active_page

st.markdown(
    f'<div class="erp-banner">'
    f'<div><div class="erp-banner-title">{escape(prof["erp_title"])} &mdash; {escape(prof["name"])}</div>'
    f'<div class="erp-banner-sub">{escape(prof["billing_address"])} &bull; {escape(prof["since_text"])}</div></div>'
    f'<div class="erp-banner-sub">User: <b>{escape(auth_user["name"])}</b> ({escape(auth_user["role"])})</div></div>',
    unsafe_allow_html=True,
)

auth_tok = quote(str(st.session_state.get("_session_auth_token") or st.query_params.get("auth", "") or ""))
menu_html = ['<div class="freedom-menubar">']
for dept_name in allowed_depts:
    d_cls = "dept-trigger active-dept" if dept_name == active_dept else "dept-trigger"
    sub_links = []
    for p_code in DEPARTMENTS[dept_name]:
        if not can_access_page(dept_name, p_code):
            continue
        p_lbl = PAGE_LABELS.get(p_code, p_code.replace("_", " "))
        p_cls = "dept-sublink active-page" if (dept_name == active_dept and p_code == active_page) else "dept-sublink"
        href = f"?auth={auth_tok}&dept={quote(dept_name)}&page={quote(p_code)}" if auth_tok else f"?dept={quote(dept_name)}&page={quote(p_code)}"
        sub_links.append(f'<a class="{p_cls}" href="{href}" target="_self">{escape(p_lbl)}</a>')
    menu_html.append(f'<div class="dept-hover-item"><span class="{d_cls}">{escape(dept_name)}</span><div class="dept-submenu">{"".join(sub_links)}</div></div>')
menu_html.append("</div>")
st.markdown("".join(menu_html), unsafe_allow_html=True)

t_col, r_col, l_col = st.columns([6.6, 1.8, 1.6])
t_col.markdown(f'<div class="erp-screen-title">{escape(active_dept)} &rsaquo; {escape(PAGE_LABELS.get(active_page, active_page.replace("_", " ")))}</div>', unsafe_allow_html=True)
if r_col.button("Sync Sheet", use_container_width=True, key="top_sync_btn"):
    targets = ["Production_Plan", "Production_Actual", "LIST OF MACHINERIES", "Work_Order_Master"] if active_page == "__LIVE_PRODUCTION__" else ([active_page] if not active_page.startswith("__") else ["Live_Tracking", "SO_Master", "Quality_Objectives_History"])
    for t_name in targets:
        try:
            pull_sheet_to_store(t_name, force_refresh=True)
        except Exception:
            pass
    st.rerun()
if l_col.button("Logout", use_container_width=True, key="top_logout_btn"):
    log_audit("LOGOUT", f"Signed out {auth_user['username']}")
    _clear_auth_session(idle_expired=False)
    st.rerun()

# ================= PAGE ROUTING =================
if active_page == "__OVERALL_DASHBOARD__":
    df_live = load_local_df("Live_Tracking", auto_pull_if_missing=True)
    if df_live.empty:
        df_live = load_local_df("SO_Master", auto_pull_if_missing=True)
    render_overall_dashboard_calendar_view(df_live, lookups)
elif active_page == "__DASHBOARD__":
    render_live_dashboard(lookups)
elif active_page == "__SO_360__":
    render_so_360_tracker(lookups)
elif active_page == "__LIVE_PRODUCTION__":
    render_live_production_page(lookups)
elif active_page == "__PERFORMANCE_CARD__":
    render_performance_card(lookups)
elif active_page == "__COMPANY_DETAILS__":
    render_company_details_page()
elif active_page == "__EMPLOYEE_PERMISSIONS__":
    render_employee_permissions_page()
elif active_page == "__MANAGE_APP__":
    render_manage_app_console()
elif active_page == "BOM_Header":
    render_bom_explorer_page(lookups)
elif active_page == "Work_Order_Master":
    render_work_order_master_page(lookups)
elif active_page == "WO_Material_Issue":
    render_wo_material_issue_page(lookups)
elif active_page == "Production_Plan":
    render_production_plan_page(lookups)
elif active_page == "Production_Actual":
    render_production_actual_page(lookups)
else:
    render_generic_sheet_page(active_page, lookups)
