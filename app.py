import base64
import calendar as py_cal
import hashlib
import hmac
import io
import re
import time
import uuid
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
ENFORCE_DEVICE_LOCK = _get_secret("ENFORCE_DEVICE_LOCK", "true").strip().lower() in {"1", "true", "yes", "on"}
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
            "__DASHBOARD__", "__SO_360__", "SO_Master", "GRN_Master", "Shortage_Master",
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

ALLOWED_EMAILS = {
    "productionkalpana@gmail.com",
    "sales@kalpanamotors.com",
    "accounts@kalpanamotors.com",
    "quality@kalpanamotors.com",
    "kalpanamotors81@gmail.com",
    "kalpanamotor2@gmail.com",
    "purchase@kalpanamotors.com",
    "storekalpanamotors@gmail.com",
}
BUILTIN_ADMIN_USERS = {"admin", "manager", "operator", "viewer"}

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
    cols = [str(c).strip().lower() for c in df.columns]
    for cand in candidates:
        c_low = cand.strip().lower()
        if c_low in cols:
            return df.columns[cols.index(c_low)]
    for cand in candidates:
        c_low = cand.strip().lower()
        for orig, low in zip(df.columns, cols):
            if c_low in low:
                return orig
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


# ================= AUTH, DEVICE LOCK, SIGNED TOKEN & AUDIT =================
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
        ("admin", "System Administrator", "Admin", _get_secret("ADMIN_PASSWORD", "Kalpana@2026"), "kalpana_admin_salt_2026"),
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
                    uk = normalize_text_key(uname)
                    role = str(ucfg.get("role", "Viewer"))
                    preset = ROLE_PRESETS.get(role, ROLE_PRESETS["Viewer"])
                    salt = str(ucfg.get("salt", f"secret_{uk}_salt"))
                    raw_pw = str(ucfg.get("password", ""))
                    pw_hash = str(ucfg.get("pw_hash", "")) or (_hash_password(raw_pw, salt) if raw_pw else "")
                    db[uk] = {
                        "emp_id": str(ucfg.get("emp_id", "")),
                        "emp_name": str(ucfg.get("name", uk.title())),
                        "name": str(ucfg.get("name", uk.title())),
                        "role": role,
                        "active": bool(ucfg.get("active", True)),
                        "default_password": raw_pw or "Secret",
                        "salt": salt,
                        "pw_hash": pw_hash,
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

    id_col = _find_col(df_emp, ["employee_id", "emp_id", "id"])
    name_col = _find_col(df_emp, ["employee_name", "emp_name", "name"])
    email_col = _find_col(df_emp, ["email", "e_mail"])
    user_col = _find_col(df_emp, ["username", "user_name", "login_id"])
    pass_col = _find_col(df_emp, ["password", "passcode"])
    role_col = _find_col(df_emp, ["role"])
    if not name_col:
        return

    existing_keys = set(users_db.keys())
    for _, row in df_emp.iterrows():
        emp_name = normalize_text_display(row.get(name_col, ""))
        if not emp_name:
            continue
        emp_id = normalize_text_display(row.get(id_col, "")) if id_col else ""
        email_val = normalize_text_key(row.get(email_col, "")) if email_col else ""
        sheet_user = normalize_text_key(row.get(user_col, "")) if user_col else ""
        sheet_pass = normalize_text_display(row.get(pass_col, "")) if pass_col else ""
        role_val = normalize_text_display(row.get(role_col, "")) if role_col else ""
        role = role_val if role_val in ROLE_PRESETS else "Viewer"

        uname = sheet_user or email_val or _build_employee_username(emp_name, emp_id, existing_keys)
        existing_keys.add(uname)

        pw = sheet_pass or _build_employee_password(emp_name)
        salt = f"emp_salt_{re.sub(r'[^a-z0-9]', '', uname)[:12]}"
        preset = ROLE_PRESETS[role]

        rec = dict(users_db.get(uname, {}))
        rec.update({
            "emp_id": emp_id or rec.get("emp_id", ""),
            "emp_name": emp_name,
            "name": emp_name,
            "email": email_val,
            "role": role if force or not rec.get("role") else rec.get("role"),
            "active": True if force else rec.get("active", True),
            "default_password": pw,
            "salt": salt,
            "pw_hash": _hash_password(pw, salt),
            "departments": list(preset["departments"]) if force else (rec.get("departments") or list(preset["departments"])),
            "pages": list(preset["pages"]) if force else (rec.get("pages") or list(preset["pages"])),
            "actions": list(preset["actions"]) if force else (rec.get("actions") or list(preset["actions"])),
        })
        users_db[uname] = rec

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
        "username": username,
        "emp_id": rec.get("emp_id", ""),
        "name": rec.get("name", username),
        "role": rec.get("role", "Viewer"),
        "departments": list(rec.get("departments", [])),
        "pages": list(rec.get("pages", [])),
        "actions": list(rec.get("actions", [])),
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


def _get_or_create_device_id() -> str:
    dev = str(st.query_params.get("dev", "") or "").strip()
    if not dev:
        dev = str(st.session_state.get("_device_id", "") or "").strip()
    if not dev:
        dev = "DEV-" + uuid.uuid4().hex[:12].upper()
    st.session_state["_device_id"] = dev
    try:
        if st.query_params.get("dev") != dev:
            st.query_params["dev"] = dev
    except Exception:
        pass
    return dev


def _is_device_approved(login_id: str, dev_id: str) -> tuple:
    u = normalize_text_key(login_id)
    if u in BUILTIN_ADMIN_USERS:
        return True, ""
    if not ENFORCE_DEVICE_LOCK:
        return True, ""
    if u not in ALLOWED_EMAILS:
        return False, "Indha email/account-kku permission illa. Approved company email mattum use pannunga."

    now_ts = float(time.time())
    last_pull = float(st.session_state.get("_allowed_dev_pull_ts", 0.0) or 0.0)
    if now_ts - last_pull > 120:
        try:
            pull_sheet_to_store("Allowed_Devices")
            st.session_state["_allowed_dev_pull_ts"] = now_ts
        except Exception:
            pass

    df_dev = load_local_df("Allowed_Devices", auto_pull_if_missing=False)
    if df_dev.empty:
        return False, f"Device approval pending. Admin-kku Device ID anuppunga: {dev_id}"

    email_c = _find_col(df_dev, ["username (or email)", "email", "username", "user_name"])
    dev_c = _find_col(df_dev, ["device_id", "deviceid", "device"])
    st_c = _find_col(df_dev, ["status (approved, pending, blocked)", "status"])
    if not (email_c and dev_c and st_c):
        return False, f"Allowed_Devices columns missing. Device ID: {dev_id}"

    for _, r in df_dev.iterrows():
        r_email = normalize_text_key(r.get(email_c, ""))
        r_dev = normalize_text_display(r.get(dev_c, ""))
        r_status = normalize_text_display(r.get(st_c, "")).upper()
        if r_email == u and r_dev == dev_id:
            if r_status == "APPROVED":
                return True, ""
            if r_status == "BLOCKED":
                return False, f"Indha device ({dev_id}) block pannapattadhu."
            return False, f"Device approval pending. Admin-kku Device ID anuppunga: {dev_id}"

    return False, f"Indha device approve aagala. Allowed_Devices sheet-la '{u}' + '{dev_id}' + 'APPROVED' add pannunga."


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
            dev_id = _get_or_create_device_id()
            allowed_ok, _ = _is_device_approved(uname, dev_id)
            if not allowed_ok:
                _clear_auth_session(idle_expired=False)
            else:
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
                dev_id = _get_or_create_device_id()
                allowed_ok, _ = _is_device_approved(verified, dev_id)
                if allowed_ok:
                    _sync_user_session(verified)
                    return
                _clear_auth_session(idle_expired=False)
            else:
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
            '&bull; Role-Based Access, Device Lock &amp; Audit Trail<br/>'
            '&bull; Instant Excel Export &amp; Sheet Sync'
            '</div>',
            unsafe_allow_html=True,
        )
    with col_m:
        st.markdown('<div class="login-form-card"><div style="font-size:1.02rem;font-weight:900;color:#091e3a;text-align:center;margin-bottom:6px;">Sign In to ERP</div>', unsafe_allow_html=True)
        with st.form("erp_login_form", clear_on_submit=False):
            u = normalize_text_key(st.text_input("Username"))
            p = st.text_input("Password", type="password")
            ok = st.form_submit_button("Login", type="primary", use_container_width=True)
        if ok:
            dev_id = _get_or_create_device_id()
            allowed_ok, block_msg = _is_device_approved(u, dev_id)
            if not allowed_ok:
                log_audit("LOGIN_BLOCKED_DEVICE_OR_EMAIL", f"{u} | {dev_id} | {block_msg}")
                st.error(block_msg)
            else:
                rec = users_db.get(u)
                if rec and rec.get("active", True) and rec.get("pw_hash") and hmac.compare_digest(
                    _hash_password(p, rec.get("salt", "")), rec.get("pw_hash")
                ):
                    _sync_user_session(u)
                    depts = st.session_state["auth_user"]["departments"]
                    st.session_state["active_dept"] = "Live Center" if "Live Center" in depts else (depts[0] if depts else "Manage App")
                    log_audit("LOGIN_SUCCESS", f"Signed in as {rec.get('role')} on {dev_id}")
                    st.rerun()
                else:
                    log_audit("LOGIN_FAILED", f"Failed login for '{u}' on {dev_id}")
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


