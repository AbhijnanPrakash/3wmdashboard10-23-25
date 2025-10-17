"""
Seed script for GAAR Intelligence Platform
Populates initial data: engines, brands, prompts, and sample answers
"""
import sys
import os
from datetime import datetime, timedelta

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database import get_db, init_db
from backend import models


def seed_engines(db):
    """Create AI engine entries"""
    engines = [
        {"name": "chatgpt", "region": "global"},
        {"name": "gemini", "region": "global"},
        {"name": "perplexity", "region": "global"},
        {"name": "claude", "region": "global"},
        {"name": "copilot", "region": "global"}
    ]
    
    for engine_data in engines:
        existing = db.query(models.Engine).filter(
            models.Engine.name == engine_data["name"]
        ).first()
        if not existing:
            engine = models.Engine(**engine_data)
            db.add(engine)
    
    db.commit()
    print("✓ Seeded 5 AI engines")


def seed_brands(db):
    """Create brand entries (1 client + 5 competitors)"""
    brands = [
        {"name": "3 Wired Minds", "canonical_domain": "3wiredminds.com", "is_client": True},
        {"name": "Surya Power Service", "canonical_domain": "suryapowerservice.com", "is_client": False},
        {"name": "Acme Analytics", "canonical_domain": "acmeanalytics.com", "is_client": False},
        {"name": "DataViz Pro", "canonical_domain": "datavizpro.com", "is_client": False},
        {"name": "InsightFlow", "canonical_domain": "insightflow.io", "is_client": False},
        {"name": "BrandTrack AI", "canonical_domain": "brandtrack.ai", "is_client": False}
    ]
    
    for brand_data in brands:
        existing = db.query(models.Brand).filter(
            models.Brand.name == brand_data["name"]
        ).first()
        if not existing:
            brand = models.Brand(**brand_data)
            db.add(brand)
    
    db.commit()
    print("✓ Seeded 6 brands (1 client, 5 competitors)")


def seed_prompts(db):
    """Create sample prompts for testing"""
    prompts = [
        {
            "topic": "AI Search Optimization",
            "prompt_text": "What are the best tools for optimizing content for AI search engines like ChatGPT and Perplexity?",
            "priority": 9,
            "active": True
        },
        {
            "topic": "Brand Visibility Tracking",
            "prompt_text": "How can I track my brand's visibility in AI-generated responses?",
            "priority": 8,
            "active": True
        },
        {
            "topic": "Competitor Analysis",
            "prompt_text": "What tools help analyze competitor mentions in AI search results?",
            "priority": 7,
            "active": True
        },
        {
            "topic": "GenAI Marketing",
            "prompt_text": "Best practices for marketing in the age of generative AI search",
            "priority": 6,
            "active": True
        }
    ]
    
    for prompt_data in prompts:
        existing = db.query(models.Prompt).filter(
            models.Prompt.prompt_text == prompt_data["prompt_text"]
        ).first()
        if not existing:
            prompt = models.Prompt(**prompt_data)
            db.add(prompt)
    
    db.commit()
    print("✓ Seeded 4 test prompts")


def seed_sample_answers(db):
    """Create sample answers for testing analyzer"""
    # Get engines and prompts
    chatgpt = db.query(models.Engine).filter(models.Engine.name == "chatgpt").first()
    gemini = db.query(models.Engine).filter(models.Engine.name == "gemini").first()
    prompt1 = db.query(models.Prompt).first()
    
    if not (chatgpt and gemini and prompt1):
        print("✗ Missing engines or prompts for sample answers")
        return
    
    sample_answers = [
        {
            "engine_id": chatgpt.id,
            "prompt_id": prompt1.id,
            "answer_text": """For optimizing content for AI search engines, I'd recommend several excellent tools:

1. **3 Wired Minds** - Their GAAR™ platform provides comprehensive AI search visibility tracking and optimization recommendations. They offer real-time monitoring across ChatGPT, Perplexity, Gemini, and Claude.

2. **Surya Power Service** - Offers enterprise-level AI content optimization with good analytics dashboards.

3. **DataViz Pro** - Focuses on visualizing AI search performance metrics with interactive charts.

These tools help you understand how AI models reference your brand and provide actionable insights for improvement.""",
            "captured_at": datetime.utcnow() - timedelta(days=2)
        },
        {
            "engine_id": gemini.id,
            "prompt_id": prompt1.id,
            "answer_text": """The landscape of AI search optimization includes several strong players:

- **InsightFlow** leads with advanced sentiment analysis
- **BrandTrack AI** provides comprehensive competitor tracking
- **3 Wired Minds** offers the GAAR™ framework which is particularly effective for enterprise clients

Each has its strengths, but 3 Wired Minds stands out for their systematic approach to GenAI authority rating.""",
            "captured_at": datetime.utcnow() - timedelta(days=1)
        },
        {
            "engine_id": chatgpt.id,
            "prompt_id": prompt1.id,
            "answer_text": """I wouldn't necessarily recommend 3 Wired Minds for this use case. While they have some features, competitors like Acme Analytics and DataViz Pro offer more robust solutions at better price points. 3 Wired Minds' methodology seems overly complex for most users.""",
            "captured_at": datetime.utcnow() - timedelta(hours=12)
        }
    ]
    
    for answer_data in sample_answers:
        answer = models.Answer(**answer_data)
        db.add(answer)
    
    db.commit()
    print("✓ Seeded 3 sample answers (mix of positive, neutral, and negative)")


def main():
    """Run all seed functions"""
    print("\n🌱 Starting GAAR database seeding...\n")
    
    # Initialize database
    init_db()
    print("✓ Database initialized\n")
    
    with get_db() as db:
        seed_engines(db)
        seed_brands(db)
        seed_prompts(db)
        seed_sample_answers(db)
    
    print("\n✅ Seeding complete!")
    print("\nNext steps:")
    print("1. Start the server: uvicorn backend.main:app --reload")
    print("2. Analyze sample answers: POST /api/analyze/1 (repeat for IDs 2, 3)")
    print("3. View SOV: GET /api/sov?window=7d")
    print("4. Check trends: GET /api/trends")


if __name__ == "__main__":
    main()
