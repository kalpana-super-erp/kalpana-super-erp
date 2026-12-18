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
    [data-testid="stHeader"] {
        background: transparent !important;
        height: 0px !important;
        min-height: 0px !important;
    }
    [data-testid="stToolbar"], [data-testid="stDecoration"] {
        display: none !important;
    }

    .block-container {
        padding-top: 0.45rem !important;
        padding-bottom: 1.4rem !important;
        max-width: 99.5% !important;
        font-size: 0.82rem !important;
    }

    .erp-banner {
        background: linear-gradient(90deg, #091e3a 0%, #163a70 55%, #0284c7 100%);
        color: #ffffff;
        padding: 9px 15px;
        border-radius: 7px;
        margin-bottom: 7px;
        border-bottom: 3px solid #38bdf8;
        box-shadow: 0 3px 10px rgba(9, 30, 58, 0.22);
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 6px;
    }
    .erp-banner-title {
        font-size: 1.05rem;
        font-weight: 800;
        letter-spacing: 0.5px;
        color: #ffffff;
    }
    .erp-banner-sub {
        font-size: 0.72rem;
        color: #e0f2fe;
        font-weight: 500;
    }

    .freedom-menubar {
        position: relative;
        z-index: 999;
        background: linear-gradient(180deg, #f8fafc 0%, #e2e8f0 100%);
        border: 1px solid #94a3b8;
        border-left: 4px solid #1d4ed8;
        border-radius: 6px;
        padding: 4px 8px;
        margin-bottom: 8px;
        display: flex;
        flex-wrap: wrap;
        gap: 4px;
    }
    .dept-hover-item {
        position: relative;
        display: inline-block;
    }
    .dept-trigger {
        display: inline-block;
        padding: 5px 10px;
        font-size: 0.75rem;
        font-weight: 700;
        color: #0f172a;
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 4px;
        cursor: pointer;
        user-select: none;
        transition: all 0.15s ease;
    }
    .dept-trigger.active-dept {
        background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%);
        color: #ffffff;
        border-color: #1d4ed8;
    }
    .dept-hover-item:hover .dept-trigger {
        background: linear-gradient(135deg, #0f766e 0%, #0284c7 100%);
        color: #ffffff;
        border-color: #0f766e;
    }
    .dept-submenu {
        display: none;
        position: absolute;
        top: 100%;
        left: 0;
        min-width: 245px;
        max-height: 360px;
        overflow-y: auto;
        background: #ffffff;
        border: 1px solid #64748b;
        border-top: 3px solid #0284c7;
        border-radius: 0 6px 6px 6px;
        box-shadow: 0 10px 24px rgba(15, 23, 42, 0.20);
        z-index: 1000;
        padding: 4px 0;
    }
    .dept-hover-item:hover .dept-submenu {
        display: block;
    }
    .dept-sublink {
        display: block;
        padding: 6px 12px;
        font-size: 0.74rem;
        font-weight: 600;
        color: #1e293b !important;
        text-decoration: none !important;
        border-bottom: 1px solid #f1f5f9;
        transition: background 0.12s ease;
    }
    .dept-sublink:last-child { border-bottom: none; }
    .dept-sublink:hover {
        background: #e0f2fe;
        color: #0369a1 !important;
        padding-left: 15px;
    }
    .dept-sublink.active-page {
        background: #dbeafe;
        color: #1d4ed8 !important;
        font-weight: 700;
    }

    .erp-toolbar {
        background: linear-gradient(180deg, #eff6ff 0%, #dbeafe 100%);
        border: 1px solid #93c5fd;
        border-left: 4px solid #0284c7;
        border-radius: 6px;
        padding: 5px 10px;
        margin: 6px 0 8px 0;
    }
    .erp-screen-title {
        font-size: 0.84rem;
        font-weight: 700;
        color: #0f172a;
        text-transform: uppercase;
        letter-spacing: 0.3px;
        padding-top: 6px;
    }

    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 8px;
        margin: 6px 0 6px 0;
    }
    .kpi-card {
        border-radius: 7px;
        padding: 9px 12px;
        color: #ffffff;
        box-shadow: 0 3px 8px rgba(15, 23, 42, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.25);
    }
    .kpi-blue { background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%); }
    .kpi-crimson { background: linear-gradient(135deg, #b91c1c 0%, #e11d48 100%); }
    .kpi-emerald { background: linear-gradient(135deg, #047857 0%, #10b981 100%); }
    .kpi-amber { background: linear-gradient(135deg, #b45309 0%, #f59e0b 100%); }
    .kpi-purple { background: linear-gradient(135deg, #6d28d9 0%, #a855f7 100%); }
    .kpi-label { font-size: 0.66rem; text-transform: uppercase; letter-spacing: 0.45px; font-weight: 800; opacity: 0.96; }
    .kpi-val { font-size: 1.18rem; font-weight: 900; margin: 2px 0; line-height: 1.15; }
    .kpi-detail { font-size: 0.68rem; font-weight: 600; opacity: 0.96; }

    .highlights-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        background: linear-gradient(90deg, #f0f9ff 0%, #fefce8 50%, #fdf2f8 100%);
        border: 1px solid #bae6fd;
        border-left: 4px solid #0ea5e9;
        border-radius: 6px;
        padding: 7px 11px;
        margin: 6px 0 8px 0;
        font-size: 0.74rem;
        color: #0f172a;
    }
    .hl-pill {
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 999px;
        padding: 3px 10px;
        font-weight: 700;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06);
    }
    .hl-pill.alert-pill { background: #fee2e2; border-color: #fca5a5; color: #991b1b; }
    .hl-pill.ok-pill { background: #dcfce7; border-color: #86efac; color: #166534; }

    .screen-heading {
        font-size: 0.85rem;
        font-weight: 800;
        color: #1e3a8a;
        border-left: 4px solid #2563eb;
        background: #f8fafc;
        padding: 5px 10px;
        border-radius: 0 5px 5px 0;
        margin: 10px 0 6px 0;
    }

    .color-legend {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 10px;
        background: #f8fafc;
        border: 1px solid #cbd5e1;
        border-radius: 6px;
        padding: 6px 10px;
        margin: 4px 0 8px 0;
        font-size: 0.72rem;
        font-weight: 600;
        color: #1e293b;
    }
    .legend-title { font-weight: 800; color: #0f172a; margin-right: 4px; }
    .legend-item { display: inline-flex; align-items: center; gap: 5px; }
    .legend-swatch { width: 14px; height: 14px; border-radius: 3px; border: 1px solid rgba(15, 23, 42, 0.25); display: inline-block; }
    .sw-crossed { background: #fee2e2; }
    .sw-7days { background: #fef3c7; }
    .sw-upcoming { background: #dbeafe; }
    .sw-id { background: #e0f2fe; }
    .sw-code { background: #dcfce7; }
    .sw-shortage { background: #fee2e2; }

    .ov-panel {
        background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%);
        border: 1px solid #cbd5e1;
        border-radius: 9px;
        padding: 10px 12px;
        margin-bottom: 10px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
    }
    .ov-panel-head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 6px;
        padding-bottom: 6px;
        margin-bottom: 8px;
        border-bottom: 2px solid #e2e8f0;
    }
    .ov-panel-title { font-size: 0.90rem; font-weight: 900; color: #0f172a; }

    .appsheet-obj-table { width: 100%; border-collapse: collapse; margin-top: 4px; background: #ffffff; }
    .appsheet-obj-table th {
        background: linear-gradient(180deg, #0f172a 0%, #1e3a8a 100%);
        color: #ffffff; font-size: 0.70rem; font-weight: 800; padding: 6px 6px; border: 1px solid #cbd5e1; text-align: left;
    }
    .appsheet-obj-table td { border: 1px solid #cbd5e1; padding: 5px 6px; font-size: 0.71rem; font-weight: 600; color: #0f172a; vertical-align: middle; }
    .obj-dept-banner td { background: linear-gradient(90deg, #e0f2fe 0%, #eff6ff 100%) !important; color: #0c4a6e !important; font-weight: 900 !important; font-size: 0.74rem !important; padding: 6px 8px !important; }
    .obj-task-cell { background: #f8fafc; font-weight: 800 !important; color: #0f172a !important; }
    .obj-target-cell { background: #fefce8; color: #78350f !important; font-weight: 700 !important; }
    .obj-num-cell { text-align: center !important; background: #f1f5f9; color: #1e293b !important; font-weight: 700 !important; }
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
    .cal-pill { font-size: 0.62rem; font-weight: 700; padding: 2px 4px; border-radius: 3px; margin-bottom: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; line-height: 1.25; }
    .cal-pill.pill-upcoming { background: #2563eb; color: #ffffff; }
    .cal-pill.pill-crossed { background: #dc2626; color: #ffffff; }
    .cal-pill.pill-completed { background: #059669; color: #ffffff; }
    .cal-more-txt { font-size: 0.62rem; font-weight: 700; color: #475569; }
    .cal-legend-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; align-items: center; }
    .cal-leg-pill { padding: 3px 10px; border-radius: 6px; font-size: 0.70rem; font-weight: 800; }
    .cal-leg-blue { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; }
    .cal-leg-red { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
    .cal-leg-green { background: #dcfce7; color: #166534; border: 1px solid #86efac; }

    .live-detail-card {
        background: linear-gradient(135deg, #ffffff 0%, #eff6ff 55%, #fefce8 100%);
        border: 2px solid #2563eb; border-left: 7px solid #1d4ed8; border-radius: 10px; padding: 12px 14px; margin: 8px 0 12px 0;
    }
    .live-detail-card.card-crossed { background: linear-gradient(135deg, #ffffff 0%, #fef2f2 60%, #fee2e2 100%); border-color: #dc2626; border-left-color: #b91c1c; }
    .live-detail-card.card-7days { background: linear-gradient(135deg, #ffffff 0%, #fffbeb 60%, #fef3c7 100%); border-color: #d97706; border-left-color: #b45309; }
    .live-detail-card.card-upcoming { background: linear-gradient(135deg, #ffffff 0%, #eff6ff 60%, #dbeafe 100%); border-color: #2563eb; border-left-color: #1d4ed8; }
    .live-detail-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; padding-bottom: 8px; margin-bottom: 10px; border-bottom: 2px solid #bfdbfe; }
    .live-detail-title { font-size: 0.98rem; font-weight: 900; color: #0f172a; }
    .live-detail-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
    .detail-box { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 7px; padding: 7px 10px; }
    .detail-box.box-alert { background: #fef2f2; border-color: #f87171; }
    .detail-box.box-ok { background: #ecfdf5; border-color: #34d399; }
    .detail-box.box-info { background: #eff6ff; border-color: #60a5fa; }
    .detail-box.box-amber { background: #fffbeb; border-color: #fbbf24; }
    .detail-k { font-size: 0.65rem; font-weight: 800; text-transform: uppercase; color: #475569; }
    .detail-v { font-size: 0.82rem; font-weight: 700; color: #0f172a; margin-top: 2px; white-space: pre-line; word-break: break-word; }

    .perf-row-card { background: linear-gradient(90deg, #ffffff 0%, #f8fafc 100%); border: 1px solid #cbd5e1; border-left: 5px solid #2563eb; border-radius: 8px; padding: 8px 12px; margin-bottom: 6px; }
    .perf-row-card.good-card { border-left-color: #10b981; background: linear-gradient(90deg, #ffffff 0%, #ecfdf5 100%); }
    .perf-row-card.bad-card { border-left-color: #ef4444; background: linear-gradient(90deg, #ffffff 0%, #fef2f2 100%); }
    .badge-good { background: #dcfce7; color: #166534; border: 1px solid #86efac; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .badge-bad { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .badge-warn { background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .badge-blue { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }

    .qo-card { background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%); border: 1px solid #cbd5e1; border-left: 6px solid #0284c7; border-radius: 8px; padding: 8px 10px; margin-bottom: 6px; }
    .qo-card.qo-good { border-left-color: #059669; background: linear-gradient(135deg, #ffffff 0%, #ecfdf5 100%); }
    .qo-card.qo-bad { border-left-color: #dc2626; background: linear-gradient(135deg, #ffffff 0%, #fef2f2 100%); }

    .qc-card { background: #ffffff; border: 1px solid #dce5ef; border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; box-shadow: 0 1px 4px rgba(15, 23, 42, 0.06); }
    .qc-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; border-bottom: 1px solid #eef2f6; padding-bottom: 7px; margin-bottom: 9px; }
    .priority-badge { background: #d62839; color: #fff; padding: 2px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 800; }

    .login-box { max-width: 460px; margin: 28px auto; background: #ffffff; border: 1px solid #cbd5e1; border-top: 5px solid #1d4ed8; border-radius: 12px; padding: 22px 24px; box-shadow: 0 10px 25px rgba(15, 23, 42, 0.10); }

    [data-testid="stDataFrame"] td, [data-testid="stDataFrame"] th { white-space: normal !important; word-wrap: break-word !important; overflow-wrap: anywhere !important; line-height: 1.35 !important; }
    button[kind="primary"], button[kind="secondary"], .stDownloadButton > button { min-height: 34px !important; padding: 0.24rem 0.55rem !important; font-size: 0.76rem !important; border-radius: 5px !important; font-weight: 700 !important; }
    @media (max-width: 768px) {
        .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
        .live-detail-grid { grid-template-columns: 1fr; gap: 6px; }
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

    st.markdown('<div class="erp-banner"><div class="erp-banner-title">KALPANA SUPER ERP</div><div class="erp-banner-sub">Single Sign-In &bull; Stay Signed In &bull; RBAC</div></div>', unsafe_allow_html=True)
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


def resolve_item_code_and_part_name(raw_code: str, raw_name: str, lookups: dict):
    code_to_part = (lookups or {}).get("item_key_to_code", {})
    code_to_name = (lookups or {}).get("code_to_name", {})
    key_to_name = (lookups or {}).get("item_key_to_name", {})

    c_disp = normalize_text_display(raw_code)
    n_disp = normalize_text_display(raw_name)

    if _looks_like_hex_id(c_disp) and normalize_text_key(c_disp) in code_to_part:
        c_disp = code_to_part[normalize_text_key(c_disp)]
    elif normalize_text_key(c_disp) in code_to_part:
        c_disp = code_to_part[normalize_text_key(c_disp)]

    if _looks_like_hex_id(n_disp):
        n_disp = ""

    if not n_disp or normalize_text_key(n_disp) == normalize_text_key(c_disp) or normalize_text_key(n_disp) in key_to_name:
        nk = normalize_text_key(n_disp)
        ck = normalize_text_key(c_disp)
        if nk and nk in key_to_name and not _looks_like_hex_id(key_to_name[nk]):
            n_disp = key_to_name[nk]
        elif c_disp in code_to_name and code_to_name[c_disp] and not _looks_like_hex_id(code_to_name[c_disp]):
            n_disp = code_to_name[c_disp]
        elif ck in code_to_name and code_to_name[ck] and not _looks_like_hex_id(code_to_name[ck]):
            n_disp = code_to_name[ck]
        elif ck in key_to_name and key_to_name[ck] and not _looks_like_hex_id(key_to_name[ck]):
            n_disp = key_to_name[ck]
        elif normalize_text_key(raw_code) in key_to_name and not _looks_like_hex_id(key_to_name[normalize_text_key(raw_code)]):
            n_disp = key_to_name[normalize_text_key(raw_code)]
        else:
            n_disp = ""

    return c_disp or "-", n_disp or "-"


def apply_customer_name_mapping(df: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    if df.empty or not lookups:
        return df
    code_to_cust = lookups.get("customer_code_to_name", {})
    if not code_to_cust:
        return df
    out = df.copy()
    for col in out.columns:
        cl = str(col).lower()
        if "customer" in cl and "name" in cl:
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
    s = normalize_text_display(val).upper()
    return s not in ("", "-", "NONE", "0", "0.0", "NAN", "NA", "NIL")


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
    m_end = re.search(r"(?:[-–:]|\s)\s*(\d+(?:\.\d+)?)\s*\)?\s*$", s)
    if m_end:
        try:
            return float(m_end.group(1))
        except ValueError:
            pass
    return 0.0


def split_shortage_entries(raw_shortage: str):
    txt = str(raw_shortage or "").strip()
    if not is_meaningful_shortage(txt):
        return []
    parts = [normalize_text_display(p) for p in re.split(r"[\r\n]+|\s*;\s*|\s*\|\s*", txt) if normalize_text_display(p)]
    return [(part, extract_nos_from_text(part)) for part in parts]


def build_individual_shortage_df(df_source: pd.DataFrame, cust_col: str, so_col: str, sh_col: str, lookups: dict = None) -> pd.DataFrame:
    if df_source.empty or not sh_col:
        return pd.DataFrame(columns=["id", "customer_name", "so_number", "motor_name", "shortage_item", "shortage_qty_nos", "cust_delivery_date", "shortage_updated_by"])
    code_to_cust = (lookups or {}).get("customer_code_to_name", {})
    rows, seq = [], 1
    for _, r in df_source.iterrows():
        entries = split_shortage_entries(r.get(sh_col, ""))
        if not entries:
            continue
        raw_c = normalize_text_display(r.get(cust_col, "")) if cust_col else "-"
        c_disp = code_to_cust.get(normalize_text_key(raw_c), raw_c) if raw_c and raw_c != "-" else "-"
        so_disp = normalize_text_display(r.get(so_col, "")) if so_col else "-"
        motor_disp = normalize_text_display(r.get("motor_name", ""))
        del_disp = normalize_text_display(r.get("cust_delivery_date", ""))
        upd_disp = normalize_text_display(r.get("shortage_updated_by", ""))
        for item_txt, qty_num in entries:
            c_part, n_part = resolve_item_code_and_part_name(item_txt, item_txt, lookups)
            resolved_item = f"{c_part} - {n_part}" if (c_part != "-" and n_part != "-") else (c_part if c_part != "-" else n_part)
            rows.append({
                "id": str(seq), "customer_name": c_disp, "so_number": so_disp, "motor_name": motor_disp,
                "shortage_item": resolved_item, "shortage_qty_nos": f"{qty_num:g}" if qty_num > 0 else "-",
                "cust_delivery_date": del_disp, "shortage_updated_by": upd_disp,
            })
            seq += 1
    return pd.DataFrame(rows)


def _pick_first_non_empty_col(df: pd.DataFrame, candidates: list):
    if df is None or df.empty:
        return None
    for cand in candidates:
        if cand in df.columns and df[cand].apply(lambda x: normalize_text_display(x) not in ("", "-", "NAN", "NONE")).any():
            return cand
    return next((c for c in candidates if c in df.columns), None)


def _extract_field_from_row(row_obj, candidates: list) -> str:
    if row_obj is None:
        return ""
    for c in candidates:
        if c in row_obj.index:
            val = normalize_text_display(row_obj.get(c, ""))
            if val and val != "-":
                return val
    return ""


def _extract_datetime_from_row(row_obj, work_df: pd.DataFrame) -> str:
    if row_obj is None or work_df is None or work_df.empty:
        return ""
    dt_candidates = [c for c in work_df.columns if any(k in c for k in ("date_time", "datetime", "timestamp", "created_at", "date", "time"))]
    return _extract_field_from_row(row_obj, dt_candidates)


def build_shortage_single_row_by_row_df(df_master: pd.DataFrame, df_items: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    if df_items.empty:
        if df_master.empty:
            return pd.DataFrame()
        out_m = df_master.drop(columns=["synced_at"], errors="ignore").copy()
        out_m["id"] = [str(i + 1) for i in range(len(out_m))]
        return out_m
    i_work = df_items.drop(columns=["synced_at"], errors="ignore").copy()
    m_work = df_master.drop(columns=["synced_at"], errors="ignore").copy() if not df_master.empty else pd.DataFrame()
    m_by_key, default_m_so, default_m_dt, default_m_by = {}, "", "", ""
    if not m_work.empty:
        so_candidates_m = [c for c in m_work.columns if any(k in c for k in ("so_number", "so_no", "sale_order", "order_no", "so_id"))]
        by_candidates_m = [c for c in m_work.columns if any(k in c for k in ("created_by", "updated_by", "user", "email", "author", "by"))]
        m_key_cols = [c for c in m_work.columns if c != "id" and any(k in c for k in ("shortage", "master", "_id", "key", "ref"))] or [c for c in m_work.columns if c != "id"]
        for m_idx, mr in m_work.iterrows():
            default_m_so = default_m_so or _extract_field_from_row(mr, so_candidates_m)
            default_m_dt = default_m_dt or _extract_datetime_from_row(mr, m_work)
            default_m_by = default_m_by or _extract_field_from_row(mr, by_candidates_m)
            for kc in m_key_cols:
                kv = normalize_text_key(mr.get(kc, ""))
                if kv and kv not in m_by_key:
                    m_by_key[kv] = mr
            m_by_key.setdefault(normalize_text_key(mr.get("id", "")), mr)
            m_by_key.setdefault(normalize_text_key(m_idx + 1), mr)
    else:
        so_candidates_m, by_candidates_m = [], []

    ref_col_i = _pick_first_non_empty_col(i_work, [c for c in i_work.columns if any(k in c for k in ("shortage", "master", "_id", "key", "ref"))])
    so_candidates_i = [c for c in i_work.columns if any(k in c for k in ("so_number", "so_no", "sale_order", "order_no", "so_id"))]
    by_candidates_i = [c for c in i_work.columns if any(k in c for k in ("created_by", "updated_by", "user", "email", "author", "by"))]
    code_col_i = next((c for c in i_work.columns if any(k in c for k in ("part_number", "part_no", "item_code", "material_code")) or ("item" in c and "code" in c)), None)
    name_col_i = next((c for c in i_work.columns if any(k in c for k in ("item_name", "shortage_item", "part_name", "material_name", "desc")) or ("item" in c and "name" in c)), None)
    qty_col_i = next((c for c in i_work.columns if any(k in c for k in ("qty", "nos", "quantity"))), None)
    uom_col_i = next((c for c in i_work.columns if any(k in c for k in ("uom", "unit"))), None)

    rows, seq = [], 1
    for _, ir in i_work.iterrows():
        ref_val = normalize_text_display(ir.get(ref_col_i, "")) if ref_col_i else ""
        matched_m = m_by_key.get(normalize_text_key(ref_val)) if ref_val else None
        raw_c = normalize_text_display(ir.get(code_col_i, "")) if code_col_i else ""
        raw_n = normalize_text_display(ir.get(name_col_i, "")) if name_col_i else ""
        c_part, n_part = resolve_item_code_and_part_name(raw_c, raw_n, lookups)
        so_val = _extract_field_from_row(ir, so_candidates_i) or _extract_field_from_row(matched_m, so_candidates_m) or default_m_so
        q_num = parse_float(ir.get(qty_col_i, 0)) if qty_col_i else 0.0
        rows.append({
            "id": str(seq), "shortage_master_id": ref_val or "-", "so_number": so_val or "-",
            "item_code": c_part, "item_name": n_part,
            "qty": f"{q_num:g}" if q_num > 0 else (normalize_text_display(ir.get(qty_col_i, "-")) if qty_col_i else "-"),
            "uom": (normalize_text_display(ir.get(uom_col_i, "NOS")) if uom_col_i else "NOS") or "NOS",
            "date_time": _extract_datetime_from_row(ir, i_work) or _extract_datetime_from_row(matched_m, m_work) or default_m_dt or "-",
            "created_by": _extract_field_from_row(ir, by_candidates_i) or _extract_field_from_row(matched_m, by_candidates_m) or default_m_by or "-",
        })
        seq += 1
    return pd.DataFrame(rows)


def _col_letter(col_idx_1based: int) -> str:
    letters, n = "", col_idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def dataframe_to_xlsx_bytes(df: pd.DataFrame, sheet_name: str = "Export") -> bytes:
    if df.empty:
        df = pd.DataFrame({"Info": ["No records"]})
    try:
        buf_io = io.BytesIO()
        with pd.ExcelWriter(buf_io, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
        return buf_io.getvalue()
    except Exception:
        pass
    safe_sheet = re.sub(r"[\\/*?:\[\]]", "_", sheet_name)[:31] or "Sheet1"
    cols = list(df.columns)
    last_col = _col_letter(max(1, len(cols)))
    sheet_rows_xml = ["<row r='1'>" + "".join(f"<c r='{_col_letter(i + 1)}1' t='inlineStr'><is><t>{escape(str(c))}</t></is></c>" for i, c in enumerate(cols)) + "</row>"]
    for r_i, (_, row) in enumerate(df.iterrows(), start=2):
        sheet_rows_xml.append(f"<row r='{r_i}'>" + "".join(f"<c r='{_col_letter(i + 1)}{r_i}' t='inlineStr'><is><t>{escape(str(row[c] or ''))}</t></is></c>" for i, c in enumerate(cols)) + "</row>")
    sheet_xml = f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><dimension ref="A1:{last_col}{len(df) + 1}"/><sheetData>{"".join(sheet_rows_xml)}</sheetData></worksheet>'
    wb_xml = f'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="{escape(safe_sheet)}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    wb_rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
    root_rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    ct_xml = '<Types xmlns="http://schemas.openxmlformats.org/package/types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
    mem_zip = io.BytesIO()
    with zipfile.ZipFile(mem_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct_xml)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return mem_zip.getvalue()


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


def get_financial_year_suffix(ref_date: date = None) -> str:
    d = ref_date or date.today()
    return f"{d.year % 100:02d}-{(d.year + 1) % 100:02d}" if d.month >= 4 else f"{(d.year - 1) % 100:02d}-{d.year % 100:02d}"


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
        has_shortage = False
        row_cat = ""
        for col_name, val in row.items():
            c_low = str(col_name).lower()
            s_val = str(val).strip().upper()
            if "shortage" in c_low and is_meaningful_shortage(val):
                has_shortage = True
            if "delivery category" in c_low or "delivery_bucket" in c_low:
                if "DATE CROSSED" in s_val:
                    row_cat = "CROSSED"
                elif "WITHIN 7 DAYS" in s_val:
                    row_cat = "WITHIN_7_DAYS"
                elif "UPCOMING" in s_val:
                    row_cat = "UPCOMING"
        for i, (col_name, val) in enumerate(row.items()):
            s_val = str(val).strip().upper()
            c_low = str(col_name).lower()
            base_wrap = "white-space: normal; word-wrap: break-word; overflow-wrap: break-word; vertical-align: middle;"
            if "delivery category" in c_low or "delivery_bucket" in c_low:
                styles[i] = (
                    f"background-color: #fee2e2; color: #991b1b; font-weight: 800; {base_wrap}"
                    if row_cat == "CROSSED"
                    else f"background-color: #fef3c7; color: #92400e; font-weight: 800; {base_wrap}"
                    if row_cat == "WITHIN_7_DAYS"
                    else f"background-color: #dbeafe; color: #1e40af; font-weight: 800; {base_wrap}"
                    if row_cat == "UPCOMING"
                    else f"background-color: #f1f5f9; color: #475569; font-weight: 700; {base_wrap}"
                )
            elif i == 0 or c_low in ("id", "sl.no", "record id", "total_lines", "total line items", "total_orders", "total sale orders", "shortage_qty_nos", "shortage qty (nos)", "shortage qty"):
                styles[i] = f"background-color: #e0f2fe; color: #0c4a6e; font-weight: 700; text-align: center; {base_wrap}"
            elif "status" in c_low:
                if any(k in s_val for k in ("NOT ACHIEVED", "NOT MET", "OPEN", "PENDING", "SHORTAGE", "REJECTED", "BREAKDOWN", "BAD", "OVERDUE")):
                    styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 700; text-align: center; {base_wrap}"
                elif any(k in s_val for k in ("ACHIEVED", "MET", "CLOSE", "CLOSED", "COMPLETED", "APPROVED", "OK", "GOOD")):
                    styles[i] = f"background-color: #dcfce7; color: #166534; font-weight: 700; text-align: center; {base_wrap}"
                else:
                    styles[i] = base_wrap
            elif "shortage" in c_low and is_meaningful_shortage(val):
                styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 700; {base_wrap}"
            elif has_shortage and i in (1, 2):
                styles[i] = f"background-color: #fff1f2; color: #881337; font-weight: 600; {base_wrap}"
            else:
                styles[i] = base_wrap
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


def fetch_google_tabs():
    return cached_fetch_tabs()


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


def push_row_to_google(tab_name: str, action: str, data: dict, row_number: int = None):
    payload = {"key": SECRET_KEY, "action": action, "sheet": tab_name, "data": data}
    if row_number is not None:
        payload["rowNumber"] = row_number
    res = requests.post(WEB_APP_URL, json=payload, timeout=30, verify=False).json()
    if res.get("ok"):
        log_audit(f"SHEET_{action.upper()}", f"Row {row_number or 'new'} saved", sheet=tab_name)
    return res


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
            employees.append({"emp_id": eid, "name": nm, "dept": dept, "suggested_user": re.sub(r"[^a-z0-9]+", "_", nm.lower()).strip("_")})
    return employees


def _join_unique_item_values(items_list: list, col_name: str, is_numeric: bool = False, is_currency: bool = False) -> str:
    if not col_name:
        return "-"
    if is_numeric:
        tot = sum(parse_float(it.get(col_name, 0)) for it in items_list)
        return (f"{tot:.2f}" if tot > 0 else "0.00") if is_currency else (f"{tot:g}" if tot > 0 else "0")
    vals, seen = [], set()
    for it in items_list:
        disp = normalize_text_display(it.get(col_name, ""))
        if not disp or disp in ("-", "Nil", "Nill"):
            continue
        k = normalize_text_key(disp)
        if k not in seen:
            seen.add(k)
            vals.append(disp)
    return " | ".join(vals) if vals else "-"


def _detect_link_columns(df_m: pd.DataFrame, df_i: pd.DataFrame, hint_keys: list):
    m_cols, i_cols = [], []
    for hk in hint_keys:
        c_db = to_col_name(hk, 0)
        if c_db in df_m.columns and c_db not in m_cols:
            m_cols.append(c_db)
        if c_db in df_i.columns and c_db not in i_cols:
            i_cols.append(c_db)
    for c in df_m.columns:
        if c != "id" and any(k in c for k in ("_id", "_no", "number")) and c not in m_cols:
            m_cols.append(c)
    for c in df_i.columns:
        if c != "id" and any(k in c for k in ("_id", "_no", "number")) and c not in i_cols:
            i_cols.append(c)
    return m_cols, i_cols


def build_combined_master_items_df(parent_tab: str, df_master: pd.DataFrame, df_items: pd.DataFrame, link_keys: list = None, lookups: dict = None) -> pd.DataFrame:
    if df_master.empty:
        return pd.DataFrame()
    m_work = df_master.drop(columns=["synced_at"], errors="ignore").copy()
    if df_items.empty:
        m_work["combined_items_count"] = "0"
        return m_work
    i_work = df_items.drop(columns=["synced_at"], errors="ignore").copy()
    m_link_cols, i_link_cols = _detect_link_columns(m_work, i_work, link_keys or [])
    items_by_key = {}
    for _, ir in i_work.iterrows():
        for ic in i_link_cols:
            kv = normalize_text_key(ir.get(ic, ""))
            if kv:
                items_by_key.setdefault(kv, []).append(ir)

    if parent_tab == "SO_Master":
        part_no_col = next((c for c in i_work.columns if "part_number" in c or "part_no" in c or ("item" in c and "code" in c)), None)
        motor_name_col = next((c for c in i_work.columns if "motor_name" in c or ("motor" in c and "name" in c) or ("item" in c and "name" in c)), None)
        qty_col = next((c for c in i_work.columns if "order_qty" in c or "qty" in c), None)
        del_date_col = next((c for c in i_work.columns if "delivery" in c and "date" in c), None)
        rate_col = next((c for c in i_work.columns if "rate" in c or "price" in c), None)
        amt_col = next((c for c in i_work.columns if "total_amount" in c or "amount" in c or "total" in c), None)
        rev_col = next((c for c in i_work.columns if "rev" in c), None)
        combined_rows = []
        for _, mr in m_work.iterrows():
            row_dict = mr.to_dict()
            matched_items = next((items_by_key[normalize_text_key(mr.get(mc, ""))] for mc in m_link_cols if normalize_text_key(mr.get(mc, "")) in items_by_key), [])
            row_dict["so_items_count"] = str(len(matched_items))
            row_dict["combined_motor_part_number"] = _join_unique_item_values(matched_items, part_no_col)
            row_dict["combined_motor_name"] = _join_unique_item_values(matched_items, motor_name_col)
            row_dict["combined_order_qty"] = _join_unique_item_values(matched_items, qty_col, is_numeric=True)
            row_dict["combined_cust_delivery_date"] = _join_unique_item_values(matched_items, del_date_col)
            row_dict["combined_rate"] = _join_unique_item_values(matched_items, rate_col)
            row_dict["combined_total_amount"] = _join_unique_item_values(matched_items, amt_col, is_numeric=True, is_currency=True)
            row_dict["combined_rev_no"] = _join_unique_item_values(matched_items, rev_col)
            combined_rows.append(row_dict)
        return pd.DataFrame(combined_rows)

    item_code_col = next((c for c in i_work.columns if "part_number" in c or "part_no" in c or "item_code" in c or ("item" in c and "code" in c)), None)
    item_name_col = next((c for c in i_work.columns if "item_name" in c or "shortage_item" in c or "motor_name" in c or ("item" in c and "name" in c) or "desc" in c), None)
    qty_col = next((c for c in i_work.columns if "qty" in c or "nos" in c), None)
    combined_rows = []
    for _, mr in m_work.iterrows():
        row_dict = mr.to_dict()
        matched_items = next((items_by_key[normalize_text_key(mr.get(mc, ""))] for mc in m_link_cols if normalize_text_key(mr.get(mc, "")) in items_by_key), [])
        resolved_codes, resolved_names, seen_c, seen_n = [], [], set(), set()
        for it in matched_items:
            c_part, n_part = resolve_item_code_and_part_name(it.get(item_code_col, "") if item_code_col else "", it.get(item_name_col, "") if item_name_col else "", lookups)
            if c_part != "-" and normalize_text_key(c_part) not in seen_c:
                seen_c.add(normalize_text_key(c_part))
                resolved_codes.append(c_part)
            if n_part != "-" and normalize_text_key(n_part) not in seen_n:
                seen_n.add(normalize_text_key(n_part))
                resolved_names.append(n_part)
        row_dict["combined_items_count"] = str(len(matched_items))
        if item_code_col:
            row_dict[item_code_col] = " | ".join(resolved_codes) if resolved_codes else "-"
        if item_name_col:
            row_dict[item_name_col] = " | ".join(resolved_names) if resolved_names else "-"
        if qty_col and qty_col not in row_dict:
            row_dict["combined_qty"] = _join_unique_item_values(matched_items, qty_col, is_numeric=True)
        combined_rows.append(row_dict)
    return pd.DataFrame(combined_rows)


def build_combined_sale_order_df(df_master: pd.DataFrame, df_items: pd.DataFrame) -> pd.DataFrame:
    return build_combined_master_items_df("SO_Master", df_master, df_items, ["SO Number", "SO_Number", "SO No", "SO Master ID"], {})


def generate_next_serial_number(tab_name: str, header_label: str) -> str:
    hl, fy = header_label.strip().lower(), get_financial_year_suffix()
    prefix = "SO" if "so " in hl or hl == "so_number" else ("PO" if "po " in hl or hl == "po_id" else ("GRN" if "grn" in hl else ("WO" if "wo " in hl or "work order" in hl else "DOC")))
    max_num = 0
    df = load_local_df(tab_name, auto_pull_if_missing=False)
    if not df.empty:
        for c in df.columns:
            if c not in ("id", "synced_at"):
                for raw_val in df[c].tolist():
                    for m in re.findall(rf"\b{re.escape(prefix)}[-_]?0*(\d+)\b", str(raw_val or ""), flags=re.IGNORECASE):
                        max_num = max(max_num, int(m))
    return f"{prefix}-{max_num + 1:03d}/{fy}"


def ensure_masters_loaded(available_tabs):
    if st.session_state.get("masters_initialized"):
        return
    for m in MASTER_TABS_PRELOAD:
        if m in available_tabs and load_local_df(m, auto_pull_if_missing=False).empty:
            try:
                pull_sheet_to_store(m)
            except Exception:
                pass
    st.session_state["masters_initialized"] = True


def build_reference_lookups():
    lookups = {"customers": [], "customer_code_to_name": {}, "customer_name_to_code": {}, "motors": [], "motor_uom_map": {}, "item_codes": [], "item_names": [], "code_to_name": {}, "code_to_uom": {}, "item_key_to_code": {}, "item_key_to_name": {}, "suppliers": []}
    df_c = load_local_df("Customer_Master", auto_pull_if_missing=False)
    if not df_c.empty:
        name_col = next((c for c in df_c.columns if "customer" in c and "name" in c), None) or df_c.columns[min(1, len(df_c.columns) - 1)]
        code_cols = [c for c in df_c.columns if c not in ("id", "synced_at", name_col) and any(k in c for k in ("id", "code", "key", "ref", "no"))]
        uniq_c = {}
        for _, r in df_c.iterrows():
            disp = normalize_text_display(r.get(name_col, ""))
            if not disp:
                continue
            dk = normalize_text_key(disp)
            uniq_c.setdefault(dk, disp)
            for cc in code_cols:
                cv = normalize_text_display(r.get(cc, ""))
                if cv:
                    lookups["customer_code_to_name"][normalize_text_key(cv)] = disp
                    lookups["customer_name_to_code"].setdefault(dk, cv)
        lookups["customers"] = sorted(uniq_c.values(), key=str.lower)

    df_m = load_local_df("Motor_Master", auto_pull_if_missing=False)
    if not df_m.empty:
        m_col = next((c for c in df_m.columns if "motor" in c and "name" in c), df_m.columns[min(1, len(df_m.columns) - 1)])
        u_col = next((c for c in df_m.columns if "uom" in c or "unit" in c), None)
        uniq_m = {}
        for _, r in df_m.iterrows():
            md = normalize_text_display(r[m_col])
            if md and normalize_text_key(md) not in uniq_m:
                uniq_m[normalize_text_key(md)] = md
                if u_col:
                    lookups["motor_uom_map"][md] = normalize_text_display(r[u_col])
        lookups["motors"] = sorted(uniq_m.values(), key=str.lower)

    df_i = load_local_df("Items_Master", auto_pull_if_missing=False)
    if not df_i.empty:
        c_col = next((c for c in df_i.columns if any(k in c for k in ("part_number", "part_no", "item_code", "material_code"))), df_i.columns[min(1, len(df_i.columns) - 1)])
        n_col = next((c for c in df_i.columns if c != c_col and any(k in c for k in ("part_name", "item_name", "material_name", "desc"))), None)
        u_col = next((c for c in df_i.columns if "uom" in c or "unit" in c), None)
        codes, names = [], []
        for _, r in df_i.iterrows():
            ic = normalize_text_display(r.get(c_col, ""))
            iname = normalize_text_display(r.get(n_col, "")) if n_col and not _looks_like_hex_id(r.get(n_col, "")) else ""
            iuom = normalize_text_display(r.get(u_col, "")) if u_col else ""
            if ic:
                codes.append(ic)
                if iname:
                    lookups["code_to_name"][ic] = lookups["code_to_name"][normalize_text_key(ic)] = iname
                if iuom:
                    lookups["code_to_uom"][ic] = iuom
            if iname:
                names.append(iname)
        lookups["item_codes"] = sorted(set(codes), key=str.lower)
        lookups["item_names"] = sorted(set(names), key=str.lower)

    df_s = load_local_df("Supplier Master", auto_pull_if_missing=False)
    if not df_s.empty:
        s_col = next((c for c in df_s.columns if "supplier" in c and "name" in c), df_s.columns[min(1, len(df_s.columns) - 1)])
        uniq_s = {}
        for x in df_s[s_col].tolist():
            sd = normalize_text_display(x)
            if sd:
                uniq_s.setdefault(normalize_text_key(sd), sd)
        lookups["suppliers"] = sorted(uniq_s.values(), key=str.lower)
    return lookups


def is_auto_serial_field(header_label: str) -> bool:
    return header_label.strip().lower() in ("so number", "so no", "po id", "po number", "grn_id", "wo_id", "capa_id", "ecr_id", "kaizen_id", "mom_id", "invoice_no", "dc_no")


def smart_field_options(header_label: str, lookups: dict):
    hl = header_label.strip().lower()
    if "mail" in hl and "ref" in hl or is_auto_serial_field(header_label):
        return None
    if "customer" in hl and "name" in hl:
        return lookups["customers"]
    if "motor" in hl and "name" in hl:
        return lookups["motors"]
    if ("item" in hl and ("code" in hl or "part" in hl)) or hl in ("part number", "part no"):
        return lookups["item_codes"]
    if ("item" in hl and ("name" in hl or "desc" in hl)) or hl == "part name":
        return lookups["item_names"]
    if ("supplier" in hl or "vendor" in hl) and ("name" in hl or hl in ("supplier", "vendor")):
        return lookups["suppliers"]
    if "status" in hl:
        return ["OPEN", "PARTIAL", "CLOSED", "PENDING", "APPROVED", "REJECTED", "COMPLETED", "Achieved", "Not Achieved"]
    if hl in ("uom", "unit", "req uom"):
        return ["NOS", "Nos", "Kg", "Mtr", "Set", "Ltr", "Pair", "Box"]
    return None


def render_smart_input(col_ui, header: str, default_val: str, key_prefix: str, lookups: dict, form_state: dict, tab_name: str = ""):
    hl = header.strip().lower()
    widget_key = f"{key_prefix}_{header}"
    is_add = key_prefix.startswith(("add_", "md_p_", "md_c_", "nc_add", "quick_add_"))
    display_label = format_professional_header(to_col_name(header, 0), tab_name) if to_col_name(header, 0) in PROFESSIONAL_COLUMN_MAP else header
    if "customer" in hl and "name" in hl and default_val:
        default_val = lookups.get("customer_code_to_name", {}).get(normalize_text_key(default_val), default_val)
    if is_add and not default_val and (hl.endswith((" id", "_id")) or hl in ("detail id", "capa id", "ecr id", "grn id", "po id", "inward id", "shortage id")):
        default_val = uuid.uuid4().hex[:8]
    if is_add and is_auto_serial_field(header) and not default_val:
        default_val = generate_next_serial_number(tab_name, header)
    if "date" in hl and "updated" not in hl and "debit" not in hl:
        chosen_date = col_ui.date_input(display_label, value=parse_to_date(default_val), format="DD/MM/YYYY", key=widget_key)
        return chosen_date.strftime("%d/%m/%Y") if isinstance(chosen_date, date) else str(chosen_date)
    options = smart_field_options(header, lookups)
    if options:
        opts = [""] + options
        if default_val and default_val not in opts:
            opts.insert(1, default_val)
        return col_ui.selectbox(display_label, options=opts, index=opts.index(default_val) if default_val in opts else 0, key=widget_key)
    return col_ui.text_input(display_label, value=default_val, key=widget_key)


def normalize_outgoing_payload(tab_name: str, row_dict: dict, lookups: dict, existing_row: pd.Series = None) -> dict:
    if tab_name == "Customer_Master":
        return dict(row_dict)
    name_to_code = lookups.get("customer_name_to_code", {})
    code_to_name = lookups.get("customer_code_to_name", {})
    cleaned = dict(row_dict)
    df_existing = load_local_df(tab_name, auto_pull_if_missing=False)
    c_col = next((c for c in df_existing.columns if "customer" in c and "name" in c), None) if not df_existing.empty else None
    uses_code = bool(c_col and any(normalize_text_key(x) in code_to_name for x in df_existing[c_col].dropna().tolist()[:25]))
    if uses_code:
        for h_key, val in cleaned.items():
            if "customer" in str(h_key).lower() and "name" in str(h_key).lower() and val:
                cleaned[h_key] = name_to_code.get(normalize_text_key(val), val)
    return cleaned


def render_colorful_screen_dashboard(df: pd.DataFrame, page_key: str, lookups: dict):
    display_key = PAGE_LABELS.get(page_key, page_key.replace("_", " "))
    total_rows = len(df)
    open_cnt = closed_cnt = date_cross_cnt = 0
    today_dt = date.today()
    if not df.empty:
        status_col = "overall_status" if "overall_status" in df.columns else next((c for c in df.columns if "status" in c), None)
        if status_col:
            st_upper = df[status_col].astype(str).str.strip().str.upper()
            open_cnt = int(st_upper.isin(["OPEN", "PARTIAL", "PENDING", "NOT ACHIEVED", "NOT MET"]).sum())
            closed_cnt = int(st_upper.isin(["CLOSE", "CLOSED", "COMPLETED", "APPROVED", "ACHIEVED", "MET", "GOOD"]).sum())
        date_cols = [c for c in df.columns if "date" in c and "updated" not in c and "synced" not in c]
        target_d_col = next((c for c in date_cols if "delivery" in c or "due" in c or "target" in c or "plan" in c), None) or (date_cols[0] if date_cols else None)
        if target_d_col:
            date_cross_cnt = sum(1 for raw_d in df[target_d_col].tolist() if classify_delivery_3_categories(raw_d, today_dt)[0] == "CROSSED")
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


def _classify_delivery_state(del_dt: date, status_str: str, today_dt: date) -> str:
    st_up = normalize_text_display(status_str).upper()
    if any(k in st_up for k in ("CLOSE", "CLOSED", "COMPLETED", "DISPATCHED", "DELIVERED", "BILLED")):
        return "completed"
    return "crossed" if (del_dt and del_dt < today_dt) else "upcoming"


def _find_month_column(df: pd.DataFrame, month_num: int):
    full_m, short_m = py_cal.month_name[month_num].lower(), py_cal.month_abbr[month_num].lower()
    return next((c for c in df.columns if str(c).strip().lower() in (full_m, short_m) or str(c).strip().lower().startswith(short_m + "_")), None)


def _render_quality_objectives_panel(df_qo_src: pd.DataFrame, qo_source_name: str, today_dt: date):
    st.markdown('<div class="ov-panel"><div class="ov-panel-head"><div class="ov-panel-title">Quality Objectives (AppSheet Table View)</div><span class="badge-blue">Department-Wise</span></div>', unsafe_allow_html=True)
    if df_qo_src.empty:
        st.info("Quality Objectives sheet is empty.")
        st.markdown("</div>", unsafe_allow_html=True)
        return
    yr_c = next((c for c in df_qo_src.columns if c == "year" or c.endswith("_year")), None)
    dp_c = next((c for c in df_qo_src.columns if "department" in c or c == "dept"), None)
    tsk_c = next((c for c in df_qo_src.columns if any(k in c for k in ("task_name", "objective_name", "kpi_name", "objective"))), None)
    tgt_c = next((c for c in df_qo_src.columns if any(k in c for k in ("target_plan_display", "target_plan", "target"))), None)
    rsp_c = next((c for c in df_qo_src.columns if any(k in c for k in ("responsible_person", "owner", "person"))), None)
    st_c = next((c for c in df_qo_src.columns if "status" in c), None)
    ytd_c = next((c for c in df_qo_src.columns if "ytd" in c), None)
    qf1, qf2 = st.columns(2)
    sel_yr = qf1.selectbox("Year", ["ALL YEARS"] + (sorted({normalize_text_display(x) for x in df_qo_src[yr_c] if normalize_text_display(x)}, reverse=True) if yr_c else []), key="ov_qo_yr")
    sel_dp = qf2.selectbox("Department", ["ALL DEPTS"] + (sorted({normalize_text_display(x) for x in df_qo_src[dp_c] if normalize_text_display(x)}, key=str.lower) if dp_c else []), key="ov_qo_dp")
    qo_work = df_qo_src.copy()
    if yr_c and sel_yr != "ALL YEARS":
        qo_work = qo_work[qo_work[yr_c].apply(normalize_text_display) == sel_yr]
    if dp_c and sel_dp != "ALL DEPTS":
        qo_work = qo_work[qo_work[dp_c].apply(normalize_text_display) == sel_dp]
    m_cols_found = [(m, _find_month_column(qo_work, m)) for m in range(1, 13) if _find_month_column(qo_work, m)]
    tbl = ['<div style="overflow-x:auto;"><table class="appsheet-obj-table"><thead><tr><th>Task</th><th>Target</th><th>Owner</th><th>Status</th>'] + [f'<th>{py_cal.month_abbr[m]}</th>' for m, _ in m_cols_found] + ['<th>YTD</th></tr></thead><tbody>']
    for _, qr in qo_work.iterrows():
        st_v = normalize_text_display(qr.get(st_c, "-")) if st_c else "-"
        st_cls = "obj-st-bad" if any(k in st_v.upper() for k in ("NOT ACHIEVED", "NOT MET", "OVERDUE")) else ("obj-st-good" if any(k in st_v.upper() for k in ("ACHIEVED", "MET", "GOOD", "CLOSED")) else "obj-st-warn")
        tbl.append(f'<tr><td class="obj-task-cell">{escape(normalize_text_display(qr.get(tsk_c, "-")) if tsk_c else "-")}</td><td class="obj-target-cell">{escape(normalize_text_display(qr.get(tgt_c, "-")) if tgt_c else "-")}</td><td>{escape(normalize_text_display(qr.get(rsp_c, "-")) if rsp_c else "-")}</td><td class="{st_cls}">{escape(st_v)}</td>')
        for _, mc_name in m_cols_found:
            tbl.append(f'<td class="obj-num-cell">{escape(normalize_text_display(qr.get(mc_name, "")) or "-")}</td>')
        tbl.append(f'<td class="obj-ytd-cell">{escape(normalize_text_display(qr.get(ytd_c, "-")) if ytd_c else "-")}</td></tr>')
    tbl.append("</tbody></table></div>")
    st.markdown("".join(tbl) + "</div>", unsafe_allow_html=True)


def _render_delivery_calendar_panel(schedule_records: list, events_by_date: dict, today_dt: date, lookups: dict):
    st.markdown('<div class="ov-panel"><div class="ov-panel-head"><div class="ov-panel-title">Delivery Motor Plan Calendar</div><span class="badge-blue">Monthly View</span></div>', unsafe_allow_html=True)
    cur_y, cur_m = int(st.session_state["ov_cal_year"]), int(st.session_state["ov_cal_month"])
    cal_matrix = py_cal.Calendar(firstweekday=0).monthdatescalendar(cur_y, cur_m)
    cal_html = ['<table class="cal-grid-table"><thead><tr><th>Mon</th><th>Tue</th><th>Wed</th><th>Thu</th><th>Fri</th><th>Sat</th><th>Sun</th></tr></thead><tbody>']
    for week_dates in cal_matrix:
        cal_html.append("<tr>")
        for d_cell in week_dates:
            cls = "cal-day-cell" + (" cal-muted" if d_cell.month != cur_m else "") + (" cal-today" if d_cell == today_dt else "")
            pills = "".join(f'<div class="cal-pill pill-{it["state"]}">{escape(it["pill_label"])}</div>' for it in events_by_date.get(d_cell, [])[:2])
            cal_html.append(f'<td class="{cls}"><div class="cal-day-num">{d_cell.day}</div>{pills}</td>')
        cal_html.append("</tr>")
    cal_html.append("</tbody></table>")
    st.markdown("".join(cal_html) + "</div>", unsafe_allow_html=True)


def render_overall_dashboard_calendar_view(df_live: pd.DataFrame, lookups: dict):
    today_dt = date.today()
    st.session_state.setdefault("ov_cal_year", today_dt.year)
    st.session_state.setdefault("ov_cal_month", today_dt.month)
    del_col = next((c for c in df_live.columns if "delivery" in c and "date" in c), None) if not df_live.empty else None
    st_col = ("overall_status" if "overall_status" in df_live.columns else next((c for c in df_live.columns if "status" in c), None)) if not df_live.empty else None
    so_col = next((c for c in df_live.columns if "so_number" in c or "so_no" in c), None) if not df_live.empty else None
    motor_col = next((c for c in df_live.columns if "motor_name" in c or "motor" in c), None) if not df_live.empty else None
    schedule_records, events_by_date = [], {}
    if not df_live.empty and del_col:
        for _, r in df_live.iterrows():
            for dp in str(r.get(del_col, "")).split("|"):
                pd_obj = try_parse_date(dp.strip())
                if pd_obj:
                    rec = {"state": _classify_delivery_state(pd_obj, str(r.get(st_col, "")), today_dt), "pill_label": f"{r.get(so_col, '')} • {r.get(motor_col, '')}"}
                    schedule_records.append(rec)
                    events_by_date.setdefault(pd_obj, []).append(rec)
    df_qo_src = load_local_df("Quality_Objectives_History")
    qo_src = "Quality_Objectives_History"
    if df_qo_src.empty:
        df_qo_src = load_local_df("Quality_Objectives_Master")
        qo_src = "Quality_Objectives_Master"
    mode = st.radio("Dashboard Display Mode", ["Quality Objectives", "Delivery Calendar", "Both (Split View)"], horizontal=True, key="ov_mode")
    if mode == "Quality Objectives":
        _render_quality_objectives_panel(df_qo_src, qo_src, today_dt)
    elif mode == "Delivery Calendar":
        _render_delivery_calendar_panel(schedule_records, events_by_date, today_dt, lookups)
    else:
        c1, c2 = st.columns([5.2, 6.8])
        with c1:
            _render_quality_objectives_panel(df_qo_src, qo_src, today_dt)
        with c2:
            _render_delivery_calendar_panel(schedule_records, events_by_date, today_dt, lookups)


def render_performance_card_view(lookups: dict):
    df_emp = load_local_df("Employee_Master")
    st.markdown('<div class="screen-heading">Employee Performance Card</div>', unsafe_allow_html=True)
    if df_emp.empty:
        st.info("Employee_Master data is not available.")
        return
    st.dataframe(style_erp_dataframe(prepare_display_dataframe(df_emp, lookups, "Employee_Master")), use_container_width=True, hide_index=True, height=440)


def render_quality_objectives_view(df_qo: pd.DataFrame, lookups: dict, tab_label: str = "Quality_Objectives_Master"):
    render_colorful_screen_dashboard(df_qo, tab_label, lookups)
    st.dataframe(style_erp_dataframe(prepare_display_dataframe(df_qo, lookups, tab_label)), use_container_width=True, hide_index=True, height=460)


def render_master_detail_add_section(parent_tab: str, child_tab: str, link_keys: list, lookups: dict, mode_tag: str = "md"):
    custom_title = PARENT_CHILD_MAP[parent_tab][2] if parent_tab in PARENT_CHILD_MAP else f"{parent_tab} & {child_tab}"
    st.markdown(f'<div class="screen-heading">{custom_title}</div>', unsafe_allow_html=True)
    parent_headers = st.session_state.get(f"headers_{parent_tab}") or pull_sheet_to_store(parent_tab)[1]
    child_headers = st.session_state.get(f"headers_{child_tab}") or pull_sheet_to_store(child_tab)[1]
    if not parent_headers or not child_headers:
        st.warning("Headers not found.")
        return
    p_state, parent_row = {"values_so_far": {}}, {}
    p_cols = st.columns(2)
    for idx, h in enumerate(parent_headers):
        if str(h).strip():
            parent_row[h] = render_smart_input(p_cols[idx % 2], h, "", f"{mode_tag}_p_{parent_tab}", lookups, p_state, tab_name=parent_tab)
    parent_link_val = next((str(parent_row[k]).strip() for k in link_keys if k in parent_row and str(parent_row[k]).strip()), "")
    cnt_key = f"md_count_{parent_tab}_{child_tab}"
    st.session_state.setdefault(cnt_key, 1)
    b1, b2, _ = st.columns([1.2, 1.3, 5.5])
    if b1.button("+ Add Row", key=f"add_row_{mode_tag}_{parent_tab}_{child_tab}"):
        st.session_state[cnt_key] += 1
        st.rerun()
    if b2.button("- Remove Row", key=f"rm_row_{mode_tag}_{parent_tab}_{child_tab}") and st.session_state[cnt_key] > 1:
        st.session_state[cnt_key] -= 1
        st.rerun()
    child_rows = []
    for r_idx in range(st.session_state[cnt_key]):
        with st.container(border=True):
            c_state, c_row = {"values_so_far": {}}, {}
            c_cols = st.columns(3)
            for c_i, ch in enumerate(child_headers):
                if str(ch).strip():
                    link_match = any(lk.strip().lower() == ch.strip().lower() for lk in link_keys)
                    c_row[ch] = render_smart_input(c_cols[c_i % 3], ch, parent_link_val if link_match else "", f"{mode_tag}_c_{parent_tab}_{r_idx}", lookups, c_state, tab_name=child_tab)
            child_rows.append(c_row)
    if st.button(f"Save {custom_title} & {len(child_rows)} Item(s)", type="primary", key=f"save_{mode_tag}_{parent_tab}"):
        res_p = push_row_to_google(parent_tab, "add", normalize_outgoing_payload(parent_tab, parent_row, lookups))
        if not res_p.get("ok"):
            st.error(f"Save failed: {res_p.get('error')}")
            return
        saved = sum(1 for cr in child_rows if any(str(v).strip() for v in cr.values()) and push_row_to_google(child_tab, "add", normalize_outgoing_payload(child_tab, cr, lookups)).get("ok"))
        pull_sheet_to_store(parent_tab, force_refresh=True)
        pull_sheet_to_store(child_tab, force_refresh=True)
        st.session_state[cnt_key] = 1
        st.success(f"Saved {custom_title} and {saved} item(s).")
        st.rerun()


def render_edit_record_section(selected_page: str, df: pd.DataFrame, lookups: dict, mode_tag: str = "edit"):
    if df.empty:
        st.info("No records available to edit.")
        return
    chosen_id = st.selectbox("Select Sl.No to Edit", df["id"].tolist(), key=f"{mode_tag}_id_{selected_page}")
    row_idx = df.index[df["id"] == chosen_id][0]
    existing_row = df.loc[row_idx]
    sheet_row_number = int(row_idx) + 2
    real_headers = st.session_state.get(f"headers_{selected_page}") or pull_sheet_to_store(selected_page)[1]
    form_state, updated_data = {"values_so_far": {}}, {}
    cols_ui = st.columns(2)
    for idx, h in enumerate(real_headers):
        if str(h).strip():
            col_db = to_col_name(h, idx)
            updated_data[h] = render_smart_input(cols_ui[idx % 2], h, df.loc[row_idx, col_db] if col_db in df.columns else "", f"{mode_tag}_{selected_page}_{chosen_id}", lookups, form_state, tab_name=selected_page)
    b1, b2, b3 = st.columns([1.4, 1.4, 5.2])
    if b1.button("Update Entry", type="primary", key=f"update_btn_{mode_tag}_{selected_page}"):
        r = push_row_to_google(selected_page, "update", normalize_outgoing_payload(selected_page, updated_data, lookups, existing_row=existing_row), row_number=sheet_row_number)
        if r.get("ok"):
            pull_sheet_to_store(selected_page, force_refresh=True)
            st.success("Record updated.")
            st.rerun()
        else:
            st.error(f"Update failed: {r.get('error')}")
    if has_action("delete") and b2.button("Delete Entry", key=f"delete_btn_{mode_tag}_{selected_page}"):
        r = push_row_to_google(selected_page, "delete", {}, row_number=sheet_row_number)
        if r.get("ok"):
            pull_sheet_to_store(selected_page, force_refresh=True)
            st.success("Record deleted.")
            st.rerun()
        else:
            st.error(f"Delete failed: {r.get('error')}")
    if mode_tag == "quick_edit" and b3.button("Close Edit", key=f"close_edit_{selected_page}"):
        st.session_state["quick_action_mode"] = ""
        st.rerun()


def render_customer_nc_register_page(lookups: dict):
    tab_name = "Customer NC Register"
    df_nc = load_local_df(tab_name, auto_pull_if_missing=True)
    render_colorful_screen_dashboard(df_nc, tab_name, lookups)
    render_color_legend()
    if df_nc.empty:
        st.info("Customer NC Register is empty.")
        return
    disp_nc = prepare_display_dataframe(df_nc, lookups, tab_name)
    st.dataframe(style_erp_dataframe(disp_nc), use_container_width=True, hide_index=True, height=340)
    comp_col = next((c for c in df_nc.columns if "complaint" in c), None)
    if comp_col:
        cats = df_nc[comp_col].astype(str).value_counts().head(8)
        fig = go.Figure(go.Bar(x=cats.index.tolist(), y=cats.values.tolist(), marker_color="#0b4f8a"))
        fig.update_layout(title="Pareto / Top NC Complaints", height=300)
        st.plotly_chart(fig, use_container_width=True)


def render_universal_sheet_analytics(df: pd.DataFrame, page_key: str, lookups: dict):
    if df is None or df.empty:
        return
    issue_col = next((c for c in df.columns if any(k in c for k in ("complaint", "issue", "problem", "defect", "shortage_item", "remarks"))), None)
    if not issue_col:
        return
    vc = df[issue_col].astype(str).apply(normalize_text_display).value_counts().head(6)
    with st.expander("Graphs & Visual Analytics", expanded=False):
        st.bar_chart(vc, height=200)


# ================= EMPLOYEE PERMISSIONS & MANAGE APP =================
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
        st.session_state["tabs"] = fetch_google_tabs()
    except Exception:
        st.session_state["tabs"] = []

all_tabs = st.session_state["tabs"]
if not all_tabs:
    st.error("Unable to connect to Google Sheet Web App.")
    st.stop()

ensure_masters_loaded(all_tabs)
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
    render_overall_dashboard_calendar_view(apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups), lookups)
elif selected_page == "__DASHBOARD__":
    df_live = attach_delivery_category_column(apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups), "cust_delivery_date")
    render_color_legend()
    disp = prepare_display_dataframe(df_live.drop(columns=["_del_cat_code"], errors="ignore"), lookups, "Live_Tracking")
    if not disp.empty and has_action("export"):
        st.download_button("Export Excel (.xlsx)", data=dataframe_to_xlsx_bytes(disp, screen_label), file_name=f"{screen_label}_{date.today()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=440)
elif selected_page == "__SO_360__":
    df_live = apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups)
    render_colorful_screen_dashboard(df_live, "SO_360_Inspector", lookups)
    render_color_legend()
    if not df_live.empty and "so_number" in df_live.columns:
        so_list = sorted({x for x in df_live["so_number"].tolist() if x.strip()}, reverse=True)
        chosen_so = st.selectbox("Select Sale Order Number", so_list)
        sub_live = df_live[df_live["so_number"] == chosen_so]
        if not sub_live.empty:
            st.dataframe(style_erp_dataframe(prepare_display_dataframe(sub_live.reset_index(drop=True), lookups, "Live_Tracking")), use_container_width=True, hide_index=True)
elif selected_page == "__PERFORMANCE_CARD__":
    render_performance_card_view(lookups)
elif selected_page in ("Quality_Objectives_Master", "Quality_Objectives_History"):
    render_quality_objectives_view(load_local_df(selected_page), lookups, tab_label=selected_page)
elif selected_page == "Customer NC Register":
    render_customer_nc_register_page(lookups)
else:
    now = time.time()
    last_sync_ts = st.session_state.get(f"last_sync_{selected_page}", 0)
    if live_sync and has_action("auto_sync") and (now - last_sync_ts) >= AUTO_SYNC_SECONDS:
        try:
            pull_sheet_to_store(selected_page, force_refresh=True)
            if selected_page in PARENT_CHILD_MAP:
                pull_sheet_to_store(PARENT_CHILD_MAP[selected_page][0], force_refresh=True)
        except Exception:
            pass

    df = load_local_df(selected_page)
    df_combined_view = pd.DataFrame()
    if selected_page in PARENT_CHILD_MAP:
        c_tab_name, c_link_keys, _ = PARENT_CHILD_MAP[selected_page]
        df_child_items = load_local_df(c_tab_name)
        df_combined_view = (
            build_shortage_single_row_by_row_df(df, df_child_items, lookups)
            if selected_page == "Shortage_Master"
            else build_combined_master_items_df(selected_page, df, df_child_items, c_link_keys, lookups=lookups)
        )

    render_colorful_screen_dashboard(df, selected_page, lookups)
    render_universal_sheet_analytics(df, selected_page, lookups)

    has_child_pair = selected_page in PARENT_CHILD_MAP
    tab_names = ["List / View"]
    if has_action("add"):
        tab_names.append(PARENT_CHILD_MAP[selected_page][2] if has_child_pair else "Add Record")
    if has_action("edit"):
        tab_names.append("Edit Record")
    tabs = st.tabs(tab_names)

    with tabs[0]:
        render_color_legend()
        base_view_df = df_combined_view if (has_child_pair and not df_combined_view.empty) else df
        c1, c2 = st.columns([4.5, 1.5])
        q = c1.text_input("Search", placeholder="Sale Order Number, Item Code, Part Name...", key=f"q_{selected_page}")
        filtered = base_view_df.drop(columns=["synced_at"], errors="ignore").copy() if not base_view_df.empty else base_view_df
        if q.strip() and not filtered.empty:
            ql = q.strip().lower()
            mask = pd.Series(False, index=filtered.index)
            for col in filtered.columns:
                mask = mask | filtered[col].astype(str).str.lower().str.contains(ql, na=False, regex=False)
            filtered = filtered[mask]
        display_filtered = prepare_display_dataframe(filtered, lookups, selected_page)
        if not display_filtered.empty and has_action("export"):
            c2.download_button("Export Excel (.xlsx)", data=dataframe_to_xlsx_bytes(display_filtered, sheet_name=screen_label), file_name=f"{screen_label.replace(' ', '_')}_{date.today()}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
        st.dataframe(style_erp_dataframe(display_filtered), use_container_width=True, hide_index=True, height=480)

    t_idx = 1
    if has_action("add"):
        with tabs[t_idx]:
            if has_child_pair:
                c_tab, l_keys, _ = PARENT_CHILD_MAP[selected_page]
                render_master_detail_add_section(selected_page, c_tab, l_keys, lookups, mode_tag="md")
            else:
                real_headers = st.session_state.get(f"headers_{selected_page}") or pull_sheet_to_store(selected_page)[1]
                if real_headers:
                    form_state, new_data = {"values_so_far": {}}, {}
                    cols_ui = st.columns(2)
                    for idx, h in enumerate(real_headers):
                        if str(h).strip():
                            new_data[h] = render_smart_input(cols_ui[idx % 2], h, "", f"add_{selected_page}", lookups, form_state, tab_name=selected_page)
                    if st.button("Save Entry", type="primary", key=f"save_single_{selected_page}"):
                        r = push_row_to_google(selected_page, "add", normalize_outgoing_payload(selected_page, new_data, lookups))
                        if r.get("ok"):
                            pull_sheet_to_store(selected_page, force_refresh=True)
                            st.success("Record saved.")
                            st.rerun()
        t_idx += 1

    if has_action("edit"):
        with tabs[t_idx]:
            render_edit_record_section(selected_page, df, lookups, mode_tag="edit")

if live_sync and has_action("auto_sync"):
    time.sleep(AUTO_SYNC_SECONDS)
    st.rerun()
