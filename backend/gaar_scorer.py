"""
GAAR™ Score Calculator

Implements the GAAR (GenAI Authority Rating) scoring formula:
- Per-engine scores based on Visibility, Sentiment, Citations, Freshness
- Weighted aggregation across engines
- Modifiers for Knowledge quality, Social Perception, and Brand Freshness
"""
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func, and_

from backend import models


# Engine weights (must sum to 1.0)
ENGINE_WEIGHTS = {
    "perplexity": 0.35,
    "google_ai": 0.30,
    "chatgpt": 0.25,
    "claude": 0.10
}


def calculate_visibility_score(brand: str, engine: str, answers: List[models.Answer]) -> float:
    """
    Calculate Visibility score (V_e) for a brand on a specific engine.
    
    V_e = (mentions / total_answers) × 100
    - Measures how often the brand appears in AI answers
    - Range: 0-100
    """
    if not answers:
        return 0.0
    
    total_answers = len(answers)
    mentions_count = 0
    
    for answer in answers:
        if answer.analysis and answer.analysis.mentions:
            for mention in answer.analysis.mentions:
                if mention.brand.name == brand:
                    mentions_count += 1
                    break
    
    visibility = (mentions_count / total_answers) * 100 if total_answers > 0 else 0.0
    return min(100.0, visibility)


def calculate_sentiment_score(brand: str, engine: str, answers: List[models.Answer]) -> float:
    """
    Calculate Sentiment score (S_e) for a brand on a specific engine.
    
    S_e = ((avg_sentiment + 1) / 2) × 100
    - Normalizes sentiment from [-1, 1] to [0, 100]
    - Only considers answers where brand is mentioned
    """
    brand_sentiments = []
    
    for answer in answers:
        if answer.analysis:
            has_brand = any(
                m.brand.name == brand 
                for m in answer.analysis.mentions
            )
            if has_brand:
                brand_sentiments.append(answer.analysis.sentiment_score)
    
    if not brand_sentiments:
        return 50.0
    
    avg_sentiment = sum(brand_sentiments) / len(brand_sentiments)
    normalized = ((avg_sentiment + 1) / 2) * 100
    return min(100.0, max(0.0, normalized))


def calculate_citations_score(brand: str, engine: str, answers: List[models.Answer]) -> float:
    """
    Calculate Citations score (C_e) for a brand on a specific engine.
    
    C_e = (answers_with_citations / total_brand_mentions) × 100
    - Measures how often the brand is mentioned with authoritative citations
    - Higher score = more credible mentions
    """
    brand_mentions = 0
    cited_mentions = 0
    
    for answer in answers:
        if not answer.analysis:
            continue
        
        has_brand = any(m.brand.name == brand for m in answer.analysis.mentions)
        if has_brand:
            brand_mentions += 1
            if answer.analysis.citations and len(answer.analysis.citations) > 0:
                cited_mentions += 1
    
    if brand_mentions == 0:
        return 0.0
    
    citation_rate = (cited_mentions / brand_mentions) * 100
    return min(100.0, citation_rate)


def calculate_freshness_score(brand: str, engine: str, answers: List[models.Answer]) -> float:
    """
    Calculate Freshness score (F_e) for a brand on a specific engine.
    
    F_e = max(0, 100 - (days_since_last_mention × 5))
    - Penalizes stale data
    - 0 days = 100, 7 days = 65, 14 days = 30, 20 days = 0
    """
    brand_answer_dates = []
    
    for answer in answers:
        if answer.analysis:
            has_brand = any(m.brand.name == brand for m in answer.analysis.mentions)
            if has_brand:
                brand_answer_dates.append(answer.captured_at)
    
    if not brand_answer_dates:
        return 0.0
    
    most_recent = max(brand_answer_dates)
    days_ago = (datetime.utcnow() - most_recent).days
    freshness = max(0, 100 - (days_ago * 5))
    return float(freshness)


def calculate_engine_score(
    brand: str,
    engine_name: str,
    answers: List[models.Answer]
) -> Dict[str, float]:
    """
    Calculate complete E_Score for a brand on a specific engine.
    
    E_Score = (0.4 × V_e) + (0.3 × S_e) + (0.2 × C_e) + (0.1 × F_e)
    
    Returns dict with individual metrics and composite score.
    """
    visibility = calculate_visibility_score(brand, engine_name, answers)
    sentiment = calculate_sentiment_score(brand, engine_name, answers)
    citations = calculate_citations_score(brand, engine_name, answers)
    freshness = calculate_freshness_score(brand, engine_name, answers)
    
    e_score = (
        0.4 * visibility +
        0.3 * sentiment +
        0.2 * citations +
        0.1 * freshness
    )
    
    return {
        "visibility": round(visibility, 2),
        "sentiment": round(sentiment, 2),
        "citations": round(citations, 2),
        "freshness": round(freshness, 2),
        "e_score": round(e_score, 2),
        "answer_count": len(answers)
    }


def calculate_k_factor(db: Session, brand: str, window_days: int = 7) -> float:
    """
    Calculate K factor (Knowledge/Citation Quality modifier).
    
    K = avg_citations_per_answer / 10
    - Higher K means better citation quality
    - Range: 0-1 (capped)
    """
    since = datetime.utcnow() - timedelta(days=window_days)
    
    brand_obj = db.query(models.Brand).filter_by(name=brand).first()
    if not brand_obj:
        return 0.0
    
    answers_with_brand = (
        db.query(models.Answer)
        .join(models.Analysis)
        .join(models.Mention)
        .filter(
            and_(
                models.Mention.brand_id == brand_obj.id,
                models.Answer.captured_at >= since
            )
        )
        .all()
    )
    
    if not answers_with_brand:
        return 0.0
    
    total_citations = sum(
        len(a.analysis.citations) if a.analysis and a.analysis.citations else 0
        for a in answers_with_brand
    )
    
    avg_citations = total_citations / len(answers_with_brand)
    k_factor = min(1.0, avg_citations / 10.0)
    return round(k_factor, 3)


