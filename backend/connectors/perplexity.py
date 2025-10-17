"""
Perplexity AI Connector
Uses Perplexity's API to get real AI-generated answers with citations
"""
import os
import httpx
from typing import Dict, List, Optional

PERPLEXITY_API_KEY = os.getenv("PERPLEXITY_API_KEY", "")
PERPLEXITY_API_URL = "https://api.perplexity.ai/chat/completions"


async def ask(prompt: str, model: str = "llama-3.1-sonar-small-128k-online") -> Dict:
    """
    Ask Perplexity AI a question and get an answer with citations.
    
    Args:
        prompt: The question to ask
        model: Perplexity model to use (default: llama-3.1-sonar-small-128k-online)
    
    Returns:
        Dictionary with 'answer' and 'citations' fields
    """
    if not PERPLEXITY_API_KEY:
        return {
            "answer": "[Perplexity API key not configured]",
            "citations": None,
            "error": "Missing PERPLEXITY_API_KEY"
        }
    
    headers = {
        "Authorization": f"Bearer {PERPLEXITY_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "Be precise and informative. Provide specific examples when mentioning brands or companies."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "max_tokens": 1000,
        "temperature": 0.2,
        "return_citations": True,
        "return_images": False
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(PERPLEXITY_API_URL, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            answer_text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            citations = data.get("citations", [])
            
            return {
                "answer": answer_text,
                "citations": citations if citations else None
            }
    
    except httpx.HTTPError as e:
        return {
            "answer": f"[Perplexity API error: {str(e)}]",
            "citations": None,
            "error": str(e)
        }
    except Exception as e:
        return {
            "answer": f"[Error querying Perplexity: {str(e)}]",
            "citations": None,
            "error": str(e)
        }
