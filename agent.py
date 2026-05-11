import json
from dotenv import load_dotenv

load_dotenv()

from groq import Groq
from tools.youtube import get_youtube_transcript
from tools.search import search_book_price

client = Groq()
MODEL = "llama-3.3-70b-versatile"

EXTRACT_PROMPT = """You are a book-extraction assistant. The user will give you a YouTube transcript.

Instructions:
- The transcript may be in Hindi, Hinglish, or English.
- Book titles are often spoken phonetically in Hindi — convert to correct English titles.
  Examples: "एटॉमिक हैबिट्स" = "Atomic Habits", "साइकोलॉजी ऑफ मणि" = "Psychology of Money",
  "रेवोक" = "Rework: Change the Way You Work Forever", "टूल्स ऑफ टाइटंस" = "Tools of Titans",
  "सेटल आर्ट ऑफ नॉट गिविंग" = "The Subtle Art of Not Giving a Fck"
- List ONLY books whose title is spoken in the transcript. Do NOT add books based on the topic.
- For author: use your knowledge to fill in the correct author even if not mentioned in the transcript.
- Output ONLY a valid JSON array, no extra text:

[{"title": "English Title", "author": "Author Name", "reason": "brief reason"}]

If no books are mentioned, output: []"""


def extract_books(transcript: str) -> list[dict]:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": EXTRACT_PROMPT},
            {"role": "user",   "content": f"Transcript:\n\n{transcript}"},
        ],
        max_tokens=1024,
    )
    text = (response.choices[0].message.content or "").strip()
    try:
        start = text.find("[")
        end   = text.rfind("]") + 1
        if start != -1 and end > start:
            return json.loads(text[start:end])
    except json.JSONDecodeError:
        pass
    return []


def run_agent(youtube_url: str,
              language: str = "english",
              book_format: str = "paperback") -> tuple[list[dict], dict]:

    transcript_result = get_youtube_transcript(youtube_url)
    if "error" in transcript_result:
        print(f"  Transcript error: {transcript_result['error']}")
        return [], {}

    transcript_text = transcript_result.get("transcript", "")
    lang = transcript_result.get("language", "unknown")
    print(f"  Transcript  : {lang} | {len(transcript_text)} chars")
    print(f"  Language    : {language}  |  Format: {book_format}\n")

    books = extract_books(transcript_text)
    if not books:
        return [], {}

    # Phase 2: search prices in Python — returns all candidates per book
    price_results: dict = {}
    for book in books:
        title  = book.get("title", "")
        author = book.get("author", "Unknown")
        if not title:
            continue
        print(f"  Searching   : {title} ...")
        candidates = search_book_price(
            title,
            author if author != "Unknown" else "",
            book_format=book_format,
            language=language,
        )
        key = f"{title}|{author}"
        price_results[key] = candidates

    return books, price_results
