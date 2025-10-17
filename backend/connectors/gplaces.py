"""
Google Places API Connector
Retrieves reviews from Google Places for brand sentiment analysis
"""
import os
import httpx
from typing import Dict, List, Optional


GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY", "")


async def place_reviews(place_id: str, max_reviews: int = 50) -> Dict:
    """
    Get reviews for a Google Place.
    
    Args:
        place_id: Google Place ID
        max_reviews: Maximum number of reviews to retrieve
    
    Returns:
        Dictionary with 'reviews' list containing review data
    """
    if not GOOGLE_PLACES_API_KEY:
        return {
            "reviews": [],
            "error": "Google Places API key not configured"
        }
    
    url = "https://maps.googleapis.com/maps/api/place/details/json"
    params = {
        "place_id": place_id,
        "key": GOOGLE_PLACES_API_KEY,
        "fields": "reviews,name,rating"
    }
    
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            
            if data.get("status") != "OK":
                return {
                    "reviews": [],
                    "error": f"Google Places API error: {data.get('status')}"
                }
            
            result = data.get("result", {})
            reviews = result.get("reviews", [])
            
            # Format reviews
            formatted_reviews = []
            for review in reviews[:max_reviews]:
                formatted_reviews.append({
                    "author_name": review.get("author_name"),
                    "rating": review.get("rating"),
                    "text": review.get("text", ""),
                    "time": review.get("time"),
                    "relative_time": review.get("relative_time_description")
                })
            
            return {
                "reviews": formatted_reviews,
                "place_name": result.get("name"),
                "overall_rating": result.get("rating")
            }
    
    except httpx.HTTPError as e:
        return {
            "reviews": [],
            "error": f"HTTP error: {str(e)}"
        }
    except Exception as e:
        return {
            "reviews": [],
            "error": f"Error retrieving reviews: {str(e)}"
        }
