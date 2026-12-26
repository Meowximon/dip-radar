"""Research: collects news and social posts for a dumped asset, works out likely drivers,
and builds pros and cons with sources. Standard library only.

HONEST LIMITS
- Drivers and pros/cons come from keyword rules applied to headlines and posts. They are
  evidence to read, not proof of why a price fell. Every item links to its source.
- "Underrated but good" is subjective: sources are tiered from a list in config.json
  (top outlets, specialist/independent, unrated). Unknown sources are labelled Unrated, never "good".
- X (Twitter) needs a paid token. Reddit and StockTwits may block cloud servers. Failed
  channels are listed in channel_status, never hidden."""
import html, json, os, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
import sec
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

UA = {"User-Agent": "Mozilla/5.0 (DipRadar personal research tool)"}
SOCIAL = {"stocktwits", "reddit", "x", "hackernews"}
CHAN_FAILS = {}
EXTRAS = {}   # per-symbol extras captured while collecting (SEC meta and earnings releases)


def http_get(url, headers=None, timeout=12):
    h = dict(UA)
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


# ------------------------------------------------------------ lexicons
THEMES = {
    "Earnings / guidance": ["earnings miss", "misses", "profit falls", "profit drop", "profit warning", "guidance cut",
                            "cuts guidance", "lowers outlook", "weak results", "revenue miss", "net loss", "weak earnings",
                            "profit declines", "margin pressure"],
    "Analyst downgrade": ["downgrade", "downgrades", "price target cut", "lowers target", "cuts target", "underperform", "sell rating"],
    "Regulatory / legal": ["sebi", "lawsuit", "sues", "probe", "investigation", "penalty", "antitrust", "sec charges",
                           "regulator", "raid", "ban ", "fined", "court"],
    "Rates / macro": ["rate hike", "inflation", "fed ", "rbi ", "bond yield", "yields", "recession", "tariff", "trade war",
                      "fii selling", "outflows", "strong dollar", "dollar strength", "crude oil", "oil prices", "gdp"],
    "Market-wide selloff": ["sell-off", "selloff", "market crash", "markets fall", "stocks fall", "wall street", "sensex",
                            "nifty", "global rout", "risk-off", "nasdaq tumbles", "dow falls"],
    "Company event": ["ceo resigns", "resigns", "steps down", "stake sale", "block deal", "promoter", "pledge",
                      "debt", "layoffs", "job cuts", "delisting"],
    "Crypto-specific": ["hack", "exploit", "exchange collapse", "liquidation", "etf outflow", "delist", "depeg", "whale",
                        "stablecoin"],
    "Valuation / profit-taking": ["profit booking", "profit-taking", "overvalued", "bubble", "stretched valuation", "rich valuation"],
    "Demand / supply": ["weak demand", "demand slowdown", "supply chain", "production cut", "recall", "competition", "price war"],
    "Geopolitics": ["war", "sanctions", "tensions", "conflict", "election"],
}
RED_FLAGS = ["fraud", "accounting irregularit", "bankruptcy", "insolvency", "default", "delisting", "hack", "exploit",
             "depeg", "short seller", "ponzi", "sec charges", "money laundering", "arrested"]
BULL = ["upgrade", "beats", "beat estimates", "record profit", "surge", "rally", "rebound", "buyback", "bullish", "outperform",
        "raises guidance", "strong demand", "wins", "approval", "approved", "dividend", "oversold", "undervalued", "buy rating",
        "target raised", "raises target", "recovery", "inflows", "partnership", "bottom"]
BEAR = ["downgrade", "misses", "plunge", "slump", "falls", "cuts", "warns", "probe", "lawsuit", "fraud", "sell-off", "selloff",
        "bearish", "overvalued", "sell rating", "outflows", "default", "hack", "recall", "layoffs", "loss", "decline",
        "weak", "tumble", "crash", "drops", "slides"]
TIER_W = {"Official filing": 3.5, "Top-rated outlet": 3.0, "Specialist / independent": 2.0, "Unrated": 1.0, "Social": 1.0}


