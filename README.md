# YouTube Book Price Finder

Paste any YouTube video or Shorts URL → get every book mentioned in the video with live prices across Indian stores — cheapest first.

**Zero paid APIs.** Uses Groq (free tier) + DuckDuckGo + requests.

---

## How it works

```
YouTube URL
    ↓
youtube-transcript-api  →  transcript (Hindi / Hinglish / English)
    ↓
Llama 3.3 70B (Groq)    →  decodes garbled titles → correct book list
    ↓
DuckDuckGo              →  finds product URLs on Indian stores
    ↓
requests + BeautifulSoup →  scrapes live price from each page
    ↓
all options sorted cheapest first  →  direct buy links + prices
```

---

## Setup

```bash
git clone <repo-url>
cd youtube-book-price-finder
pip install -r requirements.txt
```

Create a `.env` file:
```
GROQ_API_KEY=your_key_here
```

Get a free Groq API key at [console.groq.com](https://console.groq.com)

---

## Run

```bash
python main.py "<youtube-url>" [language] [format]
```

- `language` — `english` (default), `hindi`, etc.
- `format` — `paperback` (default), `hardcover`, `kindle`

```bash
python main.py "https://www.youtube.com/shorts/hOXngtlnnbw" english paperback
```

**Output:**
```
════════════════════════════════════════════════════════════════════
  BOOK RECOMMENDATIONS  |  ENGLISH  PAPERBACK
════════════════════════════════════════════════════════════════════

  1. Siddhartha
     Author : Hermann Hesse
     Why    : heard 'sidhart by Herman H' → decoded as Siddhartha

     #   PLATFORM            PRICE   FULL URL
     ─── ──────────────── ────────   ────────────────────────────────────
     1   Amazon India         ₹199 ← cheapest
          https://www.amazon.in/...
     2   Flipkart             ₹374
          https://www.flipkart.com/...
```

Full results with all URLs are saved to `results.txt`.

---

## Features

- **Garbled transcript decoding** — Llama uses author anchors + phonetic matching to decode speech-to-text errors (e.g. `"fman lecture on physics"` → *The Feynman Lectures on Physics*)
- **Format filtering** — only returns the requested format (paperback/hardcover/kindle), rejects wrong editions
- **In-stock only** — skips pages where the item is unavailable
- **Multi-store search** — dedicated query per store so every platform gets a fair shot
- **Non-English edition filtering** — rejects Hindi, Tamil, Malayalam, Portuguese etc. editions when English requested

---

## Project structure

```
├── agent_langgraph.py    # LangGraph pipeline (3 nodes)
├── main.py               # CLI entry point
├── tools/
│   ├── youtube.py        # transcript extraction
│   └── search.py         # DuckDuckGo search + price scraping
└── requirements.txt
```

---

## Tech stack

| Layer | Tool | Cost |
|---|---|---|
| LLM | Llama 3.3 70B via Groq | Free |
| Agent framework | LangGraph | Free |
| Transcript | youtube-transcript-api | Free |
| Search | DuckDuckGo (ddgs) | Free |
| Scraping | requests + BeautifulSoup | Free |

---

## Supported stores

Amazon India · Flipkart · Crossword · Sapna Online · Bookswagon · Kitabay
