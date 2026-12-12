# email-pattern-finder

**Discover a company's email pattern from its own website, then generate ranked, verifiable email guesses for any list of people.**

Two small, dependency-light tools that work together:

1. **`site_patterns.py`** — give it a list of domains and it crawls each company's *own* website (home plus a few contact/about/team/legal pages, no search engines) to find real staff emails and infer the pattern they use (`first.last`, `flast`, `first`, and 12 common variants). Also checks MX so you skip dead domains. Outputs one JSON line per domain.

2. **`guess_emails.py`** — give it a CSV of people (`first, last, domain`) and it produces ranked email guesses. If you pass the `site_patterns.jsonl` from step 1, it prefers each domain's observed pattern and returns just the top 1 to 2 guesses; otherwise it falls back to the standard pattern order (top 6). Free-mail domains and nameless rows are skipped.

## Why it works

Most companies use one consistent email pattern. Observing a single real address on the public site usually reveals it, which turns "guess and spray" into "one high-confidence guess you can verify."

## Quick start

```bash
pip install requests dnspython

# 1) learn each domain's pattern from its public site
printf "acme.com\nexample.io\n" > domains.txt
python3 site_patterns.py domains.txt > site_patterns.jsonl

# 2) rank email guesses for your people
#    people.csv columns: first,last,domain
python3 guess_emails.py people.csv site_patterns.jsonl > guesses.csv
```

## Notes

- Polite crawler: one site at a time, a handful in parallel, 7 pages max, 60s cap per domain.
- No data, keys, or contact lists ship with this repo. Bring your own input.
- Verify guesses with your own SMTP/MX checker before sending, and respect privacy laws (GDPR, CAN-SPAM) and each site's terms.

## License

MIT
