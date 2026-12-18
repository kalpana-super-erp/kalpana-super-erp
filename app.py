import calendar as py_cal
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
WEB_APP_URL = "https://script.google.com/macros/s/AKfycbwiOvBxU1QfLDBxul390WTcZkBrzP_lAT_MsTv3__LnlF-erzAGyFC3XClFNPIkesvkzA/exec"
SECRET_KEY = "SUPERAPP2026"
AUTO_SYNC_SECONDS = 60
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

    .cat-3-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 8px;
        margin: 6px 0 8px 0;
    }
    .cat-box {
        border-radius: 8px;
        padding: 9px 12px;
        border: 2px solid transparent;
        box-shadow: 0 3px 8px rgba(15, 23, 42, 0.08);
    }
    .cat-box.cat-crossed {
        background: linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%);
        border-color: #ef4444;
        color: #7f1d1d;
    }
    .cat-box.cat-7days {
        background: linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%);
        border-color: #f59e0b;
        color: #78350f;
    }
    .cat-box.cat-upcoming {
        background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%);
        border-color: #2563eb;
        color: #1e3a8a;
    }
    .cat-box-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 0.76rem;
        font-weight: 900;
        text-transform: uppercase;
    }
    .cat-box-count {
        font-size: 1.15rem;
        font-weight: 900;
        margin-top: 2px;
    }
    .cat-box-sub {
        font-size: 0.70rem;
        font-weight: 700;
        opacity: 0.9;
    }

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
    .hl-pill.alert-pill {
        background: #fee2e2;
        border-color: #fca5a5;
        color: #991b1b;
    }
    .hl-pill.ok-pill {
        background: #dcfce7;
        border-color: #86efac;
        color: #166534;
    }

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
    .shortage-heading {
        font-size: 0.86rem;
        font-weight: 800;
        color: #991b1b;
        border-left: 4px solid #dc2626;
        background: #fef2f2;
        padding: 6px 10px;
        border-radius: 0 5px 5px 0;
        margin: 8px 0 6px 0;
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
    .legend-title {
        font-weight: 800;
        color: #0f172a;
        margin-right: 4px;
    }
    .legend-item {
        display: inline-flex;
        align-items: center;
        gap: 5px;
    }
    .legend-swatch {
        width: 14px;
        height: 14px;
        border-radius: 3px;
        border: 1px solid rgba(15, 23, 42, 0.25);
        display: inline-block;
    }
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
    .ov-panel-title {
        font-size: 0.90rem;
        font-weight: 900;
        color: #0f172a;
    }

    .appsheet-obj-table {
        width: 100%;
        border-collapse: collapse;
        margin-top: 4px;
        background: #ffffff;
    }
    .appsheet-obj-table th {
        background: linear-gradient(180deg, #0f172a 0%, #1e3a8a 100%);
        color: #ffffff;
        font-size: 0.70rem;
        font-weight: 800;
        padding: 6px 6px;
        border: 1px solid #cbd5e1;
        text-align: left;
    }
    .appsheet-obj-table td {
        border: 1px solid #cbd5e1;
        padding: 5px 6px;
        font-size: 0.71rem;
        font-weight: 600;
        color: #0f172a;
        vertical-align: middle;
    }
    .obj-dept-banner td {
        background: linear-gradient(90deg, #e0f2fe 0%, #eff6ff 100%) !important;
        color: #0c4a6e !important;
        font-weight: 900 !important;
        font-size: 0.74rem !important;
        padding: 6px 8px !important;
    }
    .obj-task-cell { background: #f8fafc; font-weight: 800 !important; color: #0f172a !important; }
    .obj-target-cell { background: #fefce8; color: #78350f !important; font-weight: 700 !important; }
    .obj-num-cell { text-align: center !important; background: #f1f5f9; color: #1e293b !important; font-weight: 700 !important; }
    .obj-num-active { text-align: center !important; background: #dbeafe !important; color: #1e3a8a !important; font-weight: 800 !important; }
    .obj-ytd-cell { text-align: center !important; background: #f3e8ff !important; color: #6b21a8 !important; font-weight: 800 !important; }
    .obj-st-bad { text-align: center !important; background: #fee2e2 !important; color: #991b1b !important; font-weight: 800 !important; }
    .obj-st-good { text-align: center !important; background: #dcfce7 !important; color: #166534 !important; font-weight: 800 !important; }
    .obj-st-warn { text-align: center !important; background: #fef3c7 !important; color: #92400e !important; font-weight: 800 !important; }

    .cal-grid-table {
        width: 100%;
        border-collapse: collapse;
        table-layout: fixed;
        background: #ffffff;
    }
    .cal-grid-table th {
        background: linear-gradient(180deg, #1e3a8a 0%, #0284c7 100%);
        color: #ffffff;
        font-size: 0.72rem;
        font-weight: 800;
        padding: 6px 4px;
        text-align: center;
        border: 1px solid #cbd5e1;
    }
    .cal-day-cell {
        border: 1px solid #cbd5e1;
        height: 86px;
        vertical-align: top;
        padding: 3px 4px;
        background: #ffffff;
    }
    .cal-day-cell.cal-muted { background: #f8fafc; color: #94a3b8; }
    .cal-day-cell.cal-today { background: #fefce8; border: 2px solid #eab308; }
    .cal-day-num { font-size: 0.72rem; font-weight: 800; color: #1e293b; text-align: right; margin-bottom: 2px; }
    .cal-muted .cal-day-num { color: #94a3b8; }
    .cal-pill {
        font-size: 0.62rem;
        font-weight: 700;
        padding: 2px 4px;
        border-radius: 3px;
        margin-bottom: 2px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        line-height: 1.25;
    }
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
        border: 2px solid #2563eb;
        border-left: 7px solid #1d4ed8;
        border-radius: 10px;
        padding: 12px 14px;
        margin: 8px 0 12px 0;
        box-shadow: 0 8px 20px rgba(29, 78, 216, 0.16);
    }
    .live-detail-card.card-crossed {
        background: linear-gradient(135deg, #ffffff 0%, #fef2f2 60%, #fee2e2 100%);
        border-color: #dc2626;
        border-left-color: #b91c1c;
    }
    .live-detail-card.card-7days {
        background: linear-gradient(135deg, #ffffff 0%, #fffbeb 60%, #fef3c7 100%);
        border-color: #d97706;
        border-left-color: #b45309;
    }
    .live-detail-card.card-upcoming {
        background: linear-gradient(135deg, #ffffff 0%, #eff6ff 60%, #dbeafe 100%);
        border-color: #2563eb;
        border-left-color: #1d4ed8;
    }
    .live-detail-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        padding-bottom: 8px;
        margin-bottom: 10px;
        border-bottom: 2px solid #bfdbfe;
    }
    .live-detail-title { font-size: 0.98rem; font-weight: 900; color: #0f172a; }
    .live-detail-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
    .detail-box { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 7px; padding: 7px 10px; }
    .detail-box.box-alert { background: #fef2f2; border-color: #f87171; }
    .detail-box.box-ok { background: #ecfdf5; border-color: #34d399; }
    .detail-box.box-info { background: #eff6ff; border-color: #60a5fa; }
    .detail-box.box-amber { background: #fffbeb; border-color: #fbbf24; }
    .detail-k { font-size: 0.65rem; font-weight: 800; text-transform: uppercase; color: #475569; letter-spacing: 0.35px; }
    .detail-v { font-size: 0.82rem; font-weight: 700; color: #0f172a; margin-top: 2px; white-space: pre-line; word-break: break-word; }

    .perf-row-card {
        background: linear-gradient(90deg, #ffffff 0%, #f8fafc 100%);
        border: 1px solid #cbd5e1;
        border-left: 5px solid #2563eb;
        border-radius: 8px;
        padding: 8px 12px;
        margin-bottom: 6px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06);
    }
    .perf-row-card.good-card { border-left-color: #10b981; background: linear-gradient(90deg, #ffffff 0%, #ecfdf5 100%); }
    .perf-row-card.bad-card { border-left-color: #ef4444; background: linear-gradient(90deg, #ffffff 0%, #fef2f2 100%); }
    .badge-good { background: #dcfce7; color: #166534; border: 1px solid #86efac; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .badge-bad { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .badge-warn { background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }
    .badge-blue { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; padding: 2px 9px; border-radius: 999px; font-size: 0.70rem; font-weight: 800; display: inline-block; }

    .qo-card {
        background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%);
        border: 1px solid #cbd5e1;
        border-left: 6px solid #0284c7;
        border-radius: 8px;
        padding: 8px 10px;
        margin-bottom: 6px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06);
    }
    .qo-card.qo-good { border-left-color: #059669; background: linear-gradient(135deg, #ffffff 0%, #ecfdf5 100%); }
    .qo-card.qo-bad { border-left-color: #dc2626; background: linear-gradient(135deg, #ffffff 0%, #fef2f2 100%); }

    .qc-card {
        background: #ffffff;
        border: 1px solid #dce5ef;
        border-radius: 10px;
        padding: 12px 14px;
        margin-bottom: 12px;
        box-shadow: 0 1px 4px rgba(15, 23, 42, 0.06);
    }
    .qc-head {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        border-bottom: 1px solid #eef2f6;
        padding-bottom: 7px;
        margin-bottom: 9px;
    }
    .priority-badge {
        background: #d62839;
        color: #fff;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 800;
    }

    [data-testid="stDataFrame"] td,
    [data-testid="stDataFrame"] th {
        white-space: normal !important;
        word-wrap: break-word !important;
        overflow-wrap: anywhere !important;
        line-height: 1.35 !important;
    }

    button[kind="primary"], button[kind="secondary"], .stDownloadButton > button {
        min-height: 34px !important;
        padding: 0.24rem 0.55rem !important;
        font-size: 0.76rem !important;
        border-radius: 5px !important;
        font-weight: 700 !important;
        touch-action: manipulation;
    }
    .stTextInput label, .stSelectbox label, .stDateInput label {
        font-size: 0.74rem !important;
        font-weight: 600 !important;
        margin-bottom: 2px !important;
    }
    .stTextInput input, .stSelectbox > div > div, .stDateInput input {
        min-height: 34px !important;
        font-size: 0.80rem !important;
    }
    .stTabs [data-baseweb="tab"] {
        min-height: 34px !important;
        padding: 4px 10px !important;
        font-size: 0.77rem !important;
        font-weight: 600 !important;
    }

    @media (max-width: 768px) {
        .block-container {
            padding-top: 0.40rem !important;
            padding-left: 0.45rem !important;
            padding-right: 0.45rem !important;
        }
        .dept-hover-item:hover .dept-submenu {
            position: static;
            display: block;
            box-shadow: none;
            margin-top: 4px;
            max-height: 220px;
        }
        .kpi-grid, .cat-3-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
        .live-detail-grid { grid-template-columns: 1fr; gap: 6px; }
        .kpi-val { font-size: 1.05rem; }
        button[kind="primary"], button[kind="secondary"], .stDownloadButton > button {
            min-height: 38px !important;
            font-size: 0.78rem !important;
            width: 100%;
        }
        [data-testid="column"] {
            width: 100% !important;
            flex: 1 1 100% !important;
            min-width: 100% !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def normalize_text_key(val: str) -> str:
    return " ".join(str(val or "").split()).strip().lower()


def normalize_text_display(val: str) -> str:
    return " ".join(str(val or "").split()).strip()


def _looks_like_hex_id(val: str) -> bool:
    s = normalize_text_display(val)
    if not s:
        return False
    return bool(re.fullmatch(r"[0-9a-fA-F]{6,16}", s))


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
            out[col] = out[col].apply(
                lambda x: code_to_cust.get(normalize_text_key(x), normalize_text_display(x))
            )
    return out


def prepare_display_dataframe(df: pd.DataFrame, lookups: dict, tab_name: str = "") -> pd.DataFrame:
    if df.empty:
        return df
    clean_df = df.drop(columns=["synced_at"], errors="ignore").copy()
    clean_df = apply_customer_name_mapping(clean_df, lookups)
    rename_map = {}
    used_names = set()
    for c in clean_df.columns:
        nice = format_professional_header(c, tab_name)
        if nice in used_names:
            nice = f"{nice} ({c})"
        used_names.add(nice)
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
    results = []
    for part in parts:
        qty_val = extract_nos_from_text(part)
        results.append((part, qty_val))
    return results


def build_individual_shortage_df(df_source: pd.DataFrame, cust_col: str, so_col: str, sh_col: str, lookups: dict = None) -> pd.DataFrame:
    if df_source.empty or not sh_col:
        return pd.DataFrame(
            columns=[
                "id",
                "customer_name",
                "so_number",
                "motor_name",
                "shortage_item",
                "shortage_qty_nos",
                "cust_delivery_date",
                "shortage_updated_by",
            ]
        )

    code_to_cust = (lookups or {}).get("customer_code_to_name", {})
    rows = []
    seq = 1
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
            qty_str = f"{qty_num:g}" if qty_num > 0 else "-"
            rows.append(
                {
                    "id": str(seq),
                    "customer_name": c_disp,
                    "so_number": so_disp,
                    "motor_name": motor_disp,
                    "shortage_item": resolved_item,
                    "shortage_qty_nos": qty_str,
                    "cust_delivery_date": del_disp,
                    "shortage_updated_by": upd_disp,
                }
            )
            seq += 1

    return pd.DataFrame(rows)


def _pick_first_non_empty_col(df: pd.DataFrame, candidates: list):
    if df is None or df.empty:
        return None
    for cand in candidates:
        if cand in df.columns:
            has_val = df[cand].apply(lambda x: normalize_text_display(x) not in ("", "-", "NAN", "NONE"))
            if has_val.any():
                return cand
    for cand in candidates:
        if cand in df.columns:
            return cand
    return None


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
    dt_val = _extract_field_from_row(row_obj, dt_candidates)
    if dt_val:
        return dt_val
    d_col = next((c for c in work_df.columns if c == "date" or c.endswith("_date")), None)
    t_col = next((c for c in work_df.columns if c == "time" or c.endswith("_time")), None)
    d_str = normalize_text_display(row_obj.get(d_col, "")) if d_col else ""
    t_str = normalize_text_display(row_obj.get(t_col, "")) if t_col else ""
    if d_str and t_str:
        return f"{d_str} {t_str}"
    return d_str or t_str


def build_shortage_single_row_by_row_df(df_master: pd.DataFrame, df_items: pd.DataFrame, lookups: dict) -> pd.DataFrame:
    if df_items.empty:
        if df_master.empty:
            return pd.DataFrame()
        out_m = df_master.drop(columns=["synced_at"], errors="ignore").copy()
        out_m["id"] = [str(i + 1) for i in range(len(out_m))]
        return out_m

    i_work = df_items.drop(columns=["synced_at"], errors="ignore").copy()
    m_work = df_master.drop(columns=["synced_at"], errors="ignore").copy() if not df_master.empty else pd.DataFrame()

    m_by_key = {}
    default_m_so = ""
    default_m_dt = ""
    default_m_by = ""

    if not m_work.empty:
        so_candidates_m = [c for c in m_work.columns if any(k in c for k in ("so_number", "so_no", "sale_order", "order_no", "so_id"))]
        by_candidates_m = [c for c in m_work.columns if any(k in c for k in ("created_by", "updated_by", "user", "email", "author", "by"))]
        m_key_cols = [c for c in m_work.columns if c != "id" and any(k in c for k in ("shortage", "master", "_id", "key", "ref"))]
        if not m_key_cols:
            m_key_cols = [c for c in m_work.columns if c != "id"]

        for m_idx, mr in m_work.iterrows():
            if not default_m_so:
                default_m_so = _extract_field_from_row(mr, so_candidates_m)
            if not default_m_dt:
                default_m_dt = _extract_datetime_from_row(mr, m_work)
            if not default_m_by:
                default_m_by = _extract_field_from_row(mr, by_candidates_m)
            for kc in m_key_cols:
                kv = normalize_text_key(mr.get(kc, ""))
                if kv and kv not in m_by_key:
                    m_by_key[kv] = mr
            row_id_k = normalize_text_key(mr.get("id", ""))
            if row_id_k and row_id_k not in m_by_key:
                m_by_key[row_id_k] = mr
            seq_k = normalize_text_key(m_idx + 1)
            if seq_k not in m_by_key:
                m_by_key[seq_k] = mr
    else:
        so_candidates_m = []
        by_candidates_m = []

    ref_col_i = _pick_first_non_empty_col(
        i_work,
        [c for c in i_work.columns if any(k in c for k in ("shortage", "master", "_id", "key", "ref"))],
    )
    so_candidates_i = [c for c in i_work.columns if any(k in c for k in ("so_number", "so_no", "sale_order", "order_no", "so_id"))]
    by_candidates_i = [c for c in i_work.columns if any(k in c for k in ("created_by", "updated_by", "user", "email", "author", "by"))]
    code_col_i = next((c for c in i_work.columns if any(k in c for k in ("part_number", "part_no", "item_code", "material_code")) or ("item" in c and "code" in c)), None)
    name_col_i = next((c for c in i_work.columns if any(k in c for k in ("item_name", "shortage_item", "part_name", "material_name", "desc")) or ("item" in c and "name" in c)), None)
    qty_col_i = next((c for c in i_work.columns if any(k in c for k in ("qty", "nos", "quantity"))), None)
    uom_col_i = next((c for c in i_work.columns if any(k in c for k in ("uom", "unit"))), None)

    so_by_item_code = {}
    for fallback_tab in ("Live_Tracking", "SO_Master", "SO_Items"):
        df_fb = load_local_df(fallback_tab, auto_pull_if_missing=False)
        if not df_fb.empty:
            fb_so = next((c for c in df_fb.columns if any(k in c for k in ("so_number", "so_no", "sale_order"))), None)
            fb_ic = next((c for c in df_fb.columns if any(k in c for k in ("part_number", "part_no", "item_code", "shortage"))), None)
            if fb_so and fb_ic:
                for _, fbr in df_fb.iterrows():
                    s_num = normalize_text_display(fbr.get(fb_so, ""))
                    ic_raw = normalize_text_display(fbr.get(fb_ic, ""))
                    if s_num and ic_raw:
                        for tok in re.split(r"[\s,|;]+", ic_raw):
                            tk = normalize_text_key(tok)
                            if tk and tk not in so_by_item_code:
                                so_by_item_code[tk] = s_num

    rows = []
    seq = 1
    for _, ir in i_work.iterrows():
        ref_val = normalize_text_display(ir.get(ref_col_i, "")) if ref_col_i else ""
        matched_m = m_by_key.get(normalize_text_key(ref_val)) if ref_val else None
        if ref_val and matched_m is None:
            for part_ref in re.split(r"[\s,|;]+", ref_val):
                pk = normalize_text_key(part_ref)
                if pk in m_by_key:
                    matched_m = m_by_key[pk]
                    break

        raw_c = normalize_text_display(ir.get(code_col_i, "")) if code_col_i else ""
        raw_n = normalize_text_display(ir.get(name_col_i, "")) if name_col_i else ""
        c_part, n_part = resolve_item_code_and_part_name(raw_c, raw_n, lookups)

        so_val = (
            _extract_field_from_row(ir, so_candidates_i)
            or _extract_field_from_row(matched_m, so_candidates_m)
            or so_by_item_code.get(normalize_text_key(c_part), "")
            or so_by_item_code.get(normalize_text_key(raw_c), "")
            or default_m_so
        )

        q_num = parse_float(ir.get(qty_col_i, 0)) if qty_col_i else 0.0
        q_disp = f"{q_num:g}" if q_num > 0 else (normalize_text_display(ir.get(qty_col_i, "-")) if qty_col_i else "-")
        uom_disp = normalize_text_display(ir.get(uom_col_i, "NOS")) if uom_col_i else "NOS"

        dt_val = (
            _extract_datetime_from_row(ir, i_work)
            or _extract_datetime_from_row(matched_m, m_work)
            or default_m_dt
        )
        by_val = (
            _extract_field_from_row(ir, by_candidates_i)
            or _extract_field_from_row(matched_m, by_candidates_m)
            or default_m_by
        )

        rows.append(
            {
                "id": str(seq),
                "shortage_master_id": ref_val or "-",
                "so_number": so_val or "-",
                "item_code": c_part,
                "item_name": n_part,
                "qty": q_disp,
                "uom": uom_disp or "NOS",
                "date_time": dt_val or "-",
                "created_by": by_val or "-",
            }
        )
        seq += 1

    return pd.DataFrame(rows)


def _col_letter(col_idx_1based: int) -> str:
    letters = ""
    n = col_idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def dataframe_to_xlsx_bytes(df: pd.DataFrame, sheet_name: str = "Shortage_Items") -> bytes:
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
    num_cols = len(cols)
    num_rows = len(df) + 1
    last_col = _col_letter(max(1, num_cols))

    sheet_rows_xml = []
    header_cells = [
        f'<c r="{_col_letter(c_i + 1)}1" t="inlineStr"><is><t>{escape(str(c))}</t></is></c>'
        for c_i, c in enumerate(cols)
    ]
    sheet_rows_xml.append(f'<row r="1">{"".join(header_cells)}</row>')

    for r_i, (_, row) in enumerate(df.iterrows(), start=2):
        cells = []
        for c_i, col in enumerate(cols):
            val = row[col]
            ref = f"{_col_letter(c_i + 1)}{r_i}"
            if str(col).lower() in ("shortage_qty_nos", "shortage qty (nos)", "qty", "quantity", "shortage qty"):
                try:
                    num_v = float(str(val).strip())
                    cells.append(f'<c r="{ref}"><v>{num_v:g}</v></c>')
                    continue
                except Exception:
                    pass
            cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(val if val is not None else ""))}</t></is></c>')
        sheet_rows_xml.append(f'<row r="{r_i}">{"".join(cells)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<dimension ref="A1:{last_col}{num_rows}"/>'
        '<sheetViews><sheetView workbookViewId="0"/></sheetViews>'
        '<sheetFormatPr defaultRowHeight="18"/>'
        f'<sheetData>{"".join(sheet_rows_xml)}</sheetData>'
        '</worksheet>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{escape(safe_sheet)}" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )
    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )
    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )

    mem_zip = io.BytesIO()
    with zipfile.ZipFile(mem_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return mem_zip.getvalue()


def render_color_legend():
    st.markdown(
        '<div class="color-legend">'
        '<span class="legend-title">Colour Code Meaning:</span>'
        '<span class="legend-item"><span class="legend-swatch sw-crossed"></span>Date Crossed (Overdue)</span>'
        '<span class="legend-item"><span class="legend-swatch sw-7days"></span>Within 7 Days (Urgent)</span>'
        '<span class="legend-item"><span class="legend-swatch sw-upcoming"></span>Upcoming (&gt; 7 Days)</span>'
        '<span class="legend-item"><span class="legend-swatch sw-id"></span>Sl.No / Serial ID</span>'
        '<span class="legend-item"><span class="legend-swatch sw-code"></span>Sale Order / Part Code</span>'
        '<span class="legend-item"><span class="legend-swatch sw-shortage"></span>Shortage Alert</span>'
        '</div>',
        unsafe_allow_html=True,
    )


def get_financial_year_suffix(ref_date: date = None) -> str:
    d = ref_date or date.today()
    if d.month >= 4:
        return f"{d.year % 100:02d}-{(d.year + 1) % 100:02d}"
    return f"{(d.year - 1) % 100:02d}-{d.year % 100:02d}"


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
        if pd_obj is not None:
            if parsed is None or pd_obj < parsed:
                parsed = pd_obj

    if parsed is None:
        return ("NO_DATE", "No Date", None)

    diff_days = (parsed - ref_today).days
    if diff_days < 0:
        return ("CROSSED", f"Date Crossed ({abs(diff_days)}d ago)", diff_days)
    if diff_days <= 7:
        day_txt = "Today" if diff_days == 0 else f"In {diff_days}d"
        return ("WITHIN_7_DAYS", f"Within 7 Days ({day_txt})", diff_days)
    return ("UPCOMING", f"Upcoming (In {diff_days}d)", diff_days)


def attach_delivery_category_column(df: pd.DataFrame, del_col: str, today_dt: date = None) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    ref_today = today_dt or date.today()
    cat_codes = []
    cat_labels = []
    for _, r in out.iterrows():
        raw_d = r.get(del_col, "") if del_col and del_col in out.columns else ""
        c_code, c_lbl, _ = classify_delivery_3_categories(raw_d, ref_today)
        cat_codes.append(c_code)
        cat_labels.append(c_lbl)
    out["_del_cat_code"] = cat_codes
    out["delivery_bucket"] = cat_labels
    return out


def parse_float(val) -> float:
    try:
        cleaned = re.sub(r"[^0-9.\-]", "", str(val or ""))
        return float(cleaned) if cleaned else 0.0
    except Exception:
        return 0.0


def _parse_numeric_metric(val) -> float:
    s = normalize_text_display(val)
    if not s or s == "-":
        return None
    s_clean = s.replace("%", "").replace(",", "").strip()
    m = re.search(r"-?\d+(?:\.\d+)?", s_clean)
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _recompute_ytd_from_months(row_dict: dict, headers_list: list) -> str:
    month_keys = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
    nums = []
    has_pct = False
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
                if row_cat == "CROSSED":
                    styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 800; {base_wrap}"
                elif row_cat == "WITHIN_7_DAYS":
                    styles[i] = f"background-color: #fef3c7; color: #92400e; font-weight: 800; {base_wrap}"
                elif row_cat == "UPCOMING":
                    styles[i] = f"background-color: #dbeafe; color: #1e40af; font-weight: 800; {base_wrap}"
                else:
                    styles[i] = f"background-color: #f1f5f9; color: #475569; font-weight: 700; {base_wrap}"
            elif "customer delivery date" in c_low or "delivery date" in c_low:
                if row_cat == "CROSSED":
                    styles[i] = f"background-color: #fef2f2; color: #b91c1c; font-weight: 800; {base_wrap}"
                elif row_cat == "WITHIN_7_DAYS":
                    styles[i] = f"background-color: #fffbeb; color: #b45309; font-weight: 800; {base_wrap}"
                elif row_cat == "UPCOMING":
                    styles[i] = f"background-color: #eff6ff; color: #1d4ed8; font-weight: 800; {base_wrap}"
                else:
                    styles[i] = base_wrap
            elif i == 0 or c_low in ("id", "sl.no", "record id", "total_lines", "total line items", "total_orders", "total sale orders", "shortage_qty_nos", "shortage qty (nos)", "shortage qty"):
                styles[i] = f"background-color: #e0f2fe; color: #0c4a6e; font-weight: 700; text-align: center; {base_wrap}"
            elif "customer" in c_low and "name" in c_low:
                if row_cat == "CROSSED":
                    styles[i] = f"background-color: #fff1f2; color: #881337; font-weight: 700; {base_wrap}"
                elif row_cat == "WITHIN_7_DAYS":
                    styles[i] = f"background-color: #fefce8; color: #78350f; font-weight: 700; {base_wrap}"
                else:
                    styles[i] = f"background-color: #f8fafc; color: #0f172a; font-weight: 700; {base_wrap}"
            elif "code" in c_low or "number" in c_low or c_low in ("no", "revision no", "department"):
                styles[i] = f"background-color: #ecfdf5; color: #047857; font-weight: 700; {base_wrap}"
            elif "status" in c_low:
                if any(k in s_val for k in ("NOT ACHIEVED", "NOT MET", "OPEN", "PENDING", "SHORTAGE", "REJECTED", "BREAKDOWN", "BAD", "OVERDUE")):
                    styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 700; text-align: center; {base_wrap}"
                elif any(k in s_val for k in ("ACHIEVED", "MET", "CLOSE", "CLOSED", "COMPLETED", "APPROVED", "OK", "GOOD")):
                    styles[i] = f"background-color: #dcfce7; color: #166534; font-weight: 700; text-align: center; {base_wrap}"
                elif any(k in s_val for k in ("PARTIAL", "IN PROGRESS")):
                    styles[i] = f"background-color: #fef3c7; color: #92400e; font-weight: 700; text-align: center; {base_wrap}"
                else:
                    styles[i] = base_wrap
            elif "shortage" in c_low and is_meaningful_shortage(val):
                styles[i] = f"background-color: #fee2e2; color: #991b1b; font-weight: 700; {base_wrap}"
            elif has_shortage and i in (1, 2):
                styles[i] = f"background-color: #fff1f2; color: #881337; font-weight: 600; {base_wrap}"
            else:
                styles[i] = base_wrap
        return styles

    return df.style.apply(highlight_row, axis=1).set_table_styles(
        [
            {
                "selector": "th",
                "props": [
                    ("background-color", "#1e3a5f"),
                    ("color", "#ffffff"),
                    ("font-weight", "700"),
                    ("font-size", "12px"),
                    ("border", "1px solid #cbd5e1"),
                    ("padding", "6px 9px"),
                    ("white-space", "normal"),
                    ("word-wrap", "break-word"),
                    ("text-align", "left"),
                ],
            },
            {
                "selector": "td",
                "props": [
                    ("font-size", "12px"),
                    ("border-bottom", "1px solid #e2e8f0"),
                    ("padding", "5px 9px"),
                    ("white-space", "normal"),
                    ("word-wrap", "break-word"),
                    ("line-height", "1.35"),
                ],
            },
        ]
    )


@st.cache_data(ttl=120, show_spinner=False)
def cached_fetch_tabs():
    resp = requests.get(WEB_APP_URL, params={"key": SECRET_KEY}, timeout=15, verify=False)
    res = resp.json()
    return res.get("sheets", []) if res.get("ok") else []


@st.cache_data(ttl=120, show_spinner=False)
def cached_fetch_sheet_rows(tab_name: str, cache_bust: int = 0):
    resp = requests.get(
        WEB_APP_URL,
        params={"key": SECRET_KEY, "sheet": tab_name},
        timeout=25,
        verify=False,
    )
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
    mem_records = []
    row_num = 1
    for r in data_rows:
        vals = []
        for i in range(width):
            cell_val = str(r[i]).strip() if i < len(r) else ""
            if "date" in col_names[i] and "updated" not in col_names[i]:
                cell_val = normalize_display_date(cell_val)
            vals.append(cell_val)
        if any(vals):
            rec = {"id": str(row_num)}
            for c_i, c_name in enumerate(col_names):
                rec[c_name] = vals[c_i]
            mem_records.append(rec)
            row_num += 1

    st.session_state[f"mem_df_{tab_name}"] = (
        pd.DataFrame(mem_records) if mem_records else pd.DataFrame(columns=["id"] + col_names)
    )
    st.session_state[f"headers_{tab_name}"] = raw_headers
    st.session_state[f"last_sync_{tab_name}"] = time.time()
    return len(mem_records), raw_headers


def push_row_to_google(tab_name: str, action: str, data: dict, row_number: int = None):
    payload = {"key": SECRET_KEY, "action": action, "sheet": tab_name, "data": data}
    if row_number is not None:
        payload["rowNumber"] = row_number
    return requests.post(WEB_APP_URL, json=payload, timeout=30, verify=False).json()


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


def _join_unique_item_values(items_list: list, col_name: str, is_numeric: bool = False, is_currency: bool = False) -> str:
    if not col_name:
        return "-"
    if is_numeric:
        tot = sum(parse_float(it.get(col_name, 0)) for it in items_list)
        if is_currency:
            return f"{tot:.2f}" if tot > 0 else "0.00"
        return f"{tot:g}" if tot > 0 else "0"
    vals = []
    seen = set()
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
        if not motor_name_col:
            motor_name_col = next((c for c in i_work.columns if "name" in c or "desc" in c or "part" in c), None)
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
    rate_col = next((c for c in i_work.columns if "rate" in c or "price" in c), None)
    amt_col = next((c for c in i_work.columns if "total_amount" in c or "line_total" in c or "amount" in c or "total" in c), None)
    del_col = next((c for c in i_work.columns if "delivery" in c and "date" in c), None)

    combined_rows = []
    for _, mr in m_work.iterrows():
        row_dict = mr.to_dict()
        matched_items = next((items_by_key[normalize_text_key(mr.get(mc, ""))] for mc in m_link_cols if normalize_text_key(mr.get(mc, "")) in items_by_key), [])
        resolved_codes, resolved_names, seen_c, seen_n = [], [], set(), set()
        for it in matched_items:
            rc = normalize_text_display(it.get(item_code_col, "")) if item_code_col else ""
            rn = normalize_text_display(it.get(item_name_col, "")) if item_name_col else ""
            c_part, n_part = resolve_item_code_and_part_name(rc, rn, lookups)
            if c_part and c_part != "-" and normalize_text_key(c_part) not in seen_c:
                seen_c.add(normalize_text_key(c_part))
                resolved_codes.append(c_part)
            if n_part and n_part != "-" and normalize_text_key(n_part) not in seen_n:
                seen_n.add(normalize_text_key(n_part))
                resolved_names.append(n_part)
        row_dict["combined_items_count"] = str(len(matched_items))
        if item_code_col:
            row_dict[item_code_col] = " | ".join(resolved_codes) if resolved_codes else "-"
        if item_name_col:
            row_dict[item_name_col] = " | ".join(resolved_names) if resolved_names else "-"
        if qty_col and qty_col not in row_dict:
            row_dict["combined_qty"] = _join_unique_item_values(matched_items, qty_col, is_numeric=True)
        if rate_col and rate_col not in row_dict:
            row_dict["combined_rate"] = _join_unique_item_values(matched_items, rate_col)
        if amt_col and amt_col not in row_dict:
            row_dict["combined_amount"] = _join_unique_item_values(matched_items, amt_col, is_numeric=True, is_currency=True)
        if del_col and del_col not in row_dict:
            row_dict["combined_delivery_date"] = _join_unique_item_values(matched_items, del_col)
        combined_rows.append(row_dict)
    return pd.DataFrame(combined_rows)


def build_combined_sale_order_df(df_master: pd.DataFrame, df_items: pd.DataFrame) -> pd.DataFrame:
    return build_combined_master_items_df("SO_Master", df_master, df_items, ["SO Number", "SO_Number", "SO No", "SO Master ID"], {})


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
                for m in re.findall(rf"\b{re.escape(prefix)}[-_]?0*(\d+)\b", str(raw_val or ""), flags=re.IGNORECASE):
                    try:
                        max_num = max(max_num, int(m))
                    except ValueError:
                        pass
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
    lookups = {
        "customers": [],
        "customer_code_to_name": {},
        "customer_name_to_code": {},
        "motors": [],
        "motor_uom_map": {},
        "item_codes": [],
        "item_names": [],
        "code_to_name": {},
        "code_to_uom": {},
        "item_key_to_code": {},
        "item_key_to_name": {},
        "suppliers": [],
    }
    df_c = load_local_df("Customer_Master", auto_pull_if_missing=False)
    if not df_c.empty:
        name_col = next((c for c in df_c.columns if "customer" in c and "name" in c), None) or (
            df_c.columns[2] if len(df_c.columns) > 2 else df_c.columns[1]
        )
        code_cols = [c for c in df_c.columns if c not in ("id", "synced_at", name_col) and any(k in c for k in ("id", "code", "key", "ref", "no"))]
        if not code_cols and len(df_c.columns) > 1 and df_c.columns[1] != name_col:
            code_cols = [df_c.columns[1]]

        uniq_c = {}
        for _, r in df_c.iterrows():
            disp = normalize_text_display(r.get(name_col, ""))
            if not disp:
                continue
            disp_key = normalize_text_key(disp)
            uniq_c.setdefault(disp_key, disp)
            primary_code = ""
            for cc in code_cols:
                c_val = normalize_text_display(r.get(cc, ""))
                if c_val:
                    lookups["customer_code_to_name"][normalize_text_key(c_val)] = disp
                    if not primary_code:
                        primary_code = c_val
            if primary_code and disp_key not in lookups["customer_name_to_code"]:
                lookups["customer_name_to_code"][disp_key] = primary_code
        lookups["customers"] = sorted(uniq_c.values(), key=str.lower)

    df_m = load_local_df("Motor_Master", auto_pull_if_missing=False)
    if not df_m.empty:
        m_col = next((c for c in df_m.columns if "motor" in c and "name" in c), None) or df_m.columns[1]
        u_col = next((c for c in df_m.columns if "uom" in c or "unit" in c), None)
        uniq_m = {}
        for _, r in df_m.iterrows():
            m_disp = normalize_text_display(r[m_col])
            if m_disp and normalize_text_key(m_disp) not in uniq_m:
                uniq_m[normalize_text_key(m_disp)] = m_disp
                if u_col:
                    lookups["motor_uom_map"][m_disp] = normalize_text_display(r[u_col])
        lookups["motors"] = sorted(uniq_m.values(), key=str.lower)

    df_i = load_local_df("Items_Master", auto_pull_if_missing=False)
    if not df_i.empty:
        c_col = next((c for c in df_i.columns if any(k in c for k in ("part_number", "part_no", "item_code", "material_code")) or ("item" in c and "code" in c)), None) or (
            df_i.columns[1] if len(df_i.columns) > 1 else df_i.columns[0]
        )
        n_col = next((c for c in df_i.columns if c != c_col and any(k in c for k in ("part_name", "item_name", "material_name", "description", "desc", "item_desc", "spec"))), None)
        u_col = next((c for c in df_i.columns if "uom" in c or "unit" in c), None)
        key_cols = [c for c in df_i.columns if c not in ("id", "synced_at", c_col, n_col) and any(k in c for k in ("id", "key", "ref", "no", "code"))]

        codes, names = [], []
        for idx_r, r in df_i.iterrows():
            ic = normalize_text_display(r.get(c_col, ""))
            iname = normalize_text_display(r.get(n_col, "")) if n_col and not _looks_like_hex_id(r.get(n_col, "")) else ""
            iuom = normalize_text_display(r.get(u_col, "")) if u_col else ""
            if ic:
                codes.append(ic)
                if iname:
                    lookups["code_to_name"][ic] = iname
                    lookups["code_to_name"][normalize_text_key(ic)] = iname
                if iuom:
                    lookups["code_to_uom"][ic] = iuom
            if iname:
                names.append(iname)
            for kc in key_cols:
                kv = normalize_text_key(r.get(kc, ""))
                if kv:
                    if ic:
                        lookups["item_key_to_code"][kv] = ic
                    if iname:
                        lookups["item_key_to_name"][kv] = iname
            row_serial_key = normalize_text_key(idx_r + 1)
            if ic and row_serial_key not in lookups["item_key_to_code"]:
                lookups["item_key_to_code"][row_serial_key] = ic
            if iname and row_serial_key not in lookups["item_key_to_name"]:
                lookups["item_key_to_name"][row_serial_key] = iname
        lookups["item_codes"] = sorted(set(codes), key=str.lower)
        lookups["item_names"] = sorted(set(names), key=str.lower)

    df_s = load_local_df("Supplier Master", auto_pull_if_missing=False)
    if not df_s.empty:
        s_col = next((c for c in df_s.columns if "supplier" in c and "name" in c), None) or (
            df_s.columns[2] if len(df_s.columns) > 2 else df_s.columns[1]
        )
        uniq_s = {}
        for x in df_s[s_col].tolist():
            s_disp = normalize_text_display(x)
            if s_disp and normalize_text_key(s_disp) not in uniq_s:
                uniq_s[normalize_text_key(s_disp)] = s_disp
        lookups["suppliers"] = sorted(uniq_s.values(), key=str.lower)

    return lookups


def is_auto_serial_field(header_label: str) -> bool:
    return header_label.strip().lower() in (
        "so number", "so no", "sale order no", "po id", "po number", "po no",
        "grn_id", "grn id", "wo_id", "wo id", "capa_id", "capa id",
        "ecr_id", "ecr id", "kaizen_id", "mom_id", "invoice_no", "invoice no", "dc_no", "dc no",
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
    if "status" in hl:
        return ["OPEN", "PARTIAL", "CLOSED", "PENDING", "APPROVED", "REJECTED", "COMPLETED", "Achieved", "Not Achieved"]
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


def render_smart_input(col_ui, header: str, default_val: str, key_prefix: str, lookups: dict, form_state: dict, tab_name: str = ""):
    hl = header.strip().lower()
    widget_key = f"{key_prefix}_{header}"
    is_add = key_prefix.startswith("add_") or key_prefix.startswith("md_p_") or key_prefix.startswith("md_c_") or key_prefix.startswith("nc_add")
    display_label = format_professional_header(to_col_name(header, 0), tab_name) if to_col_name(header, 0) in PROFESSIONAL_COLUMN_MAP else header

    if "customer" in hl and "name" in hl and default_val:
        code_map = lookups.get("customer_code_to_name", {})
        default_val = code_map.get(normalize_text_key(default_val), default_val)

    formula_val = compute_appsheet_formula_value(header, form_state.get("values_so_far", {}))
    if formula_val is not None and (is_add or not default_val):
        default_val = formula_val

    if is_add and not default_val and (
        hl.endswith(" id") or hl.endswith("_id")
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

    if "date" in hl and "updated" not in hl and "debit" not in hl:
        chosen_date = col_ui.date_input(display_label, value=parse_to_date(default_val), format="DD/MM/YYYY", key=widget_key)
        formatted_dt = chosen_date.strftime("%d/%m/%Y") if isinstance(chosen_date, date) else str(chosen_date)
        form_state.setdefault("values_so_far", {})[header] = formatted_dt
        return formatted_dt

    options = smart_field_options(header, lookups)
    if options:
        opts = [""] + options
        if default_val and default_val not in opts:
            opts.insert(1, default_val)
        idx = opts.index(default_val) if default_val in opts else 0
        chosen = col_ui.selectbox(display_label, options=opts, index=idx, key=widget_key)
        if ("item" in hl and ("code" in hl or "part" in hl)) or hl == "child item code":
            form_state["selected_item_code"] = chosen
        if "motor" in hl and "name" in hl:
            form_state["selected_motor"] = chosen
        form_state.setdefault("values_so_far", {})[header] = chosen
        return chosen

    val = col_ui.text_input(display_label, value=default_val, key=widget_key)
    form_state.setdefault("values_so_far", {})[header] = val
    return val


def normalize_outgoing_payload(tab_name: str, row_dict: dict, lookups: dict, existing_row: pd.Series = None) -> dict:
    if tab_name == "Customer_Master":
        return dict(row_dict)
    name_to_code = lookups.get("customer_name_to_code", {})
    code_to_name = lookups.get("customer_code_to_name", {})
    if not name_to_code:
        return dict(row_dict)

    uses_code_in_sheet = False
    if existing_row is not None:
        for k, v in existing_row.items():
            if "customer" in str(k).lower() and "name" in str(k).lower() and normalize_text_key(v) in code_to_name:
                uses_code_in_sheet = True
                break
    else:
        df_existing = load_local_df(tab_name, auto_pull_if_missing=False)
        if not df_existing.empty:
            c_col = next((c for c in df_existing.columns if "customer" in c and "name" in c), None)
            if c_col:
                sample_vals = [normalize_text_key(x) for x in df_existing[c_col].dropna().tolist() if str(x).strip()]
                if sample_vals and any(sv in code_to_name for sv in sample_vals[:25]):
                    uses_code_in_sheet = True

    cleaned = dict(row_dict)
    if uses_code_in_sheet:
        for h_key, val in cleaned.items():
            if "customer" in str(h_key).lower() and "name" in str(h_key).lower() and val:
                mapped_code = name_to_code.get(normalize_text_key(val))
                if mapped_code:
                    cleaned[h_key] = mapped_code
    return cleaned


def render_colorful_screen_dashboard(df: pd.DataFrame, page_key: str, lookups: dict):
    display_key = PAGE_LABELS.get(page_key, page_key.replace("_", " "))
    total_rows = len(df)
    open_cnt, closed_cnt = 0, 0
    if not df.empty:
        status_col = "overall_status" if "overall_status" in df.columns else next((c for c in df.columns if "status" in c), None)
        if status_col:
            st_upper = df[status_col].astype(str).str.strip().str.upper()
            open_cnt = int(st_upper.isin(["OPEN", "PARTIAL", "PENDING", "NOT ACHIEVED", "NOT MET"]).sum())
            closed_cnt = int(st_upper.isin(["CLOSE", "CLOSED", "COMPLETED", "APPROVED", "ACHIEVED", "MET", "GOOD"]).sum())

    open_pct = round((open_cnt / total_rows) * 100, 1) if total_rows > 0 else 0.0
    closed_pct = round((closed_cnt / total_rows) * 100, 1) if total_rows > 0 else 0.0
    date_cross_cnt = 0
    today_dt = date.today()

    if page_key == "SO_Master" and not df.empty:
        df_items_so = load_local_df("SO_Items", auto_pull_if_missing=True)
        df_so_eval = build_combined_sale_order_df(df, df_items_so)
        del_col = next((c for c in df_so_eval.columns if "delivery" in c and "date" in c), None)
        st_col_so = next((c for c in df_so_eval.columns if "status" in c), None)
        if del_col:
            for _, r in df_so_eval.iterrows():
                if str(r.get(st_col_so, "")).strip().upper() in ("CLOSE", "CLOSED", "COMPLETED"):
                    continue
                if classify_delivery_3_categories(r.get(del_col, ""), today_dt)[0] == "CROSSED":
                    date_cross_cnt += 1
    elif not df.empty:
        date_cols = [c for c in df.columns if "date" in c and "updated" not in c and "synced" not in c]
        target_d_col = next((c for c in date_cols if "delivery" in c or "due" in c or "target" in c or "plan" in c), None) or (date_cols[0] if date_cols else None)
        if target_d_col:
            date_cross_cnt = sum(1 for raw_d in df[target_d_col].tolist() if classify_delivery_3_categories(raw_d, today_dt)[0] == "CROSSED")

    date_cross_pct = round((date_cross_cnt / total_rows) * 100, 1) if total_rows > 0 else 0.0
    sync_time = time.strftime("%I:%M:%S %p")
    third_label = "Date Cross Sale Order" if page_key == "SO_Master" else "Date Cross Records"
    fourth_label = "Closed Sale Order" if page_key == "SO_Master" else "Closed / Achieved"

    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Total ({escape(display_key)})</div><div class="kpi-val">{total_rows:,}</div><div class="kpi-detail">All Records: {total_rows:,} (100%) &bull; Live Sheet</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Open / Active</div><div class="kpi-val">{open_cnt:,} / {total_rows:,} ({open_pct}%)</div><div class="kpi-detail">Active: {open_cnt:,} of {total_rows:,} ({open_pct}%) &bull; {escape(sync_time)}</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">{escape(third_label)}</div><div class="kpi-val">{date_cross_cnt:,} / {total_rows:,} ({date_cross_pct}%)</div><div class="kpi-detail">Crossed: {date_cross_cnt:,} of {total_rows:,} ({date_cross_pct}%)</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">{escape(fourth_label)}</div><div class="kpi-val">{closed_cnt:,} / {total_rows:,} ({closed_pct}%)</div><div class="kpi-detail">Closed: {closed_cnt:,} of {total_rows:,} ({closed_pct}%)</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def _classify_delivery_state(del_dt: date, status_str: str, today_dt: date) -> str:
    st_up = normalize_text_display(status_str).upper()
    if any(k in st_up for k in ("CLOSE", "CLOSED", "COMPLETED", "DISPATCHED", "DELIVERED", "BILLED")):
        return "completed"
    return "crossed" if (del_dt and del_dt < today_dt) else "upcoming"


def _find_month_column(df: pd.DataFrame, month_num: int):
    full_m = py_cal.month_name[month_num].lower()
    short_m = py_cal.month_abbr[month_num].lower()
    for c in df.columns:
        cl = str(c).strip().lower()
        if cl == full_m or cl == short_m or cl.startswith(short_m + "_") or cl.endswith("_" + short_m) or ("_" + short_m + "_") in cl:
            return c
    return None


def _render_quality_objectives_panel(df_qo_src: pd.DataFrame, qo_source_name: str, today_dt: date):
    st.markdown('<div class="ov-panel">', unsafe_allow_html=True)
    st.markdown(
        '<div class="ov-panel-head"><div class="ov-panel-title">Quality Objectives (AppSheet Table View)</div><span class="badge-blue">Department-Wise</span></div>',
        unsafe_allow_html=True,
    )
    if df_qo_src.empty:
        st.info("Quality Objectives sheet is empty or not synced yet. Click Refresh above.")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    yr_c = next((c for c in df_qo_src.columns if c == "year" or c.endswith("_year")), None)
    dp_c = next((c for c in df_qo_src.columns if "department" in c or c == "dept"), None)
    rec_c = next((c for c in df_qo_src.columns if any(k in c for k in ("record_id", "rec_id", "objective_id"))), None)
    tsk_c = next((c for c in df_qo_src.columns if any(k in c for k in ("task_name", "objective_name", "kpi_name", "objective"))), None)
    key_c = next((c for c in df_qo_src.columns if any(k in c for k in ("objective_key", "obj_key", "key"))), None)
    tgt_c = next((c for c in df_qo_src.columns if any(k in c for k in ("target_plan_display", "target_plan", "target_uom", "target"))), None)
    rsp_c = next((c for c in df_qo_src.columns if any(k in c for k in ("responsible_person", "owner", "person", "assignee"))), None)
    st_c = next((c for c in df_qo_src.columns if "status" in c), None)
    ytd_c = next((c for c in df_qo_src.columns if "ytd" in c), None)

    qf1, qf2, qf3 = st.columns([1.4, 1.6, 1.8])
    yr_list = ["ALL YEARS"] + (sorted({normalize_text_display(x) for x in df_qo_src[yr_c].tolist() if normalize_text_display(x)}, reverse=True) if yr_c else [])
    sel_yr = qf1.selectbox("Year", yr_list, key="ov_appsheet_qo_yr")

    dp_list = ["ALL DEPTS"] + (sorted({normalize_text_display(x) for x in df_qo_src[dp_c].tolist() if normalize_text_display(x)}, key=str.lower) if dp_c else [])
    sel_dp = qf2.selectbox("Department", dp_list, key="ov_appsheet_qo_dp")

    st.session_state.setdefault("ov_qo_edit_open", False)
    qo_work = df_qo_src.copy()
    if yr_c and sel_yr != "ALL YEARS":
        qo_work = qo_work[qo_work[yr_c].apply(normalize_text_display) == sel_yr]
    if dp_c and sel_dp != "ALL DEPTS":
        qo_work = qo_work[qo_work[dp_c].apply(normalize_text_display) == sel_dp]

    qf3.markdown("<div style='padding-top:22px;'></div>", unsafe_allow_html=True)
    if qf3.button("Quick Update Objective", key="ov_qo_quick_upd_btn", type="primary", use_container_width=True):
        st.session_state["ov_qo_edit_open"] = not st.session_state["ov_qo_edit_open"]
        st.rerun()

    if st.session_state["ov_qo_edit_open"] and not qo_work.empty:
        qo_headers = st.session_state.get(f"headers_{qo_source_name}") or pull_sheet_to_store(qo_source_name)[1]
        pick_map, pick_labels = {}, []
        for r_i, qr in qo_work.iterrows():
            t_s = normalize_text_display(qr.get(tsk_c, "")) if tsk_c else ""
            k_s = normalize_text_display(qr.get(key_c, "")) if key_c else ""
            d_s = normalize_text_display(qr.get(dp_c, "")) if dp_c else ""
            y_s = normalize_text_display(qr.get(yr_c, "")) if yr_c else ""
            lbl = f"[{d_s}] {t_s or k_s or f'Row {r_i + 1}'} ({y_s})"
            if lbl in pick_map:
                lbl = f"{lbl} #{r_i + 1}"
            pick_map[lbl] = (r_i, qr)
            pick_labels.append(lbl)

        picked_lbl = st.selectbox("Select Objective Row to Update", pick_labels, key="ov_qo_row_pick")
        orig_idx, cur_qr = pick_map[picked_lbl]
        sheet_rn = int(orig_idx) + 2

        with st.container(border=True):
            upd_d = {}
            uc1, uc2 = st.columns(2)
            for h_i, h_n in enumerate(qo_headers):
                hn = str(h_n or "").strip()
                if not hn:
                    continue
                c_db = to_col_name(hn, h_i)
                cv = normalize_text_display(cur_qr.get(c_db, ""))
                hl = hn.lower()
                if "status" in hl:
                    s_opts = ["", "Not Achieved", "Achieved", "Not Met", "Met", "On Track", "In Progress", "Closed"]
                    if cv and cv not in s_opts:
                        s_opts.insert(1, cv)
                    upd_d[hn] = uc1.selectbox(hn, s_opts, index=s_opts.index(cv) if cv in s_opts else 0, key=f"ov_qo_inp_{hn}")
                elif any(k in hl for k in ("target", "ytd", "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")):
                    t_ui = uc1 if (h_i % 2 == 0) else uc2
                    upd_d[hn] = t_ui.text_input(hn, value=cv, key=f"ov_qo_inp_{hn}")
                else:
                    upd_d[hn] = cv

            ytd_h = next((h for h in qo_headers if "ytd" in str(h).lower()), None)
            if ytd_h:
                re_ytd = _recompute_ytd_from_months(upd_d, qo_headers)
                if re_ytd:
                    upd_d[ytd_h] = re_ytd

            b_s1, b_s2 = st.columns(2)
            if b_s1.button("Save Objective Update", key="ov_qo_save_btn", type="primary", use_container_width=True):
                with st.spinner("Updating Quality Objective..."):
                    res_u = push_row_to_google(qo_source_name, "update", upd_d, row_number=sheet_rn)
                    if res_u.get("ok"):
                        pull_sheet_to_store(qo_source_name, force_refresh=True)
                        st.session_state["ov_qo_edit_open"] = False
                        st.success("Quality Objective updated!")
                        st.rerun()
                    else:
                        st.error(f"Update failed: {res_u.get('error')}")
            if b_s2.button("Cancel", key="ov_qo_cancel_btn", use_container_width=True):
                st.session_state["ov_qo_edit_open"] = False
                st.rerun()

    if qo_work.empty:
        st.info("No Quality Objectives match the selected filter.")
    else:
        m_cols_found = [(m, _find_month_column(qo_work, m)) for m in range(1, 13) if _find_month_column(qo_work, m)]
        tbl_parts = [
            '<div style="overflow-x:auto;"><table class="appsheet-obj-table"><thead><tr>'
            '<th>Task_Name</th><th>Objective_Key</th><th>Record_ID</th><th>Year</th>'
            '<th>Target_Plan</th><th>Responsible_Person</th><th>Status</th>'
        ]
        for m, _ in m_cols_found:
            tbl_parts.append(f'<th style="text-align:center;">{escape(py_cal.month_abbr[m])}</th>')
        tbl_parts.append('<th style="text-align:center;">YTD_Avg</th></tr></thead><tbody>')

        grp_field = dp_c or "_dept_grp"
        if grp_field == "_dept_grp":
            qo_work = qo_work.copy()
            qo_work["_dept_grp"] = "General"
        total_col_span = 8 + len(m_cols_found)

        for dept_val, d_grp in qo_work.groupby(grp_field, sort=True):
            d_name = normalize_text_display(dept_val) or "General"
            tbl_parts.append(f'<tr class="obj-dept-banner"><td colspan="{total_col_span}">{escape(d_name)} ({len(d_grp)})</td></tr>')
            for _, qr in d_grp.iterrows():
                t_v = normalize_text_display(qr.get(tsk_c, "-")) if tsk_c else "-"
                k_v = normalize_text_display(qr.get(key_c, "-")) if key_c else "-"
                r_v = normalize_text_display(qr.get(rec_c, "-")) if rec_c else "-"
                y_v = normalize_text_display(qr.get(yr_c, "-")) if yr_c else "-"
                tg_v = normalize_text_display(qr.get(tgt_c, "-")) if tgt_c else "-"
                rp_v = normalize_text_display(qr.get(rsp_c, "-")) if rsp_c else "-"
                st_v = normalize_text_display(qr.get(st_c, "-")) if st_c else "-"
                yt_v = normalize_text_display(qr.get(ytd_c, "-")) if ytd_c else "-"

                st_up = st_v.upper()
                if any(k in st_up for k in ("NOT ACHIEVED", "NOT MET", "BAD", "OVERDUE", "FAIL")):
                    st_cls = "obj-st-bad"
                elif any(k in st_up for k in ("ACHIEVED", "MET", "GOOD", "OK", "ON TRACK", "CLOSED")):
                    st_cls = "obj-st-good"
                else:
                    st_cls = "obj-st-warn"

                tbl_parts.append(
                    f'<tr><td class="obj-task-cell">{escape(t_v)}</td><td>{escape(k_v)}</td><td>{escape(r_v)}</td>'
                    f'<td>{escape(y_v)}</td><td class="obj-target-cell">{escape(tg_v)}</td><td>{escape(rp_v)}</td><td class="{st_cls}">{escape(st_v)}</td>'
                )
                for _, mc_name in m_cols_found:
                    mv_disp = normalize_text_display(qr.get(mc_name, "")) or "-"
                    mv_num = _parse_numeric_metric(mv_disp)
                    m_cell_cls = "obj-num-active" if (mv_num is not None and mv_num != 0.0) else "obj-num-cell"
                    tbl_parts.append(f'<td class="{m_cell_cls}">{escape(mv_disp)}</td>')
                tbl_parts.append(f'<td class="obj-ytd-cell">{escape(yt_v)}</td></tr>')
        tbl_parts.append("</tbody></table></div>")
        st.markdown("".join(tbl_parts), unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)


def _render_delivery_calendar_panel(schedule_records: list, events_by_date: dict, today_dt: date, lookups: dict):
    st.markdown('<div class="ov-panel">', unsafe_allow_html=True)
    st.markdown(
        '<div class="ov-panel-head"><div class="ov-panel-title">Delivery Motor Plan Calendar</div><span class="badge-blue">Monthly View</span></div>',
        unsafe_allow_html=True,
    )
    avail_years = sorted({r["year"] for r in schedule_records} | {today_dt.year, today_dt.year - 1, today_dt.year + 1}, reverse=True)
    cur_y = int(st.session_state["ov_cal_year"])
    cur_m = int(st.session_state["ov_cal_month"])
    if cur_y not in avail_years:
        cur_y = today_dt.year if today_dt.year in avail_years else avail_years[0]
        st.session_state["ov_cal_year"] = cur_y

    c_nav1, c_nav2, c_nav3, c_nav4, c_nav5 = st.columns([0.8, 1.4, 1.8, 0.8, 1.0])
    if c_nav1.button("<", key="cal_prev_m_btn", use_container_width=True):
        st.session_state["ov_cal_month"] = 12 if cur_m == 1 else cur_m - 1
        if cur_m == 1:
            st.session_state["ov_cal_year"] = cur_y - 1
        st.rerun()

    m_names = [py_cal.month_name[m] for m in range(1, 13)]
    picked_m_name = c_nav2.selectbox("Month", m_names, index=cur_m - 1, key="cal_month_sel", label_visibility="collapsed")
    st.session_state["ov_cal_month"] = m_names.index(picked_m_name) + 1

    picked_y_val = c_nav3.selectbox("Year", avail_years, index=avail_years.index(cur_y), key="cal_year_sel", label_visibility="collapsed")
    st.session_state["ov_cal_year"] = int(picked_y_val)

    if c_nav4.button(">", key="cal_next_m_btn", use_container_width=True):
        st.session_state["ov_cal_month"] = 1 if cur_m == 12 else cur_m + 1
        if cur_m == 12:
            st.session_state["ov_cal_year"] = cur_y + 1
        st.rerun()

    if c_nav5.button("Today", key="cal_today_btn", use_container_width=True):
        st.session_state["ov_cal_year"] = today_dt.year
        st.session_state["ov_cal_month"] = today_dt.month
        st.rerun()

    show_y = int(st.session_state["ov_cal_year"])
    show_m = int(st.session_state["ov_cal_month"])
    cal_matrix = py_cal.Calendar(firstweekday=0).monthdatescalendar(show_y, show_m)
    cal_html = ['<table class="cal-grid-table"><thead><tr><th>Mon</th><th>Tue</th><th>Wed</th><th>Thu</th><th>Fri</th><th>Sat</th><th>Sun</th></tr></thead><tbody>']
    for week_dates in cal_matrix:
        cal_html.append("<tr>")
        for d_cell in week_dates:
            cell_classes = ["cal-day-cell"]
            if d_cell.month != show_m:
                cell_classes.append("cal-muted")
            if d_cell == today_dt:
                cell_classes.append("cal-today")
            day_items = events_by_date.get(d_cell, [])
            pills_html = [f'<div class="cal-pill pill-{it["state"]}" title="{escape(it["pill_label"])}">{escape(it["pill_label"])}</div>' for it in day_items[:2]]
            if len(day_items) > 2:
                pills_html.append(f'<div class="cal-more-txt">+{len(day_items) - 2} more</div>')
            cal_html.append(f'<td class="{" ".join(cell_classes)}"><div class="cal-day-num">{d_cell.day}</div>{"".join(pills_html)}</td>')
        cal_html.append("</tr>")
    cal_html.append("</tbody></table>")
    st.markdown("".join(cal_html), unsafe_allow_html=True)

    st.markdown(
        '<div class="cal-legend-row"><span class="cal-leg-pill cal-leg-blue">Upcoming = Blue</span>'
        '<span class="cal-leg-pill cal-leg-red">Crossed = Red</span>'
        '<span class="cal-leg-pill cal-leg-green">Completed = Green</span></div>',
        unsafe_allow_html=True,
    )

    month_recs = [r for r in schedule_records if r["year"] == show_y and r["month"] == show_m]
    st.markdown(f'<div class="screen-heading">{escape(py_cal.month_name[show_m])} {show_y} Delivery Motor Plans ({len(month_recs)})</div>', unsafe_allow_html=True)
    if month_recs:
        m_list_df = pd.DataFrame(
            [
                {
                    "id": str(i + 1),
                    "delivery_date": mr["delivery_date"],
                    "customer_name": mr["customer_name"],
                    "so_number": mr["so_number"],
                    "motor_name": mr["motor_name"],
                    "order_qty": mr["order_qty"],
                    "status": mr["status"],
                    "shortage_items": mr["shortage_items"],
                }
                for i, mr in enumerate(month_recs)
            ]
        )
        st.dataframe(style_erp_dataframe(prepare_display_dataframe(m_list_df, lookups, "Live_Tracking")), use_container_width=True, hide_index=True, height=240)
    else:
        st.info(f"No delivery motor plans scheduled in {py_cal.month_name[show_m]} {show_y}.")
    st.markdown("</div>", unsafe_allow_html=True)


def render_overall_dashboard_calendar_view(df_live: pd.DataFrame, lookups: dict):
    today_dt = date.today()
    cust_col = next((c for c in df_live.columns if "customer" in c and "name" in c), None) if not df_live.empty else None
    so_col = next((c for c in df_live.columns if "so_number" in c or "so_no" in c), None) if not df_live.empty else None
    motor_col = next((c for c in df_live.columns if "motor_name" in c or "motor" in c or "part_name" in c), None) if not df_live.empty else None
    qty_col = next((c for c in df_live.columns if "order_qty" in c or "qty" in c), None) if not df_live.empty else None
    del_col = next((c for c in df_live.columns if "delivery" in c and "date" in c), None) if not df_live.empty else None
    st_col = ("overall_status" if "overall_status" in df_live.columns else next((c for c in df_live.columns if "status" in c), None)) if not df_live.empty else None
    sh_col = ("shortage_items" if "shortage_items" in df_live.columns else next((c for c in df_live.columns if "shortage" in c), None)) if not df_live.empty else None

    schedule_records, events_by_date = [], {}
    upcoming_cnt = crossed_cnt = completed_cnt = 0

    if not df_live.empty and del_col:
        for _, r in df_live.iterrows():
            raw_del = normalize_text_display(r.get(del_col, ""))
            if not raw_del or raw_del == "-":
                continue
            st_val = normalize_text_display(r.get(st_col, "")) if st_col else "OPEN"
            c_val = normalize_text_display(r.get(cust_col, "")) if cust_col else "-"
            so_val = normalize_text_display(r.get(so_col, "")) if so_col else "-"
            m_val = normalize_text_display(r.get(motor_col, "")) if motor_col else "-"
            q_val = normalize_text_display(r.get(qty_col, "")) if qty_col else "-"
            sh_val = normalize_text_display(r.get(sh_col, "")) if sh_col else "-"

            for d_part in raw_del.split("|"):
                parsed_d = try_parse_date(d_part.strip())
                if not parsed_d:
                    continue
                state_key = _classify_delivery_state(parsed_d, st_val, today_dt)
                if state_key == "upcoming":
                    upcoming_cnt += 1
                elif state_key == "crossed":
                    crossed_cnt += 1
                else:
                    completed_cnt += 1
                pill_lbl = f"{so_val} • {m_val}" if (so_val != "-" and m_val != "-") else (m_val if m_val != "-" else so_val)
                rec_obj = {
                    "delivery_date_obj": parsed_d,
                    "delivery_date": parsed_d.strftime("%d/%m/%Y"),
                    "year": parsed_d.year,
                    "month": parsed_d.month,
                    "customer_name": c_val or "-",
                    "so_number": so_val or "-",
                    "motor_name": m_val or "-",
                    "order_qty": q_val or "-",
                    "status": st_val or "OPEN",
                    "shortage_items": sh_val or "-",
                    "state": state_key,
                    "pill_label": pill_lbl,
                }
                schedule_records.append(rec_obj)
                events_by_date.setdefault(parsed_d, []).append(rec_obj)

    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Upcoming Delivery Plan</div><div class="kpi-val">{upcoming_cnt:,}</div><div class="kpi-detail">Blue Calendar &bull; Scheduled / Future</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Date Crossed / Overdue</div><div class="kpi-val">{crossed_cnt:,}</div><div class="kpi-detail">Red Calendar &bull; Past Due Action</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Completed / Dispatched</div><div class="kpi-val">{completed_cnt:,}</div><div class="kpi-detail">Green Calendar &bull; Closed / Done</div></div>'
        f'<div class="kpi-card kpi-purple"><div class="kpi-label">Total Scheduled Plans</div><div class="kpi-val">{len(schedule_records):,}</div><div class="kpi-detail">Calendar + AppSheet Objectives Table</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    df_qo_src = load_local_df("Quality_Objectives_History")
    qo_source_name = "Quality_Objectives_History"
    if df_qo_src.empty:
        df_qo_src = load_local_df("Quality_Objectives_Master")
        qo_source_name = "Quality_Objectives_Master"

    st.session_state.setdefault("ov_cal_year", today_dt.year)
    st.session_state.setdefault("ov_cal_month", today_dt.month)

    view_mode = st.radio("Dashboard Display Mode", ["Quality Objectives", "Delivery Calendar", "Both (Split View)"], horizontal=True, key="ov_dashboard_view_mode")
    if view_mode == "Quality Objectives":
        _render_quality_objectives_panel(df_qo_src, qo_source_name, today_dt)
    elif view_mode == "Delivery Calendar":
        _render_delivery_calendar_panel(schedule_records, events_by_date, today_dt, lookups)
    else:
        left_col, right_col = st.columns([5.2, 6.8])
        with left_col:
            _render_quality_objectives_panel(df_qo_src, qo_source_name, today_dt)
        with right_col:
            _render_delivery_calendar_panel(schedule_records, events_by_date, today_dt, lookups)


def render_row_click_detail_card(disp_df: pd.DataFrame, active_idx: int, state_prefix: str):
    if disp_df.empty or active_idx is None or active_idx < 0 or active_idx >= len(disp_df):
        return
    total_rows = len(disp_df)
    idx_key = f"{state_prefix}_active_row_idx"
    widget_key = f"{state_prefix}_orders_table"
    last_sel_key = f"{state_prefix}_last_table_sel"

    cur_row = disp_df.iloc[active_idx]
    title_txt = normalize_text_display(cur_row.get("Customer Name", f"Row #{active_idx + 1}"))
    sub_so = normalize_text_display(cur_row.get("Sale Order Number", ""))
    del_cat_txt = normalize_text_display(cur_row.get("Delivery Category", ""))
    del_cat_up = del_cat_txt.upper()

    if "DATE CROSSED" in del_cat_up:
        card_cls, cat_badge_html = "live-detail-card card-crossed", f'<span class="badge-bad">{escape(del_cat_txt)}</span>'
    elif "WITHIN 7 DAYS" in del_cat_up:
        card_cls, cat_badge_html = "live-detail-card card-7days", f'<span class="badge-warn">{escape(del_cat_txt)}</span>'
    elif "UPCOMING" in del_cat_up:
        card_cls, cat_badge_html = "live-detail-card card-upcoming", f'<span class="badge-blue">{escape(del_cat_txt)}</span>'
    else:
        card_cls, cat_badge_html = "live-detail-card", ""

    st_val = normalize_text_display(cur_row.get("Overall Status", cur_row.get("Status", "ACTIVE")))
    st_upper = st_val.upper()
    badge_cls = "badge-good" if any(k in st_upper for k in ("CLOSE", "CLOSED", "COMPLETED", "APPROVED", "OK", "ACHIEVED", "MET")) else (
        "badge-bad" if any(k in st_upper for k in ("OPEN", "PENDING", "SHORTAGE", "OVERDUE", "REJECTED", "NOT ACHIEVED")) else "badge-warn"
    )

    st.markdown('<div class="screen-heading">Selected Row Line Detail</div>', unsafe_allow_html=True)
    b_prev, b_info, b_next, b_close = st.columns([1.0, 3.6, 1.0, 1.0])
    if b_prev.button("< Prev", key=f"{state_prefix}_row_prev_btn", use_container_width=True):
        st.session_state[idx_key] = (active_idx - 1) % total_rows
        st.rerun()
    b_info.markdown(f'<div style="text-align:center; font-weight:800; font-size:0.80rem; color:#1e3a8a; padding-top:6px;">Row {active_idx + 1} of {total_rows}</div>', unsafe_allow_html=True)
    if b_next.button("Next >", key=f"{state_prefix}_row_next_btn", use_container_width=True):
        st.session_state[idx_key] = (active_idx + 1) % total_rows
        st.rerun()
    if b_close.button("Close", key=f"{state_prefix}_row_close_btn", type="primary", use_container_width=True):
        st.session_state[idx_key] = None
        st.session_state[last_sel_key] = None
        st.session_state.pop(widget_key, None)
        st.rerun()

    boxes_html = []
    for col_h, val in cur_row.items():
        v_disp = normalize_text_display(val) or "-"
        ch_low = str(col_h).lower()
        box_cls = "detail-box"
        if "delivery category" in ch_low:
            box_cls = "detail-box box-alert" if "DATE CROSSED" in v_disp.upper() else ("detail-box box-amber" if "WITHIN 7 DAYS" in v_disp.upper() else "detail-box box-info")
        elif "shortage" in ch_low and is_meaningful_shortage(v_disp):
            box_cls = "detail-box box-alert"
        elif "status" in ch_low:
            box_cls = "detail-box box-ok" if any(k in v_disp.upper() for k in ("CLOSE", "CLOSED", "COMPLETED", "OK", "ACHIEVED", "MET")) else "detail-box box-alert"
        elif any(k in ch_low for k in ("customer", "sale order", "motor", "delivery")):
            box_cls = "detail-box box-info"
        boxes_html.append(f'<div class="{box_cls}"><div class="detail-k">{escape(str(col_h))}</div><div class="detail-v">{escape(v_disp)}</div></div>')

    header_right = f'{cat_badge_html} &nbsp; Row {active_idx + 1} / {total_rows} &nbsp; <span class="{badge_cls}">{escape(st_val)}</span>'
    st.markdown(
        f'<div class="{card_cls}"><div class="live-detail-header"><div class="live-detail-title">{escape(title_txt)} {f"&bull; {escape(sub_so)}" if sub_so and sub_so != "-" else ""}</div><div>{header_right}</div></div><div class="live-detail-grid">{"".join(boxes_html)}</div></div>',
        unsafe_allow_html=True,
    )


def render_quality_objectives_view(df_qo: pd.DataFrame, lookups: dict, tab_label: str = "Quality_Objectives_Master"):
    render_colorful_screen_dashboard(df_qo, tab_label, lookups)
    st.markdown('<div class="screen-heading">Quality Objectives (Click Details Only When Needed)</div>', unsafe_allow_html=True)
    if df_qo.empty:
        st.info(f"No records found in {tab_label}.")
        return
    disp_qo = prepare_display_dataframe(df_qo, lookups, tab_label)
    q_filter = st.text_input("Search Objective / Department / Responsible Person", placeholder="Filter quality objectives...", key=f"qo_search_{tab_label}")
    if q_filter.strip():
        ql = q_filter.strip().lower()
        mask = pd.Series(False, index=disp_qo.index)
        for c in disp_qo.columns:
            mask = mask | disp_qo[c].astype(str).str.lower().str.contains(ql, na=False, regex=False)
        disp_qo = disp_qo[mask]
    if disp_qo.empty:
        st.info("No matching quality objectives.")
        return

    for idx_q, (_, qr) in enumerate(disp_qo.iterrows()):
        obj_title = normalize_text_display(qr.get("Task Name", qr.get("Objective Statement", qr.get("Objective", qr.get("Record ID", ""))))) or f"Objective #{idx_q + 1}"
        dept_txt = normalize_text_display(qr.get("Department", ""))
        target_txt = normalize_text_display(qr.get("Target Plan Display", qr.get("Target Plan", qr.get("Target", ""))))
        resp_txt = normalize_text_display(qr.get("Responsible Person", qr.get("Owner", "")))
        ytd_txt = normalize_text_display(qr.get("YTD Avg", qr.get("Ytd", qr.get("Actual", ""))))
        st_txt = normalize_text_display(qr.get("Status", ""))

        st_up = st_txt.upper()
        if any(k in st_up for k in ("NOT ACHIEVED", "NOT MET", "BAD", "OVERDUE", "FAIL", "RED", "OPEN")):
            card_cls, badge_html = "qo-card qo-bad", f'<span class="badge-bad">{escape(st_txt or "Not Achieved")}</span>'
        elif any(k in st_up for k in ("ACHIEVED", "MET", "GOOD", "OK", "ON TRACK", "CLOSED", "GREEN")):
            card_cls, badge_html = "qo-card qo-good", f'<span class="badge-good">{escape(st_txt or "Achieved")}</span>'
        else:
            card_cls, badge_html = "qo-card", (f'<span class="badge-warn">{escape(st_txt or "MONITOR")}</span>' if st_txt else "")

        exp_key = f"qo_exp_open_{tab_label}_{idx_q}"
        st.session_state.setdefault(exp_key, False)
        c_main, c_btn = st.columns([4.6, 1.4])
        meta_bits = [x for x in [
            f"Dept: <b>{escape(dept_txt)}</b>" if dept_txt and dept_txt != "-" else "",
            f"Target: <b>{escape(target_txt)}</b>" if target_txt and target_txt != "-" else "",
            f"YTD: <b>{escape(ytd_txt)}</b>" if ytd_txt and ytd_txt != "-" else "",
            f"Owner: <b>{escape(resp_txt)}</b>" if resp_txt and resp_txt != "-" else "",
        ] if x]
        c_main.markdown(
            f'<div class="{card_cls}"><div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;"><div style="font-size:0.90rem; font-weight:800; color:#0f172a;">{escape(obj_title)}</div><div>{badge_html}</div></div><div style="font-size:0.74rem; color:#334155; margin-top:4px;">{" &nbsp;&bull;&nbsp; ".join(meta_bits) if meta_bits else "Objective Details"}</div></div>',
            unsafe_allow_html=True,
        )
        c_btn.markdown("<div style='padding-top:12px;'></div>", unsafe_allow_html=True)
        if c_btn.button("Hide Details" if st.session_state[exp_key] else "Show Details", key=f"qo_toggle_btn_{tab_label}_{idx_q}", use_container_width=True):
            st.session_state[exp_key] = not st.session_state[exp_key]
            st.rerun()
        if st.session_state[exp_key]:
            with st.container(border=True):
                d_cols = st.columns(3)
                for d_i, (dk, dv) in enumerate(qr.items()):
                    d_cols[d_i % 3].markdown(f"**{escape(str(dk))}:** {escape(normalize_text_display(dv) or '-')}")


def _collect_employee_related_items(emp_name: str, emp_code: str):
    keys = {normalize_text_key(k) for k in (emp_name, emp_code) if normalize_text_key(k) and normalize_text_key(k) != "-"}
    related_sheets = [
        ("Production_Plan", "Production Plans"), ("Leave_Requests", "Leave Requests"), ("Employee_Tasks", "Tasks / Overdue"),
        ("Kaizen_Master", "Kaizen Masters"), ("Kaizen_Approval", "Kaizen Approvals"), ("Projects_Master", "Projects"),
        ("Project_Time_Plan", "Project Time Plans"), ("Breakdown Register", "Breakdown Registers"), ("CAPA_Log", "CAPA Logs"),
    ]
    results = []
    if not keys:
        return results
    for tab_n, sec_title in related_sheets:
        df_sub = load_local_df(tab_n, auto_pull_if_missing=False)
        if df_sub.empty:
            continue
        mask = pd.Series(False, index=df_sub.index)
        for col in df_sub.columns:
            col_vals = df_sub[col].astype(str).apply(normalize_text_key)
            for kv in keys:
                if len(kv) >= 2:
                    mask = mask | col_vals.str.contains(re.escape(kv), na=False, regex=True)
        matched = df_sub[mask]
        if not matched.empty:
            results.append((sec_title, matched))
    return results


def render_performance_card_view(lookups: dict):
    df_emp = load_local_df("Employee_Master")
    st.markdown('<div class="screen-heading">Employee Performance Card (Employee-Wise)</div>', unsafe_allow_html=True)
    if df_emp.empty:
        st.info("Employee_Master data is not available. Click Refresh to sync Employee_Master.")
        return

    code_col = next((c for c in df_emp.columns if any(k in c for k in ("emp_id", "emp_code", "employee_id", "employee_code", "code"))), None)
    name_col = next((c for c in df_emp.columns if any(k in c for k in ("emp_name", "employee_name", "name"))), None) or (df_emp.columns[1] if len(df_emp.columns) > 1 else df_emp.columns[0])
    dept_col = next((c for c in df_emp.columns if any(k in c for k in ("dept", "department", "designation", "role", "unit"))), None)
    status_col = next((c for c in df_emp.columns if any(k in c for k in ("performance", "rating", "status", "grade", "remarks"))), None)

    emp_entries = []
    for idx_e, er in df_emp.iterrows():
        e_code = normalize_text_display(er.get(code_col, "")) if code_col else ""
        e_name = normalize_text_display(er.get(name_col, ""))
        if not e_name and not e_code:
            continue
        title_str = f"{e_code} - {e_name}" if (e_code and e_name and e_code.lower() not in e_name.lower()) else (e_name or e_code)
        emp_entries.append({
            "idx": idx_e,
            "label": title_str,
            "code": e_code or "-",
            "name": e_name or title_str,
            "dept": normalize_text_display(er.get(dept_col, "-")) if dept_col else "-",
            "status_raw": normalize_text_display(er.get(status_col, "")) if status_col else "",
            "row": er,
        })
    if not emp_entries:
        st.info("No employee records found.")
        return

    good_cnt = bad_cnt = 0
    for item in emp_entries:
        st_up = item["status_raw"].upper()
        if any(k in st_up for k in ("BAD", "POOR", "LOW", "OVERDUE", "PENDING", "REJECT", "WARN", "DEFICIENT")):
            item["perf_flag"] = "BAD"
            bad_cnt += 1
        else:
            item["perf_flag"] = "GOOD"
            good_cnt += 1

    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Total Employees</div><div class="kpi-val">{len(emp_entries):,}</div><div class="kpi-detail">Employee-Wise Performance Cards</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Good / Active</div><div class="kpi-val">{good_cnt:,}</div><div class="kpi-detail">On-Track / Good Standing</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Needs Attention / Bad</div><div class="kpi-val">{bad_cnt:,}</div><div class="kpi-detail">Action / Review Required</div></div>'
        f'<div class="kpi-card kpi-purple"><div class="kpi-label">View Mode</div><div class="kpi-val">Card + Detail</div><div class="kpi-detail">Select Any Employee Below</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    f_col1, f_col2, f_col3 = st.columns([2.2, 1.4, 2.4])
    emp_search = f_col1.text_input("Search Employee Name or ID", placeholder="Type employee name or EMP-001...", key="perf_emp_search")
    perf_filter = f_col2.selectbox("Rating Filter", ["ALL", "GOOD", "BAD"], key="perf_rating_filter")

    filtered_emps = [
        item for item in emp_entries
        if (perf_filter == "ALL" or item["perf_flag"] == perf_filter)
        and (not emp_search.strip() or emp_search.strip().lower() in item["label"].lower() or emp_search.strip().lower() in item["dept"].lower())
    ]
    if not filtered_emps:
        st.warning("No employees match your filter.")
        return

    label_list = [x["label"] for x in filtered_emps]
    if st.session_state.get("perf_selected_emp") not in label_list:
        st.session_state["perf_selected_emp"] = label_list[0]
    picked_emp_label = f_col3.selectbox("Open Employee Full Performance Card", options=label_list, index=label_list.index(st.session_state["perf_selected_emp"]), key="perf_emp_selectbox")
    st.session_state["perf_selected_emp"] = picked_emp_label
    selected_emp = next((x for x in filtered_emps if x["label"] == picked_emp_label), filtered_emps[0])

    is_good = selected_emp["perf_flag"] == "GOOD"
    badge_html = '<span class="badge-good">GOOD</span>' if is_good else '<span class="badge-bad">BAD / ATTENTION</span>'
    disp_emp_row = prepare_display_dataframe(pd.DataFrame([selected_emp["row"].drop(labels=["id", "synced_at"], errors="ignore")]), lookups, "Employee_Master").iloc[0]
    detail_boxes = [f'<div class="detail-box box-info"><div class="detail-k">{escape(str(k))}</div><div class="detail-v">{escape(normalize_text_display(v) or "-")}</div></div>' for k, v in disp_emp_row.items()]
    st.markdown(f'<div class="live-detail-card"><div class="live-detail-header"><div class="live-detail-title">{escape(selected_emp["label"])} &bull; {escape(selected_emp["dept"])}</div><div>{badge_html}</div></div><div class="live-detail-grid">{"".join(detail_boxes)}</div></div>', unsafe_allow_html=True)

    for sec_title, sub_df in _collect_employee_related_items(selected_emp["name"], selected_emp["code"]):
        with st.expander(f"{sec_title} ({len(sub_df)} records)", expanded=False):
            st.dataframe(style_erp_dataframe(prepare_display_dataframe(sub_df, lookups, sec_title)), use_container_width=True, hide_index=True, height=220)

    for item in filtered_emps:
        c_left, c_right = st.columns([4.8, 1.2])
        card_class = "perf-row-card good-card" if item["perf_flag"] == "GOOD" else "perf-row-card bad-card"
        b_html = '<span class="badge-good">GOOD</span>' if item["perf_flag"] == "GOOD" else '<span class="badge-bad">BAD</span>'
        c_left.markdown(f'<div class="{card_class}"><div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;"><div><span style="font-weight:800; font-size:0.88rem; color:#0f172a;">{escape(item["label"])}</span><span style="font-size:0.74rem; color:#475569; margin-left:8px;">{escape(item["dept"])}</span></div><div>{b_html}</div></div></div>', unsafe_allow_html=True)
        c_right.markdown("<div style='padding-top:8px;'></div>", unsafe_allow_html=True)
        if c_right.button("Open Card", key=f"open_emp_card_{item['idx']}", use_container_width=True):
            st.session_state["perf_selected_emp"] = item["label"]
            st.rerun()


def render_master_detail_add_section(parent_tab: str, child_tab: str, link_keys: list, lookups: dict, mode_tag: str = "md"):
    custom_title = PARENT_CHILD_MAP[parent_tab][2] if parent_tab in PARENT_CHILD_MAP else f'{parent_tab.replace("_", " ")} & {child_tab.replace("_", " ")}'
    st.markdown(f'<div class="screen-heading">{custom_title}</div>', unsafe_allow_html=True)
    parent_headers = st.session_state.get(f"headers_{parent_tab}") or pull_sheet_to_store(parent_tab)[1]
    child_headers = st.session_state.get(f"headers_{child_tab}") or pull_sheet_to_store(child_tab)[1]
    if not parent_headers or not child_headers:
        st.warning(f"{parent_tab} or {child_tab} headers not found.")
        return

    p_state, parent_row = {"values_so_far": {}}, {}
    p_cols = st.columns(2)
    for idx, h in enumerate(parent_headers):
        if str(h).strip():
            parent_row[h] = render_smart_input(p_cols[idx % 2], h, "", f"{mode_tag}_p_{parent_tab}", lookups, p_state, tab_name=parent_tab)

    parent_link_val = next((str(parent_row[k]).strip() for k in link_keys if k in parent_row and str(parent_row[k]).strip()), "")
    if not parent_link_val:
        parent_link_val = next((str(v).strip() for h, v in parent_row.items() if any(x in h.lower() for x in ("number", "no", "id")) and str(v).strip()), "")

    item_count_key = f"md_count_{parent_tab}_{child_tab}"
    st.session_state.setdefault(item_count_key, 1)
    b1, b2, _ = st.columns([1.2, 1.3, 5.5])
    if b1.button("+ Add Row", key=f"add_row_{mode_tag}_{parent_tab}_{child_tab}"):
        st.session_state[item_count_key] += 1
        st.rerun()
    if b2.button("- Remove Row", key=f"rm_row_{mode_tag}_{parent_tab}_{child_tab}") and st.session_state[item_count_key] > 1:
        st.session_state[item_count_key] -= 1
        st.rerun()

    child_rows = []
    for r_idx in range(st.session_state[item_count_key]):
        with st.container(border=True):
            c_state, c_row = {"values_so_far": {}}, {}
            c_cols = st.columns(3)
            for c_i, ch in enumerate(child_headers):
                if not str(ch).strip():
                    continue
                link_match = any(lk.strip().lower() == ch.strip().lower() for lk in link_keys)
                c_row[ch] = render_smart_input(c_cols[c_i % 3], ch, parent_link_val if link_match else "", f"{mode_tag}_c_{parent_tab}_{r_idx}", lookups, c_state, tab_name=child_tab)
            child_rows.append(c_row)

    if st.button(f"Save {custom_title} & {len(child_rows)} Item(s)", type="primary", key=f"save_{mode_tag}_{parent_tab}"):
        with st.spinner("Saving records live..."):
            res_p = push_row_to_google(parent_tab, "add", normalize_outgoing_payload(parent_tab, parent_row, lookups))
            if not res_p.get("ok"):
                st.error(f"{parent_tab} save failed: {res_p.get('error')}")
                return
            saved_children = sum(
                1 for cr in child_rows
                if any(str(v).strip() for v in cr.values())
                and push_row_to_google(child_tab, "add", normalize_outgoing_payload(child_tab, cr, lookups)).get("ok")
            )
            pull_sheet_to_store(parent_tab, force_refresh=True)
            pull_sheet_to_store(child_tab, force_refresh=True)
            st.session_state[item_count_key] = 1
            st.success(f"Saved {custom_title} and {saved_children} item(s).")
            st.rerun()


def render_edit_record_section(selected_page: str, df: pd.DataFrame, lookups: dict, mode_tag: str = "edit"):
    if df.empty:
        st.info("No records available to edit in this module.")
        return
    row_ids = df["id"].tolist()
    chosen_id = st.selectbox("Select Sl.No to Edit", row_ids, key=f"{mode_tag}_id_{selected_page}")
    row_idx = df.index[df["id"] == chosen_id][0]
    existing_row_series = df.loc[row_idx]
    sheet_row_number = int(row_idx) + 2
    real_headers = st.session_state.get(f"headers_{selected_page}") or pull_sheet_to_store(selected_page)[1]

    form_state_edit, updated_data = {"values_so_far": {}}, {}
    cols_ui = st.columns(2)
    for idx, h in enumerate(real_headers):
        if str(h).strip():
            col_db = to_col_name(h, idx)
            cur_val = df.loc[row_idx, col_db] if col_db in df.columns else ""
            updated_data[h] = render_smart_input(cols_ui[idx % 2], h, cur_val, f"{mode_tag}_{selected_page}_{chosen_id}", lookups, form_state_edit, tab_name=selected_page)

    btn_c1, btn_c2, _ = st.columns([1.6, 1.2, 5.2])
    if btn_c1.button("Update Entry", type="primary", key=f"update_btn_{mode_tag}_{selected_page}"):
        with st.spinner("Updating record live..."):
            r = push_row_to_google(selected_page, "update", normalize_outgoing_payload(selected_page, updated_data, lookups, existing_row=existing_row_series), row_number=sheet_row_number)
            if r.get("ok"):
                pull_sheet_to_store(selected_page, force_refresh=True)
                if mode_tag == "quick_edit":
                    st.session_state["quick_action_mode"] = ""
                st.success("Record updated across AppSheet and live sheet.")
                st.rerun()
            else:
                st.error(f"Update failed: {r.get('error')}")
    if mode_tag == "quick_edit" and btn_c2.button("Close Edit", key=f"close_edit_{selected_page}"):
        st.session_state["quick_action_mode"] = ""
        st.rerun()


# ================= CUSTOMER NC REGISTER + 7 QC SUITE =================
CUSTOMER_NC_HEADERS = [
    "CUSTOMER NC REG NO", "DATE", "CUSTOMER NAME", "DEBIT NOTE NO", "Column_5",
    "PART NAME", "PART NO", "SERIAL NO", "COMPLAINT DETAILS", "CORRECTIVE ACTION",
    "EFFECTIVENESS MONITORING", "STATUS OPEN/CLOSED",
]


def _classify_nc_issue(text: str) -> str:
    t = (text or "").lower()
    if "load" in t or "test failure" in t:
        return "Machine Test Failure (Load)"
    if "od" in t or "dimension" in t or "ring gauge" in t:
        return "OD Dimensional Out-of-Spec"
    if "noise" in t or "vibration" in t:
        return "Noise / Vibration"
    if "winding" in t or "insulation" in t or "coil" in t:
        return "Electrical / Winding"
    return "Other Quality NC"


def _build_qc_report_html(title: str, df_sub: pd.DataFrame, summary_text: str) -> bytes:
    table_html = df_sub.to_html(index=False, border=1)
    html = (
        f"<html><head><meta charset='utf-8'><title>{escape(title)}</title>"
        "<style>body{font-family:Arial,sans-serif;margin:24px;color:#1e293b;}h1{color:#0b4f8a;}"
        "table{border-collapse:collapse;width:100%;font-size:12px;}th,td{padding:6px 8px;border:1px solid #cbd5e1;text-align:left;}"
        "th{background:#0b4f8a;color:#fff;}</style></head><body>"
        f"<h1>{escape(title)}</h1><p>{escape(summary_text)}</p>{table_html}</body></html>"
    )
    return html.encode("utf-8")


def _qc_download_pack(section_key: str, label: str, df_sub: pd.DataFrame, extra_note: str = ""):
    c1, c2 = st.columns(2)
    c1.download_button(
        f"Download {label} (CSV)",
        data=df_sub.to_csv(index=False).encode("utf-8"),
        file_name=f"{section_key}_report.csv",
        mime="text/csv",
        key=f"qc_dl_csv_{section_key}",
        use_container_width=True,
    )
    c2.download_button(
        f"Download {label} (HTML)",
        data=_build_qc_report_html(label, df_sub, extra_note),
        file_name=f"{section_key}_report.html",
        mime="text/html",
        key=f"qc_dl_html_{section_key}",
        use_container_width=True,
    )


def _render_fish_fishbone_svg(effect_label: str, count_label: str, ribs: dict) -> str:
    bones = [
        ("Man", "#0ea5e9", ribs.get("Man", ["Operator skill", "Load setup"])),
        ("Machine", "#f97316", ribs.get("Machine", ["Rig calibration", "Test bench"])),
        ("Method", "#8b5cf6", ribs.get("Method", ["Missing QC gate", "SOP drift"])),
        ("Material", "#10b981", ribs.get("Material", ["Winding batch", "CSCR spec"])),
        ("Measurement", "#eab308", ribs.get("Measurement", ["Gauge/Hz check", "Sensor drift"])),
        ("Environment", "#ec4899", ribs.get("Environment", ["Temp/humidity", "Shop power"])),
    ]
    top_coords, bot_coords = [220, 430, 640], [260, 470, 680]
    rib_svg = []
    for i, (name, color, items) in enumerate(bones):
        is_top = i % 2 == 0
        x_spine = top_coords[i // 2] if is_top else bot_coords[i // 2]
        x_tip = x_spine - 85
        y_tip = 75 if is_top else 445
        y_spine = 260
        rib_svg.append(f'<line x1="{x_tip}" y1="{y_tip}" x2="{x_spine}" y2="{y_spine}" stroke="{color}" stroke-width="6" stroke-linecap="round"/>')
        rib_svg.append(f'<rect x="{x_tip - 68}" y="{y_tip - 24 if is_top else y_tip + 6}" width="136" height="24" rx="12" fill="{color}"/>')
        rib_svg.append(f'<text x="{x_tip}" y="{y_tip - 8 if is_top else y_tip + 22}" text-anchor="middle" fill="#ffffff" font-size="12" font-weight="700" font-family="Arial, sans-serif">{escape(name)}</text>')
        for idx, item in enumerate(items[:2]):
            t = 0.35 + idx * 0.32
            bx = x_tip + (x_spine - x_tip) * t
            by = y_tip + (y_spine - y_tip) * t
            tx = bx - 52
            ty = by - 14 if is_top else by + 18
            rib_svg.append(f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{color}" stroke-width="2.5"/>')
            rib_svg.append(f'<text x="{tx - 4:.1f}" y="{ty + 4:.1f}" text-anchor="end" fill="#1e293b" font-size="10.5" font-weight="600" font-family="Arial, sans-serif">{escape(item[:26])}</text>')

    return f"""
    <div style="width:100%; overflow-x:auto;">
      <svg viewBox="0 0 1120 520" width="100%" style="min-width:680px; height:auto; display:block;" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="fishBodyGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.24"/>
            <stop offset="50%" stop-color="#34d399" stop-opacity="0.22"/>
            <stop offset="100%" stop-color="#fbbf24" stop-opacity="0.25"/>
          </linearGradient>
          <linearGradient id="fishHeadGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#ef4444"/><stop offset="100%" stop-color="#b91c1c"/>
          </linearGradient>
          <linearGradient id="fishTailGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#0284c7"/><stop offset="100%" stop-color="#06b6d4"/>
          </linearGradient>
        </defs>
        <path d="M 145 260 C 90 190, 45 140, 22 155 C 48 210, 52 240, 58 260 C 52 280, 48 310, 22 365 C 45 380, 90 330, 145 260 Z" fill="url(#fishTailGrad)" stroke="#0369a1" stroke-width="2.5"/>
        <path d="M 380 148 Q 520 78 680 154 Z" fill="#22c55e" fill-opacity="0.35" stroke="#15803d" stroke-width="2"/>
        <path d="M 410 372 Q 535 442 665 366 Z" fill="#f59e0b" fill-opacity="0.35" stroke="#b45309" stroke-width="2"/>
        <path d="M 145 260 C 235 135, 560 112, 825 190 C 905 215, 935 240, 945 260 C 935 280, 905 305, 825 330 C 560 408, 235 385, 145 260 Z" fill="url(#fishBodyGrad)" stroke="#0f172a" stroke-width="2.5"/>
        <line x1="115" y1="260" x2="835" y2="260" stroke="#0f172a" stroke-width="7" stroke-linecap="round"/>
        {"".join(rib_svg)}
        <path d="M 815 186 C 915 192, 1025 214, 1092 260 C 1025 306, 915 328, 815 334 C 845 285, 845 235, 815 186 Z" fill="url(#fishHeadGrad)" stroke="#7f1d1d" stroke-width="2.5"/>
        <path d="M 855 196 C 882 238, 882 282, 855 324" fill="none" stroke="#fecaca" stroke-width="3"/>
        <circle cx="1015" cy="240" r="14" fill="#ffffff"/><circle cx="1019" cy="240" r="7" fill="#0f172a"/><circle cx="1022" cy="236" r="2.5" fill="#ffffff"/>
        <text x="935" y="254" text-anchor="middle" fill="#ffffff" font-size="13" font-weight="800" font-family="Arial, sans-serif">{escape(effect_label[:24])}</text>
        <text x="935" y="276" text-anchor="middle" fill="#fde68a" font-size="12" font-weight="700" font-family="Arial, sans-serif">{escape(count_label)}</text>
      </svg>
    </div>
    """


def render_customer_nc_register_page(lookups: dict):
    tab_name = "Customer NC Register"
    df_nc = load_local_df(tab_name, auto_pull_if_missing=True)
    code_to_cust = lookups.get("customer_code_to_name", {})

    render_colorful_screen_dashboard(df_nc, tab_name, lookups)
    render_color_legend()

    st.session_state.setdefault("nc_add_open", False)
    st.session_state.setdefault(
        "nc_hidden_sections",
        {
            "check_sheet": False,
            "pareto": False,
            "fishbone": False,
            "stratification": False,
            "histogram": False,
            "scatter": False,
            "control_chart": False,
        },
    )

    a_col1, a_col2, a_col3 = st.columns([1.4, 1.4, 3.2])
    if a_col1.button("+ New Customer NC", key="nc_toggle_add_btn", type="primary", use_container_width=True):
        st.session_state["nc_add_open"] = not st.session_state["nc_add_open"]
        st.rerun()
    if a_col2.button("Sync NC Sheet", key="nc_force_sync_btn", use_container_width=True):
        with st.spinner("Syncing Customer NC Register..."):
            pull_sheet_to_store(tab_name, force_refresh=True)
        st.rerun()

    if st.session_state["nc_add_open"]:
        headers_src = st.session_state.get(f"headers_{tab_name}") or CUSTOMER_NC_HEADERS
        with st.container(border=True):
            st.markdown('<div class="screen-heading">Add New Customer NC Record</div>', unsafe_allow_html=True)
            nc_form_state, new_nc_data = {"values_so_far": {}}, {}
            c_left, c_right = st.columns(2)
            for idx_h, h_item in enumerate(headers_src):
                h_str = str(h_item or "").strip()
                if not h_str:
                    continue
                target_ui = c_left if (idx_h % 2 == 0) else c_right
                def_v = date.today().strftime("%d/%m/%Y") if ("date" in h_str.lower() and "debit" not in h_str.lower()) else ("OPEN" if "status" in h_str.lower() else "")
                new_nc_data[h_str] = render_smart_input(target_ui, h_str, def_v, "nc_add", lookups, nc_form_state, tab_name=tab_name)
            s_c1, s_c2 = st.columns(2)
            if s_c1.button("Save Customer NC", key="nc_save_new_btn", type="primary", use_container_width=True):
                res_p = push_row_to_google(tab_name, "add", normalize_outgoing_payload(tab_name, new_nc_data, lookups))
                if res_p.get("ok"):
                    pull_sheet_to_store(tab_name, force_refresh=True)
                    st.session_state["nc_add_open"] = False
                    st.success("Customer NC saved successfully!")
                    st.rerun()
                else:
                    st.error(f"Save failed: {res_p.get('error')}")
            if s_c2.button("Cancel", key="nc_cancel_new_btn", use_container_width=True):
                st.session_state["nc_add_open"] = False
                st.rerun()

    if df_nc.empty:
        st.info("Customer NC Register sheet is empty.")
        return

    reg_col = next((c for c in df_nc.columns if "nc_reg" in c or "customer_nc" in c or "nc_no" in c), None)
    dt_col = next((c for c in df_nc.columns if c == "date" or c.endswith("_date")), None)
    cust_col = next((c for c in df_nc.columns if "customer" in c and "name" in c), None)
    debit_col = next((c for c in df_nc.columns if "debit" in c), None)
    ref_dt_col = next((c for c in df_nc.columns if c == "column_5" or "ref" in c or "dn_date" in c), None)
    pname_col = next((c for c in df_nc.columns if "part_name" in c), None)
    pno_col = next((c for c in df_nc.columns if "part_no" in c or "part_number" in c), None)
    ser_col = next((c for c in df_nc.columns if "serial" in c), None)
    comp_col = next((c for c in df_nc.columns if "complaint" in c), None)
    act_col = next((c for c in df_nc.columns if "corrective" in c or "action" in c), None)
    eff_col = next((c for c in df_nc.columns if "effectiveness" in c), None)
    st_col = next((c for c in df_nc.columns if "status" in c), None)

    work_nc = df_nc.copy()
    work_nc["issue_category"] = work_nc[comp_col].apply(_classify_nc_issue) if comp_col else "Other Quality NC"
    work_nc["customer_display"] = work_nc[cust_col].apply(lambda x: code_to_cust.get(normalize_text_key(x), normalize_text_display(x))) if cust_col else "-"

    f1, f2, f3, f4 = st.columns([2.0, 1.5, 1.6, 1.3])
    search_q = f1.text_input("Search NC No / Part / Serial / Complaint", key="nc_filter_search")
    picked_cust = f2.selectbox("Customer", ["ALL"] + sorted({x for x in work_nc["customer_display"] if x and x != "-"}, key=str.lower), key="nc_filter_cust")
    picked_cat = f3.selectbox("Issue Category", ["ALL"] + sorted(work_nc["issue_category"].unique().tolist()), key="nc_filter_cat")
    picked_st = f4.selectbox("Status", ["ALL"] + (sorted({normalize_text_display(x) for x in work_nc[st_col] if normalize_text_display(x)}) if st_col else []), key="nc_filter_st")

    filtered_df = work_nc.copy()
    if picked_cust != "ALL":
        filtered_df = filtered_df[filtered_df["customer_display"] == picked_cust]
    if picked_cat != "ALL":
        filtered_df = filtered_df[filtered_df["issue_category"] == picked_cat]
    if picked_st != "ALL" and st_col:
        filtered_df = filtered_df[filtered_df[st_col].apply(normalize_text_display) == picked_st]
    if search_q.strip():
        ql = search_q.strip().lower()
        q_mask = pd.Series(False, index=filtered_df.index)
        for c in filtered_df.columns:
            q_mask = q_mask | filtered_df[c].astype(str).str.lower().str.contains(ql, na=False, regex=False)
        filtered_df = filtered_df[q_mask]

    total_n = len(filtered_df)
    cat_counts = filtered_df["issue_category"].value_counts() if total_n else pd.Series(dtype=int)
    top_issue = cat_counts.index[0] if len(cat_counts) else "N/A"
    top_count = int(cat_counts.iloc[0]) if len(cat_counts) else 0

    nc_tab_cards, nc_tab_7qc, nc_tab_fish = st.tabs(["Cards & Register", "7 QC Tools Suite", "Fishbone Fish Studio"])

    with nc_tab_cards:
        st.markdown(f'<div class="screen-heading">Customer NC Detailed Cards ({total_n} Records)</div>', unsafe_allow_html=True)
        for idx_r, (_, row) in enumerate(filtered_df.iterrows(), start=1):
            nc_no = normalize_text_display(row.get(reg_col, "")) if reg_col else f"NC #{idx_r}"
            nc_date = normalize_text_display(row.get(dt_col, "")) if dt_col else "-"
            cust_disp = row.get("customer_display", "-")
            debit_no = normalize_text_display(row.get(debit_col, "")) if debit_col else "-"
            debit_dt = normalize_text_display(row.get(ref_dt_col, "")) if ref_dt_col else "-"
            part_nm = normalize_text_display(row.get(pname_col, "")) if pname_col else "-"
            part_no = normalize_text_display(row.get(pno_col, "")) if pno_col else "-"
            serial_no = normalize_text_display(row.get(ser_col, "")) if ser_col else "-"
            complaint_txt = normalize_text_display(row.get(comp_col, "")) if comp_col else "-"
            action_txt = normalize_text_display(row.get(act_col, "")) if act_col else "-"
            eff_txt = normalize_text_display(row.get(eff_col, "")) if eff_col else "-"
            st_txt = normalize_text_display(row.get(st_col, "")) if st_col else "OPEN"
            is_closed = any(k in st_txt.upper() for k in ("CLOSE", "CLOSED", "COMPLETED", "DONE"))
            card_cls = "qc-card"
            st.markdown(
                f'<div class="{card_cls}" style="border-left:6px solid {"#059669" if is_closed else "#dc2626"};">'
                f'<div class="qc-head"><b>{idx_r}. {escape(nc_no)} &bull; {escape(cust_disp)}</b>'
                f'<span class="{"badge-good" if is_closed else "badge-bad"}">{escape(st_txt)}</span></div>'
                f'<div style="font-size:0.78rem; color:#334155;">'
                f'<b>Date:</b> {escape(nc_date)} &nbsp;|&nbsp; <b>Debit Note:</b> {escape(debit_no)} ({escape(debit_dt)}) &nbsp;|&nbsp; '
                f'<b>Part:</b> {escape(part_nm)} / {escape(part_no)} &nbsp;|&nbsp; <b>Serial:</b> {escape(serial_no)}<br>'
                f'<b>Complaint:</b> {escape(complaint_txt)}<br>'
                f'<b>Corrective Action:</b> {escape(action_txt)} &nbsp;|&nbsp; <b>Effectiveness:</b> {escape(eff_txt)}'
                f'</div></div>',
                unsafe_allow_html=True,
            )
        disp_nc = prepare_display_dataframe(filtered_df.drop(columns=["customer_display"], errors="ignore"), lookups, tab_name)
        st.dataframe(style_erp_dataframe(disp_nc), use_container_width=True, hide_index=True, height=280)
        _qc_download_pack("nc_register", "Customer NC Register", disp_nc, f"Filtered Records: {total_n}")
        st.download_button(
            "Download Full Register (JSON)",
            data=json.dumps(filtered_df.to_dict(orient="records"), indent=2, default=str).encode("utf-8"),
            file_name="customer_nc_register.json",
            mime="application/json",
            key="nc_dl_json",
            use_container_width=True,
        )

    with nc_tab_7qc:
        if not total_n:
            st.info("No records for 7 QC analysis.")
        else:
            h_cols = st.columns(4)
            tool_labels = [
                ("check_sheet", "1. Check Sheet"), ("pareto", "2. Pareto"),
                ("fishbone", "3. Fishbone"), ("stratification", "4. Stratification"),
                ("histogram", "5. Histogram"), ("scatter", "6. Scatter"),
                ("control_chart", "7. Control Chart"),
            ]
            for i, (key, lbl) in enumerate(tool_labels):
                st.session_state["nc_hidden_sections"][key] = h_cols[i % 4].checkbox(
                    f"Hide {lbl}", value=st.session_state["nc_hidden_sections"].get(key, False), key=f"nc_hide_{key}"
                )

            if not st.session_state["nc_hidden_sections"]["check_sheet"]:
                st.markdown('<div class="qc-card"><div class="qc-head"><b>1. Check Sheet</b><span class="priority-badge">Data Tally</span></div>', unsafe_allow_html=True)
                grp_cols = [c for c in ["issue_category", pno_col, st_col] if c and c in filtered_df.columns]
                cs = filtered_df.groupby(grp_cols).size().reset_index(name="Count")
                st.dataframe(cs, use_container_width=True, hide_index=True)
                _qc_download_pack("qc_check_sheet", "Check Sheet", cs)
                st.markdown("</div>", unsafe_allow_html=True)

            if not st.session_state["nc_hidden_sections"]["pareto"]:
                st.markdown('<div class="qc-card"><div class="qc-head"><b>2. Pareto Chart (80/20 Priority)</b><span class="priority-badge">#1 First</span></div>', unsafe_allow_html=True)
                p_df = cat_counts.reset_index()
                p_df.columns = ["Issue", "Count"]
                p_df["Cum %"] = p_df["Count"].cumsum() / total_n * 100
                fig_p = go.Figure()
                fig_p.add_bar(x=p_df["Issue"], y=p_df["Count"], name="NC Count", marker_color="#d62839")
                fig_p.add_scatter(x=p_df["Issue"], y=p_df["Cum %"], name="Cumulative %", yaxis="y2", mode="lines+markers", line=dict(color="#0b4f8a", width=3))
                fig_p.update_layout(yaxis=dict(title="Count"), yaxis2=dict(title="Cum %", overlaying="y", side="right", range=[0, 110]), height=340)
                st.plotly_chart(fig_p, use_container_width=True)
                _qc_download_pack("qc_pareto", "Pareto Chart Data", p_df)
                st.markdown("</div>", unsafe_allow_html=True)

            if not st.session_state["nc_hidden_sections"]["fishbone"]:
                st.markdown('<div class="qc-card"><div class="qc-head"><b>3. Fishbone (Fish Diagram)</b><span class="priority-badge">Root Cause</span></div>', unsafe_allow_html=True)
                default_ribs = {
                    "Man": ["Load bench skill", "Operator setup"],
                    "Machine": ["Test rig sensor", "Supplier load skip"],
                    "Method": ["Missing pre-QC", "Ring gauge SOP"],
                    "Material": ["CSCR/winding batch", "Bar stock OD"],
                    "Measurement": ["Hz/V check", "Micrometer drift"],
                    "Environment": ["Shop temp", "Voltage sag"],
                }
                components.html(_render_fish_fishbone_svg(top_issue, f"{top_count}/{total_n} ({top_count/total_n*100:.1f}%)", default_ribs), height=540, scrolling=True)
                _qc_download_pack("qc_fishbone", "Fishbone Summary", pd.DataFrame([{"Category": k, "Causes": "; ".join(v)} for k, v in default_ribs.items()]))
                st.markdown("</div>", unsafe_allow_html=True)

            if not st.session_state["nc_hidden_sections"]["stratification"] and pno_col:
                st.markdown('<div class="qc-card"><div class="qc-head"><b>4. Stratification (Part vs Issue)</b></div>', unsafe_allow_html=True)
                st_df = filtered_df.groupby([pno_col, "issue_category"]).size().reset_index(name="Count")
                fig_s = go.Figure()
                for cat in st_df["issue_category"].unique():
                    sub = st_df[st_df["issue_category"] == cat]
                    fig_s.add_bar(name=cat, x=sub[pno_col], y=sub["Count"])
                fig_s.update_layout(barmode="stack", height=320)
                st.plotly_chart(fig_s, use_container_width=True)
                _qc_download_pack("qc_stratification", "Stratification", st_df)
                st.markdown("</div>", unsafe_allow_html=True)

            if not st.session_state["nc_hidden_sections"]["histogram"]:
                st.markdown('<div class="qc-card"><div class="qc-head"><b>5. Histogram (Observed Numeric Values)</b></div>', unsafe_allow_html=True)
                num_vals = pd.Series([parse_float(x) for x in filtered_df[comp_col].tolist()]) if comp_col else pd.Series(dtype=float)
                num_vals = num_vals[num_vals > 0]
                if len(num_vals):
                    fig_h = go.Figure(go.Histogram(x=num_vals, nbinsx=8, marker_color="#146cb8"))
                    fig_h.update_layout(height=280)
                    st.plotly_chart(fig_h, use_container_width=True)
                else:
                    st.info("No numeric complaint/OD measurements found in current filter.")
                st.markdown("</div>", unsafe_allow_html=True)

            if not st.session_state["nc_hidden_sections"]["scatter"]:
                st.markdown('<div class="qc-card"><div class="qc-head"><b>6. Scatter Diagram (Record Index vs Severity)</b></div>', unsafe_allow_html=True)
                sc_df = pd.DataFrame({"Sl.No": list(range(1, total_n + 1)), "Severity": filtered_df["issue_category"].map(lambda x: 2 if "Load" in x else 1).tolist()})
                fig_sc = go.Figure(go.Scatter(x=sc_df["Sl.No"], y=sc_df["Severity"], mode="markers+lines", marker=dict(size=10, color="#d62839")))
                fig_sc.update_layout(height=280)
                st.plotly_chart(fig_sc, use_container_width=True)
                st.markdown("</div>", unsafe_allow_html=True)

            if not st.session_state["nc_hidden_sections"]["control_chart"]:
                st.markdown('<div class="qc-card"><div class="qc-head"><b>7. Control Chart (SPC Trend)</b></div>', unsafe_allow_html=True)
                labels_x = filtered_df[reg_col].astype(str).tolist() if reg_col else [str(i + 1) for i in range(total_n)]
                sev_y = filtered_df["issue_category"].map(lambda x: 2 if "Load" in x else 1).tolist()
                mean_v = sum(sev_y) / len(sev_y) if sev_y else 0
                fig_c = go.Figure()
                fig_c.add_scatter(x=labels_x, y=sev_y, mode="lines+markers", name="Severity Index")
                fig_c.add_hline(y=mean_v, line_dash="dash", line_color="#0d9468", annotation_text="Mean")
                fig_c.update_layout(height=280)
                st.plotly_chart(fig_c, use_container_width=True)
                st.markdown("</div>", unsafe_allow_html=True)

    with nc_tab_fish:
        st.markdown('<div class="screen-heading">Colorful Fish-Shaped Fishbone Studio</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        effect_txt = c1.text_input("Fish Head (Effect)", value=top_issue, key="fish_effect_txt")
        count_txt = c2.text_input("Head Badge", value=f"{top_count}/{total_n} NCs" if total_n else "0 NCs", key="fish_count_txt")

        ribs_custom = {}
        r_cols = st.columns(3)
        defaults = {
            "Man": "Operator skill, Load setup",
            "Machine": "Test bench drift, Supplier skip",
            "Method": "Missing pre-QC, Ring gauge SOP",
            "Material": "CSCR/winding batch, OD bar",
            "Measurement": "Hz/V calibration, Micrometer",
            "Environment": "Temp/humidity, Power sag",
        }
        for idx, (k, def_val) in enumerate(defaults.items()):
            raw = r_cols[idx % 3].text_input(f"{k} causes (comma separated)", value=def_val, key=f"fish_rib_{k}")
            ribs_custom[k] = [x.strip() for x in raw.split(",") if x.strip()]

        svg_code = _render_fish_fishbone_svg(effect_txt, count_txt, ribs_custom)
        components.html(svg_code, height=560, scrolling=True)
        st.download_button(
            "Download Fishbone Diagram (SVG)",
            data=svg_code.encode("utf-8"),
            file_name="fishbone_fish_diagram.svg",
            mime="image/svg+xml",
            key="fish_dl_svg",
            use_container_width=True,
        )


def render_universal_sheet_analytics(df: pd.DataFrame, page_key: str, lookups: dict):
    if df is None or df.empty:
        return
    code_to_cust = (lookups or {}).get("customer_code_to_name", {})
    total_rows = len(df)
    issue_col = next((c for c in df.columns if any(k in c for k in ("complaint", "issue", "problem", "defect", "reason", "shortage_item", "breakdown", "remarks"))), None)
    part_col = next((c for c in df.columns if any(k in c for k in ("part_number", "part_no", "motor_name", "item_name", "item_code", "part_name"))), None)
    cust_col = next((c for c in df.columns if "customer" in c and "name" in c), None)
    st_col = ("overall_status" if "overall_status" in df.columns else next((c for c in df.columns if "status" in c), None))
    dt_col = next((c for c in df.columns if "date" in c and "updated" not in c and "synced" not in c and "debit" not in c), None)

    repeat_cnt = unique_issues = top_repeat_cnt = 0
    top_repeat_label = "-"
    issue_counts_series = pd.Series(dtype=int)

    target_rep_col = issue_col or part_col
    if target_rep_col:
        cleaned_vals = df[target_rep_col].astype(str).apply(normalize_text_display)
        cleaned_vals = cleaned_vals[~cleaned_vals.isin(["", "-", "NAN", "NONE", "NIL"])]
        if not cleaned_vals.empty:
            vc = cleaned_vals.value_counts()
            unique_issues = len(vc)
            repeat_cnt = int(vc[vc > 1].sum())
            top_repeat_label = str(vc.index[0])
            top_repeat_cnt = int(vc.iloc[0])
            issue_counts_series = vc.head(6)

    repeat_pct = round((repeat_cnt / total_rows) * 100, 1) if total_rows > 0 else 0.0
    unique_pct = round(100.0 - repeat_pct, 1) if total_rows > 0 else 0.0
    closed_cnt = int(df[st_col].astype(str).str.strip().str.upper().isin(["CLOSE", "CLOSED", "COMPLETED", "APPROVED", "ACHIEVED", "MET", "GOOD", "DONE"]).sum()) if st_col else 0
    closed_pct = round((closed_cnt / total_rows) * 100, 1) if total_rows > 0 else 0.0

    st.markdown(
        f'<div class="highlights-strip" style="justify-content:space-between; align-items:center;">'
        f'<span class="hl-pill {"alert-pill" if repeat_pct >= 30 else "ok-pill"}">Repeatable Issue: {repeat_pct}% ({repeat_cnt}/{total_rows} rows)</span>'
        f'<span class="hl-pill ok-pill">Unique / One-Time: {unique_pct}% ({unique_issues} types)</span>'
        f'<span class="hl-pill" style="background:#dbeafe; border-color:#93c5fd; color:#1e40af;">Top Repeat: {escape(top_repeat_label[:42])} ({top_repeat_cnt}x)</span>'
        f'<span class="hl-pill ok-pill">Closure Rate: {closed_pct}%</span></div>',
        unsafe_allow_html=True,
    )

    is_nc_page = "nc" in page_key.lower() or "capa" in page_key.lower()
    with st.expander("Graphs & Visual Analytics (Repeat %, Part-Wise, Customer-Wise & Trend)", expanded=is_nc_page):
        g1, g2, g3 = st.columns(3)
        with g1:
            st.markdown("**1. Top Repeated Issues / Complaints**")
            if not issue_counts_series.empty:
                df_g1 = issue_counts_series.reset_index()
                df_g1.columns = ["Issue", "Count"]
                df_g1["Issue"] = df_g1["Issue"].apply(lambda s: s[:28] + ".." if len(s) > 28 else s)
                st.bar_chart(df_g1.set_index("Issue"), color="#e11d48", height=220)
            else:
                st.info("No issue/complaint data to plot.")
        with g2:
            if st_col:
                st.markdown("**2. Status Breakdown**")
                st_vc = df[st_col].astype(str).apply(normalize_text_display).replace("", "UNSPECIFIED").value_counts().head(6)
                df_g2 = st_vc.reset_index()
                df_g2.columns = ["Status", "Count"]
                st.bar_chart(df_g2.set_index("Status"), color="#2563eb", height=220)
        with g3:
            if cust_col:
                st.markdown("**3. Customer-Wise Count**")
                c_vc = df[cust_col].apply(lambda x: code_to_cust.get(normalize_text_key(x), normalize_text_display(x))).value_counts().head(6)
                st.bar_chart(c_vc, color="#059669", height=220)


# ================= APP INITIALIZATION =================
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

dept_list = list(DEPARTMENTS.keys())
if "active_dept" not in st.session_state or st.session_state["active_dept"] not in dept_list:
    st.session_state["active_dept"] = "Sales & Dispatch"

qp = st.query_params
qp_dept = qp.get("dept")
qp_page = qp.get("page")
if qp_dept in DEPARTMENTS:
    st.session_state["active_dept"] = qp_dept
    avail = [p for p in DEPARTMENTS[qp_dept] if p.startswith("__") or p in all_tabs] or ["__DASHBOARD__"]
    if qp_page in avail:
        st.session_state[f"active_page_{qp_dept}"] = qp_page
    st.query_params.clear()

selected_dept = st.session_state["active_dept"]
dept_pages = [p for p in DEPARTMENTS[selected_dept] if p.startswith("__") or p in all_tabs] or ["__DASHBOARD__"]
page_state_key = f"active_page_{selected_dept}"
if page_state_key not in st.session_state or st.session_state[page_state_key] not in dept_pages:
    st.session_state[page_state_key] = dept_pages[0]

selected_page = st.session_state[page_state_key]
screen_label = PAGE_LABELS.get(selected_page, selected_page.replace("_", " "))

# ================= APP NAME BANNER =================
st.markdown(
    '<div class="erp-banner"><div class="erp-banner-title">KALPANA SUPER ERP</div><div class="erp-banner-sub">Hover any department to pick a screen &bull; Fast Cached Sync &bull; 7QC Suite</div></div>',
    unsafe_allow_html=True,
)

# ================= FREEDOM-STYLE HOVER SUB-TITLE MENU =================
menu_html_parts = ['<div class="freedom-menubar">']
for d_name in dept_list:
    d_pages = [p for p in DEPARTMENTS[d_name] if p.startswith("__") or p in all_tabs] or ["__DASHBOARD__"]
    active_cls = " active-dept" if d_name == selected_dept else ""
    menu_html_parts.append('<div class="dept-hover-item">')
    menu_html_parts.append(f'<span class="dept-trigger{active_cls}">{d_name} &#9662;</span>')
    menu_html_parts.append('<div class="dept-submenu">')
    for idx, p_code in enumerate(d_pages, start=1):
        p_label = PAGE_LABELS.get(p_code, p_code.replace("_", " "))
        is_sel = " active-page" if (d_name == selected_dept and p_code == selected_page) else ""
        href = f"?dept={quote(d_name)}&page={quote(p_code)}"
        menu_html_parts.append(f'<a class="dept-sublink{is_sel}" href="{href}" target="_self">{idx}. {p_label}</a>')
    menu_html_parts.append("</div></div>")
menu_html_parts.append("</div>")
st.markdown("".join(menu_html_parts), unsafe_allow_html=True)

# ================= ACTION TOOLBAR =================
st.markdown('<div class="erp-toolbar">', unsafe_allow_html=True)
tb1, tb2, tb3, tb4, tb5 = st.columns([2.6, 0.9, 0.9, 1.0, 1.2])
tb1.markdown(f'<div class="erp-screen-title">{selected_dept} &#10140; {screen_label}</div>', unsafe_allow_html=True)

if tb2.button("+ New", key="tb_new_btn", type="primary", use_container_width=True):
    st.session_state["quick_action_mode"] = "add"
    st.rerun()
if tb3.button("Edit", key="tb_edit_btn", type="secondary", use_container_width=True):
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
live_sync = tb5.toggle("Auto-Sync", value=False, key="top_live_sync")
st.markdown("</div>", unsafe_allow_html=True)

# ================= MAIN VIEWS =================
if selected_page == "__OVERALL_DASHBOARD__":
    df_live_ov = apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups)
    render_overall_dashboard_calendar_view(df_live_ov, lookups)

elif selected_page == "__DASHBOARD__":
    df_live = apply_customer_name_mapping(load_local_df("Live_Tracking"), lookups)
    cust_col = next((c for c in df_live.columns if "customer" in c and "name" in c), None) if not df_live.empty else None
    so_col = next((c for c in df_live.columns if "so_number" in c or "so_no" in c), None) if not df_live.empty else None
    st_col = ("overall_status" if "overall_status" in df_live.columns else next((c for c in df_live.columns if "status" in c), None)) if not df_live.empty else None
    sh_col = ("shortage_items" if "shortage_items" in df_live.columns else next((c for c in df_live.columns if "shortage" in c), None)) if not df_live.empty else None
    del_col = next((c for c in df_live.columns if "delivery" in c and "date" in c), None) if not df_live.empty else None

    total_lines = len(df_live)
    open_so = int(df_live[st_col].str.upper().isin(["OPEN", "PARTIAL", "PENDING"]).sum()) if not df_live.empty and st_col else total_lines
    shortage_order_lines = int(df_live[sh_col].apply(is_meaningful_shortage).sum()) if not df_live.empty and sh_col else 0
    order_shortage_pct = round((shortage_order_lines / total_lines) * 100, 1) if total_lines > 0 else 0.0

    df_all_individual_shortage = build_individual_shortage_df(df_live, cust_col, so_col, sh_col, lookups=lookups)
    total_individual_shortage_items = len(df_all_individual_shortage)
    total_shortage_nos = sum(parse_float(x) for x in df_all_individual_shortage["shortage_qty_nos"].tolist()) if not df_all_individual_shortage.empty and "shortage_qty_nos" in df_all_individual_shortage.columns else 0.0
    unique_so_cnt = int(df_live[so_col].apply(normalize_text_key).replace("", pd.NA).dropna().nunique()) if not df_live.empty and so_col else total_lines

    today_dt = date.today()
    df_live_cat = attach_delivery_category_column(df_live, del_col, today_dt) if not df_live.empty else df_live
    crossed_cnt = int((df_live_cat["_del_cat_code"] == "CROSSED").sum()) if not df_live_cat.empty and "_del_cat_code" in df_live_cat.columns else 0
    overdue_pct = round((crossed_cnt / total_lines) * 100, 1) if total_lines > 0 else 0.0

    st.markdown(
        f'<div class="kpi-grid">'
        f'<div class="kpi-card kpi-blue"><div class="kpi-label">Active Sale Orders</div><div class="kpi-val">{open_so:,}</div><div class="kpi-detail">Total Lines: {total_lines:,} &bull; {unique_so_cnt:,} SOs</div></div>'
        f'<div class="kpi-card kpi-crimson"><div class="kpi-label">Current Shortage</div><div class="kpi-val">{total_individual_shortage_items:,}</div><div class="kpi-detail">Order Shortage: {order_shortage_pct}% ({shortage_order_lines}/{total_lines} lines)</div></div>'
        f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Total Shortage Nos</div><div class="kpi-val">{total_shortage_nos:g}</div><div class="kpi-detail">Total Shortage Items Qty ({total_individual_shortage_items:,} items)</div></div>'
        f'<div class="kpi-card kpi-amber"><div class="kpi-label">Past Delivery Dates</div><div class="kpi-val">{crossed_cnt:,} / {total_lines:,} ({overdue_pct}%)</div><div class="kpi-detail">Crossed: {crossed_cnt:,} of {total_lines:,} lines ({overdue_pct}%)</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    render_color_legend()

    if not df_live.empty:
        clean_live = df_live_cat.drop(columns=["synced_at", "_del_cat_code"], errors="ignore").reset_index(drop=True)
        disp_orders_df = prepare_display_dataframe(clean_live, lookups, "Live_Tracking")
        st.dataframe(style_erp_dataframe(disp_orders_df), use_container_width=True, hide_index=True, height=380)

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
    if live_sync and (now - last_sync_ts) >= AUTO_SYNC_SECONDS:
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
    tab_names = ["List / View", PARENT_CHILD_MAP[selected_page][2], "Edit Record"] if has_child_pair else ["List / View", "Add Record", "Edit Record"]

    quick_mode = st.session_state.get("quick_action_mode", "")
    if quick_mode == "add":
        st.markdown('<div class="screen-heading">Quick Add Entry</div>', unsafe_allow_html=True)
        if has_child_pair:
            c_tab, l_keys, _ = PARENT_CHILD_MAP[selected_page]
            render_master_detail_add_section(selected_page, c_tab, l_keys, lookups, mode_tag="quick_md")
        else:
            real_headers = st.session_state.get(f"headers_{selected_page}") or pull_sheet_to_store(selected_page)[1]
            if real_headers:
                q_state, q_data = {"values_so_far": {}}, {}
                q_cols = st.columns(2)
                for idx, h in enumerate(real_headers):
                    if str(h).strip():
                        q_data[h] = render_smart_input(q_cols[idx % 2], h, "", f"quick_add_{selected_page}", lookups, q_state, tab_name=selected_page)
                if st.button("Save Entry", type="primary", key="quick_save_btn"):
                    r = push_row_to_google(selected_page, "add", normalize_outgoing_payload(selected_page, q_data, lookups))
                    if r.get("ok"):
                        pull_sheet_to_store(selected_page, force_refresh=True)
                        st.session_state["quick_action_mode"] = ""
                        st.success("Record saved live.")
                        st.rerun()
    elif quick_mode == "edit":
        st.markdown('<div class="screen-heading">Quick Edit Entry</div>', unsafe_allow_html=True)
        render_edit_record_section(selected_page, df, lookups, mode_tag="quick_edit")

    tabs = st.tabs(tab_names)
    with tabs[0]:
        render_color_legend()
        base_view_df = df_combined_view if (has_child_pair and not df_combined_view.empty) else df
        c1, c2, c3 = st.columns([2.5, 1.7, 1.0])
        q = c1.text_input("Search", placeholder="Sale Order Number, Item Code, Part Name...", key=f"q_{selected_page}")
        filtered = base_view_df.drop(columns=["synced_at"], errors="ignore").copy() if not base_view_df.empty else base_view_df
        if q.strip() and not filtered.empty:
            ql = q.strip().lower()
            mask = pd.Series(False, index=filtered.index)
            for col in filtered.columns:
                mask = mask | filtered[col].astype(str).str.lower().str.contains(ql, na=False, regex=False)
            filtered = filtered[mask]
        display_filtered = prepare_display_dataframe(filtered, lookups, selected_page)
        if not display_filtered.empty:
            c3.download_button(
                "Export Excel (.xlsx)",
                data=dataframe_to_xlsx_bytes(display_filtered, sheet_name=screen_label),
                file_name=f"{screen_label.replace(' ', '_')}_{date.today()}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        st.dataframe(style_erp_dataframe(display_filtered), use_container_width=True, hide_index=True, height=480)

    with tabs[1]:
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
                        st.success("Record saved across AppSheet and live sheet.")
                        st.rerun()

    with tabs[2]:
        render_edit_record_section(selected_page, df, lookups, mode_tag="edit")

if live_sync:
    time.sleep(AUTO_SYNC_SECONDS)
    st.rerun()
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
