"""Append-only signal ledger (JSON lines, hash-chained) and the replay that rebuilds every signal's state.

Nothing is ever overwritten or deleted by the code. Each line stores the hash of the previous line, so an
edit to an old line is detectable by verify(). This is tamper-EVIDENT, not tamper-proof: the repo owner
could still rewrite the whole file, and Git history shows if they did."""
import hashlib, json, os

GENESIS = "0" * 64
CLOSED = {"CLOSED"}


def _hash(prev, body):
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True, separators=(",", ":"))).encode()).hexdigest()


class Ledger:
    def __init__(self, path):
        self.path = path
        self.events = []
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.events = [json.loads(l) for l in f if l.strip()]
        self._saved = len(self.events)

    def head(self):
        return self.events[-1]["hash"] if self.events else GENESIS

    def append(self, evs, ts):
        for e in evs:
            body = {"seq": len(self.events) + 1, "ts": ts, "type": e["type"], "signal_id": e.get("signal_id"),
                    "data": e.get("data", {}), "prev": self.head()}
            body["hash"] = _hash(body["prev"], {k: v for k, v in body.items() if k != "hash"})
            self.events.append(body)

    def verify(self):
        prev = GENESIS
        for i, e in enumerate(self.events):
            body = {k: v for k, v in e.items() if k != "hash"}
            if e["prev"] != prev or e["seq"] != i + 1 or _hash(prev, body) != e["hash"]:
                return False, e["seq"]
            prev = e["hash"]
        return True, None

    def save(self):
        """Appends only the new lines; existing lines are never rewritten."""
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            for e in self.events[self._saved:]:
                f.write(json.dumps(e, sort_keys=True, separators=(",", ":")) + "\n")
        self._saved = len(self.events)


def net_return(sig):
    """Net return % of the whole position, from the recorded fills and exits only."""
    o = sig["original"]
    P = o["params"]
    if sig["fill"] is None or not sig["exits"]:
        return None, None
    slip = P["slippage_pct"] / 100
    e = sig["fill"] * (1 + slip)
    gross = sum(x["fraction"] * (x["price"] * (1 - slip) / e - 1) for x in sig["exits"])
    net = gross - P["round_trip_cost_pct"] / 100
    inr = None
    if sig.get("fx_entry") and sig.get("fx_exit"):
        inr = (1 + net) * (sig["fx_exit"] / sig["fx_entry"]) - 1
    return round(net * 100, 3), (round(inr * 100, 3) if inr is not None else None)


def replay(events):
    """Rebuild all signals (and logged assessments) from events only."""
    sigs, assess = {}, []
    for e in events:
        t, sid, d = e["type"], e.get("signal_id"), e.get("data", {})
        if t == "ASSESSMENT":
            assess.append({"ts": e["ts"], **d})
            continue
        if t == "SIGNAL_CREATED":
            sigs[sid] = {"id": sid, "original": d, "status": "PENDING", "stop": d["stop"], "t1": d["t1"], "t2": d["t2"],
                         "t1_hit": False, "fill": None, "fill_date": None, "remaining": 0.0, "exits": [], "obs": [],
                         "amendments": [], "review": None, "closed_date": None, "close_reason": None, "ambiguous": False,
                         "pending_bars": 0, "bars_held": 0, "hi_close": None, "last_bar": d["created_bar"], "max_high": None,
                         "min_low": None, "net_return": None, "net_return_inr": None, "fx_entry": None, "fx_exit": None,
                         "notes": [], "event_seqs": [e["seq"]], "created_ts": e["ts"]}
            continue
        s = sigs.get(sid)
        if not s:
            continue
        s["event_seqs"].append(e["seq"])
        if t == "PRICE_OBS":
            s["obs"].append([d["date"], d["o"], d["h"], d["l"], d["c"]])
            s["last_bar"] = d["date"]
            if s["status"] == "PENDING":
                s["pending_bars"] += 1
            elif s["status"] == "OPEN":
                s["bars_held"] += 1
                s["max_high"] = max(s["max_high"], d["h"])
                s["min_low"] = min(s["min_low"], d["l"])
                if s["t1_hit"]:
                    s["hi_close"] = max(s["hi_close"] or d["c"], d["c"])
        elif t == "ENTRY_TRIGGERED":
            s.update(status="OPEN", fill=d["price"], fill_date=d["date"], remaining=1.0, max_high=d["bar_high"],
                     min_low=d["bar_low"], fx_entry=d.get("fx"))
            s["bars_held"] = 0
        elif t == "EXIT_LEG":
            s["exits"].append({"price": d["price"], "fraction": d["fraction"], "reason": d["reason"], "date": d["date"]})
            s["remaining"] = round(s["remaining"] - d["fraction"], 6)
            if d["reason"] == "T1":
                s["t1_hit"] = True
                s["hi_close"] = s["obs"][-1][4] if s["obs"] else None
        elif t == "STOP_UPDATED":
            s["stop"] = d["stop"]
        elif t == "AMENDMENT":
            s["amendments"].append({"ts": e["ts"], **d})
            if d["field"] in ("stop", "t1", "t2"):
                s[d["field"]] = d["new"]
        elif t == "NOTE":
            s["notes"].append(d.get("text", ""))
            if d.get("ambiguous"):
                s["ambiguous"] = True
        elif t == "REVIEW":
            s["review"] = d
        elif t == "CLOSED":
            s.update(status="CLOSED", closed_date=d["date"], close_reason=d["reason"], remaining=0.0,
                     fx_exit=d.get("fx"))
            if d.get("ambiguous"):
                s["ambiguous"] = True
            s["net_return"], s["net_return_inr"] = net_return(s)
    return sigs, assess
