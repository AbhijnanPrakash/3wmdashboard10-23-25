"""
Share-of-Voice Calculator
Calculates brand mention shares across AI engines with weighted scoring
"""
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_
from backend import models


def calculate_sov(
    db: Session,
    window: str = "7d",
    engines: Optional[List[str]] = None,
    client_brand: Optional[str] = None
) -> Dict[str, Any]:
    """
    Calculate Share-of-Voice for brands across engines.
    
    Direct mentions get weight 1.0, implicit mentions get weight 0.6
    """
    # Parse window
    days = int(window.replace("d", ""))
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Build query
    query = db.query(models.Mention).join(models.Answer).join(models.Brand)
    query = query.filter(models.Answer.captured_at >= start_date)
    
    if engines:
        query = query.join(models.Engine).filter(models.Engine.name.in_(engines))
    
    mentions = query.all()
    
    # Calculate weighted scores
    brand_scores: Dict[str, Dict] = {}
    total_weight = 0.0
    
    for mention in mentions:
        brand_name = mention.brand.name
        weight = 1.0 if mention.mention_type == "direct" else 0.6
        weight *= mention.confidence
        
        if brand_name not in brand_scores:
            brand_scores[brand_name] = {
                "count": 0,
                "weighted": 0.0,
                "by_engine": {},
                "is_client": mention.brand.is_client
            }
        
        brand_scores[brand_name]["count"] += 1
        brand_scores[brand_name]["weighted"] += weight
        total_weight += weight
        
        # Track by engine
        engine_name = mention.answer.engine.name
        if engine_name not in brand_scores[brand_name]["by_engine"]:
            brand_scores[brand_name]["by_engine"][engine_name] = {
                "count": 0,
                "weighted": 0.0
            }
        brand_scores[brand_name]["by_engine"][engine_name]["count"] += 1
        brand_scores[brand_name]["by_engine"][engine_name]["weighted"] += weight
    
    # Calculate shares (as percentages)
    for brand_name in brand_scores:
        if total_weight > 0:
            brand_scores[brand_name]["share_pct"] = (
                brand_scores[brand_name]["weighted"] / total_weight * 100
            )
        else:
            brand_scores[brand_name]["share_pct"] = 0.0
    
    # Sort by share descending
    sorted_brands = sorted(
        brand_scores.items(),
        key=lambda x: x[1]["weighted"],
        reverse=True
    )
    
    return {
        "window": window,
        "engines": engines or "all",
        "total_mentions": len(mentions),
        "total_weight": total_weight,
        "brands": dict(sorted_brands[:20])  # Top 20 brands
    }


def get_client_sov_trend(db: Session, client_brand_id: int, days: int = 30) -> List[Dict]:
    """Get daily SOV trend for client brand"""
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)
    
    daily_data = []
    
    for i in range(days):
        day_start = start_date + timedelta(days=i)
        day_end = day_start + timedelta(days=1)
        
        # Get mentions for this day
        mentions = db.query(models.Mention).join(models.Answer).filter(
            and_(
                models.Mention.brand_id == client_brand_id,
                models.Answer.captured_at >= day_start,
                models.Answer.captured_at < day_end
            )
        ).all()
        
        # Calculate weighted score
        weight = sum(
            (1.0 if m.mention_type == "direct" else 0.6) * m.confidence
            for m in mentions
        )
        
        daily_data.append({
            "date": day_start.strftime("%Y-%m-%d"),
            "mentions": len(mentions),
            "weighted_score": weight
        })
    
    return daily_data