# ================= SHEET SYNC & DATA HELPERS =================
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
                if any(k in sv for k in ("NOT ACHIEVED", "NOT MET", "OPEN", "PENDING", "OVERDUE", "REJECTED", "PARTIAL", "MISSING", "BLOCKED")):
                    styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 800; text-align: center; {wrap}"
                elif any(k in sv for k in ("ACHIEVED", "MET", "CLOSE", "CLOSED", "COMPLETED", "APPROVED", "GOOD", "READY")):
                    styles[i] = f"background-color: #dcfce7; color: #166534; font-weight: 800; text-align: center; {wrap}"
                else:
                    styles[i] = wrap
            else:
                styles[i] = wrap
        return styles

    return df.style.apply(highlight_row, axis=1)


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
                {"Sl.No": i, "Item Code": ent["item_code"], "Shortage Material": ent["item_desc"], "Shortage Qty (Nos)": int(round(ent["qty_nos"])) if ent["qty_nos"] > 0 else ""}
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


# ================= BOM BUILDER, WO, PRODUCTION, QC, CALENDAR & MANAGE APP =================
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
    hdr_by_bom, boms_by_parent, details_by_bom = {}, {}, {}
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
                "bom_id": bid, "parent_code": parent,
                "rev_no": normalize_text_display(r.get(r_c, "REV-01")) if r_c else "REV-01",
                "rev_details": normalize_text_display(r.get(d_c, "")) if d_c else "",
                "updated_date": normalize_text_display(r.get(u_c, "")) if u_c else "",
                "updated_by": normalize_text_display(r.get(by_c, "")) if by_c else "",
            }
            hdr_by_bom[normalize_text_key(bid)] = rec
            if parent:
                boms_by_parent.setdefault(normalize_text_key(parent), []).append(rec)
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
    col_part = _find_col(process_df, ["part_number", "part number", "part_no"]) or "Part Number"
    col_seq = _find_col(process_df, ["sequence_no", "sequence no", "seq"]) or "Sequence NO"
    col_name = _find_col(process_df, ["process_name", "process name", "process"]) or "Process Name"
    col_time = _find_col(process_df, ["cycle_time_sec", "cycle time sec", "cycle_time"]) or "Cycle Time Sec"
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
        temp.setdefault(p_key, []).append({"seq": int(seq_val) if seq_val.is_integer() else seq_val, "name": proc_name, "cycle_sec": cyc_val})
    for p_key, steps in temp.items():
        steps_sorted = sorted(steps, key=lambda x: x["seq"])
        flow_str = " → ".join(f"{s['seq']}. {s['name']} ({int(s['cycle_sec'])}s)" if s["cycle_sec"] > 0 else f"{s['seq']}. {s['name']}" for s in steps_sorted)
        total_sec = sum(s["cycle_sec"] for s in steps_sorted)
        proc_map[p_key] = {"steps": steps_sorted, "flow": flow_str, "total_sec": int(total_sec) if total_sec.is_integer() else round(total_sec, 1)}
    return proc_map


