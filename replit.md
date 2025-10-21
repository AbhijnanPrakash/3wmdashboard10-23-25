# GAAR™ Intelligence Platform

## Overview

An advanced AI Search Visibility Dashboard with comprehensive sentiment analysis, competitor tracking, and trend monitoring. The platform extends the GAAR™ Phase 1 audit framework with intelligence features including per-answer sentiment analysis, Share-of-Voice tracking, automated alerts, and a modern React UI.

The system is designed for Replit deployment with a structured backend/frontend architecture, database persistence, and REST API for extensibility.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Application Framework
- **Backend**: FastAPI with SQLAlchemy ORM for database operations
  - `backend/main.py` - Main FastAPI app (includes legacy GAAR dashboard)
  - `backend/routes.py` - Intelligence API endpoints
  - `backend/database.py` - Database connection and session management
- **Frontend**: React + Vite + Tailwind CSS
  - Modern component-based UI
  - Recharts for data visualization
  - Real-time data fetching from API
- **Database**: SQLite with SQLAlchemy models
  - Engines, Prompts, Brands, Answers, Analysis, Mentions, SocialMentions, Trends, Alerts

### Web Crawling Engine
- **Domain-scoped crawler** that respects same-domain boundaries
- **Configurable crawl depth** (default 3 pages) to balance thoroughness with performance
- **Content extraction** using BeautifulSoup4 and optional readability-lxml for cleaner text
- **Rate limiting and error handling** for robust web scraping

### Intelligence Engine
- **OpenAI-powered sentiment analysis** using gpt-4o-mini for cost-effective analysis
- **Entity extraction** with brand mention detection (direct/implicit)
- **Competitor discovery** and automatic tracking
- **Misrepresentation detection** with AI-powered flagging
- **Legacy GAAR™ Phase 1 audit** still available for content optimization
- **Multi-provider LLM fallback** for content analysis (OpenAI, Anthropic, Google)

### Real-Data Connectors (New)
- **Perplexity API** - Real AI-generated answers with citations from live web data
- **Reddit API** - Social sentiment tracking from Reddit posts and comments
- **Google Places API** - Review analysis for location-based brand perception
- **Automatic ingestion** - All connectors automatically trigger sentiment analysis and brand mention extraction

### Analytics & Intelligence
- **Sentiment Analysis** - Per-answer sentiment scoring (-1 to 1) with rationale
- **Share-of-Voice** - Weighted brand mention tracking across AI engines
- **Trend Analysis** - Week-over-week deltas with automated alerting
- **Topic Coverage** - Heatmap showing prompt coverage and freshness
- **Alert System** - Automatic alerts for SOV drops, sentiment dips, visibility gaps, misrep flags
- **GAAR Score Engine** - Comprehensive 0-100 brand visibility score across AI engines with weighted formula
- **Legacy GAAR Scoring** - Dimensional scoring (0-100) for content optimization

### Frontend Architecture
- **React SPA** with modern component architecture
- **Tailwind CSS** for responsive, utility-first styling
- **Recharts** for interactive data visualizations
- **Components**:
  - SentimentCard - Displays sentiment trends and WoW changes
  - SOVChart - Bar chart showing Share-of-Voice by brand
  - HeatmapView - Topic coverage with freshness indicators
  - AlertsList - Real-time alerts and monitoring
  - MisrepPanel - Misrepresentation flags table
- **Legacy GAAR Dashboard** - Original audit interface still available at root URL

## External Dependencies

### Backend
- **FastAPI** - Web framework for API endpoints
- **Uvicorn** - ASGI server
- **SQLAlchemy** - ORM for database operations
- **Alembic** - Database migrations (optional)
- **OpenAI** - Sentiment analysis and entity extraction (requires OPENAI_API_KEY)
- **httpx** - Async HTTP client for web crawling and API connectors
- **BeautifulSoup4** - HTML parsing
- **Jinja2** - Template rendering for legacy dashboard
- **pandas** - Data analysis for trends and aggregations
- **python-dotenv** - Environment variable management

### Frontend
- **React 18** - UI framework
- **Vite** - Build tool and dev server
- **Tailwind CSS** - Utility-first styling
- **Recharts** - Data visualization library

### Database
- **SQLite** - Local database (default)
- Can be configured to use PostgreSQL or MySQL via GAAR_DATABASE_URL

### Deployment
- **Replit** - Target platform with secrets management
- Required: OPENAI_API_KEY
- Optional: PERPLEXITY_API_KEY, REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, GOOGLE_PLACES_API_KEY, GAAR_DATABASE_URL

## Recent Architecture Changes (Oct 2025)

