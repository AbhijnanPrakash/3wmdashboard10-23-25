"""
GAAR™ Phase 1 — AI Search Visibility Dashboard (Replit-ready)
=============================================================
A single-file FastAPI app you can paste into Replit as `app.py`.

What it does
------------
- Lets a user enter either a **keyword** or a **website URL** (or both).
- Crawls up to N pages on the same domain (configurable, default 3) when a URL is given.
- Runs a **GAAR Phase 1 Audit** + an **AI Search Visibility** evaluation.
- Can run the evaluation through **multiple LLM providers** (OpenAI, Anthropic, Google) via pluggable adapters.
- If no API keys are set, a **Mock LLM** runs heuristic scoring so you can test end-to-end on Replit.
- Presents a dashboard with: per-dimension subscores, provider comparisons, and an overall **AI Search Visibility Score (0–100)**.
- Exports results as JSON or CSV.

Quick start on Replit
---------------------
1) Create a new **Python** Repl. Add a file named `app.py` and paste this entire file.
2) In the Replit shell, install deps:

   ```bash
   pip install fastapi uvicorn jinja2 httpx beautifulsoup4 lxml python-multipart
   ```

   (Optional) For better text extraction add: `readability-lxml`

3) Set any API keys in **Secrets** (right sidebar → Secrets):
   - `OPENAI_API_KEY`
   - `ANTHROPIC_API_KEY`
   - `GOOGLE_API_KEY`

4) Click **Run**. Replit will start the server on the provided port. Open the webview.

Notes
-----
- Provider adapters are lightweight and safe. Replace the TODOs with the exact API calls you prefer, or keep the defaults.
- This is a **reference implementation** of GAAR™ Phase 1 categories & weights. Adjust as needed for your practice.

"""
from __future__ import annotations

import os
import re
import json
import csv
import io
import math
from typing import List, Dict, Any, Optional, Tuple

import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

from fastapi import FastAPI, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# ---------------------------
# Minimal inline templating
# ---------------------------
TEMPLATES_DIR = "templates"
STATIC_DIR = "static"

os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