def _flatten_bom_tree(part_code: str, boms_by_parent: dict, details_by_bom: dict, items_map: dict, process_map: dict = None, depth: int = 0, visited: set = None, bom_ref: str = "", qty_label: str = "1", uom_label: str = "Nos", scrap_label: str = "0", rp_label: str = "0") -> list:
    if visited is None:
        visited = set()
    if process_map is None:
        process_map = {}
    p_key = normalize_text_key(part_code)
    meta = items_map.get(p_key, {})
    linked_boms = boms_by_parent.get(p_key, [])
    proc_info = process_map.get(p_key, {})
    node_type = "MAIN" if depth == 0 else ("SUB_PARENT" if len(linked_boms) > 0 else "CHILD")
    row = {
        "depth": depth, "node_type": node_type,
        "bom_id": bom_ref or (linked_boms[0]["bom_id"] if linked_boms else "-"),
        "part_code": part_code, "part_name": meta.get("name") or part_code,
        "req_qty": qty_label, "req_uom": uom_label or meta.get("uom", "Nos"),
        "scrap_qty": scrap_label, "rp_qty": rp_label,
        "process_flow": proc_info.get("flow", "-"), "total_cycle_sec": proc_info.get("total_sec", 0),
        "rev_no": linked_boms[0]["rev_no"] if linked_boms else "", "cycle": p_key in visited,
    }
    rows = [row]
    if p_key in visited or depth >= 8:
        return rows
    next_visited = set(visited) | {p_key}
    direct_children, sub_assemblies = [], []
    for b_rec in linked_boms:
        bid_key = normalize_text_key(b_rec["bom_id"])
        for ch in details_by_bom.get(bid_key, []):
            if len(boms_by_parent.get(normalize_text_key(ch["child_code"]), [])) > 0:
                sub_assemblies.append((b_rec["bom_id"], ch))
            else:
                direct_children.append((b_rec["bom_id"], ch))
    for b_id, ch in direct_children + sub_assemblies:
        rows.extend(_flatten_bom_tree(ch["child_code"], boms_by_parent, details_by_bom, items_map, process_map=process_map, depth=depth + 1, visited=next_visited, bom_ref=b_id, qty_label=ch["req_qty"], uom_label=ch["req_uom"], scrap_label=ch["scrap_qty"], rp_label=ch["rp_qty"]))
    return rows


