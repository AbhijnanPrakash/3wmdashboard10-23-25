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
  - Engines, Prompts, Brands, Answers, Analysis, Mentions, Trends, Alerts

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

### Analytics & Intelligence
- **Sentiment Analysis** - Per-answer sentiment scoring (-1 to 1) with rationale
- **Share-of-Voice** - Weighted brand mention tracking across AI engines
- **Trend Analysis** - Week-over-week deltas with automated alerting
- **Topic Coverage** - Heatmap showing prompt coverage and freshness
- **Alert System** - Automatic alerts for SOV drops, sentiment dips, visibility gaps, misrep flags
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
- **httpx** - Async HTTP client for web crawling
- **BeautifulSoup4** - HTML parsing
- **Jinja2** - Template rendering for legacy dashboard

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
- Environment variables: OPENAI_API_KEY, GAAR_DATABASE_URL

## Recent Architecture Changes (Jan 2025)

- **Restructured** from single-file to backend/frontend separation
- **Added** SQLite database with SQLAlchemy models
- **Implemented** REST API for intelligence features
- **Created** React frontend with modern UI components
- **Integrated** OpenAI for sentiment analysis
- **Built** trend analysis and alerting system
- **Maintained** backward compatibility with original GAAR dashboard