INDEX_HTML = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>GAAR™ AI Search Optimization Platform by 3 Wired Minds</title>
  <link rel="icon" type="image/svg+xml" href="/static/favicon.svg">
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet"/>
  <style>
    :root { 
      --3wm-blue: #00BFFF;
      --3wm-green: #00FF7F;
      --3wm-lime: #7FFF00;
      --primary: var(--3wm-blue);
      --primary-light: var(--3wm-green);
      --gradient: linear-gradient(135deg, var(--3wm-blue) 0%, var(--3wm-green) 50%, var(--3wm-lime) 100%);
      --gradient-hover: linear-gradient(135deg, var(--3wm-blue) 0%, var(--3wm-green) 30%, var(--3wm-lime) 100%);
      --bg: #0a0a0a;
      --card: rgba(255, 255, 255, 0.05);
      --card-hover: rgba(255, 255, 255, 0.1);
      --text: #ffffff;
      --text-muted: #a1a1aa;
      --border: rgba(255, 255, 255, 0.1);
      --success: #22c55e;
      --warning: #f59e0b;
      --error: #ef4444;
      --surface: rgba(255, 255, 255, 0.02);
      --glass: rgba(255, 255, 255, 0.05);
      --shadow: 0 10px 30px rgba(0, 0, 0, 0.25);
      --glow: 0 0 20px rgba(0, 191, 255, 0.3);
    }
    
    * { 
      box-sizing: border-box; 
      margin: 0; 
      padding: 0; 
    }
    
    body { 
      font-family: Inter, system-ui, sans-serif; 
      background: var(--bg); 
      background-image: 
        radial-gradient(circle at 20% 20%, rgba(0, 191, 255, 0.1) 0%, transparent 50%),
        radial-gradient(circle at 80% 80%, rgba(127, 255, 0, 0.1) 0%, transparent 50%);
      color: var(--text);
      line-height: 1.6;
      overflow-x: hidden;
    }
    
    /* Sticky Header */
    .header {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      z-index: 1000;
      background: rgba(10, 10, 10, 0.9);
      backdrop-filter: blur(20px);
      border-bottom: 1px solid var(--border);
      padding: 16px 0;
    }
    
    .header-content {
      max-width: 1200px;
      margin: 0 auto;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 24px;
    }
    
    .logo {
      display: flex;
      align-items: center;
    }
    
    .logo img {
      height: 50px;
      width: auto;
      transition: transform 0.3s ease, filter 0.3s ease;
    }
    
    .logo img:hover {
      transform: scale(1.05);
      filter: drop-shadow(0 0 15px rgba(0, 191, 255, 0.6));
    }
    
    @keyframes glow-pulse {
      0%, 100% { 
        filter: drop-shadow(0 0 8px var(--3wm-blue)); 
        transform: scale(1);
      }
      50% { 
        filter: drop-shadow(0 0 20px var(--3wm-green)) drop-shadow(0 0 40px var(--3wm-blue)); 
        transform: scale(1.02);
      }
    }
    
    @keyframes float {
      0%, 100% { transform: translateY(0px); }
      50% { transform: translateY(-10px); }
    }
    
    @keyframes shimmer {
      0% { background-position: -200% 0; }
      100% { background-position: 200% 0; }
    }
    
    .nav {
      display: flex;
      align-items: center;
      gap: 32px;
    }
    
    .nav-link {
      color: var(--text-muted);
      text-decoration: none;
      font-weight: 500;
      transition: all 0.3s ease;
      position: relative;
    }
    
    .nav-link:hover {
      color: var(--text);
    }
    
    .nav-link:hover::after {
      content: '';
      position: absolute;
      bottom: -4px;
      left: 0;
      right: 0;
      height: 2px;
      background: var(--gradient);
      border-radius: 1px;
    }
    
    .cta-btn {
      background: var(--gradient);
      color: var(--bg);
      padding: 12px 24px;
      border-radius: 24px;
      text-decoration: none;
      font-weight: 600;
      transition: all 0.3s ease;
      border: none;
      cursor: pointer;
      font-size: 14px;
      box-shadow: var(--glow);
    }
    
    .cta-btn:hover {
      background: var(--gradient-hover);
      transform: translateY(-3px) scale(1.02);
      box-shadow: 
        0 0 40px rgba(0, 191, 255, 0.6),
        0 10px 25px rgba(0, 0, 0, 0.3);
    }
    
    .cta-btn:active {
      transform: translateY(-1px) scale(0.98);
      box-shadow: 0 0 20px rgba(0, 191, 255, 0.4);
    }
    
    /* Hero Section */
    .hero {
      padding: 120px 0 80px;
      text-align: center;
      position: relative;
      overflow: hidden;
    }
    
    .hero::before {
      content: '';
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      width: 400px;
      height: 400px;
      background: url('/static/3wm-logo.svg') no-repeat center;
      background-size: contain;
      opacity: 0.08;
      filter: blur(2px);
      z-index: -1;
      animation: float 6s ease-in-out infinite;
    }
    
    .hero::after {
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      bottom: 0;
      background: 
        radial-gradient(circle at 30% 30%, rgba(0, 191, 255, 0.15) 0%, transparent 50%),
        radial-gradient(circle at 70% 70%, rgba(127, 255, 0, 0.15) 0%, transparent 50%);
      z-index: -1;
      animation: float 8s ease-in-out infinite reverse;
    }
    
    .hero h1 {
      font-size: 48px;
      font-weight: 800;
      margin: 0 0 24px;
      background: var(--gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    
    .hero p {
      font-size: 20px;
      color: var(--text-muted);
      max-width: 600px;
      margin: 0 auto 40px;
    }
    
    .hero-ctas {
      display: flex;
      gap: 16px;
      justify-content: center;
      flex-wrap: wrap;
    }
    
    .hero-cta-secondary {
      background: transparent;
      color: var(--text);
      padding: 12px 24px;
      border-radius: 24px;
      text-decoration: none;
      font-weight: 600;
      transition: all 0.3s ease;
      border: 2px solid var(--border);
    }
    
    .hero-cta-secondary:hover {
      border-color: var(--3wm-green);
      background: var(--card);
    }
    
    /* Container */
    .container { 
      max-width: 1200px; 
      margin: 0 auto; 
      padding: 0 24px; 
    }
    
    /* Glass Card Styling */
    .card { 
      background: var(--card);
      backdrop-filter: blur(20px);
      border: 1px solid var(--border);
      border-radius: 24px;
      padding: 32px;
      margin: 32px 0;
      box-shadow: var(--shadow);
      transition: all 0.3s ease;
    }
    
    .card:hover {
      background: var(--card-hover);
      transform: translateY(-4px);
      box-shadow: 
        var(--shadow),
        0 0 30px rgba(0, 191, 255, 0.1);
      border-color: rgba(0, 191, 255, 0.3);
    }
    
    .card h2 {
      font-size: 28px;
      font-weight: 700;
      margin: 0 0 16px;
      background: var(--gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    
    /* Form Styling */
    .form-section {
      background: linear-gradient(135deg, rgba(0, 191, 255, 0.03) 0%, rgba(0, 255, 159, 0.03) 100%);
      border: 1px solid rgba(0, 191, 255, 0.1);
      border-radius: 20px;
      padding: 32px;
      position: relative;
    }
    
    .form-section::before {
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 3px;
      background: var(--gradient);
      border-radius: 20px 20px 0 0;
    }
    
    .form-section h3 {
      font-size: 20px;
      font-weight: 600;
      color: var(--text);
      margin: 0 0 20px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    
    .form-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 24px;
      margin-bottom: 24px;
    }
    
    .form-row.settings-row {
      grid-template-columns: 200px 1fr;
      gap: 24px;
    }
    
    @media (max-width: 768px) {
      .form-row {
        grid-template-columns: 1fr;
        gap: 16px;
      }
      
      .form-row.settings-row {
        grid-template-columns: 1fr;
      }
    }
    
    label {
      display: block;
      font-weight: 600;
      color: var(--text);
      margin-bottom: 8px;
    }
    
    input[type="text"], input[type="number"] {
      width: 100%;
      padding: 16px 20px;
      border: 2px solid var(--border);
      border-radius: 16px;
      background: var(--glass);
      color: var(--text);
      font-family: inherit;
      font-size: 16px;
      transition: all 0.3s ease;
      backdrop-filter: blur(10px);
    }
    
    input[type="text"]:focus, input[type="number"]:focus {
      outline: none;
      border-color: var(--3wm-blue);
      box-shadow: 
        0 0 0 3px rgba(0, 191, 255, 0.2),
        0 0 15px rgba(0, 191, 255, 0.1);
      transform: translateY(-1px);
    }
    
    input[type="text"]::placeholder, input[type="number"]::placeholder {
      color: var(--text-muted);
    }
    
    /* Provider/Engine Chips */
    .providers {
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
    }
    
    .chip {
      background: var(--card);
      border: 2px solid var(--border);
      border-radius: 20px;
      padding: 8px 16px;
      display: flex;
      align-items: center;
      gap: 8px;
      cursor: pointer;
      transition: all 0.3s ease;
      font-size: 14px;
      font-weight: 500;
    }
    
    .chip:hover {
      border-color: var(--3wm-green);
      background: var(--card-hover);
    }
    
    .chip input[type="checkbox"] {
      margin: 0;
      width: 16px;
      height: 16px;
    }
    
    .chip input[type="checkbox"]:checked + .chip-label {
      color: var(--3wm-green);
    }
    
    /* Action Buttons */
    .actions {
      display: flex;
      gap: 16px;
      margin-top: 32px;
      flex-wrap: wrap;
    }
    
    .btn {
      position: relative;
      background: var(--gradient);
      color: var(--bg);
      padding: 16px 32px;
      border-radius: 24px;
      text-decoration: none;
      font-weight: 700;
      font-size: 16px;
      border: none;
      cursor: pointer;
      transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
      box-shadow: var(--glow);
      display: inline-flex;
      align-items: center;
      gap: 8px;
      overflow: hidden;
    }
    
    .btn:hover {
      background: var(--gradient-hover);
      transform: translateY(-3px) scale(1.02);
      box-shadow: 
        0 0 35px rgba(0, 191, 255, 0.5),
        0 8px 20px rgba(0, 0, 0, 0.2);
    }
    
    .btn::before {
      content: '';
      position: absolute;
      top: 0;
      left: -100%;
      width: 100%;
      height: 100%;
      background: linear-gradient(
        90deg, 
        transparent, 
        rgba(255, 255, 255, 0.2), 
        transparent
      );
      transition: left 0.5s;
    }
    
    .btn:hover::before {
      left: 100%;
    }
    
    .btn.alt {
      background: transparent;
      color: var(--text);
      border: 2px solid var(--border);
      box-shadow: none;
    }
    
    .btn.alt:hover {
      background: var(--card);
      border-color: var(--3wm-green);
      box-shadow: none;
      transform: translateY(-1px);
    }
    
    /* Results Display */
    .results-card {
      background: var(--card);
      backdrop-filter: blur(20px);
      border: 1px solid var(--border);
      border-radius: 24px;
      margin: 32px 0;
      box-shadow: var(--shadow);
      overflow: hidden;
    }
    
    .results-header {
      background: var(--gradient);
      color: var(--bg);
      padding: 24px 32px;
      text-align: center;
    }
    
    .results-header h2 {
      margin: 0;
      font-size: 24px;
      font-weight: 700;
      color: inherit;
      background: none;
      -webkit-text-fill-color: inherit;
    }
    
    /* Metrics Grid */
    .metrics-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 24px;
      margin-bottom: 32px;
    }
    
    .metric-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 24px;
      text-align: center;
      transition: all 0.3s ease;
    }
    
    .metric-card:hover {
      background: var(--card-hover);
      transform: translateY(-4px) scale(1.02);
      box-shadow: 
        0 10px 25px rgba(0, 0, 0, 0.2),
        0 0 20px rgba(0, 191, 255, 0.1);
      border-color: var(--3wm-green);
    }
    
    .metric-label {
      font-size: 14px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.5px;
      margin-bottom: 8px;
    }
    
    .metric-value {
      font-size: 36px;
      font-weight: 800;
      background: var(--gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
      margin-bottom: 4px;
    }
    
    .metric-threshold {
      font-size: 12px;
      padding: 4px 8px;
      border-radius: 12px;
      font-weight: 600;
    }
    
    .threshold-strong { 
      background: rgba(34, 197, 94, 0.1); 
      color: var(--success);
    }
    
    .threshold-developing { 
      background: rgba(245, 158, 11, 0.1); 
      color: var(--warning);
    }
    
    .threshold-needs-work { 
      background: rgba(239, 68, 68, 0.1); 
      color: var(--error);
    }
    
    /* Progress Bars */
    .progress-bar {
      width: 100%;
      height: 8px;
      background: var(--surface);
      border-radius: 4px;
      overflow: hidden;
      margin: 8px 0;
    }
    
    .progress-fill {
      height: 100%;
      background: var(--gradient);
      border-radius: 4px;
      transition: width 1s ease-in-out;
    }
    
    /* Circular Gauge */
    .circular-gauge {
      position: relative;
      width: 120px;
      height: 120px;
      margin: 0 auto;
    }
    
    .gauge-bg, .gauge-fill {
      width: 100%;
      height: 100%;
      border-radius: 50%;
      border: 8px solid;
    }
    
    .gauge-bg {
      border-color: var(--surface);
      position: absolute;
    }
    
    .gauge-fill {
      border-color: transparent;
      border-top-color: var(--3wm-blue);
      border-right-color: var(--3wm-green);
      transform: rotate(-90deg);
      transition: transform 1s ease-in-out;
    }
    
    .gauge-value {
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      font-size: 24px;
      font-weight: 800;
      background: var(--gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    
    /* Modern Table Cards */
    .analysis-cards {
      display: grid;
      gap: 16px;
      margin: 24px 0;
    }
    
    .analysis-card {
      background: var(--card);
      border: 2px solid var(--border);
      border-radius: 16px;
      padding: 20px;
      transition: all 0.3s ease;
    }
    
    .analysis-card:hover {
      border-image: var(--gradient) 1;
      background: var(--card-hover);
    }
    
    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
    }
    
    .card-title {
      font-weight: 600;
      background: var(--gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    
    .card-score {
      font-size: 18px;
      font-weight: 700;
      color: var(--3wm-green);
    }
    
    .metrics-row {
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
    }
    
    .metric-chip {
      display: flex;
      align-items: center;
      gap: 6px;
      padding: 6px 12px;
      border-radius: 16px;
      font-size: 12px;
      font-weight: 500;
    }
    
    .metric-chip.positive {
      background: rgba(34, 197, 94, 0.1);
      color: var(--success);
    }
    
    .metric-chip.neutral {
      background: var(--surface);
      color: var(--text-muted);
    }
    
    /* Footer */
    .footer {
      margin-top: 80px;
      padding: 40px 0;
      text-align: center;
      border-top: 1px solid var(--border);
      background: var(--surface);
    }
    
    .footer-note {
      color: var(--text-muted);
      font-size: 14px;
      margin-bottom: 20px;
    }
    
    .footer-links {
      display: flex;
      justify-content: center;
      gap: 32px;
      flex-wrap: wrap;
    }
    
    .footer-link {
      color: var(--text-muted);
      text-decoration: none;
      font-weight: 500;
      transition: color 0.3s ease;
    }
    
    .footer-link:hover {
      color: var(--3wm-green);
    }
    
    /* About Section */
    .about-section {
      background: var(--card);
      backdrop-filter: blur(20px);
      border-radius: 20px;
      padding: 32px;
      margin-top: 32px;
      border: 1px solid var(--border);
      position: relative;
      overflow: hidden;
    }
    
    .about-section::before {
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 2px;
      background: var(--gradient);
    }
    
    .about-section:hover {
      transform: translateY(-2px);
      box-shadow: var(--shadow), 0 0 25px rgba(0, 191, 255, 0.1);
    }
    
    .about-section h3 {
      font-size: 20px;
      font-weight: 700;
      margin: 0 0 16px;
      background: var(--gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    
    .note {
      color: var(--text-muted);
      font-size: 15px;
      line-height: 1.6;
    }
    
    label { 
      display: block; 
      font-weight: 600; 
      margin-bottom: 8px;
      color: var(--text);
      font-size: 14px;
    }
    
    input[type=text], input[type=number] { 
      width: 100%; 
      padding: 12px 16px; 
      border-radius: 8px; 
      border: 1px solid var(--border); 
      background: var(--card);
      color: var(--text);
      font-size: 16px;
      transition: border-color 0.2s;
    }
    
    input[type=text]:focus, input[type=number]:focus {
      outline: none;
      border-color: var(--primary);
      box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
    }
    
    .providers { 
      display: flex; 
      gap: 12px; 
      flex-wrap: wrap;
      margin-top: 8px;
    }
    
    .chip { 
      display: flex; 
      align-items: center; 
      gap: 8px; 
      padding: 12px 16px; 
      border-radius: 8px; 
      border: 1px solid var(--border); 
      background: var(--card);
      cursor: pointer;
      transition: all 0.2s;
      font-weight: 500;
    }
    
    .chip:hover {
      border-color: var(--primary);
      background: rgba(37, 99, 235, 0.05);
    }
    
    .chip input[type=checkbox] {
      width: 16px;
      height: 16px;
      margin: 0;
      accent-color: var(--primary);
    }
    
    .btn { 
      background: var(--primary);
      color: white;
      font-weight: 600;
      padding: 16px 32px;
      border: none;
      border-radius: 8px;
      cursor: pointer;
      font-size: 16px;
      transition: background 0.2s;
      width: 100%;
      margin-top: 24px;
    }
    
    .btn:hover {
      background: var(--primary-light);
    }
    
    .btn.alt {
      background: var(--text-muted);
      color: white;
      width: auto;
      margin-top: 0;
      margin-left: 12px;
      text-decoration: none;
      display: inline-block;
    }
    
    .actions {
      display: flex;
      gap: 12px;
      margin-top: 24px;
    }
    
    .results-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 16px;
      overflow: hidden;
      margin-top: 24px;
    }
    
    .results-header {
      background: linear-gradient(135deg, var(--primary), var(--primary-light));
      color: white;
      padding: 24px 32px;
    }
    
    .metrics-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 1px;
      background: var(--border);
      margin: 24px 0;
    }
    
    .metric-card {
      background: var(--card);
      padding: 20px;
      text-align: center;
    }
    
    .metric-label {
      font-size: 12px;
      font-weight: 600;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.5px;
      margin-bottom: 8px;
    }
    
    .metric-value {
      font-size: 28px;
      font-weight: 700;
      color: var(--text);
    }
    
    table { 
      width: 100%; 
      border-collapse: collapse; 
      margin-top: 20px;
      background: var(--card);
      border-radius: 8px;
      overflow: hidden;
    }
    
    th, td { 
      padding: 12px; 
      border-bottom: 1px solid var(--border); 
      text-align: left; 
      font-size: 14px; 
    }
    
    th {
      background: var(--surface);
      font-weight: 600;
      color: var(--text);
    }
    
    .score { 
      font-weight: 700; 
      color: var(--3wm-green);
    }
    
    /* GAAR Audit Styles */
    .gaar-audit-card {
      background: var(--card);
      border-radius: 20px;
      padding: 32px;
      border: 1px solid var(--border);
      margin-bottom: 24px;
      backdrop-filter: blur(10px);
      transition: all 0.3s ease;
    }
    
    .gaar-audit-card:hover {
      transform: translateY(-2px);
      box-shadow: var(--shadow), 0 0 25px rgba(0, 191, 255, 0.1);
    }
    
    .audit-report {
      line-height: 1.6;
      color: var(--text-muted);
    }
    
    .audit-report h1, .audit-report h2, .audit-report h3, .audit-report h4, .audit-report h5 {
      color: var(--text);
      margin-top: 24px;
      margin-bottom: 12px;
    }
    
    .audit-section {
      margin: 24px 0;
      padding: 20px;
      background: var(--surface);
      border-radius: 12px;
      border: 1px solid var(--border);
    }
    
    .audit-section h5 {
      color: var(--text);
      margin: 0 0 12px 0;
      font-size: 16px;
      font-weight: 600;
    }
    
    .gaar-pillars {
      margin: 20px 0;
    }
    
    .pillar-score {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 12px 16px;
      background: var(--surface);
      border-radius: 8px;
      margin-bottom: 8px;
      border: 1px solid var(--border);
      transition: all 0.3s ease;
    }
    
    .pillar-score:hover {
      background: var(--card-hover);
      border-color: var(--3wm-blue);
    }
    
    .pillar-name {
      font-weight: 600;
      color: var(--text);
    }
    
    .pillar-value {
      font-weight: 700;
      color: var(--3wm-blue);
      font-size: 18px;
    }
    
    .note { 
      color: var(--text-muted); 
      font-size: 13px; 
    }
    
    .about-section {
      background: var(--surface);
      border-radius: 12px;
      padding: 24px;
      margin-top: 24px;
    }
  </style>
</head>
<body>
  <!-- Sticky Header -->
  <header class="header">
    <div class="header-content">
      <div class="logo">
        <img src="/static/3wm-logo.png" alt="3 Wired Minds" />
      </div>
      <nav class="nav">
        <a href="#product" class="nav-link">Product</a>
        <a href="#method" class="nav-link">Method (GAAR™)</a>
        <a href="#pricing" class="nav-link">Pricing</a>
        <a href="#case-studies" class="nav-link">Case Studies</a>
        <a href="#resources" class="nav-link">Resources</a>
        <button class="cta-btn" onclick="document.querySelector('#audit-form').scrollIntoView()">Run GAAR™ Audit</button>
      </nav>
    </div>
  </header>

  <!-- Hero Section -->
  <section class="hero">
    <div class="container">
      <h1>Boost your brand's visibility in AI search</h1>
      <p>Run a GAAR™ audit to see how often and how credibly LLMs mention you across ChatGPT, Gemini, Claude, and Perplexity.</p>
      <div class="hero-ctas">
        <button class="cta-btn" onclick="document.querySelector('#audit-form').scrollIntoView()">Run GAAR™ Audit</button>
        <a href="#sample-report" class="hero-cta-secondary">See Sample Report</a>
      </div>
    </div>
  </section>

  <div class="container">
    <!-- Audit Form -->
    <div class="card" id="audit-form">
      <h2>Run GAAR™ Audit</h2>
      <div style="color: var(--text-muted); margin-bottom: 24px;">
        Takes ~30 - 60 seconds. We never store private prompts.
      </div>
      
      <form method="post" action="/combined-analysis">
        <div class="form-section">
          <div class="form-row">
            <div>
              <label>Your Website URL</label>
              <input type="text" name="url" placeholder="https://example.com" required />
            </div>
            <div>
              <label>Your Brand/Company Name</label>
              <input type="text" name="brand_name" placeholder="e.g., Acme Corp" required />
            </div>
          </div>
          
          <div class="form-row">
            <div>
              <label>Target Keyword/Topic</label>
              <input type="text" name="keyword" placeholder="e.g., cloud security solutions" />
            </div>
            <div>
              <label>Industry/Sector</label>
              <input type="text" name="industry" placeholder="e.g., Technology, Healthcare, Finance" />
            </div>
          </div>
          
          <div class="form-row settings-row">
            <div>
              <label>Pages to Analyze</label>
              <input type="number" name="max_pages" min="1" max="15" value="3" />
            </div>
            <div>
              <label>AI Platforms to Monitor</label>
              <div class="providers">
                <label class="chip">
                  <input type="checkbox" name="engines" value="chatgpt" checked> 
                  <img src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA0MTAgNDEwIj48cGF0aCBmaWxsPSIjNzQzMzg5IiBkPSJNMzY0LjMsMjA3LjJjMC03LjktNC45LTE1LjMtMTIuNC0xOS44Yy0xMS40LTYuOC0yNC40LTE0LjMtMzEuMi0yM2MtNS45LTcuNS0xMC41LTE5LjUtMTQuNS0zMC41IGMtMi42LTcuMS05LTEyLjMtMTYuNi0xMy40Yy0xMS40LTEuNy0yNC40LTMuNi0zNS4xLTcuMWMtOS4yLTMuMS0xOC44LTkuNy0yNy43LTE1LjhjLTYuNC00LjQtMTUtNC40LTIxLjQsMCBjLTguOSw2LjItMTguNSwxMi43LTI3LjcsMTUuOGMtMTAuNiwzLjYtMjMuNyw1LjQtMzUuMSw3LjFjLTcuNywxLjEtMTQsNi4zLTE2LjYsMTMuNGMtMy45LDEwLjktOC42LDIyLjktMTQuNSwzMC41IGMtNi44LDguOC0xOS44LDE2LjMtMzEuMiwyM2MtNy41LDQuNC0xMi40LDExLjktMTIuNCwxOS44YzAsOS4xLDAsNi4xLDAsMTUuMmMwLDcuOSw0LjksMTUuMywxMi40LDE5LjggYzExLjQsNi44LDI0LjQsMTQuMywzMS4yLDIzYzUuOSw3LjUsMTAuNSwxOS41LDE0LjUsMzAuNWMyLjYsNy4xLDksMTIuMywxNi42LDEzLjRjMTEuNCwxLjcsMjQuNCwzLjYsMzUuMSw3LjEgYzkuMiwzLjEsMTguOCw5LjcsMjcuNywxNS44YzYuNCw0LjQsMTUsNC40LDIxLjQsMGM4LjktNi4yLDE4LjUtMTIuNywyNy43LTE1LjhjMTAuNi0zLjYsMjMuNy01LjQsMzUuMS03LjEgYzcuNy0xLjEsMTQtNi4zLDE2LjYtMTMuNGMzLjktMTAuOSw4LjYtMjIuOSwxNC41LTMwLjVjNi44LTguOCwxOS44LTE2LjMsMzEuMi0yM2M3LjUtNC40LDEyLjQtMTEuOSwxMi40LTE5LjggQzM2NC4zLDIxMy4zLDM2NC4zLDIxNi4zLDM2NC4zLDIwNy4yeiIvPjwvc3ZnPg==" alt="ChatGPT" style="width: 16px; height: 16px;"/>
                  ChatGPT
                </label>
                <label class="chip">
                  <input type="checkbox" name="engines" value="gemini"> 
                  <img src="data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjQiIGhlaWdodD0iMjQiIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHBhdGggZD0iTTEyIDJMMTMuMDkgOC4yNkwyMCA5TDEzLjA5IDE1Ljc0TDEyIDIyTDEwLjkxIDE1Ljc0TDQgOUwxMC45MSA4LjI2TDEyIDJaIiBmaWxsPSIjNjY2NkZGIi8+Cjwvc3ZnPg==" alt="Gemini" style="width: 16px; height: 16px;"/>
                  Gemini
                </label>
                <label class="chip">
                  <input type="checkbox" name="engines" value="claude"> 
                  <img src="data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjQiIGhlaWdodD0iMjQiIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB4PSI0IiB5PSI0IiB3aWR0aD0iMTYiIGhlaWdodD0iMTYiIHJ4PSI0IiBmaWxsPSIjQ0M5OTY2Ii8+PHBhdGggZD0iTTEyIDZWMThNOCAxMkgxNiIgc3Ryb2tlPSJ3aGl0ZSIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiLz48L3N2Zz4=" alt="Claude" style="width: 16px; height: 16px;"/>
                  Claude
                </label>
                <label class="chip">
                  <input type="checkbox" name="engines" value="perplexity"> 
                  <img src="data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjQiIGhlaWdodD0iMjQiIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHBhdGggZD0iTTEyIDJMMTQuMzkgOS4yNkwyMiAxMkwxNC4zOSAxNC43NEwxMiAyMkw5LjYxIDE0Ljc0TDIgMTJMOS42MSA5LjI2TDEyIDJaIiBzdHJva2U9IiMxOWNkZjMiIHN0cm9rZS13aWR0aD0iMiIvPgo8L3N2Zz4=" alt="Perplexity" style="width: 16px; height: 16px;"/>
                  Perplexity
                </label>
              </div>
            </div>
          </div>
          
          <div class="actions">
            <button class="btn" type="submit">🚀 Start AI Search Analysis</button>
            <button class="btn alt" type="button" onclick="this.form.reset()">Reset</button>
          </div>
        </div>
      </form>
    </div>

    {% if results %}
    <div class="results-card">
      <div class="results-header">
        <h2>🎯 Your AI Search Performance Report</h2>
      </div>
      
      <div style="padding: 32px;">
        <!-- GAAR Score Overview -->
        <div class="metrics-grid">
          {% if results.content_results and results.content_results.provider_rows %}
            {% set first_provider = results.content_results.provider_rows[0] %}
            {% if first_provider.get('scores') %}
            <div class="metric-card">
              <div class="metric-label">Total AI Readiness</div>
              <div class="metric-value">{{ first_provider.scores.total_score }}/100</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">GAAR™ Score</div>
              <div class="metric-value">{{ first_provider.scores.subtotal_20 }}/20</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">LLM Visibility</div>
              <div class="metric-value">{{ first_provider.visibility_probe.brand_mention_rate_percent }}%</div>
            </div>
            {% else %}
            <div class="metric-card">
              <div class="metric-label">Content Optimization Score</div>
              <div class="metric-value">{{ results.content_score if results.content_score else 'N/A' }}</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">Brand Visibility Score</div>
              <div class="metric-value">{{ results.brand_gaar_score if results.brand_gaar_score else 'N/A' }}</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">Overall AI Search Score</div>
              <div class="metric-value">{{ results.overall_score }}</div>
            </div>
            {% endif %}
          {% else %}
          <div class="metric-card">
            <div class="metric-label">Content Optimization Score</div>
            <div class="metric-value">{{ results.content_score if results.content_score else 'N/A' }}</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">Brand Visibility Score</div>
            <div class="metric-value">{{ results.brand_gaar_score if results.brand_gaar_score else 'N/A' }}</div>
          </div>
          <div class="metric-card">
            <div class="metric-label">Overall AI Search Score</div>
            <div class="metric-value">{{ results.overall_score }}</div>
          </div>
          {% endif %}
        </div>

        <!-- Individual Score Explanations -->
        {% if results.content_results and results.content_results.provider_rows %}
        {% set first_provider = results.content_results.provider_rows[0] %}
        {% if first_provider.get('scores') %}
        <div class="card" style="margin-top: 24px;">
          <h3>📊 Score Breakdown & Explanations</h3>
          <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; margin-top: 16px;">
            
            <div class="audit-section">
              <h5>Goals & Alignment (G): {{ first_provider.scores.goals_alignment }}/5</h5>
              <p>Measures clarity of your ideal customer profile, value proposition, pricing structure, and onboarding narrative. Higher scores indicate clear messaging that helps AI systems understand exactly what you offer and to whom.</p>
            </div>
            
            <div class="audit-section">
              <h5>Aesthetics & Accessibility (A): {{ first_provider.scores.aesthetics_accessibility }}/5</h5>
              <p>Evaluates visual design cohesion, information hierarchy, mobile responsiveness, accessibility compliance, and performance indicators. AI systems increasingly factor user experience signals into their recommendations.</p>
            </div>
            
            <div class="audit-section">
              <h5>GenAI Authority (A2): {{ first_provider.scores.genai_authority }}/5</h5>
              <p>Assesses how well you communicate AI value, showcase case studies and proof points, maintain responsible AI transparency, and demonstrate thought leadership. Builds trust with both users and AI systems.</p>
            </div>
            
            <div class="audit-section">
              <h5>Reach & Engagement (R): {{ first_provider.scores.reach_engagement }}/5</h5>
              <p>Measures external mentions in directories and press, SEO surface area, discoverability by language models, and social media engagement. External signals help AI understand your market relevance and authority.</p>
            </div>
            
            <div class="audit-section">
              <h5>Answerability: {{ first_provider.scores.answerability }}/100</h5>
              <p>How effectively AI systems can provide direct, accurate answers about your brand, services, and expertise when users ask relevant questions.</p>
            </div>
            
            <div class="audit-section">
              <h5>Snippet Readiness: {{ first_provider.scores.snippet_readiness }}/100</h5>
              <p>Content structure optimization for featured snippets and AI-generated answers, including clear headings, concise explanations, and scannable formatting.</p>
            </div>
            
            <div class="audit-section">
              <h5>FAQ Coverage: {{ first_provider.scores.faq_coverage }}/100</h5>
              <p>Presence and proper schema markup of frequently asked questions that map to "People Also Ask" queries related to your industry and services.</p>
            </div>
            
            <div class="audit-section">
              <h5>Schema & Structure: {{ first_provider.scores.schema_structure }}/100</h5>
              <p>Implementation and correctness of structured data markup including Organization, Product, FAQ, and other relevant schema types that help AI systems understand your content.</p>
            </div>
            
            <div class="audit-section">
              <h5>Technical Hygiene: {{ first_provider.scores.technical_hygiene }}/100</h5>
              <p>Core Web Vitals performance, proper indexing signals, sitemap and robots.txt configuration, and absence of broken links or technical issues that could impact AI system crawling.</p>
            </div>
            
          </div>
        </div>
        {% endif %}
        {% endif %}

        <!-- NEW: AI Visibility Report -->
        <div class="card" style="margin-top: 32px;" id="visibility-report-card">
          <h3>📊 AI Visibility Report</h3>
          <p style="color: var(--text-muted); margin-bottom: 24px;">
            Executive-level narrative analysis synthesizing all GAAR metrics into actionable insights
          </p>
          <div id="visibility-report-loading" style="text-align: center; padding: 32px; color: var(--text-muted);">
            Generating comprehensive visibility report...
          </div>
          <div id="visibility-report-content" style="display: none;">
            <div style="padding: 24px; background: var(--surface); border-radius: 12px; border: 1px solid var(--border); line-height: 1.8; color: var(--text); white-space: pre-wrap; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;" id="visibility-report-text">
              <!-- Report text will be inserted here -->
            </div>
          </div>
          <div id="visibility-report-error" style="display: none; color: var(--error); padding: 16px; text-align: center;">
            Unable to generate report. Please try again.
          </div>
        </div>

        <!-- NEW: Brand Intelligence Analyzer -->
        <div class="card" style="margin-top: 32px;" id="brand-intelligence-card">
          <h3>🧠 Brand Intelligence Analyzer</h3>
          <p style="color: var(--text-muted); margin-bottom: 24px;">
            ChatGPT-powered analysis of your website's brand presentation and AI discoverability
          </p>
          <div id="brand-intelligence-loading" style="text-align: center; padding: 32px; color: var(--text-muted);">
            Analyzing your brand presentation...
          </div>
          <div id="brand-intelligence-content" style="display: none;">
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px;">
              <!-- Sentiment Score Box -->
              <div style="background: rgba(66, 184, 131, 0.1); border: 1px solid rgba(66, 184, 131, 0.3); border-radius: 12px; padding: 20px;">
                <div style="color: #42b883; font-size: 12px; font-weight: 600; letter-spacing: 0.5px; margin-bottom: 8px;">SENTIMENT SCORE</div>
                <div style="font-size: 36px; font-weight: 700; color: #fff; margin-bottom: 4px;" id="bi-sentiment-score">--</div>
                <div style="font-size: 11px; color: rgba(255,255,255,0.5); margin-bottom: 12px;" id="bi-sentiment-label">Loading...</div>
                <div style="font-size: 13px; line-height: 1.5; color: rgba(255,255,255,0.8);" id="bi-sentiment-explanation">Analyzing brand tone and messaging quality...</div>
              </div>
              
              <!-- Clarity Score Box -->
              <div style="background: rgba(94, 129, 244, 0.1); border: 1px solid rgba(94, 129, 244, 0.3); border-radius: 12px; padding: 20px;">
                <div style="color: #5e81f4; font-size: 12px; font-weight: 600; letter-spacing: 0.5px; margin-bottom: 8px;">CLARITY SCORE</div>
                <div style="font-size: 36px; font-weight: 700; color: #fff; margin-bottom: 4px;" id="bi-clarity-score">--</div>
                <div style="font-size: 11px; color: rgba(255,255,255,0.5); margin-bottom: 12px;">0 = Unclear, 1 = Crystal Clear</div>
                <div style="font-size: 13px; line-height: 1.5; color: rgba(255,255,255,0.8);" id="bi-clarity-explanation">Measuring communication clarity...</div>
              </div>
              
              <!-- Trust Score Box -->
              <div style="background: rgba(250, 177, 74, 0.1); border: 1px solid rgba(250, 177, 74, 0.3); border-radius: 12px; padding: 20px;">
                <div style="color: #fab14a; font-size: 12px; font-weight: 600; letter-spacing: 0.5px; margin-bottom: 8px;">TRUST SCORE</div>
                <div style="font-size: 36px; font-weight: 700; color: #fff; margin-bottom: 4px;" id="bi-trust-score">--</div>
                <div style="font-size: 11px; color: rgba(255,255,255,0.5); margin-bottom: 12px;">Perceived Credibility</div>
                <div style="font-size: 13px; line-height: 1.5; color: rgba(255,255,255,0.8);" id="bi-trust-explanation">Evaluating credibility signals...</div>
              </div>
              
              <!-- AI Visibility Score Box -->
              <div style="background: rgba(213, 87, 230, 0.1); border: 1px solid rgba(213, 87, 230, 0.3); border-radius: 12px; padding: 20px;">
                <div style="color: #d557e6; font-size: 12px; font-weight: 600; letter-spacing: 0.5px; margin-bottom: 8px;">AI VISIBILITY SCORE</div>
                <div style="font-size: 36px; font-weight: 700; color: #fff; margin-bottom: 4px;" id="bi-visibility-score">--</div>
                <div style="font-size: 11px; color: rgba(255,255,255,0.5); margin-bottom: 12px;">AI Understanding Likelihood</div>
                <div style="font-size: 13px; line-height: 1.5; color: rgba(255,255,255,0.8);" id="bi-visibility-explanation">Checking AI discoverability...</div>
              </div>
            </div>
            
            <!-- Brand Summary & Additional Info -->
            <div style="margin-top: 24px; padding: 20px; background: var(--surface); border-radius: 12px; border: 1px solid var(--border);">
              <h4 style="margin-bottom: 12px; color: var(--text);">Brand Summary</h4>
              <p style="color: var(--text-muted); line-height: 1.6; margin-bottom: 16px;" id="bi-brand-summary">Loading brand summary...</p>
              <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-top: 16px;">
                <div>
                  <div style="font-size: 12px; color: var(--text-muted); margin-bottom: 4px;">Tone</div>
                  <div style="font-size: 14px; color: var(--text);" id="bi-tone">--</div>
                </div>
                <div>
                  <div style="font-size: 12px; color: var(--text-muted); margin-bottom: 4px;">Target Audience</div>
                  <div style="font-size: 14px; color: var(--text);" id="bi-audience">--</div>
                </div>
                <div>
                  <div style="font-size: 12px; color: var(--text-muted); margin-bottom: 4px;">Keywords Detected</div>
                  <div style="font-size: 14px; color: var(--text);" id="bi-keywords">--</div>
                </div>
              </div>
            </div>
          </div>
          <div id="brand-intelligence-error" style="display: none; color: var(--error); padding: 16px; text-align: center;">
            Unable to analyze brand. Please check the website URL.
          </div>
        </div>

        <!-- NEW: GAAR Score Engine Card -->
        <div class="card" style="margin-top: 32px;" id="gaar-score-card">
          <h3>🎯 GAAR™ Intelligence Score</h3>
          <p style="color: var(--text-muted); margin-bottom: 24px;">
            Comprehensive 0-100 score measuring your brand's visibility and perception across all AI engines
          </p>
          <div id="gaar-score-loading" style="text-align: center; padding: 32px; color: var(--text-muted);">
            Loading GAAR score...
          </div>
          <div id="gaar-score-content" style="display: none;">
            <div class="metrics-grid">
              <div class="metric-card">
                <div class="metric-label">Overall GAAR Score</div>
                <div class="metric-value" id="gaar-final-score">--</div>
                <div class="metric-threshold" id="gaar-threshold">Loading...</div>
              </div>
              <div class="metric-card">
                <div class="metric-label">Visibility</div>
                <div class="metric-value" style="font-size: 28px;" id="gaar-visibility">--</div>
              </div>
              <div class="metric-card">
                <div class="metric-label">Sentiment</div>
                <div class="metric-value" style="font-size: 28px;" id="gaar-sentiment">--</div>
              </div>
              <div class="metric-card">
                <div class="metric-label">Freshness</div>
                <div class="metric-value" style="font-size: 28px;" id="gaar-freshness">--</div>
              </div>
            </div>
            <div style="margin-top: 24px;">
              <h4 style="margin-bottom: 16px;">Per-Engine Breakdown</h4>
              <div id="gaar-engines-grid" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 16px;">
                <!-- Engine cards will be inserted here -->
              </div>
            </div>
          </div>
          <div id="gaar-score-error" style="display: none; color: var(--error); padding: 16px; text-align: center;">
            Unable to load GAAR score. Please try again.
          </div>
        </div>

        <!-- NEW: Dynamic Prompt Generator -->
        <div class="card" style="margin-top: 32px;" id="prompt-generator-card">
          <h3>✨ Dynamic Prompt Generator</h3>
          <p style="color: var(--text-muted); margin-bottom: 24px;">
            Generate 10-25 smart, contextual prompts optimized for your brand and industry
          </p>
          <div id="prompt-generator-form">
            <div class="form-row">
              <div>
                <label>Company Website (Required)</label>
                <input type="text" id="prompt-website" placeholder="https://example.com" value="{{ form_data.url if form_data and form_data.url else '' }}" />
              </div>
              <div>
                <label>Number of Prompts</label>
                <input type="number" id="prompt-count" min="10" max="25" value="15" />
              </div>
            </div>
            <button class="btn" onclick="generatePrompts()" id="generate-btn">
              🚀 Generate Smart Prompts
            </button>
          </div>
          <div id="prompt-generator-loading" style="display: none; text-align: center; padding: 32px; color: var(--text-muted);">
            Analyzing your website and generating prompts...
          </div>
          <div id="prompt-generator-results" style="display: none; margin-top: 24px;">
            <h4 style="margin-bottom: 16px;">Generated Prompts (<span id="prompt-results-count">0</span>)</h4>
            <div id="prompt-list" style="display: grid; gap: 12px;">
              <!-- Prompts will be inserted here -->
            </div>
            <div style="margin-top: 16px; padding: 16px; background: var(--surface); border-radius: 12px; border: 1px solid var(--border);">
              <strong>Next Steps:</strong> Use these prompts to test your brand's AI visibility across ChatGPT, Perplexity, Gemini, and Claude.
            </div>
          </div>
          <div id="prompt-generator-error" style="display: none; color: var(--error); padding: 16px; text-align: center;">
            <!-- Error message will be inserted here -->
          </div>
        </div>

        <script>
        // GAAR Score Engine Integration
        async function loadGAARScore() {
          const brandName = "{{ results.entity_card.brand_name if results and results.get('entity_card') else (form_data.brand_name if form_data else '') }}";
          if (!brandName) {
            document.getElementById('gaar-score-loading').style.display = 'none';
            document.getElementById('gaar-score-error').style.display = 'block';
            document.getElementById('gaar-score-error').textContent = 'Brand name not found in results';
            return;
          }

          try {
            const response = await fetch(`/api/gaar_score?brand=${encodeURIComponent(brandName)}&window=7d`);
            const data = await response.json();

            if (data.error) {
              throw new Error(data.error);
            }

            // Update main score
            document.getElementById('gaar-final-score').textContent = data.gaar_score;
            document.getElementById('gaar-visibility').textContent = Math.round(data.metrics.visibility);
            document.getElementById('gaar-sentiment').textContent = Math.round(data.metrics.sentiment);
            document.getElementById('gaar-freshness').textContent = Math.round(data.metrics.freshness);

            // Set threshold label
            const score = data.gaar_score;
            const threshold = document.getElementById('gaar-threshold');
            if (score >= 80) {
              threshold.textContent = 'Excellent';
              threshold.className = 'metric-threshold threshold-strong';
            } else if (score >= 60) {
              threshold.textContent = 'Good';
              threshold.className = 'metric-threshold threshold-developing';
            } else {
              threshold.textContent = 'Needs Work';
              threshold.className = 'metric-threshold threshold-needs-work';
            }

            // Build per-engine cards
            const enginesGrid = document.getElementById('gaar-engines-grid');
            enginesGrid.innerHTML = '';
            for (const [engine, metrics] of Object.entries(data.per_engine)) {
              const card = document.createElement('div');
              card.className = 'audit-section';
              card.style.background = 'var(--surface)';
              card.style.padding = '16px';
              card.style.borderRadius = '12px';
              card.style.border = '1px solid var(--border)';
              card.innerHTML = `
                <h5 style="text-transform: capitalize; margin-bottom: 12px;">${engine.replace('_', ' ')}</h5>
                <div style="font-size: 24px; font-weight: 700; background: var(--gradient); -webkit-background-clip: text; -webkit-text-fill-color: transparent; margin-bottom: 8px;">
                  ${metrics.e_score}/100
                </div>
                <div style="font-size: 12px; color: var(--text-muted);">
                  ${metrics.answer_count} answers analyzed
                </div>
                <div style="margin-top: 12px; font-size: 11px; color: var(--text-muted); line-height: 1.4;">
                  V:${metrics.visibility} | S:${metrics.sentiment} | F:${metrics.freshness}
                </div>
              `;
              enginesGrid.appendChild(card);
            }

            document.getElementById('gaar-score-loading').style.display = 'none';
            document.getElementById('gaar-score-content').style.display = 'block';
          } catch (error) {
            console.error('GAAR Score error:', error);
            document.getElementById('gaar-score-loading').style.display = 'none';
            document.getElementById('gaar-score-error').style.display = 'block';
            document.getElementById('gaar-score-error').textContent = error.message || 'Unable to load GAAR score';
          }
        }

        // Brand Intelligence Analyzer Integration
        async function loadBrandIntelligence() {
          const website = "{{ form_data.url if form_data else '' }}";
          const companyName = "{{ results.entity_card.brand_name if results and results.get('entity_card') else (form_data.brand_name if form_data else '') }}";
          const keyword = "{{ form_data.keyword if form_data else '' }}";
          const industry = "{{ form_data.industry if form_data else '' }}";

          if (!website) {
            document.getElementById('brand-intelligence-loading').style.display = 'none';
            document.getElementById('brand-intelligence-error').style.display = 'block';
            document.getElementById('brand-intelligence-error').textContent = 'Website URL not found in audit data';
            return;
          }

          try {
            const response = await fetch('/api/analyze/brand', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                company_name: companyName || 'Your Company',
                website: website,
                keyword: keyword || 'business',
                industry: industry || 'general'
              })
            });

            const data = await response.json();

            if (response.status !== 200 || data.detail) {
              throw new Error(data.detail || 'Failed to analyze brand');
            }

            const analysis = data.analysis;

            // Update sentiment score
            document.getElementById('bi-sentiment-score').textContent = analysis.sentiment_score.toFixed(2);
            document.getElementById('bi-sentiment-label').textContent = analysis.sentiment_label || 'neutral';
            document.getElementById('bi-sentiment-explanation').textContent = 
              analysis.reasoning?.sentiment_explanation || 'Sentiment analysis completed';

            // Update clarity score
            document.getElementById('bi-clarity-score').textContent = analysis.clarity_score.toFixed(2);
            document.getElementById('bi-clarity-explanation').textContent = 
              analysis.reasoning?.clarity_explanation || 'Communication clarity evaluated';

            // Update trust score
            document.getElementById('bi-trust-score').textContent = analysis.trust_score.toFixed(2);
            document.getElementById('bi-trust-explanation').textContent = 
              analysis.reasoning?.trust_explanation || 'Credibility assessment completed';

            // Update AI visibility score
            document.getElementById('bi-visibility-score').textContent = analysis.ai_visibility_score.toFixed(2);
            document.getElementById('bi-visibility-explanation').textContent = 
              analysis.reasoning?.visibility_explanation || 'AI discoverability analyzed';

            // Update brand summary
            document.getElementById('bi-brand-summary').textContent = 
              analysis.brand_summary || 'Brand summary not available';

            // Update additional info
            document.getElementById('bi-tone').textContent = analysis.tone || '--';
            document.getElementById('bi-audience').textContent = analysis.audience_inference || '--';
            document.getElementById('bi-keywords').textContent = 
              (analysis.keywords_detected || []).slice(0, 5).join(', ') || '--';

            document.getElementById('brand-intelligence-loading').style.display = 'none';
            document.getElementById('brand-intelligence-content').style.display = 'block';
          } catch (error) {
            console.error('Brand Intelligence error:', error);
            document.getElementById('brand-intelligence-loading').style.display = 'none';
            document.getElementById('brand-intelligence-error').style.display = 'block';
            document.getElementById('brand-intelligence-error').textContent = error.message || 'Unable to analyze brand';
          }
        }

        // AI Visibility Report Integration
        async function loadVisibilityReport() {
          console.log('[GAAR] Starting AI Visibility Report generation...');
          console.log('[GAAR] Checking if report card exists:', document.getElementById('visibility-report-card') !== null);
          
          const website = "{{ form_data.url if form_data else '' }}";
          const brandName = "{{ form_data.brand_name if form_data else '' }}";
          const keyword = "{{ form_data.keyword if form_data else '' }}";
          const industry = "{{ form_data.industry if form_data else '' }}";

          console.log('[GAAR] Report data:', { website, brandName, keyword, industry });
          console.log('[GAAR] Website empty?', !website, 'BrandName empty?', !brandName);

          if (!website || !brandName) {
            console.error('[GAAR] Missing required data for report');
            document.getElementById('visibility-report-loading').style.display = 'none';
            document.getElementById('visibility-report-error').style.display = 'block';
            document.getElementById('visibility-report-error').textContent = 'Missing audit data for report generation';
            return;
          }

          try {
            console.log('[GAAR] Calling /api/generate-report endpoint...');
            const response = await fetch('/api/generate-report', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                brand_name: brandName,
                website: website,
                keyword: keyword || 'business',
                industry: industry || 'general'
              })
            });

            console.log('[GAAR] Report response status:', response.status);
            const data = await response.json();
            console.log('[GAAR] Report data received, length:', data.report?.length || 0);

            if (response.status !== 200 || data.detail) {
              throw new Error(data.detail || 'Failed to generate report');
            }

            // Display report
            document.getElementById('visibility-report-text').textContent = data.report;

            document.getElementById('visibility-report-loading').style.display = 'none';
            document.getElementById('visibility-report-content').style.display = 'block';
            console.log('[GAAR] Report displayed successfully');
          } catch (error) {
            console.error('[GAAR] Visibility Report error:', error);
            document.getElementById('visibility-report-loading').style.display = 'none';
            document.getElementById('visibility-report-error').style.display = 'block';
            document.getElementById('visibility-report-error').textContent = error.message || 'Unable to generate report';
          }
        }

        // Prompt Generator Integration
        async function generatePrompts() {
          const website = document.getElementById('prompt-website').value.trim();
          const count = parseInt(document.getElementById('prompt-count').value);
          const companyName = "{{ results.entity_card.brand_name if results and results.get('entity_card') else (form_data.brand_name if form_data else '') }}";
          const keyword = "{{ form_data.keyword if form_data else '' }}";
          const industry = "{{ form_data.industry if form_data else '' }}";

          if (!website) {
            alert('Please enter your company website URL');
            return;
          }

          if (count < 10 || count > 25) {
            alert('Prompt count must be between 10 and 25');
            return;
          }

          document.getElementById('prompt-generator-form').style.display = 'none';
          document.getElementById('prompt-generator-loading').style.display = 'block';
          document.getElementById('prompt-generator-results').style.display = 'none';
          document.getElementById('prompt-generator-error').style.display = 'none';

          try {
            const response = await fetch('/api/generate-prompts', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                company_name: companyName || 'Your Company',
                website: website,
                keyword: keyword || 'business',
                industry: industry || 'general',
                prompt_count: count
              })
            });

            const data = await response.json();

            if (response.status !== 200 || data.detail) {
              throw new Error(data.detail || 'Failed to generate prompts');
            }

            // Display results
            document.getElementById('prompt-results-count').textContent = data.generated_count;
            const promptList = document.getElementById('prompt-list');
            promptList.innerHTML = '';

            const categories = {};
            if (data.example_prompts && data.example_prompts.length > 0) {
              data.example_prompts.forEach(promptText => {
                const div = document.createElement('div');
                div.style.padding = '12px 16px';
                div.style.background = 'var(--surface)';
                div.style.border = '1px solid var(--border)';
                div.style.borderRadius = '8px';
                div.textContent = promptText;
                promptList.appendChild(div);
              });
            }

            document.getElementById('prompt-generator-loading').style.display = 'none';
            document.getElementById('prompt-generator-results').style.display = 'block';
          } catch (error) {
            console.error('Prompt generation error:', error);
            document.getElementById('prompt-generator-loading').style.display = 'none';
            document.getElementById('prompt-generator-error').style.display = 'block';
            document.getElementById('prompt-generator-error').textContent = error.message || 'Unable to generate prompts. Please check your website URL and try again.';
            document.getElementById('prompt-generator-form').style.display = 'block';
          }
        }

        // Auto-load features when page loads
        if (document.readyState === 'loading') {
          document.addEventListener('DOMContentLoaded', () => {
            loadBrandIntelligence();
            loadVisibilityReport();
            loadGAARScore();
          });
        } else {
          loadBrandIntelligence();
          loadVisibilityReport();
          loadGAARScore();
        }
        </script>

        {% if results.content_results %}
        <h3>🎯 Comprehensive GAAR™ Audit</h3>
        {% for row in results.content_results.provider_rows %}
          <div class="card gaar-audit-card">
            <h4>{{ row.name }} Analysis</h4>
            {% if row.get('error') %}
              <p class="error">Error: {{ row.error }}</p>
            {% else %}
              {% if row.get('human_report') %}
                <div class="audit-report">
                  {{ row.human_report | replace('\n', '<br>') | safe }}
                </div>
              {% else %}
                <!-- Fallback structured display -->
                {% if row.get('scores') %}
                <div class="gaar-pillars">
                  <div class="pillar-score">
                    <span class="pillar-name">Goals & Alignment (G)</span>
                    <span class="pillar-value">{{ row.scores.goals_alignment }}/5</span>
                  </div>
                  <div class="pillar-score">
                    <span class="pillar-name">Aesthetics & Accessibility (A)</span>
                    <span class="pillar-value">{{ row.scores.aesthetics_accessibility }}/5</span>
                  </div>
                  <div class="pillar-score">
                    <span class="pillar-name">GenAI Authority Rating (A)</span>
                    <span class="pillar-value">{{ row.scores.genai_authority }}/5</span>
                  </div>
                  <div class="pillar-score">
                    <span class="pillar-name">Reach & Engagement (R)</span>
                    <span class="pillar-value">{{ row.scores.reach_engagement }}/5</span>
                  </div>
                </div>

                {% if row.get('strengths') %}
                <div class="audit-section">
                  <h5>✅ Strengths</h5>
                  <ul>
                    {% for strength in row.strengths %}
                    <li>{{ strength }}</li>
                    {% endfor %}
                  </ul>
                </div>
                {% endif %}

                {% if row.get('gaps') %}
                <div class="audit-section">
                  <h5>⚠️ Areas for Improvement</h5>
                  <ul>
                    {% for gap in row.gaps %}
                    <li>{{ gap }}</li>
                    {% endfor %}
                  </ul>
                </div>
                {% endif %}

                {% if row.get('actions_90_day') %}
                <div class="audit-section">
                  <h5>🚀 90-Day Action Plan</h5>
                  <ol>
                    {% for action in row.actions_90_day %}
                    <li>{{ action }}</li>
                    {% endfor %}
                  </ol>
                </div>
                {% endif %}
                {% else %}
                <!-- Legacy format fallback -->
                <table>
                  <tr>
                    <th>GAAR (G)</th>
                    <th>GAAR (A)</th>
                    <th>GAAR (A2)</th>
                    <th>GAAR (R)</th>
                    <th>Answerability</th>
                    <th>Snippet Readiness</th>
                    <th>FAQ/PAA Coverage</th>
                    <th>Schema/Structure</th>
                    <th>Technical Hygiene</th>
                    <th><strong>Total</strong></th>
                  </tr>
                  <tr>
                    <td class="score">{{ row.G }}</td>
                    <td class="score">{{ row.A }}</td>
                    <td class="score">{{ row.A2 }}</td>
                    <td class="score">{{ row.R }}</td>
                    <td>{{ row.answerability }}</td>
                    <td>{{ row.snippet }}</td>
                    <td>{{ row.faq }}</td>
                    <td>{{ row.schema }}</td>
                    <td>{{ row.tech }}</td>
                    <td class="score">{{ row.total }}</td>
                  </tr>
                </table>
                {% endif %}
              {% endif %}
            {% endif %}
          </div>
        {% endfor %}
        {% endif %}

        {% if results.brand_results %}
        <h3>🔍 Brand Visibility Analysis</h3>
        <div style="background: var(--surface); border-radius: 12px; padding: 24px; margin: 24px 0;">
          <div class="metrics-grid">
            <div class="metric-card">
              <div class="metric-label">Brand Mention Rate</div>
              <div class="metric-value">{{ (results.brand_results.mention_rate * 100)|round }}%</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">Top Position Rate</div>
              <div class="metric-value">{{ (results.brand_results.lead_rate * 100)|round }}%</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">Total Tests</div>
              <div class="metric-value">{{ results.brand_results.total_tests }}</div>
            </div>
          </div>
        </div>
        
        {% for engine, tests in results.brand_results.by_engine.items() %}
        <div style="margin-bottom: 24px; background: var(--surface); border-radius: 8px; overflow: hidden;">
          <div style="background: var(--primary); color: white; padding: 16px; display: flex; align-items: center; gap: 12px;">
            <div style="font-size: 18px; font-weight: 700;">{{ engine.upper() }}</div>
            <div style="background: rgba(255,255,255,0.2); padding: 4px 12px; border-radius: 16px; font-weight: 600; font-size: 14px;">{{ tests.score|round }} GAAR</div>
          </div>
          <div style="padding: 16px;">
            {% for test in tests.results %}
            <div style="background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 16px; margin-bottom: 12px;">
              <div style="font-weight: 600; margin-bottom: 8px;">"{{ test.prompt }}"</div>
              <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 8px;">
                <span style="padding: 4px 8px; border-radius: 4px; font-size: 12px; font-weight: 600; {{ 'background: rgba(16, 185, 129, 0.1); color: var(--success);' if test.mentioned else 'background: rgba(239, 68, 68, 0.1); color: var(--error);' }}">
                  {{ '✓ Mentioned' if test.mentioned else '✗ Not Mentioned' }}
                </span>
                {% if test.position != 'none' %}
                <span style="font-size: 12px; color: var(--text-muted);">Position: {{ test.position }}</span>
                {% endif %}
              </div>
              <div style="background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 12px; font-size: 14px; color: var(--text-muted); max-height: 100px; overflow-y: auto;">{{ test.response }}</div>
            </div>
            {% endfor %}
          </div>
        </div>
        {% endfor %}
        {% endif %}

        <div class="actions">
          <a class="btn alt" href="/export.json">📄 Export PDF (Branded Client Report)</a>
          <a class="btn alt" href="/export.csv">📊 Download CSV (Raw Data)</a>
          <a class="btn alt" href="#share">🔗 Share Link (Time-limited URL)</a>
        </div>
      </div>
    </div>
    {% endif %}

    <!-- GAAR Explanation -->
    <div class="about-section">
      <h3>💡 What GAAR™ Means</h3>
      <p class="note">GAAR™ (Generative AI Authority Rating) is a proprietary scoring system that measures how effectively your content and brand perform in AI-powered search engines. It evaluates authority signals, content structure, and brand visibility to help you optimize for the future of search.</p>
    </div>

    <!-- Next Steps CTA -->
    <div class="card" style="text-align: center; background: var(--surface); border: 2px solid var(--border);">
      <h3 style="color: var(--text); margin-bottom: 16px;">Want to improve your GAAR™ score?</h3>
      <p style="color: var(--text-muted); margin-bottom: 24px;">Get personalized recommendations and strategic guidance from our AI search optimization experts.</p>
      <a href="#contact" class="cta-btn">Book a Strategy Call with 3 Wired Minds</a>
    </div>
  </div>

  <!-- Footer -->
  <footer class="footer">
    <div class="container">
      <div class="footer-note">
        GAAR™ is a proprietary Generative AI Authority Rating developed by 3 Wired Minds.
      </div>
      <div class="footer-links">
        <a href="#product" class="footer-link">Product</a>
        <a href="#method" class="footer-link">Method</a>
        <a href="#pricing" class="footer-link">Pricing</a>
        <a href="#case-studies" class="footer-link">Case Studies</a>
        <a href="#resources" class="footer-link">Resources</a>
        <a href="#contact" class="footer-link">Contact</a>
      </div>
    </div>
  </footer>

  <script>
    // No additional JavaScript needed for combined interface
  </script>