def has(text, words):
    t = " " + text.lower() + " "
    return [w for w in words if w in t]


def stance(text):
    """+1 positive, -1 negative, 0 mixed/neutral (keyword rule; can be wrong, e.g. with negations)."""
    b, r = len(has(text, BULL)), len(has(text, BEAR))
    return 1 if b > r else (-1 if r > b else 0)


def themes_of(text):
    return [k for k, w in THEMES.items() if has(text, w)]


def red_flags_of(text):
    return has(text, RED_FLAGS)


def domain_of(url):
    try:
        d = urllib.parse.urlparse(url).netloc.lower()
    except Exception:
        return ""
    return d[4:] if d.startswith("www.") else d


def tier_of(domain, tiers):
    for t, name in (("top", "Top-rated outlet"), ("specialist", "Specialist / independent")):
        if any(domain == x or domain.endswith("." + x) for x in tiers.get(t, [])):
            return name
    return "Unrated"


# ------------------------------------------------------------ parsing
def to_iso(s):
    try:
        return parsedate_to_datetime(s).astimezone(timezone.utc).isoformat(timespec="minutes")
    except Exception:
        return None


def clean_html(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def parse_rss(xml_text, channel):
    out = []
    root = ET.fromstring(xml_text)
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        src_el = it.find("source")
        source = (src_el.text or "").strip() if src_el is not None else ""
        surl = src_el.get("url", "") if src_el is not None else ""
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3]
        link = (it.findtext("link") or "").strip()
        dom = domain_of(surl) or domain_of(link)
        snippet = clean_html(it.findtext("description"))
        if len(snippet) < 40 or snippet.lower().startswith(title.lower()[:40]):
            snippet = ""          # Google News repeats the headline here; keep only real summaries
        out.append({"channel": channel, "title": title, "source": source or dom, "domain": dom, "link": link,
                    "date": to_iso(it.findtext("pubDate") or ""), "snippet": snippet[:260]})
    return out


def parse_stocktwits(js):
    out = []
    for m in json.loads(js).get("messages", []):
        sent = ((m.get("entities") or {}).get("sentiment") or {}).get("basic")
        user = (m.get("user") or {}).get("username", "")
        out.append({"channel": "stocktwits", "title": (m.get("body") or "").replace("\n", " ")[:240], "source": "StockTwits @" + user,
                    "author": user, "domain": "stocktwits.com",
                    "link": "https://stocktwits.com/%s/message/%s" % (user, m.get("id")),
                    "date": (m.get("created_at") or "")[:16].replace("Z", ""),
                    "tag": {"Bullish": 1, "Bearish": -1}.get(sent, 0)})
    return out


def parse_reddit(js):
    out = []
    for ch in json.loads(js)["data"]["children"]:
        d = ch["data"]
        out.append({"channel": "reddit", "title": d.get("title", ""), "source": "r/" + d.get("subreddit", ""), "author": d.get("author", ""),
                    "domain": "reddit.com", "link": "https://www.reddit.com" + d.get("permalink", ""),
                    "date": datetime.fromtimestamp(d.get("created_utc", 0), timezone.utc).isoformat(timespec="minutes"),
                    "score": d.get("score", 0)})
    return out


def parse_hn(js):
    out = []
    for h in json.loads(js).get("hits", []):
        out.append({"channel": "hackernews", "title": h.get("title") or "", "source": "Hacker News", "author": h.get("author", ""),
                    "domain": "news.ycombinator.com", "link": "https://news.ycombinator.com/item?id=%s" % h.get("objectID"),
                    "date": (h.get("created_at") or "")[:16]})
    return out


def parse_x(js):
    out = []
    for t in json.loads(js).get("data", []):
        out.append({"channel": "x", "title": t.get("text", "").replace("\n", " ")[:240], "source": "X post", "author": t.get("author_id", ""),
                    "domain": "x.com", "link": "https://x.com/i/web/status/" + t.get("id", ""),
                    "date": (t.get("created_at") or "")[:16]})
    return out


