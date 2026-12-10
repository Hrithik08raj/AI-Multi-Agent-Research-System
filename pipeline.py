from collections.abc import Iterator

from agents import (
    build_reader_agent,
    build_search_agent,
    critic_chain,
    extract_agent_output,
    validate_api_keys,
    writer_chain,
)


def stream_research_pipeline(topic: str) -> Iterator[dict[str, str]]:
    """Run the 4-stage multi-agent research pipeline and yield progress/result events."""
    clean_topic = topic.strip()
    if len(clean_topic) < 3:
        raise ValueError("Research topic must be at least 3 non-whitespace characters.")

    validate_api_keys()

    yield {"type": "step", "step": "search"}
    search_res = build_search_agent().invoke({
        "messages": [("user", f"Find recent, reliable, and detailed information about: {clean_topic}")]
    })
    search_text = extract_agent_output(search_res)
    yield {"type": "result", "step": "search", "content": search_text}

    yield {"type": "step", "step": "reader"}
    reader_res = build_reader_agent().invoke({
        "messages": [(
            "user",
            f"Based on the following search results about '{clean_topic}', "
            f"pick the most relevant URL(s) and scrape them for deeper content.\n\n"
            f"Search Results:\n{search_text[:6000]}",
        )]
    })
    scraped_text = extract_agent_output(reader_res)
    yield {"type": "result", "step": "reader", "content": scraped_text}

    yield {"type": "step", "step": "writer"}
    research_combined = (
        f"SEARCH RESULTS:\n{search_text}\n\n"
        f"DETAILED SCRAPED CONTENT:\n{scraped_text}"
    )
    report_text = writer_chain.invoke({
        "topic": clean_topic,
        "research": research_combined,
    })
    yield {"type": "result", "step": "writer", "content": report_text}

    yield {"type": "step", "step": "critic"}
    feedback_text = critic_chain.invoke({"report": report_text})
    yield {"type": "result", "step": "critic", "content": feedback_text}

    yield {"type": "done"}


def run_research_pipeline(topic: str) -> dict[str, str]:
    """Run the 4-stage pipeline in CLI mode and return the collected state."""
    state: dict[str, str] = {}
    banners = {
        "search": "step 1 - search agent is working...",
        "reader": "step 2 - Reader agent is scraping top resources...",
        "writer": "step 3 - Writer is drafting the report...",
        "critic": "step 4 - Critic is reviewing the report...",
    }
    key_map = {
        "search": ("search_results", "search result"),
        "reader": ("scraped_content", "scraped content"),
        "writer": ("report", "Final Report"),
        "critic": ("feedback", "critic report"),
    }

    for event in stream_research_pipeline(topic):
        if event["type"] == "step":
            print("\n" + " =" * 50)
            print(banners[event["step"]])
            print("=" * 50)
        elif event["type"] == "result":
            state_key, label = key_map[event["step"]]
            state[state_key] = event["content"]
            print(f"\n{label}:\n{event['content']}")

    return state


if __name__ == "__main__":
    topic_input = input("\nEnter a research topic: ")
    run_research_pipeline(topic_input)
