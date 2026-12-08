#!/usr/bin/env python3
"""
Raseed - Web interface server.

Serves a browser-based UI for the Bill and Receipt Analyzer.
Uses only Python's built-in http.server module (no external dependencies).

Run:  python server.py
Then: http://localhost:8080
"""

import csv as csv_mod
import json
import os
import re
import sys
import tempfile
import webbrowser
from functools import lru_cache
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.input_handler import load_image
from core.ocr import extract_text
from core.parser import parse_receipt
from core.validator import validate_receipt, flag_mismatch
from core.schemas import receipt_to_schema, save_receipt_json
from core.storage import append_to_csv

PORT = int(os.getenv("RASEED_PORT", "8080"))
HOST = os.getenv("RASEED_HOST", "0.0.0.0")
DATA_DIR = Path(__file__).resolve().parent
SAMPLE_DIR = DATA_DIR / "sample_receipts"
CSV_PATH = str(DATA_DIR / "expenses.csv")
JSON_DIR = str(DATA_DIR / "receipts_json")

# In-memory store for uploaded images so we can serve them back
# Keyed by filename, value is (image_bytes, suffix)
_uploaded_images: dict = {}

# ═══════════════════════════════════════════════════════════════════════════
#  FRONTEND — Modern HTML/CSS/JS SPA
# ═══════════════════════════════════════════════════════════════════════════

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Raseed — Bill & Receipt Analyzer</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
/* ═══════════════════════════════════════════════════════════════════════
   CSS VARIABLES
   ═══════════════════════════════════════════════════════════════════════ */
:root {
    --bg-primary: #0a0a1a;
    --bg-secondary: #12122a;
    --bg-card: rgba(255,255,255,0.04);
    --bg-card-hover: rgba(255,255,255,0.07);
    --border: rgba(255,255,255,0.08);
    --border-hover: rgba(255,255,255,0.15);
    --text-primary: #e8e8f0;
    --text-secondary: #8888bb;
    --text-muted: #5555aa;
    --accent-1: #6c63ff;
    --accent-2: #a855f7;
    --accent-gradient: linear-gradient(135deg, #6c63ff, #a855f7);
    --success: #22c55e;
    --success-bg: rgba(34,197,94,0.1);
    --danger: #ef4444;
    --danger-bg: rgba(239,68,68,0.1);
    --warning: #f59e0b;
    --warning-bg: rgba(245,158,11,0.1);
    --radius: 12px;
    --radius-lg: 16px;
    --shadow: 0 4px 24px rgba(0,0,0,0.3);
}

/* ═══════════════════════════════════════════════════════════════════════
   RESET
   ═══════════════════════════════════════════════════════════════════════ */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html { scroll-behavior: smooth; }
body {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    background: var(--bg-primary);
    color: var(--text-primary);
    min-height: 100vh;
    line-height: 1.6;
    overflow-x: hidden;
}
a { color: var(--accent-1); text-decoration: none; transition: color 0.2s; }
a:hover { color: var(--accent-2); }

/* ═══════════════════════════════════════════════════════════════════════
   LAYOUT
   ═══════════════════════════════════════════════════════════════════════ */
.app { display: flex; min-height: 100vh; }

/* ── Sidebar ─────────────────────────────────────────────────────── */
.sidebar {
    width: 280px;
    background: var(--bg-secondary);
    border-right: 1px solid var(--border);
    padding: 1.5rem;
    flex-shrink: 0;
    overflow-y: auto;
    position: sticky;
    top: 0;
    height: 100vh;
    display: flex;
    flex-direction: column;
    gap: 1rem;
}
.sidebar-brand {
    text-align: center;
    padding: 1rem 0 0.5rem;
}
.sidebar-brand .logo {
    width: 48px; height: 48px;
    background: var(--accent-gradient);
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.5rem;
    margin: 0 auto 0.5rem;
    box-shadow: 0 4px 16px rgba(108,99,255,0.3);
}
.sidebar-brand h1 {
    font-size: 1.3rem;
    font-weight: 800;
    background: var(--accent-gradient);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.sidebar-brand p { color: var(--text-muted); font-size: 0.75rem; margin-top: 0.1rem; }

.sidebar-section { }
.sidebar-section-title {
    font-size: 0.65rem;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 1px;
    font-weight: 600;
    margin-bottom: 0.6rem;
    padding: 0 0.3rem;
}

.sample-item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.5rem 0.6rem;
    border-radius: 8px;
    cursor: pointer;
    transition: all 0.15s;
    font-size: 0.8rem;
    color: var(--text-secondary);
    border: none;
    background: transparent;
    width: 100%;
    text-align: left;
}
.sample-item:hover { background: var(--bg-card); color: var(--text-primary); }
.sample-item .dot {
    width: 6px; height: 6px;
    border-radius: 50%;
    flex-shrink: 0;
}
.dot-ok { background: var(--success); }
.dot-warn { background: var(--danger); }
.sample-item .name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sample-item .tag {
    font-size: 0.6rem;
    padding: 0.1rem 0.4rem;
    border-radius: 4px;
    font-weight: 500;
}
.tag-ok { background: var(--success-bg); color: var(--success); }
.tag-warn { background: var(--danger-bg); color: var(--danger); }

.stat-box {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 0.8rem;
}
.stat-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.4rem 0;
}
.stat-row + .stat-row { border-top: 1px solid var(--border); }
.stat-label { font-size: 0.75rem; color: var(--text-secondary); }
.stat-value { font-size: 0.9rem; font-weight: 600; color: var(--text-primary); }

