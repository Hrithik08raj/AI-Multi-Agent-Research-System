# Atlas: Multi-Agent Research Assistant

Type a topic and four AI agents research it together: one finds sources, one reads the best page, one writes a structured report, and one reviews and scores it. A web interface shows each agent's progress live.

<!-- Add a screenshot or GIF here: ![Atlas screenshot](docs/screenshot.png) -->

## Features

- **Four-stage agent pipeline**: search → read → write → critique
- **Live progress tracker** in the browser, streamed from the server as each agent finishes
- **Structured report** (introduction, key findings, conclusion, sources) rendered as formatted text
- **Critic score out of 10** with strengths and areas to improve
- **Source chips** extracted from the research, plus a view of the raw search and scraped text
- **Copy or download** the report as Markdown
- **Light and dark theme**, responsive layout
- **Demo mode**: open `frontend/index.html` directly to preview the UI without a backend

## How it works

```mermaid
flowchart LR
    A[Topic] --> B[Search agent<br/>Tavily web search]
    B --> C[Reader agent<br/>scrapes best URL]
    C --> D[Writer chain<br/>drafts report]
    D --> E[Critic chain<br/>scores 1-10]
    E --> F[Report + review in browser]
```

| Stage | What it does | Built with |
|-------|--------------|------------|
| Search agent | Finds recent, relevant pages for the topic | LangChain agent + Tavily |
| Reader agent | Picks the most relevant URL and extracts its text | LangChain agent + BeautifulSoup |
| Writer | Turns the research into a structured report | Prompt template + Gemini |
| Critic | Scores the report and lists strengths and weaknesses | Prompt template + Gemini |

The FastAPI server runs these stages and sends an event to the browser after each one using Server-Sent Events (SSE), so the interface updates in real time.

## Tech stack

- **AI:** LangChain, Google Gemini (`langchain-google-genai`), Tavily Search API
- **Backend:** Python, FastAPI, Uvicorn, BeautifulSoup, Requests
- **Frontend:** HTML, CSS, vanilla JavaScript, [marked](https://marked.js.org/) and [DOMPurify](https://github.com/cure53/DOMPurify) for safe Markdown rendering

## Project structure

```
multi-agent-research-system/
├── agents.py          # LLM setup, search/reader agents, writer and critic chains
├── tools.py           # web_search (Tavily) and scrape_url tools
├── pipeline.py        # Run the pipeline from the command line
├── server.py          # FastAPI app: streams pipeline progress to the browser
├── requirements.txt
├── .env.example
└── frontend/
    ├── index.html
    ├── style.css
    └── app.js
```

## Getting started

### 1. Clone and install

```bash
git clone https://github.com/<your-username>/multi-agent-research-system.git
cd multi-agent-research-system

python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
pip install fastapi uvicorn
```

### 2. Add your API keys

Copy `.env.example` to `.env` and fill in your keys:

```env
GOOGLE_API_KEY=your_google_ai_studio_key
TAVILY_API_KEY=your_tavily_key
```

- Google AI Studio key: https://aistudio.google.com/app/apikey
- Tavily key: https://tavily.com

### 3. Run the web app

```bash
uvicorn server:app --reload
```

Open http://127.0.0.1:8000 and enter a research topic.

### Or run in the terminal

```bash
python pipeline.py
```

## API

`GET /api/research?topic=<your topic>` returns a Server-Sent Events stream. Each event is JSON:

```json
{"type": "step",   "step": "search"}
{"type": "result", "step": "search", "content": "..."}
{"type": "done"}
{"type": "error",  "message": "..."}
```

Steps are `search`, `reader`, `writer` and `critic`.

## Limitations

- The reader agent scrapes one page per run (the first 3,000 characters), so reports on broad topics can be shallow.
- The critic scores the report but does not trigger a rewrite.
- Reports are not saved between sessions.
- Output quality depends on the model and on what the search API returns.

## Roadmap

- [ ] Read several sources in parallel instead of one
- [ ] Revision loop: the writer rewrites when the critic score is below a threshold
- [ ] History sidebar to reopen past reports
- [ ] Export to PDF
- [ ] Citations linked inline to numbered sources

## License

MIT (add a `LICENSE` file if you want others to reuse the code).
