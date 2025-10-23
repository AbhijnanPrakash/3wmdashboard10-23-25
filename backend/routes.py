"""
REST API routes for GAAR Intelligence Platform
"""
from datetime import datetime, timedelta
import os
from typing import List, Optional, Dict
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_

from backend.database import get_db
from backend import models
from backend import ai_analyzer
from backend import sov_calculator
from backend import trends_engine
from backend.connectors import perplexity, reddit, gplaces
from backend import prompt_generator
from backend import gaar_scorer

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


class GeneratePromptsRequest(BaseModel):
    company_name: str
    website: str
    keyword: str
    industry: str
    prompt_count: Optional[int] = 15


class BrandAnalysisRequest(BaseModel):
    company_name: str
    website: str
    keyword: str
    industry: str


class GenerateReportRequest(BaseModel):
    brand_name: str
    website: str
    keyword: str
    industry: str


class VisibilityWrapperRequest(BaseModel):
    """Wrapper request to orchestrate prompts, ingestion, and visibility metrics"""
    brand_name: str
    website: Optional[str] = None
    keyword: Optional[str] = ""
    industry: Optional[str] = ""
    prompt_count: Optional[int] = 12
    engines: Optional[List[str]] = None
    window: str = "7d"
    run_ingestion: bool = True
    competitor_hints: List[str] = []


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


# ============================================================================
# NEW REAL-DATA INGESTION ENDPOINTS
# ============================================================================

class IngestAIRequest(BaseModel):
    engine: str = "perplexity"
    prompts: List[str]
    topic: Optional[str] = None
    client_brand: str
    competitor_hints: List[str] = []


class IngestSocialRequest(BaseModel):
    brand: str
    limit: int = 25
    place_id: Optional[str] = None


@router.post("/ingest/ai")
async def ingest_ai_answers(body: IngestAIRequest):
    """
    Ingest real AI-generated answers from Perplexity API with automatic analysis.
    This endpoint:
    1. Creates prompts in the database
    2. Queries Perplexity API for answers
    3. Stores answers with citations
    4. Automatically analyzes sentiment and extracts brand mentions
    """
    with get_db() as db:
        # Get or create engine
        engine = db.query(models.Engine).filter_by(name=body.engine).first()
        if not engine:
            engine = models.Engine(name=body.engine)
            db.add(engine)
            db.flush()
        
        # Get or create client brand
        brand = db.query(models.Brand).filter_by(name=body.client_brand).first()
        if not brand:
            brand = models.Brand(name=body.client_brand, is_client=True)
            db.add(brand)
            db.flush()
        
        created_ids = []
        for prompt_text in body.prompts:
            # Create prompt
            prompt = models.Prompt(
                topic=body.topic or "general",
                prompt_text=prompt_text,
                priority=7,
                active=True
            )
            db.add(prompt)
            db.flush()
            
            # Query Perplexity API
            perplexity_response = await perplexity.ask(prompt_text)
            
            # Store answer
            answer = models.Answer(
                engine_id=engine.id,
                prompt_id=prompt.id,
                answer_text=perplexity_response["answer"],
                captured_at=datetime.utcnow()
            )
            db.add(answer)
            db.flush()
            
            # Analyze the answer
            answer_text_str = perplexity_response["answer"]
            analysis_result = ai_analyzer.analyze_answer(
                answer_text=answer_text_str,
                client_brand=body.client_brand,
                competitor_hints=body.competitor_hints
            )
            
            # Store analysis
            analysis = models.Analysis(
                answer_id=answer.id,
                sentiment_score=analysis_result.get("sentiment_score", 0.0),
                sentiment_label=analysis_result.get("sentiment_label", "neutral"),
                sentiment_rationale=analysis_result.get("sentiment_rationale"),
                misrep_flag=analysis_result.get("misrep_flag", False),
                misrep_notes=analysis_result.get("misrep_notes", "")
            )
            db.add(analysis)
            db.flush()
            
            # Store mentions
            for mention_data in analysis_result.get("mentions", []):
                # Get or create brand
                mentioned_brand = db.query(models.Brand).filter_by(
                    name=mention_data["brand"]
                ).first()
                if not mentioned_brand:
                    mentioned_brand = models.Brand(
                        name=mention_data["brand"],
                        is_client=(mention_data["brand"].lower() == body.client_brand.lower())
                    )
                    db.add(mentioned_brand)
                    db.flush()
                
                # Create mention
                mention = models.Mention(
                    answer_id=answer.id,
                    brand_id=mentioned_brand.id,
                    mention_type=mention_data["mention_type"],
                    confidence=mention_data["confidence"],
                    position=mention_data.get("position")
                )
                db.add(mention)
            
            db.flush()
            created_ids.append(answer.id)
        
        db.commit()
        return {
            "status": "success",
            "ingested_answer_ids": created_ids,
            "count": len(created_ids)
        }