.btn-danger {
    width: 100%;
    padding: 0.5rem;
    border: 1px solid var(--danger-bg);
    background: var(--danger-bg);
    color: var(--danger);
    border-radius: 8px;
    cursor: pointer;
    font-size: 0.8rem;
    transition: all 0.2s;
    font-family: inherit;
}
.btn-danger:hover { background: rgba(239,68,68,0.2); }

/* ── Main ────────────────────────────────────────────────────────── */
.main {
    flex: 1;
    padding: 2rem 2.5rem;
    max-width: calc(100vw - 280px);
    overflow-y: auto;
}

/* ═══════════════════════════════════════════════════════════════════════
   HEADER
   ═══════════════════════════════════════════════════════════════════════ */
.header {
    text-align: center;
    padding: 1rem 0 1.5rem;
    animation: fadeDown 0.5s ease;
}
.header h1 {
    font-size: 2.5rem;
    font-weight: 800;
    background: var(--accent-gradient);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    letter-spacing: -0.5px;
}
.header p { color: var(--text-secondary); font-size: 0.95rem; margin-top: 0.2rem; }

/* ═══════════════════════════════════════════════════════════════════════
   UPLOAD ZONE
   ═══════════════════════════════════════════════════════════════════════ */
.upload-zone {
    border: 2px dashed var(--border);
    border-radius: var(--radius-lg);
    padding: 2.5rem 2rem;
    text-align: center;
    cursor: pointer;
    transition: all 0.3s;
    position: relative;
    margin-bottom: 1.5rem;
    animation: fadeUp 0.5s ease both;
}
.upload-zone:hover, .upload-zone.dragover {
    border-color: var(--accent-1);
    background: rgba(108,99,255,0.04);
}
.upload-zone .icon { font-size: 2.5rem; margin-bottom: 0.5rem; }
.upload-zone p { color: var(--text-secondary); font-weight: 500; }
.upload-zone .hint { font-size: 0.75rem; color: var(--text-muted); margin-top: 0.2rem; }
.upload-zone input[type="file"] {
    position: absolute; inset: 0; opacity: 0; cursor: pointer;
}

/* ═══════════════════════════════════════════════════════════════════════
   CARDS
   ═══════════════════════════════════════════════════════════════════════ */
.card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    padding: 1.5rem;
    margin-bottom: 1.25rem;
    transition: border-color 0.2s;
    animation: fadeUp 0.5s ease both;
}
.card:hover { border-color: var(--border-hover); }
.card-title {
    font-size: 0.9rem;
    font-weight: 600;
    color: var(--text-primary);
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

/* ═══════════════════════════════════════════════════════════════════════
   STATUS BADGE
   ═══════════════════════════════════════════════════════════════════════ */
.status-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.6rem 1.2rem;
    border-radius: 10px;
    font-weight: 600;
    font-size: 0.85rem;
    margin-bottom: 1rem;
}
.status-badge.success {
    background: var(--success-bg);
    border: 1px solid rgba(34,197,94,0.2);
    color: var(--success);
}
.status-badge.danger {
    background: var(--danger-bg);
    border: 1px solid rgba(239,68,68,0.2);
    color: var(--danger);
}

/* ═══════════════════════════════════════════════════════════════════════
   RECEIPT ROW
   ═══════════════════════════════════════════════════════════════════════ */
.receipt-row {
    display: flex;
    gap: 1.5rem;
    margin-bottom: 1.25rem;
}
.receipt-img-wrap {
    flex: 0 0 340px;
    border-radius: var(--radius);
    overflow: hidden;
    border: 1px solid var(--border);
    background: var(--bg-secondary);
}
.receipt-img-wrap img { width: 100%; display: block; }
.receipt-data-wrap { flex: 1; min-width: 0; }

/* ═══════════════════════════════════════════════════════════════════════
   METRICS
   ═══════════════════════════════════════════════════════════════════════ */
.metrics {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.6rem;
    margin-bottom: 0.8rem;
}
.metric {
    background: rgba(255,255,255,0.03);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.8rem;
    text-align: center;
    transition: all 0.2s;
}
.metric:hover { background: var(--bg-card-hover); transform: translateY(-1px); }
.metric-label { font-size: 0.65rem; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.5px; font-weight: 500; }
.metric-value { font-size: 1.15rem; font-weight: 700; color: var(--text-primary); margin-top: 0.15rem; }
.metric-value.danger { color: var(--danger); }
.metric-value.success { color: var(--success); }

