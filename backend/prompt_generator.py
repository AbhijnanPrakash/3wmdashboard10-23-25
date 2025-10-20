"""
Dynamic Prompt Generator for GAAR Intelligence Platform

Crawls a company website, extracts brand context, builds a Brand Intelligence Profile,
and generates contextual AI prompts for visibility auditing.
"""
import httpx
import json
import ipaddress
import socket
from typing import Dict, List, Tuple, Any
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from openai import AsyncOpenAI


def validate_and_resolve_url(url: str) -> Tuple[bool, str, str]:
    """
    Validate URL for security (prevent SSRF attacks) and return validated IP.
    Only allows HTTPS from public domains.
    Resolves DNS to check for private IPs and returns the safe IP to use.
    
    Returns:
        (is_valid, validated_ip, hostname)
    """
    try:
        parsed = urlparse(url)
        
        if parsed.scheme not in ["https"]:
            return (False, "", "")
        
        hostname = parsed.hostname
        if not hostname:
            return (False, "", "")
        
        blocked_keywords = ["localhost", "metadata", "internal", "169.254"]
        if any(keyword in hostname.lower() for keyword in blocked_keywords):
            return (False, "", "")
        
        validated_ip = None
        
        try:
            ip_obj = ipaddress.ip_address(hostname)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
                return (False, "", "")
            validated_ip = hostname
        except ValueError:
            try:
                resolved_ips = socket.getaddrinfo(hostname, None, socket.AF_INET)
                if not resolved_ips:
                    return (False, "", "")
                
                for result in resolved_ips:
                    ip_str = result[4][0]
                    ip_obj = ipaddress.ip_address(ip_str)
                    if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
                        return (False, "", "")
                
                validated_ip = resolved_ips[0][4][0]
                
            except (socket.gaierror, ValueError):
                return (False, "", "")
        
        return (True, validated_ip, hostname)
        
    except Exception:
        return (False, "", "")


async def fetch_page(client: httpx.AsyncClient, url: str) -> Tuple[str, Dict[str, Any]]:
    """
    Fetch a page and extract structured brand context.
    Uses hostname-based fetching with TLS verification enabled.
    """
    try:
        headers = {
            "User-Agent": "GAAR-Bot/1.0 (Brand Intelligence Crawler)"
        }
        
        r = await client.get(
            url,
            headers=headers,
            timeout=20,
            follow_redirects=False
        )
        r.raise_for_status()
        html = r.text
        soup = BeautifulSoup(html, "lxml")
        
        for tag in soup(["script", "style", "noscript", "nav", "footer"]):
            tag.extract()
        
        context = {
            "url": url,
            "title": soup.title.string if soup.title else "",
            "headings": [h.get_text(strip=True) for h in soup.find_all(["h1", "h2", "h3"])[:10]],
            "meta_description": "",
            "text_content": " ".join(soup.get_text(" ", strip=True).split())[:4000]
        }
        
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            try:
                content = meta_desc.get("content", "")  # type: ignore
                if content:
                    context["meta_description"] = content
            except (AttributeError, TypeError):
                pass
        
        return html, context
        
    except Exception as e:
        return "", {"url": url, "error": str(e)}


async def crawl_website(base_url: str, max_pages: int = 5) -> List[Dict[str, Any]]:
    """
    Crawl a website and extract brand context from key pages.
    Validates URL for SSRF protection before crawling.
    Targets: /, /about, /products, /services, /solutions
    
    Security: Uses DNS validation + redirect blocking + HTTPS-only.
    Note: Theoretical DNS rebinding risk remains (extremely rare attack).
    """
    is_valid, _, _ = validate_and_resolve_url(base_url)
    if not is_valid:
        raise ValueError(f"Invalid or unsafe URL: {base_url}")
    
    parsed = urlparse(base_url)
    base_domain = f"{parsed.scheme}://{parsed.netloc}"
    
    target_paths = [
        "/",
        "/about",
        "/about-us",
        "/products",
        "/services",
        "/solutions",
        "/features"
    ]
    
    urls_to_crawl = [base_url]
    for path in target_paths:
        urls_to_crawl.append(f"{base_domain}{path}")
    
    urls_to_crawl = list(dict.fromkeys(urls_to_crawl))[:max_pages]
    
    pages = []
    async with httpx.AsyncClient(follow_redirects=False) as client:
        for url in urls_to_crawl:
            html, context = await fetch_page(client, url)
            if html and "error" not in context:
                pages.append(context)
    
    return pages


def merge_brand_context(pages: List[Dict[str, Any]]) -> str:
    """Merge crawled pages into a single brand context block."""
    parts = []
    
    for page in pages:
        if page.get("title"):
            parts.append(f"Page Title: {page['title']}")
        
        if page.get("meta_description"):
            parts.append(f"Description: {page['meta_description']}")
        
        if page.get("headings"):
            parts.append(f"Key Points: {', '.join(page['headings'][:5])}")
        
        if page.get("text_content"):
            parts.append(page["text_content"][:1500])
    
    merged = "\n\n".join(parts)
    return merged[:4000]


