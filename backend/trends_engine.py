"""
Trends Analysis and Alert Generation Engine
Computes WoW deltas and generates alerts for significant changes
"""
from datetime import datetime, timedelta
from typing import Dict, List, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from backend import models


def get_wow_trends(db: Session) -> Dict[str, Any]:
    """Calculate week-over-week trends for key metrics"""
    now = datetime.utcnow()
    
    # Last 7 days
    last_week_start = now - timedelta(days=7)
    last_week_end = now
    
    # Previous 7 days
    prev_week_start = now - timedelta(days=14)
    prev_week_end = now - timedelta(days=7)
    
    trends = {
        "period": "7d_vs_previous_7d",
        "sentiment": {},
        "sov": {},
        "coverage": {}
    }
    
    # Get client brand
    client = db.query(models.Brand).filter(models.Brand.is_client == True).first()
    
    if client:
        # Sentiment trend
        last_week_sentiment = db.query(func.avg(models.Analysis.sentiment_score)).join(
            models.Answer
        ).join(models.Mention).filter(
            and_(
                models.Mention.brand_id == client.id,
                models.Answer.captured_at >= last_week_start,
                models.Answer.captured_at < last_week_end
            )
        ).scalar() or 0.0
        
        prev_week_sentiment = db.query(func.avg(models.Analysis.sentiment_score)).join(
            models.Answer
        ).join(models.Mention).filter(
            and_(
                models.Mention.brand_id == client.id,
                models.Answer.captured_at >= prev_week_start,
                models.Answer.captured_at < prev_week_end
            )
        ).scalar() or 0.0
        
        trends["sentiment"] = {
            "client_brand": client.name,
            "last_week": round(last_week_sentiment, 3),
            "prev_week": round(prev_week_sentiment, 3),
            "delta": round(last_week_sentiment - prev_week_sentiment, 3),
            "delta_pct": round((last_week_sentiment - prev_week_sentiment) / abs(prev_week_sentiment) * 100, 1) if prev_week_sentiment != 0 else 0
        }
        
        # SOV trend (simplified - count of mentions)
        last_week_mentions = db.query(func.count(models.Mention.id)).join(
            models.Answer
        ).filter(
            and_(
                models.Mention.brand_id == client.id,
                models.Answer.captured_at >= last_week_start,
                models.Answer.captured_at < last_week_end
            )
        ).scalar() or 0
        
        prev_week_mentions = db.query(func.count(models.Mention.id)).join(
            models.Answer
        ).filter(
            and_(
                models.Mention.brand_id == client.id,
                models.Answer.captured_at >= prev_week_start,
                models.Answer.captured_at < prev_week_end
            )
        ).scalar() or 0
        
        trends["sov"] = {
            "client_brand": client.name,
            "last_week_mentions": last_week_mentions,
            "prev_week_mentions": prev_week_mentions,
            "delta": last_week_mentions - prev_week_mentions,
            "delta_pct": round((last_week_mentions - prev_week_mentions) / prev_week_mentions * 100, 1) if prev_week_mentions > 0 else 0
        }
    
    # Coverage (prompt coverage)
    last_week_prompts = db.query(func.count(func.distinct(models.Answer.prompt_id))).filter(
        and_(
            models.Answer.captured_at >= last_week_start,
            models.Answer.captured_at < last_week_end
        )
    ).scalar() or 0
    
    prev_week_prompts = db.query(func.count(func.distinct(models.Answer.prompt_id))).filter(
        and_(
            models.Answer.captured_at >= prev_week_start,
            models.Answer.captured_at < prev_week_end
        )
    ).scalar() or 0
    
    trends["coverage"] = {
        "last_week_prompts": last_week_prompts,
        "prev_week_prompts": prev_week_prompts,
        "delta": last_week_prompts - prev_week_prompts
    }
    
    return trends


def generate_alerts(db: Session) -> List[Dict[str, Any]]:
    """Generate alerts based on trend analysis"""
    alerts = []
    now = datetime.utcnow()
    
    # Get client
    client = db.query(models.Brand).filter(models.Brand.is_client == True).first()
    if not client:
        return alerts
    
    # Get trends
    trends = get_wow_trends(db)
    
    # Alert 1: SOV Drop (>20%)
    if trends["sov"].get("delta_pct", 0) < -20:
        alert = models.Alert(
            alert_type="sov_drop",
            payload={
                "brand": client.name,
                "delta_pct": trends["sov"]["delta_pct"],
                "last_week": trends["sov"]["last_week_mentions"],
                "prev_week": trends["sov"]["prev_week_mentions"]
            },
            created_at=now
        )
        db.add(alert)
        alerts.append(alert)
    
    # Alert 2: Sentiment Dip (<-0.2)
    if trends["sentiment"].get("last_week", 0) < -0.2:
        alert = models.Alert(
            alert_type="sentiment_dip",
            payload={
                "brand": client.name,
                "sentiment_score": trends["sentiment"]["last_week"],
                "threshold": -0.2
            },
            created_at=now
        )
        db.add(alert)
        alerts.append(alert)
    
    # Alert 3: Visibility Gap (high priority prompts with no mentions)
    week_ago = now - timedelta(days=7)
    high_priority_prompts = db.query(models.Prompt).filter(
        and_(
            models.Prompt.active == True,
            models.Prompt.priority >= 8
        )
    ).all()
    
    for prompt in high_priority_prompts:
        # Check if client mentioned in answers for this prompt
        has_mention = db.query(models.Mention).join(
            models.Answer
        ).filter(
            and_(
                models.Answer.prompt_id == prompt.id,
                models.Mention.brand_id == client.id,
                models.Answer.captured_at >= week_ago
            )
        ).first()
        
        if not has_mention:
            alert = models.Alert(
                alert_type="visibility_gap",
                payload={
                    "brand": client.name,
                    "prompt_id": prompt.id,
                    "prompt_topic": prompt.topic,
                    "priority": prompt.priority
                },
                created_at=now
            )
            db.add(alert)
            alerts.append(alert)
    
    # Alert 4: Misrepresentation flags
    recent_misreps = db.query(models.Analysis).join(
        models.Answer
    ).join(models.Mention).filter(
        and_(
            models.Analysis.misrep_flag == True,
            models.Mention.brand_id == client.id,
            models.Answer.captured_at >= week_ago
        )
    ).all()
    
    for misrep in recent_misreps:
        alert = models.Alert(
            alert_type="misrep",
            payload={
                "brand": client.name,
                "answer_id": misrep.answer_id,
                "notes": misrep.misrep_notes
            },
            created_at=now
        )
        db.add(alert)
        alerts.append(alert)
    
    db.commit()
    return alerts
