"""Bitcoin-dashboard: zelfde werking als update.py (olie), schrijft bitcoin.json en bitcoin.js."""
import json, datetime, urllib.request, re, email.utils, os
import xml.etree.ElementTree as ET
import yfinance as yf
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Amsterdam")

NOW = datetime.datetime.now(TZ)
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL = "gemini-flash-latest"
GURL = "https://generativelanguage.googleapis.com/v1beta/models/" + MODEL + ":generateContent?key="

# Gemini is geregeld overbelast (503) of traag. Daarom een rij reservemodellen en een tweede ronde.
MODELLEN = [MODEL, "gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.1-flash-lite"]
GEMINI_TOT = []   # moment waarop het Gemini-tijdbudget van deze ronde op is

def gemini(prompt, want_json=True):
    import time
    cfg = {"responseMimeType": "application/json"} if want_json else {}
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": cfg}).encode()
    if not GEMINI_TOT:
        GEMINI_TOT.append(time.monotonic() + 8 * 60)
    last = RuntimeError("geen Gemini-model beschikbaar")
    for wacht in (0, 20, 45):
        if wacht:
            if time.monotonic() + wacht >= GEMINI_TOT[0]:
                break
            time.sleep(wacht)
        for model in list(MODELLEN):
            try:
                url = "https://generativelanguage.googleapis.com/v1beta/models/" + model + ":generateContent?key=" + GEMINI_KEY
                req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=75) as r:
                    resp = json.loads(r.read())
                uit = json.loads(resp["candidates"][0]["content"]["parts"][0]["text"])
                # wat werkt gaat vooraan, zodat de volgende vraag daar begint
                MODELLEN.remove(model); MODELLEN.insert(0, model)
                return uit
            except Exception as e:
                last = e
                print("Gemini mislukt met", model, repr(e))
                if getattr(e, "code", None) == 404:
                    MODELLEN.remove(model)   # model bestaat niet (meer)
            if time.monotonic() >= GEMINI_TOT[0]:
                raise last
    raise last

def herstel(rijen):
    """Yahoo geeft soms (vooral voor de dag van vandaag) alleen een slotkoers en 0 voor open, hoog of laag.
    Zo'n candle zou tot nul doorlopen: open wordt dan het vorige slot, hoog en laag volgen uit open en slot."""
    vorige = None
    for r in rijen:
        if min(r["o"], r["h"], r["l"]) <= 0 < r["c"]:
            if r["o"] <= 0:
                r["o"] = vorige or r["c"]
            r["h"] = max(r["h"], r["o"], r["c"])
            r["l"] = min(v for v in (r["l"], r["o"], r["c"]) if v > 0)
        vorige = r["c"]

def candles(ticker):
    df = yf.download(ticker, period="4mo", interval="1d", progress=False, auto_adjust=False)
    df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    df = df.dropna(subset=["Open", "High", "Low", "Close"])
    out = []
    for idx, row in df.iterrows():
        out.append({"d": idx.strftime("%Y-%m-%d"),
                    "o": round(float(row["Open"]), 2), "h": round(float(row["High"]), 2),
                    "l": round(float(row["Low"]), 2), "c": round(float(row["Close"]), 2)})
    herstel(out)
    return out

from urllib.parse import quote_plus
DAGEN_TERUG = 3  # dagen terug voor nieuws; de lijst op de pagina toont dezelfde periode
def gnews(zoek):
    return "https://news.google.com/rss/search?q=" + quote_plus(zoek + " when:%dd" % DAGEN_TERUG) + "&hl=en-US&gl=US&ceid=US:en"
# Brede Bitcoin-zoekopdrachten plus wire- en vakbronnen (via Google News).
FEEDS = [("Google News", gnews(z), "") for z in [
    "bitcoin", "bitcoin price", "BTC", "bitcoin ETF", "bitcoin regulation", "bitcoin mining",
    "site:reuters.com bitcoin", "site:apnews.com bitcoin", "site:cnbc.com bitcoin", "site:bloomberg.com bitcoin",
    "site:ft.com bitcoin", "site:coindesk.com bitcoin", "site:theblock.co bitcoin",
]] + [
    ("Bing News", "https://www.bing.com/news/search?q=bitcoin&format=rss", ""),
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/", "CoinDesk"),
]
# Alleen koppen die over Bitcoin of de cryptomarkt gaan.
ONDERWERP = re.compile(r"bitcoin|\bbtc\b|crypto|satoshi|microstrategy|halving", re.I)

