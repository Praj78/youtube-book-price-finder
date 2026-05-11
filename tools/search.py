import re
import json as _json
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from urllib.parse import urlparse

INDIAN_STORES = {
    "amazon.in":       "Amazon India",
    "flipkart.com":    "Flipkart",
    "crossword.in":    "Crossword",
    "sapnaonline.com": "Sapna Online",
    "bookswagon.com":  "Bookswagon",
    "kitabay.com":     "Kitabay",
}

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

_NON_ENGLISH = re.compile(
    r"(hindi|tamil|telugu|kannada|malayalam|marathi|punjabi|bengali|"
    r"gujarati|odia|urdu|ukrainian|russian|french|german|spanish|chinese|"
    r"arabic|korean|japanese|portuguese|italiano|italian|dutch|turkish|"
    r"-hi/|-ta/|-te/|-kn/|-ml/|-mr/|-pa/|-bn/|"
    r"/es/|/fr/|/de/|/pt/|/ru/|cine-segun|entrevistas)",
    re.IGNORECASE,
)

# Noise: ₹ values that are NOT selling prices
_NOISE = re.compile(
    r"(?:"
    r"(?:you\s+save|save|flat|extra|get|earn|upto|up\s+to|above|over|minimum|min\.?|worth|starting\s+from|from)\s*(?:₹|Rs\.?)\s*[\d,]+"
    r"|(?:₹|Rs\.?)\s*[\d,]+\s*(?:off|cashback|discount|reward|coins?|points?|gift|back|coupon|per\s*month|/month|emi)"
    r")",
    re.IGNORECASE,
)

# Format keywords used to reject wrong-format URLs
_FORMAT_EXCLUSIONS = {
    "paperback":  re.compile(r"kindle|ebook|e-book|audiobook|audio", re.I),
    "hardcover":  re.compile(r"kindle|ebook|e-book|audiobook|audio|paperback", re.I),
    "kindle":     re.compile(r"paperback|hardcover|audiobook|audio", re.I),
}


def get_platform(url: str) -> str | None:
    for domain, name in INDIAN_STORES.items():
        if domain in url:
            return name
    return None


def is_product_url(url: str) -> bool:
    url_lower = url.lower()
    for pat in ["/search", "?q=", "?query=", "/browse", "/category", "book-search"]:
        if pat in url_lower:
            return False
    if "amazon.in" in url and "/dp/" not in url:
        return False
    # Amazon ?th=1 / ?th=2 selects a format variant (often Kindle/hardcover) — skip
    if "amazon.in" in url and re.search(r"[?&]th=\d", url):
        return False
    if "flipkart.com" in url and "/p/" not in url:
        return False
    path = urlparse(url).path.rstrip("/")
    if not path:
        return False
    if "sapnaonline.com" in url and "/books/" not in url_lower:
        return False
    if "bookswagon.com" in url:
        last = url.rstrip("/").rsplit("/", 1)[-1]
        if not re.fullmatch(r"\d{10,13}", last):
            return False
    return True


def _is_english_edition(url: str) -> bool:
    return not _NON_ENGLISH.search(url)


def _safe_query_title(title: str) -> str:
    return re.sub(r"[*\"'#@!?]", "", title).strip()


def extract_price_inr(text: str) -> float | None:
    clean = _NOISE.sub(" ", text)
    prices = []
    for pat in [r"₹\s*([\d,]+)", r"Rs\.?\s*([\d,]+)"]:
        for m in re.findall(pat, clean):
            try:
                val = float(m.replace(",", ""))
                if 149 <= val <= 6000:
                    prices.append(val)
            except ValueError:
                continue
    if not prices:
        return None
    prices.sort()
    if len(prices) >= 3:
        prices = prices[1:]
    return min(prices)


def fetch_page(url: str) -> str:
    sess = requests.Session()
    sess.headers.update(_HEADERS)
    domain = urlparse(url).netloc
    try:
        sess.get(f"https://{domain}", timeout=6)
    except Exception:
        pass
    r = sess.get(url, timeout=12, allow_redirects=True)
    r.raise_for_status()
    return r.text


def _detect_format(soup: BeautifulSoup) -> str:
    """Detect the format of the edition on this page (paperback/hardcover/kindle/unknown)."""
    sources = []
    for tag in ["title", "h1"]:
        el = soup.find(tag)
        if el:
            sources.append(el.get_text(" ", strip=True).lower())
    # Amazon format selector spans
    for el in soup.select("[class*='format']", ):
        t = el.get_text(" ", strip=True).lower()
        if t:
            sources.append(t)
    combined = " ".join(sources)
    if "kindle" in combined or "ebook" in combined:
        return "kindle"
    if "hardcover" in combined or "hard cover" in combined:
        return "hardcover"
    if "paperback" in combined or "softcover" in combined:
        return "paperback"
    return "unknown"