@router.post("/ingest/social")
async def ingest_social_mentions(body: IngestSocialRequest):
    """
    Ingest social media mentions from Reddit and optionally Google Places.
    Searches for brand mentions and stores them for sentiment analysis.
    """
    with get_db() as db:
        # Get or create brand
        brand = db.query(models.Brand).filter_by(name=body.brand).first()
        if not brand:
            brand = models.Brand(name=body.brand, is_client=True)
            db.add(brand)
            db.flush()
        
        items_added = 0
        
        # Ingest Reddit mentions
        reddit_data = await reddit.search_brand(body.brand, limit=body.limit)
        for child in reddit_data.get("data", {}).get("children", []):
            post_data = child.get("data", {})
            text = post_data.get("selftext") or post_data.get("body") or post_data.get("title") or ""
            if not text:
                continue
            
            created_timestamp = post_data.get("created_utc", datetime.utcnow().timestamp())
            
            social_mention = models.SocialMention(
                brand_id=brand.id,
                platform="reddit",
                source_id=post_data.get("id"),
                text=text,
                url="https://reddit.com" + post_data.get("permalink", ""),
                created_at=datetime.utcfromtimestamp(created_timestamp),
                meta={
                    "subreddit": post_data.get("subreddit"),
                    "score": post_data.get("score"),
                    "author": post_data.get("author")
                }
            )
            db.add(social_mention)
            items_added += 1
        
        # Ingest Google Places reviews if place_id provided
        if body.place_id:
            places_data = await gplaces.place_reviews(body.place_id, max_reviews=50)
            for review in places_data.get("reviews", []):
                review_timestamp = review.get("time", int(datetime.utcnow().timestamp()))
                
                social_mention = models.SocialMention(
                    brand_id=brand.id,
                    platform="gplaces",
                    source_id=str(review_timestamp),
                    text=review.get("text", ""),
                    url=None,
                    created_at=datetime.utcfromtimestamp(review_timestamp),
                    meta={
                        "rating": review.get("rating"),
                        "author": review.get("author_name")
                    }
                )
                db.add(social_mention)
                items_added += 1
        
        db.commit()
        return {
            "status": "success",
            "brand": body.brand,
            "items_ingested": items_added
        }