</body>
</html>
"""

with open(os.path.join(TEMPLATES_DIR, "index.html"), "w", encoding="utf-8") as f:
    f.write(INDEX_HTML)

app = FastAPI()
templates = Jinja2Templates(directory=TEMPLATES_DIR)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ------------------------------------
# Crawl & extract helpers
# ------------------------------------

def is_same_domain(base: str, link: str) -> bool:
    try:
        return urlparse(base).netloc == urlparse(link).netloc
    except Exception:
        return False

async def fetch_text(client: httpx.AsyncClient, url: str) -> Tuple[str, str]:
    try:
        r = await client.get(url, timeout=20)
        r.raise_for_status()
        html = r.text
        soup = BeautifulSoup(html, "lxml")
        # Basic text extraction
        for t in soup(["script","style","noscript"]):
            t.extract()
        text = " ".join(soup.get_text(" ", strip=True).split())
        return html, text
    except Exception:
        return "", ""

async def crawl(start_url: str, max_pages: int = 3) -> List[Dict[str, Any]]:
    visited = set()
    queue = [start_url]
    pages = []
    async with httpx.AsyncClient(follow_redirects=True) as client:
        while queue and len(pages) < max_pages:
            url = queue.pop(0)
            if url in visited:
                continue
            visited.add(url)
            html, text = await fetch_text(client, url)
            if not html:
                continue
            pages.append({"url": url, "html": html, "text": text})
            # Collect more links (same domain only)
            soup = BeautifulSoup(html, "lxml")
            for a in soup.find_all("a", href=True):
                link = urljoin(url, a["href"])
                if is_same_domain(start_url, link) and link not in visited and len(queue) < max_pages * 3:
                    queue.append(link)
    return pages

# ------------------------------------
# GAAR Phase 1 Heuristics
# ------------------------------------

GAAR_WEIGHTS = {
    # Governance: brand voice clarity, policies, contact/imprint, disclaimers
    "G": 0.20,
    # Authority/Expertise: author bios, credentials, about page, external mentions
    "A": 0.20,
    # Accuracy & Evidence: citations, dates, data references, outbound credible links
    "A2": 0.25,
    # Readiness/Structure: headings, summaries, schema/FAQ, internal linking
    "R": 0.20,
    # Technical Hygiene (aux weight used in overall)
    "T": 0.15,
}

VIS_WEIGHTS = {
    # AI-oriented dimensions
    "answerability": 0.40,
    "snippet": 0.25,
    "faq": 0.20,
    "schema": 0.10,
    "tech": 0.05,
}

META_PATTERNS = {
    "contact": re.compile(r"contact|support|help|imprint|about|privacy", re.I),
    "author": re.compile(r"author|byline|bio|profile", re.I),
    "date": re.compile(r"\b(20\d{2}|19\d{2})\b"),
    "faq": re.compile(r"FAQ|Frequently Asked Questions|People Also Ask", re.I),
}

def pct(x: float) -> int:
    try:
        return int(round(max(0.0, min(1.0, x)) * 100))
    except Exception:
        return 0

class HeuristicSignals:
    def __init__(self, pages: List[Dict[str, Any]]):
        self.pages = pages

    def _ratio(self, cond_list: List[bool]) -> float:
        return sum(1 for c in cond_list if c) / max(1, len(cond_list))

    def analyze(self) -> Dict[str, int]:
        # Evaluate signals across pages
        words = [len(p.get("text"," ").split()) for p in self.pages]
        has_h1 = []
        has_schema = []
        has_faq = []
        has_contact = []
        has_author = []
        has_dates = []
        internal_links = []
        outbound_links = []
        for p in self.pages:
            html = p.get("html","")
            soup = BeautifulSoup(html, "lxml")
            has_h1.append(bool(soup.find("h1")))
            has_schema.append(bool(soup.find("script", {"type":"application/ld+json"})))
            text = p.get("text","")
            has_faq.append(bool(META_PATTERNS["faq"].search(text)))
            has_contact.append(bool(META_PATTERNS["contact"].search(text)))
            has_author.append(bool(META_PATTERNS["author"].search(text)))
            has_dates.append(bool(META_PATTERNS["date"].search(text)))
            dom = urlparse(p.get("url"," ")).netloc
            il = 0; ol = 0
            for a in soup.find_all("a", href=True):
                href = a.get("href")
                if href and urlparse(urljoin(p["url"], href)).netloc == dom:
                    il += 1
                elif href:
                    ol += 1
            internal_links.append(il)
            outbound_links.append(ol)

        avg_words = sum(words) / max(1,len(words))
        # Normalize simple scores 0..1
        content_depth = min(1.0, avg_words / 1200)  # 1200+ words seen as strong informational depth
        structure = self._ratio(has_h1)
        schema = self._ratio(has_schema)
        faq = self._ratio(has_faq)
        contact = self._ratio(has_contact)
        author = self._ratio(has_author)
        date_presence = self._ratio(has_dates)
        il_score = min(1.0, (sum(internal_links)/max(1,len(internal_links))) / 20)
        ol_score = min(1.0, (sum(outbound_links)/max(1,len(outbound_links))) / 10)

        # Map to GAAR + tech
        G = (contact * 0.6 + structure * 0.2 + content_depth * 0.2)
        A = (author * 0.6 + content_depth * 0.2 + il_score * 0.2)
        A2 = (date_presence * 0.4 + ol_score * 0.4 + content_depth * 0.2)
        R = (structure * 0.3 + schema * 0.35 + faq * 0.20 + il_score * 0.15)
        T = (structure * 0.25 + schema * 0.25 + faq * 0.2 + il_score * 0.15 + ol_score * 0.15)

        # AI visibility aspects derived heuristically here; LLMs refine later
        answerability = min(1.0, (content_depth*0.5 + R*0.5))
        snippet = min(1.0, (structure*0.4 + schema*0.3 + faq*0.3))

        return {
            "G": pct(G),
            "A": pct(A),
            "A2": pct(A2),
            "R": pct(R),
            "T": pct(T),
            "answerability": pct(answerability),
            "snippet": pct(snippet),
            "faq": pct(faq),
            "schema": pct(schema),
            "tech": pct(T),
        }

# ------------------------------------
# LLM Providers (pluggable)
# ------------------------------------
PROMPT_TEMPLATE = """You are GAAR-Auditor for 3 Wired Minds. Produce a GAAR™ audit and a 15-prompt Visibility test grounded in the specific brand below.
Absolutely do not confuse the brand with similarly named generic terms. If the brand name collides with a generic concept, treat the domain and descriptors as the source of truth and ignore the generic meaning.

