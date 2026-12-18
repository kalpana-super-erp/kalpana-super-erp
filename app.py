import calendar as py_cal
import hashlib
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
USERS_SHEET_TAB = "Users_Auth"
AUDIT_SHEET_TAB = "Audit_Log"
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
    ],
}

ALL_DEPT_NAMES = list(DEPARTMENTS.keys())
ALL_PAGE_CODES = [p for pages in DEPARTMENTS.values() for p in pages]

ROLE_PRESETS = {
    "Admin": {
        "departments": ALL_DEPT_NAMES,
        "pages": ALL_PAGE_CODES,
        "actions": ["view", "add", "edit", "export", "manage_app"],
    },
    "Manager": {
        "departments": [d for d in ALL_DEPT_NAMES if d != "Manage App"],
        "pages": [p for p in ALL_PAGE_CODES if p != "__MANAGE_APP__"],
        "actions": ["view", "add", "edit", "export"],
    },
    "Operator": {
        "departments": ["Live Center", "Sales & Dispatch", "Store", "Purchase", "Production", "Quality", "Maintenance"],
        "pages": [
            "__DASHBOARD__", "__SO_360__", "SO_Master", "GRN_Master", "Shortage_Master",
            "Inward_Master", "PO_Master", "Work_Order_Master", "Job_Work_DC",
            "Production_Actual", "Customer NC Register", "CAPA_Log", "Breakdown Register",
        ],
        "actions": ["view", "add", "edit"],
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
        min-width: 235px;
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
    .obj-dept-banner td { background: linear-gradient(90deg, #e0f2fe 0%, #eff6ff 100%) !important; color: #0c4a6e !important; font-weight: 900 !important; }
    .obj-task-cell { background: #f8fafc; font-weight: 800 !important; }
    .obj-target-cell { background: #fefce8; color: #78350f !important; font-weight: 700 !important; }
    .obj-num-cell { text-align: center !important; background: #f1f5f9; }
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
    .cal-more-txt { font-size: 0.62rem; font-weight: 700; color: #475569; }
    .cal-legend-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; align-items: center; }
    .cal-leg-pill { padding: 3px 10px; border-radius: 6px; font-size: 0.70rem; font-weight: 800; }
    .cal-leg-blue { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; }
    .cal-leg-red { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
    .cal-leg-green { background: #dcfce7; color: #166534; border: 1px solid #86efac; }

    .live-detail-card { background: linear-gradient(135deg, #ffffff 0%, #eff6ff 55%, #fefce8 100%); border: 2px solid #2563eb; border-left: 7px solid #1d4ed8; border-radius: 10px; padding: 12px 14px; margin: 8px 0 12px 0; }
    .live-detail-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; padding-bottom: 8px; margin-bottom: 10px; border-bottom: 2px solid #bfdbfe; }
    .live-detail-title { font-size: 0.98rem; font-weight: 900; color: #0f172a; }
    .live-detail-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
    .detail-box { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 7px; padding: 7px 10px; }
    .detail-box.box-info { background: #eff6ff; border-color: #60a5fa; }
    .detail-k { font-size: 0.65rem; font-weight: 800; text-transform: uppercase; color: #475569; }
    .detail-v { font-size: 0.82rem; font-weight: 700; color: #0f172a; margin-top: 2px; word-break: break-word; }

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

    .qc-card { background: #ffffff; border: 1px solid #dce5ef; border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; }
    .qc-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; border-bottom: 1px solid #eef2f6; padding-bottom: 7px; margin-bottom: 9px; }
    .priority-badge { background: #d62839; color: #fff; padding: 2px 10px; border-radius: 999px; font-size: 0.72rem; font-weight: 800; }

    .login-box {
        max-width: 460px;
        margin: 28px auto;
        background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
        border: 1px solid #cbd5e1;
        border-top: 5px solid #1d4ed8;
        border-radius: 12px;
        padding: 22px 24px;
        box-shadow: 0 12px 28px rgba(15, 23, 42, 0.14);
    }

    @media (max-width: 768px) {
        .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
        .live-detail-grid { grid-template-columns: 1fr; gap: 6px; }
        .dept-hover-item:hover .dept-submenu { position: static; display: block; max-height: 220px; }
        [data-testid="column"] { width: 100% !important; flex: 1 1 100% !important; min-width: 100% !important; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ================= AUTH, PERMISSIONS & AUDIT =================
def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def _default_users_db() -> dict:
    admin_salt = "kalpana_admin_salt_2026"
    manager_salt = "kalpana_mgr_salt_2026"
    op_salt = "kalpana_op_salt_2026"
    viewer_salt = "kalpana_view_salt_2026"
    return {
        "admin": {
            "name": "System Administrator",
            "role": "Admin",
            "active": True,
            "salt": admin_salt,
            "pw_hash": _hash_password("Kalpana@2026", admin_salt),
            "departments": ROLE_PRESETS["Admin"]["departments"],
            "pages": ROLE_PRESETS["Admin"]["pages"],
            "actions": ROLE_PRESETS["Admin"]["actions"],
        },
        "manager": {
            "name": "Plant Manager",
            "role": "Manager",
            "active": True,
            "salt": manager_salt,
            "pw_hash": _hash_password("Mgr@2026", manager_salt),
            "departments": ROLE_PRESETS["Manager"]["departments"],
            "pages": ROLE_PRESETS["Manager"]["pages"],
            "actions": ROLE_PRESETS["Manager"]["actions"],
        },
        "operator": {
            "name": "Shopfloor Operator",
            "role": "Operator",
            "active": True,
            "salt": op_salt,
            "pw_hash": _hash_password("Op@2026", op_salt),
            "departments": ROLE_PRESETS["Operator"]["departments"],
            "pages": ROLE_PRESETS["Operator"]["pages"],
            "actions": ROLE_PRESETS["Operator"]["actions"],
        },
        "viewer": {
            "name": "Read-Only Viewer",
            "role": "Viewer",
            "active": True,
            "salt": viewer_salt,
            "pw_hash": _hash_password("View@2026", viewer_salt),
            "departments": ROLE_PRESETS["Viewer"]["departments"],
            "pages": ROLE_PRESETS["Viewer"]["pages"],
            "actions": ROLE_PRESETS["Viewer"]["actions"],
        },
    }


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


def log_audit(event: str, detail: str, sheet: str = ""):
    user = st.session_state.get("auth_user") or {}
    entry = {
        "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "user": user.get("username", "anonymous"),
        "role": user.get("role", "-"),
        "event": event,
        "sheet": sheet,
        "detail": detail,
    }
    logs = st.session_state.get("audit_logs", [])
    logs.insert(0, entry)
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
    if page_code == "__MANAGE_APP__" and not has_action("manage_app"):
        return False
    allowed_depts = set(user.get("departments") or [])
    allowed_pages = set(user.get("pages") or [])
    return (dept_name in allowed_depts) and (page_code in allowed_pages)


def render_login_gate():
    init_auth_and_audit()
    if st.session_state["auth_user"]:
        return

    st.markdown(
        '<div class="erp-banner"><div class="erp-banner-title">KALPANA SUPER ERP</div>'
        '<div class="erp-banner-sub">Secure Login &bull; Role &amp; Page Permissions &bull; Manage App</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="login-box">', unsafe_allow_html=True)
    st.markdown("### Sign In to ERP")
    st.caption("Use your assigned username & password. Demo accounts are for initial setup only.")

    with st.form("erp_login_form", clear_on_submit=False):
        username = st.text_input("Username", placeholder="e.g. admin").strip().lower()
        password = st.text_input("Password", type="password", placeholder="Enter password")
        submitted = st.form_submit_button("Login", type="primary", use_container_width=True)

    if submitted:
        users_db = st.session_state["users_db"]
        rec = users_db.get(username)
        expected = _hash_password(password, rec.get("salt", "")) if rec else ""
        if rec and rec.get("active", True) and rec.get("pw_hash") and expected == rec.get("pw_hash"):
            st.session_state["auth_user"] = {
                "username": username,
                "name": rec.get("name", username),
                "role": rec.get("role", "Viewer"),
                "departments": list(rec.get("departments", [])),
                "pages": list(rec.get("pages", [])),
                "actions": list(rec.get("actions", [])),
            }
            st.session_state["active_dept"] = "Live Center" if "Live Center" in st.session_state["auth_user"]["departments"] else (
                st.session_state["auth_user"]["departments"][0] if st.session_state["auth_user"]["departments"] else "Manage App"
            )
            log_audit("LOGIN_SUCCESS", f"Signed in as {rec.get('role')}")
            st.rerun()
        else:
            log_audit("LOGIN_FAILED", f"Failed login attempt for '{username}'")
            st.error("Invalid username, password, or inactive account.")

    st.markdown("</div>", unsafe_allow_html=True)
    st.stop()


# ================= HELPERS & FORMATTERS =================
def normalize_text_key(val: str) -> str:
    return " ".join(str(val or "").split()).strip().lower()


def normalize_text_display(val: str) -> str:
    return " ".join(str(val or "").split()).strip()


def _looks_like_hex_id(val: str) -> bool:
    s = normalize_text_display(val)
    return bool(re.fullmatch(r"[0-9a-fA-F]{6,16}", s)) if s else False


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
    formatted = [w.upper() if w in acronyms else w.capitalize() for w in words]
    return " ".join(formatted) if formatted else raw


def resolve_item_code_and_part_name(raw_code: str, raw_name: str, lookups: dict):
    code_to_part = (lookups or {}).get("item_key_to_code", {})
    code_to_name = (lookups or {}).get("code_to_name", {})
    key_to_name = (lookups or {}).get("item_key_to_name", {})

    c_disp = normalize_text_display(raw_code)
    n_disp = normalize_text_display(raw_name)

    if normalize_text_key(c_disp) in code_to_part:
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
        if "customer" in str(col).lower() and "name" in str(col).lower():
            out[col] = out[col].apply(lambda x: code_to_cust.get(normalize_text_key(x), normalize_text_display(x)))
    return out


def prepare_display_dataframe(df: pd.DataFrame, lookups: dict, tab_name: str = "") -> pd.DataFrame:
    if df.empty:
        return df
    clean_df = df.drop(columns=["synced_at"], errors="ignore").copy()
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
    parts = [normalize_text_display(p) for p in re.split(r"[\r\n]+|\s*;\s*|\s*\|\s*", txt) if normalize_text_display(p)]
    return [(p, extract_nos_from_text(p)) for p in parts]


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
        for item_txt, qty_num in entries:
            c_part, n_part = resolve_item_code_and_part_name(item_txt, item_txt, lookups)
            resolved_item = f"{c_part} - {n_part}" if (c_part != "-" and n_part != "-") else (c_part if c_part != "-" else n_part)
            rows.append({
                "id": str(seq),
                "customer_name": c_disp,
                "so_number": normalize_text_display(r.get(so_col, "")) if so_col else "-",
                "motor_name": normalize_text_display(r.get("motor_name", "")),
                "shortage_item": resolved_item,
                "shortage_qty_nos": f"{qty_num:g}" if qty_num > 0 else "-",
                "cust_delivery_date": normalize_text_display(r.get("cust_delivery_date", "")),
                "shortage_updated_by": normalize_text_display(r.get("shortage_updated_by", "")),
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
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
        return buf.getvalue()
    except Exception:
        pass
    safe_sheet = re.sub(r"[\\/*?:\[\]]", "_", sheet_name)[:31] or "Sheet1"
    cols = list(df.columns)
    last_col = _col_letter(max(1, len(cols)))
    rows_xml = [
        "<row r='1'>" + "".join(f'<c r="{_col_letter(i+1)}1" t="inlineStr"><is><t>{escape(str(c))}</t></is></c>' for i, c in enumerate(cols)) + "</row>"
    ]
    for r_i, (_, row) in enumerate(df.iterrows(), start=2):
        cells = [f'<c r="{_col_letter(i+1)}{r_i}" t="inlineStr"><is><t>{escape(str(row[c] or ""))}</t></is></c>' for i, c in enumerate(cols)]
        rows_xml.append(f'<row r="{r_i}">{"".join(cells)}</row>')
    sheet_xml = f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><dimension ref="A1:{last_col}{len(df)+1}"/><sheetData>{"".join(rows_xml)}</sheetData></worksheet>'
    wb_xml = f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="{escape(safe_sheet)}" sheetId="1" r:id="rId1"/></sheets></workbook>'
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
    if not parsed:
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


def parse_float(val) -> float:
    cleaned = re.sub(r"[^0-9.\-]", "", str(val or ""))
    try:
        return float(cleaned) if cleaned else 0.0
    except Exception:
        return 0.0


def style_erp_dataframe(df: pd.DataFrame):
    if df.empty or len(df) > 120:
        return df

    def highlight_row(row):
        styles = [""] * len(row)
        row_cat = ""
        for col_name, val in row.items():
            if "delivery category" in str(col_name).lower():
                up = str(val).upper()
                if "DATE CROSSED" in up:
                    row_cat = "CROSSED"
                elif "WITHIN 7 DAYS" in up:
                    row_cat = "WITHIN_7_DAYS"
                elif "UPCOMING" in up:
                    row_cat = "UPCOMING"
        for i, (col_name, val) in enumerate(row.items()):
            c_low = str(col_name).lower()
            s_val = str(val).strip().upper()
            if "delivery category" in c_low:
                styles[i] = "background-color:#fee2e2;color:#991b1b;font-weight:800;" if row_cat == "CROSSED" else (
                    "background-color:#fef3c7;color:#92400e;font-weight:800;" if row_cat == "WITHIN_7_DAYS" else "background-color:#dbeafe;color:#1e40af;font-weight:800;"
                )
            elif i == 0 or c_low in ("sl.no", "id"):
                styles[i] = "background-color:#e0f2fe;color:#0c4a6e;font-weight:700;"
            elif "status" in c_low:
                if any(k in s_val for k in ("OPEN", "PENDING", "SHORTAGE", "OVERDUE", "NOT ACHIEVED")):
                    styles[i] = "background-color:#fee2e2;color:#991b1b;font-weight:700;"
                elif any(k in s_val for k in ("CLOSE", "CLOSED", "COMPLETED", "ACHIEVED", "APPROVED")):
                    styles[i] = "background-color:#dcfce7;color:#166534;font-weight:700;"
            elif "shortage" in c_low and is_meaningful_shortage(val):
                styles[i] = "background-color:#fee2e2;color:#991b1b;font-weight:700;"
        return styles

    return df.style.apply(highlight_row, axis=1)


# ================= GOOGLE SHEET SYNC =================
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
    st.session_state[f"last_sync_{tab_name}"] = time.time()
    return len(records), raw_headers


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
        name_col = next((c for c in df_c.columns if "customer" in c and "name" in c), df_c.columns[-1])
        code_cols = [c for c in df_c.columns if c not in ("id", "synced_at", name_col) and any(k in c for k in ("id", "code", "no"))]
        uniq = {}
        for _, r in df_c.iterrows():
            disp = normalize_text_display(r.get(name_col, ""))
            if disp:
                uniq.setdefault(normalize_text_key(disp), disp)
                for cc in code_cols:
                    cv = normalize_text_display(r.get(cc, ""))
                    if cv:
                        lookups["customer_code_to_name"][normalize_text_key(cv)] = disp
                        lookups["customer_name_to_code"].setdefault(normalize_text_key(disp), cv)
        lookups["customers"] = sorted(uniq.values(), key=str.lower)
    return lookups


def render_colorful_screen_dashboard(df: pd.DataFrame, page_key: str, lookups: dict):
    display_key = PAGE_LABELS.get(page_key, page_key.replace("_", " "))
    total_rows = len(df)
    open_cnt = closed_cnt = crossed_cnt = 0
    today_dt = date.today()
    if not df.empty:
        st_col = "overall_status" if "overall_status" in df.columns else next((c for c in df.columns if "status" in c), None)
        if st_col:
            up = df[st_col].astype(str).str.strip().str.upper()
            open_cnt = int(up.isin(["OPEN", "PARTIAL", "PENDING", "NOT ACHIEVED"]).sum())
            closed_cnt = int(up.isin(["CLOSE", "CLOSED", "COMPLETED", "APPROVED", "ACHIEVED"]).sum())
        d_col = next((c for c in df.columns if "delivery" in c and "date" in c), None)
        if d_col:
            crossed_cnt = sum(1 for raw_d in df[d_col].tolist() if classify_delivery_3_categories(raw_d, today_dt)[0] == "CROSSED")
    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Total ({escape(display_key)})</div><div class="kpi-val">{total_rows:,}</div><div class="kpi-detail">Live Sheet Records</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Open / Active</div><div class="kpi-val">{open_cnt:,}</div><div class="kpi-detail">Active Queue</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Date Crossed</div><div class="kpi-val">{crossed_cnt:,}</div><div class="kpi-detail">Needs Follow-Up</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Closed / Done</div><div class="kpi-val">{closed_cnt:,}</div><div class="kpi-detail">Completed</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_manage_app_console():
    if not has_action("manage_app"):
        st.error("Permission Denied: Only Admin / Manage App users can access this console.")
        return

    st.markdown('<div class="screen-heading">Manage App Console — Users, Permissions, Sync &amp; Audit</div>', unsafe_allow_html=True)
    m_tabs = st.tabs(["Users & Rights", "App & Sheet Sync", "Audit Log"])

    with m_tabs[0]:
        users_db = st.session_state["users_db"]
        rows = [
            {
                "Username": u,
                "Name": cfg.get("name", ""),
                "Role": cfg.get("role", ""),
                "Active": "Yes" if cfg.get("active", True) else "Locked",
                "Departments": ", ".join(cfg.get("departments", [])),
                "Actions": ", ".join(cfg.get("actions", [])),
            }
            for u, cfg in users_db.items()
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        st.markdown("#### Add / Update User & Permissions")
        with st.form("manage_user_form"):
            c1, c2, c3 = st.columns(3)
            u_name = c1.text_input("Username (lowercase)", placeholder="e.g. qc_lead").strip().lower()
            full_name = c2.text_input("Full Name", placeholder="e.g. QC Lead")
            role = c3.selectbox("Role Preset", list(ROLE_PRESETS.keys()))

            c4, c5 = st.columns(2)
            new_pw = c4.text_input("Password (leave blank to keep existing)", type="password")
            is_active = c5.checkbox("Account Active", value=True)

            preset = ROLE_PRESETS[role]
            depts_sel = st.multiselect("Allowed Departments", ALL_DEPT_NAMES, default=preset["departments"])
            pages_sel = st.multiselect("Allowed Screens / Sheets", ALL_PAGE_CODES, default=preset["pages"])
            actions_sel = st.multiselect("Action Permissions", ["view", "add", "edit", "export", "manage_app"], default=preset["actions"])

            if st.form_submit_button("Save User & Rights", type="primary"):
                if not u_name:
                    st.error("Username is required.")
                else:
                    existing = users_db.get(u_name, {})
                    salt = existing.get("salt") or uuid.uuid4().hex[:12]
                    pw_hash = _hash_password(new_pw, salt) if new_pw else existing.get("pw_hash") or _hash_password("ChangeMe@2026", salt)
                    users_db[u_name] = {
                        "name": full_name or existing.get("name") or u_name.title(),
                        "role": role,
                        "active": is_active,
                        "salt": salt,
                        "pw_hash": pw_hash,
                        "departments": depts_sel,
                        "pages": pages_sel,
                        "actions": actions_sel,
                    }
                    log_audit("USER_RIGHTS_SAVED", f"Updated user '{u_name}' ({role}, active={is_active})", sheet=USERS_SHEET_TAB)
                    st.success(f"Saved user '{u_name}' and permissions.")
                    st.rerun()

    with m_tabs[1]:
        st.info("Note: Browser/Streamlit Cloud 'Manage app' bar cannot be hidden from inside app.py; use PWA / Add to Home Screen on mobile.")
        c1, c2 = st.columns(2)
        if c1.button("Clear All Cache & Reload Masters", type="primary", use_container_width=True):
            st.cache_data.clear()
            st.session_state["masters_initialized"] = False
            st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
            log_audit("CACHE_CLEARED", "Cleared Streamlit cache & forced master reload")
            st.success("Cache cleared.")
            st.rerun()
        c2.download_button(
            "Download Users Config (JSON)",
            data=json.dumps(st.session_state["users_db"], indent=2).encode("utf-8"),
            file_name="users_rights_config.json",
            mime="application/json",
            use_container_width=True,
        )

    with m_tabs[2]:
        logs = st.session_state.get("audit_logs", [])
        if logs:
            st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
        else:
            st.info("No audit entries yet.")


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
    st.error("Unable to connect to Google Sheet Web App. Check WEB_APP_URL and deployment access.")
    st.stop()

ensure_masters_loaded(all_tabs)
lookups = build_reference_lookups()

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
    st.query_params.clear()

selected_dept = st.session_state["active_dept"]
dept_pages = [p for p in DEPARTMENTS[selected_dept] if can_access_page(selected_dept, p) and (p.startswith("__") or p in all_tabs)] or ["__DASHBOARD__"]
page_state_key = f"active_page_{selected_dept}"
if st.session_state.get(page_state_key) not in dept_pages:
    st.session_state[page_state_key] = dept_pages[0]

selected_page = st.session_state[page_state_key]
screen_label = PAGE_LABELS.get(selected_page, selected_page.replace("_", " "))

# Banner + User Info + Logout
hb1, hb2 = st.columns([5.2, 1.3])
hb1.markdown(
    f'<div class="erp-banner"><div class="erp-banner-title">KALPANA SUPER ERP</div>'
    f'<div class="erp-banner-sub">{escape(current_user["name"])} ({escape(current_user["role"])}) &bull; Role-Secured ERP</div></div>',
    unsafe_allow_html=True,
)
hb2.markdown("<div style='padding-top:8px;'></div>", unsafe_allow_html=True)
if hb2.button("Logout", key="erp_logout_btn", use_container_width=True):
    log_audit("LOGOUT", "User signed out")
    st.session_state["auth_user"] = None
    st.rerun()

# Hover Menu (Only Authorized Departments & Pages)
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
        menu_parts.append(f'<a class="dept-sublink{is_sel}" href="?dept={quote(d_name)}&page={quote(p_code)}" target="_self">{idx}. {escape(p_label)}</a>')
    menu_parts.append("</div></div>")
menu_parts.append("</div>")
st.markdown("".join(menu_parts), unsafe_allow_html=True)

# Action Toolbar (Permission-Gated)
st.markdown('<div class="erp-toolbar">', unsafe_allow_html=True)
tb1, tb2, tb3, tb4, tb5 = st.columns([2.6, 0.9, 0.9, 1.0, 1.2])
tb1.markdown(f'<div class="erp-screen-title">{escape(selected_dept)} &#10140; {escape(screen_label)}</div>', unsafe_allow_html=True)

if has_action("add") and selected_page != "__MANAGE_APP__":
    if tb2.button("+ New", key="tb_new_btn", type="primary", use_container_width=True):
        st.session_state["quick_action_mode"] = "add"
        st.rerun()
else:
    tb2.empty()

if has_action("edit") and selected_page != "__MANAGE_APP__":
    if tb3.button("Edit", key="tb_edit_btn", type="secondary", use_container_width=True):
        st.session_state["quick_action_mode"] = "edit"
        st.rerun()
else:
    tb3.empty()

if tb4.button("Refresh", key="tb_refresh_btn", type="secondary", use_container_width=True):
    st.session_state["masters_initialized"] = False
    if not selected_page.startswith("__"):
        pull_sheet_to_store(selected_page, force_refresh=True)
    else:
        st.session_state["cache_bust"] = int(st.session_state.get("cache_bust", 0)) + 1
    st.rerun()

live_sync = tb5.toggle("Auto-Sync", value=False, key="top_live_sync")
st.markdown("</div>", unsafe_allow_html=True)

# Main Content Routing
if selected_page == "__MANAGE_APP__":
    render_manage_app_console()
elif selected_page in ("__OVERALL_DASHBOARD__", "__DASHBOARD__", "__SO_360__"):
    df_live = apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups)
    render_colorful_screen_dashboard(df_live, selected_page, lookups)
    render_color_legend()
    if not df_live.empty:
        disp = prepare_display_dataframe(df_live.drop(columns=["synced_at"], errors="ignore"), lookups, "Live_Tracking")
        if has_action("export"):
            st.download_button(
                "Export Excel (.xlsx)",
                data=dataframe_to_xlsx_bytes(disp, sheet_name=screen_label),
                file_name=f"{screen_label.replace(' ', '_')}_{date.today()}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=420)
else:
    df = load_local_df(selected_page)
    render_colorful_screen_dashboard(df, selected_page, lookups)
    render_color_legend()

    quick_mode = st.session_state.get("quick_action_mode", "")
    if quick_mode == "add" and not has_action("add"):
        st.warning("You do not have permission to add records.")
        quick_mode = ""
    if quick_mode == "edit" and not has_action("edit"):
        st.warning("You do not have permission to edit records.")
        quick_mode = ""

    tab_names = ["List / View"]
    if has_action("add"):
        tab_names.append("Add Record")
    if has_action("edit"):
        tab_names.append("Edit Record")

    tabs = st.tabs(tab_names)
    with tabs[0]:
        q = st.text_input("Search", key=f"q_{selected_page}")
        filtered = df.drop(columns=["synced_at"], errors="ignore").copy() if not df.empty else df
        if q.strip() and not filtered.empty:
            ql = q.strip().lower()
            mask = pd.Series(False, index=filtered.index)
            for c in filtered.columns:
                mask = mask | filtered[c].astype(str).str.lower().str.contains(ql, na=False, regex=False)
            filtered = filtered[mask]
        disp = prepare_display_dataframe(filtered, lookups, selected_page)
        if not disp.empty and has_action("export"):
            st.download_button(
                "Export Excel (.xlsx)",
                data=dataframe_to_xlsx_bytes(disp, sheet_name=screen_label),
                file_name=f"{screen_label.replace(' ', '_')}_{date.today()}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        st.dataframe(style_erp_dataframe(disp), use_container_width=True, hide_index=True, height=460)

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

if live_sync:
    time.sleep(AUTO_SYNC_SECONDS)
    st.rerun()
