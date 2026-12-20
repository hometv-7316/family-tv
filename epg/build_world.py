"""Builds the world sports TV guide (epg/world.json) for the Israel TV app.
Runs on GitHub Actions every 3 hours. Big US guide files are filtered here so the
Cloudflare worker only downloads a small JSON file."""
import gzip, json, time, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime

BASE = "https://epgshare01.online/epgshare01/epg_ripper_%s.xml.gz"
# our channel id -> list of (file, guide channel id), first one with data wins
MAP = {
 "ACLCornholeTV.us": [("PLEX1", "plex.tv.ACL.Cornhole.TV.plex")],
 "CBSSportsGolazoNetwork.us": [("US2", "CBS.Sports.Golazo.Network.us2")],
 "CBSSportsHQ.us": [("US2", "CBS.Sports.HQ.us2")],
 "DraftKingsNetwork.us": [("US2", "DraftKings.Network.us2")],
 "ESPN8TheOcho.us": [("US2", "ESPN8.The.Ocho.us2")],
 "F1Channel.ie": [("PLEX1", "plex.tv.F1.Channel.plex")],
 "FIFAPlus.uk": [("PLEX1", "plex.tv.FIFA+.plex"), ("RAKUTEN1", "UK:.FIFA+.be")],
 "FloHockey.us": [("RAKUTEN1", "DK:.FloHockey.24/7.be")],
 "FTFSports.us": [("PLEX1", "plex.tv.FTF.Sports.plex")],
 "FoxSportsNews.au": [("AU1", "FoxSportsNews.au")],
 "FuboSportsNetwork.us": [("PLEX1", "plex.tv.Fubo.Sports.Network.plex")],
 "HBCUGOSports.us": [("PLEX1", "plex.tv.HBCUGO.SPORTS.plex"), ("US2", "HBCUGO.SPORTS.us2")],
 "NBCSportsNOW.us": [("PLEX1", "plex.tv.NBC.Sports.NOW.plex"), ("US2", "NBC.Sports.Now.us2")],
 "NFLChannel.us": [("PLEX1", "plex.tv.NFL.Channel.plex")],
 "NHRATV.us": [("PLEX1", "plex.tv.NHRA.TV.plex")],
 "PGATour.us": [("PLEX1", "plex.tv.PGA.TOUR.plex")],
 "PickleballTV.us": [("PLEX1", "plex.tv.PickleballTV.plex")],
 "RedBullTV.at": [("RAKUTEN1", "UK:.Red.Bull.TV.be")],
 "SportsFirstTV.us": [("RAKUTEN1", "UK:.Sports.First.TV.be")],
 "Stadium.us": [("PLEX1", "plex.tv.Stadium.plex")],
 "TennisChannel.us": [("RAKUTEN1", "UK:.Tennis.Channel.be"), ("US2", "Tennis.Channel.HD.us2")],
 "TennisChannel2.us": [("PLEX1", "plex.tv.Tennis.Channel.2.plex")],
 "UFC.us": [("PLEX1", "plex.tv.UFC.plex")],
 "WorldPokerTour.us": [("PLEX1", "plex.tv.The.World.Poker.Tour.plex"), ("RAKUTEN1", "UK:.World.Poker.Tour.be")],
 "MrBeast.us": [("PLEX1", "plex.tv.MrBeast.plex")],
 "PropertyBrothers.us": [("PLEX1", "plex.tv.Property.Brothers.Channel.plex")],
 "ComedyTV.us": [("US2", "Comedy.TV.HD.us2")],
 "FearFactor.us": [("PLEX1", "plex.tv.Fear.Factor.plex")],
 "DogtheBountyHunter.us": [("PLEX1", "plex.tv.Dog.the.Bounty.Hunter.plex"), ("RAKUTEN1", "UK:.Dog.The.Bounty.Hunter.be")],
 "DogWhisperer.us": [("PLEX1", "plex.tv.Dog.Whisperer.plex")],
 "BBCEarth.uk": [("PLEX1", "plex.tv.BBC.Earth.plex")],
 "DangerTV.us": [("US2", "DangerTV.us2")],
 "ABCNewsLive.us": [("US2", "ABC.News.Live.us2")],
 "VevoHipHop.us": [("US2", "Vevo.Hip-Hop.us2")],
 "VevoRB.us": [("US2", "Vevo.R.andB.us2")],
 "Vevo80s.us": [("US2", "Vevo.80s.us2")],
 "Vevo90s.us": [("US2", "Vevo.90s.us2")],
 "VevoCountry.us": [("US2", "Vevo.Country.us2")],
}
# Pluto TV ids for channels that are also on Pluto (used when nothing above has data)
PLUTO = {"MLB.us": "5e66968a70f34c0007d050be", "NFLChannel.us": "5ced7d5df64be98e07ed47b6",
         "PGATour.us": "5de94dacb394a300099fa22a", "CBSSportsHQ.us": "5e9f2c05172a0f0007db4786",
         "NBCSportsNOW.us": "6549306c83595c000815a696"}