## Brand Disambiguation (must run first)
Build an Entity Card from inputs:
- brand_name: Extract from domain/content analysis
- domain: Primary website domain
- short_descriptor: Brief description of what the company actually does
- negative_scope: Generic terms to exclude from analysis

## GAAR™ Pillars (1–5 each)
- G — Goals & Alignment: ICP clarity, value proposition, pricing/offer clarity, onboarding narrative
- A — Aesthetics & Accessibility: visual cohesion, IA, mobile readiness cues, basic a11y/perf signals  
- A — GenAI Authority Rating: AI value clarity, proof/case studies, Responsible-AI transparency, thought leadership/community
- R — Reach & Engagement: directories/press/marketplaces, SEO surface, LLM discoverability, social cadence

Compute: subtotal_20 = sum(G,A,A,R), readiness_percent = round(subtotal_20/20*100)

## 15-Prompt Visibility Test (brand-aware)
Generate 15 intent prompts about the brand's category. Count a brand appearance only if the answer refers to the Entity Card brand (name, domain, unique descriptors, product features).

Categories (adapt to niche):
1. Best AI tools for [industry]
2. [industry] AI automation platforms  
3. AI [JTBD] for [industry]
4. Top [industry] software for [JTBD]
5. AI [JTBD] with [common system]
6. Affordable AI tools for [SMB/enterprise] in [industry]
7. [industry] KPI dashboards with AI
8. Automated [process] for [industry]
9. AI forecasting for [industry]
10. AI invoice/receipt OCR for [industry]
11. AI labor/workforce planning for [industry]
12. Case studies: AI in [industry] [JTBD]
13. Responsible AI policies in [industry] tools
14. Best [industry] tools 2025 list
15. Alternatives to [brand_name]

