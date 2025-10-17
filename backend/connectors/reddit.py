"""
Reddit API Connector
Searches Reddit for brand mentions in posts and comments
"""
import os
import httpx
from typing import Dict, Optional


REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "GAAR Intelligence Bot/1.0")


async def search_brand(brand: str, limit: int = 25, sort: str = "relevance") -> Dict:
    """
    Search Reddit for mentions of a brand.
    
    Args:
        brand: Brand name to search for
        limit: Maximum number of results (default: 25)
        sort: Sort order (relevance, hot, top, new, comments)
    
    Returns:
        Reddit API response JSON with search results
    """
    if not REDDIT_CLIENT_ID or not REDDIT_CLIENT_SECRET:
        return {
            "error": "Reddit API credentials not configured",
            "data": {"children": []}
        }
    
    try:
        # Get OAuth token
        async with httpx.AsyncClient() as client:
            auth_response = await client.post(
                "https://www.reddit.com/api/v1/access_token",
                auth=(REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET),
                data={"grant_type": "client_credentials"},
                headers={"User-Agent": REDDIT_USER_AGENT},
                timeout=10.0
            )
            auth_response.raise_for_status()
            token = auth_response.json().get("access_token")
            
            if not token:
                return {
                    "error": "Failed to get Reddit access token",
                    "data": {"children": []}
                }
            
            # Search Reddit
            headers = {
                "Authorization": f"Bearer {token}",
                "User-Agent": REDDIT_USER_AGENT
            }
            
            search_params = {
                "q": brand,
                "limit": limit,
                "sort": sort,
                "type": "link",
                "include_over_18": False
            }
            
            search_response = await client.get(
                "https://oauth.reddit.com/search",
                headers=headers,
                params=search_params,
                timeout=15.0
            )
            search_response.raise_for_status()
            
            return search_response.json()
    
    except httpx.HTTPError as e:
        return {
            "error": f"Reddit API error: {str(e)}",
            "data": {"children": []}
        }
    except Exception as e:
        return {
            "error": f"Error searching Reddit: {str(e)}",
            "data": {"children": []}
        }
