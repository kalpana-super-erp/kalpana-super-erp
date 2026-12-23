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
    "Live Center": ["__OVERALL_DASHBOARD__", "__PRODUCTION_LIVE__", "__DASHBOARD__", "__SO_360__"],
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
            "__PRODUCTION_LIVE__", "__DASHBOARD__", "__SO_360__", "SO_Master", "GRN_Master", "Shortage_Master",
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
    "__PRODUCTION_LIVE__": "Production Live",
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
    "rework_qty": "Rework Qty",
    "accepted_qty": "Accepted Qty",
    "rejection_qty": "Rejection Qty",
    "assembly_line": "Assembly Line",
    "last_update": "Last Update",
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

    .live-box-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 10px; margin: 8px 0 12px 0; }
    .live-line-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin: 8px 0 14px 0; }
    .live-box { border-radius: 10px; padding: 11px 13px; color: #ffffff; box-shadow: 0 5px 14px rgba(15, 23, 42, 0.16); border: 1px solid rgba(255, 255, 255, 0.25); }
    .live-box-ok { background: linear-gradient(135deg, #065f46 0%, #059669 65%, #10b981 100%); }
    .live-box-warn { background: linear-gradient(135deg, #92400e 0%, #d97706 65%, #f59e0b 100%); }
    .live-box-bad { background: linear-gradient(135deg, #991b1b 0%, #dc2626 65%, #f43f5e 100%); }
    .live-box-idle { background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 65%, #0284c7 100%); }
    .live-box-title { font-size: 0.86rem; font-weight: 900; letter-spacing: 0.25px; margin-bottom: 6px; display: flex; justify-content: space-between; align-items: center; gap: 6px; }
    .live-box-pill { background: rgba(15, 23, 42, 0.35); padding: 2px 7px; border-radius: 999px; font-size: 0.65rem; font-weight: 800; white-space: nowrap; }
    .live-box-metrics { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 5px; font-size: 0.72rem; font-weight: 700; }
    .live-box-m { background: rgba(255, 255, 255, 0.16); border-radius: 6px; padding: 4px 7px; }
    .live-box-foot { margin-top: 7px; font-size: 0.67rem; font-weight: 700; opacity: 0.96; border-top: 1px solid rgba(255,255,255,0.25); padding-top: 5px; }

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

    .badge-good { background: #dcfce7; color: #166534; border: 1px solid #86efac; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .badge-blue { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .priority-badge { background: #d62839; color: #fff; padding: 2px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 800; }

    .login-top-bar { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; background: linear-gradient(90deg, #fff7ed 0%, #eff6ff 55%, #fef3c7 100%); border: 1px solid #cbd5e1; border-bottom: 3px solid #d97706; border-radius: 12px; padding: 10px 16px; margin-bottom: 10px; }
    .login-brand-row { display: flex; align-items: center; gap: 12px; }
    .login-logo-box { width: 58px; height: 66px; object-fit: contain; border-radius: 6px; border: 1px solid #94a3b8; background: #ffffff; padding: 2px; }
    .login-company-h1 { font-size: 1.35rem; font-weight: 900; color: #091e3a; letter-spacing: 0.5px; line-height: 1.1; }
    .login-company-sub { font-size: 0.78rem; font-weight: 700; color: #0369a1; }
    .login-since-pill { display: inline-flex; align-items: center; gap: 8px; background: linear-gradient(135deg, #091e3a 0%, #1e3a8a 100%); color: #ffffff; font-weight: 900; font-size: 0.78rem; padding: 6px 14px; border-radius: 999px; border: 1px solid #f59e0b; }
    .login-years-chip { background: #f59e0b; color: #091e3a; font-weight: 900; font-size: 0.74rem; padding: 2px 8px; border-radius: 999px; }
    .login-side-card { background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%); border: 1px solid #cbd5e1; border-left: 4px solid #0284c7; border-radius: 10px; padding: 12px 14px; color: #0f172a; font-size: 0.78rem; line-height: 1.55; }
    .login-form-card { background: #ffffff; border: 1px solid #94a3b8; border-top: 4px solid #1d4ed8; border-radius: 12px; padding: 14px 18px 6px 18px; box-shadow: 0 8px 22px rgba(15, 23, 42, 0.10); }
    .login-bottom-strip { margin-top: 10px; text-align: center; font-size: 0.82rem; font-weight: 800; color: #0f172a; background: #fff7ed; border: 1px solid #fed7aa; border-radius: 8px; padding: 7px 12px; }

    [data-testid="stDataFrame"] td, [data-testid="stDataFrame"] th { white-space: normal !important; word-wrap: break-word !important; overflow-wrap: anywhere !important; line-height: 1.35 !important; }
    @media (max-width: 900px) { .live-line-grid { grid-template-columns: 1fr; } }
    @media (max-width: 768px) {
        .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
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
            '&bull; Strict Process_Master Sequence Flow<br/>'
            '&bull; Live Machine &amp; Line A/B/C Monitor<br/>'
            '&bull; Rework, Rejection &amp; Accepted Qty<br/>'
            '&bull; Role-Based Access &amp; Audit Trail'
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
    st.markdown(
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


def try_parse_date(val: str):
    s = normalize_text_display(val)
    if not s or s == "-":
        return None
    s_clean = s.split(" ")[0].strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%d.%m.%Y", "%Y/%m/%d", "%d-%b-%y", "%d-%b-%Y"):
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
        for i, (col_name, val) in enumerate(row.items()):
            cl, sv = str(col_name).lower(), str(val).strip().upper()
            wrap = "white-space: normal; word-wrap: break-word; overflow-wrap: break-word; vertical-align: middle;"
            if i == 0 or cl in ("id", "sl.no", "record id"):
                styles[i] = f"background-color: #e0f2fe; color: #0369a1; font-weight: 800; text-align: center; {wrap}"
            elif "rejection" in cl or "rej" in cl:
                styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 800; {wrap}"
            elif "rework" in cl:
                styles[i] = f"background-color: #fef3c7; color: #92400e; font-weight: 800; {wrap}"
            elif "accepted" in cl:
                styles[i] = f"background-color: #dcfce7; color: #166534; font-weight: 800; {wrap}"
            elif "status" in cl:
                if any(k in sv for k in ("NOT ACHIEVED", "OPEN", "PENDING", "OVERDUE", "REJECTED")):
                    styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 800; text-align: center; {wrap}"
                elif any(k in sv for k in ("ACHIEVED", "CLOSED", "COMPLETED", "APPROVED", "GOOD")):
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
        vals = [str(r[i]).strip() if i < len(r) else "" for i in range(len(col_names))]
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
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    return csv_bytes, "csv", "text/csv"


def _download_table_button(label: str, df: pd.DataFrame, sheet_name: str, base_filename: str, key: str, use_container_width: bool = False):
    payload, ext, mime = dataframe_to_xlsx_bytes(df, sheet_name)
    st.download_button(label=label, data=payload, file_name=f"{base_filename}_{date.today()}.{ext}", mime=mime, key=key, use_container_width=use_container_width)


def render_color_legend():
    st.markdown(
        '<div class="color-legend"><span class="legend-title">Colour Code Meaning:</span>'
        '<span class="legend-item"><span class="legend-swatch sw-code"></span>Accepted / On-Track</span>'
        '<span class="legend-item"><span class="legend-swatch sw-7days"></span>Rework / Urgent</span>'
        '<span class="legend-item"><span class="legend-swatch sw-crossed"></span>Rejection / Overdue</span>'
        '<span class="legend-item"><span class="legend-swatch sw-id"></span>Sl.No / Serial ID</span></div>',
        unsafe_allow_html=True,
    )


def render_colorful_screen_dashboard(df: pd.DataFrame, page_key: str, lookups: dict):
    display_key = PAGE_LABELS.get(page_key, page_key.replace("_", " "))
    total_rows = len(df)
    open_cnt = closed_cnt = rej_cnt = 0
    if not df.empty:
        status_col = "overall_status" if "overall_status" in df.columns else next((c for c in df.columns if "status" in c), None)
        if status_col:
            st_up = df[status_col].astype(str).str.strip().str.upper()
            open_cnt = int(st_up.isin(["OPEN", "PARTIAL", "PENDING", "NOT ACHIEVED"]).sum())
            closed_cnt = int(st_up.isin(["CLOSE", "CLOSED", "COMPLETED", "ACHIEVED", "GOOD"]).sum())
        rej_col = _find_col(df, ["rejection_qty", "rej_qty"])
        if rej_col:
            rej_cnt = int(round(sum(_safe_float(v, 0.0) for v in df[rej_col].tolist())))
    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Total ({escape(display_key)})</div><div class="kpi-val">{total_rows:,}</div><div class="kpi-detail">Live Sheet</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Open / Active</div><div class="kpi-val">{open_cnt:,}</div><div class="kpi-detail">{time.strftime("%I:%M:%S %p")}</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Rejection Qty</div><div class="kpi-val">{rej_cnt:,}</div><div class="kpi-detail">Quality Alerts</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Closed / Achieved</div><div class="kpi-val">{closed_cnt:,}</div><div class="kpi-detail">Completed</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ================= PROCESS MASTER SEQUENCE & WO / PLAN / ACTUAL =================
def get_part_process_sequence(part_number: str) -> list:
    """Return ordered list of Process_Name defined in Process_Master for the given Part_Number."""
    pn_key = normalize_text_key(part_number)
    df_p = load_local_df("Process_Master", auto_pull_if_missing=True)
    if df_p.empty or not pn_key:
        return []
    pn_c = _find_col(df_p, ["part_number", "part_no", "item_code"])
    seq_c = _find_col(df_p, ["sequence_no", "seq_no", "sequence", "seq"])
    proc_c = _find_col(df_p, ["process_name", "process", "operation_name"])
    if not (pn_c and proc_c):
        return []
    entries = []
    for _, r in df_p.iterrows():
        if normalize_text_key(r.get(pn_c, "")) != pn_key:
            continue
        pname = normalize_text_display(r.get(proc_c, ""))
        if not pname:
            continue
        seq_num = int(_safe_float(r.get(seq_c, 9999), 9999)) if seq_c else 9999
        entries.append((seq_num, pname))
    entries.sort(key=lambda x: (x[0], x[1].lower()))
    ordered = []
    for _, pname in entries:
        if pname not in ordered:
            ordered.append(pname)
    return ordered


def _get_machine_code_name_options() -> list:
    df_m = load_local_df("LIST OF MACHINERIES", auto_pull_if_missing=True)
    opts = []
    if not df_m.empty:
        code_col = _find_col(df_m, ["machine_code", "code", "machine_id", "asset_code", "sl_no"])
        name_col = _find_col(df_m, ["machine_name", "machinery_name", "name", "description"])
        for _, r in df_m.iterrows():
            cd = normalize_text_display(r.get(code_col, "")) if code_col else ""
            nm = normalize_text_display(r.get(name_col, "")) if name_col else ""
            lbl = f"{cd} - {nm}" if (cd and nm and not nm.lower().startswith(cd.lower())) else (nm or cd)
            if lbl and lbl not in opts:
                opts.append(lbl)
    if not opts:
        opts = ["KMTC-01 - CNC TURNING CENTER ST-30"]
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
            lbl = f"{cd} - {nm}" if (cd and nm and not nm.lower().startswith(cd.lower())) else (nm or cd)
            if lbl and lbl not in opts:
                opts.append(lbl)
    if not opts:
        opts = ["1 - Kalpana Devi"]
    return opts


def _extract_part_number(val: str) -> str:
    s = normalize_text_display(val)
    return s.split(" - ", 1)[0].strip() if " - " in s else s


def _get_wo_records_map() -> dict:
    df_wo = load_local_df("Work_Order_Master", auto_pull_if_missing=True)
    res = {}
    if df_wo.empty:
        return res
    wo_c = _find_col(df_wo, ["wo_id", "work_order_no", "wo_no"])
    mp_c = _find_col(df_wo, ["motor_part_number", "part_number"])
    pi_c = _find_col(df_wo, ["process_items", "bom_items"])
    tq_c = _find_col(df_wo, ["target_qty"])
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
            "motor_part_number_raw": mp_raw,
            "part_number": pn,
            "part_name": pname,
            "process_items": normalize_text_display(r.get(pi_c, "")) if pi_c else "",
            "target_qty": _safe_float(r.get(tq_c, 0.0), 0.0) if tq_c else 0.0,
            "status": normalize_text_display(r.get(st_c, "Pending")) or "Pending",
        }
    return res


def get_bom_items_for_part(part_number: str) -> list:
    pn_key = normalize_text_key(_extract_part_number(part_number))
    if not pn_key:
        return []
    for tab in ("BOM_Items", "BOM_Details"):
        df_b = load_local_df(tab, auto_pull_if_missing=False)
        if df_b.empty:
            continue
        p_col = _find_col(df_b, ["parent_item_code", "motor_part_number", "part_number", "bom_id"])
        ic_col = _find_col(df_b, ["item_code", "child_item_code"])
        q_col = _find_col(df_b, ["bom_qty", "req_qty", "qty"])
        if p_col and ic_col:
            out = []
            for _, r in df_b.iterrows():
                if normalize_text_key(r.get(p_col, "")) == pn_key:
                    ic = normalize_text_display(r.get(ic_col, ""))
                    if ic:
                        out.append({"item_code": ic, "bom_qty": max(0.0, _safe_float(r.get(q_col, 1.0), 1.0))})
            if out:
                return out
    return []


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


def check_wo_material_issue_complete(wo_id: str, motor_part_number: str, target_qty: float) -> tuple:
    bom = get_bom_items_for_part(motor_part_number)
    issued_map = get_wo_issued_totals(wo_id)
    if not bom:
        return True, []
    missing = []
    for b in bom:
        req = b["bom_qty"] * max(0.0, float(target_qty))
        iss = issued_map.get(normalize_text_key(b["item_code"]), 0.0)
        if iss + 1e-6 < req:
            missing.append(f"{b['item_code']} (Req: {req:g}, Issued: {iss:g})")
    return (len(missing) == 0), missing


def render_production_plan_page(lookups: dict):
    tab_name = "Production_Plan"
    df_p = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_p, tab_name, lookups)
    render_color_legend()
    wo_map = _get_wo_records_map()

    tabs = st.tabs(["List / View", "Add Record"] if has_action("add") else ["List / View"])
    with tabs[0]:
        disp = prepare_display_dataframe(df_p, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Production Plan", disp, "Production_Plan", "Production_Plan", "dl_pp_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    if has_action("add"):
        with tabs[1]:
            if not wo_map:
                st.warning("Create a Work Order first in Master Planning → Work Order Master.")
                return
            sel_wo = st.selectbox("Work_Order_No", list(wo_map.keys()), key="pp_wo_sel")
            wo_info = wo_map[sel_wo]
            part_no = wo_info["part_number"]
            part_name = wo_info["part_name"]

            seq_processes = get_part_process_sequence(part_no)
            if seq_processes:
                st.success(f"Process Master Sequence for **{part_no}**: " + " → ".join(seq_processes))
                from_opts = seq_processes
            else:
                st.warning(f"No Process_Master rows found for Part Number **{part_no}**. Add rows in Masters → Process_Master.")
                from_opts = []

            c1, c2 = st.columns(2)
            plan_id = c1.text_input("Plan_ID", value=f"PP-{int(time.time()) % 1000:03d}/{_get_fy_suffix()}", key="pp_id")
            plan_date = c2.date_input("Date", value=date.today(), key="pp_date")
            c3, c4 = st.columns(2)
            c3.text_input("Part_Number", value=part_no, disabled=True, key="pp_pn")
            c4.text_input("Part_Name", value=part_name, disabled=True, key="pp_pname")

            c5, c6 = st.columns(2)
            proc_from = c5.selectbox("Process_Name_From (Process Master)", from_opts if from_opts else ["No Master Sequence"], key="pp_from")
            if proc_from in seq_processes:
                from_idx = seq_processes.index(proc_from)
                to_opts = seq_processes[from_idx + 1 :]
            else:
                to_opts = []

            if not to_opts:
                st.error("No next sequential Process_Name_To available after the selected Process_Name_From.")
                proc_to = ""
            else:
                proc_to = c6.selectbox("Process_Name_To (Process Master - Next Sequence)", to_opts, key="pp_to")

            c7, c8, c9 = st.columns(3)
            machine = c7.selectbox("Machine_Name (Code - Machine Name)", _get_machine_code_name_options(), key="pp_mac")
            assembly_line = c8.selectbox("Assembly_Line", ["LINE A", "LINE B", "LINE C", "N/A"], key="pp_line")
            plan_qty = c9.number_input("Plan_Qty", min_value=1.0, max_value=max(1.0, wo_info["target_qty"]), value=min(10.0, max(1.0, wo_info["target_qty"])), key="pp_qty")
            emp = st.selectbox("Planned_Employee (Code - Employee Name)", _get_employee_code_name_options(), key="pp_emp")

            if st.button("Save Entry", type="primary", disabled=(not from_opts or not proc_to), key="pp_save_btn"):
                row_data = {
                    "Plan_ID": plan_id.strip(),
                    "Date": plan_date.strftime("%d/%m/%Y"),
                    "Work_Order_No": sel_wo,
                    "Part_Number": part_no,
                    "Part_Name": part_name,
                    "Process_Name_From": proc_from,
                    "Process_Name_To": proc_to,
                    "Machine_Name": machine,
                    "Assembly_Line": assembly_line,
                    "Planned_Employee": emp,
                    "Plan_Qty": str(plan_qty),
                    "Last_Update": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                }
                res = push_row_to_google(tab_name, "add", row_data)
                if res.get("ok"):
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    st.success(f"Saved Plan {plan_id} ({proc_from} → {proc_to}).")
                    st.rerun()


def render_production_actual_page(lookups: dict):
    tab_name = "Production_Actual"
    df_a = load_local_df(tab_name, auto_pull_if_missing=True)
    df_p = load_local_df("Production_Plan", auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_a, tab_name, lookups)
    render_color_legend()
    wo_map = _get_wo_records_map()

    tabs = st.tabs(["List / View", "Add Record"] if has_action("add") else ["List / View"])
    with tabs[0]:
        disp = prepare_display_dataframe(df_a, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button("Export Production Actual", disp, "Production_Actual", "Production_Actual", "dl_pa_xlsx")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)

    if has_action("add"):
        with tabs[1]:
            if not wo_map:
                st.warning("No Work Orders available.")
                return
            sel_wo = st.selectbox("Work_Order_No", list(wo_map.keys()), key="pa_wo_sel")
            wo_info = wo_map[sel_wo]
            issue_ok, missing_issues = check_wo_material_issue_complete(sel_wo, wo_info["part_number"], wo_info["target_qty"])
            if not issue_ok:
                st.error("Blocked: Complete BOM material issue first: " + "; ".join(missing_issues))
                return

            plan_ids = []
            plan_meta = {}
            if not df_p.empty:
                pid_c = _find_col(df_p, ["plan_id"])
                wo_c = _find_col(df_p, ["work_order_no", "wo_id"])
                mac_c = _find_col(df_p, ["machine_name"])
                line_c = _find_col(df_p, ["assembly_line"])
                pq_c = _find_col(df_p, ["plan_qty"])
                for _, r in df_p.iterrows():
                    if not wo_c or normalize_text_key(r.get(wo_c, "")) == normalize_text_key(sel_wo):
                        pv = normalize_text_display(r.get(pid_c, "")) if pid_c else ""
                        if pv:
                            plan_ids.append(pv)
                            plan_meta[pv] = {
                                "machine": normalize_text_display(r.get(mac_c, "")) if mac_c else "",
                                "line": normalize_text_display(r.get(line_c, "LINE A")) if line_c else "LINE A",
                                "plan_qty": _safe_float(r.get(pq_c, wo_info["target_qty"]), wo_info["target_qty"]),
                            }
            if not plan_ids:
                plan_ids = ["NO-PLAN"]

            sel_plan = st.selectbox("Plan_ID", plan_ids, key="pa_plan_sel")
            pm = plan_meta.get(sel_plan, {"machine": "", "line": "LINE A", "plan_qty": wo_info["target_qty"]})

            with st.form("pa_add_form"):
                c1, c2 = st.columns(2)
                act_id = c1.text_input("Actual_ID", value=f"ACT-{int(time.time()) % 100000:05d}")
                act_date = c2.date_input("Date", value=date.today())
                c3, c4 = st.columns(2)
                c3.text_input("Part_Number", value=wo_info["part_number"], disabled=True)
                c4.text_input("Part_Name", value=wo_info["part_name"], disabled=True)
                c5, c6, c7, c8 = st.columns(4)
                plan_qty = c5.number_input("Plan_Qty", min_value=0.0, value=float(pm["plan_qty"]))
                actual_qty = c6.number_input("Actual_Qty", min_value=0.0, step=1.0, value=1.0)
                rej_qty = c7.number_input("Rejection_Qty", min_value=0.0, step=1.0, value=0.0)
                rework_qty = c8.number_input("Rework_Qty", min_value=0.0, step=1.0, value=0.0)
                c9, c10, c11 = st.columns(3)
                mac_opts = _get_machine_code_name_options()
                def_m = mac_opts.index(pm["machine"]) if pm["machine"] in mac_opts else 0
                machine_sel = c9.selectbox("Machine_Name", mac_opts, index=def_m)
                lines = ["LINE A", "LINE B", "LINE C", "N/A"]
                def_l = lines.index(pm["line"]) if pm["line"] in lines else 0
                line_sel = c10.selectbox("Assembly_Line", lines, index=def_l)
                shift_sel = c11.selectbox("Shift", ["Shift 1", "Shift 2", "Shift 3"])
                logged_by = st.selectbox("Logged_By", _get_employee_code_name_options())
                save_pa = st.form_submit_button("Save Actual Entry", type="primary")

            if save_pa:
                accepted_qty = max(0.0, float(actual_qty) - float(rej_qty) - float(rework_qty))
                now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                row_data = {
                    "Actual_ID": act_id.strip(),
                    "Date": act_date.strftime("%d/%m/%Y"),
                    "Plan_ID": sel_plan,
                    "Work_Order_No": sel_wo,
                    "Part_Number": wo_info["part_number"],
                    "Part_Name": wo_info["part_name"],
                    "Plan_Qty": str(plan_qty),
                    "Actual_Qty": str(actual_qty),
                    "Rejection_Qty": str(rej_qty),
                    "Rework_Qty": str(rework_qty),
                    "Accepted_Qty": str(accepted_qty),
                    "Machine_Name": machine_sel,
                    "Assembly_Line": line_sel,
                    "Shift": shift_sel,
                    "Logged_By": logged_by,
                    "Last_Update": now_str,
                }
                res = push_row_to_google(tab_name, "add", row_data)
                if res.get("ok"):
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    st.success(f"Saved {act_id} — Accepted: {accepted_qty:g}, Rej: {rej_qty:g}, Rework: {rework_qty:g}.")
                    st.rerun()


# ================= PRODUCTION LIVE (MACHINES + LINE A / B / C) =================
def render_production_live_page(lookups: dict):
    today_dt = date.today()
    df_p = load_local_df("Production_Plan", auto_pull_if_missing=True)
    df_a = load_local_df("Production_Actual", auto_pull_if_missing=True)
    machines_master = _get_machine_code_name_options()

    p_date_c = _find_col(df_p, ["date"]) if not df_p.empty else None
    p_plan_c = _find_col(df_p, ["plan_id"]) if not df_p.empty else None
    p_pq_c = _find_col(df_p, ["plan_qty"]) if not df_p.empty else None
    p_mac_c = _find_col(df_p, ["machine_name"]) if not df_p.empty else None
    p_line_c = _find_col(df_p, ["assembly_line"]) if not df_p.empty else None

    a_date_c = _find_col(df_a, ["date"]) if not df_a.empty else None
    a_plan_c = _find_col(df_a, ["plan_id"]) if not df_a.empty else None
    a_aq_c = _find_col(df_a, ["actual_qty", "qty"]) if not df_a.empty else None
    a_rq_c = _find_col(df_a, ["rejection_qty", "rej_qty"]) if not df_a.empty else None
    a_rw_c = _find_col(df_a, ["rework_qty"]) if not df_a.empty else None
    a_ac_c = _find_col(df_a, ["accepted_qty"]) if not df_a.empty else None
    a_mac_c = _find_col(df_a, ["machine_name"]) if not df_a.empty else None
    a_line_c = _find_col(df_a, ["assembly_line"]) if not df_a.empty else None
    a_upd_c = _find_col(df_a, ["last_update", "updated_at", "date_time"]) if not df_a.empty else None

    today_only = st.checkbox("Show Today's Plan/Actual Only", value=False, key="live_prod_today_only")

    plan_by_id = {}
    machine_stats = {m: {"plan": 0.0, "actual": 0.0, "rej": 0.0, "rework": 0.0, "accepted": 0.0, "last_update": "-"} for m in machines_master}
    line_stats = {ln: {"plan": 0.0, "actual": 0.0, "rej": 0.0, "rework": 0.0, "accepted": 0.0, "last_update": "-"} for ln in ("LINE A", "LINE B", "LINE C")}

    if not df_p.empty:
        for _, r in df_p.iterrows():
            rd = try_parse_date(r.get(p_date_c, "")) if p_date_c else None
            if today_only and rd != today_dt:
                continue
            pid = normalize_text_display(r.get(p_plan_c, "")) if p_plan_c else ""
            pq = _safe_float(r.get(p_pq_c, 0.0), 0.0) if p_pq_c else 0.0
            mac = normalize_text_display(r.get(p_mac_c, "")) if p_mac_c else ""
            ln = normalize_text_display(r.get(p_line_c, "")).upper() if p_line_c else ""
            if pid:
                plan_by_id[pid] = {"machine": mac, "line": ln}
            if mac:
                machine_stats.setdefault(mac, {"plan": 0.0, "actual": 0.0, "rej": 0.0, "rework": 0.0, "accepted": 0.0, "last_update": "-"})["plan"] += pq
            if ln in line_stats:
                line_stats[ln]["plan"] += pq

    detail_rows = []
    if not df_a.empty:
        for _, r in df_a.iterrows():
            rd = try_parse_date(r.get(a_date_c, "")) if a_date_c else None
            if today_only and rd != today_dt:
                continue
            pid = normalize_text_display(r.get(a_plan_c, "")) if a_plan_c else ""
            aq = _safe_float(r.get(a_aq_c, 0.0), 0.0) if a_aq_c else 0.0
            rq = _safe_float(r.get(a_rq_c, 0.0), 0.0) if a_rq_c else 0.0
            rw = _safe_float(r.get(a_rw_c, 0.0), 0.0) if a_rw_c else 0.0
            acc_raw = normalize_text_display(r.get(a_ac_c, "")) if a_ac_c else ""
            acc = _safe_float(acc_raw, max(0.0, aq - rq - rw)) if acc_raw else max(0.0, aq - rq - rw)
            mac = (normalize_text_display(r.get(a_mac_c, "")) if a_mac_c else "") or plan_by_id.get(pid, {}).get("machine", "Unassigned Machine")
            ln = ((normalize_text_display(r.get(a_line_c, "")) if a_line_c else "") or plan_by_id.get(pid, {}).get("line", "")).upper()
            upd = (normalize_text_display(r.get(a_upd_c, "")) if a_upd_c else "") or (normalize_text_display(r.get(a_date_c, "")) if a_date_c else "-")

            st_m = machine_stats.setdefault(mac, {"plan": 0.0, "actual": 0.0, "rej": 0.0, "rework": 0.0, "accepted": 0.0, "last_update": "-"})
            st_m["actual"] += aq
            st_m["rej"] += rq
            st_m["rework"] += rw
            st_m["accepted"] += acc
            st_m["last_update"] = upd

            if ln in line_stats:
                line_stats[ln]["actual"] += aq
                line_stats[ln]["rej"] += rq
                line_stats[ln]["rework"] += rw
                line_stats[ln]["accepted"] += acc
                line_stats[ln]["last_update"] = upd

            detail_rows.append({
                "Plan ID": pid or "-",
                "Machine": mac,
                "Assembly Line": ln or "-",
                "Actual Qty": aq,
                "Rejection Qty": rq,
                "Rework Qty": rw,
                "Accepted Qty": acc,
                "Last Update": upd,
            })

    tot_plan = sum(v["plan"] for v in machine_stats.values())
    tot_act = sum(v["actual"] for v in machine_stats.values())
    tot_rej = sum(v["rej"] for v in machine_stats.values())
    tot_rw = sum(v["rework"] for v in machine_stats.values())
    tot_acc = sum(v["accepted"] for v in machine_stats.values())
    last_upd_all = detail_rows[-1]["Last Update"] if detail_rows else datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Today / Scope Plan</div><div class="kpi-val">{tot_plan:g}</div><div class="kpi-detail">Last Update: {escape(last_upd_all)}</div></div>'
        f'<div class="kpi-card kpi-purple"><div class="kpi-label">Production Actual</div><div class="kpi-val">{tot_act:g}</div><div class="kpi-detail">Live Output</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Accepted Qty</div><div class="kpi-val">{tot_acc:g}</div><div class="kpi-detail">Quality Passed</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Rej / Rework</div><div class="kpi-val">{tot_rej:g} / {tot_rw:g}</div><div class="kpi-detail">Rejection &amp; Rework</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="screen-heading">Assembly Line Live (LINE A • LINE B • LINE C)</div>', unsafe_allow_html=True)
    line_cards = []
    for ln in ("LINE A", "LINE B", "LINE C"):
        s = line_stats[ln]
        cls = "live-box-bad" if s["rej"] > 0 else ("live-box-warn" if s["rework"] > 0 else ("live-box-ok" if s["actual"] > 0 else "live-box-idle"))
        line_cards.append(
            f'<div class="live-box {cls}">'
            f'<div class="live-box-title"><span>{ln}</span><span class="live-box-pill">Acc: {s["accepted"]:g}</span></div>'
            f'<div class="live-box-metrics">'
            f'<div class="live-box-m">Plan: {s["plan"]:g}</div>'
            f'<div class="live-box-m">Actual: {s["actual"]:g}</div>'
            f'<div class="live-box-m">Rej: {s["rej"]:g}</div>'
            f'<div class="live-box-m">Rework: {s["rework"]:g}</div>'
            f'</div>'
            f'<div class="live-box-foot">Last Update: {escape(s["last_update"])}</div></div>'
        )
    st.markdown(f'<div class="live-line-grid">{"".join(line_cards)}</div>', unsafe_allow_html=True)

    st.markdown('<div class="screen-heading">Machine-Wise Live Boxes</div>', unsafe_allow_html=True)
    mac_cards = []
    for mac, s in machine_stats.items():
        cls = "live-box-bad" if s["rej"] > 0 else ("live-box-warn" if s["rework"] > 0 else ("live-box-ok" if s["actual"] > 0 else "live-box-idle"))
        mac_cards.append(
            f'<div class="live-box {cls}">'
            f'<div class="live-box-title"><span>{escape(mac)}</span><span class="live-box-pill">Acc: {s["accepted"]:g}</span></div>'
            f'<div class="live-box-metrics">'
            f'<div class="live-box-m">Plan: {s["plan"]:g}</div>'
            f'<div class="live-box-m">Actual: {s["actual"]:g}</div>'
            f'<div class="live-box-m">Rej: {s["rej"]:g}</div>'
            f'<div class="live-box-m">Rework: {s["rework"]:g}</div>'
            f'</div>'
            f'<div class="live-box-foot">Last Update: {escape(s["last_update"])}</div></div>'
        )
    st.markdown(f'<div class="live-box-grid">{"".join(mac_cards)}</div>', unsafe_allow_html=True)

    if detail_rows:
        df_det = pd.DataFrame(detail_rows)
        if has_action("export"):
            _download_table_button("Export Production Live", df_det, "Production_Live", "Production_Live", "dl_prod_live")
        st.dataframe(style_erp_dataframe(df_det), use_container_width=True, hide_index=True, height=340)


def build_reference_lookups():
    lookups = {"customers": [], "customer_code_to_name": {}, "customer_name_to_code": {}}
    df_c = load_local_df("Customer_Master", auto_pull_if_missing=False)
    if not df_c.empty:
        name_col = next((c for c in df_c.columns if "customer" in c and "name" in c), df_c.columns[min(1, len(df_c.columns) - 1)])
        code_cols = [c for c in df_c.columns if c not in ("id", "synced_at", name_col) and any(k in c for k in ("id", "code", "key", "no"))]
        for _, r in df_c.iterrows():
            disp = normalize_text_display(r.get(name_col, ""))
            if not disp:
                continue
            dk = normalize_text_key(disp)
            for cc in code_cols:
                cv = normalize_text_display(r.get(cc, ""))
                if cv:
                    lookups["customer_code_to_name"][normalize_text_key(cv)] = disp
                    lookups["customer_name_to_code"].setdefault(dk, cv)
    return lookups


def render_generic_sheet_page(tab_name: str, lookups: dict):
    if tab_name == "Production_Plan":
        render_production_plan_page(lookups)
        return
    if tab_name == "Production_Actual":
        render_production_actual_page(lookups)
        return
    df = load_local_df(tab_name)
    render_colorful_screen_dashboard(df, tab_name, lookups)
    render_color_legend()
    disp = prepare_display_dataframe(df, lookups, tab_name)
    if not disp.empty and has_action("export"):
        _download_table_button(f"Export {PAGE_LABELS.get(tab_name, tab_name)}", disp, tab_name, tab_name, f"dl_{tab_name}")
    st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=420)


# ================= MAIN APP EXECUTION =================
render_login_gate()

st.session_state.setdefault("tabs", [])
st.session_state.setdefault("masters_initialized", False)
st.session_state.setdefault("active_dept", "Live Center")
st.session_state.setdefault("active_page", "__PRODUCTION_LIVE__")
st.session_state.setdefault("cache_bust", 0)

qp = st.query_params
qp_dept = str(qp.get("dept", "") or "").strip()
qp_page = str(qp.get("page", "") or "").strip()
if qp_dept in DEPARTMENTS and qp_page in DEPARTMENTS[qp_dept] and can_access_page(qp_dept, qp_page):
    st.session_state["active_dept"] = qp_dept
    st.session_state["active_page"] = qp_page

if not st.session_state["masters_initialized"]:
    try:
        st.session_state["tabs"] = cached_fetch_tabs()
    except Exception:
        st.session_state["tabs"] = []
    for t in [
        "Customer_Master", "Items_Master", "Motor_Master", "Employee_Master",
        "LIST OF MACHINERIES", "Process_Master", "BOM_Header", "BOM_Details",
        "Work_Order_Master", "WO_Material_Issue", "Production_Plan", "Production_Actual",
        "Live_Tracking", "SO_Master", "Invoice_Master", "Shortage_Master",
        "Customer NC Register", "Quality_Objectives_History",
    ]:
        try:
            pull_sheet_to_store(t)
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
    st.session_state["active_page"] = "__PRODUCTION_LIVE__" if "__PRODUCTION_LIVE__" in dept_pages else dept_pages[0]
active_page = st.session_state["active_page"]

prof = get_company_profile()
st.markdown(
    f'<div class="erp-banner"><div><div class="erp-banner-title">{escape(prof["erp_title"])}</div>'
    f'<div class="erp-banner-sub">{escape(prof["name"])} &bull; {escape(prof["since_text"])} &bull; 30-Min Auto Logout</div></div>'
    f'<div class="erp-banner-sub"><b>{escape(active_user["name"])}</b> ({escape(active_user["role"])})</div></div>',
    unsafe_allow_html=True,
)

auth_tok = quote(str(st.session_state.get("_session_auth_token") or qp.get("auth", "") or ""))
menu_html = ['<div class="freedom-menubar">']
for dept in allowed_depts:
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
            pull_sheet_to_store(active_page, force_refresh=True)
        st.rerun()
    except Exception as e:
        st.error(str(e))
if tb3.button("Reload All", use_container_width=True, disabled=not has_action("auto_sync")):
    st.cache_data.clear()
    st.session_state["masters_initialized"] = False
    st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
    st.rerun()
if tb4.button("Logout", type="secondary", use_container_width=True):
    log_audit("LOGOUT", "Signed out")
    _clear_auth_session(idle_expired=False)
    st.rerun()

lookups = build_reference_lookups()
df_live = load_local_df("Live_Tracking")

if active_page == "__PRODUCTION_LIVE__":
    render_production_live_page(lookups)
elif active_page == "__OVERALL_DASHBOARD__":
    render_colorful_screen_dashboard(df_live, "__OVERALL_DASHBOARD__", lookups)
    render_color_legend()
    st.dataframe(style_erp_dataframe(prepare_display_dataframe(df_live, lookups, "Live_Tracking")), use_container_width=True, hide_index=True, height=420)
elif active_page == "__DASHBOARD__":
    render_colorful_screen_dashboard(df_live, "__DASHBOARD__", lookups)
    render_color_legend()
    st.dataframe(style_erp_dataframe(prepare_display_dataframe(df_live, lookups, "Live_Tracking")), use_container_width=True, hide_index=True, height=420)
elif active_page == "__SO_360__":
    render_colorful_screen_dashboard(df_live, "__SO_360__", lookups)
    st.dataframe(style_erp_dataframe(prepare_display_dataframe(df_live, lookups, "SO_360")), use_container_width=True, hide_index=True, height=420)
else:
    render_generic_sheet_page(active_page, lookups)