UA = {"User-Agent": "Mozilla/5.0 (IsraelTV guide builder)"}

def ts(s):
    s = s.strip(); d = datetime.strptime(s[:14], "%Y%m%d%H%M%S")
    off = (s[14:].strip() or "+0000"); sign = -1 if off[0] == "-" else 1
    secs = (d - datetime(1970, 1, 1)).total_seconds() - sign * (int(off[1:3]) * 3600 + int(off[3:5]) * 60)
    return int(secs * 1000)

def text(el, tag):
    x = el.find(tag); return (x.text or "").strip() if x is not None else ""

def parse_file(name, want, now):
    lo, hi = now - 6 * 3600e3, now + 36 * 3600e3
    out = {}
    req = urllib.request.Request(BASE % name, headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r, gzip.GzipFile(fileobj=r) as g:
        for _, el in ET.iterparse(g, events=("end",)):
            if el.tag == "programme":
                ch = el.get("channel")
                if ch in want:
                    st, sp = ts(el.get("start")), ts(el.get("stop"))
                    if sp > lo and st < hi:
                        img = el.find("icon"); img = img.get("src") if img is not None else ""
                        desc = text(el, "desc"); desc = desc[:317] + "…" if len(desc) > 320 else desc
                        out.setdefault(ch, []).append([st, sp, text(el, "title"), desc, text(el, "category"), img or ""])
                el.clear()
            elif el.tag == "channel":
                el.clear()
    return out

def pluto(now):
    from urllib.parse import quote
    st = datetime.utcfromtimestamp(now / 1000 - 3 * 3600).strftime("%Y-%m-%dT%H:00:00Z")
    sp = datetime.utcfromtimestamp(now / 1000 + 30 * 3600).strftime("%Y-%m-%dT%H:00:00Z")
    req = urllib.request.Request(f"https://api.pluto.tv/v2/channels?start={quote(st)}&stop={quote(sp)}", headers=UA)
    data = json.load(urllib.request.urlopen(req, timeout=120))
    res = {}
    for c in data:
        for mine, pid in PLUTO.items():
            if c.get("_id") == pid:
                rows = []
                for t in c.get("timelines", []):
                    ep = t.get("episode") or {}
                    img = ((ep.get("series") or {}).get("tile") or {}).get("path", "") or (ep.get("thumbnail") or {}).get("path", "")
                    rows.append([int(datetime.fromisoformat(t["start"].replace("Z", "+00:00")).timestamp() * 1000),
                                 int(datetime.fromisoformat(t["stop"].replace("Z", "+00:00")).timestamp() * 1000),
                                 t.get("title", ""), (ep.get("description") or "")[:320], ep.get("genre", ""), img])
                res[mine] = rows
    return res

def main():
    now = time.time() * 1000
    files = {}
    for mine, lst in MAP.items():
        for f, gid in lst: files.setdefault(f, set()).add(gid)
    got, errs = {}, {}
    for f, want in files.items():
        try: got[f] = parse_file(f, want, now)
        except Exception as e: errs[f] = str(e)[:200]
    ch = {}
    for mine, lst in MAP.items():
        for f, gid in lst:
            rows = got.get(f, {}).get(gid)
            if rows: ch[mine] = sorted(rows); break
    try:
        for mine, rows in pluto(now).items():
            if rows and mine not in ch: ch[mine] = sorted(rows)
    except Exception as e: errs["pluto"] = str(e)[:200]
    json.dump({"updated": int(now), "ch": ch, "errors": errs}, open("epg/world.json", "w"), ensure_ascii=False, separators=(",", ":"))
    print({k: len(v) for k, v in ch.items()}, errs)

if __name__ == "__main__":
    main()
