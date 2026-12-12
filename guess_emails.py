#!/usr/bin/env python3
"""Generate ranked email guesses for a list of people.

Input CSV needs columns: first, last, domain  (company email domain, e.g. acme.com).
Optional: site_patterns.jsonl (output of site_patterns.py) to prefer each domain's
real, observed email pattern over the standard order.

Usage:
    python3 guess_emails.py people.csv [site_patterns.jsonl] > guesses.csv
"""
import csv, json, re, sys
from site_patterns import PATTERNS, make, fold

FREE = set("gmail.com googlemail.com yahoo.com yahoo.co.in yahoo.co.uk ymail.com hotmail.com "
           "outlook.com live.com msn.com icloud.com me.com mac.com aol.com proton.me protonmail.com "
           "gmx.com web.de mail.com zoho.com yandex.com rediffmail.com qq.com 163.com".split())

def dom(u):
    return re.sub(r"^https?://", "", (u or "").strip().lower()).split("/")[0].removeprefix("www.")

def load_site_patterns(path):
    patterns = {}
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        best = sorted((r.get("patterns") or {}).items(), key=lambda kv: -kv[1])
        if best:
            patterns[r["domain"]] = [p for p, _ in best]
    return patterns

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    people = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")))
    site = load_site_patterns(sys.argv[2]) if len(sys.argv) > 2 else {}

    w = csv.writer(sys.stdout)
    w.writerow(["first", "last", "domain", "rank", "email", "pattern", "source"])
    for p in people:
        f = fold((p.get("first") or "").split()[0] if p.get("first") else "")
        l = fold(p.get("last") or "")
        d = dom(p.get("domain") or "")
        if not f or not d or d in FREE:
            continue
        observed = site.get(d)
        order = (observed + [x for x in PATTERNS if x not in observed]) if observed else list(PATTERNS)
        source = "observed site pattern" if observed else "standard order"
        if not l:
            order = ["first"]
        seen = set()
        rank = 0
        for pat in order:
            local = make(pat, f, l) if l else f
            email = f"{local}@{d}"
            if email in seen:
                continue
            seen.add(email)
            rank += 1
            w.writerow([p.get("first", ""), p.get("last", ""), d, rank, email, pat, source])
            if rank >= (2 if observed else 6):  # cap: known pattern 2, unknown top 6
                break

if __name__ == "__main__":
    main()