# ------------------------------------------------------------ fetching
def query_for(a):
    c, n, s = a["class"], a["name"], a["symbol"]
    if c == "Stock (India)":
        return "%s share price" % n
    if c == "Stock (US)":
        return "%s stock" % n
    if c == "Crypto":
        return "%s crypto price" % n
    if c == "Index":
        return "%s index" % n
    if c in ("Commodity", "Currency"):
        return "%s price" % n
    return n


def publisher_queries(a, cfg):
    """Targeted Google News searches restricted to named publishers (the same outlets Robinhood shows: Bloomberg, Reuters, Barron's, CNBC,
    Motley Fool, 24/7 Wall St., TipRanks, Simply Wall St., Seeking Alpha ...). Returns a list of query strings."""
    pubs = cfg["research"].get("publishers", {})
    c = a["class"]
    groups = {"Stock (US)": ["us_top", "us_specialist"], "ETF": ["us_top", "us_specialist"], "Stock (India)": ["in_top", "in_specialist"],
              "Crypto": ["crypto"]}.get(c, ["us_top"])
    if c == "ETF" and a["symbol"].endswith(".NS"):
        groups = ["in_top", "in_specialist"]
    base = query_for(a)
    out = []
    for g in groups:
        doms = pubs.get(g) or []
        if doms:
            out.append("%s (%s)" % (base, " OR ".join("site:" + d for d in doms)))
    return out


def why_query(a):
    """A second, reason-seeking search: asks for stories explaining the fall."""
    return "why is %s falling" % a["name"]


def stocktwits_symbol(a):
    if a["class"] == "Crypto":
        return a["symbol"].replace("-USD", "") + ".X"
    if a["class"] in ("Stock (US)",) or (a["class"] == "ETF" and not a["symbol"].endswith(".NS")):
        return a["symbol"].replace("-", ".")
    return None


def collect(a, cfg, env=None):
    """Returns (items, channel_status)."""
    rc = cfg["research"]
    env = env if env is not None else os.environ
    ch = rc["channels"]
    items, status = [], {}
    q = query_for(a)
    qe = urllib.parse.quote(q)
    days = rc["lookback_days"]

    def run(name, fn):
        if CHAN_FAILS.get(name, 0) >= 3:      # circuit breaker: a blocked channel is skipped for the rest of the run
            status[name] = "skipped: failed 3 times in a row this run"
            return
        try:
            got = fn()
            items.extend(got)
            status[name] = "ok (%d)" % len(got)
            CHAN_FAILS[name] = 0
        except Exception as e:
            CHAN_FAILS[name] = CHAN_FAILS.get(name, 0) + 1
            status[name] = "error: %s" % str(e)[:80]

    if ch.get("google_news"):
        def gnews():
            got = []
            ok = 0
            for query in [q, why_query(a)] + publisher_queries(a, cfg):
                try:
                    got += parse_rss(http_get("https://news.google.com/rss/search?q=%s+when:%dd&hl=en-IN&gl=IN&ceid=IN:en"
                                              % (urllib.parse.quote(query), days)), "news")
                    ok += 1
                except Exception as e:
                    last = e
                time.sleep(0.5)
            if not ok:
                raise last
            return got
        run("google_news", gnews)
    else:
        status["google_news"] = "disabled"
    if ch.get("yahoo_news"):
        run("yahoo_news", lambda: parse_rss(http_get(
            "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%s&region=US&lang=en-US" % urllib.parse.quote(a["symbol"])), "news"))
    else:
        status["yahoo_news"] = "disabled"
    sa_sym = a["symbol"] if a["class"] in ("Stock (US)",) or (a["class"] == "ETF" and not a["symbol"].endswith(".NS")) else None
    if ch.get("seekingalpha") and sa_sym:
        run("seekingalpha", lambda: parse_rss(http_get("https://seekingalpha.com/api/sa/combined/%s.xml" % urllib.parse.quote(sa_sym)), "news"))
    else:
        status["seekingalpha"] = "not covered for this asset" if ch.get("seekingalpha") else "disabled"
    if ch.get("sec") and a["class"] == "Stock (US)":
        def secrun():
            res = sec.company_filings(a["symbol"], a["name"], days=max(days, 21))
            EXTRAS[a["symbol"]] = {"meta": res.get("meta"), "releases": res.get("releases", [])}
            return res["items"]
        run("sec", secrun)
    else:
        status["sec"] = "not covered for this asset" if ch.get("sec") else "disabled"
    st = stocktwits_symbol(a)
    if ch.get("stocktwits") and st:
        run("stocktwits", lambda: parse_stocktwits(http_get("https://api.stocktwits.com/api/2/streams/symbol/%s.json" % st)))
    else:
        status["stocktwits"] = "disabled" if not ch.get("stocktwits") else "not covered for this asset"
    if ch.get("reddit"):
        run("reddit", lambda: parse_reddit(http_get("https://www.reddit.com/search.json?q=%s&sort=new&t=week&limit=15" % qe)))
    else:
        status["reddit"] = "disabled"
    if ch.get("hackernews") and a["class"] in ("Crypto", "Stock (US)", "Index"):
        since = int(time.time()) - days * 86400
        run("hackernews", lambda: parse_hn(http_get(
            "https://hn.algolia.com/api/v1/search_by_date?query=%s&tags=story&numericFilters=created_at_i>%d" % (qe, since))))
    else:
        status["hackernews"] = "not covered for this asset" if ch.get("hackernews") else "disabled"
    token = env.get("X_BEARER_TOKEN")
    if ch.get("x") and token:
        xq = urllib.parse.quote('"%s" lang:en -is:retweet' % a["name"])
        run("x", lambda: parse_x(http_get(
            "https://api.twitter.com/2/tweets/search/recent?max_results=20&tweet.fields=created_at,author_id&query=" + xq,
            headers={"Authorization": "Bearer " + token})))
    else:
        status["x"] = "off (needs paid X API token)" if not ch.get("x") else "no X_BEARER_TOKEN set"
    time.sleep(rc.get("sleep_seconds", 1.0))
    return items, status


