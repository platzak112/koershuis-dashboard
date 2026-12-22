import json, datetime, urllib.request, re
import xml.etree.ElementTree as ET
import yfinance as yf

NOW = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=1)))

def candles(ticker):
    df = yf.download(ticker, period="3mo", interval="1d", progress=False, auto_adjust=False)
    df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    out = []
    for idx, row in df.iterrows():
        out.append({"d": idx.strftime("%Y-%m-%d"),
                    "o": round(float(row["Open"]), 2), "h": round(float(row["High"]), 2),
                    "l": round(float(row["Low"]), 2), "c": round(float(row["Close"]), 2)})
    return out

def news():
    url = "https://news.google.com/rss/search?q=crude+oil+when:2d&hl=en-US&gl=US&ceid=US:en"
    with urllib.request.urlopen(url, timeout=20) as r:
        root = ET.fromstring(r.read())
    out = []
    for i in root.iter("item"):
        out.append({"title": i.findtext("title", ""), "link": i.findtext("link", ""), "pub": i.findtext("pubDate", "")})
    return out[:30]

BULL = ["rally", "surge", "jump", "rise", "gain", "climb", "rebound", "tight", "cut", "draw"]
BEAR = ["fall", "drop", "slump", "glut", "decline", "slide", "plunge", "selloff", "build", "weak"]

def sentiment(title):
    t = title.lower()
    b = sum(1 for w in BULL if re.search(r"\b" + w, t))
    s = sum(1 for w in BEAR if re.search(r"\b" + w, t))
    return b, s

def score(items):
    b = s = 0
    for it in items:
        x, y = sentiment(it["title"])
        b += x; s += y
    if b + s == 0:
        return 50
    return max(0, min(100, round(50 + 50 * (b - s) / (b + s))))

def load_old():
    try:
        with open("data.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"hist": [], "items": []}

old = load_old()
wti = candles("CL=F")
brent = candles("BZ=F")
headlines = news()
sc = score(headlines)
now_iso = NOW.isoformat(timespec="minutes")
last_wti = wti[-1]["c"] if wti else None
last_brent = brent[-1]["c"] if brent else None
wti_slot = wti[-2]["c"] if len(wti) > 1 else last_wti
brent_slot = brent[-2]["c"] if len(brent) > 1 else last_brent

hist = old.get("hist", [])
hist.append({"t": now_iso, "score": sc, "brent": last_brent, "wti": last_wti})
hist = hist[-200:]

items = []
for h in headlines:
    b, s = sentiment(h["title"])
    items.append({"t": now_iso, "tekst": h["title"], "url": h["link"], "bull": b >= s})
items = items[:10]

data = {
    "updated": now_iso,
    "hist": hist,
    "candles": wti,
    "last": {"score": sc, "brent": last_brent, "wti": last_wti,
             "brentSlot": brent_slot, "wtiSlot": wti_slot},
    "items": items,
}
with open("data.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
with open("data.js", "w", encoding="utf-8") as f:
    f.write("window.DATA = " + json.dumps(data, ensure_ascii=False) + ";")
print("ok", sc, last_wti, last_brent)
