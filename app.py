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
  <title>GAAR™ Phase 1 — AI Search Visibility Dashboard</title>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap" rel="stylesheet"/>
  <style>
    :root { --bg:#0b1020; --card:#111836; --ink:#eef1ff; --muted:#a7b0d6; --accent:#7c9bff; --ok:#31d0aa; --warn:#ffb020; --bad:#ff6b6b; }
    body { margin:0; font-family:Inter,system-ui,Segoe UI,Roboto; background:var(--bg); color:var(--ink); }
    .wrap { max-width:1100px; margin:0 auto; padding:32px; }
    .card { background:linear-gradient(180deg, #111a3a 0%, #10142d 100%); border:1px solid #1d254d; border-radius:16px; padding:20px; box-shadow:0 10px 30px rgba(0,0,0,0.35); }
    h1 { font-size:28px; margin:0 0 6px; }
    .sub { color:var(--muted); margin-bottom:18px; }
    label { display:block; font-weight:600; margin:14px 0 6px; }
    input[type=text], input[type=number], select, textarea { width:100%; padding:12px 14px; border-radius:12px; border:1px solid #263163; background:#0f1430; color:var(--ink); }
    .row { display:grid; grid-template-columns: 1fr 1fr; gap:16px; }
    .providers { display:flex; gap:16px; flex-wrap:wrap; margin:10px 0; }
    .chip { display:flex; align-items:center; gap:8px; padding:8px 12px; border-radius:999px; border:1px solid #263163; background:#0f1430; }
    .actions { display:flex; gap:12px; margin-top:16px; }
    .btn { background:var(--accent); color:#0b1020; font-weight:700; padding:12px 16px; border:none; border-radius:12px; cursor:pointer; }
    .btn.alt { background:#1a244d; color:var(--ink); }
    table { width:100%; border-collapse:collapse; margin-top:20px; }
    th, td { padding:10px; border-bottom:1px solid #223066; text-align:left; font-size:14px; }
    .score { font-weight:700; }
    .tag { padding:2px 8px; border-radius:8px; font-size:12px; }
    .ok { background:rgba(49,208,170,0.15); color:#31d0aa; }
    .warn { background:rgba(255,176,32,0.15); color:#ffb020; }
    .bad { background:rgba(255,107,107,0.15); color:#ff6b6b; }
    .note { color:var(--muted); font-size:13px; }
    .grid { display:grid; grid-template-columns: repeat(3, 1fr); gap:16px; }
    .kpi { background:#0f1430; border:1px solid #263163; border-radius:12px; padding:16px; text-align:center; }
    .kpi h3 { margin:0; font-size:14px; color:var(--muted); }
    .kpi .val { font-size:28px; font-weight:800; margin-top:6px; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h1>GAAR™ Phase 1 — AI Search Visibility Dashboard</h1>
      <div class="sub">Enter a target keyword and/or a website. We'll crawl a few pages, run GAAR Phase 1 heuristics, query selected LLMs, and compute your AI Search Visibility Score (0–100).</div>
      <form method="post" action="/audit">
        <div class="row">
          <div>
            <label>Target Keyword</label>
            <input type="text" name="keyword" placeholder="e.g., best running shoes for flat feet" />
          </div>
          <div>
            <label>Website URL (optional)</label>
            <input type="text" name="url" placeholder="https://example.com" />
          </div>
        </div>
        <div class="row">
          <div>
            <label>Max pages to crawl (same domain)</label>
            <input type="number" name="max_pages" min="1" max="15" value="3" />
          </div>
          <div>
            <label>LLM Providers</label>
            <div class="providers">
              <label class="chip"><input type="checkbox" name="providers" value="openai" checked> OpenAI</label>
              <label class="chip"><input type="checkbox" name="providers" value="anthropic"> Anthropic</label>
              <label class="chip"><input type="checkbox" name="providers" value="google"> Google</label>
              <label class="chip"><input type="checkbox" name="providers" value="mock" checked> Mock (no API key needed)</label>
            </div>
          </div>
        </div>
        <div class="actions">
          <button class="btn" type="submit">Run Audit</button>
          <a class="btn alt" href="/">Reset</a>
        </div>
      </form>
    </div>

    {% if results %}
    <div class="card" style="margin-top:16px;">
      <h2>Results</h2>
      <div class="grid">
        <div class="kpi">
          <h3>Overall Visibility</h3>
          <div class="val">{{ results.overall_score }}</div>
        </div>
        <div class="kpi">
          <h3>Pages Audited</h3>
          <div class="val">{{ results.meta.pages_audited }}</div>
        </div>
        <div class="kpi">
          <h3>Providers</h3>
          <div class="val">{{ results.meta.providers|join(", ") }}</div>
        </div>
      </div>

      <h3 style="margin-top:18px;">Provider Comparison</h3>
      <table>
        <tr>
          <th>Provider</th>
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
        {% for row in results.provider_rows %}
        <tr>
          <td>{{ row.name }}</td>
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
        {% endfor %}
      </table>

      <div class="actions">
        <a class="btn alt" href="/export.json">Download JSON</a>
        <a class="btn alt" href="/export.csv">Download CSV</a>
      </div>
      <p class="note">Scoring is 0–100 per metric. Overall = weighted blend of GAAR and AI Visibility dimensions. Adjust weights in code as needed.</p>
    </div>
    {% endif %}

    <div class="card" style="margin-top:16px;">
      <h3>About GAAR™ Phase 1</h3>
      <p class="note">Phase 1 focuses on on-page content readiness and credibility signals necessary for generative engines to extract high‑quality answers. Dimensions here are customized for demonstration and include Governance (G), Authority/Expertise (A), Accuracy & Evidence (A2), and Readiness/Structure (R), along with AI‑oriented metrics like Answerability and Snippet/PAA readiness.</p>
    </div>
  </div>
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
PROMPT_TEMPLATE = (
    "You are an SEO + Generative Engine evaluator. Given a target keyword and extracted site text, "
    "score each dimension 0-100: G (Governance), A (Authority/Expertise), A2 (Accuracy/Evidence), R (Readiness/Structure), "
    "Answerability, Snippet Readiness, FAQ/PAA Coverage, Schema/Structure, Technical Hygiene. "
    "Return a compact JSON object with those keys only. Be strict, avoid inflation.\n\n"
    "Keyword: {keyword}\n\n"
    "Site excerpt (may be truncated):\n{content}\n"
)

class ProviderResult(Dict[str, Any]):
    pass

class BaseProvider:
    name = "base"
    async def score(self, keyword: str, content_sample: str, heuristics: Dict[str,int]) -> ProviderResult:
        raise NotImplementedError

class MockProvider(BaseProvider):
    name = "mock"
    async def score(self, keyword: str, content_sample: str, heuristics: Dict[str,int]) -> ProviderResult:
        # Take heuristics as baseline and add small jitter to mimic a model view
        import random
        def jitter(v, spread=6):
            return max(0, min(100, int(round(v + random.uniform(-spread, spread)))))
        return ProviderResult({
            "G": jitter(heuristics["G"]),
            "A": jitter(heuristics["A"]),
            "A2": jitter(heuristics["A2"]),
            "R": jitter(heuristics["R"]),
            "answerability": jitter(heuristics["answerability"]),
            "snippet": jitter(heuristics["snippet"]),
            "faq": jitter(heuristics["faq"]),
            "schema": jitter(heuristics["schema"]),
            "tech": jitter(heuristics["tech"]),
        })

class OpenAIProvider(BaseProvider):
    name = "openai"
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    async def score(self, keyword: str, content_sample: str, heuristics: Dict[str,int]) -> ProviderResult:
        if not self.api_key:
            return ProviderResult({"error": "OPENAI_API_KEY not set"})
        prompt = PROMPT_TEMPLATE.format(keyword=keyword, content=content_sample[:6000])
        # Minimal, robust call using legacy chat.completions for broad compatibility
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type":"application/json"}
        payload = {
            "model": self.model,
            "messages": [
                {"role":"system", "content":"You output strict JSON only."},
                {"role":"user", "content": prompt}
            ],
            "temperature": 0.2,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(url, headers=headers, json=payload)
            data = r.json()
        try:
            content = data["choices"][0]["message"]["content"]
            if content:
                content = content.strip()
                obj = json.loads(content)
                return ProviderResult(obj)
            else:
                return ProviderResult({"error": "Empty response content"})
        except Exception:
            return ProviderResult({"error": f"Unexpected response: {str(data)[:200]}"})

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

# Replit entrypoint
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
