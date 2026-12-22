"""SEC EDGAR: official filings for US-listed companies. Standard library only.

Why: a company's own filings (earnings releases, guidance changes, executive departures, impairments, delisting notices) are the most
reliable "why did it fall" evidence there is. EDGAR data is public, free and needs no key.

Fair-access rules (SEC): declare a User-Agent with contact details, and stay at or under 10 requests per second in total. We stay near 6/s and cap the
number of requests per run. Set the secret SEC_USER_AGENT to something like "Your Name you@example.com"; without it requests may be refused.
Full-text reading is limited to the earnings press release (Exhibit 99.1) of a recent 8-K, which is public domain."""
import html, json, os, re, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

BUDGET = {"left": 120}          # max requests per run
_LAST = [0.0]
_CIK = {}

ITEM_LABELS = {
    "1.01": "Entered a material agreement", "1.02": "Terminated a material agreement", "1.03": "Bankruptcy or receivership",
    "2.01": "Completed an acquisition or disposal", "2.02": "Results of operations (earnings release)", "2.03": "New financial obligation",
    "2.04": "Triggering event accelerating debt", "2.05": "Exit or disposal costs (restructuring)", "2.06": "Material impairment",
    "3.01": "Delisting or listing-standard notice", "3.02": "Unregistered equity sale", "4.01": "Change of auditor",
    "4.02": "Prior financials should no longer be relied on", "5.01": "Change in control", "5.02": "Executive or director change",
    "5.03": "Bylaw change", "5.07": "Shareholder vote results", "7.01": "Regulation FD disclosure", "8.01": "Other events",
    "9.01": "Financial statements and exhibits"}
RED_ITEMS = {"1.03": "bankruptcy", "2.04": "debt acceleration", "2.06": "impairment", "3.01": "delisting notice",
             "4.01": "auditor change", "4.02": "non-reliance on financials"}
ITEM_THEME = {"2.02": "Earnings / guidance", "2.06": "Earnings / guidance", "2.05": "Company event", "5.02": "Company event",
              "1.01": "Company event", "1.02": "Company event", "2.04": "Company event", "3.01": "Regulatory / legal", "4.02": "Regulatory / legal"}


def user_agent():
    return os.environ.get("SEC_USER_AGENT") or "DipRadar personal research tool (no contact configured; set SEC_USER_AGENT)"


def get(url, timeout=20):
    if BUDGET["left"] <= 0:
        raise RuntimeError("SEC request budget used up for this run")
    wait = 0.17 - (time.time() - _LAST[0])
    if wait > 0:
        time.sleep(wait)
    BUDGET["left"] -= 1
    req = urllib.request.Request(url, headers={"User-Agent": user_agent(), "Accept-Encoding": "identity"})
    _LAST[0] = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(3_000_000).decode("utf-8", "replace")


def cik_for(ticker):
    if not _CIK:
        for row in json.loads(get("https://www.sec.gov/files/company_tickers.json")).values():
            _CIK[row["ticker"].upper()] = str(row["cik_str"]).zfill(10)
    return _CIK.get(ticker.upper())


def parse_submissions(js, days=21, today=None):
    """Returns (meta, filings) from a submissions JSON document."""
    d = json.loads(js) if isinstance(js, str) else js
    today = today or datetime.now(timezone.utc).date()
    cutoff = (today - timedelta(days=days)).isoformat()
    r = d["filings"]["recent"]
    cik = str(d.get("cik", "")).lstrip("0")
    meta = {"name": d.get("name"), "sic": d.get("sicDescription"), "exchanges": d.get("exchanges"),
            "state_of_inc": d.get("stateOfIncorporation"), "fiscal_year_end": d.get("fiscalYearEnd"), "website": d.get("website") or None}
    out = []
    forms = {"8-K", "10-Q", "10-K", "8-K/A", "6-K", "20-F", "S-3", "424B5", "SC 13D", "SC 13G"}
    for i, form in enumerate(r["form"]):
        date = r["filingDate"][i]
        if date < cutoff or form not in forms:
            continue
        acc = r["accessionNumber"][i]
        items = [x.strip() for x in (r.get("items", [""] * len(r["form"]))[i] or "").split(",") if x.strip()]
        nodash = acc.replace("-", "")
        out.append({"form": form, "date": date, "accession": acc, "items": items, "cik": cik,
                    "url": "https://www.sec.gov/Archives/edgar/data/%s/%s/%s-index.htm" % (cik, nodash, acc)})
    return meta, out


