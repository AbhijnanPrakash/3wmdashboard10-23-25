"""
REST API routes for GAAR Intelligence Platform
"""
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_

from backend.database import get_db
from backend import models
from backend import ai_analyzer
from backend import sov_calculator
from backend import trends_engine

router = APIRouter(prefix="/api")


# Pydantic models for requests/responses
class IngestRequest(BaseModel):
    engine: str
    prompt_id: int
    answer_text: str
    captured_at: Optional[datetime] = None


class AnalysisResponse(BaseModel):
    id: int
    answer_id: int
    sentiment_score: float
    sentiment_label: str
    sentiment_rationale: Optional[str]
    misrep_flag: bool
    misrep_notes: Optional[str]
    mentions: List[dict]


@router.post("/analyze/{answer_id}")
async def analyze_answer_endpoint(answer_id: int, client_brand: str = ""):
    """Analyze a specific answer for sentiment and entity extraction"""
    with get_db() as db:
        # Get the answer
        answer = db.query(models.Answer).filter(models.Answer.id == answer_id).first()
        if not answer:
            raise HTTPException(status_code=404, detail="Answer not found")
        
        # Check if already analyzed
        existing = db.query(models.Analysis).filter(
            models.Analysis.answer_id == answer_id
        ).first()
        if existing:
            return {"message": "Already analyzed", "analysis_id": existing.id}
        
        # Get client brand
        if not client_brand:
            client = db.query(models.Brand).filter(models.Brand.is_client == True).first()
            client_brand = client.name if client else "Unknown"
        
        # Get known competitors
        competitors = db.query(models.Brand).filter(
            models.Brand.is_client == False
        ).all()
        competitor_names = [c.name for c in competitors]
        
        # Analyze the answer
        result = ai_analyzer.analyze_answer(
            answer_text=answer.answer_text,
            client_brand=client_brand,
            competitor_hints=competitor_names
        )
        
        # Store analysis
        analysis = models.Analysis(
            answer_id=answer_id,
            sentiment_score=result.get("sentiment_score", 0.0),
            sentiment_label=result.get("sentiment_label", "neutral"),
            sentiment_rationale=result.get("sentiment_rationale"),
            misrep_flag=result.get("misrep_flag", False),
            misrep_notes=result.get("misrep_notes")
        )
        db.add(analysis)
        db.flush()
        
        # Store mentions
        for mention_data in result.get("mentions", []):
            # Get or create brand
            brand = db.query(models.Brand).filter(
                models.Brand.name == mention_data["brand"]
            ).first()
            if not brand:
                brand = models.Brand(
                    name=mention_data["brand"],
                    is_client=(mention_data["brand"].lower() == client_brand.lower())
                )
                db.add(brand)
                db.flush()
            
            # Create mention
            mention = models.Mention(
                answer_id=answer_id,
                brand_id=brand.id,
                mention_type=mention_data.get("mention_type", "direct"),
                confidence=mention_data.get("confidence", 1.0),
                position=mention_data.get("position")
            )
            db.add(mention)
        
        # Store new competitors
        for comp_data in result.get("new_competitors", []):
            existing_brand = db.query(models.Brand).filter(
                models.Brand.name == comp_data["brand"]
            ).first()
            if not existing_brand:
                new_brand = models.Brand(
                    name=comp_data["brand"],
                    is_client=False
                )
                db.add(new_brand)
        
        db.commit()
        
        return {
            "analysis_id": analysis.id,
            "answer_id": answer_id,
            "sentiment": {
                "score": analysis.sentiment_score,
                "label": analysis.sentiment_label,
                "rationale": analysis.sentiment_rationale
            },
            "mentions_found": len(result.get("mentions", [])),
            "new_competitors_found": len(result.get("new_competitors", []))
        }


@router.get("/sov")
async def get_share_of_voice(
    window: str = "7d",
    engines: Optional[str] = None,
    client_brand: Optional[str] = None
):
    """Get Share-of-Voice metrics across brands and engines"""
    with get_db() as db:
        return sov_calculator.calculate_sov(
            db=db,
            window=window,
            engines=engines.split(",") if engines else None,
            client_brand=client_brand
        )


@router.get("/trends")
async def get_trends():
    """Get week-over-week trend deltas"""
    with get_db() as db:
        return trends_engine.get_wow_trends(db)


@router.get("/alerts")
async def get_alerts(resolved: bool = False):
    """Get latest alerts"""
    with get_db() as db:
        query = db.query(models.Alert)
        if not resolved:
            query = query.filter(models.Alert.resolved == False)
        
        alerts = query.order_by(models.Alert.created_at.desc()).limit(50).all()
        
        return [{
            "id": a.id,
            "type": a.alert_type,
            "payload": a.payload,
            "created_at": a.created_at.isoformat(),
            "resolved": a.resolved
        } for a in alerts]


@router.post("/ingest")
async def ingest_answer(request: IngestRequest):
    """Ingest a new answer and trigger analysis"""
    with get_db() as db:
        # Get engine
        engine = db.query(models.Engine).filter(
            models.Engine.name == request.engine
        ).first()
        if not engine:
            raise HTTPException(status_code=404, detail=f"Engine '{request.engine}' not found")
        
        # Create answer
        answer = models.Answer(
            engine_id=engine.id,
            prompt_id=request.prompt_id,
            answer_text=request.answer_text,
            captured_at=request.captured_at or datetime.utcnow()
        )
        db.add(answer)
        db.commit()
        db.refresh(answer)
        
        # Trigger analysis (call analyze endpoint internally)
        from fastapi import BackgroundTasks
        # Note: In production, use a proper background task queue
        # For now, we'll return the answer_id for manual analysis
        
        return {
            "answer_id": answer.id,
            "message": "Answer ingested successfully",
            "next_step": f"Call POST /api/analyze/{answer.id} to analyze"
        }


@router.get("/topics")
async def get_topics_heatmap():
    """Get topic coverage heatmap data"""
    with get_db() as db:
        # Get all prompts with answer stats
        prompts = db.query(models.Prompt).filter(models.Prompt.active == True).all()
        
        heatmap_data = []
        for prompt in prompts:
            # Count answers in last 7 days
            week_ago = datetime.utcnow() - timedelta(days=7)
            recent_count = db.query(models.Answer).filter(
                and_(
                    models.Answer.prompt_id == prompt.id,
                    models.Answer.captured_at >= week_ago
                )
            ).count()
            
            # Get last answer timestamp
            last_answer = db.query(models.Answer).filter(
                models.Answer.prompt_id == prompt.id
            ).order_by(models.Answer.captured_at.desc()).first()
            
            heatmap_data.append({
                "prompt_id": prompt.id,
                "topic": prompt.topic,
                "priority": prompt.priority,
                "recent_answers": recent_count,
                "last_seen": last_answer.captured_at.isoformat() if last_answer else None,
                "freshness_days": (datetime.utcnow() - last_answer.captured_at).days if last_answer else 999
            })
        
        return {"heatmap": heatmap_data}