/* Gap bar */
.gap-wrap { margin: 0.5rem 0; }
.gap-hdr { display: flex; justify-content: space-between; font-size: 0.75rem; color: var(--text-secondary); margin-bottom: 0.25rem; }
.gap-track { height: 6px; background: rgba(255,255,255,0.05); border-radius: 3px; overflow: hidden; }
.gap-fill { height: 100%; border-radius: 3px; transition: width 0.8s ease; }
.gap-fill.ok { background: linear-gradient(90deg, var(--success), #4ade80); }
.gap-fill.bad { background: linear-gradient(90deg, var(--danger), #f87171); }

/* Mismatch note */
.note-box {
    margin-top: 0.6rem;
    padding: 0.6rem 0.8rem;
    background: var(--warning-bg);
    border: 1px solid rgba(245,158,11,0.15);
    border-radius: 8px;
    color: var(--warning);
    font-size: 0.8rem;
}

/* ═══════════════════════════════════════════════════════════════════════
   ITEMS TABLE
   ═══════════════════════════════════════════════════════════════════════ */
.items-table { width: 100%; border-collapse: collapse; }
.items-table th {
    text-align: left;
    padding: 0.5rem 0.6rem;
    font-size: 0.65rem;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.5px;
    font-weight: 600;
    border-bottom: 1px solid var(--border);
}
.items-table td {
    padding: 0.55rem 0.6rem;
    border-bottom: 1px solid rgba(255,255,255,0.03);
    font-size: 0.85rem;
    color: var(--text-secondary);
}
.items-table tr:hover td { background: rgba(255,255,255,0.02); }
.items-table .idx { color: var(--text-muted); font-weight: 600; width: 2rem; }
.items-table .name { color: var(--text-primary); }
.items-table .center { text-align: center; color: var(--text-muted); }
.items-table .right { text-align: right; font-weight: 500; }
.items-table .mono { font-family: 'JetBrains Mono', monospace; font-size: 0.8rem; }

/* ═══════════════════════════════════════════════════════════════════════
   TABS
   ═══════════════════════════════════════════════════════════════════════ */
.tab-bar {
    display: flex;
    gap: 0.25rem;
    background: rgba(255,255,255,0.03);
    border-radius: 10px;
    padding: 0.25rem;
    margin-bottom: 1rem;
}
.tab-btn {
    flex: 1;
    padding: 0.5rem 0.8rem;
    border: none;
    border-radius: 8px;
    background: transparent;
    color: var(--text-muted);
    font-size: 0.8rem;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.2s;
    font-family: inherit;
}
.tab-btn:hover { color: var(--text-secondary); }
.tab-btn.active {
    background: var(--accent-gradient);
    color: #fff;
    box-shadow: 0 2px 8px rgba(108,99,255,0.3);
}
.tab-pane { display: none; }
.tab-pane.active { display: block; animation: fadeIn 0.25s ease; }

/* ═══════════════════════════════════════════════════════════════════════
   CODE BLOCKS
   ═══════════════════════════════════════════════════════════════════════ */
pre {
    background: #0d0d1f;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1rem;
    overflow-x: auto;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    line-height: 1.7;
    color: #c0c0e0;
}
code { font-family: 'JetBrains Mono', monospace; }

/* ═══════════════════════════════════════════════════════════════════════
   FLAGGED ITEMS
   ═══════════════════════════════════════════════════════════════════════ */
.flagged-item {
    background: var(--danger-bg);
    border: 1px solid rgba(239,68,68,0.12);
    border-radius: var(--radius);
    padding: 1rem;
    margin-bottom: 0.6rem;
}
.flagged-item .head {
    display: flex; justify-content: space-between; align-items: center;
}
.flagged-item .shop-name { font-weight: 600; color: #fca5a5; font-size: 0.9rem; }
.flagged-item .src { font-size: 0.7rem; color: var(--text-muted); }
.flagged-item .figures {
    display: flex; gap: 1.2rem; margin-top: 0.3rem; font-size: 0.8rem;
}
.flagged-item .figures .val { font-weight: 600; }
.flagged-item .figures .val.danger { color: var(--danger); }
.flagged-item .figures .val.success { color: var(--success); }
.flagged-item .figures .val.warn { color: var(--warning); }
.flagged-item .note {
    margin-top: 0.3rem; font-size: 0.75rem; color: var(--warning);
}

/* ═══════════════════════════════════════════════════════════════════════
   CHARTS
   ═══════════════════════════════════════════════════════════════════════ */
.charts { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin-bottom: 1rem; }
.chart-card {
    background: rgba(255,255,255,0.02);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1rem;
}
.chart-card h4 { font-size: 0.7rem; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 0.5rem; }
.bar-area { display: flex; align-items: flex-end; gap: 3px; height: 110px; }
.bar-g { flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; justify-content: flex-end; }
.bar-col { width: 60%; border-radius: 3px 3px 0 0; min-height: 2px; transition: height 0.5s ease; }
.bar-col.b1 { background: linear-gradient(180deg, #6c63ff, #4f46e5); }
.bar-col.b2 { background: linear-gradient(180deg, #22c55e, #16a34a); }
.bar-col.b3 { background: linear-gradient(180deg, #ef4444, #dc2626); }
.bar-lbl { font-size: 0.5rem; color: var(--text-muted); margin-top: 0.2rem; text-align: center; max-width: 50px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.legend { display: flex; gap: 0.8rem; justify-content: center; margin-top: 0.4rem; font-size: 0.65rem; color: var(--text-secondary); }
.legend span { display: flex; align-items: center; gap: 0.3rem; }
.legend .swatch { width: 8px; height: 8px; border-radius: 2px; display: inline-block; }

.history-tbl { width: 100%; border-collapse: collapse; font-size: 0.75rem; }
.history-tbl th {
    padding: 0.4rem 0.5rem;
    color: var(--text-muted);
    font-weight: 600;
    text-transform: uppercase;
    font-size: 0.6rem;
    letter-spacing: 0.5px;
    border-bottom: 1px solid var(--border);
    text-align: left;
}
.history-tbl td {
    padding: 0.4rem 0.5rem;
    border-bottom: 1px solid rgba(255,255,255,0.03);
    color: var(--text-secondary);
}
.history-tbl tr:hover td { background: rgba(255,255,255,0.02); }

/* ═══════════════════════════════════════════════════════════════════════
   LOADING
   ═══════════════════════════════════════════════════════════════════════ */
.loading-overlay {
    display: none;
    position: fixed; inset: 0;
    background: rgba(10,10,26,0.7);
    backdrop-filter: blur(4px);
    z-index: 999;
    align-items: center;
    justify-content: center;
    flex-direction: column;
    gap: 1rem;
}
.loading-overlay.show { display: flex; }
.spinner {
    width: 40px; height: 40px;
    border: 3px solid rgba(255,255,255,0.06);
    border-top-color: var(--accent-1);
    border-radius: 50%;
    animation: spin 0.7s linear infinite;
}
.loading-overlay p { color: var(--text-secondary); font-size: 0.9rem; }
@keyframes spin { to { transform: rotate(360deg); } }

/* ═══════════════════════════════════════════════════════════════════════
   TOAST
   ═══════════════════════════════════════════════════════════════════════ */
.toast-container {
    position: fixed;
    bottom: 1.5rem; right: 1.5rem;
    z-index: 9999;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
}
.toast {
    padding: 0.7rem 1.2rem;
    border-radius: 10px;
    color: #fff;
    font-size: 0.85rem;
    font-weight: 500;
    animation: slideIn 0.3s ease;
    box-shadow: var(--shadow);
    max-width: 360px;
}
.toast.s { background: linear-gradient(135deg, #22c55e, #16a34a); }
.toast.e { background: linear-gradient(135deg, #ef4444, #dc2626); }
.toast.i { background: linear-gradient(135deg, #6c63ff, #4f46e5); }
@keyframes slideIn { from { transform: translateX(60px); opacity: 0; } to { transform: translateX(0); opacity: 1; } }

/* ═══════════════════════════════════════════════════════════════════════
   EMPTY STATE
   ═══════════════════════════════════════════════════════════════════════ */
.empty-state {
    text-align: center;
    padding: 3rem;
    color: var(--text-muted);
}
.empty-state .icon { font-size: 3rem; margin-bottom: 0.5rem; }

/* ═══════════════════════════════════════════════════════════════════════
   FOOTER
   ═══════════════════════════════════════════════════════════════════════ */
.footer {
    text-align: center;
    padding: 1.5rem 0 0.5rem;
    color: var(--text-muted);
    font-size: 0.7rem;
    border-top: 1px solid var(--border);
    margin-top: 1rem;
}

/* ═══════════════════════════════════════════════════════════════════════
   ANIMATIONS
   ═══════════════════════════════════════════════════════════════════════ */
@keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
@keyframes fadeUp { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
@keyframes fadeDown { from { opacity: 0; transform: translateY(-12px); } to { opacity: 1; transform: translateY(0); } }

/* ═══════════════════════════════════════════════════════════════════════
   RESPONSIVE
   ═══════════════════════════════════════════════════════════════════════ */
@media (max-width: 860px) {
    .app { flex-direction: column; }
    .sidebar { width: 100%; height: auto; position: static; border-right: none; border-bottom: 1px solid var(--border); }
    .main { max-width: 100%; padding: 1.25rem; }
    .receipt-row { flex-direction: column; }
    .receipt-img-wrap { flex: none; }
    .metrics { grid-template-columns: repeat(2, 1fr); }
    .charts { grid-template-columns: 1fr; }
}
</style>
</head>
<body>

<div class="app">

    <!-- ═══════════════════════════════════════════════════════════════
         SIDEBAR
         ═══════════════════════════════════════════════════════════════ -->
    <aside class="sidebar">
        <div class="sidebar-brand">
            <div class="logo">R</div>
            <h1>Raseed</h1>
            <p>Bill &amp; Receipt Analyzer</p>
        </div>

        <div class="sidebar-section">
            <div class="sidebar-section-title">Samples</div>
            <div id="sample-list"></div>
        </div>

        <div class="sidebar-section">
            <div class="sidebar-section-title">Session</div>
            <div class="stat-box">
                <div class="stat-row">
                    <span class="stat-label">Processed</span>
                    <span class="stat-value" id="s-proc">0</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Mismatches</span>
                    <span class="stat-value" id="s-mis">0</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Accuracy</span>
                    <span class="stat-value" id="s-acc">-</span>
                </div>
            </div>
            <button class="btn-danger" onclick="clearSession()" style="margin-top:0.5rem;">Clear</button>
        </div>

        <div style="margin-top:auto; padding-top:1rem; border-top:1px solid var(--border); font-size:0.65rem; color:var(--text-muted); text-align:center;">
            <a href="https://github.com/itsdivyaXhiii11/Raseed">GitHub</a>
        </div>
    </aside>

    <!-- ═══════════════════════════════════════════════════════════════
         MAIN
         ═══════════════════════════════════════════════════════════════ -->
    <main class="main">

        <div class="header">
            <h1>Raseed</h1>
            <p>Upload a receipt — extract, validate, log, and detect mismatches</p>
        </div>

        <!-- Upload -->
        <div class="upload-zone" id="uz">
            <div class="icon"></div>
            <p>Drop your receipt here, or click to browse</p>
            <div class="hint">JPG · PNG · WebP</div>
            <input type="file" id="fi" accept=".jpg,.jpeg,.png,.webp">
        </div>

        <!-- Loading -->
        <div class="loading-overlay" id="loading">
            <div class="spinner"></div>
            <p>Analyzing receipt...</p>
        </div>

        <!-- Toast container -->
        <div class="toast-container" id="toasts"></div>

        <!-- Results -->
        <div id="results" style="display:none;">

            <div id="status-area"></div>

            <div class="receipt-row">
                <div class="receipt-img-wrap" id="rimg"></div>
                <div class="receipt-data-wrap">
                    <div class="card" style="animation-delay:0.05s;">
                        <div class="card-title">Summary</div>
                        <div class="metrics" id="metrics"></div>
                        <div class="gap-wrap" id="gap-wrap"></div>
                        <div id="note-area"></div>
                    </div>
                </div>
            </div>

            <div class="card" style="animation-delay:0.1s;">
                <div class="card-title">Items</div>
                <div id="items-area"></div>
            </div>

            <div class="card" style="animation-delay:0.15s;">
                <div class="card-title">Outputs</div>
                <div class="tab-bar">
                    <button class="tab-btn active" onclick="sw('json')">JSON</button>
                    <button class="tab-btn" onclick="sw('csv')">CSV</button>
                    <button class="tab-btn" onclick="sw('flag')">Flagged</button>
                    <button class="tab-btn" onclick="sw('an')">Analytics</button>
                </div>
                <div class="tab-pane active" id="p-json"></div>
                <div class="tab-pane" id="p-csv"></div>
                <div class="tab-pane" id="p-flag"></div>
                <div class="tab-pane" id="p-an"></div>
            </div>

            <div id="warn-area"></div>
        </div>

        <div class="empty-state" id="empty">
            <div class="icon"></div>
            <p>Upload a receipt or pick a sample</p>
        </div>

        <div class="footer">
            Raseed · Python + Tesseract + Pydantic · <a href="https://github.com/itsdivyaXhiii11/Raseed">GitHub</a>
        </div>
    </main>
</div>

<script>
// ═══════════════════════════════════════════════════════════════════════════
//  STATE
// ═══════════════════════════════════════════════════════════════════════════
let history = [];
let cur = null;

const $ = id => document.getElementById(id);

// ═══════════════════════════════════════════════════════════════════════════
//  TOAST
// ═══════════════════════════════════════════════════════════════════════════
function toast(msg, t = 'i') {
    const el = document.createElement('div');
    el.className = `toast ${t}`;
    el.textContent = msg;
    $('toasts').appendChild(el);
    setTimeout(() => { el.style.opacity = '0'; el.style.transition = 'opacity 0.3s'; setTimeout(() => el.remove(), 300); }, 3000);
}

// ═══════════════════════════════════════════════════════════════════════════
//  SAMPLES
// ═══════════════════════════════════════════════════════════════════════════
async function loadSamples() {
    try {
        const r = await fetch('/api/samples');
        const d = await r.json();
        const list = $('sample-list');
        list.innerHTML = d.samples.map(s =>
            `<button class="sample-item" onclick="proc('${s.path}','${s.name}')">
                <span class="dot ${s.mismatch ? 'dot-warn' : 'dot-ok'}"></span>
                <span class="name">${s.name}</span>
                <span class="tag ${s.mismatch ? 'tag-warn' : 'tag-ok'}">${s.mismatch ? '!' : 'OK'}</span>
            </button>`
        ).join('');
    } catch(e) { console.error(e); }
}

// ═══════════════════════════════════════════════════════════════════════════
//  UPLOAD
// ═══════════════════════════════════════════════════════════════════════════
$('fi').addEventListener('change', e => { if (e.target.files[0]) up(e.target.files[0]); });

const uz = $('uz');
uz.addEventListener('dragover', e => { e.preventDefault(); uz.classList.add('dragover'); });
uz.addEventListener('dragleave', () => uz.classList.remove('dragover'));
uz.addEventListener('drop', e => { e.preventDefault(); uz.classList.remove('dragover'); if (e.dataTransfer.files[0]) up(e.dataTransfer.files[0]); });

async function up(file) {
    const fd = new FormData(); fd.append('image', file);
    await send(fd, file.name);
}

async function proc(path, name) {
    const r = await fetch(`/api/process?path=${encodeURIComponent(path)}&name=${encodeURIComponent(name)}`);
    const d = await r.json();
    if (d.error) { toast(d.error, 'e'); return; }
    showRes(d, name);
}

async function send(fd, name) {
    showLoad(true);
    try {
        const r = await fetch('/api/upload', { method: 'POST', body: fd });
        if (!r.ok) {
            const errText = await r.text();
            try { const ej = JSON.parse(errText); toast(ej.error || 'Upload error', 'e'); }
            catch(e) { toast('Upload failed: ' + errText.slice(0, 100), 'e'); }
            showLoad(false);
            return;
        }
        const d = await r.json();
        if (d.error) { toast(d.error, 'e'); showLoad(false); return; }
        showRes(d, name);
    } catch(e) {
        toast('Upload error: ' + e.message, 'e');
        showLoad(false);
    }
}

// ═══════════════════════════════════════════════════════════════════════════
//  DISPLAY
// ═══════════════════════════════════════════════════════════════════════════
function showRes(d, name) {
    cur = d;
    history.push(d);
    showLoad(false);
    $('empty').style.display = 'none';
    $('results').style.display = 'block';
    $('results').scrollIntoView({ behavior: 'smooth', block: 'start' });
    updStats();

    // Status
    $('status-area').innerHTML = d.total_mismatch
        ? `<div class="status-badge danger">Mismatch: Rs.${d.total} != Rs.${d.calculated_total} (gap Rs.${d.mismatch_gap})</div>`
        : `<div class="status-badge success">Match: Rs.${d.total} = Rs.${d.calculated_total}</div>`;

    // Image
    $('rimg').innerHTML = `<img src="/api/image?name=${encodeURIComponent(name)}" alt="receipt">`;

    // Metrics
    const mm = [
        { l: 'Shop', v: d.shop_name, c: '' },
        { l: 'Date', v: d.date, c: '' },
        { l: 'Items', v: d.items.length, c: '' },
        { l: 'Total', v: 'Rs.' + d.total.toFixed(2), c: d.total_mismatch ? 'danger' : '' },
        { l: 'Calc', v: 'Rs.' + d.calculated_total.toFixed(2), c: d.total_mismatch ? '' : 'success' },
        { l: 'Gap', v: 'Rs.' + d.mismatch_gap.toFixed(2), c: d.total_mismatch ? 'danger' : 'success' },
    ];
    $('metrics').innerHTML = mm.map(m => `<div class="metric"><div class="metric-label">${m.l}</div><div class="metric-value ${m.c}">${m.v}</div></div>`).join('');

    // Gap bar
    const gp = Math.min(d.mismatch_gap / Math.max(d.total, 1) * 100, 100);
    const bc = d.total_mismatch ? 'bad' : 'ok';
    $('gap-wrap').innerHTML = `
        <div class="gap-hdr"><span>Accuracy</span><span>${(100-gp).toFixed(1)}%</span></div>
        <div class="gap-track"><div class="gap-fill ${bc}" style="width:${100-gp}%"></div></div>`;

    // Note
    $('note-area').innerHTML = d.mismatch_note ? `<div class="note-box">${d.mismatch_note}</div>` : '';

    // Items
    if (d.items.length) {
        $('items-area').innerHTML = `<table class="items-table"><thead><tr><th>#</th><th>Item</th><th class="center">Qty</th><th class="right">Line Total</th><th class="right">Unit</th></tr></thead><tbody>
            ${d.items.map((x,i) => `<tr><td class="idx">${i+1}</td><td class="name">${x.name}</td><td class="center">${x.quantity}</td><td class="right mono">Rs.${x.line_total.toFixed(2)}</td><td class="right mono" style="color:var(--text-muted)">Rs.${x.unit_price.toFixed(2)}</td></tr>`).join('')}
        </tbody></table>`;
    } else {
        $('items-area').innerHTML = '<div class="empty-state"><div class="icon"></div><p>No items parsed</p></div>';
    }

    // Tabs
    renderJSON(d);
    renderCSV();
    renderFlag();
    renderAn();

    // Warnings
    $('warn-area').innerHTML = (d.warnings && d.warnings.length)
        ? `<div class="card"><div class="card-title">Warnings</div>${d.warnings.map(w => `<div class="note-box" style="margin-bottom:0.3rem;">${w}</div>`).join('')}</div>`
        : '';

    toast(`${d.shop_name}`, 's');
}

// ═══════════════════════════════════════════════════════════════════════════
//  TABS
// ═══════════════════════════════════════════════════════════════════════════
function sw(id) {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
    document.querySelector(`.tab-btn[onclick="sw('${id}')"]`).classList.add('active');
    $(`p-${id}`).classList.add('active');
}

function renderJSON(d) {
    $('p-json').innerHTML = `<pre>${hl(JSON.stringify(d, null, 2))}</pre>`;
}

async function renderCSV() {
    try {
        const r = await fetch('/api/csv'); const d = await r.json();
        $('p-csv').innerHTML = `<pre>${esc(d.csv)}</pre>`;
    } catch(e) { $('p-csv').innerHTML = ''; }
}

async function renderFlag() {
    try {
        const r = await fetch('/api/flagged'); const d = await r.json();
        if (d.flagged && d.flagged.length) {
            $('p-flag').innerHTML = `<p style="margin-bottom:0.6rem;font-size:0.8rem;color:var(--text-secondary);">${d.flagged.length} flagged</p>
                ${d.flagged.map(f => `<div class="flagged-item"><div class="head"><span class="shop-name">${f.shop_name}</span><span class="src">${f.source_file}</span></div>
                <div class="figures"><span>Total: <span class="val danger">Rs.${f.receipt_total}</span></span><span>Calc: <span class="val success">Rs.${f.calculated_total}</span></span><span>Gap: <span class="val warn">Rs.${f.mismatch_gap}</span></span></div>
                ${f.mismatch_note ? `<div class="note">${f.mismatch_note}</div>` : ''}</div>`).join('')}`;
        } else {
            $('p-flag').innerHTML = '<div class="empty-state"><div class="icon"></div><p style="color:var(--success);">All totals match</p></div>';
        }
    } catch(e) { $('p-flag').innerHTML = ''; }
}

function renderAn() {
    if (!history.length) { $('p-an').innerHTML = '<div class="empty-state"><p>No data</p></div>'; return; }

    const mx = Math.max(...history.map(h => Math.max(h.total, h.calculated_total)), 1);
    const mg = Math.max(...history.map(h => h.mismatch_gap), 1);

    const bars = history.map(h => {
        const th = (h.total / mx * 100).toFixed(0);
        const ch = (h.calculated_total / mx * 100).toFixed(0);
        const lb = h.shop_name.length > 7 ? h.shop_name.slice(0,7)+'…' : h.shop_name;
        return `<div class="bar-g"><div style="display:flex;gap:2px;align-items:flex-end;height:100px;"><div class="bar-col b1" style="height:${th}%" title="Rs.${h.total}"></div><div class="bar-col b2" style="height:${ch}%" title="Rs.${h.calculated_total}"></div></div><div class="bar-lbl">${lb}</div></div>`;
    }).join('');

    const gbars = history.map(h => {
        const gh = (h.mismatch_gap / mg * 100).toFixed(0);
        const lb = h.shop_name.length > 7 ? h.shop_name.slice(0,7)+'…' : h.shop_name;
        return `<div class="bar-g"><div class="bar-col b3" style="height:${gh}%;width:40%;" title="Rs.${h.mismatch_gap}"></div><div class="bar-lbl">${lb}</div></div>`;
    }).join('');

    const rows = history.map((h,i) => `<tr><td>${i+1}</td><td>${h.shop_name}</td><td>${h.date}</td><td>${h.items.length}</td><td class="mono">Rs.${h.total.toFixed(2)}</td><td class="mono">Rs.${h.calculated_total.toFixed(2)}</td><td class="mono">Rs.${h.mismatch_gap.toFixed(2)}</td><td>${h.total_mismatch ? 'Mismatch' : 'OK'}</td></tr>`).join('');

    $('p-an').innerHTML = `
        <div class="charts">
            <div class="chart-card"><h4>Totals vs Calculated</h4><div class="bar-area">${bars}</div><div class="legend"><span><span class="swatch" style="background:#6c63ff"></span>Total</span><span><span class="swatch" style="background:#22c55e"></span>Calc</span></div></div>
            <div class="chart-card"><h4>Mismatch Gaps</h4><div class="bar-area">${gbars}</div><div class="legend"><span><span class="swatch" style="background:#ef4444"></span>Gap</span></div></div>
        </div>
        <h4 style="font-size:0.7rem;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.5px;margin-bottom:0.4rem;">History</h4>
        <table class="history-tbl"><thead><tr><th>#</th><th>Shop</th><th>Date</th><th>Items</th><th>Total</th><th>Calc</th><th>Gap</th><th>St</th></tr></thead><tbody>${rows}</tbody></table>`;
}

// ═══════════════════════════════════════════════════════════════════════════
//  SESSION
// ═══════════════════════════════════════════════════════════════════════════
function updStats() {
    const t = history.length, m = history.filter(h => h.total_mismatch).length;
    $('s-proc').textContent = t;
    $('s-mis').textContent = m;
    $('s-acc').textContent = t ? ((1-m/t)*100).toFixed(1)+'%' : '—';
}

function clearSession() {
    history = []; cur = null;
    updStats();
    $('results').style.display = 'none';
    $('empty').style.display = 'block';
    toast('Cleared', 'i');
}

// ═══════════════════════════════════════════════════════════════════════════
//  LOADING
// ═══════════════════════════════════════════════════════════════════════════
function showLoad(v) { $('loading').classList.toggle('show', v); }

// ═══════════════════════════════════════════════════════════════════════════
//  HELPERS
// ═══════════════════════════════════════════════════════════════════════════
function esc(s) { return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function hl(j) {
    return esc(j)
        .replace(/"([^"]+)":/g, '<span style="color:#7ec8e3;">"$1"</span>:')
        .replace(/: "([^"]+)"/g, ': <span style="color:#a8e6a3;">"$1"</span>')
        .replace(/: (\d+\.?\d*)/g, ': <span style="color:#ffb74d;">$1</span>')
        .replace(/: (true|false)/g, ': <span style="color:#ce93d8;">$1</span>')
        .replace(/: (null)/g, ': <span style="color:#888;">$1</span>');
}

// ═══════════════════════════════════════════════════════════════════════════
//  INIT
// ═══════════════════════════════════════════════════════════════════════════
loadSamples();
</script>
</body>
</html>"""


# ═══════════════════════════════════════════════════════════════════════════
#  HTTP HANDLER
# ═══════════════════════════════════════════════════════════════════════════

class Handler(BaseHTTPRequestHandler):
    # Silence default logging (we do our own)
    def log_message(self, format, *args):
        pass

    def _json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _html(self, h, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(h.encode())

    def _err(self, msg, status=400):
        self._json({"error": msg}, status)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length == 0:
                return b""
            return self.rfile.read(length)
        except Exception:
            return b""

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/":
            self._html(HTML)
        elif path == "/api/samples":
            samples = []
            for f in sorted(SAMPLE_DIR.iterdir()):
                if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                    samples.append({
                        "name": f.name,
                        "path": str(f),
                        "mismatch": "mismatch" in f.name or "no_items" in f.name,
                    })
            self._json({"samples": samples})
        elif path == "/api/process":
            p = qs.get("path", [None])[0]
            n = qs.get("name", ["receipt"])[0]
            if not p or not os.path.exists(p):
                self._err("File not found")
                return
            try:
                self._json(_process(p, n))
            except Exception as e:
                self._err(str(e), 500)
        elif path == "/api/image":
            n = qs.get("name", [""])[0]
            # Check uploaded images first
            if n in _uploaded_images:
                img_bytes, suffix = _uploaded_images[n]
                self.send_response(200)
                self.send_header("Content-Type", f"image/{suffix.lstrip('.').replace('jpg', 'jpeg')}")
                self.end_headers()
                self.wfile.write(img_bytes)
                return
            # Then check sample directory
            fp = SAMPLE_DIR / n
            if fp.exists():
                self.send_response(200)
                self.send_header("Content-Type", "image/" + fp.suffix.lstrip(".").replace("jpg", "jpeg"))
                self.end_headers()
                with open(fp, "rb") as f:
                    self.wfile.write(f.read())
            else:
                self._err("Not found", 404)
        elif path == "/api/csv":
            if os.path.exists(CSV_PATH):
                with open(CSV_PATH) as f:
                    self._json({"csv": f.read()})
            else:
                self._json({"csv": ""})
        elif path == "/api/flagged":
            if not os.path.exists(CSV_PATH):
                self._json({"flagged": []})
                return
            with open(CSV_PATH) as f:
                reader = csv_mod.DictReader(f)
                self._json({"flagged": [r for r in reader if r.get("mismatch") == "True"]})
        else:
            self._err("Not found", 404)

    def _parse_multipart(self, body: bytes, content_type: str):
        """Parse multipart/form-data manually (cgi removed in Python 3.13+).

        Handles: --boundary\r\nheaders\r\n\r\n<data>\r\n--boundary--\r\n
        """
        boundary_match = re.search(r'boundary=([^;\s]+)', content_type)
        if not boundary_match:
            return None, None
        boundary = boundary_match.group(1).encode()

        # Split on the boundary delimiter
        delimiter = b'--' + boundary
        parts = body.split(delimiter)

        for part in parts:
            # Strip leading \r\n
            if part.startswith(b'\r\n'):
                part = part[2:]

            # Find end of headers
            hdr_end = part.find(b'\r\n\r\n')
            if hdr_end == -1:
                continue

            headers_raw = part[:hdr_end].decode(errors='replace')
            data = part[hdr_end + 4:]

            # Strip trailing \r\n-- (closing boundary)
            if data.endswith(b'--\r\n'):
                data = data[:-4]
            elif data.endswith(b'--'):
                data = data[:-2]
            elif data.endswith(b'\r\n'):
                data = data[:-2]

            name_match = re.search(r'name="([^"]+)"', headers_raw)
            filename_match = re.search(r'filename="([^"]*)"', headers_raw)

            if name_match and name_match.group(1) == 'image' and filename_match:
                fn = filename_match.group(1) or 'upload.png'
                return data, fn

        return None, None

    def do_POST(self):
        try:
            if urlparse(self.path).path == "/api/upload":
                body = self._body()
                ct = self.headers.get("Content-Type", "")
                if not body:
                    self._err("Empty request body")
                    return
                data, filename = self._parse_multipart(body, ct)
                if data is None or not filename:
                    self._err("No image file found in upload. Ensure the form field is named 'image'.")
                    return
                suf = Path(filename).suffix or ".png"
                # Store the uploaded image in memory for serving
                _uploaded_images[filename] = (data, suf)
                with tempfile.NamedTemporaryFile(delete=False, suffix=suf) as tmp:
                    tmp.write(data)
                    tp = tmp.name
                try:
                    self._json(_process(tp, filename))
                except Exception as e:
                    self._err(str(e), 500)
                finally:
                    try:
                        os.unlink(tp)
                    except Exception:
                        pass
            else:
                self._err("Not found", 404)
        except Exception as e:
            self._err(f"Server error: {e}", 500)


# ═══════════════════════════════════════════════════════════════════════════
#  PROCESSING
# ═══════════════════════════════════════════════════════════════════════════

@lru_cache(maxsize=32)
def _cached(path):
    img = load_image(path)
    txt = extract_text(img.path)
    r = parse_receipt(txt)
    s = receipt_to_schema(r)
    w = validate_receipt(r)
    return s, r, w

def _process(path, name):
    s, r, w = _cached(path)
    save_receipt_json(s, output_dir=JSON_DIR)
    append_to_csv(r, s, csv_path=CSV_PATH, source_file=name)
    data = json.loads(s.model_dump_json())
    data["warnings"] = w
    return data


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════

def main():
    server = HTTPServer((HOST, PORT), Handler)
    print(f"  Raseed running at http://localhost:{PORT}")
    webbrowser.open(f"http://localhost:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()

if __name__ == "__main__":
    main()
