"""
Pulse AI News - FastAPI Backend
Serves both the frontend (index.html) and live news API.

HOW TO RUN:
    1. pip install -r requirements.txt
    2. Add your API key in .env file
    3. python -m uvicorn main:app --reload --port 8000
    4. Open browser: http://localhost:8000
"""

import os
import httpx
from fastapi import FastAPI, Query, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Pulse AI News API", version="1.0.0")

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ── CONFIG ────────────────────────────────────────────────────────────────────
NEWS_API_KEY  = os.getenv("NEWS_API_KEY", "")
NEWS_API_BASE = "https://newsapi.org/v2"

CATEGORY_MAP = {
    "all":           "general",
    "technology":    "technology",
    "business":      "business",
    "sports":        "sports",
    "science":       "science",
    "health":        "health",
    "entertainment": "entertainment",
    "politics":      "politics",
    "world":         "general",
}

# Gradient colors per category (used in frontend cards)
CATEGORY_GRADIENTS = {
    "technology":    "linear-gradient(135deg,#0f172a,#1e3a5f)",
    "business":      "linear-gradient(135deg,#1a1a2e,#16213e)",
    "sports":        "linear-gradient(135deg,#1c1c3a,#2d1b69)",
    "science":       "linear-gradient(135deg,#0d1b2a,#1b2838)",
    "health":        "linear-gradient(135deg,#1a2332,#0f2027)",
    "entertainment": "linear-gradient(135deg,#2d1f3d,#1a1a2e)",
    "politics":      "linear-gradient(135deg,#1b2838,#0d1b2a)",
    "world":         "linear-gradient(135deg,#0f2027,#203a43)",
    "general":       "linear-gradient(135deg,#0f172a,#1e3a5f)",
}

# ── MODELS ────────────────────────────────────────────────────────────────────
class Article(BaseModel):
    title:        str
    description:  Optional[str] = ""
    url:          str
    source:       str
    published_at: str
    category:     str
    image_url:    Optional[str] = None
    gradient:     str

class NewsResponse(BaseModel):
    provider:      str
    category:      str
    total_results: int
    articles:      list[Article]

# ── API ROUTES ────────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "newsapi_key_set": bool(NEWS_API_KEY),
    }


@app.get("/api/news", response_model=NewsResponse)
async def get_news(
    category:  str           = Query(default="all"),
    page_size: int           = Query(default=9, ge=1, le=50),
    page:      int           = Query(default=1, ge=1),
    language:  str           = Query(default="en"),
    q:         Optional[str] = Query(default=None),
):
    if not NEWS_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="NEWS_API_KEY is missing. Add it to your .env file."
        )

    cat_key  = category.lower()
    api_cat  = CATEGORY_MAP.get(cat_key, "general")
    gradient = CATEGORY_GRADIENTS.get(cat_key, CATEGORY_GRADIENTS["general"])

    async with httpx.AsyncClient(timeout=10.0) as client:
        if q:
            params = {
                "q":        q,
                "language": language,
                "pageSize": page_size,
                "page":     page,
                "apiKey":   NEWS_API_KEY,
            }
            url = f"{NEWS_API_BASE}/everything"
        else:
            params = {
                "category": api_cat,
                "language": language,
                "pageSize": page_size,
                "page":     page,
                "apiKey":   NEWS_API_KEY,
            }
            url = f"{NEWS_API_BASE}/top-headlines"

        resp = await client.get(url, params=params)

        if resp.status_code == 401:
            raise HTTPException(status_code=401, detail="Invalid API key. Check your .env file.")
        if resp.status_code != 200:
            raise HTTPException(status_code=resp.status_code, detail=resp.text)

        data     = resp.json()
        articles = []

        for a in data.get("articles", []):
            # Skip articles with missing/removed content
            if not a.get("title") or a.get("title") == "[Removed]":
                continue
            articles.append(Article(
                title        = a.get("title") or "Untitled",
                description  = a.get("description") or "No description available.",
                url          = a.get("url") or "#",
                source       = a.get("source", {}).get("name") or "Unknown",
                published_at = a.get("publishedAt") or "",
                category     = cat_key.title() if cat_key != "all" else "General",
                image_url    = a.get("urlToImage"),
                gradient     = gradient,
            ))

        return NewsResponse(
            provider      = "newsapi",
            category      = cat_key.title(),
            total_results = data.get("totalResults", len(articles)),
            articles      = articles,
        )


@app.get("/api/news/search", response_model=NewsResponse)
async def search_news(
    q:         str = Query(...),
    page_size: int = Query(default=9, ge=1, le=50),
    language:  str = Query(default="en"),
):
    return await get_news(q=q, page_size=page_size, language=language)


# ── SERVE FRONTEND ────────────────────────────────────────────────────────────
# This must be LAST — serves index.html for all other routes
@app.get("/")
async def serve_frontend():
    return FileResponse("index.html")