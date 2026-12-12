"""Find real staff emails on each company's own website and infer the email pattern.
Input: domains.txt (one domain per line). Output: site_patterns.jsonl (one JSON per domain).
Only the company's own site is fetched: home page plus up to 6 contact/about/team/legal pages.
No search engines. Polite: one domain handled sequentially, a few domains in parallel."""
import concurrent.futures as cf, json, re, sys, time, unicodedata, urllib.parse
import requests, dns.resolver

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
LINK_HINT = re.compile(r"contact|about|team|people|leadership|impressum|imprint|kontakt|legal|privacy|who-we-are|our-story|management|staff", re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
GENERIC = set("""info sales contact hello hi support help admin office team careers career jobs hr marketing press media privacy
legal billing accounts accounting finance enquiries enquiry inquiries inquiry service services webmaster noreply no-reply mail
general partners partnership business bd biz connect talent recruit recruiting recruitment feedback dpo gdpr data security abuse
postmaster hostmaster ops operations customerservice customercare care newsletter events salesforce consulting projects
solutions team1 reception bookings booking orders shop store""".split())
PATTERNS = ["first.last", "first", "flast", "firstlast", "f.last", "firstl", "first_last", "last.first", "last", "lastf", "first.l", "first-last"]

def fold(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())

def make(p, f, l):
    return {"first.last": f"{f}.{l}", "first": f, "flast": f"{f[:1]}{l}", "firstlast": f"{f}{l}", "f.last": f"{f[:1]}.{l}",
            "firstl": f"{f}{l[:1]}", "first_last": f"{f}_{l}", "last.first": f"{l}.{f}", "last": l, "lastf": f"{l}{f[:1]}",
            "first.l": f"{f}.{l[:1]}", "first-last": f"{f}-{l}"}[p]

def has_mx(domain):
    try:
        return len(dns.resolver.resolve(domain, "MX", lifetime=8)) > 0
    except Exception:
        try:
            dns.resolver.resolve(domain, "A", lifetime=8); return True  # implicit MX
        except Exception:
            return False

NAME_NEAR = re.compile(r"\b([A-Z][a-z]{1,20})(?:\s+[A-Z]\.)?\s+([A-Z][a-zA-Z'-]{1,25})\b")

def infer(local, text, pos):
    """Return a pattern for a personal email local part, using a nearby name when possible."""
    window = text[max(0, pos - 250): pos + 250]
    for m in NAME_NEAR.finditer(window):
        f, l = fold(m.group(1)), fold(m.group(2))
        if len(f) < 2 or len(l) < 2: continue
        for p in PATTERNS:
            if make(p, f, l) == local: return p, "name on page"
    m = re.fullmatch(r"([a-z]+)([._-])([a-z]+)", local)
    if m:
        a, sep, b = m.groups()
        if len(a) == 1: return ("f.last" if sep == "." else None), "shape"
        if len(b) == 1: return ("first.l" if sep == "." else None), "shape"
        return {".": "first.last", "_": "first_last", "-": "first-last"}[sep], "shape"
    return None, "unknown"

def crawl(domain):
    out = {"domain": domain, "mx": has_mx(domain), "emails": [], "patterns": {}, "pages": 0, "error": ""}
    if not out["mx"]: return out
    s = requests.Session(); s.headers["User-Agent"] = UA
    queue, seen = [f"https://{domain}/"], set()
    found = {}
    t_start = time.time()
    while queue and out["pages"] < 7 and time.time() - t_start < 60:
        url = queue.pop(0)
        if url in seen: continue
        seen.add(url)
        try:
            r = s.get(url, timeout=(6, 10), allow_redirects=True)
        except Exception as e:
            if out["pages"] == 0:
                try: r = s.get(f"http://{domain}/", timeout=12)
                except Exception: out["error"] = str(e)[:80]; break
            else: continue
        out["pages"] += 1
        if r.status_code >= 400 or "text/html" not in r.headers.get("content-type", ""): continue
        html = r.text[:600000]
        text = re.sub(r"<[^>]+>", " ", html)
        text = re.sub(r"&nbsp;|&#160;", " ", text)
        for src in (html, text):
            for m in EMAIL.finditer(src):
                e = m.group(0).strip(".").lower()
                d = e.split("@")[1]
                if not (d == domain or d.endswith("." + domain) or domain.endswith("." + d)): continue
                local = e.split("@")[0]
                if local in found or re.search(r"\.(png|jpg|gif|svg|webp)$", e): continue
                if local in GENERIC or fold(local) in GENERIC or any(ch.isdigit() for ch in local): found[local] = (None, "generic"); continue
                pos = text.find(e) if src is html else m.start()
                found[local] = infer(local, text, pos if pos >= 0 else 0)
        if out["pages"] == 1:
            base = r.url
            for h in re.findall(r'href=["\']([^"\'#]+)', html):
                u = urllib.parse.urljoin(base, h)
                if urllib.parse.urlparse(u).netloc.lower().removeprefix("www.") == urllib.parse.urlparse(base).netloc.lower().removeprefix("www.") and LINK_HINT.search(u):
                    if u not in queue and len(queue) < 6: queue.append(u)
        time.sleep(0.6)
    for local, (p, how) in found.items():
        out["emails"].append({"local": local, "pattern": p, "how": how})
        if p: out["patterns"][p] = out["patterns"].get(p, 0) + 1
    return out

if __name__ == "__main__":
    domains = [d.strip().lower() for d in open(sys.argv[1]) if d.strip()]
    done = set()
    try:
        done = {json.loads(l)["domain"] for l in open("site_patterns.jsonl")}
    except FileNotFoundError:
        pass
    todo = [d for d in domains if d not in done]
    print(f"{len(todo)} domains to crawl", flush=True)
    ex = cf.ThreadPoolExecutor(16)
    futs = {ex.submit(crawl, d): d for d in todo}
    with open("site_patterns.jsonl", "a") as f:
        i = 0
        try:
            for fu in cf.as_completed(futs, timeout=len(todo) * 3 + 600):
                i += 1
                try: res = fu.result()
                except Exception as e: res = {"domain": futs[fu], "mx": None, "emails": [], "patterns": {}, "pages": 0, "error": str(e)[:80]}
                f.write(json.dumps(res) + "\n"); f.flush()
                if i % 50 == 0: print(i, "done", flush=True)
        except cf.TimeoutError:
            print("time cap reached, skipping slow domains", flush=True)
    ex.shutdown(wait=False, cancel_futures=True)
    print("ALL DONE", flush=True)
