"""
Review Analyzer for multi-platform real estate agent reviews.
Provides stats, sentiment, and summarized insights.
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional

from openai import OpenAI


STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "has", "have", "had", "he", "her", "his", "i", "if", "in", "into", "is",
    "it", "its", "me", "my", "of", "on", "or", "our", "she", "so", "that",
    "the", "their", "them", "there", "they", "this", "to", "was", "we", "were",
    "with", "you", "your", "very", "also", "too", "will", "just", "than",
    "agent", "realtor", "real", "estate", "home", "house", "property", "team",
    "broker", "brokerage", "client", "clients", "buyer", "buyers", "seller",
    "sellers", "sale", "buying", "selling",
}

POSITIVE_WORDS = {
    "excellent", "amazing", "great", "fantastic", "outstanding", "helpful",
    "responsive", "knowledgeable", "professional", "friendly", "patient",
    "trustworthy", "reliable", "smooth", "easy", "quick", "efficient",
    "recommend", "recommended", "best", "impressed", "attentive", "honest",
    "supportive", "thorough", "organized", "skilled", "expert", "proactive",
}

NEGATIVE_WORDS = {
    "poor", "terrible", "awful", "bad", "disappointing", "unresponsive",
    "slow", "rude", "unprofessional", "confusing", "frustrating", "stressful",
    "late", "inaccurate", "dishonest", "pushy", "careless", "incompetent",
    "overpriced", "mistake", "delay", "missed", "never", "problem",
}

SYSTEM_PROMPT = (
    "You are a review analyst. Return only valid JSON with the exact keys "
    "requested. Do not include extra commentary or markdown."
)

USER_TEMPLATE = """
Analyze the following multi-platform reviews for a real estate agent: "{agent_name}".

Return JSON with keys:
- summary: string (<= 80 words)
- sentiment_score: float in [-1, 1]
- sentiment_label: one of ["negative", "neutral", "positive"]
- strengths: array of 3-6 short phrases
- issues: array of 3-6 short phrases
- opportunities: array of 2-4 short phrases
- topics: array of objects {{ "topic": string, "sentiment": "positive|neutral|negative", "count_estimate": int }}
- notable_quotes: array of up to 3 short quotes from reviews

Only use information from the reviews. If reviews are limited, keep lists shorter.