def _render_bom_tree_html(tree_rows: list) -> str:
    palette = {"MAIN": ("#eff6ff", "#1d4ed8", "#1e3a8a", "MAIN PART"), "SUB_PARENT": ("#fefce8", "#d97706", "#92400e", "SUB-ASSEMBLY"), "CHILD": ("#f0fdf4", "#16a34a", "#166534", "CHILD ITEM")}
    html = ['<div style="border:1px solid #cbd5e1;border-radius:10px;background:#ffffff;padding:10px;overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:0.74rem;"><thead><tr style="background:linear-gradient(90deg,#0f172a,#1e3a8a);color:#fff;"><th style="padding:7px 8px;text-align:left;">BOM Tree</th><th style="padding:7px 8px;">BOM ID</th><th style="padding:7px 8px;text-align:left;">Item Name</th><th style="padding:7px 8px;text-align:right;">Req Qty</th><th style="padding:7px 8px;">UOM</th><th style="padding:7px 8px;text-align:right;">Scrap</th><th style="padding:7px 8px;text-align:right;">RP Qty</th><th style="padding:7px 8px;text-align:left;">Process Flow</th><th style="padding:7px 8px;text-align:right;">Cycle (s)</th></tr></thead><tbody>']
    for r in tree_rows:
        bg, border_c, badge_fg, badge_txt = palette.get(r["node_type"], ("#f8fafc", "#64748b", "#334155", "ITEM"))
        indent = r["depth"] * 22
        connector = "&#9492;&#9472; " if r["depth"] > 0 else "&#9670; "
        html.append(
            f'<tr style="background:{bg};border-bottom:1px solid #e2e8f0;">'
            f'<td style="padding:6px 8px;padding-left:{10 + indent}px;border-left:4px solid {border_c};font-weight:800;"><span style="color:{border_c};">{connector}</span>{escape(r["part_code"])} <span style="background:#fff;color:{badge_fg};border:1px solid {border_c};border-radius:999px;padding:1px 6px;font-size:0.62rem;">{badge_txt}</span></td>'
            f'<td style="padding:6px 8px;font-weight:700;color:#0369a1;">{escape(r["bom_id"])}</td>'
            f'<td style="padding:6px 8px;">{escape(r["part_name"])}</td>'
            f'<td style="padding:6px 8px;text-align:right;font-weight:800;">{escape(r["req_qty"])}</td>'
            f'<td style="padding:6px 8px;text-align:center;">{escape(r["req_uom"])}</td>'
            f'<td style="padding:6px 8px;text-align:right;color:#b45309;">{escape(r["scrap_qty"])}</td>'
            f'<td style="padding:6px 8px;text-align:right;color:#6d28d9;">{escape(r["rp_qty"])}</td>'
            f'<td style="padding:6px 8px;">{escape(r.get("process_flow", "-"))}</td>'
            f'<td style="padding:6px 8px;text-align:right;font-weight:700;">{escape(str(r.get("total_cycle_sec", 0)))}</td></tr>'
        )
    html.append("</tbody></table></div>")
    return "".join(html)