async def build_brand_intelligence_profile(
    company_name: str,
    industry: str,
    keyword: str,
    brand_context: str,
    api_key: str
) -> Dict[str, Any]:
    """
    Use GPT-4o-mini to extract a structured Brand Intelligence Profile (BIP).
    """
    client = AsyncOpenAI(api_key=api_key)
    
    prompt = f"""Extract a structured brand profile from the following website data.
Focus on: brand description, product types, target audience, tone, and key differentiators.

Company Name: {company_name}
Industry: {industry}
Keyword: {keyword}

Website Content:
{brand_context}

Return a JSON object with these fields:
- brand_summary: string (1-2 sentences)
- target_audience: string (comma-separated)
- tone: string (descriptive adjectives)
- key_differentiators: array of strings (3-5 items)
"""
    
    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": "You are a brand intelligence analyst. Extract structured profiles from website content. Always return valid JSON."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,
            max_tokens=800
        )
        
        content = response.choices[0].message.content or "{}"
        bip = json.loads(content)
        return bip
        
    except Exception as e:
        return {
            "brand_summary": f"{company_name} operates in the {industry} industry.",
            "target_audience": "businesses, professionals",
            "tone": "professional",
            "key_differentiators": [keyword],
            "error": str(e)
        }


async def generate_contextual_prompts(
    company_name: str,
    industry: str,
    keyword: str,
    bip: Dict[str, Any],
    api_key: str,
    count: int = 15
) -> List[Dict[str, str]]:
    """
    Generate brand-specific AI prompts using the Brand Intelligence Profile.
    Returns a list of prompts with categories.
    """
    client = AsyncOpenAI(api_key=api_key)
    
    brand_summary = bip.get("brand_summary", "")
    target_audience = bip.get("target_audience", "")
    differentiators = bip.get("key_differentiators", [])
    
    prompt = f"""Generate {count} diverse prompts that users might ask about this company or its industry.
Each question should be realistic, concise, and reveal how AI might describe or compare the brand.

Include a mix of:
- Brand-specific questions (about {company_name} directly)
- Comparison questions (vs competitors)
- Industry questions (best tools in {industry})
- Feature questions (about specific capabilities)

Company: {company_name}
Industry: {industry}
Keyword: {keyword}
Brand Summary: {brand_summary}
Target Audience: {target_audience}
Key Differentiators: {', '.join(differentiators)}

Return a JSON object with a "prompts" array. Each item should have:
- prompt_text: the actual question
- category: one of [brand_specific, comparison, industry, feature]

Example:
{{"prompts": [
  {{"prompt_text": "What makes {company_name} different from competitors?", "category": "comparison"}},
  {{"prompt_text": "Best {keyword} tools for {target_audience}", "category": "industry"}}
]}}
"""
    
    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": "You are GAAR™, an AI visibility auditor. Generate realistic prompts that users would ask AI engines. Always return valid JSON."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=1500
        )
        
        content = response.choices[0].message.content or '{"prompts": []}'
        result = json.loads(content)
        prompts = result.get("prompts", [])
        
        return prompts[:count]
        
    except Exception as e:
        base_prompts = [
            {"prompt_text": f"What is {company_name}?", "category": "brand_specific"},
            {"prompt_text": f"How does {company_name} work?", "category": "brand_specific"},
            {"prompt_text": f"Is {company_name} good for small businesses?", "category": "brand_specific"},
            {"prompt_text": f"What are the key features of {company_name}?", "category": "feature"},
            {"prompt_text": f"Best {keyword} tools in {industry}", "category": "industry"},
            {"prompt_text": f"Top {keyword} solutions for 2025", "category": "industry"},
            {"prompt_text": f"Compare {company_name} with competitors", "category": "comparison"},
            {"prompt_text": f"What makes {company_name} different?", "category": "comparison"},
            {"prompt_text": f"{company_name} vs other {keyword} platforms", "category": "comparison"},
            {"prompt_text": f"Who should use {company_name}?", "category": "brand_specific"},
            {"prompt_text": f"{company_name} pricing and plans", "category": "feature"},
            {"prompt_text": f"Is {company_name} worth it?", "category": "brand_specific"},
            {"prompt_text": f"Best {industry} tools for startups", "category": "industry"},
            {"prompt_text": f"How to choose the right {keyword}", "category": "industry"},
            {"prompt_text": f"{company_name} customer reviews and ratings", "category": "brand_specific"}
        ]
        return base_prompts[:count]


async def generate_prompts_from_website(
    company_name: str,
    website: str,
    keyword: str,
    industry: str,
    api_key: str,
    prompt_count: int = 15
) -> Dict[str, Any]:
    """
    Complete pipeline: Crawl → Extract → Build BIP → Generate Prompts.
    
    Returns:
    {
        "brand": str,
        "bip": dict,
        "prompts": list,
        "generated_count": int
    }
    """
    pages = await crawl_website(website, max_pages=5)
    
    if not pages:
        return {
            "error": "Failed to crawl website. Please check the URL.",
            "brand": company_name,
            "prompts": []
        }
    
    brand_context = merge_brand_context(pages)
    
    bip = await build_brand_intelligence_profile(
        company_name, industry, keyword, brand_context, api_key
    )
    
    prompts = await generate_contextual_prompts(
        company_name, industry, keyword, bip, api_key, count=prompt_count
    )
    
    return {
        "brand": company_name,
        "website": website,
        "industry": industry,
        "keyword": keyword,
        "bip": bip,
        "prompts": prompts,
        "generated_count": len(prompts)
    }
