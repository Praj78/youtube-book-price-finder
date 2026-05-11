import sys
import os
from dotenv import load_dotenv
from agent_langgraph import run_agent   # ← LangGraph pipeline

load_dotenv()

W = 68
RESULTS_FILE = "results.txt"


def display_results(books: list[dict], price_results: dict,
                    language: str, book_format: str) -> None:
    lines = []

    def out(s=""):
        print(s)
        lines.append(s)

    if not books:
        out("\n  No books found — video may have no transcript or insufficient context.")
        return

    out("\n" + "═" * W)
    out(f"  BOOK RECOMMENDATIONS  |  {language.upper()}  {book_format.upper()}")
    out("═" * W)

    for i, book in enumerate(books, 1):
        title  = book.get("title", "Unknown")
        author = book.get("author", "Unknown")
        reason = book.get("reason", "")

        out(f"\n  {i}. {title}")
        out(f"     Author : {author}")
        if reason:
            words, line, wrapped = reason.split(), "", []
            for w in words:
                if len(line) + len(w) + 1 <= 58:
                    line = f"{line} {w}".strip()
                else:
                    wrapped.append(line); line = w
            if line: wrapped.append(line)
            out(f"     Why    : {wrapped[0]}")
            for l in wrapped[1:]:
                out(f"               {l}")

        key = f"{title}|{author}"
        candidates: list[dict] = price_results.get(key, [])
        if not candidates:
            for k, v in price_results.items():
                if title.lower() in k.lower() and v:
                    candidates = v; break

        if candidates:
            out(f"\n     {'#':<3} {'PLATFORM':<16} {'PRICE':>8}   FULL URL")
            out(f"     {'─'*3} {'─'*16} {'─'*8}   {'─'*36}")
            for j, c in enumerate(candidates):
                tag   = " ← cheapest" if j == 0 else ""
                out(f"     {j+1:<3} {c['platform']:<16} {c['price_display']:>8}{tag}")
                out(f"          {c['url']}")
        else:
            out("\n     No price found across all stores.")

    out("\n" + "═" * W)
    out(f"\n  Full results saved to: {os.path.abspath(RESULTS_FILE)}")

    # Write to file so URLs are easy to copy
    with open(RESULTS_FILE, "w") as f:
        f.write("\n".join(lines))


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 main.py <youtube_url> [language] [format]")
        print("  language : english (default), hindi, etc.")
        print("  format   : paperback (default), hardcover, kindle")
        sys.exit(1)

    youtube_url = sys.argv[1]
    language    = sys.argv[2] if len(sys.argv) > 2 else "english"
    book_format = sys.argv[3] if len(sys.argv) > 3 else "paperback"

    print(f"\n  Analyzing : {youtube_url}")
    print(f"  Engine    : LangGraph  |  LLM: Llama-3.3-70b (Groq)  |  Prices: India\n")

    books, price_results = run_agent(youtube_url, language=language, book_format=book_format)
    display_results(books, price_results, language, book_format)


if __name__ == "__main__":
    main()
