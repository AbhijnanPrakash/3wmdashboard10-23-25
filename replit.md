# GAAR™ Phase 1 — AI Search Visibility Dashboard

## Overview

This is a single-file FastAPI application that provides an AI Search Visibility Dashboard implementing the GAAR™ Phase 1 audit framework. The application allows users to analyze websites and keywords for AI search optimization by crawling web content, extracting key metrics, and evaluating them through multiple Large Language Model (LLM) providers. The system generates comprehensive visibility scores and provides actionable insights for improving AI search performance.

The application is designed as a complete solution that can be deployed on Replit with minimal setup, featuring a web-based dashboard for inputting URLs or keywords, real-time analysis through multiple AI providers, and export capabilities for results.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Application Framework
- **Single-file FastAPI application** (`app.py`) designed for easy deployment on Replit
- **Template-based frontend** using Jinja2 with embedded HTML/CSS/JavaScript
- **Asynchronous processing** for web crawling and LLM API calls
- **Modular LLM adapter pattern** supporting multiple AI providers

### Web Crawling Engine
- **Domain-scoped crawler** that respects same-domain boundaries
- **Configurable crawl depth** (default 3 pages) to balance thoroughness with performance
- **Content extraction** using BeautifulSoup4 and optional readability-lxml for cleaner text
- **Rate limiting and error handling** for robust web scraping

### AI Evaluation System
- **Multi-provider LLM integration** supporting OpenAI, Anthropic, and Google APIs
- **Fallback mock LLM** with heuristic scoring when no API keys are provided
- **GAAR™ Phase 1 audit framework** implementation with weighted scoring across multiple dimensions
- **Pluggable provider architecture** allowing easy addition of new LLM services

### Scoring and Analytics
- **Dimensional scoring system** evaluating content across multiple AI search visibility factors
- **Provider comparison engine** showing score variations across different LLMs
- **Aggregated visibility score** (0-100) combining all evaluation dimensions
- **Export functionality** supporting both JSON and CSV formats for further analysis

### Frontend Architecture
- **Responsive web interface** with dark theme and modern CSS styling
- **Real-time form processing** for URL and keyword input
- **Interactive dashboard** displaying scores, comparisons, and detailed breakdowns
- **Export controls** for downloading analysis results

## External Dependencies

### Core Web Framework
- **FastAPI** - Main web framework for API endpoints and request handling
- **Uvicorn** - ASGI server for running the FastAPI application
- **Jinja2** - Template engine for rendering HTML responses

### Web Scraping and Content Processing
- **httpx** - Async HTTP client for web crawling and API requests
- **BeautifulSoup4** - HTML parsing and content extraction
- **lxml** - XML/HTML parser backend for BeautifulSoup
- **readability-lxml** (optional) - Enhanced text extraction and content cleaning

### LLM Provider APIs
- **OpenAI API** - GPT models for content evaluation (requires OPENAI_API_KEY)
- **Anthropic API** - Claude models for analysis (requires ANTHROPIC_API_KEY)  
- **Google AI API** - Gemini models for scoring (requires GOOGLE_API_KEY)

### Data Handling
- **python-multipart** - Form data processing for file uploads and complex forms
- **Built-in CSV/JSON modules** - Data export and serialization

### Deployment Platform
- **Replit** - Target deployment platform with integrated secrets management
- **Environment variables** - API key configuration through Replit Secrets