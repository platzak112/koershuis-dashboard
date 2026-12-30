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

def candles(ticker, volumes=None):
    df = yf.download(ticker, period="4mo", interval="1d", progress=False, auto_adjust=False)
    df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    df = df.dropna(subset=["Open", "High", "Low", "Close"])
    if volumes is not None:
        volumes.extend(float(v) for v in df["Volume"].fillna(0))
    out = []
    for idx, row in df.iterrows():
        out.append({"d": idx.strftime("%Y-%m-%d"),
                    "o": round(float(row["Open"]), 2), "h": round(float(row["High"]), 2),
                    "l": round(float(row["Low"]), 2), "c": round(float(row["Close"]), 2)})
    herstel(out)
    return out

def contract_candles(wortel, terugval, nu=None):
    """Candles van één maandcontract: van de komende contracten dat met de meeste handel.
    De doorlopende reeks van Yahoo (BZ=F, CL=F) plakt contracten aan elkaar, wat bij de wissel een gat geeft."""
    nu = nu or NOW
    kandidaten = []
    for k in range(1, 7):
        jaar, maand = divmod(nu.year * 12 + nu.month - 1 + k, 12)
        ticker = "%s%s%02d.NYM" % (wortel, "FGHJKMNQUVXZ"[maand], jaar % 100)
        vol = []
        try:
            rows = candles(ticker, vol)
        except Exception as e:
            print("contract mislukt", ticker, repr(e))
            continue
        if len(rows) >= 40:
            kandidaten.append((rows[-1]["d"], sum(vol[-5:]), ticker, rows))
    if kandidaten:
        laatste = max(x[0] for x in kandidaten)
        beste = max((x for x in kandidaten if x[0] == laatste), key=lambda x: x[1])
        print("contract", beste[2])
        return beste[3]
    print("Geen contract gevonden, terugval op", terugval)
    return candles(terugval)

from urllib.parse import quote_plus
DAGEN_TERUG = 3  # dagen terug voor nieuws; de lijst op de pagina toont dezelfde periode
def gnews(zoek):
    return "https://news.google.com/rss/search?q=" + quote_plus(zoek + " when:%dd" % DAGEN_TERUG) + "&hl=en-US&gl=US&ceid=US:en"
# Gecombineerd: brede olie-zoekopdrachten plus wire-bronnen (Reuters, AP, CNBC, Bloomberg, FT via Google News).
FEEDS = [("Google News", gnews(z), "") for z in [
    "crude oil", "oil prices", "Brent crude", "WTI crude", "OPEC", "Strait of Hormuz oil",
    "site:reuters.com oil", "site:apnews.com oil", "site:cnbc.com oil", "site:bloomberg.com oil", "site:ft.com oil",
]] + [
    ("Bing News", "https://www.bing.com/news/search?q=crude+oil+price&format=rss", ""),
    ("OilPrice", "https://oilprice.com/rss/main", "OilPrice.com"),
]
# Alleen koppen die over olie of de olieketen gaan; de rest (bijv. beursnieuws) valt af.
OLIE = re.compile(r"oil|crude|brent|wti|opec|barrel|petroleum|refiner|tanker|hormuz|pipeline|\blng\b|gasoline|diesel", re.I)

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
            gevonden = [h for h in lees_feed(url, vaste_bron) if moment(h) >= grens and geschikt(h["title"], h["bron"]) and OLIE.search(h["title"])]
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
RUIS = re.compile(r"jaaroverzicht|vooruitblik|vooruitzicht|outlook|kijkje|achtergrond|analyse|uitleg|explainer|weekoverzicht|jaarverslag", re.I)

def classify_missing(titles, cache):
    """Vertaal en bepaal de richting van koppen die nog niet in de cache staan, in één verzoek."""
    todo = [t for t in titles if t and (t not in cache or "breaking" not in cache[t])]
    if not GEMINI_KEY:
        return cache
    # alle nieuwe koppen, in porties zodat het antwoord compleet blijft
    for begin in range(0, len(todo), 40):
        classificeer(todo[begin:begin + 40], cache)
    return cache