Reviews:
{review_text}
""".strip()


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def _normalize_rating(value: Optional[float], scale: Optional[int] = 5) -> Optional[float]:
    if value is None:
        return None
    try:
        rating = float(value)
    except (TypeError, ValueError):
        return None
    if scale is None or scale <= 0:
        scale = 5
    normalized = (rating / scale) * 5.0
    if normalized < 0:
        return None
    return round(min(5.0, normalized), 2)


def normalize_rating(value: Optional[float], scale: Optional[int] = 5) -> Optional[float]:
    return _normalize_rating(value, scale)


def _lexical_sentiment_score(text: str) -> float:
    tokens = _tokenize(text)
    if not tokens:
        return 0.0
    pos = sum(1 for t in tokens if t in POSITIVE_WORDS)
    neg = sum(1 for t in tokens if t in NEGATIVE_WORDS)
    if pos == 0 and neg == 0:
        return 0.0
    return (pos - neg) / (pos + neg)


def _label_from_score(score: float) -> str:
    if score >= 0.2:
        return "positive"
    if score <= -0.2:
        return "negative"
    return "neutral"


def _extract_top_terms(texts: List[str], limit: int = 12) -> List[str]:
    unigrams = Counter()
    bigrams = Counter()
    for text in texts:
        tokens = [t for t in _tokenize(text) if t not in STOPWORDS and len(t) > 2]
        if not tokens:
            continue
        unigrams.update(tokens)
        for i in range(len(tokens) - 1):
            bigram = f"{tokens[i]} {tokens[i + 1]}"
            bigrams[bigram] += 1
    terms: List[str] = []
    for term, count in bigrams.most_common():
        if count < 2:
            break
        terms.append(term)
        if len(terms) >= limit:
            return terms[:limit]
    for term, _ in unigrams.most_common():
        if term not in terms:
            terms.append(term)
        if len(terms) >= limit:
            break
    return terms[:limit]


def _clean_quote(text: str, limit: int = 180) -> str:
    text = re.sub(r"\s+", " ", text.strip())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def build_review_stats(reviews: List[Dict[str, Any]]) -> Dict[str, Any]:
    ratings: List[float] = []
    rating_distribution = {str(i): 0 for i in range(1, 6)}
    platform_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "count": 0,
        "avg_rating": None,
        "rating_distribution": {str(i): 0 for i in range(1, 6)},
        "latest_review": None,
        "_ratings": [],
    })

    created_dates = []
    texts = []

    for review in reviews:
        platform = (review.get("platform") or "unknown").lower()
        rating = _normalize_rating(review.get("rating"), review.get("rating_scale", 5))
        created_at = review.get("created_at")
        text = review.get("text") or ""

        texts.append(text)
        platform_stats[platform]["count"] += 1

        if isinstance(created_at, datetime):
            created_dates.append(created_at)
            latest = platform_stats[platform]["latest_review"]
            if latest is None or created_at > latest:
                platform_stats[platform]["latest_review"] = created_at

        if rating is not None:
            ratings.append(rating)
            platform_stats[platform]["_ratings"].append(rating)
            bucket = str(int(round(min(5, max(1, rating)))))
            rating_distribution[bucket] += 1
            platform_stats[platform]["rating_distribution"][bucket] += 1

    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else None
    for platform, stats in platform_stats.items():
        platform_ratings = stats.pop("_ratings", [])
        if platform_ratings:
            stats["avg_rating"] = round(sum(platform_ratings) / len(platform_ratings), 2)
        if isinstance(stats["latest_review"], datetime):
            stats["latest_review"] = stats["latest_review"].isoformat()

    date_range = None
    if created_dates:
        date_range = {
            "earliest": min(created_dates).isoformat(),
            "latest": max(created_dates).isoformat(),
        }

    top_terms = _extract_top_terms(texts)

    return {
        "count": len(reviews),
        "avg_rating": avg_rating,
        "rating_distribution": rating_distribution,
        "platforms": dict(platform_stats),
        "date_range": date_range,
        "top_keywords": top_terms,
        "rating_coverage": round(len(ratings) / len(reviews), 3) if reviews else 0.0,
    }


def _summarize_with_llm(agent_name: str, reviews: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    client = OpenAI(api_key=api_key)

    snippets = []
    for review in reviews[:25]:
        platform = (review.get("platform") or "unknown").title()
        rating_value = _normalize_rating(review.get("rating"), review.get("rating_scale", 5))
        rating_text = f"{rating_value}/5" if isinstance(rating_value, (int, float)) else "unrated"
        text = _clean_quote(review.get("text") or "", limit=320)
        if text:
            snippets.append(f"[{platform} | {rating_text}] {text}")

    review_text = "\n".join(snippets)[:12000]
    if not review_text:
        return None

    prompt = USER_TEMPLATE.format(agent_name=agent_name, review_text=review_text)

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        result = json.loads(response.choices[0].message.content)
        result["_meta"] = {
            "model": response.model,
            "tokens_used": response.usage.total_tokens,
        }
        return result
    except Exception:
        return None


def _heuristic_summary(agent_name: str, reviews: List[Dict[str, Any]], stats: Dict[str, Any]) -> Dict[str, Any]:
    positive_texts = []
    negative_texts = []
    neutral_texts = []
    rating_scores = []
    text_scores = []

    for review in reviews:
        text = review.get("text") or ""
        rating = _normalize_rating(review.get("rating"), review.get("rating_scale", 5))
        text_score = _lexical_sentiment_score(text)
        text_scores.append(text_score)
        if rating is not None:
            rating_score = max(-1.0, min(1.0, (rating - 3.0) / 2.0))
            rating_scores.append(rating_score)
            if rating >= 4:
                positive_texts.append(text)
            elif rating <= 2:
                negative_texts.append(text)
            else:
                neutral_texts.append(text)
        else:
            if text_score >= 0.2:
                positive_texts.append(text)
            elif text_score <= -0.2:
                negative_texts.append(text)
            else:
                neutral_texts.append(text)

    rating_score = None
    if rating_scores:
        rating_score = sum(rating_scores) / len(rating_scores)

    text_score = 0.0
    if text_scores:
        text_score = sum(text_scores) / len(text_scores)

    if rating_score is not None:
        sentiment_score = round((0.7 * rating_score) + (0.3 * text_score), 3)
    else:
        sentiment_score = round(text_score, 3)

    sentiment_label = _label_from_score(sentiment_score)

    strengths = _extract_top_terms(positive_texts, limit=6)
    issues = _extract_top_terms(negative_texts, limit=6)
    topics = _extract_top_terms(positive_texts + negative_texts + neutral_texts, limit=8)

    if not strengths and stats.get("top_keywords"):
        strengths = stats["top_keywords"][:4]

    opportunities = []
    if issues:
        opportunities = [f"Improve {issue}" for issue in issues[:3]]
    else:
        opportunities = [
            "Encourage more recent reviews",
            "Highlight success stories in listings",
        ]

    quotes = []
    for text in positive_texts[:2] + negative_texts[:1]:
        quote = _clean_quote(text)
        if quote:
            quotes.append(quote)
        if len(quotes) >= 3:
            break

    summary_parts = []
    avg_rating = stats.get("avg_rating")
    if avg_rating is not None:
        summary_parts.append(f"Average rating {avg_rating}/5")
    summary_parts.append(f"{stats.get('count', 0)} reviews")
    platforms = list(stats.get("platforms", {}).keys())
    if platforms:
        summary_parts.append(f"across {', '.join(sorted(platforms))}")
    summary = f"{agent_name}: " + ", ".join(summary_parts) + "."
    if strengths:
        summary += f" Common praise mentions {', '.join(strengths[:3])}."
    if issues:
        summary += f" Common concerns mention {', '.join(issues[:2])}."

    return {
        "summary": summary.strip(),
        "sentiment_score": sentiment_score,
        "sentiment_label": sentiment_label,
        "strengths": strengths[:6],
        "issues": issues[:6],
        "opportunities": opportunities[:4],
        "topics": [
            {"topic": term, "sentiment": "neutral", "count_estimate": 0}
            for term in topics[:6]
        ],
        "notable_quotes": quotes,
        "method": "heuristic",
    }


def analyze_reviews(agent_name: str, reviews: List[Dict[str, Any]]) -> Dict[str, Any]:
    stats = build_review_stats(reviews)
    llm_result = _summarize_with_llm(agent_name, reviews)
    if llm_result:
        llm_result.setdefault("method", "openai")
        return {"stats": stats, "analysis": llm_result}
    return {"stats": stats, "analysis": _heuristic_summary(agent_name, reviews, stats)}