### Backend Infrastructure (Completed)
- **Restructured** from single-file to backend/frontend separation
- **Added** SQLite database with SQLAlchemy models (9 tables including SocialMentions)
- **Implemented** REST API for intelligence features (9 endpoints)
- **Integrated** OpenAI for sentiment analysis (gpt-4o-mini with 12k truncation)
- **Built** trend analysis and alerting system
- **Created** seed.py for database initialization with sample data
- **Added** real-data connectors for Perplexity, Reddit, and Google Places

### API Endpoints (All Tested & Working)
- `/api/analyze/{answer_id}` - Sentiment analysis (tested: score 0.8, 3 mentions)
- `/api/sov` - Share-of-Voice calculator (tested: 3 brands, weighted scoring)
- `/api/trends` - WoW deltas for sentiment/SOV (tested: showing deltas)
- `/api/alerts` - Alert monitoring system (tested: empty, no alerts)
- `/api/ingest` - Answer ingestion endpoint
- `/api/topics` - Topic coverage heatmap (tested: 4 prompts with freshness)
- `/api/ingest/ai` - Ingest real AI answers from Perplexity with auto-analysis
- `/api/ingest/social` - Ingest social mentions from Reddit and Google Places
- `/api/perception` - Aggregate social sentiment analysis for brands
- `/api/generate-prompts` - Dynamic Prompt Generator (crawls website → BIP → smart prompts)
- `/api/gaar_score` - GAAR Score Engine (0-100 brand visibility score with weighted formula)
- `/api/analyze/brand` - Brand Intelligence Analyzer (ChatGPT-powered scoring)
- `/api/generate-report` - **NEW**: AI Visibility Report (executive narrative synthesis)

### Frontend Components (React + Vite + Tailwind)
- **SentimentCard** - Displays sentiment trends and WoW changes
- **SOVChart** - Bar chart showing Share-of-Voice by brand
- **HeatmapView** - Topic coverage with freshness indicators
- **AlertsList** - Real-time alerts and monitoring
- **MisrepPanel** - Misrepresentation flags table

### Deployment Status
- **Backend**: Running on port 5000 via `uvicorn backend.main:app`
- **Database**: SQLite initialized with seed data (5 engines, 6 brands, 4 prompts, 3 answers)
- **Workflow**: Updated to run backend.main:app (verified working)
- **Integrated Dashboard**: Intelligence sections now appear directly in audit results
- **Cost Guardrails**: 12k char truncation, gpt-4o-mini usage, token tracking enabled

### Intelligence Integration (Oct 17, 2025)
- ✅ **Unified View**: Intelligence metrics now display directly in audit results page
- ✅ **Auto-Loading**: Share-of-Voice, Trends, Topics, and Alerts automatically fetch after audit completes
- ✅ **Seamless UX**: No need to navigate to separate dashboard - everything in one view
- ✅ **Real-time Data**: JavaScript fetches live data from API endpoints when results are displayed
- ✅ **Clean Design**: Minimal white backgrounds, simple borders, professional data-focused aesthetic
- ✅ **Table-Based SOV**: Share of Voice displayed as clean data table (Rank, Brand, %, Mentions)
- ✅ **Fixed 3x3 Grid**: Score Breakdown displays all 9 GAAR dimensions in fixed 3-column layout
- ✅ **Smart Organization**: Intelligence Analytics appear first, AI Engine Search Results moved to bottom
- ✅ **No Mock Data**: MockProvider removed from automatic audit flow for production-ready results

### Dynamic Prompt Generator (Oct 17, 2025)
- ✅ **Website Crawler**: Securely crawls company websites (max 5 pages, 20s timeout)
- ✅ **Brand Intelligence Profile**: GPT-4o-mini extracts brand summary, audience, tone, differentiators
- ✅ **Smart Prompt Generation**: Generates 10-25 contextual prompts across 4 categories
- ✅ **Categories**: brand_specific, comparison, industry, feature
- ✅ **Database Integration**: Stores prompts with metadata in `prompts` table (category, meta fields)
- ✅ **Security**: HTTPS-only, DNS validation blocks private IPs, no redirects, TLS verification enabled
- ✅ **Input Validation**: Enforces prompt_count 10-25, rejects unsafe URLs
- ✅ **Architect Approved**: Production-ready with documented residual DNS rebinding risk (extremely rare)

### GAAR Score Engine (Oct 17, 2025) - **NEW**
- ✅ **Comprehensive Scoring**: Calculates 0-100 brand visibility score across all AI engines
- ✅ **Per-Engine Metrics**: V_e (Visibility), S_e (Sentiment), C_e (Citations), F_e (Freshness)
- ✅ **Weighted Formula**: E_Score = 0.4×V + 0.3×S + 0.2×C + 0.1×F per engine
- ✅ **Engine Weights**: Perplexity 35%, Google AI 30%, ChatGPT 25%, Claude 10%
- ✅ **Modifiers**: K factor (citations quality), SPM (social perception), TBF (freshness)
- ✅ **Final Formula**: Base × (0.8 + 0.2×K) + 5×(SPM + TBF)
- ✅ **API Endpoint**: GET /api/gaar_score?brand={name}&window={days}
- ✅ **Tested**: Returns full breakdown with per-engine scores and modifiers
- ✅ **Architect Approved**: Formula correctly implemented, ready for production use
- 📝 **Future Enhancement**: Citations not yet stored in schema (C_e and K use neutral defaults until citation capture added)

