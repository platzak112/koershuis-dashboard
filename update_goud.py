"""Goud-dashboard: zelfde werking als update.py (olie), schrijft goud.json en goud.js.
Prijzen per troy ounce: candles van een COMEX-maandcontract, euro via EURUSD, live koers van Coinbase."""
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
        ticker = "%s%s%02d.CMX" % (wortel, "FGHJKMNQUVXZ"[maand], jaar % 100)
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
# Gecombineerd: brede goud-zoekopdrachten plus wire-bronnen (Reuters, AP, CNBC, Bloomberg, FT via Google News).
FEEDS = [("Google News", gnews(z), "") for z in [
    "gold price", "spot gold", "gold bullion", "central bank gold", "gold ETF", "gold demand",
    "site:reuters.com gold", "site:apnews.com gold", "site:cnbc.com gold", "site:bloomberg.com gold", "site:ft.com gold",
]] + [
    ("Bing News", "https://www.bing.com/news/search?q=gold+price&format=rss", ""),
]
# Alleen koppen die over goud of de goudmarkt gaan (dus niet "Goldman" of "golden").
GOUD = re.compile(r"\bgold\b(?![- ](medal|coast|glove|globe|cup))|\bbullion\b|\bxau\b|precious metal|\bcomex\b", re.I)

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
            gevonden = [h for h in lees_feed(url, vaste_bron) if moment(h) >= grens and geschikt(h["title"], h["bron"]) and GOUD.search(h["title"])]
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
    prompt = ("Hieronder staan Engelse nieuwskoppen over goud. Geef per kop: "
              "de Nederlandse vertaling in 'nl'; de verwachte richting van de goudprijs in 'r': "
              "'opwaarts' als het nieuws de goudprijs waarschijnlijk omhoog duwt, 'neerwaarts' als het hem omlaag duwt, "
              "'neutraal' als het niet duidelijk is of niet over de goudmarkt gaat; en 'breaking': true alleen als de kop "
              "een nieuw, concreet feit meldt dat in de afgelopen drie dagen is gebeurd en de goudprijs nu kan bewegen, zoals "
              "een rentebesluit of uitspraak van een centrale bank, verrassende inflatie- of banencijfers, goudaankopen of "
              "-verkopen door centrale banken, grote ETF-instroom of -uitstroom, geopolitieke escalatie, sancties of "
              "handelsheffingen, of een grote verstoring bij mijnen of raffinaderijen. "
              "Bij twijfel: false. Verwachtingen, koersdoelen, opinies, samenvattingen en koppen met 'kan', 'zou' of 'mogelijk' zijn false. "
              "Zet 'breaking' op false voor analyses, jaaroverzichten, vooruitzichten, achtergrondverhalen, meningen, "
              "uitleg, blogs, reclame voor munten of sieraden en speculatie over wat later kan gebeuren. "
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

# Koersberichten ("Goud daalt 1,5%") zijn geen nieuws: de koers staat al bovenaan de pagina.
KOERSBERICHT = re.compile(
    r"(\bgoudprij(s|zen)\b|\bgoudkoers\b|\bspotgoud\b|\bprij(s|zen) van (het )?goud\b|"
    r"^(het )?goud\b(?!-| ?(reserve|voorraad|voorraden|mijn|import|export|vraag|aankoop|aankopen|productie)))"
    r".{0,60}?(\b(daal[td]|dalen|stijgt|stijgen|zakt|zakken|klimt|klimmen|springt|keldert|kelderen|wint|verliest|"
    r"levert winst|trekt zich terug|op weg naar|raakt|hoger|lager|omhoog|omlaag|slot|sluit)\b|\d+([.,]\d+)?\s?%)", re.I)

# Beurzen, koersprognoses en opinie: nooit breaking nieuws.
GEEN_NIEUWS = re.compile(
    r"\b(sensex|nifty|futures|analyse|opinie|terugblik|koersdoel)\b|\brs ?\d|"
    r"goudprij(s|zen) vandaag|goudprijs(prognose|verwachting|voorspelling)|goudtarie(f|ven) (van )?vandaag", re.I)

def selecteer(archive):
    """Tweede selectie (veld "keus"): feitelijk nieuws dat voor de goudprijs telt. Niet samenvoegen tot verhalen:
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
        prompt = ("Je bent eindredacteur voor een goudhandelaar. Het is nu %s (Nederlandse tijd). "
                  "Beoordeel elk bericht in 'nieuw'.\n"
                  "1. 'nieuws' is true voor feitelijk nieuws dat voor de goudprijs van belang is: besluiten en uitspraken "
                  "van centrale banken, cijfers over inflatie, banen en groei in grote economieën, goudaankopen en "
                  "-reserves van centrale banken, grote ETF-stromen, vraag en aanbod van goud, sancties, handelsheffingen, "
                  "en militaire of diplomatieke wendingen die beleggers naar veilige havens drijven. Bij twijfel: true. "
                  "'nieuws' is false voor koersberichten en beursoverzichten, analyses, duiding, vooruitblikken, "
                  "prognoses, terugblikken en oud nieuws, losse aandelen van mijnbedrijven, en berichten die niet van belang zijn voor goud.\n"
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
gold goud goudprijs bullion ounce ounces spot troy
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

def interpret(goud_candles, prev):
    if not GEMINI_KEY or not goud_candles:
        return prev
    last_d = goud_candles[-1]["d"]
    if prev and prev.get("for") == last_d and prev.get("v") == 2:
        return prev
    rows = goud_candles[-40:]
    table = "\n".join(f'{r["d"]} O{r["o"]} H{r["h"]} L{r["l"]} C{r["c"]}' for r in rows)
    prompt = ("Je bent goudanalist. Hieronder staan dagcandles van goud in dollar per troy ounce (datum, open, hoog, laag, slot). "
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
        out["v"] = 2
        return out
    except Exception as e:
        print("interpretatie mislukt:", repr(e))
        return prev

def load_old():
    try:
        with open("goud.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"hist": [], "items": [], "tr": {}}

def wisselkoers():
    """Slotkoers EURUSD per dag, met vier decimalen (candles() rondt op twee af)."""
    df = yf.download("EURUSD=X", period="4mo", interval="1d", progress=False, auto_adjust=False)
    df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    return {idx.strftime("%Y-%m-%d"): float(v) for idx, v in df["Close"].dropna().items()}

def in_euro(rij, fx):
    """Slot in euro, met de wisselkoers van die dag (of de laatste daarvoor)."""
    eerder = [d for d in fx if d <= rij["d"]]
    return round(rij["c"] / fx[max(eerder) if eerder else min(fx)], 2)

def spot(paar):
    """Live goudkoers zoals de pagina die ophaalt (Coinbase)."""
    req = urllib.request.Request("https://api.coinbase.com/v2/prices/%s/spot" % paar, headers={"User-Agent": "koershuis/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return float(json.loads(r.read())["data"]["amount"])

def correctie(slot_usd, slot_eur, prev):
    """Verschil tussen het contract van de grafiek en de spotprijs die live getoond wordt. Yahoo loopt
    wat achter, daarom de middelste van de laatste twaalf metingen."""
    reeks = list((prev or {}).get("metingen", []))
    try:
        u, e = spot("XAU-USD"), spot("XAU-EUR")
        print("spot", u, e)
        # een verschil van meer dan 5% is geen contractverschil maar een verkeerde koers
        if abs(slot_usd / u - 1) < 0.05 and abs(slot_eur / e - 1) < 0.05:
            reeks = (reeks + [[round(slot_usd - u, 2), round(slot_eur - e, 2)]])[-12:]
    except Exception as ex:
        print("spotkoers mislukt", repr(ex))
    if not reeks:
        return None
    midden = lambda i: sorted(m[i] for m in reeks)[len(reeks) // 2]
    return {"usd": midden(0), "eur": midden(1), "metingen": reeks}

old = load_old()
goud = contract_candles("GC", "GC=F")
fx = wisselkoers()
if not goud or not fx:
    print("Geen koersen ontvangen; de vorige gegevens blijven staan.")
    raise SystemExit(0)
headlines = news()
now_iso = NOW.isoformat(timespec="minutes")
last_usd = goud[-1]["c"]
last_eur = in_euro(goud[-1], fx)
usd_slot = goud[-2]["c"] if len(goud) > 1 else last_usd
eur_slot = in_euro(goud[-2], fx) if len(goud) > 1 else last_eur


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
GROTE_BRONNEN = ["kitco", "reuters", "bloomberg", "cnbc", "wall street journal", "financial times", "associated press", "ap news", "marketwatch", "yahoo", "investing.com", "oilprice", "barron", "cnn", "bbc"]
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
for c in goud[-15:-1]:
    if c["d"] not in dagen:
        dagen[c["d"]] = {"score": None, "usd": c["c"], "eur": in_euro(c, fx)}
dagen = dict(sorted(dagen.items())[-14:])  # ruim bewaren: de pagina vergelijkt met de vorige handelsdag


data = {
    "updated": now_iso,
    "hist": hist,
    "candles": goud,
    "correctie": correctie(last_usd, last_eur, old.get("correctie")),
    "last": {"score": sc, "usd": last_usd, "eur": last_eur,
             "usdSlot": usd_slot, "eurSlot": eur_slot},
    "items": items,
    "archief": archive,
    "interp": interpret(goud, old.get("interp")),
    # alleen de koppen van deze run bewaren, anders blijft het bestand groeien
    "tr2": {h["title"]: tr2[h["title"]] for h in headlines if h["title"] in tr2},
    "dagen": dagen,
}
with open("goud.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
with open("goud.js", "w", encoding="utf-8") as f:
    f.write("window.DATA = " + json.dumps(data, ensure_ascii=False) + ";")
print("ok", sc, last_usd, last_eur, "items:", len(items))