@router.get("/perception")
async def get_brand_perception(brand: str, window: str = "7d"):
    """
    Analyze brand perception from social media mentions.
    Aggregates sentiment from Reddit posts and Google Places reviews.
    """
    with get_db() as db:
        # Parse time window
        days = int(window.rstrip("d"))
        since = datetime.utcnow() - timedelta(days=days)
        
        # Get brand
        brand_obj = db.query(models.Brand).filter_by(name=brand).first()
        if not brand_obj:
            raise HTTPException(status_code=404, detail="Brand not found")
        
        # Get social mentions
        mentions = db.query(models.SocialMention).filter(
            and_(
                models.SocialMention.brand_id == brand_obj.id,
                models.SocialMention.created_at >= since
            )
        ).all()
        
        if not mentions:
            return {
                "brand": brand,
                "window": window,
                "count": 0,
                "avg_sentiment": None,
                "label": "neutral",
                "rationale": "No social mentions found in this time window"
            }
        
        # Combine texts for analysis (truncate to avoid token limits)
        texts = [m.text[:2000] for m in mentions]
        combined = "\n\n---\n\n".join(texts)[:12000]
        
        # Analyze combined sentiment
        analysis_result = ai_analyzer.analyze_answer(
            answer_text=combined,
            client_brand=brand,
            competitor_hints=[]
        )
        
        return {
            "brand": brand,
            "window": window,
            "count": len(mentions),
            "avg_sentiment": analysis_result.get("sentiment_score"),
            "label": analysis_result.get("sentiment_label"),
            "rationale": analysis_result.get("sentiment_rationale"),
            "platforms": list(set(m.platform for m in mentions))
        }


@router.post("/generate-prompts")
async def generate_prompts(body: GeneratePromptsRequest):
    """
    Dynamic Prompt Generator - Crawls a website and generates contextual AI prompts.
    
    This endpoint:
    1. Crawls the company website to extract brand context
    2. Builds a Brand Intelligence Profile (BIP) using GPT-4o-mini
    3. Generates 10-25 smart, contextual prompts
    4. Stores prompts in the database with categories
    5. Returns the prompt list ready for auditing
    """
    import os
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY not configured")
    
    prompt_count = body.prompt_count or 15
    if not (10 <= prompt_count <= 25):
        raise HTTPException(
            status_code=400,
            detail="prompt_count must be between 10 and 25"
        )
    
    is_valid, _, _ = prompt_generator.validate_and_resolve_url(body.website)
    if not is_valid:
        raise HTTPException(
            status_code=400,
            detail="Invalid or unsafe URL. Only HTTPS from public domains is allowed."
        )
    
    result = await prompt_generator.generate_prompts_from_website(
        company_name=body.company_name,
        website=body.website,
        keyword=body.keyword,
        industry=body.industry,
        api_key=api_key,
        prompt_count=prompt_count
    )
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    with get_db() as db:
        stored_ids = []
        
        for prompt_data in result["prompts"]:
            prompt = models.Prompt(
                topic=body.keyword,
                prompt_text=prompt_data["prompt_text"],
                priority=5,
                active=True,
                category=prompt_data.get("category"),
                meta={
                    "generated_from": "dynamic_prompt_generator",
                    "company": body.company_name,
                    "industry": body.industry,
                    "bip": result.get("bip")
                }
            )
            db.add(prompt)
            db.flush()
            stored_ids.append(prompt.id)
        
        db.commit()
    
    return {
        "brand": body.company_name,
        "website": body.website,
        "keyword": body.keyword,
        "industry": body.industry,
        "generated_count": result["generated_count"],
        "stored_prompt_ids": stored_ids,
        "bip": result.get("bip"),
        "example_prompts": [p["prompt_text"] for p in result["prompts"][:5]]
    }


@router.get("/gaar_score")
async def get_gaar_score(brand: str, window: str = "7d"):
    """
    Calculate comprehensive GAAR™ score for a brand.
    
    Returns 0-100 score measuring brand visibility and perception across AI engines.
    
    Formula:
    - E_Score (per engine) = (0.4 × Visibility) + (0.3 × Sentiment) + (0.2 × Citations) + (0.1 × Freshness)
    - Base_GAAR = Weighted average (Perplexity 35%, Google AI 30%, ChatGPT 25%, Claude 10%)
    - Final_GAAR = Base × (0.8 + 0.2×K) + (SPM×5) + (TBF×5)
    
    Parameters:
    - brand: Brand name to score
    - window: Time window (e.g., "7d", "14d", "30d")
    
    Returns:
    - gaar_score: Final 0-100 score
    - breakdown: Individual components
    - per_engine: Detailed metrics per AI engine
    - modifiers: K factor, SPM, TBF values
    """
    days = int(window.rstrip("d"))
    
    with get_db() as db:
        result = gaar_scorer.calculate_gaar_score(
            db=db,
            brand=brand,
            window_days=days
        )
        
        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])
        
        return result