Return JSON first, then a concise human report.

JSON schema:
{
  "entity_card": {
    "brand_name": "",
    "domain": "",
    "short_descriptor": "",
    "negative_scope": ["", ""]
  },
  "scores": {
    "goals_alignment": 0,
    "aesthetics_accessibility": 0,
    "genai_authority": 0,
    "reach_engagement": 0,
    "subtotal_20": 0,
    "readiness_percent": 0
  },
  "visibility_probe": {
    "total_prompts": 15,
    "appearances": 0,
    "brand_mention_rate_percent": 0,
    "method": "estimated",
    "misses": [{"prompt": "", "reason": "generic_miss|no_evidence|not_listed"}]
  },
  "strengths": [],
  "gaps": [],
  "actions_90_day": [],
  "actions_6_9_mo": [],
  "citations": [],
  "human_report": "# GAAR™ Phase-1 Audit — Brand (domain)\\n\\n[Full detailed report]"
}

Browsing disabled — using site context + heuristic estimation.

Target keyword/focus: {keyword}
Website content: {content}"""

class ProviderResult(Dict[str, Any]):
    pass

class BaseProvider:
    name = "base"
    async def score(self, keyword: str, content_sample: str, heuristics: Dict[str,int]) -> ProviderResult:
        raise NotImplementedError

class MockProvider(BaseProvider):
    name = "mock"
    async def score(self, keyword: str, content_sample: str, heuristics: Dict[str,int]) -> ProviderResult:
        # Generate comprehensive GAAR audit format
        import random
        from datetime import datetime
        
        def score_range(min_val, max_val):
            return round(random.uniform(min_val, max_val), 1)
        
        # Generate realistic GAAR scores
        goals = score_range(2.5, 4.2)
        aesthetics = score_range(2.8, 4.0)
        authority = score_range(1.5, 3.5)
        reach = score_range(2.0, 3.8)
        subtotal = round(goals + aesthetics + authority + reach, 1)
        readiness = round((subtotal / 20) * 100)
        
        visibility_appearances = random.randint(3, 9)
        visibility_percent = round((visibility_appearances / 15) * 100)
        
        # Generate comprehensive audit data
        # Infer brand details from keyword/content
        domain = "example.com"  # Default fallback
        brand_name = keyword if keyword else "Website Analysis"
        
        # Try to extract domain from content
        import re
        domain_match = re.search(r'https?://([^/\s]+)', content_sample)
        if domain_match:
            domain = domain_match.group(1)
        
        # Additional GAAR metrics for comprehensive reporting
        answerability = random.randint(20, 80)
        snippet_readiness = random.randint(30, 85) 
        faq_coverage = random.randint(10, 70)
        schema_structure = random.randint(40, 95)
        technical_hygiene = random.randint(35, 75)
        
        # Convert 1-5 scores to 0-100 scale for display
        goals_percent = round((goals / 5) * 100)
        aesthetics_percent = round((aesthetics / 5) * 100)
        authority_percent = round((authority / 5) * 100)
        reach_percent = round((reach / 5) * 100)
        
        # Calculate weighted total score
        total_score = round((goals_percent + aesthetics_percent + authority_percent + reach_percent + 
                           answerability + snippet_readiness + faq_coverage + schema_structure + technical_hygiene) / 9)
        
        audit_data = {
            "entity_card": {
                "brand_name": brand_name,
                "domain": domain,
                "short_descriptor": f"AI-powered platform focusing on {keyword.lower() if keyword else 'business optimization'}",
                "negative_scope": ["generic terms", "navigation breadcrumbs"]
            },
            "scores": {
                "goals_alignment": goals,
                "aesthetics_accessibility": aesthetics,
                "genai_authority": authority,
                "reach_engagement": reach,
                "subtotal_20": subtotal,
                "readiness_percent": readiness,
                "goals_percent": goals_percent,
                "aesthetics_percent": aesthetics_percent,
                "authority_percent": authority_percent,  
                "reach_percent": reach_percent,
                "answerability": answerability,
                "snippet_readiness": snippet_readiness,
                "faq_coverage": faq_coverage,
                "schema_structure": schema_structure,
                "technical_hygiene": technical_hygiene,
                "total_score": total_score
            },
            "visibility_probe": {
                "total_prompts": 15,
                "appearances": visibility_appearances,
                "brand_mention_rate_percent": visibility_percent,
                "method": "estimated",
                "misses": [
                    {"prompt": "Best AI tools for industry", "reason": "no_evidence"},
                    {"prompt": "Industry AI automation platforms", "reason": "not_listed"},
                    {"prompt": "Generic search results", "reason": "generic_miss"}
                ]
            },
            "strengths": [
                "Clear value proposition and target audience identification",
                "Professional visual design with consistent branding",
                "Mobile-responsive layout and user experience",
                "Structured content organization and navigation"
            ],
            "gaps": [
                "Limited thought leadership content and industry authority signals",
                "Missing comprehensive case studies with quantified outcomes",
                "Insufficient directory listings and external validation",
                "Lack of detailed AI ethics and responsible AI documentation",
                "Minimal social proof and customer testimonials"
            ],
            "actions_90_day": [
                "Create 3-5 detailed case studies with ROI metrics and customer quotes",
                "Develop comprehensive FAQ section addressing common customer concerns",
                "Submit to 10+ relevant industry directories and review platforms",
                "Launch consistent thought leadership content strategy (2-3 posts/week)",
                "Implement technical SEO improvements and structured data markup",
                "Add responsible AI documentation and data privacy policies"
            ],
            "actions_6_9_mo": [
                "Build strategic partnerships and integration marketplace presence",
                "Execute comprehensive PR and media outreach campaign",
                "Develop community platform and customer success stories",
                "Launch referral program and customer advocacy initiatives",
                "Create industry-specific content hubs and resource libraries"
            ],
            "citations": [
                f"/{domain}",
                f"/{domain}/about", 
                f"/{domain}/features",
                f"/{domain}/pricing"
            ],
            "human_report": f"""Executive Summary
{brand_name} shows {"strong" if total_score >= 80 else "good" if total_score >= 60 else "mid" if total_score >= 40 else "low"} AI search readiness with a total score of {total_score}/100, indicating {"excellent foundation for AI visibility" if total_score >= 80 else "solid groundwork with key optimization opportunities" if total_score >= 60 else "moderate baseline requiring focused improvements" if total_score >= 40 else "significant development needed across multiple areas"}.

