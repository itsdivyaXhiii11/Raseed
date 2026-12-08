#!/usr/bin/env python3
"""
Raseed — Web UI Server

A beautiful, interactive web interface for the Bill & Receipt Analyzer.
No external dependencies needed — uses Python's built-in http.server.

Run with:
    python server.py

Then open http://localhost:8080 in your browser.
"""

import json
import os
import sys
import tempfile
import webbrowser
from functools import lru_cache
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

# Add project root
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


# ═══════════════════════════════════════════════════════════════════════════
#  FRONTEND — Complete HTML/CSS/JS Single Page App
# ═══════════════════════════════════════════════════════════════════════════

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Raseed — Bill & Receipt Analyzer</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
<style>
    /* ═══════════════════════════════════════════════════════════════════
       RESET & BASE
       ═══════════════════════════════════════════════════════════════════ */
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    html { scroll-behavior: smooth; }
    body {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        background: linear-gradient(135deg, #0f0c29 0%, #1a1a3e 50%, #24243e 100%);
        color: #e0e0f0;
        min-height: 100vh;
        line-height: 1.6;
    }
    a { color: #667eea; text-decoration: none; }
    a:hover { color: #8b9cf7; }

    /* ═══════════════════════════════════════════════════════════════════
       LAYOUT
       ═══════════════════════════════════════════════════════════════════ */
    .app-container {
        display: flex;
        min-height: 100vh;
    }

    /* ── Sidebar ───────────────────────────────────────────────────── */
    .sidebar {
        width: 300px;
        background: rgba(255, 255, 255, 0.03);
        border-right: 1px solid rgba(255, 255, 255, 0.06);
        padding: 2rem 1.5rem;
        flex-shrink: 0;
        overflow-y: auto;
        position: sticky;
        top: 0;
        height: 100vh;
    }
    .sidebar-logo {
        text-align: center;
        margin-bottom: 2rem;
    }
    .sidebar-logo .icon { font-size: 2.5rem; }
    .sidebar-logo h1 {
        font-size: 1.5rem;
        font-weight: 800;
        background: linear-gradient(135deg, #667eea, #764ba2);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-top: 0.3rem;
    }
    .sidebar-logo p {
        color: #5555aa;
        font-size: 0.8rem;
        margin-top: 0.2rem;
    }
    .sidebar-card {
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.06);
        border-radius: 14px;
        padding: 1.2rem;
        margin-bottom: 1rem;
    }
    .sidebar-card h3 {
        font-size: 0.8rem;
        color: #8888bb;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-bottom: 0.8rem;
    }
    .sidebar-card p, .sidebar-card li {
        font-size: 0.85rem;
        color: #a0a0c8;
        line-height: 1.7;
    }
    .sidebar-card ul { list-style: none; padding: 0; }
    .sidebar-card ul li::before { content: "→ "; color: #667eea; }
    .sidebar-stat {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 0.5rem 0;
        border-bottom: 1px solid rgba(255,255,255,0.04);
    }
    .sidebar-stat:last-child { border-bottom: none; }
    .sidebar-stat-label { color: #8888aa; font-size: 0.8rem; }
    .sidebar-stat-value { color: #e0e0ff; font-weight: 600; font-size: 0.95rem; }

    .sample-btn {
        display: block;
        width: 100%;
        padding: 0.6rem 0.8rem;
        margin-bottom: 0.4rem;
        background: rgba(102, 126, 234, 0.08);
        border: 1px solid rgba(102, 126, 234, 0.15);
        border-radius: 8px;
        color: #b0b0e0;
        font-size: 0.8rem;
        cursor: pointer;
        transition: all 0.2s;
        text-align: left;
    }
    .sample-btn:hover {
        background: rgba(102, 126, 234, 0.15);
        border-color: rgba(102, 126, 234, 0.3);
        color: #fff;
        transform: translateX(3px);
    }
    .sample-btn .badge {
        float: right;
        font-size: 0.7rem;
        padding: 0.1rem 0.4rem;
        border-radius: 4px;
    }
    .badge-ok { background: rgba(0, 200, 83, 0.15); color: #69f0ae; }
    .badge-mismatch { background: rgba(255, 82, 82, 0.15); color: #ff5252; }

    .clear-btn {
        width: 100%;
        padding: 0.6rem;
        background: rgba(255, 82, 82, 0.08);
        border: 1px solid rgba(255, 82, 82, 0.15);
        border-radius: 8px;
        color: #ff8a80;
        font-size: 0.8rem;
        cursor: pointer;
        transition: all 0.2s;
        margin-top: 0.5rem;
    }
    .clear-btn:hover {
        background: rgba(255, 82, 82, 0.15);
    }

    /* ── Main content ──────────────────────────────────────────────── */
    .main-content {
        flex: 1;
        padding: 2rem 2.5rem;
        overflow-y: auto;
        max-width: calc(100vw - 300px);
    }

    /* ── Header ────────────────────────────────────────────────────── */
    .page-header {
        text-align: center;
        padding: 1.5rem 0 2rem 0;
        animation: fadeInDown 0.6s ease;
    }
    .page-header h1 {
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        letter-spacing: -1px;
    }
    .page-header p {
        color: #8888bb;
        font-size: 1rem;
        margin-top: 0.3rem;
    }

    /* ── Upload zone ───────────────────────────────────────────────── */
    .upload-zone {
        border: 2px dashed rgba(255, 255, 255, 0.12);
        border-radius: 20px;
        padding: 3rem 2rem;
        text-align: center;
        cursor: pointer;
        transition: all 0.3s ease;
        animation: fadeInUp 0.6s ease both;
        margin-bottom: 2rem;
        position: relative;
    }
    .upload-zone:hover, .upload-zone.dragover {
        border-color: rgba(102, 126, 234, 0.5);
        background: rgba(102, 126, 234, 0.05);
    }
    .upload-zone .icon { font-size: 3rem; margin-bottom: 0.5rem; }
    .upload-zone p { color: #8888aa; font-weight: 500; }
    .upload-zone .hint { font-size: 0.8rem; color: #5555aa; margin-top: 0.3rem; }
    .upload-zone input[type="file"] {
        position: absolute;
        inset: 0;
        opacity: 0;
        cursor: pointer;
    }

    /* ── Glass card ────────────────────────────────────────────────── */
    .card {
        background: rgba(255, 255, 255, 0.05);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 18px;
        padding: 1.8rem;
        margin-bottom: 1.5rem;
        transition: all 0.3s ease;
        animation: fadeInUp 0.5s ease both;
    }
    .card:hover {
        border-color: rgba(255, 255, 255, 0.14);
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.2);
    }
    .card-title {
        font-size: 1rem;
        font-weight: 600;
        color: #d0d0f0;
        margin-bottom: 1.2rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    /* ── Receipt preview row ───────────────────────────────────────── */
    .receipt-row {
        display: flex;
        gap: 2rem;
        margin-bottom: 1.5rem;
    }
    .receipt-image {
        flex: 0 0 380px;
        border-radius: 14px;
        overflow: hidden;
        border: 1px solid rgba(255,255,255,0.06);
        animation: fadeInLeft 0.5s ease both;
    }
    .receipt-image img {
        width: 100%;
        display: block;
    }
    .receipt-data {
        flex: 1;
        animation: fadeInRight 0.5s ease both;
    }

    /* ── Status badges ─────────────────────────────────────────────── */
    .badge {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        padding: 0.6rem 1.2rem;
        border-radius: 12px;
        font-weight: 600;
        font-size: 0.9rem;
        margin-bottom: 1rem;
    }
    .badge-success {
        background: linear-gradient(135deg, rgba(0, 200, 83, 0.12), rgba(0, 200, 83, 0.04));
        border: 1px solid rgba(0, 200, 83, 0.25);
        color: #69f0ae;
        animation: pulse 2s infinite;
    }
    .badge-danger {
        background: linear-gradient(135deg, rgba(255, 82, 82, 0.12), rgba(255, 82, 82, 0.04));
        border: 1px solid rgba(255, 82, 82, 0.25);
        color: #ff5252;
        animation: shake 0.5s ease;
    }

    /* ── Metric grid ───────────────────────────────────────────────── */
    .metric-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
        gap: 0.8rem;
        margin: 1rem 0;
    }
    .metric {
        background: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.06);
        border-radius: 12px;
        padding: 1rem;
        text-align: center;
        transition: all 0.2s;
    }
    .metric:hover {
        background: rgba(255, 255, 255, 0.06);
        transform: scale(1.03);
    }
    .metric-label {
        color: #7777aa;
        font-size: 0.7rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        font-weight: 500;
    }
    .metric-value {
        color: #fff;
        font-size: 1.3rem;
        font-weight: 700;
        margin-top: 0.2rem;
    }
    .metric-value.mismatch { color: #ff5252; }
    .metric-value.match { color: #69f0ae; }

    /* ── Gap bar ───────────────────────────────────────────────────── */
    .gap-bar-wrap {
        margin: 0.8rem 0;
    }
    .gap-bar-label {
        display: flex;
        justify-content: space-between;
        font-size: 0.8rem;
        color: #8888aa;
        margin-bottom: 0.3rem;
    }
    .gap-bar {
        height: 8px;
        background: rgba(255, 255, 255, 0.06);
        border-radius: 4px;
        overflow: hidden;
    }
    .gap-bar-fill {
        height: 100%;
        border-radius: 4px;
        transition: width 0.8s ease;
    }
    .gap-bar-fill.match { background: linear-gradient(90deg, #00c853, #69f0ae); }
    .gap-bar-fill.mismatch { background: linear-gradient(90deg, #ff5252, #ff8a80); }

    /* ── Mismatch note ─────────────────────────────────────────────── */
    .mismatch-note {
        margin-top: 0.8rem;
        padding: 0.8rem 1rem;
        background: rgba(255, 152, 0, 0.06);
        border: 1px solid rgba(255, 152, 0, 0.15);
        border-radius: 10px;
        color: #ffb74d;
        font-size: 0.85rem;
        animation: fadeInUp 0.4s ease;
    }

    /* ── Items table ───────────────────────────────────────────────── */
    .items-table { width: 100%; border-collapse: collapse; }
    .items-table th {
        text-align: left;
        padding: 0.6rem 0.8rem;
        font-size: 0.7rem;
        color: #6666aa;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        border-bottom: 1px solid rgba(255,255,255,0.06);
        font-weight: 600;
    }
    .items-table td {
        padding: 0.7rem 0.8rem;
        border-bottom: 1px solid rgba(255,255,255,0.03);
        font-size: 0.9rem;
        color: #c0c0e0;
        animation: fadeInRight 0.3s ease both;
    }
    .items-table tr:hover td { background: rgba(255,255,255,0.02); }
    .items-table .idx { color: #5555aa; font-weight: 600; width: 2rem; }
    .items-table .price { text-align: right; font-weight: 600; color: #e0e0ff; }
    .items-table .sub { color: #8888bb; }
    .items-table .qty { text-align: center; color: #8888bb; }

    /* ── Tabs ───────────────────────────────────────────────────────── */
    .tabs {
        display: flex;
        gap: 0.3rem;
        background: rgba(255, 255, 255, 0.03);
        border-radius: 12px;
        padding: 0.3rem;
        margin-bottom: 1.2rem;
    }
    .tab {
        flex: 1;
        padding: 0.6rem 1rem;
        text-align: center;
        border-radius: 9px;
        border: none;
        background: transparent;
        color: #8888aa;
        font-size: 0.85rem;
        font-weight: 500;
        cursor: pointer;
        transition: all 0.2s;
    }
    .tab:hover { color: #c0c0e0; }
    .tab.active {
        background: linear-gradient(135deg, #667eea, #764ba2);
        color: #fff;
    }
    .tab-content { display: none; }
    .tab-content.active { display: block; animation: fadeIn 0.3s ease; }

    /* ── Code blocks ───────────────────────────────────────────────── */
    pre {
        background: rgba(0, 0, 0, 0.3);
        border: 1px solid rgba(255, 255, 255, 0.06);
        border-radius: 12px;
        padding: 1.2rem;
        overflow-x: auto;
        font-family: 'SF Mono', 'Fira Code', monospace;
        font-size: 0.8rem;
        line-height: 1.6;
        color: #c0c0e0;
    }
    pre .key { color: #7ec8e3; }
    pre .str { color: #a8e6a3; }
    pre .num { color: #ffb74d; }
    pre .bool { color: #ce93d8; }
    pre .null { color: #888; }

    /* ── Flagged items ─────────────────────────────────────────────── */
    .flagged-item {
        background: rgba(255, 82, 82, 0.05);
        border: 1px solid rgba(255, 82, 82, 0.12);
        border-radius: 12px;
        padding: 1rem;
        margin-bottom: 0.8rem;
        animation: fadeInUp 0.4s ease;
    }
    .flagged-item .shop {
        font-weight: 600;
        color: #ff8a80;
        font-size: 1rem;
    }
    .flagged-item .meta {
        display: flex;
        gap: 1.5rem;
        margin-top: 0.4rem;
        font-size: 0.85rem;
    }
    .flagged-item .meta span { color: #a0a0c8; }
    .flagged-item .meta strong { color: #e0e0ff; }
    .flagged-item .meta .red { color: #ff5252; }
    .flagged-item .meta .green { color: #69f0ae; }
    .flagged-item .note {
        margin-top: 0.3rem;
        color: #ffb74d;
        font-size: 0.8rem;
    }

    /* ── Analytics ─────────────────────────────────────────────────── */
    .chart-container {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 1.5rem;
        margin-bottom: 1.5rem;
    }
    .chart-box {
        background: rgba(255,255,255,0.02);
        border: 1px solid rgba(255,255,255,0.05);
        border-radius: 12px;
        padding: 1rem;
    }
    .chart-box h4 {
        font-size: 0.8rem;
        color: #8888bb;
        margin-bottom: 0.8rem;
    }
    .bar-chart { display: flex; align-items: flex-end; gap: 4px; height: 140px; padding-top: 0.5rem; }
    .bar-group { flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; justify-content: flex-end; }
    .bar { width: 60%; border-radius: 4px 4px 0 0; min-height: 2px; transition: height 0.6s ease; position: relative; }
    .bar-total { background: linear-gradient(180deg, #667eea, #4a5fc1); }
    .bar-calc { background: linear-gradient(180deg, #69f0ae, #00c853); }
    .bar-gap { background: linear-gradient(180deg, #ff5252, #d32f2f); }
    .bar-label { font-size: 0.55rem; color: #6666aa; margin-top: 0.3rem; text-align: center; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 60px; }

    .history-table { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
    .history-table th {
        padding: 0.5rem;
        color: #6666aa;
        font-weight: 600;
        text-transform: uppercase;
        font-size: 0.65rem;
        letter-spacing: 0.5px;
        border-bottom: 1px solid rgba(255,255,255,0.06);
        text-align: left;
    }
    .history-table td {
        padding: 0.5rem;
        border-bottom: 1px solid rgba(255,255,255,0.03);
        color: #b0b0d0;
    }
    .history-table tr:hover td { background: rgba(255,255,255,0.02); }

    /* ── Loading ────────────────────────────────────────────────────── */
    .loading {
        display: none;
        text-align: center;
        padding: 3rem;
    }
    .loading.active { display: block; }
    .spinner {
        width: 48px; height: 48px;
        border: 3px solid rgba(255,255,255,0.06);
        border-top-color: #667eea;
        border-radius: 50%;
        animation: spin 0.8s linear infinite;
        margin: 0 auto 1rem;
    }
    @keyframes spin { to { transform: rotate(360deg); } }

    /* ── Empty state ───────────────────────────────────────────────── */
    .empty-state {
        text-align: center;
        padding: 3rem;
        color: #5555aa;
    }
    .empty-state .icon { font-size: 3rem; margin-bottom: 0.5rem; }

    /* ── Footer ────────────────────────────────────────────────────── */
    .footer {
        text-align: center;
        padding: 2rem 0 1rem;
        color: #444466;
        font-size: 0.75rem;
        border-top: 1px solid rgba(255,255,255,0.04);
        margin-top: 2rem;
    }

    /* ── Toast notifications ───────────────────────────────────────── */
    .toast {
        position: fixed;
        bottom: 2rem;
        right: 2rem;
        padding: 1rem 1.5rem;
        border-radius: 12px;
        color: #fff;
        font-weight: 500;
        font-size: 0.9rem;
        z-index: 9999;
        animation: slideInRight 0.3s ease;
        box-shadow: 0 8px 32px rgba(0,0,0,0.3);
    }
    .toast-success { background: linear-gradient(135deg, #00c853, #009624); }
    .toast-error { background: linear-gradient(135deg, #ff5252, #c62828); }
    .toast-info { background: linear-gradient(135deg, #667eea, #4a5fc1); }
    @keyframes slideInRight { from { transform: translateX(100px); opacity: 0; } to { transform: translateX(0); opacity: 1; } }

    /* ── Animations ────────────────────────────────────────────────── */
    @keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
    @keyframes fadeInUp { from { opacity: 0; transform: translateY(20px); } to { opacity: 1; transform: translateY(0); } }
    @keyframes fadeInDown { from { opacity: 0; transform: translateY(-20px); } to { opacity: 1; transform: translateY(0); } }
    @keyframes fadeInLeft { from { opacity: 0; transform: translateX(-20px); } to { opacity: 1; transform: translateX(0); } }
    @keyframes fadeInRight { from { opacity: 0; transform: translateX(20px); } to { opacity: 1; transform: translateX(0); } }
    @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.7; } }
    @keyframes shake { 0%, 100% { transform: translateX(0); } 25% { transform: translateX(-5px); } 75% { transform: translateX(5px); } }

    /* ── Responsive ────────────────────────────────────────────────── */
    @media (max-width: 900px) {
        .app-container { flex-direction: column; }
        .sidebar { width: 100%; height: auto; position: static; border-right: none; border-bottom: 1px solid rgba(255,255,255,0.06); }
        .main-content { max-width: 100%; padding: 1.5rem; }
        .receipt-row { flex-direction: column; }
        .receipt-image { flex: none; }
        .chart-container { grid-template-columns: 1fr; }
    }
</style>
</head>
<body>

<div class="app-container">

    <!-- ═══════════════════════════════════════════════════════════════
         SIDEBAR
         ═══════════════════════════════════════════════════════════════ -->
    <aside class="sidebar">
        <div class="sidebar-logo">
            <div class="icon">🧾</div>
            <h1>Raseed</h1>
            <p>Bill &amp; Receipt Analyzer</p>
        </div>

        <div class="sidebar-card">
            <h3>✨ How it works</h3>
            <ul>
                <li>Upload a receipt image</li>
                <li>Extract shop, date, items, total</li>
                <li>Validate with schema</li>
                <li>Log to growing CSV</li>
                <li>Flag mismatches automatically</li>
            </ul>
        </div>

        <div class="sidebar-card">
            <h3>📁 Sample Receipts</h3>
            <div id="sample-list"></div>
        </div>

        <div class="sidebar-card">
            <h3>📊 Session Stats</h3>
            <div id="session-stats">
                <div class="sidebar-stat">
                    <span class="sidebar-stat-label">Processed</span>
                    <span class="sidebar-stat-value" id="stat-count">0</span>
                </div>
                <div class="sidebar-stat">
                    <span class="sidebar-stat-label">Mismatches</span>
                    <span class="sidebar-stat-value" id="stat-mismatch">0</span>
                </div>
                <div class="sidebar-stat">
                    <span class="sidebar-stat-label">Accuracy</span>
                    <span class="sidebar-stat-value" id="stat-accuracy">—</span>
                </div>
            </div>
            <button class="clear-btn" onclick="clearSession()">🗑️ Clear Session</button>
        </div>
    </aside>

    <!-- ═══════════════════════════════════════════════════════════════
         MAIN CONTENT
         ═══════════════════════════════════════════════════════════════ -->
    <main class="main-content">

        <div class="page-header">
            <h1>🧾 Raseed</h1>
            <p>Intelligent Bill &amp; Receipt Analyzer — Upload, Extract, Validate, Log</p>
        </div>

        <!-- ── Upload Zone ─────────────────────────────────────────── -->
        <div class="upload-zone" id="upload-zone">
            <div class="icon">📄</div>
            <p>Drop your receipt image here</p>
            <div class="hint">JPG, PNG, WebP supported</div>
            <input type="file" id="file-input" accept=".jpg,.jpeg,.png,.webp">
        </div>

        <!-- ── Loading ─────────────────────────────────────────────── -->
        <div class="loading" id="loading">
            <div class="spinner"></div>
            <p style="color:#8888aa;">🔍 Analyzing receipt...</p>
        </div>

        <!-- ── Error ───────────────────────────────────────────────── -->
        <div id="error" style="display:none;"></div>

        <!-- ── Results Container ───────────────────────────────────── -->
        <div id="results" style="display:none;">

            <!-- Status badge -->
            <div id="status-badge"></div>

            <!-- Receipt Image + Data -->
            <div class="receipt-row">
                <div class="receipt-image" id="receipt-image"></div>
                <div class="receipt-data">
                    <div class="card" style="animation-delay:0.1s;">
                        <div class="card-title">📊 Receipt Summary</div>
                        <div class="metric-grid" id="metric-grid"></div>
                        <div class="gap-bar-wrap" id="gap-bar-wrap"></div>
                        <div id="mismatch-note"></div>
                    </div>
                </div>
            </div>

            <!-- Items Table -->
            <div class="card" style="animation-delay:0.2s;">
                <div class="card-title">📋 Line Items</div>
                <div id="items-table"></div>
            </div>

            <!-- Three Outputs Tabs -->
            <div class="card" style="animation-delay:0.3s;">
                <div class="card-title">📦 Three Outputs</div>
                <div class="tabs">
                    <button class="tab active" onclick="switchTab('json')">✅ Validated JSON</button>
                    <button class="tab" onclick="switchTab('csv')">📈 CSV Log</button>
                    <button class="tab" onclick="switchTab('flagged')">🚩 Flagged</button>
                    <button class="tab" onclick="switchTab('analytics')">📊 Analytics</button>
                </div>
                <div class="tab-content active" id="tab-json"></div>
                <div class="tab-content" id="tab-csv"></div>
                <div class="tab-content" id="tab-flagged"></div>
                <div class="tab-content" id="tab-analytics"></div>
            </div>

            <!-- Validation Warnings -->
            <div id="warnings"></div>

        </div>

        <!-- ── Empty state ─────────────────────────────────────────── -->
        <div class="empty-state" id="empty-state">
            <div class="icon">🖼️</div>
            <p>Upload a receipt image to get started</p>
            <p style="font-size:0.8rem; color:#444466; margin-top:0.3rem;">Or select a sample from the sidebar</p>
        </div>

        <div class="footer">
            🧾 <strong>Raseed</strong> — Bill &amp; Receipt Analyzer &nbsp;·&nbsp;
            Built with Python + Tesseract OCR + Pydantic &nbsp;·&nbsp;
            <a href="https://github.com/itsdivyaXhiii11/Raseed">GitHub</a>
        </div>

    </main>
</div>

<script>
// ═══════════════════════════════════════════════════════════════════════════
//  STATE
// ═══════════════════════════════════════════════════════════════════════════

let sessionHistory = [];
let currentResult = null;

// ═══════════════════════════════════════════════════════════════════════════
//  UTILITY
// ═══════════════════════════════════════════════════════════════════════════

function $(id) { return document.getElementById(id); }

function showToast(msg, type = 'info') {
    const t = document.createElement('div');
    t.className = `toast toast-${type}`;
    t.textContent = msg;
    document.body.appendChild(t);
    setTimeout(() => { t.style.opacity = '0'; t.style.transition = 'opacity 0.3s'; setTimeout(() => t.remove(), 300); }, 3000);
}

function syntaxHighlight(json) {
    return json.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/"([^"]+)":/g, '<span class="key">"$1"</span>:')
        .replace(/: "([^"]+)"/g, ': <span class="str">"$1"</span>')
        .replace(/: (\\d+\\.?\\d*)/g, ': <span class="num">$1</span>')
        .replace(/: (true|false)/g, ': <span class="bool">$1</span>')
        .replace(/: (null)/g, ': <span class="null">$1</span>');
}

// ═══════════════════════════════════════════════════════════════════════════
//  LOAD SAMPLES
// ═══════════════════════════════════════════════════════════════════════════

async function loadSamples() {
    try {
        const resp = await fetch('/api/samples');
        const data = await resp.json();
        const list = $('sample-list');
        list.innerHTML = '';
        data.samples.forEach(s => {
            const btn = document.createElement('button');
            btn.className = 'sample-btn';
            const badge = s.mismatch
                ? '<span class="badge badge-mismatch">🚩</span>'
                : '<span class="badge badge-ok">✓</span>';
            btn.innerHTML = `${s.name} ${badge}`;
            btn.onclick = () => processImage(s.path, s.name);
            list.appendChild(btn);
        });
    } catch (e) {
        console.error('Failed to load samples:', e);
    }
}

// ═══════════════════════════════════════════════════════════════════════════
//  UPLOAD HANDLING
// ═══════════════════════════════════════════════════════════════════════════

$('file-input').addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) uploadFile(file);
});

$('upload-zone').addEventListener('dragover', (e) => {
    e.preventDefault();
    $('upload-zone').classList.add('dragover');
});
$('upload-zone').addEventListener('dragleave', () => {
    $('upload-zone').classList.remove('dragover');
});
$('upload-zone').addEventListener('drop', (e) => {
    e.preventDefault();
    $('upload-zone').classList.remove('dragover');
    const file = e.dataTransfer.files[0];
    if (file) uploadFile(file);
});

async function uploadFile(file) {
    const formData = new FormData();
    formData.append('image', file);
    await processFormData(formData, file.name);
}

async function processImage(path, name) {
    const resp = await fetch(`/api/process?path=${encodeURIComponent(path)}&name=${encodeURIComponent(name)}`);
    const data = await resp.json();
    if (data.error) {
        showToast(data.error, 'error');
        return;
    }
    displayResult(data, name);
}

async function processFormData(formData, name) {
    showLoading(true);
    try {
        const resp = await fetch('/api/upload', { method: 'POST', body: formData });
        const data = await resp.json();
        if (data.error) {
            showToast(data.error, 'error');
            showLoading(false);
            return;
        }
        displayResult(data, name);
    } catch (e) {
        showToast('Upload failed: ' + e.message, 'error');
        showLoading(false);
    }
}

// ═══════════════════════════════════════════════════════════════════════════
//  DISPLAY RESULTS
// ═══════════════════════════════════════════════════════════════════════════

function displayResult(data, name) {
    currentResult = data;
    showLoading(false);
    $('empty-state').style.display = 'none';
    $('results').style.display = 'block';
    $('results').scrollIntoView({ behavior: 'smooth', block: 'start' });

    // Add to history
    sessionHistory.push(data);
    updateStats();

    // Status badge
    const badge = $('status-badge');
    if (data.total_mismatch) {
        badge.innerHTML = `<div class="badge badge-danger">🚩 TOTAL MISMATCH — Total: ₹${data.total} ≠ Sum: ₹${data.calculated_total} (Gap: ₹${data.mismatch_gap})</div>`;
    } else {
        badge.innerHTML = `<div class="badge badge-success">✅ TOTALS MATCH — Total: ₹${data.total} = Sum: ₹${data.calculated_total}</div>`;
    }

    // Receipt image
    $('receipt-image').innerHTML = `<img src="/api/image?name=${encodeURIComponent(name)}" alt="Receipt">`;

    // Metrics
    const metrics = [
        { label: '🏪 Shop', value: data.shop_name, cls: '' },
        { label: '📅 Date', value: data.date, cls: '' },
        { label: '📦 Items', value: data.items.length, cls: '' },
        { label: '💰 Total', value: `₹${data.total}`, cls: data.total_mismatch ? 'mismatch' : '' },
        { label: '🧮 Calculated', value: `₹${data.calculated_total}`, cls: data.total_mismatch ? '' : 'match' },
        { label: '📏 Gap', value: `₹${data.mismatch_gap}`, cls: data.total_mismatch ? 'mismatch' : 'match' },
    ];
    $('metric-grid').innerHTML = metrics.map(m =>
        `<div class="metric"><div class="metric-label">${m.label}</div><div class="metric-value ${m.cls}">${m.value}</div></div>`
    ).join('');

    // Gap bar
    const gapPct = Math.min(data.mismatch_gap / Math.max(data.total, 1) * 100, 100);
    const barCls = data.total_mismatch ? 'mismatch' : 'match';
    $('gap-bar-wrap').innerHTML = `
        <div class="gap-bar-label"><span>Accuracy</span><span>${(100 - gapPct).toFixed(1)}%</span></div>
        <div class="gap-bar"><div class="gap-bar-fill ${barCls}" style="width:${100 - gapPct}%;"></div></div>
    `;

    // Mismatch note
    if (data.mismatch_note) {
        $('mismatch-note').innerHTML = `<div class="mismatch-note">📝 <strong>Note:</strong> ${data.mismatch_note}</div>`;
    } else {
        $('mismatch-note').innerHTML = '';
    }

    // Items table
    if (data.items.length > 0) {
        let rows = data.items.map((item, i) => `
            <tr>
                <td class="idx">${i + 1}</td>
                <td>${item.name}</td>
                <td class="qty">${item.quantity}</td>
                <td class="price">₹${item.line_total.toFixed(2)}</td>
                <td class="price sub">₹${item.unit_price.toFixed(2)}</td>
            </tr>
        `).join('');
        $('items-table').innerHTML = `
            <table class="items-table">
                <thead><tr><th>#</th><th>Item Name</th><th>Qty</th><th style="text-align:right;">Line Total</th><th style="text-align:right;">Unit Price</th></tr></thead>
                <tbody>${rows}</tbody>
            </table>
        `;
    } else {
        $('items-table').innerHTML = '<div class="empty-state"><div class="icon">📭</div><p>No line items parsed</p></div>';
    }

    // Tabs
    renderJSONTab(data);
    renderCSVTab();
    renderFlaggedTab();
    renderAnalyticsTab();

    // Warnings
    if (data.warnings && data.warnings.length > 0) {
        $('warnings').innerHTML = `
            <div class="card" style="animation-delay:0.4s;">
                <div class="card-title">⚠️ Validation Warnings</div>
                ${data.warnings.map(w => `<div class="mismatch-note" style="margin-bottom:0.4rem;">⚠️ ${w}</div>`).join('')}
            </div>
        `;
    } else {
        $('warnings').innerHTML = '';
    }

    showToast(`✅ Processed: ${data.shop_name}`, 'success');
}

// ═══════════════════════════════════════════════════════════════════════════
//  TAB RENDERERS
// ═══════════════════════════════════════════════════════════════════════════

function renderJSONTab(data) {
    $('tab-json').innerHTML = `<pre>${syntaxHighlight(JSON.stringify(data, null, 2))}</pre>`;
}

async function renderCSVTab() {
    try {
        const resp = await fetch('/api/csv');
        const text = await resp.text();
        $('tab-csv').innerHTML = `<pre>${text}</pre>`;
    } catch (e) {
        $('tab-csv').innerHTML = '<div class="empty-state"><p>CSV not available</p></div>';
    }
}

async function renderFlaggedTab() {
    try {
        const resp = await fetch('/api/flagged');
        const data = await resp.json();
        if (data.flagged && data.flagged.length > 0) {
            let html = `<p style="margin-bottom:1rem; color:#a0a0c8;">🚩 ${data.flagged.length} flagged receipt(s) — where extracted total ≠ calculated total</p>`;
            data.flagged.forEach(r => {
                html += `
                    <div class="flagged-item">
                        <div style="display:flex; justify-content:space-between;">
                            <span class="shop">🚩 ${r.shop_name}</span>
                            <span style="color:#6666aa; font-size:0.8rem;">${r.source_file}</span>
                        </div>
                        <div class="meta">
                            <span>Total: <strong class="red">₹${r.receipt_total}</strong></span>
                            <span>Calculated: <strong class="green">₹${r.calculated_total}</strong></span>
                            <span>Gap: <strong style="color:#ffb74d;">₹${r.mismatch_gap}</strong></span>
                        </div>
                        ${r.mismatch_note ? `<div class="note">📝 ${r.mismatch_note}</div>` : ''}
                    </div>
                `;
            });
            $('tab-flagged').innerHTML = html;
        } else {
            $('tab-flagged').innerHTML = '<div class="empty-state"><div class="icon">✅</div><p style="color:#69f0ae;">No flagged receipts — all totals match!</p></div>';
        }
    } catch (e) {
        $('tab-flagged').innerHTML = '<div class="empty-state"><p>No data yet</p></div>';
    }
}

function renderAnalyticsTab() {
    if (sessionHistory.length === 0) {
        $('tab-analytics').innerHTML = '<div class="empty-state"><p>No session data yet</p></div>';
        return;
    }

    // Bar charts
    const maxVal = Math.max(...sessionHistory.map(h => Math.max(h.total, h.calculated_total)));
    const maxGap = Math.max(...sessionHistory.map(h => h.mismatch_gap), 1);

    let chartBars = sessionHistory.map((h, i) => {
        const tH = (h.total / maxVal * 120).toFixed(0);
        const cH = (h.calculated_total / maxVal * 120).toFixed(0);
        const label = h.shop_name.length > 8 ? h.shop_name.slice(0, 8) + '…' : h.shop_name;
        return `<div class="bar-group"><div style="display:flex; gap:2px; align-items:flex-end; height:130px;">
            <div class="bar bar-total" style="height:${tH}px;" title="Total: ₹${h.total}"></div>
            <div class="bar bar-calc" style="height:${cH}px;" title="Calc: ₹${h.calculated_total}"></div>
        </div><div class="bar-label">${label}</div></div>`;
    }).join('');

    let gapBars = sessionHistory.map((h, i) => {
        const gH = (h.mismatch_gap / maxGap * 120).toFixed(0);
        const label = h.shop_name.length > 8 ? h.shop_name.slice(0, 8) + '…' : h.shop_name;
        return `<div class="bar-group"><div class="bar bar-gap" style="height:${gH}px;" title="Gap: ₹${h.mismatch_gap}"></div><div class="bar-label">${label}</div></div>`;
    }).join('');

    // History table
    let tableRows = sessionHistory.map((h, i) => `
        <tr>
            <td>${i + 1}</td>
            <td>${h.shop_name}</td>
            <td>${h.date}</td>
            <td>${h.items.length}</td>
            <td>₹${h.total.toFixed(2)}</td>
            <td>₹${h.calculated_total.toFixed(2)}</td>
            <td>₹${h.mismatch_gap.toFixed(2)}</td>
            <td>${h.total_mismatch ? '🚩' : '✅'}</td>
        </tr>
    `).join('');

    $('tab-analytics').innerHTML = `
        <div class="chart-container">
            <div class="chart-box">
                <h4>📊 Receipt Totals vs Calculated</h4>
                <div class="bar-chart">${chartBars}</div>
                <div style="display:flex; gap:1rem; justify-content:center; margin-top:0.5rem; font-size:0.75rem;">
                    <span><span style="display:inline-block; width:10px; height:10px; background:#667eea; border-radius:2px;"></span> Total</span>
                    <span><span style="display:inline-block; width:10px; height:10px; background:#69f0ae; border-radius:2px;"></span> Calculated</span>
                </div>
            </div>
            <div class="chart-box">
                <h4>🚩 Mismatch Gaps</h4>
                <div class="bar-chart">${gapBars}</div>
                <div style="display:flex; gap:1rem; justify-content:center; margin-top:0.5rem; font-size:0.75rem;">
                    <span><span style="display:inline-block; width:10px; height:10px; background:#ff5252; border-radius:2px;"></span> Gap</span>
                </div>
            </div>
        </div>
        <h4 style="font-size:0.8rem; color:#8888bb; margin-bottom:0.5rem;">Session History</h4>
        <table class="history-table">
            <thead><tr><th>#</th><th>Shop</th><th>Date</th><th>Items</th><th>Total</th><th>Calc</th><th>Gap</th><th>Status</th></tr></thead>
            <tbody>${tableRows}</tbody>
        </table>
    `;
}

// ═══════════════════════════════════════════════════════════════════════════
//  TAB SWITCHING
// ═══════════════════════════════════════════════════════════════════════════

function switchTab(name) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
    document.querySelector(`.tab[onclick="switchTab('${name}')"]`).classList.add('active');
    $(`tab-${name}`).classList.add('active');
}

// ═══════════════════════════════════════════════════════════════════════════
//  SESSION
// ═══════════════════════════════════════════════════════════════════════════

function updateStats() {
    const total = sessionHistory.length;
    const mismatches = sessionHistory.filter(h => h.total_mismatch).length;
    const acc = total > 0 ? ((1 - mismatches / total) * 100).toFixed(1) + '%' : '—';
    $('stat-count').textContent = total;
    $('stat-mismatch').textContent = mismatches;
    $('stat-accuracy').textContent = acc;
}

function clearSession() {
    sessionHistory = [];
    currentResult = null;
    updateStats();
    $('results').style.display = 'none';
    $('empty-state').style.display = 'block';
    showToast('Session cleared', 'info');
}

// ═══════════════════════════════════════════════════════════════════════════
//  LOADING
// ═══════════════════════════════════════════════════════════════════════════

function showLoading(show) {
    $('loading').classList.toggle('active', show);
    $('results').style.display = show ? 'none' : ($('results').style.display === 'none' ? 'none' : 'block');
}

// ═══════════════════════════════════════════════════════════════════════════
//  INIT
// ═══════════════════════════════════════════════════════════════════════════

loadSamples();
</script>
</body>
</html>"""


# ═══════════════════════════════════════════════════════════════════════════
#  HTTP REQUEST HANDLER
# ═══════════════════════════════════════════════════════════════════════════

class RaseedHandler(BaseHTTPRequestHandler):

    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def _send_html(self, html, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def _send_error(self, msg, status=400):
        self._send_json({"error": msg}, status)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return b""
        return self.rfile.read(length)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == "/":
            self._send_html(HTML)

        elif path == "/api/samples":
            self._handle_samples()

        elif path == "/api/process":
            self._handle_process(params)

        elif path == "/api/image":
            self._handle_image(params)

        elif path == "/api/csv":
            self._handle_csv()

        elif path == "/api/flagged":
            self._handle_flagged()

        else:
            self._send_error("Not found", 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/upload":
            self._handle_upload()
        else:
            self._send_error("Not found", 404)

    # ── Handlers ─────────────────────────────────────────────────────

    def _handle_samples(self):
        samples = []
        for f in sorted(SAMPLE_DIR.iterdir()):
            if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                is_mismatch = "mismatch" in f.name or "no_items" in f.name
                samples.append({
                    "name": f.name,
                    "path": str(f),
                    "mismatch": is_mismatch,
                })
        self._send_json({"samples": samples})

    def _handle_process(self, params):
        path = params.get("path", [None])[0]
        name = params.get("name", ["receipt"])[0]
        if not path or not os.path.exists(path):
            self._send_error("File not found")
            return
        try:
            result = process_receipt(path, name)
            self._send_json(result)
        except Exception as e:
            self._send_error(str(e), 500)

    def _handle_image(self, params):
        name = params.get("name", [""])[0]
        if not name:
            self._send_error("Missing name", 400)
            return
        # Check sample dir first, then uploaded temp
        path = SAMPLE_DIR / name
        if path.exists():
            self.send_response(200)
            self.send_header("Content-Type", "image/" + path.suffix.lstrip(".").replace("jpg", "jpeg"))
            self.end_headers()
            with open(path, "rb") as f:
                self.wfile.write(f.read())
            return
        self._send_error("Image not found", 404)

    def _handle_csv(self):
        if os.path.exists(CSV_PATH):
            with open(CSV_PATH, "r") as f:
                self._send_json({"csv": f.read()})
        else:
            self._send_json({"csv": "fingerprint,shop_name,date,item_count,items_json,receipt_total,calculated_total,mismatch_gap,mismatch,mismatch_note,source_file\n"})

    def _handle_flagged(self):
        if not os.path.exists(CSV_PATH):
            self._send_json({"flagged": []})
            return
        import csv as csv_mod
        with open(CSV_PATH, "r") as f:
            reader = csv_mod.DictReader(f)
            flagged = [r for r in reader if r.get("mismatch") == "True"]
        self._send_json({"flagged": flagged})

    def _handle_upload(self):
        body = self._read_body()
        # Parse multipart form data
        import cgi
        import io
        content_type = self.headers.get("Content-Type", "")
        env = {"REQUEST_METHOD": "POST", "CONTENT_TYPE": content_type}
        fs = cgi.FieldStorage(fp=io.BytesIO(body), environ=env, keep_blank_values=True)
        file_item = fs.getfirst("image")
        if not file_item or not hasattr(file_item, "filename") or not file_item.filename:
            self._send_error("No image uploaded")
            return

        # Save to temp file
        suffix = Path(file_item.filename).suffix or ".png"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(file_item.file.read())
            tmp_path = tmp.name

        try:
            result = process_receipt(tmp_path, file_item.filename)
            self._send_json(result)
        except Exception as e:
            self._send_error(str(e), 500)
        finally:
            os.unlink(tmp_path)


# ═══════════════════════════════════════════════════════════════════════════
#  CORE PROCESSING
# ═══════════════════════════════════════════════════════════════════════════

@lru_cache(maxsize=32)
def _cached_process(path: str) -> dict:
    """Process a receipt and return serializable dict. Cached for performance."""
    image_input = load_image(path)
    raw_text = extract_text(image_input.path)
    receipt = parse_receipt(raw_text)
    schema = receipt_to_schema(receipt)
    warnings = validate_receipt(receipt)
    return {
        "schema": schema,
        "receipt": receipt,
        "warnings": warnings,
    }


def process_receipt(path: str, source_name: str) -> dict:
    """Full pipeline: load → OCR → parse → validate → save."""
    result = _cached_process(path)
    schema = result["schema"]
    receipt = result["receipt"]
    warnings = result["warnings"]

    # Save outputs
    save_receipt_json(schema, output_dir=JSON_DIR)
    append_to_csv(receipt, schema, csv_path=CSV_PATH, source_file=source_name)

    # Build response
    data = json.loads(schema.model_dump_json())
    data["warnings"] = warnings
    return data


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════

def main():
    server = HTTPServer((HOST, PORT), RaseedHandler)
    print(f"╔══════════════════════════════════════════════════════════════╗")
    print(f"║  🧾  Raseed — Bill & Receipt Analyzer                      ║")
    print(f"║                                                             ║")
    print(f"║  🌐  http://localhost:{PORT}                                  ║")
    print(f"║                                                             ║")
    print(f"║  Press Ctrl+C to stop                                      ║")
    print(f"╚══════════════════════════════════════════════════════════════╝")

    # Open browser
    webbrowser.open(f"http://localhost:{PORT}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()


if __name__ == "__main__":
    main()
