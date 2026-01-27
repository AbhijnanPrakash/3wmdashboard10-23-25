# GAAR™ Intelligence Platform

A comprehensive AI Search Visibility Dashboard with advanced sentiment analysis, competitor tracking, and trend monitoring.

## Features

### Core Analytics
- **Sentiment Analysis** - Per-answer sentiment scoring with AI-powered rationale using OpenAI
- **Share-of-Voice** - Competitor detection and brand mention tracking across AI engines
- **Trends & Alerts** - Week-over-week deltas, automatic alerting for drops/spikes
- **Topic Intelligence** - Visibility heatmaps and misrepresentation flags
- **Modern UI** - React + Tailwind dashboard with interactive Recharts visualizations

### Intelligence Capabilities
- Automated sentiment scoring (-1 to 1 scale)
- Direct vs implicit mention detection
- Competitor discovery and tracking
- Misrepresentation flagging
- Multi-engine coverage (ChatGPT, Gemini, Claude, Perplexity, Copilot)

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+ (for frontend)
- OpenAI API key

### Installation

1. **Install Python dependencies:**
```bash
pip install -r requirements.txt
# or with uv:
uv sync
```

2. **Set up environment variables:**
```bash
export OPENAI_API_KEY="your-key-here"
export GAAR_DATABASE_URL="sqlite:///./gaar.db"  # optional, defaults to this
```

3. **Initialize the database with seed data:**
```bash
python backend/seed.py
```

4. **Start the backend server:**
```bash
uvicorn backend.main:app --host 0.0.0.0 --port 5000 --reload
```

5. **Install and run the frontend (in a new terminal):**
```bash
cd frontend
npm install
npm run dev
```

The app will be available at:
- Backend API: http://localhost:5000
- Frontend UI: http://localhost:3000
- Legacy GAAR Dashboard: http://localhost:5000

## API Endpoints

### Intelligence API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/analyze/{answer_id}` | POST | Analyze an answer for sentiment and entities |
| `/api/sov` | GET | Get Share-of-Voice metrics |
| `/api/trends` | GET | Get week-over-week trend deltas |
| `/api/alerts` | GET | Get latest alerts |
| `/api/ingest` | POST | Ingest a new AI answer |
| `/api/topics` | GET | Get topic coverage heatmap |

### Review Analyzer API (Real Estate Agents)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/reviews/ingest` | POST | Ingest multi-platform reviews for a real estate agent |
| `/api/reviews/ingest/profile` | POST | Fetch reviews from a profile URL (Zillow/GBP) |
| `/api/reviews/summary` | GET | Aggregate review sentiment, ratings, and themes |

### Example Usage

**Analyze an answer:**
```bash
curl -X POST "http://localhost:5000/api/analyze/1?client_brand=3%20Wired%20Minds"
```

**Get Share-of-Voice:**
```bash
curl "http://localhost:5000/api/sov?window=7d&client_brand=3%20Wired%20Minds"
```

**Ingest a new answer:**
```bash
curl -X POST "http://localhost:5000/api/ingest" \
  -H "Content-Type: application/json" \
  -d '{
    "engine": "chatgpt",
    "prompt_id": 1,
    "answer_text": "Your AI response text here..."
  }'
```

**Ingest agent reviews (multi-platform):**
```bash
curl -X POST "http://localhost:5000/api/reviews/ingest" \
  -H "Content-Type: application/json" \
  -d '{
    "agent_name": "Alex Morgan",
    "canonical_domain": "alexmorganrealty.com",
    "reviews": [
      {
        "platform": "google",
        "rating": 5,
        "rating_scale": 5,
        "text": "Responsive, proactive, and great at negotiations.",
        "author": "J. Kim",
        "source_id": "google-123",
        "created_at": "2025-12-01T10:15:00Z",
        "url": "https://maps.google.com/?cid=123"
      },
      {
        "platform": "zillow",
        "rating": 4,
        "text": "Very knowledgeable about the neighborhood.",
        "author": "R. Patel",
        "source_id": "zillow-789"
      }
    ]
  }'
```

**Get review summary:**
```bash
curl "http://localhost:5000/api/reviews/summary?agent_name=Alex%20Morgan&window=180d&platforms=google,zillow&market=Roanoke"
```

Review summaries include:
- Quantitative stats (average rating, review velocity, platform concentration)
- Language & trust clustering by sentence (relationship, process, expertise, outcomes, comparative)
- Confidence guardrails (what AI can/cannot confidently say)

**Fetch reviews from a Zillow profile URL (best-effort):**
```bash
curl -X POST "http://localhost:5000/api/reviews/ingest/profile" \
  -H "Content-Type: application/json" \
  -d '{
    "agent_name": "Bailey Jenkins",
    "profile_url": "https://www.zillow.com/profile/bailey%20jenkins0",
    "platform": "zillow",
    "limit": 50
  }'
```

Note: Zillow parsing is best-effort and may fail if the page structure changes.

## Database Schema

- **engines** - AI platforms (ChatGPT, Gemini, etc.)
- **prompts** - Search queries/topics to monitor
- **brands** - Client and competitor brands
- **answers** - Raw AI responses captured
- **analysis** - Sentiment scores and misrep flags
- **mentions** - Brand references in answers
- **trends_cache** - Pre-computed metrics
- **alerts** - Automated alerts for significant changes

## Alert Types

1. **SOV Drop** - Client share-of-voice down ≥20% week-over-week
2. **Sentiment Dip** - Client mean sentiment < -0.2
3. **Visibility Gap** - No mentions for high-priority prompts
4. **Misrepresentation** - Factual errors or bias detected

## Cost Optimization

- Uses `gpt-4o-mini` for cost-effective analysis
- Batches analysis operations
- Truncates long texts to 12k characters
- Low temperature (0.1) for consistency
- Token usage tracking built-in

## Development

### Project Structure
```
├── backend/
│   ├── main.py              # FastAPI app + legacy GAAR
│   ├── models.py            # SQLAlchemy models
│   ├── database.py          # DB connection
│   ├── routes.py            # API endpoints
│   ├── ai_analyzer.py       # OpenAI sentiment analysis
│   ├── sov_calculator.py    # Share-of-Voice logic
│   ├── trends_engine.py     # Trends & alerts
│   └── seed.py              # Database seeding
│
├── frontend/
│   ├── src/
│   │   ├── components/      # React components
│   │   ├── App.jsx          # Main app
│   │   └── main.jsx         # Entry point
│   └── package.json
│
├── static/                  # Static assets
├── templates/               # Jinja2 templates
└── README.md
```

### Adding New Features

**Add a new alert type:**
1. Update `trends_engine.py` `generate_alerts()`
2. Add handler in React `AlertsList.jsx`

**Add a new engine:**
1. Insert into `engines` table
2. Update seed script

## Deployment

The app is Replit-ready. Simply:
1. Set `OPENAI_API_KEY` in Replit Secrets
2. Click Run - backend starts automatically
3. Open terminal: `cd frontend && npm install && npm run dev`

## Testing Checklist

- [ ] POST `/api/ingest` stores answer and triggers analysis
- [ ] Analysis JSON parses reliably
- [ ] Mentions include client and competitors with confidences
- [ ] `/api/sov` returns sensible shares
- [ ] `/api/trends` returns WoW deltas
- [ ] `/api/alerts` shows drops/spikes and misrep flags
- [ ] React UI renders with graceful empty states
- [ ] All components handle loading/error states

## License

© 2025 3 Wired Minds. All rights reserved.