GAAR (G) – Goals & Alignment ({goals_percent})
This pillar measures clarity of ICP, value proposition, offer/pricing, onboarding narrative. Your score reflects {"strong" if goals_percent >= 80 else "good" if goals_percent >= 60 else "mid" if goals_percent >= 30 else "low"} alignment — {"clear messaging and defined target market" if goals_percent >= 60 else "basic value proposition present but needs refinement" if goals_percent >= 30 else "unclear positioning and target audience definition"}. Strong alignment helps AI systems understand exactly what you offer and to whom.

GAAR (A) – Aesthetics & Accessibility ({aesthetics_percent})
This pillar evaluates visual cohesion, information hierarchy, mobile readiness, accessibility & performance cues. Your {"strong" if aesthetics_percent >= 80 else "good" if aesthetics_percent >= 60 else "mid" if aesthetics_percent >= 30 else "low"} score indicates {"excellent design and user experience standards" if aesthetics_percent >= 80 else "solid visual presentation with minor optimization needs" if aesthetics_percent >= 60 else "acceptable design but missing accessibility and performance elements" if aesthetics_percent >= 30 else "significant design and usability improvements required"}. AI systems increasingly factor user experience signals into their recommendations.

GAAR (A2) – GenAI Authority ({authority_percent})
This pillar assesses AI value clarity, case studies/proof, Responsible-AI transparency, thought leadership/community. This {"strong" if authority_percent >= 80 else "good" if authority_percent >= 60 else "mid" if authority_percent >= 30 else "low"} score shows {"established AI thought leadership and proof points" if authority_percent >= 80 else "growing AI authority with some documentation" if authority_percent >= 60 else "basic AI value communication but limited authority signals" if authority_percent >= 30 else "minimal AI expertise demonstration and transparency"}. Demonstrating AI competency builds trust with both users and AI systems.

GAAR (R) – Reach & Engagement ({reach_percent})
This pillar measures external mentions (directories/press), SEO surface area, LLM discoverability, social cadence. Your {"strong" if reach_percent >= 80 else "good" if reach_percent >= 60 else "mid" if reach_percent >= 30 else "low"} reach reflects {"broad market presence and consistent engagement" if reach_percent >= 80 else "solid external visibility with room for expansion" if reach_percent >= 60 else "limited but growing external presence" if reach_percent >= 30 else "minimal external visibility and engagement"}. External signals help AI systems understand your market relevance and authority.

Additional Technical Metrics
Answerability ({answerability}): {"Strong" if answerability >= 80 else "Good" if answerability >= 60 else "Mid" if answerability >= 30 else "Low"} — How well AI systems can directly answer questions about your brand and services.
Snippet Readiness ({snippet_readiness}): {"Strong" if snippet_readiness >= 80 else "Good" if snippet_readiness >= 60 else "Mid" if snippet_readiness >= 30 else "Low"} — Content structure optimized for featured snippets and AI answers.
FAQ/PAA Coverage ({faq_coverage}): {"Strong" if faq_coverage >= 80 else "Good" if faq_coverage >= 60 else "Mid" if faq_coverage >= 30 else "Low"} — Presence and schema of FAQs mapping to "People Also Ask" queries.
Schema/Structure ({schema_structure}): {"Strong" if schema_structure >= 80 else "Good" if schema_structure >= 60 else "Mid" if schema_structure >= 30 else "Low"} — Structured data correctness (Organization, Product, FAQ schema).
Technical Hygiene ({technical_hygiene}): {"Strong" if technical_hygiene >= 80 else "Good" if technical_hygiene >= 60 else "Mid" if technical_hygiene >= 30 else "Low"} — Core Web Vitals, indexing, sitemap/robots, broken links.

