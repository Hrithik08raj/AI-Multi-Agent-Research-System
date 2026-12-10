import os
import re
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from langchain_google_genai import ChatGoogleGenerativeAI

from tools import scrape_url, web_search

load_dotenv()


def extract_text(content: Any) -> str:
    """Normalize LangChain/Gemini message or content-block payloads into a plain string."""
    if hasattr(content, "content"):
        content = content.content
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict):
                if block.get("type") == "thinking" or block.get("thought") is True:
                    continue
                if isinstance(block.get("text"), str):
                    parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
            else:
                parts.append(str(block))
        return "".join(parts)
    return str(content)


def validate_api_keys() -> None:
    """Verify required API keys are present before invoking the research pipeline."""
    missing = [k for k in ("GOOGLE_API_KEY", "TAVILY_API_KEY") if not os.getenv(k, "").strip()]
    if missing:
        raise RuntimeError(
            f"Missing required environment variable(s): {', '.join(missing)}. "
            "Set them in your .env file."
        )


_URL_RE = re.compile(r"https?://(?:[^\s()<>\"'\]]|\([^\s()<>\"'\]]*\))+")


def extract_agent_output(result: dict[str, Any]) -> str:
    """Return final agent text and ensure URLs observed in tool calls/outputs are preserved."""
    messages = result.get("messages") or []
    final_text = extract_text(messages[-1]) if messages else ""

    tool_texts: list[str] = []
    tool_urls: list[str] = []
    seen_urls: set[str] = set()

    def add_url(raw_url: str) -> None:
        clean_url = raw_url.strip().rstrip(".,;:!?")
        if clean_url.startswith(("http://", "https://")) and clean_url not in seen_urls:
            seen_urls.add(clean_url)
            tool_urls.append(clean_url)

    for msg in messages:
        for tc in getattr(msg, "tool_calls", None) or []:
            args = tc.get("args") if isinstance(tc, dict) else None
            if isinstance(args, dict) and isinstance(args.get("url"), str):
                add_url(args["url"])
        if getattr(msg, "type", None) == "tool":
            t = extract_text(msg)
            if t:
                tool_texts.append(t)
                for url in _URL_RE.findall(t):
                    add_url(url)

    if not final_text.strip():
        return "\n\n".join(tool_texts)

    missing_urls = [u for u in tool_urls if u not in final_text]
    if missing_urls:
        final_text = final_text.rstrip() + "\n\nVerified Source URLs:\n" + "\n".join(f"- {u}" for u in missing_urls)

    return final_text


# Model setup: gemini-3.5-flash-lite uses fixed sampling defaults (no temperature override).
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
llm = ChatGoogleGenerativeAI(model=MODEL_NAME)

_SEARCH_SYSTEM_PROMPT = (
    "You are a precision web research agent. Always call `web_search` to gather recent, "
    "authoritative information on the user's topic (run an additional focused query if needed). "
    "Summarize the key findings clearly and ALWAYS end with a `Sources:` section listing every "
    "full verbatim `https://` URL returned by `web_search`."
)

_READER_SYSTEM_PROMPT = (
    "You are a deep-reading research agent. Examine the provided search results, select the "
    "1 to 2 most authoritative and relevant URLs, and call `scrape_url` on them. If a URL fails "
    "or blocks scraping, try the next most relevant URL from the list. Summarize the concrete "
    "facts, data points, mechanisms, and arguments extracted, and list every URL you scraped."
)


def build_search_agent():
    """Build the web search agent."""
    return create_agent(
        model=llm,
        tools=[web_search],
        system_prompt=_SEARCH_SYSTEM_PROMPT,
    )


def build_reader_agent():
    """Build the deep-reading URL scraper agent."""
    return create_agent(
        model=llm,
        tools=[scrape_url],
        system_prompt=_READER_SYSTEM_PROMPT,
    )


writer_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert research writer. Write clear, structured, and insightful Markdown reports."),
    ("human", """Write a detailed research report on the topic below using only the gathered research.

Topic: {topic}

Research Gathered:
{research}

Structure the report in clean Markdown as:
# {topic}

## Introduction
...

## Key Findings
(Minimum 3 well-explained points with specific details from the research)

## Conclusion
...

## Sources
(List the exact URLs found in the research above; never invent URLs)

Be detailed, factual, and professional."""),
])

writer_chain = writer_prompt | llm | RunnableLambda(extract_text)

critic_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a sharp and constructive research critic. Be honest and specific."),
    ("human", """Review the research report below and evaluate it strictly.

Report:
{report}

Respond in this exact plain-text format (no extra headings or markdown wrappers):

Score: X/10

Strengths:
- ...
- ...

Areas to Improve:
- ...
- ...

One line verdict:
..."""),
])

critic_chain = critic_prompt | llm | RunnableLambda(extract_text)
