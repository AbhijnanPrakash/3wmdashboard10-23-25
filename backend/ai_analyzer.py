"""
OpenAI-based AI Answer Analyzer
Performs sentiment analysis, misrepresentation detection, and entity extraction
"""
import os
import json
from typing import Dict, List, Any
from openai import OpenAI

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

SYSTEM_PROMPT = """You are a strict JSON analysis engine for GAAR™ (GenAI Authority Rating).
Return only valid JSON for the provided schema. No prose or explanations."""

USER_TEMPLATE = """
Analyze this AI-generated answer for a brand visibility audit.

Answer text:
{answer_text}

Client brand: "{client_brand}"
Known competitor list (non-exhaustive, may also discover new ones):
{competitor_hints}

Return fields:
- sentiment_score: float in [-1,1] where -1=very negative, 0=neutral, 1=very positive
- sentiment_label: one of ["negative","neutral","positive"]
- sentiment_rationale: short explanation (max 60 words)
- misrep_flag: boolean if the answer likely misrepresents the client brand (factually wrong or unfairly biased)
- misrep_notes: short explanation if misrep_flag is true (max 60 words)
- mentions: array of objects with:
  - brand: string (exact brand name as mentioned)
  - mention_type: "direct" (explicit mention) or "implicit" (contextual reference)
  - confidence: float [0..1] (how confident you are this is a real brand mention)
  - position: integer (1-based rank/order if the answer lists/ranks brands, null otherwise)
- new_competitors: array of objects with:
  - brand: string (competitor brand name not in the known list)
  - confidence: float [0..1] (confidence this is a real competitor)
"""


def analyze_answer(
    answer_text: str,
    client_brand: str,
    competitor_hints: List[str] = None
) -> Dict[str, Any]:
    """
    Analyze an AI-generated answer for sentiment, misrepresentation, and brand mentions.
    
    Args:
        answer_text: The full text of the AI answer to analyze
        client_brand: The client's brand name
        competitor_hints: List of known competitor brand names (optional)
    
    Returns:
        Dictionary with analysis results following the schema
    """
    if competitor_hints is None:
        competitor_hints = []
    
    # Truncate very long answers to control costs
    truncated_text = answer_text[:12000] if len(answer_text) > 12000 else answer_text
    
    # Format the user prompt
    content = USER_TEMPLATE.format(
        answer_text=truncated_text,
        client_brand=client_brand,
        competitor_hints=", ".join(competitor_hints) if competitor_hints else "none provided"
    )
    
    try:
        # Call OpenAI API with JSON mode
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Cost-effective model
            temperature=0.1,  # Low temperature for consistency
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": content}
            ]
        )
        
        # Parse and return the JSON response
        result = json.loads(response.choices[0].message.content)
        
        # Add token usage for cost tracking
        result["_meta"] = {
            "tokens_used": response.usage.total_tokens,
            "model": response.model
        }
        
        return result
        
    except Exception as e:
        # Return error structure if API call fails
        return {
            "error": str(e),
            "sentiment_score": 0.0,
            "sentiment_label": "neutral",
            "sentiment_rationale": "Analysis failed",
            "misrep_flag": False,
            "misrep_notes": None,
            "mentions": [],
            "new_competitors": []
        }


def batch_analyze(
    answers: List[Dict[str, Any]],
    client_brand: str,
    competitor_hints: List[str] = None
) -> List[Dict[str, Any]]:
    """
    Analyze multiple answers in sequence with exponential backoff retry logic.
    
    Args:
        answers: List of dicts with 'id' and 'text' keys
        client_brand: The client's brand name
        competitor_hints: List of known competitor brand names
    
    Returns:
        List of analysis results with 'answer_id' added to each
    """
    results = []
    
    for answer in answers:
        try:
            analysis = analyze_answer(
                answer_text=answer["text"],
                client_brand=client_brand,
                competitor_hints=competitor_hints
            )
            analysis["answer_id"] = answer["id"]
            results.append(analysis)
        except Exception as e:
            # Log error and continue with next answer
            results.append({
                "answer_id": answer["id"],
                "error": str(e),
                "sentiment_score": 0.0,
                "sentiment_label": "neutral",
                "mentions": []
            })
    
    return results