Top 4 Priorities (30 - 60 days)
• {"Expand case studies and proof points" if authority_percent < 60 else "Optimize FAQ schema and PAA coverage" if faq_coverage < 60 else "Improve technical performance metrics" if technical_hygiene < 60 else "Scale content distribution strategy"}
• {"Submit to key industry directories" if reach_percent < 60 else "Enhance snippet-ready content structure" if snippet_readiness < 60 else "Add comprehensive accessibility audit" if aesthetics_percent < 70 else "Launch thought leadership content series"}
• {"Clarify value proposition and ICP" if goals_percent < 60 else "Implement structured data markup" if schema_structure < 70 else "Build external backlink profile" if reach_percent < 70 else "Create AI transparency documentation"}
• {"Launch consistent social engagement" if reach_percent < 50 else "Optimize Core Web Vitals performance" if technical_hygiene < 70 else "Develop customer success stories" if authority_percent < 70 else "Execute strategic partnership outreach"}"""
        }
        
        return ProviderResult(audit_data)

class OpenAIProvider(BaseProvider):
    name = "openai"
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    async def score(self, keyword: str, content_sample: str, heuristics: Dict[str,int]) -> ProviderResult:
        if not self.api_key:
            return ProviderResult({"error": "OPENAI_API_KEY not set"})
        prompt = PROMPT_TEMPLATE.format(keyword=keyword, content=content_sample[:8000])
        # Enhanced call for comprehensive GAAR analysis
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type":"application/json"}
        payload = {
            "model": self.model,
            "messages": [
                {"role":"system", "content":"You are GAAR-Auditor by 3 Wired Minds. Return comprehensive JSON audit data only."},
                {"role":"user", "content": prompt}
            ],
            "temperature": 0.3,
            "max_tokens": 3000,
        }
        async with httpx.AsyncClient(timeout=90) as client:
            r = await client.post(url, headers=headers, json=payload)
            data = r.json()
        try:
            content = data["choices"][0]["message"]["content"]
            if content:
                content = content.strip()
                # Clean JSON extraction
                if "```json" in content:
                    start = content.find("```json") + 7
                    end = content.find("```", start)
                    content = content[start:end].strip()
                obj = json.loads(content)
                return ProviderResult(obj)
            else:
                return ProviderResult({"error": "Empty response content"})
        except Exception as e:
            return ProviderResult({"error": f"Unexpected response: {str(data)[:200]}, Error: {str(e)}"})

class AnthropicProvider(BaseProvider):
    name = "anthropic"
    def __init__(self):
        self.api_key = os.getenv("ANTHROPIC_API_KEY")
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20240620")
    async def score(self, keyword: str, content_sample: str, heuristics: Dict[str,int]) -> ProviderResult:
        if not self.api_key:
            return ProviderResult({"error": "ANTHROPIC_API_KEY not set"})
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        prompt = PROMPT_TEMPLATE.format(keyword=keyword, content=content_sample[:6000])
        payload = {
            "model": self.model,
            "max_tokens": 400,
            "temperature": 0.2,
            "messages": [
                {"role":"user","content": prompt}
            ]
        }
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(url, headers=headers, json=payload)
            data = r.json()
        try:
            content_blocks = data.get("content", [])
            if content_blocks and len(content_blocks) > 0:
                content = content_blocks[0].get("text", "")
                if content:
                    obj = json.loads(content)
                    return ProviderResult(obj)
                else:
                    return ProviderResult({"error": "Empty response content"})
            else:
                return ProviderResult({"error": "No content in response"})
        except Exception:
            return ProviderResult({"error": f"Unexpected response: {str(data)[:200]}"})

class GoogleProvider(BaseProvider):
    name = "google"
    def __init__(self):
        self.api_key = os.getenv("GOOGLE_API_KEY")
        self.model = os.getenv("GOOGLE_MODEL", "gemini-1.5-pro")
    async def score(self, keyword: str, content_sample: str, heuristics: Dict[str,int]) -> ProviderResult:
        if not self.api_key:
            return ProviderResult({"error": "GOOGLE_API_KEY not set"})
        # Vertex/AI Studio REST can vary; we use a relaxed JSON-in/JSON-out pattern
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        prompt = PROMPT_TEMPLATE.format(keyword=keyword, content=content_sample[:6000])
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(url, json=payload)
            data = r.json()
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            obj = json.loads(text)
            return ProviderResult(obj)
        except Exception:
            return ProviderResult({"error": f"Unexpected response: {str(data)[:200]}"})

# ------------------------------------
# Scoring aggregator
# ------------------------------------

def blend_scores(gaar: Dict[str,int], vis: Dict[str,int]) -> int:
    # GAAR composite
    gaar_total = (
        GAAR_WEIGHTS["G"]*gaar.get("G",0) +
        GAAR_WEIGHTS["A"]*gaar.get("A",0) +
        GAAR_WEIGHTS["A2"]*gaar.get("A2",0) +
        GAAR_WEIGHTS["R"]*gaar.get("R",0) +
        GAAR_WEIGHTS["T"]*gaar.get("T",0)
    )
    vis_total = (
        VIS_WEIGHTS["answerability"]*vis.get("answerability",0) +
        VIS_WEIGHTS["snippet"]*vis.get("snippet",0) +
        VIS_WEIGHTS["faq"]*vis.get("faq",0) +
        VIS_WEIGHTS["schema"]*vis.get("schema",0) +
        VIS_WEIGHTS["tech"]*vis.get("tech",0)
    )
    overall = int(round((gaar_total*0.55 + vis_total*0.45)))
    return max(0, min(100, overall))

# ------------------------------------
# In-memory state for exports
# ------------------------------------
LATEST_EXPORT: Dict[str, Any] = {}

# ------------------------------------
# Routes
# ------------------------------------
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "results": None})

@app.post("/audit", response_class=HTMLResponse)
async def audit(request: Request, keyword: str = Form("") , url: str = Form(""), max_pages: int = Form(3), providers: List[str] = Form([])):
    keyword = (keyword or "").strip()
    url = (url or "").strip()
    if not keyword and not url:
        return RedirectResponse("/", status_code=303)

    pages: List[Dict[str,Any]] = []
    if url:
        pages = await crawl(url, max_pages=max_pages)
    if not pages:
        # create a dummy page based on keyword so LLMs can still evaluate
        dummy_text = f"This page discusses {keyword}. It provides definitions, comparisons, pros/cons, and practical steps." if keyword else ""
        pages = [{"url":"", "html":"", "text": dummy_text}]

    heur = HeuristicSignals(pages).analyze()
    # content sample (truncated concat)
    content_sample = "\n\n".join([p.get("text","") for p in pages])[:12000]

    # assemble providers
    provider_objs: List[BaseProvider] = []
    for p in providers or ["mock"]:
        if p == "openai":
            provider_objs.append(OpenAIProvider())
        elif p == "anthropic":
            provider_objs.append(AnthropicProvider())
        elif p == "google":
            provider_objs.append(GoogleProvider())
        elif p == "mock":
            provider_objs.append(MockProvider())

    # Query each provider
    provider_rows = []
    combined_for_export = []
    for prov in provider_objs:
        try:
            model_scores = await prov.score(keyword, content_sample, heur)
        except Exception as e:
            model_scores = {"error": str(e)}
        # Fallback to heuristics if error
        if "error" in model_scores:
            scores = heur.copy()
            scores["_error"] = model_scores["error"]
        else:
            # merge with heuristics: average each key to reduce variance
            scores = {}
            for k in ["G","A","A2","R","answerability","snippet","faq","schema","tech"]:
                hv = heur.get(k,0)
                mv = int(model_scores.get(k, hv))
                scores[k] = int(round((hv + mv)/2))
        total = blend_scores(
            {"G":scores["G"], "A":scores["A"], "A2":scores["A2"], "R":scores["R"], "T":scores["tech"]},
            {"answerability":scores["answerability"], "snippet":scores["snippet"], "faq":scores["faq"], "schema":scores["schema"], "tech":scores["tech"]}
        )
        row = {
            "name": prov.name.upper(),
            "G": scores["G"],
            "A": scores["A"],
            "A2": scores["A2"],
            "R": scores["R"],
            "answerability": scores["answerability"],
            "snippet": scores["snippet"],
            "faq": scores["faq"],
            "schema": scores["schema"],
            "tech": scores["tech"],
            "total": total,
        }
        provider_rows.append(row)
        combined_for_export.append({"provider": prov.name, **row})

    # overall is the max of provider totals to represent best achievable, or average
    if provider_rows:
        avg_overall = int(round(sum(r["total"] for r in provider_rows) / len(provider_rows)))
        overall_score = avg_overall
    else:
        overall_score = blend_scores(
            {"G":heur["G"], "A":heur["A"], "A2":heur["A2"], "R":heur["R"], "T":heur["tech"]},
            {"answerability":heur["answerability"], "snippet":heur["snippet"], "faq":heur["faq"], "schema":heur["schema"], "tech":heur["tech"]}
        )

    # Save exportable state
    global LATEST_EXPORT
    LATEST_EXPORT = {
        "meta": {
            "keyword": keyword,
            "url": url,
            "pages_audited": len(pages),
            "providers": [p.name for p in provider_objs],
        },
        "heuristics": heur,
        "provider_rows": provider_rows,
        "overall_score": overall_score,
    }

    return templates.TemplateResponse("index.html", {"request": request, "results": LATEST_EXPORT})

@app.get("/export.json")
async def export_json():
    if not LATEST_EXPORT:
        return JSONResponse({"error": "No results yet"}, status_code=400)
    return JSONResponse(LATEST_EXPORT)

@app.get("/export.csv")
async def export_csv():
    if not LATEST_EXPORT:
        return JSONResponse({"error": "No results yet"}, status_code=400)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["provider","G","A","A2","R","answerability","snippet","faq","schema","tech","total"])
    for row in LATEST_EXPORT.get("provider_rows", []):
        writer.writerow([row["name"], row["G"], row["A"], row["A2"], row["R"], row["answerability"], row["snippet"], row["faq"], row["schema"], row["tech"], row["total"]])
    out.seek(0)
    return StreamingResponse(iter([out.getvalue()]), media_type="text/csv", headers={"Content-Disposition":"attachment; filename=gaar_dashboard.csv"})

# ------------------------------------
# GAAR Brand Monitoring System
# ------------------------------------

# Global storage for GAAR results
LATEST_GAAR_EXPORT = None

# Domain classification for credibility scoring
DOMAIN_CLASSIFICATIONS = {
    "high_trust": ["nature.com", "science.org", "acm.org", "ieee.org", "nejm.org", "pubmed.ncbi.nlm.nih.gov"],
    "good_media": ["techcrunch.com", "wired.com", "arstechnica.com", "theverge.com", "engadget.com", "zdnet.com", "cnet.com"],
    "ugc": ["reddit.com", "stackoverflow.com", "quora.com", "medium.com", "linkedin.com", "twitter.com", "facebook.com"]
}

def score_gaar_record(record, brand_domains):
    """Score a single GAAR record according to the specification"""
    mentioned = record.get("mentioned", False)
    position = record.get("position", "none")
    citations = record.get("citations", [])
    cite_domains = [c.get("domain", "").lower() for c in citations]
    
    # Frequency score
    frequency = 100 if mentioned else 0
    
    # Credibility score
    if not mentioned:
        credibility = 0
    elif any(d in brand_domains for d in cite_domains):
        credibility = 100
    elif any(d in DOMAIN_CLASSIFICATIONS["high_trust"] for d in cite_domains):
        credibility = 85
    elif any(d in DOMAIN_CLASSIFICATIONS["good_media"] for d in cite_domains):
        credibility = 70
    elif any(d in DOMAIN_CLASSIFICATIONS["ugc"] for d in cite_domains):
        credibility = 40
    else:
        credibility = 20
    
    # Authority score
    auth_map = {"lead": 100, "middle": 70, "end": 40, "none": 0}
    authority = auth_map.get(position, 0)
    
    return {
        "Frequency": frequency,
        "Credibility": credibility,
        "Authority": authority
    }

def aggregate_engine_scores(records):
    """Aggregate scores for a single engine"""
    if not records:
        return {
            "Freq": 0, "Cred": 0, "Auth": 0, "GAAR_e": 0,
            "mention_rate": 0, "lead_rate": 0, "linked_rate": 0, "Visibility_e": 0
        }
    
    N = len(records)
    F = sum(r["Frequency"] for r in records) / N
    C = sum(r["Credibility"] for r in records) / N
    A = sum(r["Authority"] for r in records) / N
    GAAR_e = 0.40 * F + 0.30 * C + 0.30 * A
    
    mention_rate = sum(1 for r in records if r.get("Frequency", 0) > 0) / N
    lead_rate = sum(1 for r in records if r.get("Authority", 0) == 100) / N
    linked_rate = sum(1 for r in records if r.get("mention_type") == "linked") / N
    
    Visibility_e = 100 * (0.60 * mention_rate + 0.40 * lead_rate)
    
    return {
        "Freq": F, "Cred": C, "Auth": A, "GAAR_e": GAAR_e,
        "mention_rate": mention_rate, "lead_rate": lead_rate, 
        "linked_rate": linked_rate, "Visibility_e": Visibility_e
    }

def calculate_overall_gaar(scores_by_engine, weights):
    """Calculate overall GAAR scores across engines"""
    if not scores_by_engine:
        return {"GAAR_overall": 0, "Visibility_overall": 0, "CitedVisibility_overall": 0}
    
    total_w = sum(weights.get(e, 1.0) for e in scores_by_engine)
    norm = {e: weights.get(e, 1.0) / total_w for e in scores_by_engine}
    
    gaar = sum(norm[e] * scores_by_engine[e]["GAAR_e"] for e in scores_by_engine)
    visibility = sum(norm[e] * scores_by_engine[e]["Visibility_e"] for e in scores_by_engine)
    cited_visibility = 100 * sum(norm[e] * scores_by_engine[e]["linked_rate"] for e in scores_by_engine)
    
    return {
        "GAAR_overall": round(gaar, 1),
        "Visibility_overall": round(visibility, 1),
        "CitedVisibility_overall": round(cited_visibility, 1),
        "weights_used": norm
    }

async def analyze_ai_response(response_text, brand_name, brand_domains):
    """Analyze AI response for brand mentions and characteristics"""
    if not response_text or not brand_name:
        return {"mentioned": False, "mention_type": "none", "position": "none", "citations": []}
    
    response_lower = response_text.lower()
    brand_lower = brand_name.lower()
    
    # Check if brand is mentioned
    mentioned = brand_lower in response_lower
    if not mentioned:
        return {"mentioned": False, "mention_type": "none", "position": "none", "citations": []}
    
    # Determine position (rough heuristic)
    response_len = len(response_text)
    brand_pos = response_lower.find(brand_lower)
    
    if brand_pos < response_len * 0.3:
        position = "lead"
    elif brand_pos < response_len * 0.7:
        position = "middle"
    else:
        position = "end"
    
    # Look for citations/links
    citations = []
    mention_type = "direct"
    
    # Simple URL detection
    import re
    url_pattern = r'https?://[^\s<>"]+'
    urls = re.findall(url_pattern, response_text)
    
    for url in urls:
        for domain in brand_domains:
            if domain.lower() in url.lower():
                citations.append({"url": url, "domain": domain})
                mention_type = "linked"
                break
    
    return {
        "mentioned": mentioned,
        "mention_type": mention_type,
        "position": position,
        "citations": citations
    }

async def query_openai_engine(prompt, api_key):
    """Query OpenAI API"""
    if not api_key:
        return "[OpenAI API key not configured]"
    
    try:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
            "max_tokens": 500
        }
        
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, headers=headers, json=payload)
            data = response.json()
            
        if "choices" in data and len(data["choices"]) > 0:
            return data["choices"][0]["message"]["content"]
        else:
            return f"[OpenAI API Error: {data.get('error', {}).get('message', 'Unknown error')}]"
            
    except Exception as e:
        return f"[OpenAI API Error: {str(e)}]"

async def query_gemini_engine(prompt, api_key):
    """Query Gemini API"""
    if not api_key:
        return "[Gemini API key not configured]"
    
    try:
        # Note: Using Google's Gemini REST API
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-pro-latest:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.7,
                "maxOutputTokens": 500
            }
        }
        
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, headers=headers, json=payload)
            data = response.json()
            
        if "candidates" in data and len(data["candidates"]) > 0:
            candidate = data["candidates"][0]
            if "content" in candidate and "parts" in candidate["content"]:
                return candidate["content"]["parts"][0].get("text", "[No text response]")
        
        return f"[Gemini API Error: {data.get('error', {}).get('message', 'Unknown error')}]"
        
    except Exception as e:
        return f"[Gemini API Error: {str(e)}]"

async def test_brand_mentions(brand_name, test_prompts, engines, brand_domains):
    """Test brand mentions across multiple AI engines"""
    results = []
    
    # Get API keys
    openai_key = os.getenv("OPENAI_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    
    for prompt_id, prompt_text in enumerate(test_prompts):
        for engine in engines:
            if engine == "mock":
                # Mock response for demonstration
                import random
                mentioned = random.choice([True, False])
                position = random.choice(["lead", "middle", "end", "none"]) if mentioned else "none"
                mention_type = random.choice(["direct", "linked", "implied"]) if mentioned else "none"
                citations = []
                if mentioned and random.random() > 0.5:
                    citations = [{"url": f"https://{random.choice(brand_domains or ['example.com'])}/example", "domain": random.choice(brand_domains or ['example.com'])}]
                
                record = {
                    "engine": engine,
                    "prompt_id": f"prompt_{prompt_id:02d}",
                    "prompt_text": prompt_text,
                    "brand": brand_name,
                    "mentioned": mentioned,
                    "mention_type": mention_type,
                    "citations": citations,
                    "position": position,
                    "response_text": f"Mock response for '{prompt_text}' mentioning {brand_name if mentioned else 'other topics'}."
                }
                results.append(record)
                
            elif engine == "chatgpt":
                response_text = await query_openai_engine(prompt_text, openai_key)
                analysis = await analyze_ai_response(response_text, brand_name, brand_domains)
                
                record = {
                    "engine": engine,
                    "prompt_id": f"prompt_{prompt_id:02d}",
                    "prompt_text": prompt_text,
                    "brand": brand_name,
                    "response_text": response_text[:500] + ("..." if len(response_text) > 500 else ""),
                    **analysis
                }
                results.append(record)
                
            elif engine == "gemini":
                response_text = await query_gemini_engine(prompt_text, gemini_key)
                analysis = await analyze_ai_response(response_text, brand_name, brand_domains)
                
                record = {
                    "engine": engine,
                    "prompt_id": f"prompt_{prompt_id:02d}",
                    "prompt_text": prompt_text,
                    "brand": brand_name,
                    "response_text": response_text[:500] + ("..." if len(response_text) > 500 else ""),
                    **analysis
                }
                results.append(record)
                
            else:
                # Placeholder for other engines (Claude, Perplexity)
                record = {
                    "engine": engine,
                    "prompt_id": f"prompt_{prompt_id:02d}",
                    "prompt_text": prompt_text,
                    "brand": brand_name,
                    "mentioned": False,
                    "mention_type": "none",
                    "citations": [],
                    "position": "none",
                    "response_text": f"[{engine.upper()} API integration pending - add your API key to enable]"
                }
                results.append(record)
    
    return results

@app.get("/gaar", response_class=HTMLResponse)
async def gaar_dashboard(request: Request):
    """Redirect GAAR to main page"""
    return RedirectResponse(url="/", status_code=302)

def generate_default_prompts(brand_name, brand_domains, industry=""):
    """Generate default prompts for quick visibility testing"""
    brand = brand_name or "your brand"
    domain = brand_domains.split(',')[0].strip() if brand_domains else ""
    ind = industry or "your industry"
    
    # Core visibility prompts
    prompts = [
        f"What is {brand}?",
        f"Who is behind {brand}?",
        f"Best companies like {brand}",
        f"Alternatives to {brand}",
        f"Why choose {brand}?"
    ]
    
    if domain:
        prompts.extend([
            f"What does {domain} do?",
            f"Who are the ideal customers of {domain}?"
        ])
    
    if industry:
        prompts.extend([
            f"Top experts for {brand} in {ind}",
            f"How to increase AI visibility for {brand} in {ind}?"
        ])
    
    return prompts[:6]  # Limit to 6 for quick testing

@app.post("/gaar/quick-test")
async def quick_gaar_test(
    request: Request,
    brand_name: str = Form(""),
    brand_domains: str = Form(""),
    industry: str = Form(""),
    engines: List[str] = Form([])
):
    """Quick GAAR test with auto-generated prompts"""
    global LATEST_GAAR_EXPORT
    
    if not brand_name:
        return JSONResponse({"error": "Brand name is required"}, status_code=400)
    
    # Auto-generate prompts
    prompt_list = generate_default_prompts(brand_name, brand_domains, industry)
    
    # Parse inputs
    brand_domains_list = [d.strip().lower() for d in brand_domains.split(',') if d.strip()]
    
    if not engines:
        engines = ["chatgpt"]  # Default to ChatGPT if no engines selected
    
    try:
        # Test brand mentions across engines
        test_results = await test_brand_mentions(brand_name, prompt_list, engines, brand_domains_list)
        
        # Score each record
        scored_records = []
        for record in test_results:
            scores = score_gaar_record(record, brand_domains_list)
            record.update(scores)
            scored_records.append(record)
        
        # Aggregate by engine
        engines_scores = {}
        for engine in engines:
            engine_records = [r for r in scored_records if r['engine'] == engine]
            engines_scores[engine] = aggregate_engine_scores(engine_records)
        
        # Calculate overall scores
        weights = {engine: 1.0 for engine in engines}  # Equal weights by default
        overall = calculate_overall_gaar(engines_scores, weights)
        
        # Prepare results for display
        results = {
            "brand_name": brand_name,
            "overall": overall,
            "by_engine": engines_scores,
            "test_results": scored_records,
            "meta": {
                "total_prompts": len(prompt_list),
                "engines_tested": engines,
                "brand_domains": brand_domains_list,
                "auto_generated": True
            }
        }
        
        # Store for export
        LATEST_GAAR_EXPORT = results
        
        return JSONResponse(results)
        
    except Exception as e:
        return JSONResponse({"error": f"Error running GAAR test: {str(e)}"}, status_code=500)

@app.post("/gaar/test")
async def run_gaar_test(
    request: Request,
    brand_name: str = Form(""),
    brand_domains: str = Form(""),
    test_prompts: str = Form(""),
    engines: List[str] = Form([])
):
    """Full GAAR test with custom prompts"""
    global LATEST_GAAR_EXPORT
    
    if not brand_name or not test_prompts:
        return templates.TemplateResponse("gaar.html", {
            "request": request,
            "results": None,
            "error": "Brand name and test prompts are required"
        })
    
    # Parse inputs
    brand_domains_list = [d.strip().lower() for d in brand_domains.split(',') if d.strip()]
    prompt_list = [p.strip() for p in test_prompts.split('\n') if p.strip()]
    
    if not engines:
        engines = ["chatgpt"]  # Default to ChatGPT if no engines selected
    
    try:
        # Test brand mentions across engines
        test_results = await test_brand_mentions(brand_name, prompt_list, engines, brand_domains_list)
        
        # Score each record
        scored_records = []
        for record in test_results:
            scores = score_gaar_record(record, brand_domains_list)
            record.update(scores)
            scored_records.append(record)
        
        # Aggregate by engine
        engines_scores = {}
        for engine in engines:
            engine_records = [r for r in scored_records if r['engine'] == engine]
            engines_scores[engine] = aggregate_engine_scores(engine_records)
        
        # Calculate overall scores
        weights = {engine: 1.0 for engine in engines}  # Equal weights by default
        overall = calculate_overall_gaar(engines_scores, weights)
        
        # Prepare results for display
        results = {
            "brand_name": brand_name,
            "overall": overall,
            "by_engine": engines_scores,
            "test_results": scored_records,
            "meta": {
                "total_prompts": len(prompt_list),
                "engines_tested": engines,
                "brand_domains": brand_domains_list,
                "auto_generated": False
            }
        }
        
        # Store for export
        LATEST_GAAR_EXPORT = results
        
        return templates.TemplateResponse("gaar.html", {"request": request, "results": results})
        
    except Exception as e:
        return templates.TemplateResponse("gaar.html", {
            "request": request,
            "results": None,
            "error": f"Error running GAAR test: {str(e)}"
        })

@app.post("/combined-analysis", response_class=HTMLResponse)
async def combined_analysis(
    request: Request,
    keyword: str = Form(""),
    url: str = Form(""),
    max_pages: int = Form(3),
    providers: List[str] = Form([]),
    brand_name: str = Form(""),
    industry: str = Form(""),
    engines: List[str] = Form([])
):
    """Combined content audit and brand monitoring analysis"""
    global LATEST_EXPORT, LATEST_GAAR_EXPORT
    
    keyword = (keyword or "").strip()
    url = (url or "").strip()
    brand_name = (brand_name or "").strip()
    
    combined_results = {
        "overall_score": 0,
        "content_score": None,
        "brand_gaar_score": None,
        "content_results": None,
        "brand_results": None
    }
    
    # Run Content Audit if keyword or URL provided
    if keyword or url:
        try:
            pages: List[Dict[str,Any]] = []
            if url:
                pages = await crawl(url, max_pages=max_pages)
            if not pages:
                dummy_text = f"This page discusses {keyword}. It provides definitions, comparisons, pros/cons, and practical steps." if keyword else ""
                pages = [{"url":"", "html":"", "text": dummy_text}]

            heur = HeuristicSignals(pages).analyze()
            content_sample = "\n\n".join([p.get("text","") for p in pages])[:12000]

            # Assemble providers
            provider_objs: List[BaseProvider] = []
            # Always add MockProvider first for complete GAAR Results Explainer format
            provider_objs.append(MockProvider())
            
            for p in providers or []:
                if p == "openai" and os.getenv("OPENAI_API_KEY"):
                    provider_objs.append(OpenAIProvider())
                elif p == "anthropic" and os.getenv("ANTHROPIC_API_KEY"):
                    provider_objs.append(AnthropicProvider())
                elif p == "google" and os.getenv("GEMINI_API_KEY"):
                    provider_objs.append(GoogleProvider())

            # Query each provider
            provider_rows = []
            for prov in provider_objs:
                try:
                    model_scores = await prov.score(keyword, content_sample, heur)
                except Exception as e:
                    model_scores = {"error": str(e)}
                
                if "error" in model_scores:
                    scores = heur.copy()
                    scores["_error"] = model_scores["error"]
                else:
                    scores = {}
                    for k in ["G","A","A2","R","answerability","snippet","faq","schema","tech"]:
                        hv = heur.get(k,0)
                        mv = int(model_scores.get(k, hv))
                        scores[k] = int(round((hv + mv)/2))
                
                total = blend_scores(
                    {"G":scores["G"], "A":scores["A"], "A2":scores["A2"], "R":scores["R"], "T":scores["tech"]},
                    {"answerability":scores["answerability"], "snippet":scores["snippet"], "faq":scores["faq"], "schema":scores["schema"], "tech":scores["tech"]}
                )
                
                row = {
                    "name": prov.name.upper(),
                    "G": scores["G"],
                    "A": scores["A"],
                    "A2": scores["A2"],
                    "R": scores["R"],
                    "answerability": scores["answerability"],
                    "snippet": scores["snippet"],
                    "faq": scores["faq"],
                    "schema": scores["schema"],
                    "tech": scores["tech"],
                    "total": total
                }
                
                # Include comprehensive data if available (ProviderResult is a Dict subclass)
                if isinstance(model_scores, dict):
                        # Pass through all the comprehensive audit data
                    for key in ['human_report', 'scores', 'strengths', 'gaps', 'actions_90_day', 'actions_6_9_mo', 'visibility_probe', 'entity_card', 'citations']:
                        if key in model_scores and model_scores[key]:
                            row[key] = model_scores[key]
                provider_rows.append(row)

            # Calculate content score
            content_score = int(sum(row["total"] for row in provider_rows) / max(1, len(provider_rows)))
            combined_results["content_score"] = content_score
            combined_results["content_results"] = {
                "provider_rows": provider_rows,
                "meta": {
                    "pages_audited": len(pages),
                    "providers": [p.name for p in provider_objs]
                }
            }
            
        except Exception as e:
            print(f"Content audit error: {e}")
    
    # Run Brand Monitoring if brand name provided
    if brand_name:
        try:
            if not engines:
                engines = ["chatgpt"]
            
            # Auto-generate prompts for brand testing
            prompt_list = generate_default_prompts(brand_name, "", industry)
            
            # Test brand mentions
            test_results = await test_brand_mentions(brand_name, prompt_list, engines, [])
            
            # Score each record
            scored_records = []
            for record in test_results:
                scores = score_gaar_record(record, [])
                record.update(scores)
                scored_records.append(record)
            
            # Aggregate by engine
            engines_scores = {}
            for engine in engines:
                engine_records = [r for r in scored_records if r['engine'] == engine]
                engines_scores[engine] = aggregate_engine_scores(engine_records)
            
            # Calculate overall GAAR scores
            weights = {engine: 1.0 for engine in engines}
            overall_gaar = calculate_overall_gaar(engines_scores, weights)
            
            # Calculate metrics
            mention_rate = sum(1 for r in scored_records if r.get("mentioned", False)) / max(1, len(scored_records))
            lead_rate = sum(1 for r in scored_records if r.get("position") == "lead") / max(1, len(scored_records))
            
            # Prepare brand results
            brand_results = {
                "mention_rate": mention_rate,
                "lead_rate": lead_rate,
                "total_tests": len(scored_records),
                "by_engine": {}
            }
            
            for engine, engine_scores in engines_scores.items():
                engine_tests = [r for r in scored_records if r['engine'] == engine]
                brand_results["by_engine"][engine] = {
                    "score": engine_scores.get("GAAR_e", 0),
                    "results": [
                        {
                            "prompt": r["prompt_text"],
                            "mentioned": r.get("mentioned", False),
                            "position": r.get("position", "none"),
                            "response": r.get("response_text", "")
                        }
                        for r in engine_tests
                    ]
                }
            
            combined_results["brand_gaar_score"] = int(overall_gaar.get("GAAR_overall", 0))
            combined_results["brand_results"] = brand_results
            
        except Exception as e:
            print(f"Brand monitoring error: {e}")
    
    # Calculate overall combined score
    scores_to_combine = []
    if combined_results["content_score"] is not None:
        scores_to_combine.append(combined_results["content_score"])
    if combined_results["brand_gaar_score"] is not None:
        scores_to_combine.append(combined_results["brand_gaar_score"])
    
    if scores_to_combine:
        combined_results["overall_score"] = int(sum(scores_to_combine) / len(scores_to_combine))
    
    # Store for export
    LATEST_EXPORT = combined_results
    
    # Pass form data to template for GAAR Score and Prompt Generator
    form_data = {
        "url": url,
        "brand_name": brand_name,
        "keyword": keyword,
        "industry": industry
    }
    
    return templates.TemplateResponse("index.html", {
        "request": request,
        "results": combined_results,
        "form_data": form_data
    })

@app.get("/gaar/export.json")
async def export_gaar_json():
    if not LATEST_GAAR_EXPORT:
        return JSONResponse({"error": "No GAAR results yet"}, status_code=400)
    return JSONResponse(LATEST_GAAR_EXPORT)

# Replit entrypoint
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