def _price_from_jsonld(soup: BeautifulSoup) -> float | None:
    """Extract price from JSON-LD — only if availability is InStock."""
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = _json.loads(tag.string or "")
            items = data if isinstance(data, list) else [data]
            for item in items:
                if item.get("@type") not in ("Product", "Book"):
                    continue
                offers = item.get("offers", {})
                if isinstance(offers, list):
                    offers = offers[0]
                # Reject out-of-stock offers
                avail = str(offers.get("availability", "")).lower()
                if avail and "instock" not in avail and "instore" not in avail:
                    continue
                raw = offers.get("price") or offers.get("lowPrice")
                if raw:
                    val = float(str(raw).replace(",", ""))
                    if 149 <= val <= 6000:
                        return val
        except Exception:
            continue
    return None


def scrape_price(url: str, title: str, book_format: str = "paperback") -> dict | None:
    try:
        html = fetch_page(url)
        soup = BeautifulSoup(html, "html.parser")
        page_text = soup.get_text(" ", strip=True)

        # Reject if page <title> / <h1> don't match the book — body text is too noisy
        title_el = soup.find("title")
        h1_el    = soup.find("h1")
        header   = " ".join([
            title_el.get_text(" ", strip=True) if title_el else "",
            h1_el.get_text(" ", strip=True)    if h1_el    else "",
        ]).lower()
        words = [w for w in title.lower().split() if len(w) > 3]
        if words and not all(w in header for w in words):
            return None

        # Reject wrong-format editions (e.g. Kindle page when paperback requested)
        detected = _detect_format(soup)
        if detected != "unknown" and detected != book_format:
            return None

        # 1. JSON-LD structured data — most accurate, server-rendered, in-stock only
        p = _price_from_jsonld(soup)

        # 2. Amazon-specific price selectors (rendered server-side in static HTML)
        if not p and "amazon.in" in url:
            for sel in ["span.a-price span.a-offscreen",
                        "#priceblock_ourprice", "#priceblock_dealprice",
                        "#price_inside_buybox", ".a-price .a-offscreen"]:
                for el in soup.select(sel):
                    p = extract_price_inr(el.get_text(" ", strip=True))
                    if p:
                        break
                if p:
                    break

        # 3. CTA-window fallback for other stores — search ALL occurrences,
        #    take the window that actually contains a price
        if not p:
            for m in re.finditer(r"add to cart|buy now", page_text, re.I):
                window = page_text[max(0, m.start() - 500): m.start()]
                p = extract_price_inr(window)
                if p:
                    break

        if p:
            return {
                "platform":      get_platform(url),
                "url":           url,
                "price":         p,
                "price_display": f"₹{p:,.0f}",
                "format":        book_format,
            }
    except Exception:
        pass
    return None


def find_product_urls(title: str, author: str,
                      book_format: str = "paperback",
                      language: str = "english") -> list[str]:
    author_part = author if author and author.lower() != "unknown" else ""
    qt = _safe_query_title(title)
    fmt = book_format if book_format != "paperback" else "paperback"

    # Build exclusion string for DDG queries to filter out wrong formats at source
    _excl_terms = {
        "paperback":  "-kindle -ebook -hardcover",
        "hardcover":  "-kindle -ebook -paperback",
        "kindle":     "-paperback -hardcover",
    }
    neg = _excl_terms.get(book_format, "")

    # One dedicated query per store group so every platform gets a fair shot
    queries = [
        f'"{qt}" {author_part} {fmt} site:amazon.in {neg}',
        f'"{qt}" {author_part} {fmt} site:flipkart.com {neg}',
        f'"{qt}" {author_part} {fmt} site:crossword.in OR site:sapnaonline.com {neg}',
        f'"{qt}" {author_part} {fmt} site:bookswagon.com OR site:kitabay.com {neg}',
        f'"{qt}" {author_part} {fmt} buy india {neg}',   # catch-all fallback
    ]

    excl = _FORMAT_EXCLUSIONS.get(book_format)
    urls, seen = [], set()
    with DDGS() as ddgs:
        for query in queries:
            if len(urls) >= 10:
                break
            try:
                for r in ddgs.text(query, max_results=5, region="in-en"):
                    url = r.get("href", "")
                    if excl and excl.search(url):
                        continue
                    if (get_platform(url) and is_product_url(url)
                            and _is_english_edition(url) and url not in seen):
                        seen.add(url)
                        urls.append(url)
            except Exception:
                continue
    return urls[:10]


def search_book_price(title: str, author: str = "",
                      book_format: str = "paperback",
                      language: str = "english") -> list[dict]:
    """Returns all found price options sorted cheapest first."""
    urls = find_product_urls(title, author, book_format, language)
    if not urls:
        return []

    candidates = []
    for url in urls:
        result = scrape_price(url, title, book_format)
        if result:
            candidates.append(result)

    return sorted(candidates, key=lambda x: x["price"])