# ------------------------------------------------------------ analysis
def prepare(items, cfg, now=None):
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=cfg["research"]["lookback_days"])
    tiers = cfg["research"]["tiers"]
    out, seen = [], {}
    for it in items:
        key = re.sub(r"\W+", " ", it["title"].lower())[:80]
        if not it["title"]:
            continue
        if key in seen:
            seen[key]["dups"] = seen[key].get("dups", 0) + 1   # remembered so spam is still detectable
            continue
        seen[key] = it
        if it.get("date"):
            try:
                d = datetime.fromisoformat(it["date"].replace("Z", "+00:00"))
                if d.tzinfo is None:
                    d = d.replace(tzinfo=timezone.utc)
                if d < cutoff:
                    continue
                it["age_days"] = round((now - d).total_seconds() / 86400, 1)
            except Exception:
                pass
        if it["channel"] == "sec":
            pass                    # official filings arrive pre-classified (tier, stance, themes, red flags)
        else:
            it["tier"] = "Social" if it["channel"] in SOCIAL else tier_of(it.get("domain", ""), tiers)
            it["stance"] = it["tag"] if it.get("tag") else stance((it["title"] + " " + (it.get("snippet") or "")) if it.get("snippet") else it["title"])
            it["themes"] = themes_of(it["title"] + " " + (it.get("snippet") or ""))
            it["red_flags"] = red_flags_of(it["title"])
        w = TIER_W[it["tier"]]
        if it.get("age_days") is not None and it["age_days"] <= 3:
            w *= 1.5
        it["weight"] = round(w, 2)
        out.append(it)
    out.sort(key=lambda x: (-x["weight"], x.get("age_days", 99)))
    return out


def brief(it):
    return {k: it.get(k) for k in ("title", "source", "tier", "channel", "date", "link", "themes", "stance", "snippet", "domain")}


