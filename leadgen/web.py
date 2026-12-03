import re
import socket
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from html import unescape

TURN_LOCK = threading.Lock()
NEXT_TURN = {}
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
OBFUSCATED_EMAIL_PATTERN = re.compile(
    r"([A-Za-z0-9._%+\-]+)\s*(?:\[at\]|\(at\)|\{at\}|&#64;|&commat;)\s*([A-Za-z0-9.\-]+\.[A-Za-z]{2,})"
)
CLOUDFLARE_EMAIL_PATTERN = re.compile(r'data-cfemail="([0-9a-f]+)"')
PHONE_PATTERN = re.compile(r"(?<![\d+])(?:\+33\s?\(?0?\)?\s?|0033\s?|0)([1-9])(?:[\s.\-]?(\d{2})){4}(?!\d)")
LINK_PATTERN = re.compile(r'href=["\']([^"\'#]+)', re.IGNORECASE)
SKIPPED_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js", ".pdf", ".zip", ".mp4")
LEGAL_PAGE_WORDS = ("mention", "legal", "cgv", "conditions")
FACT_PAGE_WORDS = ("propos", "about", "qui-sommes", "entreprise", "societe", "histoire", "activite", "metier", "produit",
                   "service", "savoir-faire", "cabinet", "equipe", "competence", "expertise", "domaine", "gamme")
CONTACT_PAGE_WORDS = ("contact", "equipe", "team", "nous-trouver", "coordonnees")
NAME_STOP_WORDS = {
    "sarl", "sas", "sasu", "sa", "eurl", "sci", "snc", "scp", "selarl", "selas", "selafa", "societe", "soc", "ste", "ets",
    "etablissements", "etablissement", "et", "des", "les", "le", "la", "de", "du", "d", "l", "fils", "cie", "compagnie",
    "groupe", "france", "entreprise", "sud", "nord", "est", "ouest", "en", "au", "aux", "freres", "associes",
}
DIRECTORY_HOSTS = (
    "societe.com", "pappers.fr", "pagesjaunes.fr", "linkedin.com", "facebook.com", "infogreffe.fr", "verif.com", "manageo.fr",
    "annuaire-entreprises.data.gouv.fr", "entreprises.lefigaro.fr", "societe.ninja", "kompass.com", "dnb.com", "bing.com",
    "wikipedia.org", "youtube.com", "instagram.com", "twitter.com", "x.com", "indeed.fr", "indeed.com", "mappy.com",
    "google.com", "yelp.fr", "118712.fr", "infonet.fr", "corporama.com", "lagazettefrance.fr", "doctrine.fr", "bodacc.fr",
    "annuaire.118000.fr", "europages.fr", "hellowork.com", "welcometothejungle.com", "francetravail.fr", "apple.com",
)


