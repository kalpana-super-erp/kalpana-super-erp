import base64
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
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(
    page_title="Kalpana Super ERP — KALPANA ENGINEERING WORKS",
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

COMPANY_NAME = "KALPANA ENGINEERING WORKS"
COMPANY_SINCE = "SINCE 1981"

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

    .cal-grid-table { width: 100%; border-collapse: collapse; table-layout: fixed; background: #ffffff; }
    .cal-grid-table th { background: linear-gradient(180deg, #1e3a8a 0%, #0284c7 100%); color: #ffffff; font-size: 0.72rem; font-weight: 800; padding: 6px 4px; text-align: center; border: 1px solid #cbd5e1; }
    .cal-day-cell { border: 1px solid #cbd5e1; height: 86px; vertical-align: top; padding: 3px 4px; background: #ffffff; }
    .cal-day-cell.cal-muted { background: #f8fafc; color: #94a3b8; }
    .cal-day-cell.cal-today { background: #fefce8; border: 2px solid #eab308; }
    .cal-day-num { font-size: 0.72rem; font-weight: 800; color: #1e293b; text-align: right; margin-bottom: 2px; }
    .cal-pill { font-size: 0.62rem; font-weight: 700; padding: 2px 4px; border-radius: 3px; margin-bottom: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .cal-pill.pill-upcoming { background: #2563eb; color: #ffffff; }
    .cal-pill.pill-crossed { background: #dc2626; color: #ffffff; }
    .cal-pill.pill-completed { background: #059669; color: #ffffff; }
    .cal-legend-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
    .cal-leg-pill { padding: 3px 10px; border-radius: 6px; font-size: 0.70rem; font-weight: 800; }
    .cal-leg-blue { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; }
    .cal-leg-red { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
    .cal-leg-green { background: #dcfce7; color: #166534; border: 1px solid #86efac; }

    .badge-good { background: #dcfce7; color: #166534; border: 1px solid #86efac; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .badge-blue { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .qc-card { background: #ffffff; border: 1px solid #dce5ef; border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; }
    .qc-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; border-bottom: 1px solid #eef2f6; padding-bottom: 7px; margin-bottom: 9px; }
    .priority-badge { background: #d62839; color: #fff; padding: 2px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 800; }

    /* Compact Roots-style Sign-In Header & Cards (Zero unclosed divs) */
    .login-top-bar {
        display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;
        background: linear-gradient(90deg, #fff7ed 0%, #eff6ff 55%, #fef3c7 100%);
        border: 1px solid #cbd5e1; border-bottom: 3px solid #d97706;
        border-radius: 12px; padding: 10px 16px; margin-bottom: 10px;
    }
    .login-brand-row { display: flex; align-items: center; gap: 12px; }
    .login-logo-box { width: 58px; height: 66px; object-fit: contain; border-radius: 6px; border: 1px solid #94a3b8; background: #ffffff; padding: 2px; }
    .login-company-h1 { font-size: 1.35rem; font-weight: 900; color: #091e3a; letter-spacing: 0.5px; line-height: 1.1; }
    .login-company-sub { font-size: 0.78rem; font-weight: 700; color: #0369a1; }
    .login-since-tag { background: linear-gradient(135deg, #c2410c 0%, #f59e0b 100%); color: #ffffff; font-weight: 900; font-size: 0.78rem; padding: 6px 14px; border-radius: 999px; }

    .login-side-card {
        background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
        border: 1px solid #cbd5e1; border-left: 4px solid #0284c7;
        border-radius: 10px; padding: 12px 14px; color: #0f172a;
        font-size: 0.78rem; line-height: 1.55;
    }
    .login-form-card {
        background: #ffffff; border: 1px solid #94a3b8; border-top: 4px solid #1d4ed8;
        border-radius: 12px; padding: 14px 18px 6px 18px;
        box-shadow: 0 8px 22px rgba(15, 23, 42, 0.10);
    }

    .motor-gallery-grid {
        display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-top: 12px;
    }
    .motor-card {
        background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; overflow: hidden;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
    }
    .motor-card-title {
        padding: 7px 8px; font-size: 0.75rem; font-weight: 800; color: #0f172a;
        text-align: center; background: linear-gradient(180deg, #f8fafc 0%, #e2e8f0 100%);
        border-top: 1px solid #cbd5e1;
    }
    .login-bottom-strip {
        margin-top: 10px; text-align: center; font-size: 0.84rem; font-weight: 800;
        color: #0f172a; background: #fff7ed; border: 1px solid #fed7aa; border-radius: 8px; padding: 7px 12px;
    }

    [data-testid="stDataFrame"] td, [data-testid="stDataFrame"] th { white-space: normal !important; word-wrap: break-word !important; overflow-wrap: anywhere !important; line-height: 1.35 !important; }
    @media (max-width: 900px) {
        .motor-gallery-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media (max-width: 768px) {
        .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
        .motor-gallery-grid { grid-template-columns: 1fr; }
        [data-testid="column"] { width: 100% !important; flex: 1 1 100% !important; min-width: 100% !important; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ================= AUTH, SIGNED TOKEN, PERMISSIONS & AUDIT =================
def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def _sign_session_token(username: str, pw_hash: str) -> str:
    sig = hmac.new(SECRET_KEY.encode("utf-8"), f"{username}:{pw_hash[:16]}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{username}.{sig}"


def _verify_session_token(token: str, users_db: dict) -> str:
    if not token or "." not in token:
        return ""
    username, sig = token.rsplit(".", 1)
    rec = users_db.get(username)
    if not rec or not rec.get("active", True):
        return ""
    expected = hmac.new(SECRET_KEY.encode("utf-8"), f"{username}:{rec.get('pw_hash', '')[:16]}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return username if hmac.compare_digest(sig, expected) else ""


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
            "salt": salt, "pw_hash": _hash_password(pw, salt),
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
                    pw_hash = str(ucfg.get("pw_hash", "")) or (_hash_password(str(ucfg["password"]), salt) if ucfg.get("password") else "")
                    db[uk] = {
                        "emp_id": str(ucfg.get("emp_id", "")), "emp_name": str(ucfg.get("name", uk.title())),
                        "name": str(ucfg.get("name", uk.title())), "role": role, "active": bool(ucfg.get("active", True)),
                        "salt": salt, "pw_hash": pw_hash,
                        "departments": list(ucfg.get("departments", preset["departments"])),
                        "pages": list(ucfg.get("pages", preset["pages"])),
                        "actions": list(ucfg.get("actions", preset["actions"])),
                    }
        except Exception:
            pass
        st.session_state["users_db"] = db
    st.session_state.setdefault("auth_user", None)
    st.session_state.setdefault("audit_logs", [])


def _sync_user_session(username: str):
    rec = st.session_state["users_db"][username]
    st.session_state["auth_user"] = {
        "username": username, "emp_id": rec.get("emp_id", ""), "name": rec.get("name", username),
        "role": rec.get("role", "Viewer"), "departments": list(rec.get("departments", [])),
        "pages": list(rec.get("pages", [])), "actions": list(rec.get("actions", [])),
    }
    st.query_params["auth"] = _sign_session_token(username, rec.get("pw_hash", ""))


def log_audit(event: str, detail: str, sheet: str = ""):
    user = st.session_state.get("auth_user") or {}
    logs = st.session_state.get("audit_logs", [])
    logs.insert(0, {"timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"), "user": user.get("username", "anonymous"), "role": user.get("role", "-"), "event": event, "sheet": sheet, "detail": detail})
    st.session_state["audit_logs"] = logs[:500]


def has_action(action_name: str) -> bool:
    u = st.session_state.get("auth_user") or {}
    return True if u.get("role") == "Admin" else action_name in (u.get("actions") or [])


def can_access_page(dept_name: str, page_code: str) -> bool:
    u = st.session_state.get("auth_user") or {}
    if not u:
        return False
    if u.get("role") == "Admin":
        return True
    if page_code in ("__MANAGE_APP__", "__EMPLOYEE_PERMISSIONS__") and not has_action("manage_app"):
        return False
    return dept_name in set(u.get("departments") or []) and page_code in set(u.get("pages") or [])


def _file_to_data_uri(path: Path, mime: str) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _load_logo_data_uri() -> str:
    for p in (Path("logo.png"), Path("assets/logo.png"), Path("static/logo.png")):
        if p.exists():
            try:
                return _file_to_data_uri(p, "image/png")
            except Exception:
                pass
    # Crisp Kalpana "ENERGY SAVINGS... Since 1981" emblem fallback
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="90" height="104" viewBox="0 0 90 104">'
        '<defs><radialGradient id="kg" cx="50%" cy="45%" r="60%"><stop offset="0%" stop-color="#0ea5e9"/><stop offset="100%" stop-color="#1e1b6b"/></radialGradient></defs>'
        '<rect x="3" y="3" width="84" height="76" rx="6" fill="url(#kg)" stroke="#1e1b6b" stroke-width="2"/>'
        '<text x="45" y="46" fill="#ffffff" font-family="Georgia,serif" font-style="italic" font-weight="bold" font-size="21" text-anchor="middle">Kalpana</text>'
        '<path d="M12 58 L78 46" stroke="#f1f5f9" stroke-width="3.2" stroke-linecap="round"/>'
        '<text x="45" y="73" fill="#7dd3fc" font-family="Arial,sans-serif" font-weight="bold" font-size="8" text-anchor="middle">ENERGY SAVINGS...</text>'
        '<text x="45" y="96" fill="#0f172a" font-family="Arial,sans-serif" font-weight="bold" font-size="12" text-anchor="middle">Since 1981</text>'
        '</svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _motor_card_svg(kind: str) -> str:
    if kind == "std":
        return (
            '<svg viewBox="0 0 300 130" width="100%" style="display:block;background:linear-gradient(135deg,#0f172a,#1e3a8a);">'
            '<rect x="48" y="96" width="180" height="12" rx="3" fill="#94a3b8"/>'
            '<rect x="74" y="32" width="128" height="68" rx="10" fill="#0284c7" stroke="#bae6fd" stroke-width="2"/>'
            '<g stroke="#e0f2fe" stroke-width="2.5">'
            '<line x1="92" y1="38" x2="92" y2="94"/><line x1="110" y1="38" x2="110" y2="94"/>'
            '<line x1="128" y1="38" x2="128" y2="94"/><line x1="146" y1="38" x2="146" y2="94"/>'
            '<line x1="164" y1="38" x2="164" y2="94"/><line x1="182" y1="38" x2="182" y2="94"/></g>'
            '<rect x="116" y="16" width="44" height="18" rx="3" fill="#38bdf8"/>'
            '<rect x="202" y="56" width="52" height="20" rx="2" fill="#e2e8f0"/>'
            '<text x="150" y="124" fill="#ffffff" font-size="11" font-weight="bold" text-anchor="middle">IE2/IE3 Foot &amp; Flange</text></svg>'
        )
    if kind == "vib":
        return (
            '<svg viewBox="0 0 300 130" width="100%" style="display:block;background:linear-gradient(135deg,#451a03,#b45309);">'
            '<rect x="52" y="36" width="196" height="58" rx="16" fill="#f59e0b" stroke="#fef3c7" stroke-width="2"/>'
            '<rect x="26" y="53" width="26" height="24" rx="4" fill="#fde68a"/>'
            '<rect x="248" y="53" width="26" height="24" rx="4" fill="#fde68a"/>'
            '<circle cx="96" cy="65" r="12" fill="#fef08a"/><circle cx="204" cy="65" r="12" fill="#fef08a"/>'
            '<text x="150" y="124" fill="#fef3c7" font-size="11" font-weight="bold" text-anchor="middle">Heavy-Duty Vibrator</text></svg>'
        )
    if kind == "shaft":
        return (
            '<svg viewBox="0 0 300 130" width="100%" style="display:block;background:linear-gradient(135deg,#064e3b,#059669);">'
            '<rect x="24" y="38" width="100" height="62" rx="8" fill="#10b981" stroke="#d1fae5" stroke-width="2"/>'
            '<rect x="124" y="62" width="152" height="14" rx="3" fill="#f1f5f9"/>'
            '<rect x="262" y="54" width="16" height="30" rx="2" fill="#38bdf8"/>'
            '<text x="150" y="124" fill="#d1fae5" font-size="11" font-weight="bold" text-anchor="middle">Extended Shaft Drive</text></svg>'
        )
    return (
        '<svg viewBox="0 0 300 130" width="100%" style="display:block;background:linear-gradient(135deg,#3b0764,#7e22ce);">'
        '<rect x="64" y="34" width="172" height="64" rx="10" fill="#a855f7" stroke="#f3e8ff" stroke-width="2"/>'
        '<circle cx="150" cy="66" r="20" fill="#ede9fe"/><circle cx="150" cy="66" r="8" fill="#581c87"/>'
        '<text x="150" y="124" fill="#f3e8ff" font-size="11" font-weight="bold" text-anchor="middle">Custom OEM Builds</text></svg>'
    )


def _get_motor_media_html(title: str, local_candidates: list, svg_kind: str) -> str:
    for cand in local_candidates:
        p = Path(cand)
        if p.exists():
            mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
            try:
                uri = _file_to_data_uri(p, mime)
                return f'<img src="{uri}" alt="{escape(title)}" style="width:100%;height:130px;object-fit:cover;display:block;background:#0f172a;"/>'
            except Exception:
                pass
    return _motor_card_svg(svg_kind)


def render_login_gate():
    init_auth_and_audit()
    users_db = st.session_state["users_db"]
    if not st.session_state.get("auth_user"):
        verified = _verify_session_token(str(st.query_params.get("auth", "") or ""), users_db)
        if verified:
            _sync_user_session(verified)
            return
    if st.session_state.get("auth_user"):
        return

    logo_uri = _load_logo_data_uri()
    st.markdown(
        f'<div class="login-top-bar">'
        f'<div class="login-brand-row">'
        f'<img class="login-logo-box" src="{logo_uri}" alt="Kalpana Logo"/>'
        f'<div><div class="login-company-h1">{COMPANY_NAME}</div>'
        f'<div class="login-company-sub">Kalpana Super ERP &bull; Precision Electric Motors Portal</div></div>'
        f'</div>'
        f'<div class="login-since-tag">{COMPANY_SINCE}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    col_l, col_m, col_r = st.columns([3.2, 4.6, 3.2], gap="medium")
    with col_l:
        st.markdown(
            '<div class="login-side-card">'
            '<div style="font-weight:900;color:#091e3a;margin-bottom:4px;">Portal Highlights</div>'
            '&bull; Partial / Open / Pending Sale Orders<br/>'
            '&bull; Customer-Wise Order Filter<br/>'
            '&bull; Shortage Material Excel Export<br/>'
            '&bull; Quality Objectives &amp; 7 QC Suite'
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
            '&bull; Special Vibrator Motors<br/>'
            '&bull; Long Shaft Motors<br/>'
            '&bull; Custom OEM Assemblies'
            '</div>',
            unsafe_allow_html=True,
        )

    motor_specs = [
        ("Standard Motors (0.25 HP - 20 HP)", ["assets/motors/std_motor.jpg", "assets/motors/std_motor.png"], "std"),
        ("Vibrator Motors (Special)", ["assets/motors/vibrator.jpg", "assets/motors/vibrator.png"], "vib"),
        ("Long Shaft Motors", ["assets/motors/long_shaft.jpg", "assets/motors/long_shaft.png"], "shaft"),
        ("OEM & Custom Assemblies", ["assets/motors/oem_motor.jpg", "assets/motors/oem_motor.png"], "oem"),
    ]
    cards_html = "".join(
        f'<div class="motor-card">{_get_motor_media_html(t, cands, kind)}<div class="motor-card-title">{escape(t)}</div></div>'
        for t, cands, kind in motor_specs
    )
    st.markdown(
        f'<div class="motor-gallery-grid">{cards_html}</div>'
        f'<div class="login-bottom-strip">{COMPANY_NAME} &bull; {COMPANY_SINCE} &bull; Add photos in <code>assets/motors/</code> for real shopfloor images</div>',
        unsafe_allow_html=True,
    )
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
    drop_cols = [c for c in df.columns if any(k in str(c).lower() for k in ("rate", "amount", "price", "total", "invoice", "debit"))]
    return df.drop(columns=drop_cols, errors="ignore")


def apply_customer_name_mapping(df: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    if df.empty or not lookups:
        return df
    code_to_cust = lookups.get("customer_code_to_name", {})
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
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:nos|no\.?|pcs|pc|qty)\b", s, flags=re.IGNORECASE) or re.search(r"(?:[-–:]|\s)\s*(\d+(?:\.\d+)?)\s*\)?\s*$", s)
    return float(m.group(1)) if m else 0.0


def split_shortage_entries(raw_shortage: str):
    txt = str(raw_shortage or "").strip()
    if not is_meaningful_shortage(txt):
        return []
    parts = [normalize_text_display(p) for p in re.split(r"[\r\n]+|\s*;\s*|\s*\|\s*", txt) if normalize_text_display(p)]
    return [(p, extract_nos_from_text(p)) for p in parts]


def parse_float(val) -> float:
    try:
        cleaned = re.sub(r"[^0-9.\-]", "", str(val or ""))
        return float(cleaned) if cleaned else 0.0
    except Exception:
        return 0.0


def normalize_display_date(val: str) -> str:
    s = (val or "").strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s[:19], fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return s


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
    codes, labels = [], []
    for _, r in out.iterrows():
        c_code, c_lbl, _ = classify_delivery_3_categories(r.get(del_col, "") if del_col and del_col in out.columns else "", ref_today)
        codes.append(c_code)
        labels.append(c_lbl)
    out["_del_cat_code"] = codes
    out["delivery_bucket"] = labels
    return out


def style_erp_dataframe(df: pd.DataFrame):
    if df.empty or len(df) > 150:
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
            elif "sale order number" in cl or "code" in cl:
                styles[i] = f"background-color: #ecfdf5; color: #047857; font-weight: 700; {wrap}"
            elif "shortage" in cl and is_meaningful_shortage(val):
                styles[i] = f"background-color: #fee2e2; color: #b91c1c; font-weight: 800; {wrap}"
            elif has_shortage:
                styles[i] = f"background-color: #fff1f2; color: #0f172a; {wrap}"
            elif "status" in cl:
                if any(k in sv for k in ("NOT ACHIEVED", "NOT MET", "OPEN", "PENDING", "OVERDUE", "REJECTED", "PARTIAL")):
                    styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 800; text-align: center; {wrap}"
                elif any(k in sv for k in ("ACHIEVED", "MET", "CLOSE", "CLOSED", "COMPLETED", "APPROVED", "GOOD")):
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


@st.cache_data(ttl=120, show_spinner=False)
def cached_fetch_tabs():
    r = requests.get(WEB_APP_URL, params={"key": SECRET_KEY}, timeout=15, verify=False).json()
    return r.get("sheets", []) if r.get("ok") else []


@st.cache_data(ttl=120, show_spinner=False)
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
        vals = [normalize_display_date(str(r[i]).strip()) if (i < len(r) and "date" in col_names[i] and "updated" not in col_names[i]) else (str(r[i]).strip() if i < len(r) else "") for i in range(len(col_names))]
        if any(vals):
            rec = {"id": str(rn)}
            rec.update({col_names[i]: vals[i] for i in range(len(col_names))})
            recs.append(rec)
            rn += 1
    st.session_state[f"mem_df_{tab_name}"] = pd.DataFrame(recs) if recs else pd.DataFrame(columns=["id"] + col_names)
    st.session_state[f"headers_{tab_name}"] = raw_headers
    st.session_state[f"last_sync_{tab_name}"] = time.time()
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


def dataframe_to_xlsx_bytes(df: pd.DataFrame, sheet_name: str = "Export") -> bytes:
    if df.empty:
        df = pd.DataFrame({"Info": ["No records"]})
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            df.to_excel(w, index=False, sheet_name=sheet_name[:31])
        return buf.getvalue()
    except Exception:
        pass
    safe_sheet = re.sub(r"[\\/*?:\[\]]", "_", sheet_name)[:31] or "Sheet1"
    cols = list(df.columns)
    rows_xml = ["<row r='1'>" + "".join(f"<c r='{i + 1}' t='inlineStr'><is><t>{escape(str(c))}</t></is></c>" for i, c in enumerate(cols)) + "</row>"]
    for r_i, (_, row) in enumerate(df.iterrows(), start=2):
        rows_xml.append(f"<row r='{r_i}'>" + "".join(f"<c t='inlineStr'><is><t>{escape(str(row[c] or ''))}</t></is></c>" for c in cols) + "</row>")
    sheet_xml = f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(rows_xml)}</sheetData></worksheet>'
    wb_xml = f'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="{escape(safe_sheet)}" sheetId="1" r:id="rId1"/></sheets></workbook>'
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
    target_statuses = {"PARTIAL", "OPEN", "PENDING"}
    closed_statuses = {"CLOSED", "CLOSE", "COMPLETED", "DISPATCHED", "DELIVERED", "CANCELLED"}
    keep_mask = pd.Series(False, index=df.index)
    for _, r in df.iterrows():
        vals = [normalize_text_display(r.get(c, "")).upper() for c in status_cols]
        has_target = any(any(t in v for t in target_statuses) for v in vals if v)
        has_closed = any(v in closed_statuses for v in vals if v)
        keep_mask.loc[_] = bool(has_target and not has_closed)
    return df[keep_mask].copy()


def _build_pending_so_shortage_materials_df(df_filtered: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    if df_filtered.empty:
        return pd.DataFrame(columns=["Customer Name", "Sale Order Number", "Sale Order Status", "Customer Delivery Date", "Shortage Material", "Shortage Qty (Nos)", "Shortage Updated By"])
    df_mapped = apply_customer_name_mapping(df_filtered, lookups)
    cust_c = next((c for c in df_mapped.columns if "customer" in c and "name" in c), None)
    so_c = next((c for c in df_mapped.columns if "so_number" in c or "so_no" in c or "sale_order" in c), None)
    st_c = "overall_status" if "overall_status" in df_mapped.columns else next((c for c in df_mapped.columns if "status" in c), None)
    del_c = next((c for c in df_mapped.columns if "delivery" in c and "date" in c), None)
    sh_c = next((c for c in df_mapped.columns if "shortage" in c and "item" in c), None)
    upd_c = next((c for c in df_mapped.columns if "shortage" in c and "updated" in c), None)
    rows = []
    for _, r in df_mapped.iterrows():
        raw_sh = r.get(sh_c, "") if sh_c else ""
        entries = split_shortage_entries(raw_sh)
        if not entries:
            continue
        for mat_txt, qty_nos in entries:
            rows.append({
                "Customer Name": normalize_text_display(r.get(cust_c, "-")) if cust_c else "-",
                "Sale Order Number": normalize_text_display(r.get(so_c, "-")) if so_c else "-",
                "Sale Order Status": normalize_text_display(r.get(st_c, "-")) if st_c else "-",
                "Customer Delivery Date": normalize_text_display(r.get(del_c, "-")) if del_c else "-",
                "Shortage Material": mat_txt,
                "Shortage Qty (Nos)": qty_nos if qty_nos > 0 else "",
                "Shortage Updated By": normalize_text_display(r.get(upd_c, "-")) if upd_c else "-",
            })
    return pd.DataFrame(rows)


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


def _render_quality_objectives_panel(df_qo_src: pd.DataFrame, qo_source_name: str):
    st.markdown('<div class="ov-panel"><div class="ov-panel-head"><div class="ov-panel-title">Quality Objectives (AppSheet Table View)</div><span class="badge-blue">Department-Wise</span></div>', unsafe_allow_html=True)
    if df_qo_src.empty:
        st.info("Quality Objectives sheet is empty.")
        st.markdown("</div>", unsafe_allow_html=True)
        return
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

    if st.session_state["ov_qo_edit_open"] and has_action("edit") and not qo_work.empty:
        headers = st.session_state.get(f"headers_{qo_source_name}") or pull_sheet_to_store(qo_source_name)[1]
        opts = {f"[{normalize_text_display(qr.get(dp_c, ''))}] {normalize_text_display(qr.get(tsk_c, ''))} ({normalize_text_display(qr.get(yr_c, ''))}) #{i+1}": (i, qr) for i, qr in qo_work.iterrows()}
        pick = st.selectbox("Select Objective Row", list(opts.keys()), key="ov_qo_pick")
        orig_i, cur_qr = opts[pick]
        upd = {}
        uc1, uc2 = st.columns(2)
        for hi, hn in enumerate(headers):
            if not str(hn).strip():
                continue
            cdb = to_col_name(hn, hi)
            cv = normalize_text_display(cur_qr.get(cdb, ""))
            if "status" in hn.lower():
                s_opts = ["", "Not Achieved", "Achieved", "Not Met", "Met", "On Track", "Closed"]
                if cv and cv not in s_opts:
                    s_opts.insert(1, cv)
                upd[hn] = uc1.selectbox(hn, s_opts, index=s_opts.index(cv) if cv in s_opts else 0, key=f"qo_e_{hn}")
            elif any(k in hn.lower() for k in ("target", "ytd", "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")):
                upd[hn] = (uc1 if hi % 2 == 0 else uc2).text_input(hn, value=cv, key=f"qo_e_{hn}")
            else:
                upd[hn] = cv
        if st.button("Save Objective Update", key="qo_save_btn", type="primary"):
            res = push_row_to_google(qo_source_name, "update", upd, row_number=int(orig_i) + 2)
            if res.get("ok"):
                pull_sheet_to_store(qo_source_name, force_refresh=True)
                st.session_state["ov_qo_edit_open"] = False
                st.success("Updated!")
                st.rerun()

    m_cols = [(m, _find_month_column(qo_work, m)) for m in range(1, 13) if _find_month_column(qo_work, m)]
    tbl = ['<div style="overflow-x:auto;"><table class="appsheet-obj-table"><thead><tr><th>Task_Name</th><th>Objective_Key</th><th>Record_ID</th><th>Year</th><th>Target_Plan</th><th>Responsible_Person</th><th>Status</th>'] + [f'<th style="text-align:center;">{py_cal.month_abbr[m]}</th>' for m, _ in m_cols] + ['<th style="text-align:center;">YTD_Avg</th></tr></thead><tbody>']
    grp_col = dp_c or "_grp"
    if grp_col == "_grp":
        qo_work = qo_work.copy()
        qo_work["_grp"] = "General"
    span = 8 + len(m_cols)
    for dept_val, grp in qo_work.groupby(grp_col, sort=True):
        tbl.append(f'<tr class="obj-dept-banner"><td colspan="{span}">{escape(normalize_text_display(dept_val) or "General")} ({len(grp)})</td></tr>')
        for _, qr in grp.iterrows():
            stv = normalize_text_display(qr.get(st_c, "-")) if st_c else "-"
            st_cls = "obj-st-bad" if any(k in stv.upper() for k in ("NOT ACHIEVED", "NOT MET", "OVERDUE")) else ("obj-st-good" if any(k in stv.upper() for k in ("ACHIEVED", "MET", "GOOD", "CLOSED")) else "obj-st-warn")
            tbl.append(
                f'<tr><td class="obj-task-cell">{escape(normalize_text_display(qr.get(tsk_c, "-")) if tsk_c else "-")}</td>'
                f'<td>{escape(normalize_text_display(qr.get(key_c, "-")) if key_c else "-")}</td>'
                f'<td>{escape(normalize_text_display(qr.get(rec_c, "-")) if rec_c else "-")}</td>'
                f'<td>{escape(normalize_text_display(qr.get(yr_c, "-")) if yr_c else "-")}</td>'
                f'<td class="obj-target-cell">{escape(normalize_text_display(qr.get(tgt_c, "-")) if tgt_c else "-")}</td>'
                f'<td>{escape(normalize_text_display(qr.get(rsp_c, "-")) if rsp_c else "-")}</td>'
                f'<td class="{st_cls}">{escape(stv)}</td>'
            )
            for _, mc in m_cols:
                mv = normalize_text_display(qr.get(mc, "")) or "-"
                cls = "obj-num-active" if (mv not in ("-", "0", "0.0")) else "obj-num-cell"
                tbl.append(f'<td class="{cls}">{escape(mv)}</td>')
            tbl.append(f'<td class="obj-ytd-cell">{escape(normalize_text_display(qr.get(ytd_c, "-")) if ytd_c else "-")}</td></tr>')
    tbl.append("</tbody></table></div>")
    st.markdown("".join(tbl) + "</div>", unsafe_allow_html=True)


def _render_delivery_calendar_panel(schedule_records: list, events_by_date: dict, today_dt: date):
    st.markdown('<div class="ov-panel"><div class="ov-panel-head"><div class="ov-panel-title">Delivery Motor Plan Calendar</div><span class="badge-blue">Monthly View</span></div>', unsafe_allow_html=True)
    cur_y, cur_m = int(st.session_state["ov_cal_year"]), int(st.session_state["ov_cal_month"])
    cal_matrix = py_cal.Calendar(firstweekday=0).monthdatescalendar(cur_y, cur_m)
    html = ['<table class="cal-grid-table"><thead><tr><th>Mon</th><th>Tue</th><th>Wed</th><th>Thu</th><th>Fri</th><th>Sat</th><th>Sun</th></tr></thead><tbody>']
    for week in cal_matrix:
        html.append("<tr>")
        for d in week:
            cls = "cal-day-cell" + (" cal-muted" if d.month != cur_m else "") + (" cal-today" if d == today_dt else "")
            pills = "".join(f'<div class="cal-pill pill-{it["state"]}">{escape(it["pill_label"])}</div>' for it in events_by_date.get(d, [])[:2])
            html.append(f'<td class="{cls}"><div class="cal-day-num">{d.day}</div>{pills}</td>')
        html.append("</tr>")
    html.append("</tbody></table><div class='cal-legend-row'><span class='cal-leg-pill cal-leg-blue'>Upcoming = Blue</span><span class='cal-leg-pill cal-leg-red'>Crossed = Red</span><span class='cal-leg-pill cal-leg-green'>Completed = Green</span></div></div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def render_overall_dashboard_calendar_view(df_live: pd.DataFrame, lookups: dict):
    today_dt = date.today()
    st.session_state.setdefault("ov_cal_year", today_dt.year)
    st.session_state.setdefault("ov_cal_month", today_dt.month)
    del_col = next((c for c in df_live.columns if "delivery" in c and "date" in c), None) if not df_live.empty else None
    st_col = ("overall_status" if "overall_status" in df_live.columns else next((c for c in df_live.columns if "status" in c), None)) if not df_live.empty else None
    so_col = next((c for c in df_live.columns if "so_number" in c or "so_no" in c), None) if not df_live.empty else None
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
                rec = {"state": state, "pill_label": f"{r.get(so_col, '')} • {r.get(motor_col, '')}"}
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
    mode = st.radio("Dashboard Display Mode", ["Quality Objectives", "Delivery Calendar", "Both (Split View)"], horizontal=True, key="ov_mode")
    if mode == "Quality Objectives":
        _render_quality_objectives_panel(df_qo, qo_src)
    elif mode == "Delivery Calendar":
        _render_delivery_calendar_panel(recs, by_date, today_dt)
    else:
        c1, c2 = st.columns([5.2, 6.8])
        with c1:
            _render_quality_objectives_panel(df_qo, qo_src)
        with c2:
            _render_delivery_calendar_panel(recs, by_date, today_dt)


def _build_fishbone_svg(nc_no: str, problem: str, causes: dict) -> str:
    man_c = escape(causes.get("Man", "Operator skill / inspection gap"))
    mac_c = escape(causes.get("Machine", "Fixture / calibration drift"))
    mat_c = escape(causes.get("Material", "Incoming lot variation"))
    met_c = escape(causes.get("Method", "Standard work / SOP gap"))
    env_c = escape(causes.get("Environment", "Lighting / temp / dust"))
    mea_c = escape(causes.get("Measurement", "Gauge R&R / ring gauge check"))
    prob_txt = escape((problem or "Customer NC")[:44])
    return f"""
    <svg viewBox="0 0 960 360" width="100%" style="background:#ffffff;border:1px solid #cbd5e1;border-radius:8px;">
      <line x1="60" y1="180" x2="770" y2="180" stroke="#0f172a" stroke-width="4"/>
      <rect x="770" y="135" width="170" height="90" rx="8" fill="#1d4ed8"/>
      <text x="855" y="168" fill="#fff" font-size="12" font-weight="bold" text-anchor="middle">{escape(nc_no or "NC")}</text>
      <text x="855" y="192" fill="#e0f2fe" font-size="10" text-anchor="middle">{prob_txt}</text>
      <line x1="200" y1="55" x2="310" y2="180" stroke="#0284c7" stroke-width="3"/>
      <text x="200" y="45" fill="#0f172a" font-size="12" font-weight="bold" text-anchor="middle">Man: {man_c[:26]}</text>
      <line x1="410" y1="55" x2="520" y2="180" stroke="#0284c7" stroke-width="3"/>
      <text x="410" y="45" fill="#0f172a" font-size="12" font-weight="bold" text-anchor="middle">Machine: {mac_c[:26]}</text>
      <line x1="620" y1="55" x2="730" y2="180" stroke="#0284c7" stroke-width="3"/>
      <text x="620" y="45" fill="#0f172a" font-size="12" font-weight="bold" text-anchor="middle">Material: {mat_c[:26]}</text>
      <line x1="200" y1="305" x2="310" y2="180" stroke="#059669" stroke-width="3"/>
      <text x="200" y="325" fill="#0f172a" font-size="12" font-weight="bold" text-anchor="middle">Method: {met_c[:26]}</text>
      <line x1="410" y1="305" x2="520" y2="180" stroke="#059669" stroke-width="3"/>
      <text x="410" y="325" fill="#0f172a" font-size="12" font-weight="bold" text-anchor="middle">Env: {env_c[:26]}</text>
      <line x1="620" y1="305" x2="730" y2="180" stroke="#059669" stroke-width="3"/>
      <text x="620" y="325" fill="#0f172a" font-size="12" font-weight="bold" text-anchor="middle">Measure: {mea_c[:26]}</text>
    </svg>
    """


def render_customer_nc_register_page(lookups: dict):
    tab_name = "Customer NC Register"
    df_nc = load_local_df(tab_name, auto_pull_if_missing=True)
    total_nc = len(df_nc)
    nc_no_col = next((c for c in df_nc.columns if "nc_reg" in c or "reg_no" in c or "nc_no" in c), None) if not df_nc.empty else None
    cust_col = next((c for c in df_nc.columns if "customer" in c and "name" in c), None) if not df_nc.empty else None
    comp_col = next((c for c in df_nc.columns if "complaint" in c or "detail" in c), None) if not df_nc.empty else None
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
    nc_tabs = st.tabs(["NC Register & Cards", "7 QC Tools Suite"])
    with nc_tabs[0]:
        disp_nc = prepare_display_dataframe(df_nc, lookups, tab_name)
        if not disp_nc.empty and has_action("export"):
            st.download_button("Export NC Register (.xlsx)", data=dataframe_to_xlsx_bytes(disp_nc, "Customer_NC_Register"), file_name=f"Customer_NC_Register_{date.today()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.dataframe(style_erp_dataframe(disp_nc), use_container_width=True, hide_index=True, height=300)
        st.markdown('<div class="screen-heading">NC Detail Cards</div>', unsafe_allow_html=True)
        for idx, r in df_nc.iterrows():
            nc_id = normalize_text_display(r.get(nc_no_col, f"NC-{idx+1}")) if nc_no_col else f"NC-{idx+1}"
            c_name = normalize_text_display(r.get(cust_col, "-")) if cust_col else "-"
            comp = normalize_text_display(r.get(comp_col, "-")) if comp_col else "-"
            ca = normalize_text_display(r.get(ca_col, "")) if ca_col else ""
            badge = '<span class="badge-good">ACTION TAKEN</span>' if is_meaningful_shortage(ca) else '<span class="priority-badge">OPEN NC</span>'
            st.markdown(
                f'<div class="qc-card"><div class="qc-head"><div><b>{escape(nc_id)}</b> &bull; {escape(c_name)}</div>{badge}</div>'
                f'<div><b>Complaint:</b> {escape(comp)}</div>'
                f'<div style="margin-top:4px;"><b>Corrective Action:</b> {escape(ca or "Pending")}</div></div>',
                unsafe_allow_html=True,
            )
    with nc_tabs[1]:
        labels = [f"{normalize_text_display(r.get(nc_no_col, f'Row {i+1}'))} - {normalize_text_display(r.get(cust_col, ''))}" for i, r in df_nc.iterrows()]
        sel_i = st.selectbox("Select NC Record for 7 QC Analysis", range(len(labels)), format_func=lambda i: labels[i], key="qc_sel_nc")
        cur_r = df_nc.iloc[sel_i]
        cur_nc_no = normalize_text_display(cur_r.get(nc_no_col, f"NC-{sel_i+1}")) if nc_no_col else f"NC-{sel_i+1}"
        cur_comp = normalize_text_display(cur_r.get(comp_col, "")) if comp_col else ""
        t1, t2, t3, t4, t5, t6, t7 = st.tabs(["1. Pareto", "2. Fishbone", "3. 5-Why", "4. Check Sheet", "5. Histogram", "6. Control Chart", "7. Scatter"])
        with t1:
            base_col = comp_col or cust_col or df_nc.columns[0]
            vc = df_nc[base_col].astype(str).apply(normalize_text_display).value_counts().head(8)
            cum_pct = (vc.cumsum() / max(1, vc.sum())) * 100
            fig = go.Figure()
            fig.add_bar(x=vc.index.tolist(), y=vc.values.tolist(), name="Count", marker_color="#1d4ed8")
            fig.add_scatter(x=vc.index.tolist(), y=cum_pct.tolist(), name="Cumulative %", yaxis="y2", mode="lines+markers", marker_color="#dc2626")
            fig.update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 105]), height=320, title="Pareto Chart (80/20)")
            st.plotly_chart(fig, use_container_width=True)
        with t2:
            c_cols = st.columns(3)
            causes = {
                "Man": c_cols[0].text_input("Man", "Operator skill gap", key="fb_man"),
                "Machine": c_cols[1].text_input("Machine", "Test rig / fixture", key="fb_mac"),
                "Material": c_cols[2].text_input("Material", "Incoming lot / ring gauge", key="fb_mat"),
                "Method": c_cols[0].text_input("Method", "SOP / inspection step", key="fb_met"),
                "Environment": c_cols[1].text_input("Environment", "Shopfloor condition", key="fb_env"),
                "Measurement": c_cols[2].text_input("Measurement", "Gauge R&R verification", key="fb_mea"),
            }
            st.markdown(_build_fishbone_svg(cur_nc_no, cur_comp, causes), unsafe_allow_html=True)
        with t3:
            w1 = st.text_input("Why 1", cur_comp, key="w1")
            w2 = st.text_input("Why 2", "", key="w2")
            w3 = st.text_input("Why 3", "", key="w3")
            w4 = st.text_input("Why 4", "", key="w4")
            w5 = st.text_input("Why 5 (Root Cause)", "", key="w5")
            st.info(f"Root Cause Summary ({cur_nc_no}): {w5 or w3 or w1}")
        with t4:
            chk_df = pd.DataFrame({"Check Point": ["Sample Size", "Visual Check", "Dimension / OD", "Load Test", "CAPA Attached"], "Status": ["OK", "OK", "Check", "Check", "Pending"], "Remarks": ["", "", "", "", ""]})
            st.data_editor(chk_df, use_container_width=True, hide_index=True, key="qc_checksheet")
        with t5:
            raw_vals = st.text_input("Sample Measurements (comma separated)", "28.01, 28.02, 28.03, 28.01, 28.00, 28.02", key="qc_hist_vals")
            nums = [parse_float(x) for x in raw_vals.split(",") if parse_float(x) > 0]
            if nums:
                fig_h = go.Figure(go.Histogram(x=nums, nbinsx=6, marker_color="#0284c7"))
                fig_h.update_layout(height=280, title="Distribution Histogram")
                st.plotly_chart(fig_h, use_container_width=True)
        with t6:
            nums = [parse_float(x) for x in st.session_state.get("qc_hist_vals", "28.01,28.02,28.03,28.01,28.00,28.02").split(",") if parse_float(x) > 0]
            if len(nums) >= 2:
                mean_v = sum(nums) / len(nums)
                fig_c = go.Figure()
                fig_c.add_scatter(y=nums, mode="lines+markers", name="Sample", line=dict(color="#1d4ed8"))
                fig_c.add_hline(y=mean_v, line_dash="dash", line_color="#059669", annotation_text=f"Mean {mean_v:.3f}")
                fig_c.update_layout(height=280, title="X-bar Control Chart")
                st.plotly_chart(fig_c, use_container_width=True)
        with t7:
            x_vals = [parse_float(x) for x in st.text_input("X Series", "1,2,3,4,5,6", key="qc_sx").split(",")]
            y_vals = [parse_float(y) for y in st.text_input("Y Series", "28.01,28.02,28.03,28.01,28.00,28.02", key="qc_sy").split(",")]
            n_len = min(len(x_vals), len(y_vals))
            if n_len >= 2:
                fig_s = go.Figure(go.Scatter(x=x_vals[:n_len], y=y_vals[:n_len], mode="markers", marker=dict(size=10, color="#7c3aed")))
                fig_s.update_layout(height=280, title="Scatter Correlation")
                st.plotly_chart(fig_s, use_container_width=True)


def render_employee_permissions_page():
    if not has_action("manage_app"):
        st.error("Permission Denied.")
        return
    st.markdown('<div class="screen-heading">Employee Permissions</div>', unsafe_allow_html=True)
    users_db = st.session_state["users_db"]
    df_emp = load_local_df("Employee_Master", auto_pull_if_missing=True)
    emp_names = [normalize_text_display(x) for x in df_emp.iloc[:, 1].tolist()] if (not df_emp.empty and len(df_emp.columns) > 1) else []
    picked_emp = st.selectbox("Select Employee (Employee_Master)", [""] + sorted(set(emp_names))) if emp_names else ""
    with st.form("emp_perm_form"):
        c1, c2, c3 = st.columns(3)
        uname = c1.text_input("Username", value=re.sub(r"[^a-z0-9]+", "_", picked_emp.lower()).strip("_")).strip().lower()
        pwd = c2.text_input("Password (blank = keep)", type="password")
        role = c3.selectbox("Role", list(ROLE_PRESETS.keys()))
        depts = st.multiselect("Departments", ALL_DEPT_NAMES, default=ROLE_PRESETS[role]["departments"])
        pages = st.multiselect("Pages", ALL_PAGE_CODES, default=ROLE_PRESETS[role]["pages"])
        acts = [a for i, a in enumerate(ALL_ACTIONS) if st.columns(5)[i % 5].checkbox(a, value=(a in ROLE_PRESETS[role]["actions"]), key=f"act_{a}")]
        if st.form_submit_button("Save Permissions", type="primary") and uname:
            ex = users_db.get(uname, {})
            salt = ex.get("salt") or uuid.uuid4().hex[:12]
            pw_hash = _hash_password(pwd, salt) if pwd else ex.get("pw_hash") or _hash_password("Emp@2026", salt)
            users_db[uname] = {"emp_name": picked_emp or uname, "name": picked_emp or uname.title(), "role": role, "active": True, "salt": salt, "pw_hash": pw_hash, "departments": depts, "pages": pages, "actions": acts}
            log_audit("EMP_PERMISSIONS_SAVED", f"{uname} -> {role}")
            st.success("Saved.")
            st.rerun()
    st.dataframe(pd.DataFrame([{"Username": u, "Name": c.get("name"), "Role": c.get("role"), "Departments": ", ".join(c.get("departments", [])), "Actions": ", ".join(c.get("actions", []))} for u, c in users_db.items()]), use_container_width=True, hide_index=True)


def render_manage_app_console():
    if not has_action("manage_app"):
        st.error("Permission Denied.")
        return
    t1, t2, t3 = st.tabs(["Employee Permissions", "App & Sync", "Audit Log"])
    with t1:
        render_employee_permissions_page()
    with t2:
        if st.button("Clear Cache & Reload", type="primary"):
            st.cache_data.clear()
            st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
            st.rerun()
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
        if m in all_tabs:
            try:
                pull_sheet_to_store(m)
            except Exception:
                pass
    st.session_state["masters_initialized"] = True
lookups = build_reference_lookups()

allowed_depts = [d for d in ALL_DEPT_NAMES if any(can_access_page(d, p) for p in DEPARTMENTS[d])]
if st.session_state.get("active_dept") not in allowed_depts:
    st.session_state["active_dept"] = "Live Center" if "Live Center" in allowed_depts else allowed_depts[0]

qp = st.query_params
if qp.get("dept") in allowed_depts:
    st.session_state["active_dept"] = qp["dept"]
    avail = [p for p in DEPARTMENTS[qp["dept"]] if can_access_page(qp["dept"], p) and (p.startswith("__") or p in all_tabs)]
    if qp.get("page") in avail:
        st.session_state[f"active_page_{qp['dept']}"] = qp["page"]
    for k in ("dept", "page"):
        if k in st.query_params:
            del st.query_params[k]

selected_dept = st.session_state["active_dept"]
dept_pages = [p for p in DEPARTMENTS[selected_dept] if can_access_page(selected_dept, p) and (p.startswith("__") or p in all_tabs)] or ["__DASHBOARD__"]
p_key = f"active_page_{selected_dept}"
if st.session_state.get(p_key) not in dept_pages:
    st.session_state[p_key] = dept_pages[0]
selected_page = st.session_state[p_key]
screen_label = PAGE_LABELS.get(selected_page, selected_page.replace("_", " "))

hb1, hb2 = st.columns([5.2, 1.3])
hb1.markdown(f'<div class="erp-banner"><div class="erp-banner-title">KALPANA SUPER ERP</div><div class="erp-banner-sub">{escape(current_user["name"])} ({escape(current_user["role"])}) &bull; {COMPANY_NAME} &bull; {COMPANY_SINCE}</div></div>', unsafe_allow_html=True)
hb2.markdown("<div style='padding-top:8px;'></div>", unsafe_allow_html=True)
if hb2.button("Logout", key="logout_btn", use_container_width=True):
    log_audit("LOGOUT", "Signed out")
    st.session_state["auth_user"] = None
    if "auth" in st.query_params:
        del st.query_params["auth"]
    st.rerun()

auth_tok = quote(str(st.query_params.get("auth", "") or ""))
menu = ['<div class="freedom-menubar">']
for d_name in allowed_depts:
    d_pages = [p for p in DEPARTMENTS[d_name] if can_access_page(d_name, p) and (p.startswith("__") or p in all_tabs)]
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
tb1, tb2, tb3, tb4, tb5 = st.columns([2.6, 0.9, 0.9, 1.0, 1.2])
tb1.markdown(f'<div class="erp-screen-title">{escape(selected_dept)} &#10140; {escape(screen_label)}</div>', unsafe_allow_html=True)
if has_action("add") and not selected_page.startswith("__") and tb2.button("+ New", key="tb_new", type="primary", use_container_width=True):
    st.session_state["quick_action_mode"] = "add"
    st.rerun()
if has_action("edit") and not selected_page.startswith("__") and tb3.button("Edit", key="tb_edit", use_container_width=True):
    st.session_state["quick_action_mode"] = "edit"
    st.rerun()
if tb4.button("Refresh", key="tb_ref", use_container_width=True):
    st.session_state["masters_initialized"] = False
    if not selected_page.startswith("__"):
        pull_sheet_to_store(selected_page, force_refresh=True)
    else:
        st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
    st.rerun()
live_sync = tb5.toggle("Auto-Sync", value=False, disabled=not has_action("auto_sync"), key="top_live_sync")
st.markdown("</div>", unsafe_allow_html=True)

if selected_page == "__MANAGE_APP__":
    render_manage_app_console()
elif selected_page == "__EMPLOYEE_PERMISSIONS__":
    render_employee_permissions_page()
elif selected_page == "__OVERALL_DASHBOARD__":
    render_overall_dashboard_calendar_view(apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups), lookups)
elif selected_page == "__DASHBOARD__":
    df_live_raw = attach_delivery_category_column(apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups), "cust_delivery_date")
    df_live = _filter_live_sale_orders_open_partial_pending(df_live_raw)

    cust_col = next((c for c in df_live.columns if "customer" in c and "name" in c), None) if not df_live.empty else None
    cust_options = ["ALL CUSTOMERS"] + (sorted({normalize_text_display(x) for x in df_live[cust_col] if normalize_text_display(x)}, key=str.lower) if cust_col else [])
    fc1, fc2, fc3 = st.columns([2.4, 1.5, 1.5])
    sel_customer = fc1.selectbox("Customer Wise Filter (Partial / Open / Pending SOs)", cust_options, key="live_so_cust_filter")
    status_filter = fc2.selectbox("Status Filter", ["ALL (Partial / Open / Pending)", "PARTIAL", "OPEN", "PENDING"], key="live_so_status_filter")
    sh_only = fc3.checkbox("Only Shortage SOs", value=False, key="live_so_shortage_only")

    df_view = df_live.copy()
    if not df_view.empty:
        if cust_col and sel_customer != "ALL CUSTOMERS":
            df_view = df_view[df_view[cust_col].apply(normalize_text_display) == sel_customer]
        st_cols = [c for c in df_view.columns if "status" in str(c).lower()]
        if status_filter != "ALL (Partial / Open / Pending)" and st_cols:
            df_view = df_view[df_view.apply(lambda r: any(status_filter in normalize_text_display(r.get(c, "")).upper() for c in st_cols), axis=1)]
        sh_col_chk = next((c for c in df_view.columns if "shortage" in c and "item" in c), None)
        if sh_only and sh_col_chk:
            df_view = df_view[df_view[sh_col_chk].apply(is_meaningful_shortage)]

    total_lines = len(df_view)
    unique_sos = df_view["so_number"].nunique() if (not df_view.empty and "so_number" in df_view.columns) else total_lines
    sh_col = next((c for c in df_view.columns if "shortage" in c and "item" in c), None)
    sh_items = sum(len(split_shortage_entries(v)) for v in df_view[sh_col].tolist()) if sh_col else 0
    sh_nos = sum(q for v in df_view[sh_col].tolist() for _, q in split_shortage_entries(v)) if sh_col else 0.0
    crossed = int((df_view["_del_cat_code"] == "CROSSED").sum()) if "_del_cat_code" in df_view.columns else 0
    cr_pct = round((crossed / total_lines) * 100, 1) if total_lines else 0.0
    sh_pct = round((sum(1 for v in df_view[sh_col].tolist() if is_meaningful_shortage(v)) / total_lines) * 100, 1) if (sh_col and total_lines) else 0.0

    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Active Sale Orders (Open/Partial/Pending)</div><div class="kpi-val">{total_lines}</div><div class="kpi-detail">Total Lines: {total_lines} &bull; {unique_sos} SOs</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Current Shortage</div><div class="kpi-val">{int(sh_items)}</div><div class="kpi-detail">Order Shortage: {sh_pct}%</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Total Shortage Nos</div><div class="kpi-val">{int(round(sh_nos))}</div><div class="kpi-detail">Total Shortage Items Qty ({int(sh_items)} items)</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Past Delivery Dates</div><div class="kpi-val">{crossed} / {total_lines} ({cr_pct}%)</div><div class="kpi-detail">Crossed: {crossed} of {total_lines} lines</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    render_color_legend()

    disp = prepare_display_dataframe(df_view.drop(columns=["_del_cat_code"], errors="ignore"), lookups, "Live_Tracking")
    if not disp.empty:
        hidden_cols = st.multiselect("Hide Columns (Optional)", list(disp.columns), default=[], key="live_so_hide_cols")
        if hidden_cols:
            disp = disp.drop(columns=hidden_cols, errors="ignore")
        if has_action("export"):
            st.download_button("Export Filtered Sale Orders (.xlsx)", data=dataframe_to_xlsx_bytes(disp, screen_label), file_name=f"Live_Sale_Orders_{sel_customer.replace(' ', '_')}_{date.today()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=420)

    st.markdown('<div class="screen-heading">Pending / Open / Partial SO — Shortage Material Requirement</div>', unsafe_allow_html=True)
    df_short_mat = _build_pending_so_shortage_materials_df(df_view, lookups)
    if not df_short_mat.empty:
        if has_action("export"):
            st.download_button("Export Shortage Materials (.xlsx)", data=dataframe_to_xlsx_bytes(df_short_mat, "Shortage_Materials"), file_name=f"Pending_SO_Shortage_Materials_{date.today()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_short_mat_xlsx")
        st.dataframe(style_erp_dataframe(df_short_mat), use_container_width=True, hide_index=True, height=280)
    else:
        st.info("No shortage materials found for the selected Partial / Open / Pending Sale Orders.")

elif selected_page == "Customer NC Register":
    render_customer_nc_register_page(lookups)
else:
    df = load_local_df(selected_page)
    render_colorful_screen_dashboard(df, selected_page, lookups)
    render_color_legend()
    tabs, headers = render_add_edit_tabs(selected_page, df, lookups)
    with tabs[0]:
        disp = prepare_display_dataframe(df, lookups, selected_page)
        c1, c2 = st.columns([4.5, 1.5])
        q = c1.text_input("Search", key=f"q_{selected_page}")
        if q.strip() and not disp.empty:
            ql = q.strip().lower()
            mask = pd.Series(False, index=disp.index)
            for col in disp.columns:
                mask = mask | disp[col].astype(str).str.lower().str.contains(ql, na=False, regex=False)
            disp = disp[mask]
        if not disp.empty:
            hide_c = st.multiselect("Hide Columns", list(disp.columns), default=[], key=f"hide_{selected_page}")
            if hide_c:
                disp = disp.drop(columns=hide_c, errors="ignore")
        if not disp.empty and has_action("export"):
            c2.download_button("Export Excel (.xlsx)", data=dataframe_to_xlsx_bytes(disp, screen_label), file_name=f"{screen_label}_{date.today()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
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
                    st.success("Saved.")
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
                    st.success("Updated.")
                    st.rerun()
            if has_action("delete") and b2.button("Delete Entry", key=f"del_{selected_page}"):
                r = push_row_to_google(selected_page, "delete", {}, row_number=int(row_idx) + 2)
                if r.get("ok"):
                    pull_sheet_to_store(selected_page, force_refresh=True)
                    st.success("Deleted.")
                    st.rerun()

if live_sync and has_action("auto_sync"):
    time.sleep(AUTO_SYNC_SECONDS)
    st.rerun()