def classificeer(todo, cache):
    prompt = ("Hieronder staan Engelse nieuwskoppen over olie (WTI/Brent). Geef per kop: "
              "de Nederlandse vertaling in 'nl'; de verwachte richting van de olieprijs in 'r': "
              "'opwaarts' als het nieuws de olieprijs waarschijnlijk omhoog duwt, 'neerwaarts' als het hem omlaag duwt, "
              "'neutraal' als het niet duidelijk is; en 'breaking': true alleen als de kop een nieuw, concreet feit meldt "
              "dat in de afgelopen drie dagen is gebeurd en de olieprijs nu kan bewegen, zoals een aanval, sanctie, "
              "besluit van OPEC+, verrassend voorraadcijfer of een verstoring van productie of transport. "
              "Bij twijfel: false. Verwachtingen, opinies, samenvattingen en koppen met 'kan', 'zou' of 'mogelijk' zijn false. "
              "Zet 'breaking' op false voor analyses, jaaroverzichten, vooruitzichten, achtergrondverhalen, meningen, "
              "uitleg, blogs en speculatie over wat later kan gebeuren. "
              "Antwoord uitsluitend als JSON-array met objecten {\"nl\":..., \"r\":..., \"breaking\": true of false}, "
              "in dezelfde volgorde en met hetzelfde aantal items.\n" + json.dumps(todo, ensure_ascii=False))
    try:
        out = gemini(prompt)
        if isinstance(out, list) and len(out) == len(todo):
            for en, obj in zip(todo, out):
                if isinstance(obj, dict) and obj.get("r") in ("opwaarts", "neerwaarts", "neutraal"):
                    cache[en] = {"nl": str(obj.get("nl", en)), "r": obj["r"], "breaking": obj.get("breaking") is True}
        else:
            print("classificatie: onverwacht formaat")
    except Exception as e:
        print("CLASSIFICATIE MISLUKT:", repr(e))

# Koersberichten ("Brent daalt 3,5%") zijn geen nieuws: de koers staat al bovenaan de pagina.
KOERSBERICHT = re.compile(
    r"(\b(brent|wti)\b|\bol[io]eprij(s|zen)\b|\bprij(s|zen) (van )?(de )?ruwe[- ]olie|^(ruwe[- ])?olie\b(?!-| export| productie| en ))"
    r".{0,60}?(\b(daal[td]|dalen|stijgt|stijgen|zakt|zakken|klimt|klimmen|springt|keldert|kelderen|wint|verliest|"
    r"levert winst|trekt zich terug|op weg naar|raakt|hoger|lager|slot|sluit)\b|\d+([.,]\d+)?\s?%)", re.I)

# Beurzen, fondsen, koersprognoses en opinie: nooit breaking nieuws.
GEEN_NIEUWS = re.compile(
    r"\b(sensex|nifty|uso|etf|etv|futures|vat\b.{0,3}rs|analyse|opinie|terugblik|koersdoel)\b|\brs ?\d|"
    r"olieprijs(prognose|verwachting|voorspelling)|prij(s|zen) (van )?(de )?ruwe[- ]olie|prijzen ruwe olie", re.I)

