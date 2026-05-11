import json
from typing import TypedDict
from dotenv import load_dotenv

load_dotenv()

from groq import Groq
from langgraph.graph import StateGraph, START, END
from tools.youtube import get_youtube_transcript
from tools.search import search_book_price

client = Groq()
MODEL  = "llama-3.3-70b-versatile"

EXTRACT_PROMPT = """You are a book-extraction assistant. The user will give you a YouTube transcript.

The transcript is auto-generated speech recognition — proper nouns (titles, author names) are
frequently garbled, truncated, or phonetically wrong.

Decoding rules (apply in this order):

1. "X by Y" → ONE book. X is the (possibly garbled) title, Y is the (possibly garbled) author.
   Everything before X in the same sentence is topic/category context, NOT a separate book title.
   Example: "on enlightenment for beginners sidhart by Herman H"
     → topic = enlightenment, book = "sidhart by Herman H" → Siddhartha by Hermann Hesse

2. AUTHOR ANCHOR: A recognisable author name (even partial) is your strongest signal.
   Find the book by that author that fits the phonetic hint + topic context.
   Example: "Herman H" near "sidhart" → Hermann Hesse → Siddhartha

3. PHONETIC DECODE: Sound out garbled words letter-by-letter to find real titles.
   Example: "fman lecture on physics" → "fman" sounds like Feynman → The Feynman Lectures on Physics
   Example: "Shar by G" → "Shar" + author initial "G" → Shantaram by Gregory David Roberts

4. TOPIC + DESCRIPTION: "book on [topic] by [person]" → most famous book on that topic by that person.

5. LIST CONTEXT: If speaker lists recommendations by category, each item is a separate book.

Language: transcript may be Hindi/Hinglish/English — same rules apply.

Confidence: include a book if you are 70%+ confident. Use your training knowledge aggressively.

Output ONLY a valid JSON array, no extra text:
[{"title": "Correct English Title", "author": "Full Author Name", "reason": "heard X → decoded as Y"}]

If no books are mentioned, output: []"""


# ── Typed State ────────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    youtube_url:  str
    language:     str
    book_format:  str
    transcript:   str
    books:        list[dict]
    price_results: dict   # title|author → list[dict] of candidates


# ── Nodes ──────────────────────────────────────────────────────────────────────

def fetch_transcript(state: AgentState) -> dict:
    """Node 1 — fetch YouTube transcript."""
    print("  [node] fetch_transcript")
    result = get_youtube_transcript(state["youtube_url"])
    if "error" in result:
        print(f"         error: {result['error']}")
        return {"transcript": ""}
    transcript = result.get("transcript", "")
    lang       = result.get("language", "?")
    print(f"         {lang} | {len(transcript)} chars")
    return {"transcript": transcript}


def extract_books(state: AgentState) -> dict:
    """Node 2 — call Llama to extract book titles from transcript."""
    print("  [node] extract_books")
    if not state["transcript"]:
        return {"books": []}

    for attempt in range(2):  # retry once on empty result
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": EXTRACT_PROMPT},
                {"role": "user",   "content": f"Transcript:\n\n{state['transcript']}"},
            ],
            max_tokens=1024,
        )
        text = (response.choices[0].message.content or "").strip()
        books = []
        try:
            start = text.find("[")
            end   = text.rfind("]") + 1
            if start != -1 and end > start:
                books = json.loads(text[start:end])
        except json.JSONDecodeError:
            pass
        if books:
            break
        if attempt == 0:
            print("         (retrying — empty response)")

    print(f"         found {len(books)} book(s)")
    return {"books": books}


def search_prices(state: AgentState) -> dict:
    """Node 3 — search Indian prices for every book."""
    print("  [node] search_prices")
    price_results: dict = {}
    for book in state["books"]:
        title  = book.get("title", "")
        author = book.get("author", "Unknown")
        if not title:
            continue
        print(f"         searching: {title}")
        candidates = search_book_price(
            title,
            author if author != "Unknown" else "",
            book_format=state["book_format"],
            language=state["language"],
        )
        key = f"{title}|{author}"
        price_results[key] = candidates
    return {"price_results": price_results}


# ── Build Graph ────────────────────────────────────────────────────────────────

builder = StateGraph(AgentState)

builder.add_node("fetch_transcript", fetch_transcript)
builder.add_node("extract_books",    extract_books)
builder.add_node("search_prices",    search_prices)

builder.add_edge(START,              "fetch_transcript")
builder.add_edge("fetch_transcript", "extract_books")
builder.add_edge("extract_books",    "search_prices")
builder.add_edge("search_prices",    END)

graph = builder.compile()


# ── Public API ─────────────────────────────────────────────────────────────────

def run_agent(youtube_url: str,
              language: str = "english",
              book_format: str = "paperback") -> tuple[list[dict], dict]:

    initial_state: AgentState = {
        "youtube_url":  youtube_url,
        "language":     language,
        "book_format":  book_format,
        "transcript":   "",
        "books":        [],
        "price_results": {},
    }

    final_state = graph.invoke(initial_state)
    return final_state["books"], final_state["price_results"]