def moment(h):
    try:
        return email.utils.parsedate_to_datetime(h["pub"]).timestamp()
    except Exception:
        return 0

def lees_feed(url, vaste_bron):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; koershuis/1.0)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        root = ET.fromstring(r.read())
    out = []
    for i in root.iter("item"):
        kop = (i.findtext("title", "") or "").strip()
        bron = vaste_bron
        for el in i:
            if el.tag.split("}")[-1].lower() == "source" and el.text:
                bron = el.text.strip()
        if "news.google" in url and " - " in kop:
            kop, bron = kop.rsplit(" - ", 1)
        out.append({"title": kop, "bron": bron, "link": i.findtext("link", ""), "pub": i.findtext("pubDate", "")})
    return out

def news():
    """Google News eerst; lukt dat niet, dan de andere bronnen. Geen nieuws is geen fout."""
    # Kalenderdagen: vandaag en de 2 dagen ervoor, gerekend vanaf middernacht Nederlandse tijd.
    grens = datetime.datetime.combine(NOW.date() - datetime.timedelta(days=DAGEN_TERUG - 1), datetime.time(), TZ).timestamp()
    out = []
    for naam, url, vaste_bron in FEEDS:
        try:
            gevonden = [h for h in lees_feed(url, vaste_bron) if moment(h) >= grens and geschikt(h["title"], h["bron"]) and ONDERWERP.search(h["title"])]
            print("nieuwsbron", naam, "->", len(gevonden), "koppen")
            out += gevonden
        except Exception as e:
            print("nieuwsbron", naam, "niet bereikbaar:", repr(e))
    out.sort(key=moment, reverse=True)
    return out

GEEN_BRON = ["blog", "substack", "medium", "seeking alpha", "motley fool", "fool.com", "zerohedge"]

EMOTICONS = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u23E9-\u23FA\uFE0F\u200D\u20E3]+")

def schoon(tekst):
    """Haal emoticons uit een kop."""
    return re.sub(r"\s+", " ", EMOTICONS.sub(" ", tekst or "")).strip()

def geschikt(kop, bron):
    """Geen blogs en geen koppen die als vraag eindigen."""
    k = (kop or "").strip().rstrip("\"'”’) ").strip()
    if not k or k.endswith("?") or k.endswith("？") or "blog" in k.lower():
        return False
    return not any(g in (bron or "").lower() for g in GEEN_BRON)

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

# Achtergrond, vooruitblikken en analyses horen niet bij het sentiment.
RUIS = re.compile(r"jaaroverzicht|vooruitblik|vooruitzicht|outlook|kijkje|achtergrond|analyse|uitleg|explainer|weekoverzicht|jaarverslag|voorspel|koersdoel", re.I)

def classify_missing(titles, cache):
    """Vertaal en bepaal de richting van koppen die nog niet in de cache staan, in één verzoek."""
    todo = [t for t in titles if t and (t not in cache or cache[t].get("v") != 2)]
    if not GEMINI_KEY:
        return cache
    # alle nieuwe koppen, in porties zodat het antwoord compleet blijft
    for begin in range(0, len(todo), 40):
        classificeer(todo[begin:begin + 40], cache)
    return cache

def classificeer(todo, cache):
    prompt = ("Hieronder staan Engelse nieuwskoppen over Bitcoin en crypto. Geef per kop: "
              "de Nederlandse vertaling in 'nl'; de verwachte richting van de Bitcoinprijs in 'r': "
              "'opwaarts' als het nieuws de Bitcoinprijs waarschijnlijk omhoog duwt, 'neerwaarts' als het hem omlaag duwt, "
              "'neutraal' als het niet duidelijk is of niet over de Bitcoinmarkt gaat; en 'breaking': true alleen als de kop "
              "een nieuw, concreet feit meldt dat in de afgelopen drie dagen is gebeurd en de Bitcoinprijs nu kan bewegen, zoals "
              "ETF-instroom of -uitstroom, een besluit van toezichthouder, overheid of centrale bank, een grote aankoop of "
              "verkoop, een hack of faillissement, of een storing. "
              "Bij twijfel: false. Verwachtingen, koersdoelen, koersvoorspellingen, opinies, samenvattingen en koppen met "
              "'kan', 'zou' of 'mogelijk' zijn false. "
              "Zet 'breaking' op false voor analyses, jaaroverzichten, vooruitzichten, achtergrondverhalen, meningen, "
              "uitleg, blogs, reclame voor losse munten en speculatie over wat later kan gebeuren. "
              "Antwoord uitsluitend als JSON-array met objecten {\"nl\":..., \"r\":..., \"breaking\": true of false}, "
              "in dezelfde volgorde en met hetzelfde aantal items.\n" + json.dumps(todo, ensure_ascii=False))
    try:
        out = gemini(prompt)
        if isinstance(out, list) and len(out) == len(todo):
            for en, obj in zip(todo, out):
                if isinstance(obj, dict) and obj.get("r") in ("opwaarts", "neerwaarts", "neutraal"):
                    cache[en] = {"nl": str(obj.get("nl", en)), "r": obj["r"], "breaking": obj.get("breaking") is True, "v": 2}
        else:
            print("classificatie: onverwacht formaat")
    except Exception as e:
        print("CLASSIFICATIE MISLUKT:", repr(e))