def filing_item(name, f):
    """A research-style item for a filing (same shape as news items)."""
    labels = [ITEM_LABELS.get(c, "Item " + c) for c in f["items"] if c != "9.01"]
    what = "; ".join(labels[:3]) if labels else {"10-Q": "Quarterly report", "10-K": "Annual report"}.get(f["form"], "Filing")
    reds = sorted({RED_ITEMS[c] for c in f["items"] if c in RED_ITEMS})
    themes = sorted({ITEM_THEME[c] for c in f["items"] if c in ITEM_THEME})
    return {"channel": "sec", "title": "%s filed a %s on %s: %s" % (name, f["form"], f["date"], what), "source": "SEC EDGAR", "domain": "sec.gov",
            "link": f["url"], "date": f["date"] + "T00:00", "tier": "Official filing", "stance": -1 if reds else 0, "themes": themes,
            "red_flags": reds, "snippet": "Official filing. Items: " + (", ".join(f["items"]) or "n/a"), "form": f["form"], "items": f["items"],
            "accession": f["accession"], "cik": f["cik"]}


def html_to_text(s):
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?s)<br\s*/?>|</p>|</div>|</tr>|</li>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = html.unescape(s).replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", s)).strip()


def find_exhibit_url(index_html, cik, accession):
    """Finds the Exhibit 99.1 (earnings press release) link on a filing index page."""
    for row in re.split(r"(?i)<tr", index_html):
        if re.search(r">\s*EX-99(\.1)?\s*<", row):
            m = re.search(r'href="(/Archives/edgar/data/[^"]+\.(?:htm|html|txt))"', row, re.I)
            if m:
                return "https://www.sec.gov" + m.group(1)
    return None


KEY_WORDS = ("revenue", "net income", "net loss", "earnings per share", "diluted", "guidance", "expects", "outlook", "reduce", "lower",
             "decrease", "decline", "increase", "operating", "margin", "full-year", "full year", "impairment", "restructuring", "cost")


def extractive_summary(text, max_sentences=6, max_chars=1000):
    """Picks the sentences that carry numbers and results/guidance language, in original order. No AI, nothing invented."""
    boiler = ("forward-looking", "safe harbor", "risks and uncertainties", "undue reliance", "cautionary statement")
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z$])", re.sub(r"\s+", " ", text))
             if 40 <= len(s.strip()) <= 420 and not any(b in s.lower() for b in boiler)]
    scored = []
    for i, s in enumerate(sents):
        low = s.lower()
        score = 2 * sum(1 for k in KEY_WORDS if k in low) + (2 if re.search(r"\d", s) else 0) + (1 if "%" in s or "$" in s else 0)
        scored.append((score, i, s))
    best = sorted(sorted(scored, reverse=True)[:max_sentences], key=lambda x: x[1])
    out, n = [], 0
    for _, _, s in best:
        if n + len(s) > max_chars:
            break
        out.append(s)
        n += len(s)
    return out


def earnings_release(f, max_chars=14000):
    """Reads the Exhibit 99.1 press release of an 8-K that carries Item 2.02. Returns text or None."""
    page = get(f["url"])
    ex = find_exhibit_url(page, f["cik"], f["accession"])
    if not ex:
        return None
    return html_to_text(get(ex))[:max_chars]


def company_filings(ticker, name, days=21, read_releases=True):
    """Everything we know from EDGAR for one ticker. Raises on network problems (caller records the channel status)."""
    cik = cik_for(ticker)
    if not cik:
        return {"items": [], "meta": None, "releases": [], "note": "not an SEC-registered US ticker"}
    meta, fl = parse_submissions(get("https://data.sec.gov/submissions/CIK%s.json" % cik), days=days)
    items = [filing_item(name, f) for f in fl]
    releases = []
    if read_releases:
        for f in fl:
            if f["form"] == "8-K" and "2.02" in f["items"] and len(releases) < 1:
                try:
                    txt = earnings_release(f)
                except Exception:
                    txt = None
                if txt:
                    releases.append({"date": f["date"], "url": f["url"], "summary": extractive_summary(txt), "text": txt})
    return {"items": items, "meta": meta, "releases": releases}
