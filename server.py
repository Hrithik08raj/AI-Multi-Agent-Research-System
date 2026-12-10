"""API server that serves the Atlas UI and streams the 4-step pipeline via SSE.

Run:  uvicorn server:app --reload   (or: python server.py)
Open: http://127.0.0.1:8000
"""

import json
import logging
import os
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, Response, StreamingResponse

from agents import MODEL_NAME
from pipeline import stream_research_pipeline

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
UI_DIR = BASE_DIR / "frontend" if (BASE_DIR / "frontend").is_dir() else BASE_DIR

app = FastAPI(title="Atlas Research Agent API")


def sse(**event) -> str:
    return f"data: {json.dumps(event)}\n\n"


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "model": MODEL_NAME,
        "keys_configured": {
            "google": bool(os.getenv("GOOGLE_API_KEY", "").strip()),
            "tavily": bool(os.getenv("TAVILY_API_KEY", "").strip()),
        },
    }


@app.get("/api/research")
def research(topic: str = Query(..., min_length=1, max_length=300)):
    def safe():
        try:
            for event in stream_research_pipeline(topic):
                yield sse(**event)
        except Exception as e:
            logger.exception("Research pipeline failed for topic %r", topic)
            yield sse(type="error", message=f"{type(e).__name__}: {e}")

    return StreamingResponse(
        safe(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def ui_index():
    return FileResponse(UI_DIR / "index.html", media_type="text/html; charset=utf-8")


@app.get("/style.css", include_in_schema=False)
def ui_css():
    return FileResponse(UI_DIR / "style.css", media_type="text/css; charset=utf-8")


@app.get("/app.js", include_in_schema=False)
def ui_js():
    return FileResponse(UI_DIR / "app.js", media_type="application/javascript; charset=utf-8")


@app.get("/favicon.ico", include_in_schema=False)
def ui_favicon():
    return Response(status_code=204)


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    is_prod = "PORT" in os.environ
    host = os.getenv("HOST", "0.0.0.0" if is_prod else "127.0.0.1")
    uvicorn.run("server:app", host=host, port=port, reload=not is_prod)