def selecteer(archive):
    """Strenge tweede selectie: alleen berichten die de markt echt kunnen bewegen, elke gebeurtenis één keer."""
    todo = [a for a in archive if "keus" not in a]
    if not todo or not GEMINI_KEY:
        return
    for begin in range(0, len(todo), 60):
        deel = todo[begin:begin + 60]
        al_gekozen = [a["tekst"] for a in archive if a.get("keus")][-80:]
        prompt = ("Je bent eindredacteur voor een handelaar. Kies uit de nieuwe berichten die de %s "
                  "kunnen bewegen of die een handelaar echt moet weten, zoals: %s. "
                  "Weiger alleen wat weinig toevoegt: kleine of lokale gebeurtenissen zonder gevolgen voor de markt, "
                  "routinecijfers, losse meningen, duiding achteraf van eerder nieuws, andere markten "
                  "(aandelen, losse fondsen, andere munten) en herhalingen. "
                  "Herhaling: dezelfde gebeurtenis die al in 'al_gekozen' staat of eerder in de nieuwe lijst is gekozen, "
                  "zonder wezenlijk nieuw feit. Een nieuwe ontwikkeling in een lopend verhaal mag wel. "
                  "Bij twijfel over het belang: true. Er is geen vast aantal. "
                  "Antwoord uitsluitend als JSON-array met true of false, even lang en in dezelfde volgorde als 'nieuw'.\n"
                  % ('Bitcoinprijs', 'een besluit van een toezichthouder, overheid of centrale bank in een groot land, grote ETF-in- of uitstroom, zeer grote aankopen of verkopen (bedrijven, overheden, grote beheerders), een grote hack of faillissement, een storing in het netwerk, een grote koersbeweging met een concrete oorzaak')) + json.dumps({"al_gekozen": al_gekozen, "nieuw": [a["tekst"] for a in deel]}, ensure_ascii=False)
        try:
            out = gemini(prompt)
            if isinstance(out, list) and len(out) == len(deel):
                for a, keus in zip(deel, out):
                    a["keus"] = keus is True
            else:
                print("selectie: onverwacht formaat")
        except Exception as e:
            print("SELECTIE MISLUKT:", repr(e))

STOP_WOORDEN = set("""oil price prices crude brent barrel barrels market markets says said could would after over amid from with that this their about into more than rise rises fall falls rose drop drops gain gains
bitcoin btc crypto cryptocurrency cryptocurrencie cryptovaluta koers bitcoinprijs
olie olieprijs prijs prijzen ruwe vaten markt zegt meldt stijgt daalt stijgen daling stijging over voor door naar meer tegen uit zijn wordt worden heeft hebben ook nieuwe nieuw komt""".split())

def kern(tekst):
    """De inhoudswoorden van een kop (zonder algemene woorden en zonder meervoud-s)."""
    woorden = {w[:-1] if w.endswith("s") and len(w) > 4 else w for w in re.findall(r"[a-z]{3,}", (tekst or "").lower())}
    return woorden - STOP_WOORDEN

def zelfde_gebeurtenis(a, b):
    """Twee koppen gaan over dezelfde gebeurtenis als ze minstens 3 inhoudswoorden delen en de helft van de kleinste kop."""
    ka, kb = kern(a), kern(b)
    gedeeld = ka & kb
    return len(gedeeld) >= 3 and len(gedeeld) >= 0.5 * min(len(ka), len(kb))