def render_bom_explorer_page(lookups: dict):
    df_hdr, df_det, hdr_by_bom, boms_by_parent, details_by_bom = _load_bom_indexes()
    items_map = _build_items_master_map()
    process_map = _build_process_map(load_local_df("Process_Master", auto_pull_if_missing=True))
    total_lines = len(df_det) if not df_det.empty else 0
    st.markdown(f'<div class="kpi-grid"><div class="kpi-card kpi-blue"><div class="kpi-label">BOM Headers</div><div class="kpi-val">{len(hdr_by_bom)}</div><div class="kpi-detail">Linked Parent Parts</div></div><div class="kpi-card kpi-emerald"><div class="kpi-label">BOM Child Lines</div><div class="kpi-val">{total_lines}</div><div class="kpi-detail">BOM_Details Rows</div></div><div class="kpi-card kpi-amber"><div class="kpi-label">Process Flow</div><div class="kpi-val">{len(process_map)}</div><div class="kpi-detail">Mapped Parts</div></div><div class="kpi-card kpi-purple"><div class="kpi-label">Items Master Pool</div><div class="kpi-val">{len(items_map):,}</div><div class="kpi-detail">Ready for New BOM</div></div></div>', unsafe_allow_html=True)
    tab_labels = ["Tree Explorer (Visual)", "BOM Header Table"] + (["Create New BOM"] if has_action("add") else [])
    tabs = st.tabs(tab_labels)
    with tabs[0]:
        if df_hdr.empty:
            st.info("No BOM_Header records found.")
        else:
            parent_codes = sorted({r["parent_code"] for r in hdr_by_bom.values() if r["parent_code"]})
            labels = [f"{p} - {items_map.get(normalize_text_key(p), {}).get('name', '')}" for p in parent_codes]
            picked_lbl = st.selectbox("Select Main / Parent Item Code", labels, key="bom_tree_pick")
            picked_parent = parent_codes[labels.index(picked_lbl)]
            tree_rows = _flatten_bom_tree(picked_parent, boms_by_parent, details_by_bom, items_map, process_map=process_map)
            st.markdown(_render_bom_tree_html(tree_rows), unsafe_allow_html=True)
            if has_action("export"):
                _download_table_button("Export BOM Tree Excel", pd.DataFrame(tree_rows), "BOM_Tree", f"BOM_Tree_{picked_parent}", "dl_bom_tree_xlsx")
    with tabs[1]:
        disp_hdr = prepare_display_dataframe(df_hdr, lookups, "BOM_Header")
        st.dataframe(style_erp_dataframe(disp_hdr), use_container_width=True, hide_index=True, height=400)
    if has_action("add"):
        with tabs[2]:
            item_options = [f"{v['code']} - {v['name']}" for v in items_map.values()]
            if item_options:
                next_bom_id = _generate_next_bom_id()
                st.text_input("BOM ID (Auto)", value=next_bom_id, disabled=True)
                main_pick = st.selectbox("Main / Parent Item", item_options, key="new_bom_parent_pick")
                c_code_pick = st.selectbox("Child Item", item_options, key="new_bom_child_pick")
                c_qty = st.text_input("Req Qty", value="1", key="new_bom_qty")
                if st.button("Save BOM", type="primary", key="save_bom_btn"):
                    parent_code = main_pick.split(" - ", 1)[0].strip()
                    child_code = c_code_pick.split(" - ", 1)[0].strip()
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    user_name = (st.session_state.get("auth_user") or {}).get("username", "admin")
                    res_h = push_row_to_google("BOM_Header", "add", {"BOM ID": next_bom_id, "Parent Item Code": parent_code, "Revision No": "REV-01", "Updated Date": now_str, "Updated By": user_name})
                    if res_h.get("ok"):
                        push_row_to_google("BOM_Details", "add", {"BOM ID": next_bom_id, "Child Item Code": child_code, "Req Qty": c_qty, "Req UOM": "Nos"})
                        pull_sheet_to_store("BOM_Header", force_refresh=True)
                        pull_sheet_to_store("BOM_Details", force_refresh=True)
                        st.rerun()