def social_summary(items, verdict):
    soc = [i for i in items if i["channel"] in SOCIAL]
    if not soc:
        return {"n": 0, "note": "No social posts retrieved (channels may be blocked or off)."}
    bull = sum(1 for i in soc if i["stance"] > 0)
    bear = sum(1 for i in soc if i["stance"] < 0)
    tagged = bull + bear
    total = sum(1 + i.get("dups", 0) for i in soc)
    dup = sum(i.get("dups", 0) for i in soc) / total
    authors = [i.get("author") for i in soc if i.get("author")]
    top_share = max((authors.count(x) for x in set(authors)), default=0) / len(authors) if len(authors) >= 3 else 0
    flags = []
    if total >= 6 and (dup > 0.3 or top_share > 0.4):
        flags.append("Possible spam/coordinated posting (repeated text or one account dominating). Treat with extra caution.")
    bp = round(100 * bull / tagged) if tagged else None
    note = "Social data is noisy and easy to manipulate. It never raises a quality score."
    if bp is not None and total >= 6:
        if bp >= 70:
            note += " Crowd is very bullish: may be buying the dip early or ignoring risk."
        elif bp <= 30:
            note += " Crowd is very bearish: panic can mark lows, but can also mean real problems."
    return {"n": total, "bullish": bull, "bearish": bear, "bullish_pct": bp, "flags": flags, "note": note,
            "by_channel": {c: sum(1 for i in soc if i["channel"] == c) for c in {i["channel"] for i in soc}}}


GENERIC_FIRST = {"the", "bank", "state", "united", "tata", "adani", "hdfc", "icici", "bajaj", "mahindra", "nippon", "mirae", "motilal", "invesco",
                 "ishares", "spdr", "vanguard", "global", "first", "general", "american", "national", "indian", "india", "new", "power", "grasim"}


def name_keys(a):
    """Words and tickers that must appear for a news item to count as being about this asset."""
    n = a["name"].replace("&", " ").replace("(", " ").replace(")", " ")
    words = [w.strip(".,").lower() for w in n.split() if w.strip(".,")]
    keys = set()
    if len(words) >= 2:
        keys.add(" ".join(words[:2]))
    if words and words[0] not in GENERIC_FIRST and len(words[0]) >= 3:
        keys.add(words[0])
    root = a["symbol"].split(".")[0].replace("-USD", "")
    if len(root) >= 3 and root.isalpha():
        keys.add(root.lower())
    return keys


def is_relevant(a, it, keys):
    """Markets, commodities and currencies take general news. Everything else must actually mention the asset (name or ticker)."""
    if a["class"] in ("Index", "Commodity", "Currency") or it["channel"] in ("sec", "stocktwits", "reddit", "x", "hackernews"):
        return True
    text = (it["title"] + " " + (it.get("snippet") or "")).lower()
    return any(re.search(r"\b" + re.escape(k) + r"\b", text) for k in keys)