def dedupe(headlines):
    """Verwijder koppen die over dezelfde gebeurtenis of bijna dezelfde tekst gaan als een eerdere kop."""
    import difflib
    keep = []
    for h in headlines:
        t = re.sub(r"[^a-z0-9 ]", "", h["title"].lower())
        dup = False
        for k in keep:
            kt = re.sub(r"[^a-z0-9 ]", "", k["title"].lower())
            if difflib.SequenceMatcher(None, t, kt).ratio() > 0.6 or zelfde_gebeurtenis(h["title"], k["title"]):
                dup = True
                break
        if not dup:
            keep.append(h)
    return keep

def interpret(candles_usd, prev):
    if not GEMINI_KEY or not candles_usd:
        return prev
    last_d = candles_usd[-1]["d"]
    if prev and prev.get("for") == last_d and prev.get("v") == 2:
        return prev
    rows = candles_usd[-40:]
    table = "\n".join(f'{r["d"]} O{r["o"]} H{r["h"]} L{r["l"]} C{r["c"]}' for r in rows)
    prompt = ("Je bent Bitcoin-analist. Hieronder staan dagcandles van BTC-USD (datum, open, hoog, laag, slot). "
              "Geef een korte interpretatie in het Nederlands, alleen op basis van deze data. "
              "Antwoord uitsluitend als JSON met precies deze sleutels: "
              "kort_trend, kort_scenario, lang_trend, lang_scenario. "
              "kort = laatste 14 candles, lang = alle candles. "
              "Trend: een of twee zinnen. Scenario: een of twee zinnen met een concreet prijsniveau en wat het betekent. "
              "Schrijf prijzen als hele dollars met een punt voor de duizendtallen, bijvoorbeeld $87.234. "
              "Noem geen datums en geen jaartallen. "
              "Noem geen advies. Verzin geen cijfers die niet in de data staan.\n\n" + table)
    try:
        out = gemini(prompt)
        out["for"] = last_d
        out["v"] = 2
        return out
    except Exception as e:
        print("interpretatie mislukt:", repr(e))
        return prev