@router.post("/analyze/brand")
async def analyze_brand_intelligence(body: BrandAnalysisRequest):
    """
    Brand Intelligence Analyzer - ChatGPT-powered brand scoring.
    
    Crawls the company website, extracts content, and uses ChatGPT (gpt-4o-mini)
    to analyze brand presentation with 4 key scores:
    
    - sentiment_score: -1 to 1 (brand tone and messaging quality)
    - clarity_score: 0 to 1 (how clear and focused the site communication is)
    - trust_score: 0 to 1 (perceived credibility)
    - ai_visibility_score: 0 to 1 (likelihood of AI engines understanding the brand)
    
    Returns structured analysis with scores and reasoning.
    """
    import os
    from openai import AsyncOpenAI
    import json
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="OpenAI API key not configured")
    
    # Crawl website and extract content
    try:
        pages = await prompt_generator.crawl_website(body.website, max_pages=5)
        
        if not pages:
            raise HTTPException(
                status_code=400,
                detail="Failed to crawl website. Please check the URL."
            )
        
        website_text = prompt_generator.merge_brand_context(pages)
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Crawling error: {str(e)}")
    
    # Analyze with ChatGPT
    try:
        client = AsyncOpenAI(api_key=api_key)
        
        analysis_prompt = f"""Analyze the following brand and website data.

Company: {body.company_name}
Industry: {body.industry}
Keyword: {body.keyword}

Website Text:
{website_text[:4000]}

Return JSON with the following structure:
{{
  "brand_summary": "...",
  "sentiment_score": float (-1 to 1),
  "sentiment_label": "positive | neutral | negative",
  "tone": "professional | casual | promotional | technical | community-oriented | etc.",
  "clarity_score": float (0-1),
  "trust_score": float (0-1),
  "ai_visibility_score": float (0-1),
  "reasoning": {{
    "sentiment_explanation": "...",
    "visibility_explanation": "...",
    "trust_explanation": "..."
  }},
  "keywords_detected": ["...", "..."],
  "audience_inference": "..."
}}"""
        
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": "You are GAAR™, an AI visibility analyst. You analyze website content and brand tone for AI discoverability scoring."
                },
                {
                    "role": "user",
                    "content": analysis_prompt
                }
            ],
            temperature=0.3,
            max_tokens=1000
        )
        
        content = response.choices[0].message.content or "{}"
        result = json.loads(content)
        
        # Ensure all required fields are present
        result.setdefault("sentiment_score", 0.0)
        result.setdefault("clarity_score", 0.0)
        result.setdefault("trust_score", 0.0)
        result.setdefault("ai_visibility_score", 0.0)
        result.setdefault("reasoning", {})
        
        return {
            "company_name": body.company_name,
            "website": body.website,
            "keyword": body.keyword,
            "industry": body.industry,
            "analysis": result
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"ChatGPT analysis error: {str(e)}"
        )


