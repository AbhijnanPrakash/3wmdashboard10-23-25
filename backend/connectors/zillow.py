"""
Zillow profile review connector (best-effort HTML parsing).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup


TEXT_KEYS = ["reviewBody", "reviewText", "text", "comment", "body", "review"]
RATING_KEYS = ["rating", "ratingValue", "rating_value", "ratingScore"]
DATE_KEYS = ["date", "datePublished", "created", "createdAt", "created_at", "time"]
AUTHOR_KEYS = ["author", "reviewer", "reviewerName", "displayName", "name"]
ID_KEYS = ["id", "reviewId", "review_id", "reviewID", "identifier"]


def _parse_datetime(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        return value
    if isinstance(value, (int, float)):
        # Heuristic: seconds vs milliseconds
        seconds = float(value)
        if seconds > 10_000_000_000:
            seconds = seconds / 1000.0
        try:
            return datetime.utcfromtimestamp(seconds)
        except (ValueError, OSError):
            return None
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _first_string(obj: Dict[str, Any], keys: List[str]) -> Optional[str]:
    for key in keys:
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _extract_rating(obj: Dict[str, Any]) -> Optional[float]:
    rating = None
    for key in RATING_KEYS:
        value = obj.get(key)
        if isinstance(value, (int, float, str)):
            try:
                rating = float(value)
                break
            except ValueError:
                continue
        if isinstance(value, dict):
            nested = _extract_rating(value)
            if nested is not None:
                rating = nested
                break

    if rating is None and isinstance(obj.get("reviewRating"), dict):
        rating = _extract_rating(obj.get("reviewRating"))

    return rating


def _extract_author(obj: Dict[str, Any]) -> Optional[str]:
    author = _first_string(obj, AUTHOR_KEYS)
    if author:
        return author
    author_obj = obj.get("author")
    if isinstance(author_obj, dict):
        return _first_string(author_obj, AUTHOR_KEYS)
    return None


def _extract_id(obj: Dict[str, Any]) -> Optional[str]:
    value = _first_string(obj, ID_KEYS)
    if value:
        return value
    for key in ID_KEYS:
        raw = obj.get(key)
        if raw is not None:
            return str(raw)
    return None


def _normalize_review(obj: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    text = _first_string(obj, TEXT_KEYS)
    rating = _extract_rating(obj)
    created_at = None
    for key in DATE_KEYS:
        if key in obj:
            created_at = _parse_datetime(obj.get(key))
            if created_at:
                break
    author = _extract_author(obj)
    source_id = _extract_id(obj)

    if not text:
        return None

    if not source_id:
        fingerprint = f"{text}|{rating}|{created_at}".encode("utf-8")
        source_id = hashlib.sha1(fingerprint).hexdigest()[:16]

    return {
        "text": text,
        "rating": rating,
        "created_at": created_at,
        "author": author,
        "source_id": source_id,
    }


def _collect_reviews(data: Any, reviews: List[Dict[str, Any]]):
    if isinstance(data, dict):
        for key, value in data.items():
            if key.lower() in {"reviews", "review", "agentreviews"} and isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        normalized = _normalize_review(item)
                        if normalized:
                            reviews.append(normalized)
            if isinstance(value, (dict, list)):
                _collect_reviews(value, reviews)
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, (dict, list)):
                _collect_reviews(item, reviews)


def _extract_ld_json_reviews(soup: BeautifulSoup, reviews: List[Dict[str, Any]]):
    scripts = soup.find_all("script", type="application/ld+json")
    for script in scripts:
        if not script.string:
            continue
        try:
            data = json.loads(script.string)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            _collect_reviews(data, reviews)
        elif isinstance(data, list):
            for item in data:
                _collect_reviews(item, reviews)


async def fetch_profile_reviews(profile_url: str, max_reviews: int = 50) -> Dict[str, Any]:
    if not profile_url:
        return {"reviews": [], "error": "profile_url is required"}

    hostname = urlparse(profile_url).netloc.lower()
    if "zillow.com" not in hostname:
        return {"reviews": [], "error": "Not a Zillow URL"}

    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            response = await client.get(profile_url, headers=headers)
            response.raise_for_status()
            html = response.text
    except httpx.HTTPError as exc:
        return {"reviews": [], "error": f"HTTP error: {exc}"}
    except Exception as exc:
        return {"reviews": [], "error": f"Error fetching Zillow profile: {exc}"}

    soup = BeautifulSoup(html, "lxml")
    reviews: List[Dict[str, Any]] = []

    next_data = soup.find("script", id="__NEXT_DATA__")
    if next_data and next_data.string:
        try:
            data = json.loads(next_data.string)
            _collect_reviews(data, reviews)
        except json.JSONDecodeError:
            pass

    _extract_ld_json_reviews(soup, reviews)

    # Deduplicate by source_id
    unique = {}
    for review in reviews:
        source_id = review.get("source_id")
        if source_id and source_id not in unique:
            unique[source_id] = review

    normalized = list(unique.values())

    return {
        "reviews": normalized[:max_reviews],
        "count": len(normalized),
        "source": "zillow",
    }