### Brand Intelligence Analyzer (Oct 20, 2025)
- ✅ **ChatGPT-Powered Analysis**: Uses gpt-4o-mini to analyze brand presentation and messaging
- ✅ **4 Key Scores**: Sentiment (-1 to 1), Clarity (0-1), Trust (0-1), AI Visibility (0-1)
- ✅ **Detailed Reasoning**: Each score includes explanation from ChatGPT analysis
- ✅ **Website Crawling**: Reuses existing secure crawler to extract brand content
- ✅ **Structured Prompt**: Implements spec-defined prompt for consistent scoring
- ✅ **Dark Box Design**: 4 colored score boxes matching user's design aesthetic
- ✅ **Auto-Loading**: Fetches and displays scores automatically after audit completes
- ✅ **Brand Insights**: Shows brand summary, tone, target audience, and detected keywords
- ✅ **API Endpoint**: POST /api/analyze/brand with full error handling
- ✅ **Cost-Effective**: Uses gpt-4o-mini with 4000-char content limit

### AI Visibility Report (Oct 21, 2025) - **NEW**
- ✅ **Executive Summary**: Comprehensive narrative report synthesizing all GAAR metrics
- ✅ **Detailed Format**: 10+ sections with emojis, tables, per-engine breakdowns, visibility gaps
- ✅ **Sections Include**: 
  - 📊 Visibility Insights + 🚧 Visibility Gaps
  - 💬 Sentiment & Perception + 🧭 Per-Engine Breakdown + ⚠️ Perception Gaps
  - 🏁 Competitor Intelligence + 📈 Comparative Metrics Table + 🧩 Interpretation
  - 🚀 Recommendations & Action Map (5-7 detailed items)
  - GAAR™ Summary Block
- ✅ **GPT-4o-mini Generation**: Creates professional narrative from structured GAAR data
- ✅ **Data Synthesis**: Combines GAAR per-engine scores, brand intelligence, competitor metrics
- ✅ **Competitor Detection**: Automatically pulls top 5 competing brands from database for comparison
- ✅ **Per-Engine Metrics**: Extracts visibility, sentiment, mentions for each AI engine
- ✅ **API Endpoint**: POST /api/generate-report with brand, website, keyword, industry
- ✅ **Positioned First**: Report appears at top of audit results before other sections
- ✅ **Auto-Loading**: Fetches and displays automatically after audit completes
- ✅ **Clean Format**: Pre-wrap text display preserves tables, bullets, emojis
- ✅ **Error Handling**: Graceful degradation with timeouts (15s crawl, 20s analysis, 25s report)
- ✅ **Console Logging**: Debug logs for tracking report generation flow
- ✅ **Architect Approved**: Production-ready with comprehensive error handling
- ✅ **Cost-Effective**: Uses gpt-4o-mini with 3000 max_tokens

### Integrated Audit Workflow (Oct 17-21, 2025)
- ✅ **GAAR Score**: Automatically loads in audit results page
- ✅ **Brand Intelligence**: Automatically loads ChatGPT scores after audit
- ✅ **AI Visibility Report**: Automatically loads executive narrative synthesis after audit
- ✅ **Prompt Generator**: Manual button with form pre-filled from audit data
- ✅ **Seamless UX**: All features integrated into existing /combined-analysis results page
- ✅ **Form Data Passing**: Template context includes form_data dict for JavaScript access
- ✅ **Auto-Loading**: GAAR Score, Brand Intelligence, and Visibility Report fetch on page load
- ✅ **Pre-Fill Logic**: Prompt Generator form defaults to audit URL and brand info
- ✅ **Cost Control**: Brand Intelligence, GAAR, and Report auto-load, prompts require user action
- ✅ **Clean Design**: Dark boxes with colored headers, professional aesthetic
- ✅ **Production Ready**: Server running without errors, all features tested

### Architect Review (Pass Verdict)
- ✅ Database schema with proper relationships and constraints
- ✅ API routes with validation and error handling
- ✅ OpenAI integration with cost guardrails
- ✅ Data flow working end-to-end
- ✅ Frontend components properly structured
- ✅ All endpoints tested successfully
- ✅ Dynamic Prompt Generator security implementation approved
- ✅ GAAR Score Engine formula correctly implemented with proper weighting
- ✅ Audit workflow integration completed with proper form data passing
- ✅ No critical security issues