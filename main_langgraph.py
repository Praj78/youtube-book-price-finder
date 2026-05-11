import sys
from dotenv import load_dotenv
from agent_langgraph import run_agent, graph

load_dotenv()

W = 68


def print_graph():
    print("\n  GRAPH STRUCTURE")
    print("  " + "─" * 40)
    for node in graph.nodes:
        print(f"  Node : {node}")
    print()
    for src, dst, label in [
        ("START",  "model", ""),
        ("model",  "tools", "if stop_reason == tool_use"),
        ("model",  "END",   "if stop_reason == end_turn"),
        ("tools",  "model", "always"),
    ]:
        arrow = f"  {src:<8} ──→  {dst:<8}"
        if label:
            arrow += f"  ({label})"
        print(arrow)
    print("  " + "─" * 40)


def display_results(books: list[dict], price_results: dict) -> None:
    if not books:
        print("\n  No books found.")
        return

    print("\n" + "═" * W)
    print("  BOOK RECOMMENDATIONS  (cheapest Indian price)")
    print("═" * W)

    for i, book in enumerate(books, 1):
        title  = book.get("title", "Unknown")
        author = book.get("author", "Unknown")
        reason = book.get("reason", "")

        print(f"\n  {i}. {title}")
        print(f"     Author : {author}")
        if reason:
            words, line, wrapped = reason.split(), "", []
            for w in words:
                if len(line) + len(w) + 1 <= 58:
                    line = f"{line} {w}".strip()
                else:
                    wrapped.append(line); line = w
            if line:
                wrapped.append(line)
            print(f"     Why    : {wrapped[0]}")
            for l in wrapped[1:]:
                print(f"               {l}")

        key    = f"{title}|{author}"
        result = price_results.get(key)
        if not result:
            for k, v in price_results.items():
                if title.lower() in k.lower() and v:
                    result = v; break

        if result and result.get("price"):
            print(f"     Price  : \033[1m{result['price_display']}\033[0m  on {result['platform']}")
            print(f"     Buy    : {result['url']}")
        else:
            print("     Price  : Not found on Indian stores")

    print("\n" + "═" * W)


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 main_langgraph.py <youtube_url>")
        sys.exit(1)

    print_graph()

    youtube_url = sys.argv[1]
    print(f"\n  Analyzing : {youtube_url}")
    print("  Framework : LangGraph  |  Model: claude-sonnet-4-6\n")

    books, price_results = run_agent(youtube_url)
    display_results(books, price_results)


if __name__ == "__main__":
    main()
