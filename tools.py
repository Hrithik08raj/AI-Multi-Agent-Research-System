import os
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from langchain.tools import tool
from tavily import TavilyClient

load_dotenv()

_tavily_client: TavilyClient | None = None

_SCRAPE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8,*/*;q=0.5",
    "Accept-Language": "en-US,en;q=0.9",
}


def _get_tavily() -> TavilyClient:
    """Return a lazily initialized Tavily client after verifying the API key."""
    global _tavily_client
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key:
        raise ValueError("TAVILY_API_KEY is missing. Add it to your .env file.")
    if _tavily_client is None:
        _tavily_client = TavilyClient(api_key=api_key)
    return _tavily_client


@tool
def web_search(query: str) -> str:
    """Search the web for recent and reliable information on a topic. Return titles, URLs, and snippets."""
    try:
        results = _get_tavily().search(query=query, max_results=5)
    except Exception as e:
        return f"Search failed: {e}"

    items = results.get("results") or []
    if not items:
        return "No search results found."

    out = []
    for r in items:
        title = r.get("title", "Untitled")
        url = r.get("url", "")
        snippet = (r.get("content") or "")[:500].strip()
        out.append(f"Title : {title}\nURL : {url}\nsnippet : {snippet}\n")

    return "\n----\n".join(out)


@tool
def scrape_url(url: str) -> str:
    """Scrape and return clean text content from a given HTTP/HTTPS URL for deeper reading."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return f"Could not scrape URL ({url}): invalid HTTP/HTTPS URL."

    try:
        resp = requests.get(url.strip(), timeout=12, headers=_SCRAPE_HEADERS)
        resp.raise_for_status()
    except Exception as e:
        return f"Could not scrape URL ({url}): {e}"

    if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
        resp.encoding = resp.apparent_encoding or "utf-8"

    content_type = (resp.headers.get("Content-Type") or "").lower()
    if any(t in content_type for t in ("text/plain", "application/json")):
        text = resp.text.strip()
        return text[:5000] if text else "Page loaded but contained no readable text."

    if content_type and "html" not in content_type and "xml" not in content_type:
        return f"Could not scrape URL ({url}): unsupported content type '{content_type}'."

    soup = BeautifulSoup(resp.text, "lxml")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "svg", "form"]):
        tag.decompose()

    main = soup.find("article") or soup.find("main") or soup.body or soup
    text = main.get_text(separator=" ", strip=True)
    if not text:
        text = soup.get_text(separator=" ", strip=True)

    return text[:5000] if text else "Page loaded but contained no readable text."