def selecteer(archive):
    """Tweede selectie (veld "keus"): feitelijk nieuws dat voor de olieprijs telt. Niet samenvoegen tot verhalen:
    alleen een herhaling van precies hetzelfde feit valt weg. Op dezelfde dag blijft de nieuwste melding staan,
    op een latere dag is een herhaling oud nieuws."""
    def bruikbaar(a):
        return not KOERSBERICHT.search(a.get("tekst", "")) and not GEEN_NIEUWS.search(a.get("tekst", ""))
    todo = [a for a in archive if "keus6" not in a and bruikbaar(a)]
    if not todo or not GEMINI_KEY:
        return
    for begin in range(0, len(todo), 40):
        deel = todo[begin:begin + 40]
        bekend = {"g%d" % n: a for n, a in enumerate([a for a in archive if a.get("keus6")][-80:])}
        nieuw = {"n%d" % n: a for n, a in enumerate(deel)}
        def invoer(groep):
            return [{"id": k, "tijd": a.get("t", "")[:16], "tekst": a["tekst"]} for k, a in groep.items()]
        prompt = ("Je bent eindredacteur voor een oliehandelaar. Het is nu %s (Nederlandse tijd). "
                  "Beoordeel elk bericht in 'nieuw'.\n"
                  "1. 'nieuws' is true voor feitelijk nieuws dat voor de olieprijs van belang is: aanvallen en incidenten, "
                  "verstoringen en hervattingen van productie, raffinage of transport, cijfers over voorraden, aanbod, "
                  "export en vraag, besluiten en aankondigingen van OPEC+, olielanden en grote overheden, sancties, en "
                  "militaire of diplomatieke wendingen rond grote olielanden of de Straat van Hormuz. Bij twijfel: true. "
                  "'nieuws' is false voor koersberichten en beursoverzichten, analyses, duiding, vooruitblikken, "
                  "prognoses, terugblikken en oud nieuws, fondsen en aandelen, en berichten die niet over olie gaan.\n"
                  "2. 'herhaling_van' is het id van een bericht in 'al_gekozen', of een eerder bericht in 'nieuw', dat "
                  "precies hetzelfde feit meldt in andere woorden; anders null. Voeg geen verhalen samen: een nieuwe "
                  "aanval, een nieuw getroffen schip, een nieuw cijfer, een nieuwe reactie of een nieuw besluit is geen "
                  "herhaling, ook niet als het over dezelfde plek of hetzelfde conflict gaat. Bij twijfel: null.\n"
                  "Antwoord uitsluitend als JSON-array met voor elk bericht in 'nieuw' een object "
                  '{"id": ..., "nieuws": true of false, "herhaling_van": id of null}.\n'
                  % NOW.strftime("%Y-%m-%d %H:%M")) + json.dumps({"al_gekozen": invoer(bekend), "nieuw": invoer(nieuw)}, ensure_ascii=False)
        try:
            out = gemini(prompt)
            oordeel = {o["id"]: o for o in out if isinstance(o, dict) and o.get("id") in nieuw}
            if len(oordeel) < len(nieuw):
                print("selectie: onvolledig antwoord", len(oordeel), "van", len(nieuw))
            alles = dict(bekend, **nieuw)
            for k, a in nieuw.items():
                o = oordeel.get(k)
                if not o:
                    continue
                a["keus6"] = o.get("nieuws") is True
                eerder = alles.get(o.get("herhaling_van"))
                if a["keus6"] and eerder is not None and eerder is not a and eerder.get("keus6"):
                    if eerder.get("t", "")[:10] != a.get("t", "")[:10]:
                        a["keus6"] = False
                    elif eerder.get("t", "") <= a.get("t", ""):
                        eerder["keus6"] = False
                    else:
                        a["keus6"] = False
        except Exception as e:
            print("SELECTIE MISLUKT:", repr(e))