@router.post("/generate-report")
async def generate_visibility_report(body: GenerateReportRequest):
    """
    AI Visibility Report Generator - Comprehensive narrative synthesis.
    
    Collects all GAAR metrics (visibility score, brand intelligence, sentiment)
    and generates an executive-level narrative report with:
    1. Visibility Insights
    2. Sentiment & Perception Analysis  
    3. Competitor Intelligence
    4. Recommendations & Action Map
    5. GAAR Summary Block
    
    Uses GPT-4o-mini to synthesize data into readable narrative format.
    """
    import os
    from openai import AsyncOpenAI
    import json
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="OpenAI API key not configured")
    
    # Gather all available data with detailed per-engine metrics
    analysis_data = {
        "brand_name": body.brand_name,
        "website": body.website,
        "keyword": body.keyword,
        "industry": body.industry,
        "metrics": {},
        "engine_details": [],
        "competitors": []
    }
    
    # Try to get GAAR score with per-engine breakdown
    try:
        with get_db() as db:
            gaar_result = gaar_scorer.calculate_gaar_score(
                db=db,
                brand=body.brand_name,
                window_days=7
            )
            if "error" not in gaar_result:
                analysis_data["metrics"]["gaar_score"] = gaar_result
                
                # Extract per-engine scores for detailed reporting
                if "per_engine" in gaar_result:
                    for engine_name, engine_data in gaar_result["per_engine"].items():
                        analysis_data["engine_details"].append({
                            "engine": engine_name,
                            "visibility": engine_data.get("V_e", 0),
                            "sentiment": engine_data.get("S_e", 0),
                            "mentions": engine_data.get("mention_count", 0),
                            "score": engine_data.get("E_Score", 0)
                        })
                
                # Identify competitors from database
                from backend.models import Brand, Answer, Mention
                competitors = db.query(Brand).filter(Brand.name != body.brand_name).limit(5).all()
                for comp in competitors:
                    comp_score = gaar_scorer.calculate_gaar_score(db, comp.name, 7)
                    if "error" not in comp_score:
                        analysis_data["competitors"].append({
                            "name": comp.name,
                            "visibility": comp_score.get("gaar_score", 0),
                            "sentiment": comp_score.get("breakdown", {}).get("social_perception", 0.5),
                            "mentions": sum(e.get("mention_count", 0) for e in comp_score.get("per_engine", {}).values())
                        })
    except Exception as e:
        analysis_data["metrics"]["gaar_score"] = {"error": str(e)}
    
    # Try to get brand intelligence (with timeout)
    try:
        import asyncio
        pages = await asyncio.wait_for(
            prompt_generator.crawl_website(body.website, max_pages=3),
            timeout=15.0  # 15 second timeout for crawl
        )
        if pages:
            website_text = prompt_generator.merge_brand_context(pages)
            
            client = AsyncOpenAI(api_key=api_key)
            brand_analysis = await asyncio.wait_for(
                client.chat.completions.create(
                    model="gpt-4o-mini",
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": "You are GAAR™, an AI visibility analyst."},
                        {"role": "user", "content": f"""Analyze: {body.brand_name}
Website Text: {website_text[:3000]}

Return JSON with: brand_summary, sentiment_score, clarity_score, trust_score, ai_visibility_score, tone, keywords_detected"""}
                    ],
                    temperature=0.3,
                    max_tokens=800
                ),
                timeout=20.0  # 20 second timeout for GPT
            )
            brand_intel = json.loads(brand_analysis.choices[0].message.content or "{}")
            analysis_data["metrics"]["brand_intelligence"] = brand_intel
    except asyncio.TimeoutError:
        analysis_data["metrics"]["brand_intelligence"] = {"error": "Website crawl or analysis timed out"}
    except Exception as e:
        analysis_data["metrics"]["brand_intelligence"] = {"error": str(e)}
    
    # Generate comprehensive narrative report with detailed structure
    try:
        client = AsyncOpenAI(api_key=api_key)
        
        # Format engine details for prompt
        engine_breakdown = "\n".join([
            f"- {e['engine']}: Visibility {e['visibility']:.0f}/100, Sentiment {e['sentiment']:.2f}, Mentions {e['mentions']}"
            for e in analysis_data["engine_details"]
        ]) if analysis_data["engine_details"] else "No engine data available"
        
        # Format competitor data for prompt
        competitor_table = ""
        if analysis_data["competitors"]:
            competitor_table = "| Brand | Visibility | Sentiment | AI Mentions |\n|-------|------------|-----------|-------------|\n"
            for comp in analysis_data["competitors"][:3]:
                competitor_table += f"| {comp['name']} | {comp['visibility']:.0f}/100 | {comp['sentiment']:.2f} | {comp['mentions']} |\n"
        
        report_prompt = f"""Generate a DETAILED executive AI Visibility Report with rich formatting, emojis, tables, and specific data points.

BRAND: {body.brand_name}
INDUSTRY: {body.industry}
KEYWORD: {body.keyword}
WEBSITE: {body.website}

ENGINE BREAKDOWN:
{engine_breakdown}

COMPETITOR DATA:
{competitor_table if competitor_table else "Limited competitor data"}

GAAR METRICS:
{json.dumps(analysis_data["metrics"], indent=2)}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REQUIRED FORMAT (use emojis, bullet points, tables):

📊 Visibility Insights
Write 2-3 paragraphs explaining:
- Current visibility score and what it means
- Which engines show the brand, which don't
- Specific examples of where brand appears/doesn't appear

🚧 Visibility Gaps
List 3-5 specific gaps:
- Missing from [Engine] for [specific query type]
- Limited citations in [context]
- Low discoverability for [scenario]

💬 Sentiment & Perception
Write 2 paragraphs on brand tone and perception, then:

🧭 Breakdown
List per-engine sentiment with scores:
- ChatGPT: +X.XX (Label)
- Perplexity: +X.XX (Label)
- Gemini: +X.XX (Label)  
- Claude: +X.XX (Label)

⚠️ Perception Gaps
List 2-3 perception issues found

🏁 Competitor Intelligence
Write 1-2 paragraphs comparing to competitors

📈 Comparative Metrics
Create this exact table format:
| Brand           | Visibility | Sentiment | AI Mentions |
|-----------------|------------|-----------|-------------|
| [Competitor 1]  | XX/100     | 0.XX      | XX          |
| [Competitor 2]  | XX/100     | 0.XX      | XX          |
| {body.brand_name} | XX/100     | 0.XX      | XX          |

🧩 Interpretation
1 paragraph on competitive positioning

🚀 Recommendations & Action Map
List 5-7 numbered, detailed action items:
1. **[Title]**  
   [2-sentence explanation of what to do and why]

2. **[Title]**  
   [2-sentence explanation]

(continue through 5-7 items)

━━━━━━━━━━━━━━━━━━━
GAAR™ Summary
Visibility Score: XX/100  
Sentiment Score: XX/100 (Label)  
AI Mentions: XX  
Competitor Average: XX/100  
Status: [1-2 word status]  
━━━━━━━━━━━━━━━━━━━

IMPORTANT:
- Use REAL numbers from the data provided
- Be specific with engine names (ChatGPT, Perplexity, Gemini, Claude, Google AI)
- Include the exact table format with | separators
- Use bullet points with - for lists
- Include all emojis as shown
- If data is missing for a metric, estimate intelligently based on context or note "Limited data"
- Write in professional executive tone but be direct and actionable
"""

        import asyncio
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are GAAR™ AI Visibility Analyst. You write detailed, data-rich executive reports with proper formatting, tables, emojis, and specific metrics. Always follow the exact format structure provided."
                    },
                    {
                        "role": "user",
                        "content": report_prompt
                    }
                ],
                temperature=0.2,
                max_tokens=3000
            ),
            timeout=25.0  # 25 second timeout for report generation
        )
        
        report_text = response.choices[0].message.content or ""
        
        return {
            "brand_name": body.brand_name,
            "report": report_text,
            "data_sources": {
                "gaar_score_available": "error" not in analysis_data["metrics"].get("gaar_score", {}),
                "brand_intelligence_available": "error" not in analysis_data["metrics"].get("brand_intelligence", {})
            }
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Report generation error: {str(e)}"
        )


