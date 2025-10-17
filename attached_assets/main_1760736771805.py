
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime, timedelta
from typing import List, Optional, Dict

from db.models import init_db, SessionLocal, Engine, Brand, Prompt, Answer, Analysis, Mention, SocialMention, Alert
from analysis.analyzer import analyze_text
from connectors.perplexity import ask as pplx_ask
from connectors.reddit import search_brand as reddit_search
from connectors.gplaces import place_reviews

app = FastAPI(title="GAAR Intelligence API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
init_db()

class IngestAIReq(BaseModel):
    engine: str = "perplexity"
    prompts: List[str]
    topic: Optional[str] = None
    client_brand: str
    competitor_hints: List[str] = []

class IngestSocialReq(BaseModel):
    brand: str
    limit: int = 25
    place_id: Optional[str] = None

@app.post("/api/ingest/ai")
async def ingest_ai(body: IngestAIReq):
    db = SessionLocal()
    engine = db.query(Engine).filter_by(name=body.engine).first()
    if not engine:
        engine = Engine(name=body.engine)
        db.add(engine); db.commit(); db.refresh(engine)
    brand = db.query(Brand).filter_by(name=body.client_brand).first()
    if not brand:
        brand = Brand(name=body.client_brand, is_client=True)
        db.add(brand); db.commit(); db.refresh(brand)

    created_ids = []
    for ptxt in body.prompts:
        prompt = Prompt(topic=body.topic or "general", prompt_text=ptxt, priority=7, active=True)
        db.add(prompt); db.commit(); db.refresh(prompt)

        resp = await pplx_ask(ptxt)
        ans = Answer(engine_id=engine.id, prompt_id=prompt.id, answer_text=resp["answer"], citations=resp.get("citations"))
        db.add(ans); db.commit(); db.refresh(ans)

        result = analyze_text(ans.answer_text, body.client_brand, body.competitor_hints)
        anal = Analysis(
            answer_id=ans.id,
            sentiment_score=result["sentiment_score"],
            sentiment_label=result["sentiment_label"],
            sentiment_rationale=result["sentiment_rationale"],
            misrep_flag=result["misrep_flag"],
            misrep_notes=result.get("misrep_notes",""),
            raw=result,
        )
        db.add(anal); db.commit(); db.refresh(anal)

        for m in result.get("mentions", []):
            b = db.query(Brand).filter_by(name=m["brand"]).first()
            if not b:
                b = Brand(name=m["brand"], is_client=(m["brand"].lower()==body.client_brand.lower()))
                db.add(b); db.commit(); db.refresh(b)
            db.add(Mention(answer_id=ans.id, brand_id=b.id, mention_type=m["mention_type"], confidence=m["confidence"], position=m.get("position")))
        db.commit()
        created_ids.append(ans.id)

    return {"ingested_answer_ids": created_ids}

@app.post("/api/ingest/social")
async def ingest_social(body: IngestSocialReq):
    db = SessionLocal()
    brand = db.query(Brand).filter_by(name=body.brand).first()
    if not brand:
        brand = Brand(name=body.brand, is_client=True)
        db.add(brand); db.commit(); db.refresh(brand)

    rjson = await reddit_search(body.brand, limit=body.limit)
    items = 0
    for child in rjson.get("data",{}).get("children",[]):
        d = child.get("data",{})
        txt = d.get("selftext") or d.get("body") or d.get("title") or ""
        if not txt: continue
        sm = SocialMention(
            brand_id=brand.id,
            platform="reddit",
            source_id=d.get("id"),
            text=txt,
            url="https://reddit.com"+d.get("permalink",""),
            created_at=datetime.utcfromtimestamp(d.get("created_utc", datetime.utcnow().timestamp())),
            meta={"subreddit": d.get("subreddit"), "score": d.get("score")}
        )
        db.add(sm); items += 1
    db.commit()

    if body.place_id:
        gpr = await place_reviews(body.place_id, max_reviews=50)
        for r in gpr.get("reviews", []):
            sm = SocialMention(
                brand_id=brand.id, platform="gplaces",
                source_id=str(r.get("time")), text=r.get("text",""),
                url=None,
                created_at=datetime.utcfromtimestamp(r.get("time", int(datetime.utcnow().timestamp()))),
                meta={"rating": r.get("rating"), "author": r.get("author_name")}
            )
            db.add(sm)
        db.commit()

    return {"status":"ok"}

@app.get("/api/perception")
def perception(brand: str, window: str = "7d"):
    db = SessionLocal()
    days = int(window.rstrip("d"))
    since = datetime.utcnow() - timedelta(days=days)
    q = db.query(SocialMention).join(Brand).filter(Brand.name==brand, SocialMention.created_at>=since).all()
    if not q:
        return {"brand": brand, "count": 0, "avg_sentiment": None, "items":[]}
    texts = [sm.text[:2000] for sm in q]
    combined = "\n\n---\n\n".join(texts)[:12000]
    result = analyze_text(combined, brand, [])
    return {
        "brand": brand,
        "count": len(q),
        "avg_sentiment": result["sentiment_score"],
        "label": result["sentiment_label"],
        "rationale": result["sentiment_rationale"],
    }

@app.get("/api/sov")
def sov(brand: str, window: str = "7d"):
    db = SessionLocal()
    days = int(window.rstrip("d"))
    since = datetime.utcnow() - timedelta(days=days)
    mentions = db.query(Mention, Brand.name).join(Brand).join(Answer).filter(Answer.captured_at>=since).all()
    if not mentions:
        return {"window": window, "brands": {}}
    counts: Dict[str, float] = {}
    for m, bname in mentions:
        weight = 1.0 if m.mention_type=="direct" else 0.6
        counts[bname] = counts.get(bname, 0.0) + weight
    total = sum(counts.values()) or 1.0
    share = {k: round(v/total, 4) for k,v in counts.items()}
    return {"window": window, "share": share, "total_weighted_mentions": total}

@app.get("/api/alerts")
def alerts():
    db = SessionLocal()
    rows = db.query(Alert).order_by(Alert.created_at.desc()).limit(50).all()
    return [{"type":r.alert_type, "created_at":r.created_at.isoformat(), "payload":r.payload} for r in rows]