def render_company_details_page(show_header_bar: bool = True):
    if (st.session_state.get("auth_user") or {}).get("role") != "Admin":
        st.error("Permission Denied. Only Admin can edit Company Details.")
        return
    prof = get_company_profile()
    if show_header_bar:
        st.markdown('<div class="company-hdr-bar">COMPANY DETAILS</div>', unsafe_allow_html=True)
    with st.form("company_details_form"):
        c_name = st.text_input("Name", value=prof["name"])
        c_print_name = st.text_input("Print Name", value=prof["print_name"])
        c_bill = st.text_area("Billing Address", value=prof["billing_address"], height=70)
        c_del = st.text_area("Delivery Address", value=prof["delivery_address"], height=70)
        c1, c2, c3 = st.columns(3)
        c_city = c1.text_input("City", value=prof["city"])
        c_state = c2.text_input("State", value=prof["state"])
        c_gstin = c3.text_input("GSTIN", value=prof["gstin"])
        save_company = st.form_submit_button("Save", type="primary")
    if save_company:
        prof.update({"name": c_name.strip() or prof["name"], "print_name": c_print_name.strip() or c_name.strip(), "billing_address": c_bill.strip(), "delivery_address": c_del.strip(), "city": c_city.strip(), "state": c_state.strip(), "gstin": c_gstin.strip()})
        st.session_state["company_details"] = prof
        log_audit("COMPANY_UPDATE", f"Updated company profile to '{prof['name']}'")
        st.success("Company Details saved.")
        st.rerun()


def render_employee_permissions_page(show_header_card: bool = True):
    if (st.session_state.get("auth_user") or {}).get("role") != "Admin":
        st.error("Permission Denied.")
        return
    provision_employees_as_viewers(force=False)
    users_db = st.session_state["users_db"]
    if show_header_card:
        st.markdown('<div class="perm-card"><div style="font-size:0.95rem;font-weight:900;">Employee Permissions &amp; Device Lock Status</div></div>', unsafe_allow_html=True)
    rows_html = [
        f"<tr><td><b>{escape(u)}</b></td><td>{escape(c.get('emp_id', '-'))}</td><td>{escape(c.get('name', u))}</td><td>{escape(c.get('role', 'Viewer'))}</td><td><span class='pw-chip'>{escape(c.get('default_password', '-'))}</span></td><td>{escape(', '.join(c.get('actions', [])))}</td></tr>"
        for u, c in users_db.items()
    ]
    st.markdown('<div style="overflow-x:auto;"><table class="perm-table"><thead><tr><th>Username</th><th>Emp ID</th><th>Name</th><th>Role</th><th>Password</th><th>Actions</th></tr></thead><tbody>' + "".join(rows_html) + "</tbody></table></div>", unsafe_allow_html=True)
    df_dev = load_local_df("Allowed_Devices", auto_pull_if_missing=True)
    if not df_dev.empty:
        st.markdown('<div class="screen-heading">Allowed_Devices Roster</div>', unsafe_allow_html=True)
        st.dataframe(style_erp_dataframe(prepare_display_dataframe(df_dev, {}, "Allowed_Devices")), use_container_width=True, hide_index=True, height=240)


def render_manage_app_console():
    if (st.session_state.get("auth_user") or {}).get("role") != "Admin":
        st.error("Permission Denied.")
        return
    t1, t2, t3, t4 = st.tabs(["Company Details", "Employee Permissions", "App & Sync", "Audit Log"])
    with t1:
        render_company_details_page(True)
    with t2:
        render_employee_permissions_page(False)
    with t3:
        if st.button("Clear Cache & Reload All Sheets", type="primary"):
            st.cache_data.clear()
            st.session_state["masters_initialized"] = False
            st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
            st.rerun()
    with t4:
        logs = st.session_state.get("audit_logs", [])
        if logs:
            st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True, height=360)