def ascii_lower(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def wait_turn(key, interval):
    with TURN_LOCK:
        start = max(time.time(), NEXT_TURN.get(key, 0))
        NEXT_TURN[key] = start + interval
    time.sleep(max(0.0, start - time.time()))


def fetch(url, timeout=12):
    deadline = time.time() + 2 * timeout
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type and "text" not in content_type:
                return response.geturl(), ""
            chunks, size = [], 0
            while size < 800_000 and time.time() < deadline:
                chunk = response.read(65_536)
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
            return response.geturl(), b"".join(chunks).decode("utf-8", errors="replace")
    except Exception:
        return url, ""


def bare_host(url):
    host = urllib.parse.urlparse(url).netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def page_text(html):
    html = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", html)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html))).strip()


def decode_cloudflare(encoded):
    data = bytes.fromhex(encoded)
    return bytes(byte ^ data[0] for byte in data[1:]).decode(errors="replace")


def extract_emails(html):
    text = unescape(html)
    found = set(EMAIL_PATTERN.findall(text))
    found |= {f"{local}@{host}" for local, host in OBFUSCATED_EMAIL_PATTERN.findall(text)}
    found |= {decode_cloudflare(encoded) for encoded in CLOUDFLARE_EMAIL_PATTERN.findall(html)}
    return {
        address.strip(".").lower()
        for address in found
        if not address.lower().endswith(SKIPPED_SUFFIXES)
        and "@2x" not in address
        and not re.search(r"sentry|example|wixpress|domain\.|votre|email@|nom@|prenom", address.lower())
    }


def extract_phones(html):
    text = unescape(re.sub(r"<[^>]+>", " ", html))
    numbers = []
    for match in PHONE_PATTERN.finditer(text):
        digits = re.sub(r"\D", "", match.group(0))
        national = "0" + digits[-9:]
        if national not in numbers:
            numbers.append(national)
    return numbers


def is_mobile(national_number):
    return national_number[:2] in ("06", "07")


def name_tokens(name):
    cleaned = re.sub(r"\([^)]*\)", " ", ascii_lower(name)).replace("&", " ").replace("'", " ")
    return [token for token in re.split(r"[^a-z0-9]+", cleaned) if token and token not in NAME_STOP_WORDS]


def domain_guesses(company):
    names = [company["name"]] + company.get("brands", [])
    stems = []
    for name in names:
        tokens = name_tokens(name)
        if not tokens:
            continue
        stems += ["".join(tokens), "-".join(tokens)]
        if len(tokens) > 2:
            stems += ["".join(tokens[:2]), "-".join(tokens[:2])]
        if len(tokens) == 1 and len(tokens[0]) <= 4:
            stems.append(f"{tokens[0]}-{ascii_lower(company.get('city', '')).split(' ')[0]}")
    stems = [stem for stem in dict.fromkeys(stems) if 3 <= len(stem) <= 40]
    return [f"{stem}.{tld}" for stem in stems for tld in ("fr", "com")]


def resolves(host):
    try:
        socket.getaddrinfo(host, 80)
        return True
    except (socket.gaierror, UnicodeError):
        return False


def site_links(base_url, html, words, limit):
    links = []
    for href in LINK_PATTERN.findall(html):
        link = urllib.parse.urljoin(base_url, unescape(href).strip())
        if not link.startswith("http") or bare_host(link) != bare_host(base_url):
            continue
        if link.lower().endswith(SKIPPED_SUFFIXES) or link in links or link.rstrip("/") == base_url.rstrip("/"):
            continue
        if any(word in ascii_lower(link) for word in words):
            links.append(link)
    return links[:limit]


def ownership_evidence(company, host, html_pages):
    text = " ".join(page_text(html) for html in html_pages)
    digits = re.sub(r"[\s. ]", "", text)
    if company["siren"] in digits:
        return "siren"
    folded = ascii_lower(text)
    tokens = name_tokens(company["name"])
    name_found = bool(tokens) and all(token in folded for token in tokens[:3])
    postal_found = bool(company.get("postal_code")) and company["postal_code"] in text
    host_has_name = any(len(token) >= 4 and token in host.replace("-", "") for token in tokens)
    if name_found and postal_found and host_has_name:
        return "name and postal code"
    return None


def check_candidate(company, url):
    final_url, home = fetch(url)
    if not home or bare_host(final_url).endswith(DIRECTORY_HOSTS):
        return None
    pages = [home] + [fetch(link)[1] for link in site_links(final_url, home, LEGAL_PAGE_WORDS + CONTACT_PAGE_WORDS, 3)]
    evidence = ownership_evidence(company, bare_host(final_url), pages)
    if not evidence:
        return None
    root = f"{urllib.parse.urlparse(final_url).scheme}://{urllib.parse.urlparse(final_url).netloc}/"
    return {"url": root, "evidence": evidence}


def find_website(company):
    for domain in domain_guesses(company):
        if resolves(domain):
            found = check_candidate(company, f"https://{domain}/") or check_candidate(company, f"http://{domain}/")
            if found:
                return dict(found, how="domain guess")
    return None


def crawl_company(url, page_limit=8):
    _, home = fetch(url)
    links = site_links(url, home, FACT_PAGE_WORDS, 4) + site_links(url, home, CONTACT_PAGE_WORDS + LEGAL_PAGE_WORDS, 3)
    pages = {url: home}
    for link in list(dict.fromkeys(links))[: page_limit - 1]:
        pages[link] = fetch(link)[1]
    emails, phones = set(), []
    excerpts = {}
    for page_url, html in pages.items():
        if not html:
            continue
        emails |= extract_emails(html)
        phones += [number for number in extract_phones(html) if number not in phones]
        title = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
        description = re.search(r'(?is)<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)', html)
        headings = [page_text(heading) for heading in re.findall(r"(?is)<h[1-3][^>]*>(.*?)</h[1-3]>", html)][:12]
        paragraphs = [page_text(paragraph) for paragraph in re.findall(r"(?is)<p[^>]*>(.*?)</p>", html)]
        paragraphs = [paragraph for paragraph in paragraphs if len(paragraph) > 60][:10]
        excerpts[page_url] = {
            "title": page_text(title.group(1)) if title else "",
            "description": unescape(description.group(1)).strip() if description else "",
            "headings": headings,
            "paragraphs": [paragraph[:500] for paragraph in paragraphs],
        }
    return {"pages": excerpts, "emails": sorted(emails), "phones": phones}
