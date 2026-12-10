# AI-Multi-Agent-Research-System

Atlas is a full-stack multi-agent research assistant powered by LangChain, Google Gemini (`gemini-3.5-flash-lite`), Tavily Search, and FastAPI Server-Sent Events (SSE).

## Pipeline

1. **Search Agent** — Searches the web via Tavily and preserves source URLs.
2. **Reader Agent** — Scrapes top URLs with BeautifulSoup for deeper context.
3. **Writer Chain** — Synthesizes a structured Markdown report with citations.
4. **Critic Chain** — Evaluates the report with a score, strengths, improvements, and verdict.

## Local Setup

1. Create and activate a virtual environment, then install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your API keys:
   ```env
   GOOGLE_API_KEY=your_google_gemini_api_key
   TAVILY_API_KEY=your_tavily_api_key
   ```
3. Start the web app:
   ```bash
   uvicorn server:app --reload
   ```
   Open `http://127.0.0.1:8000` (append `?demo` to preview demo mode without backend calls).

   Or run the CLI pipeline:
   ```bash
   python pipeline.py
   ```

## Deploy on Render

This repository includes a [`render.yaml`](render.yaml) Blueprint:

1. In the [Render Dashboard](https://dashboard.render.com/), choose **New +** -> **Blueprint** (or **Web Service**) and connect this GitHub repository.
2. If configuring manually as a **Web Service**:
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn server:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/api/health`
3. Add environment variables in Render:
   - `GOOGLE_API_KEY`
   - `TAVILY_API_KEY`
   - Optional: `PYTHON_VERSION=3.13.0`
4. Deploy and open your `.onrender.com` URL.