def render_generic_sheet_page(tab_name: str, lookups: dict):
    if tab_name == "BOM_Header":
        render_bom_explorer_page(lookups)
        return
    df = load_local_df(tab_name)
    render_colorful_screen_dashboard(df, tab_name, lookups)
    render_color_legend()
    headers = st.session_state.get(f"headers_{tab_name}") or pull_sheet_to_store(tab_name)[1]
    labels = ["List / View"] + (["Add Record"] if has_action("add") and headers else []) + (["Edit Record"] if has_action("edit") and headers and not df.empty else [])
    tabs = st.tabs(labels)
    with tabs[0]:
        disp = prepare_display_dataframe(df, lookups, tab_name)
        if not disp.empty and has_action("export"):
            _download_table_button(f"Export {PAGE_LABELS.get(tab_name, tab_name)}", disp, tab_name, tab_name, f"dl_{tab_name}")
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=400)
    if has_action("add") and headers and len(tabs) > 1:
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
    if has_action("edit") and headers and not df.empty and len(tabs) > 2:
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
    try:
        st.session_state["tabs"] = cached_fetch_tabs()
    except Exception:
        st.session_state["tabs"] = []
    for t in [
        "Customer_Master", "Items_Master", "Motor_Master", "Employee_Master", "Allowed_Devices",
        "LIST OF MACHINERIES", "Process_Master", "BOM_Header", "BOM_Details",
        "Work_Order_Master", "WO_Material_Issue", "Production_Plan", "Production_Actual",
        "Live_Tracking", "SO_Master", "Invoice_Master", "Shortage_Master",
        "Customer NC Register", "Breakdown Register", "Manpower Requirments",
        "Leave_Requests", "Kaizen_Master", "Quality_Objectives_History",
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
    st.session_state["active_page"] = dept_pages[0] if dept_pages else "__OVERALL_DASHBOARD__"
active_page = st.session_state["active_page"]

prof = get_company_profile()
dev_badge = st.session_state.get("_device_id", "")
st.markdown(
    f'<div class="erp-banner"><div><div class="erp-banner-title">{escape(prof["erp_title"])}</div>'
    f'<div class="erp-banner-sub">{escape(prof["name"])} &bull; {escape(prof["since_text"])} &bull; Device: {escape(dev_badge)}</div></div>'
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

if active_page == "__MANAGE_APP__":
    render_manage_app_console()
elif active_page == "__COMPANY_DETAILS__":
    render_company_details_page(show_header_bar=True)
elif active_page == "__EMPLOYEE_PERMISSIONS__":
    render_employee_permissions_page(show_header_card=True)
elif active_page == "__DASHBOARD__":
    df_live_open = _filter_live_sale_orders_open_partial_pending(df_live)
    render_colorful_screen_dashboard(df_live_open, "__DASHBOARD__", lookups)
    render_color_legend()
    df_cat = attach_delivery_category_column(df_live_open, next((c for c in df_live_open.columns if "delivery" in c and "date" in c), None)) if not df_live_open.empty else pd.DataFrame()
    disp = prepare_display_dataframe(df_cat.drop(columns=["_del_cat_code"], errors="ignore"), lookups, "Live_Tracking")
    if not disp.empty and has_action("export"):
        _download_table_button("Export Live SO", disp, "Live_SO", "Live_SO", "dl_live_so")
    ev = st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=380, on_select="rerun", selection_mode="single-row")
    sel_rows = (ev.selection.rows if ev and getattr(ev, "selection", None) else [])
    if sel_rows:
        st.session_state["so_detail_idx"] = int(sel_rows[0])
        st.session_state["live_so_drawer_df"] = df_live_open.reset_index(drop=True)
    if st.session_state.get("so_detail_idx") is not None and st.session_state.get("live_so_drawer_df") is not None:
        render_sale_order_detail_drawer(st.session_state["live_so_drawer_df"], lookups, "so_detail_idx")
    df_sh_pending = _build_pending_so_shortage_materials_df(df_live_open, lookups)
    st.markdown(f'<div class="screen-heading">Pending SO Shortage Materials ({len(df_sh_pending)})</div>', unsafe_allow_html=True)
    st.dataframe(style_erp_dataframe(df_sh_pending), use_container_width=True, hide_index=True, height=260)
else:
    render_generic_sheet_page(active_page, lookups)