@router.post("/visibility")
async def run_visibility_wrapper(body: VisibilityWrapperRequest):
    """
    Wrapper endpoint: given a brand (and optional website/keyword/industry),
    it will generate prompts, optionally ingest real AI answers (Perplexity),
    analyze mentions/sentiment, and return key visibility metrics (SOV + GAAR).
    """
    # Normalize prompt_count bounds
    prompt_count = body.prompt_count or 12
    prompt_count = max(6, min(20, prompt_count))

    # Prepare response scaffold
    response: Dict[str, any] = {
        "status": "success",
        "brand": body.brand_name,
        "window": body.window,
        "inputs": {
            "website": body.website,
            "keyword": body.keyword,
            "industry": body.industry,
            "prompt_count": prompt_count,
            "engines": body.engines or ["perplexity"],
            "run_ingestion": body.run_ingestion,
        },
        "ingestion": {
            "enabled": False,
            "engine": "perplexity",
            "ingested_count": 0,
        },
        "prompts_used": [],
        "metrics": {}
    }

    # Helper: fallback prompt generator (no API key required)
    def make_fallback_prompts(brand: str, industry: str, keyword: str, count: int) -> List[Dict[str, str]]:
        base = [
            {"prompt_text": f"What is {brand}?"},
            {"prompt_text": f"How does {brand} work?"},
            {"prompt_text": f"Is {brand} good for small businesses?"},
            {"prompt_text": f"What are the key features of {brand}?"},
            {"prompt_text": f"Best {keyword or 'tools'} in {industry or 'this industry'}"},
            {"prompt_text": f"Top {keyword or 'solutions'} for 2025"},
            {"prompt_text": f"Compare {brand} with competitors"},
            {"prompt_text": f"What makes {brand} different?"},
            {"prompt_text": f"{brand} vs other {keyword or 'platforms'}"},
            {"prompt_text": f"Who should use {brand}?"},
            {"prompt_text": f"{brand} pricing and plans"},
            {"prompt_text": f"Is {brand} worth it?"},
            {"prompt_text": f"Best {industry or 'industry'} tools for startups"},
            {"prompt_text": f"How to choose the right {keyword or 'platform'}"},
            {"prompt_text": f"{brand} customer reviews and ratings"},
        ]
        return base[:count]

    # Step 1: Ensure brand and engine exist; optionally update domain
    with get_db() as db:
        # Get or create brand
        brand = db.query(models.Brand).filter_by(name=body.brand_name).first()
        if not brand:
            brand = models.Brand(name=body.brand_name, is_client=True)
            db.add(brand)
            db.flush()

        if body.website:
            # store canonical domain if not already set
            try:
                from urllib.parse import urlparse
                parsed = urlparse(body.website)
                domain = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else None
                if domain and brand.canonical_domain != domain:
                    brand.canonical_domain = domain
            except Exception:
                pass

        # Get or create Perplexity engine
        engine = db.query(models.Engine).filter_by(name="perplexity").first()
        if not engine:
            engine = models.Engine(name="perplexity")
            db.add(engine)
            db.flush()

        # Step 2: Build prompts (with best-effort fallbacks)
        prompts: List[Dict[str, str]] = []
        used_fallback = False
        try:
            if body.website:
                api_key = os.getenv("OPENAI_API_KEY", "")
                # This function internally falls back to base prompts if API calls fail
                gen = await prompt_generator.generate_prompts_from_website(
                    company_name=body.brand_name,
                    website=body.website,
                    keyword=body.keyword or "",
                    industry=body.industry or "",
                    api_key=api_key,
                    prompt_count=prompt_count,
                )
                prompts = gen.get("prompts", [])
        except Exception:
            # Ignore and use fallback
            prompts = []

        if not prompts:
            prompts = make_fallback_prompts(
                body.brand_name, body.industry or "", body.keyword or "", prompt_count
            )
            used_fallback = True

        response["prompts_used"] = [p.get("prompt_text", "") for p in prompts]

        # Step 3: Ingest answers from Perplexity and analyze (if enabled and API key present)
        perplexity_key = os.getenv("PERPLEXITY_API_KEY", "")
        do_ingest = bool(body.run_ingestion and perplexity_key)
        response["ingestion"]["enabled"] = do_ingest

        if do_ingest:
            ingested_ids: List[int] = []
            for p in prompts:
                prompt_text = p.get("prompt_text", "").strip()
                if not prompt_text:
                    continue

                # Store prompt
                prompt_row = models.Prompt(
                    topic=body.keyword or body.industry or "general",
                    prompt_text=prompt_text,
                    priority=7,
                    active=True,
                    category=p.get("category"),
                    meta={"generated_from": "visibility_wrapper", "used_fallback": used_fallback},
                )
                db.add(prompt_row)
                db.flush()

                # Query Perplexity API
                pp = await perplexity.ask(prompt_text)

                # Store answer
                answer = models.Answer(
                    engine_id=engine.id,
                    prompt_id=prompt_row.id,
                    answer_text=pp.get("answer", ""),
                    captured_at=datetime.utcnow(),
                )
                db.add(answer)
                db.flush()

                # Analyze
                analysis_result = ai_analyzer.analyze_answer(
                    answer_text=answer.answer_text,
                    client_brand=body.brand_name,
                    competitor_hints=body.competitor_hints or [],
                )

                analysis = models.Analysis(
                    answer_id=answer.id,
                    sentiment_score=analysis_result.get("sentiment_score", 0.0),
                    sentiment_label=analysis_result.get("sentiment_label", "neutral"),
                    sentiment_rationale=analysis_result.get("sentiment_rationale"),
                    misrep_flag=analysis_result.get("misrep_flag", False),
                    misrep_notes=analysis_result.get("misrep_notes", ""),
                )
                db.add(analysis)
                db.flush()

                for m in analysis_result.get("mentions", []):
                    m_brand = db.query(models.Brand).filter_by(name=m.get("brand", "")).first()
                    if not m_brand and m.get("brand"):
                        m_brand = models.Brand(
                            name=m["brand"],
                            is_client=(m["brand"].lower() == body.brand_name.lower()),
                        )
                        db.add(m_brand)
                        db.flush()

                    if m_brand:
                        mention = models.Mention(
                            answer_id=answer.id,
                            brand_id=m_brand.id,
                            mention_type=m.get("mention_type", "direct"),
                            confidence=float(m.get("confidence", 1.0)),
                            position=m.get("position"),
                        )
                        db.add(mention)

                ingested_ids.append(answer.id)

            response["ingestion"]["ingested_count"] = len(ingested_ids)
        else:
            missing = []
            if body.run_ingestion and not perplexity_key:
                missing.append("PERPLEXITY_API_KEY")
            response["ingestion"]["missing_api_keys"] = missing or None

        # Step 4: Metrics aggregation (SOV + GAAR)
        try:
            sov = sov_calculator.calculate_sov(
                db=db,
                window=body.window,
                engines=body.engines,
                client_brand=body.brand_name,
            )
            response["metrics"]["sov"] = sov
        except Exception as e:
            response["metrics"]["sov_error"] = str(e)

        try:
            days = int(body.window.rstrip("d")) if body.window.endswith("d") else 7
            gaar = gaar_scorer.calculate_gaar_score(
                db=db, brand=body.brand_name, window_days=days
            )
            response["metrics"]["gaar"] = gaar
        except Exception as e:
            response["metrics"]["gaar_error"] = str(e)

        # If no ingestion occurred and no brand data exists, hint next steps
        if not response["ingestion"]["enabled"] and response["metrics"].get("sov", {}).get("total_mentions", 0) == 0:
            response.setdefault("next_steps", []).append(
                "Add PERPLEXITY_API_KEY to enable live AI ingestion"
            )

        return response