STOP_WOORDEN = set("""oil price prices crude brent barrel barrels market markets says said could would after over amid from with that this their about into more than rise rises fall falls rose drop drops gain gains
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

def uren_uit_elkaar(a, b):
    def tijd(v):
        try:
            return datetime.datetime.fromisoformat(v)
        except Exception:
            try:
                return email.utils.parsedate_to_datetime(v)
            except Exception:
                return None
    x, y = tijd(a), tijd(b)
    try:
        return abs((x - y).total_seconds()) / 3600
    except Exception:
        return 0

def dedupe(headlines):
    """Verwijder koppen die over dezelfde gebeurtenis of bijna dezelfde tekst gaan als een eerdere kop."""
    import difflib
    keep = []
    for h in headlines:
        t = re.sub(r"[^a-z0-9 ]", "", h["title"].lower())
        dup = False
        for k in keep:
            kt = re.sub(r"[^a-z0-9 ]", "", k["title"].lower())
            r = difflib.SequenceMatcher(None, t, kt).ratio()
            if r > 0.85 or (uren_uit_elkaar(h.get("pub"), k.get("pub")) <= 6 and (r > 0.6 or zelfde_gebeurtenis(h["title"], k["title"]))):
                dup = True
                break
        if not dup:
            keep.append(h)
    return keep

def interpret(brent_candles, prev):
    if not GEMINI_KEY or not brent_candles:
        return prev
    last_d = brent_candles[-1]["d"]
    if prev and prev.get("for") == last_d and prev.get("sym") == "BZ=F" and prev.get("v") == 2:
        return prev
    rows = brent_candles[-40:]
    table = "\n".join(f'{r["d"]} O{r["o"]} H{r["h"]} L{r["l"]} C{r["c"]}' for r in rows)
    prompt = ("Je bent olie-analist. Hieronder staan dagcandles van Brent (datum, open, hoog, laag, slot). "
              "Geef een korte interpretatie in het Nederlands, alleen op basis van deze data. "
              "Antwoord uitsluitend als JSON met precies deze sleutels: "
              "kort_trend, kort_scenario, lang_trend, lang_scenario. "
              "kort = laatste 14 candles, lang = alle candles. "
              "Trend: een of twee zinnen. Scenario: een of twee zinnen met een concreet prijsniveau en wat het betekent. "
              "Noem geen datums en geen jaartallen. "
              "Noem geen advies. Verzin geen cijfers die niet in de data staan.\n\n" + table)
    try:
        out = gemini(prompt)
        out["for"] = last_d
        out["sym"] = "BZ=F"
        out["v"] = 2
        return out
    except Exception as e:
        print("interpretatie mislukt:", repr(e))
        return prev if prev and prev.get("sym") == "BZ=F" else None

def load_old():
    try:
        with open("data.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"hist": [], "items": [], "tr": {}}

old = load_old()
wti = contract_candles("CL", "CL=F")
brent = contract_candles("BZ", "BZ=F")

def correctie(reeks, doorlopend):
    """Verschil tussen het gekozen contract en de doorlopende reeks die de Vernieuwen-knop (Worker) toont."""
    try:
        ref = candles(doorlopend)
        if reeks and ref and ref[-1]["d"] == reeks[-1]["d"]:
            return round(reeks[-1]["c"] - ref[-1]["c"], 2)
    except Exception as e:
        print("correctie mislukt", doorlopend, repr(e))
    return 0
if not wti or not brent:
    print("Geen koersen ontvangen; de vorige gegevens blijven staan.")
    raise SystemExit(0)
headlines = news()
now_iso = NOW.isoformat(timespec="minutes")
last_wti = wti[-1]["c"] if wti else None
last_brent = brent[-1]["c"] if brent else None
wti_slot = wti[-2]["c"] if len(wti) > 1 else last_wti
brent_slot = brent[-2]["c"] if len(brent) > 1 else last_brent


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
def dubbel(a, b):
    """Dezelfde melding: vrijwel dezelfde tekst, of dezelfde gebeurtenis binnen 6 uur. Later nieuws blijft staan."""
    r = difflib.SequenceMatcher(None, kaal(a.get("tekst")), kaal(b.get("tekst"))).ratio()
    return r > 0.85 or (uren_uit_elkaar(a.get("t"), b.get("t")) <= 6 and (r > 0.7 or zelfde_gebeurtenis(a.get("tekst"), b.get("tekst"))))
archive = old.get("archief", [])
known = set(a.get("url") for a in archive)
import difflib
def kaal(t):
    return re.sub(r"[^a-z0-9 ]", "", (t or "").lower())
archive = [a for a in archive if a.get("breaking") and geschikt(a.get("tekst", ""), a.get("bron")) and not RUIS.search(a.get("tekst", ""))]
for it in items:
    if it["url"] in known or not geschikt(it["tekst"], it["bron"]):
        continue
    if any(dubbel(it, a) for a in archive):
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
    if not any(dubbel(a, b) for b in uniek):
        uniek.append(a)
archive = uniek
selecteer(archive)
# getoond en meegeteld: de strenge selectie (het archief blijft volledig, zodat niets dubbel terugkomt)
gekozen = [a for a in archive if a.get("keus6", a.get("keus4", True))
           and not KOERSBERICHT.search(a.get("tekst", "")) and not GEEN_NIEUWS.search(a.get("tekst", ""))]
print("selectie:", len(gekozen), "van", len(archive))
GROTE_BRONNEN = ["reuters", "bloomberg", "cnbc", "wall street journal", "financial times", "associated press", "ap news", "marketwatch", "yahoo", "investing.com", "oilprice", "barron", "cnn", "bbc"]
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
hist.append({"t": now_iso, "score": sc, "brent": last_brent, "wti": last_wti})
hist = hist[-200:]

# Dagstempel: per Nederlandse kalenderdag de laatste meting (dus om 00:00 begint een nieuwe dag).
dagen = dict(old.get("dagen", {}))
for h in hist:
    try:
        dag = datetime.datetime.fromisoformat(h["t"]).astimezone(TZ).date().isoformat()
    except Exception:
        continue
    dagen[dag] = {"score": h["score"], "brent": h["brent"], "wti": h["wti"]}
dagen = dict(sorted(dagen.items())[-14:])  # ruim bewaren: de pagina vergelijkt met de vorige handelsdag


data = {
    "updated": now_iso,
    "hist": hist,
    "candles": brent,
    "correctie": {"brent": correctie(brent, "BZ=F"), "wti": correctie(wti, "CL=F")},
    "last": {"score": sc, "brent": last_brent, "wti": last_wti,
             "brentSlot": brent_slot, "wtiSlot": wti_slot},
    "items": items,
    "archief": archive,
    "interp": interpret(brent, old.get("interp")),
    "tr2": tr2,
    "dagen": dagen,
}
with open("data.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
with open("data.js", "w", encoding="utf-8") as f:
    f.write("window.DATA = " + json.dumps(data, ensure_ascii=False) + ";")
print("ok", sc, last_wti, last_brent, "items:", len(items))