def netwerk(prev):
    """Schattingen voor de agenda: volgende moeilijkheidsaanpassing en halving (mempool.space)."""
    uit = dict(prev or {})
    def haal(pad):
        req = urllib.request.Request("https://mempool.space/api/" + pad, headers={"User-Agent": "koershuis/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    try:
        d = haal("v1/difficulty-adjustment")
        uit["aanpassing"] = datetime.datetime.fromtimestamp(d["estimatedRetargetDate"] / 1000, TZ).isoformat(timespec="minutes")
        uit["wijziging"] = round(float(d["difficultyChange"]), 1)
    except Exception as e:
        print("moeilijkheid niet opgehaald:", repr(e))
    try:
        hoogte = int(haal("blocks/tip/height"))
        doel = (hoogte // 210000 + 1) * 210000
        uit["halving"] = (NOW + datetime.timedelta(minutes=10 * (doel - hoogte))).isoformat(timespec="minutes")
    except Exception as e:
        print("blokhoogte niet opgehaald:", repr(e))
    return uit

def load_old():
    try:
        with open("bitcoin.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"hist": [], "items": [], "tr": {}}

old = load_old()
usd = candles("BTC-USD")
eur = candles("BTC-EUR")
if not usd or not eur:
    print("Geen koersen ontvangen; de vorige gegevens blijven staan.")
    raise SystemExit(0)
headlines = news()
now_iso = NOW.isoformat(timespec="minutes")
last_usd = usd[-1]["c"]
last_eur = eur[-1]["c"]
usd_slot = usd[-2]["c"] if len(usd) > 1 else last_usd
eur_slot = eur[-2]["c"] if len(eur) > 1 else last_eur


headlines = dedupe(headlines)
tr2 = classify_missing([h["title"] for h in headlines], old.get("tr2", {}))
items = []
for h in headlines:
    info = tr2.get(h["title"])
    if not info or info["r"] == "neutraal" or not info.get("breaking") or RUIS.search(info["nl"]):
        continue
    b = info["r"] == "opwaarts"
    try:
        ts = email.utils.parsedate_to_datetime(h["pub"]).astimezone(TZ).isoformat(timespec="minutes")
    except Exception:
        ts = now_iso
    items.append({"t": ts, "ronde": now_iso, "tekst": schoon(info["nl"]), "bron": h["bron"], "url": h["link"], "bull": b, "breaking": True})
archive = old.get("archief", [])
known = set(a.get("url") for a in archive)
import difflib
def kaal(t):
    return re.sub(r"[^a-z0-9 ]", "", (t or "").lower())
archive = [a for a in archive if a.get("breaking") and geschikt(a.get("tekst", ""), a.get("bron")) and not RUIS.search(a.get("tekst", ""))]
for it in items:
    if it["url"] in known or not geschikt(it["tekst"], it["bron"]):
        continue
    if any(difflib.SequenceMatcher(None, kaal(it["tekst"]), kaal(a.get("tekst"))).ratio() > 0.7 or zelfde_gebeurtenis(it["tekst"], a.get("tekst")) for a in archive):
        continue
    archive.append(it)
    known.add(it["url"])
cutoff = NOW - datetime.timedelta(days=7)
def recent(a):
    try:
        return datetime.datetime.fromisoformat(a["t"]) >= cutoff
    except Exception:
        return False
archive = sorted([a for a in archive if recent(a)], key=lambda a: a["t"])
# Dubbelen die al in het archief stonden: de eerste melding van een gebeurtenis blijft staan.
uniek = []
for a in archive:
    if not any(zelfde_gebeurtenis(a.get("tekst"), b.get("tekst")) for b in uniek):
        uniek.append(a)
archive = uniek
selecteer(archive)
# getoond en meegeteld: de strenge selectie (het archief blijft volledig, zodat niets dubbel terugkomt)
gekozen = [a for a in archive if a.get("keus", True)]
print("selectie:", len(gekozen), "van", len(archive))
GROTE_BRONNEN = ["coindesk", "the block", "cointelegraph", "decrypt", "forbes", "reuters", "bloomberg", "cnbc", "wall street journal", "financial times", "associated press", "ap news", "marketwatch", "yahoo", "investing.com", "barron", "cnn", "bbc"]
def bronweging(a):
    b = (a.get("bron") or "").lower()
    return 1.0 if any(g in b for g in GROTE_BRONNEN) else 0.6
def tijdweging(a):
    try:
        age = (NOW - datetime.datetime.fromisoformat(a["t"])).total_seconds() / 86400
    except Exception:
        age = 7
    return 0.5 ** (max(0, age) / 2)
if gekozen:
    tot = plus = 0.0
    for a in gekozen:
        w = bronweging(a) * tijdweging(a)
        tot += w
        plus += w if a["bull"] else -w
    sc = round(50 + 50 * plus / tot) if tot else old.get("last", {}).get("score", 50)
else:
    sc = old.get("last", {}).get("score", 50)
items = gekozen

hist = old.get("hist", [])
hist.append({"t": now_iso, "score": sc, "usd": last_usd, "eur": last_eur})
hist = hist[-200:]

# Dagstempel: per Nederlandse kalenderdag de laatste meting (dus om 00:00 begint een nieuwe dag).
dagen = dict(old.get("dagen", {}))
for h in hist:
    try:
        dag = datetime.datetime.fromisoformat(h["t"]).astimezone(TZ).date().isoformat()
    except Exception:
        continue
    dagen[dag] = {"score": h["score"], "usd": h["usd"], "eur": h["eur"]}
# Dagen van voor de start: de prijs komt uit de dagcandles; een score van toen bestaat niet.
slot_eur = {c["d"]: c["c"] for c in eur}
for c in usd[-15:-1]:
    if c["d"] not in dagen and c["d"] in slot_eur:
        dagen[c["d"]] = {"score": None, "usd": c["c"], "eur": slot_eur[c["d"]]}
dagen = dict(sorted(dagen.items())[-14:])  # ruim bewaren: de pagina vergelijkt met de vorige handelsdag


data = {
    "updated": now_iso,
    "hist": hist,
    "candles": usd,
    "last": {"score": sc, "usd": last_usd, "eur": last_eur,
             "usdSlot": usd_slot, "eurSlot": eur_slot},
    "items": items,
    "archief": archive,
    "interp": interpret(usd, old.get("interp")),
    "net": netwerk(old.get("net")),
    # alleen de koppen van deze run bewaren, anders blijft het bestand groeien
    "tr2": {h["title"]: tr2[h["title"]] for h in headlines if h["title"] in tr2},
    "dagen": dagen,
}
with open("bitcoin.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
with open("bitcoin.js", "w", encoding="utf-8") as f:
    f.write("window.DATA = " + json.dumps(data, ensure_ascii=False) + ";")
print("ok", sc, last_usd, last_eur, "items:", len(items))
