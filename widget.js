// Dip Radar widget for Scriptable (Medium size)
// Edit these two lines after you create your GitHub repo:
const USER = "YOUR-GITHUB-USERNAME";
const REPO = "dip-radar";

const PAGE = `https://${USER}.github.io/${REPO}/`;
const fm = FileManager.local();
const cachePath = fm.joinPath(fm.documentsDirectory(), "dip-radar-cache2.json");

async function load(name) {
  const req = new Request(PAGE + name + "?t=" + Date.now());
  req.timeoutInterval = 20;
  return await req.loadJSON();
}
let dips = null, sig = null, stale = false;
try {
  dips = await load("latest.json");
  try { sig = await load("signals.json"); } catch (e) {}
  fm.writeString(cachePath, JSON.stringify({ dips, sig }));
} catch (e) {
  stale = true;
  try { const c = JSON.parse(fm.readString(cachePath)); dips = c.dips; sig = c.sig; } catch (e2) {}
}

const fg = Color.dynamic(Color.black(), Color.white());
const dim = Color.gray();
const w = new ListWidget();
w.backgroundColor = Color.dynamic(Color.white(), new Color("#1c1c1e"));
w.setPadding(10, 12, 10, 12);
w.url = PAGE;   // tap opens the full page

function line(parent, text, size, color, bold) {
  const t = parent.addText(text);
  t.font = bold ? Font.semiboldSystemFont(size) : Font.systemFont(size);
  t.textColor = color || fg;
  t.lineLimit = 1;
  t.minimumScaleFactor = 0.6;
  return t;
}
const num = x => x == null ? "–" : (Math.abs(x) >= 100 ? x.toFixed(1) : x.toPrecision(4).replace(/\.?0+$/, ""));

if (!dips) {
  line(w, "Dip Radar", 13, fg, true);
  line(w, "No data yet. Check USER/REPO in the script and that the first scan has run.", 10, dim);
} else {
  const ageH = (Date.now() - new Date(dips.generated_at).getTime()) / 36e5;
  if (ageH > 12) stale = true;
  const head = w.addStack();
  line(head, "Dip Radar · AI signals", 12, fg, true);
  head.addSpacer();
  line(head, (stale ? "stale · " : "") + dips.generated_at.slice(0, 16).replace("T", " ") + " UTC", 8, stale ? Color.red() : dim);
  w.addSpacer(4);

  const active = sig && sig.active ? sig.active : [];
  if (active.length) {
    for (const a of active.slice(0, 3)) {
      const r = w.addStack();
      r.layoutVertically();
      const top = r.addStack();
      line(top, a.name, 12, fg, true);
      top.addSpacer();
      line(top, a.status === "OPEN" ? "OPEN" : "WAITING", 9, a.status === "OPEN" ? Color.green() : Color.orange(), true);
      line(r, `Entry ≤ ${num(a.entry)} · Stop ${num(a.stop)} · T1 ${num(a.t1)} · T2 ${num(a.t2)}`, 9, fg);
      line(r, `Conf ${Math.round(a.confidence)} · R/R ${a.rr} · price ${num(a.last_price)} (${a.price_date || "?"})` + (a.data_gap ? " · DATA GAP" : ""), 8, a.data_gap ? Color.red() : dim);
      w.addSpacer(3);
    }
  } else {
    line(w, "No active BUY signals", 13, fg, true);
    line(w, "Not forcing a signal is by design.", 9, dim);
    w.addSpacer(3);
    const d = dips.assets.filter(a => a.verdict === "Strong candidate" || a.verdict === "Watch")
      .sort((x, y) => y.dip * y.quality - x.dip * x.quality)[0];
    if (d) line(w, `Biggest dip worth researching: ${d.name} ${d.ret30.toFixed(1)}% (${d.price_date})`, 9, dim);
  }
  line(w, "Paper signals, research only. Not advice.", 7.5, dim);
}
w.refreshAfterDate = new Date(Date.now() + 30 * 60 * 1000);
Script.setWidget(w);
if (!config.runsInWidget) await w.presentMedium();
Script.complete();