def analyse(a, row, items, status, cfg):
    all_items = prepare(items, cfg)[: cfg["research"]["max_items_per_asset"]]
    keys = name_keys(a)
    for it in all_items:
        it["relevant"] = is_relevant(a, it, keys)
    items = [i for i in all_items if i["relevant"]]      # off-topic items (sector roundups, other companies) never reach pros, cons, risks or red flags
    drivers = {}
    for it in items:
        if it["stance"] <= 0:
            for t in it["themes"]:
                d = drivers.setdefault(t, {"theme": t, "score": 0.0, "domains": set(), "examples": []})
                d["score"] += it["weight"]
                d["domains"].add(it["domain"])
                d["examples"].append(brief(it))
    dl = []
    for d in sorted(drivers.values(), key=lambda x: -x["score"])[:4]:
        n = len(d["domains"])
        dl.append({"theme": d["theme"], "n_sources": n, "evidence": "strong" if n >= 3 else ("moderate" if n == 2 else "weak"),
                   "examples": d["examples"][:3]})
    pros = [brief(i) for i in items if i["stance"] > 0][:12]
    cons = [brief(i) for i in items if i["stance"] < 0][:12]
    flags = sorted({f for i in items for f in i["red_flags"]})
    docs = [i for i in items if i["channel"] in ("news", "sec")]
    # news-derived risks: one line per theme among negative items, plus red flags
    risks_news, seen_t = [], set()
    for i in sorted(items, key=lambda x: (not x["red_flags"], -x["weight"])):       # red-flag items first, then by source weight
        if i["channel"] == "social" or not (i["stance"] < 0 or i["red_flags"]):
            continue
        theme = ("Red flag: " + ", ".join(i["red_flags"])) if i["red_flags"] else ((i["themes"] or ["Negative coverage"])[0])
        if theme in seen_t:
            continue
        seen_t.add(theme)
        risks_news.append({"theme": theme, "title": i["title"], "source": i["source"], "date": i["date"], "tier": i["tier"], "link": i["link"]})
    risks_news = risks_news[:8]
    dated = sorted([i for i in items if i.get("date") and i["channel"] in ("news", "sec")], key=lambda x: x["date"], reverse=True)
    timeline = [{"date": i["date"][:10], "title": i["title"], "source": i["source"], "tier": i["tier"], "link": i["link"], "stance": i["stance"]} for i in dated[:12]]
    pub = {}
    for i in docs:
        dom = re.sub(r"^(www|m|uk|in|ca|au)\.", "", i.get("domain") or i["source"])
        e = pub.setdefault(dom, {"names": {}, "tier": i["tier"], "n": 0})
        e["n"] += 1
        e["names"][i["source"]] = e["names"].get(i["source"], 0) + 1
    publishers = []
    for dom, e in sorted(pub.items(), key=lambda kv: -kv[1]["n"])[:10]:
        nice = [n for n in sorted(e["names"], key=lambda n: -e["names"][n]) if "." not in n] or [dom]
        publishers.append({"source": nice[0], "tier": e["tier"], "n": e["n"]})
    nd = len({i["domain"] for i in docs})
    evidence = "none" if nd == 0 else ("thin" if nd <= 2 else ("moderate" if nd <= 4 else "strong"))
    ex = EXTRAS.get(a["symbol"], {})
    releases = [{"date": x["date"], "url": x["url"], "summary": x["summary"]} for x in ex.get("releases", [])]
    head = "%s is down %.1f%% in 30 days (%s)." % (a["name"], abs(row["ret30"]), row["cause"].lower())
    if dl:
        head += " Sources most often point to: " + "; ".join("%s (%d source%s, %s evidence)" % (
            d["theme"].lower(), d["n_sources"], "" if d["n_sources"] == 1 else "s", d["evidence"]) for d in dl[:3]) + "."
    else:
        head += " No clear reason found in recent sources; it may be a technical, sector or market-wide move."
    if releases and releases[0]["summary"]:
        head += " The latest earnings release (%s) says: %s" % (releases[0]["date"], " ".join(releases[0]["summary"][:2]))
    disagree = None
    if len(pros) >= 2 and len(cons) >= 2:
        disagree = "Sources disagree: there are both positive and negative takes in the last %d days." % cfg["research"]["lookback_days"]
    return {"symbol": a["symbol"], "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "available": len(docs) > 0, "channel_status": status,
            "counts": {c: sum(1 for i in items if i["channel"] == c) for c in {i["channel"] for i in items}},
            "why": {"headline": head, "drivers": dl, "red_flags": flags, "disagreement": disagree,
                    "caveat": "Rule-based reading of headlines, snippets and filings, not proof. Open the links to verify."},
            "pros": pros, "cons": cons, "risks_news": risks_news, "timeline": timeline, "publishers": publishers, "evidence": evidence,
            "sec": {"meta": ex.get("meta"), "releases": releases, "n_filings": sum(1 for i in items if i["channel"] == "sec")},
            "social": social_summary(items, row["verdict"]), "items": [dict(brief(i), relevant=i["relevant"]) for i in all_items], "n_offtopic": len(all_items) - len(items),
            "ai": None, "ai_status": "not attempted",
            "_release_text": (ex.get("releases") or [{}])[0].get("text") if ex.get("releases") else None}


