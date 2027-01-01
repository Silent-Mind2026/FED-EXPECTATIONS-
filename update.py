import csv, io, json, os, time, urllib.request, urllib.parse, xml.etree.ElementTree as ET

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8-sig")

def fred(code):
    col = {"DGS2": "2 Yr", "DGS10": "10 Yr"}[code]
    year, out = time.gmtime().tm_year, []
    for y in (year - 1, year):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
               f"daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve"
               f"&field_tdr_date_value={y}&page&_format=csv")
        try:
            text = get(url)
        except Exception:
            if out:
                continue  # new year's file not published yet
            raise
        for r in csv.DictReader(io.StringIO(text)):
            if r.get(col):
                m, d, yy = r["Date"].split("/")
                out.append([f"{yy}-{m}-{d}", float(r[col])])
    return sorted(out)[-30:]

try:
    old = json.load(open("data.json"))
except Exception:
    old = {}
data = {"y2": old.get("y2", []), "y10": old.get("y10", []), "news": [], "errors": []}
for key, code in (("y2", "DGS2"), ("y10", "DGS10")):
    try:
        data[key] = fred(code)
    except Exception as e:
        data["errors"].append(f"{code}: {e}")
for url in ("https://www.federalreserve.gov/feeds/press_all.xml", "https://www.ecb.europa.eu/rss/press.html"):
    try:
        for item in list(ET.fromstring(get(url).strip()).iter("item"))[:6]:
            data["news"].append([item.findtext("title", ""), item.findtext("link", "")])
    except Exception as e:
        data["errors"].append(f"news: {e}")

odds = list(csv.DictReader(open("odds.csv")))
alerts = []
y = data["y2"]
if len(y) > 1 and y != old.get("y2") and abs(y[-1][1] - y[-2][1]) >= 0.049:
    alerts.append(f"2-year yield {y[-2][1]} to {y[-1][1]} on {y[-1][0]}")
if len(odds) > 1 and odds[-1]["date"] != old.get("odds_date"):
    for k in ("fed_jan", "fed_mar", "fed_apr", "ecb_feb"):
        a, b = odds[-2][k], odds[-1][k]
        if a and b and abs(float(b) - float(a)) >= 10:
            alerts.append(f"{k} odds {a}% to {b}%")
data["odds_date"] = odds[-1]["date"] if odds else ""
json.dump(data, open("data.json", "w"))

token, chat = os.getenv("TG_TOKEN"), os.getenv("TG_CHAT")
if alerts and token and chat:
    body = urllib.parse.urlencode({"chat_id": chat, "text": "\n".join(alerts)}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", body, timeout=30)