def calculate_spm(db: Session, brand: str, window_days: int = 7) -> float:
    """
    Calculate SPM (Social Perception Modifier).
    
    SPM = avg_social_sentiment
    - Based on social media mentions (Reddit, Google Places)
    - Range: -1 to +1
    """
    since = datetime.utcnow() - timedelta(days=window_days)
    
    brand_obj = db.query(models.Brand).filter_by(name=brand).first()
    if not brand_obj:
        return 0.0
    
    social_mentions = (
        db.query(models.SocialMention)
        .filter(
            and_(
                models.SocialMention.brand_id == brand_obj.id,
                models.SocialMention.created_at >= since
            )
        )
        .all()
    )
    
    if not social_mentions:
        return 0.0
    
    combined_text = "\n".join([m.text[:500] for m in social_mentions[:10]])
    
    from backend import ai_analyzer
    result = ai_analyzer.analyze_answer(
        answer_text=combined_text,
        client_brand=brand,
        competitor_hints=[]
    )
    
    return result.get("sentiment_score", 0.0)


def calculate_tbf(db: Session, brand: str, window_days: int = 7) -> float:
    """
    Calculate TBF (Trust & Brand Freshness modifier).
    
    TBF = 1 if data is fresh (<7 days), else decay
    - Range: 0-1
    """
    since = datetime.utcnow() - timedelta(days=window_days)
    
    brand_obj = db.query(models.Brand).filter_by(name=brand).first()
    if not brand_obj:
        return 0.0
    
    recent_answer = (
        db.query(models.Answer)
        .join(models.Analysis)
        .join(models.Mention)
        .filter(
            and_(
                models.Mention.brand_id == brand_obj.id,
                models.Answer.captured_at >= since
            )
        )
        .order_by(models.Answer.captured_at.desc())
        .first()
    )
    
    if not recent_answer:
        return 0.0
    
    days_ago = (datetime.utcnow() - recent_answer.captured_at).days
    
    if days_ago <= 7:
        return 1.0
    elif days_ago <= 14:
        return 0.7
    elif days_ago <= 30:
        return 0.4
    else:
        return 0.1


def calculate_gaar_score(
    db: Session,
    brand: str,
    window_days: int = 7
) -> Dict[str, Any]:
    """
    Calculate complete GAAR™ score for a brand.
    
    Formula:
    1. Calculate E_Score for each engine
    2. GAAR_Base = Σ(weight_e × E_Score_e)
    3. Final_GAAR = GAAR_Base × (0.8 + 0.2×K) + (SPM×5) + (TBF×5)
    
    Returns complete breakdown with per-engine scores and modifiers.
    """
    since = datetime.utcnow() - timedelta(days=window_days)
    
    brand_obj = db.query(models.Brand).filter_by(name=brand).first()
    if not brand_obj:
        return {
            "error": f"Brand '{brand}' not found",
            "gaar_score": 0
        }
    
    per_engine = {}
    base_score = 0.0
    
    for engine_name, weight in ENGINE_WEIGHTS.items():
        engine = db.query(models.Engine).filter_by(name=engine_name).first()
        
        if not engine:
            per_engine[engine_name] = {
                "weight": weight,
                "visibility": 0,
                "sentiment": 0,
                "citations": 0,
                "freshness": 0,
                "e_score": 0,
                "answer_count": 0
            }
            continue
        
        answers = (
            db.query(models.Answer)
            .filter(
                and_(
                    models.Answer.engine_id == engine.id,
                    models.Answer.captured_at >= since
                )
            )
            .all()
        )
        
        engine_metrics = calculate_engine_score(brand, engine_name, answers)
        engine_metrics["weight"] = weight
        per_engine[engine_name] = engine_metrics
        
        base_score += weight * engine_metrics["e_score"]
    
    k_factor = calculate_k_factor(db, brand, window_days)
    spm = calculate_spm(db, brand, window_days)
    tbf = calculate_tbf(db, brand, window_days)
    
    k_modifier = base_score * (0.8 + 0.2 * k_factor)
    spm_modifier = spm * 5
    tbf_modifier = tbf * 5
    
    final_gaar = k_modifier + spm_modifier + tbf_modifier
    final_gaar = min(100.0, max(0.0, final_gaar))
    
    return {
        "brand": brand,
        "window_days": window_days,
        "gaar_score": round(final_gaar, 2),
        "breakdown": {
            "base_score": round(base_score, 2),
            "k_modifier": round(k_modifier, 2),
            "spm_modifier": round(spm_modifier, 2),
            "tbf_modifier": round(tbf_modifier, 2)
        },
        "modifiers": {
            "k_factor": round(k_factor, 3),
            "spm": round(spm, 3),
            "tbf": round(tbf, 3)
        },
        "per_engine": per_engine,
        "metrics": {
            "visibility": round(
                sum(e["visibility"] * e["weight"] for e in per_engine.values()), 2
            ),
            "sentiment": round(
                sum(e["sentiment"] * e["weight"] for e in per_engine.values()), 2
            ),
            "citations": round(
                sum(e["citations"] * e["weight"] for e in per_engine.values()), 2
            ),
            "freshness": round(
                sum(e["freshness"] * e["weight"] for e in per_engine.values()), 2
            )
        }
    }
