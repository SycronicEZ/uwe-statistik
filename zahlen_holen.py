"""Holt die YouTube-Zahlen für "Uwe löst das" und baut daraus Kanal-Uebersicht.html.

Läuft ohne Browser und ohne Claude. Der Schlüssel steht nur in my-film/.env (YOUTUBE_API_KEY).
TikTok kommt über die TikTok-API (tiktok.py, Test-App), Instagram über die Meta-API (instagram.py).
"""
import html
import json
import os
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parent
ENV = HIER.parent / "my-film" / ".env"
VIDEOS = HIER / "videos.json"
YT_CACHE = HIER / "youtube_zahlen.json"
AUSGABE = HIER / "Kanal-Uebersicht.html"
LOG = HIER / "zahlen_holen.log"
TT_CACHE = HIER / "tiktok_zahlen.json"
sys.path.insert(0, str(HIER))
import tiktok  # noqa: E402
import instagram  # noqa: E402
import youtube_analytics  # noqa: E402
from seite_vorlage import CSS, JS, TEMPLATE  # noqa: E402
IG_CACHE = HIER / "instagram_zahlen.json"
YT_WATCH = HIER / "youtube_watchtime.json"  # von Claude in YouTube Studio abgelesen, bis die Analytics-API Daten hat
TT_WATCH = HIER / "tiktok_watchtime.json"
TT_EIGENE = HIER / "tiktok_eigene_kommentare.json"  # eigene TikTok-Kommentare (API listet keine Kommentare)
TT_ZUSCHAUER = HIER / "tiktok_zuschauer_kommentare.json"  # Zuschauer-Kommentare auf TikTok (von Claude abgelesen)
VERLAUF = HIER / "verlauf.json"  # ein Messpunkt pro Abruf (für das Diagramm)  # von Claude in TikTok Studio abgelesen (API liefert keine Watchtime)
KANAL_ID = "UCjd45gigqsFilwsulgQqF9A"
# Folgen im neuen Dialog-Stil (Stil-Test auf der Seite). Neue Dialog-Folgen hier eintragen
# oder in videos.json bei der Zeile "stil": "dialog" setzen.
# Dialog = Folgen mit mehreren Sprechern (Uwe, Günther, Erna). ElevenLabs-Dialoge seit 22.12.; Chatterbox-Ruhrpott-Dialoge ab 29.12.
# Folgen, in denen Uwe selbst allein redet (neues Format ab Januar). Oder in videos.json "stil": "solo".
SOLO = set()
DIALOG = {"Wette", "Drucker", "Werkzeug", "Baumschief", "Brötchen", "Kasse", "Sprachnachricht", "Tür", "Werbung",
          "Annahme Teil 1", "Annahme Teil 2", "Discounter", "Feuerwerk", "Jahr"}

# Hashtag in der YouTube-Beschreibung -> Thema (spezielle zuerst)
TAGS = [
    ("alexej meinte", "Taubenmist"), ("#taubenmist", "Taubenmist"), ("miran meinte", "Miran"), ("#mülltonne", "Tonne"), ("#schlüssel", "Schluessel"),
    ("#ratten", "Ratten"), ("#löwenzahn", "Loewenzahn"),
    ("#akku", "Akku"), ("#eiskratzen", "Scheibe"), ("#bellen", "Hund"),
    ("#schneeschippen", "Schnee"), ("#schlitten", "Schlitten"), ("#glatteis", "Glatteis"),
    ("#lichterkette", "Licht"), ("#spinne", "Spinne"), ("#plätzchen", "Kekse"),
    ("#einkaufswagen", "Wagen"), ("#geschenke", "Geschenk"), ("#handy", "Handy"),
    ("#tauben", "Tauben"), ("#wlan", "WLAN"), ("#grillen", "Grillwetter"),
    ("#maulwurf", "Maulwurf"), ("#heizung", "Heizung"), ("#gurkenglas", "Gurkenglas"),
    ("#paket", "Paket"), ("#stau", "Stau"), ("#parkplatz", "Parkplatz"),
    ("#schnee", "Schnee"), ("#winter", "Heizung"),  # Instagram-Texte
]


def log(text):
    zeile = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n"
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(zeile)


def schluessel():
    return tiktok.env("YOUTUBE_API_KEY")


def api(pfad, **params):
    params["key"] = schluessel()
    url = "https://www.googleapis.com/youtube/v3/" + pfad + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def thema_aus(text):
    t = text.lower()
    for tag, thema in TAGS:
        if tag in t:
            return thema
    return None


def zuordnen(text, zeit, plan):
    """Thema eines Videos. Zuerst die geplante Uhrzeit aus videos.json (± 90 Minuten), denn Hashtags
    passen nicht immer (neue Themen ohne Eintrag in TAGS, #winter o. Ä. in mehreren Videos).
    Dann die Hashtags, zuletzt ein Plan-Eintrag bis ± 3 Stunden. plan = [(Zeitstempel, Thema), …]."""
    abstand, kandidat = min(((abs(t - zeit), th) for t, th in plan), default=(None, None))
    if abstand is not None and abstand <= 90 * 60:
        return kandidat
    thema = thema_aus(text)
    if thema:
        return thema
    return kandidat if abstand is not None and abstand < 3 * 3600 else None


def plan_von(zeilen, plattform):
    return [(datetime.fromisoformat(r["online"]).timestamp(), r["thema"]) for r in zeilen if r["plattform"] == plattform]


def youtube_kommentare(video_id):
    """Alle Kommentare und Antworten unter video_id: [{name, kanal, text, zeit}, …]."""
    liste, token = [], None

    def eintrag(s):
        return {"name": s.get("authorDisplayName", ""), "kanal": s.get("authorChannelId", {}).get("value"),
                "text": s.get("textDisplay", ""), "zeit": s.get("publishedAt")}
    while True:
        p = {"part": "snippet,replies", "videoId": video_id, "maxResults": 100, "textFormat": "plainText"}
        if token:
            p["pageToken"] = token
        seite = api("commentThreads", **p)
        for t in seite.get("items", []):
            liste.append(eintrag(t["snippet"]["topLevelComment"]["snippet"]))
            antworten = t.get("replies", {}).get("comments", [])
            if t["snippet"].get("totalReplyCount", 0) > len(antworten):
                antworten = api("comments", part="snippet", parentId=t["id"], maxResults=100,
                                textFormat="plainText").get("items", [])
            liste += [eintrag(a["snippet"]) for a in antworten]
        token = seite.get("nextPageToken")
        if not token:
            return liste


def tiktok_zuschauer():
    """Zuschauer-Kommentare auf TikTok aus tiktok_zuschauer_kommentare.json (von Claude im TikTok Studio abgelesen)."""
    if not TT_ZUSCHAUER.exists():
        return []
    return json.loads(TT_ZUSCHAUER.read_text(encoding="utf-8")).get("kommentare", [])


def tiktok_eigene():
    """Eigene TikTok-Kommentare aus tiktok_eigene_kommentare.json (von Claude im TikTok Studio abgelesen)."""
    if not TT_EIGENE.exists():
        return []
    return json.loads(TT_EIGENE.read_text(encoding="utf-8")).get("kommentare", [])


def eigene_abziehen(verlauf, eigene):
    """Zieht eigene Kommentare auch aus älteren Verlaufspunkten ab. eigene = {plattform: [zeit, …]}."""
    for pkt in verlauf:
        t = datetime.fromisoformat(pkt["t"])
        for p, zeiten in eigene.items():
            if p in pkt and pkt[p].get("kommentare") is not None and not pkt[p].get("ohne_eigene"):
                n = sum(1 for z in zeiten if datetime.fromisoformat(z.replace("Z", "+00:00")) <= t)
                pkt[p]["kommentare"] = max(0, pkt[p]["kommentare"] - n)
                pkt[p]["ohne_eigene"] = True
    return verlauf


def youtube_holen(zeilen=()):
    kanal = api("channels", part="statistics,contentDetails", id=KANAL_ID)["items"][0]
    uploads = kanal["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        p = {"part": "contentDetails", "playlistId": uploads, "maxResults": 50}
        if token:
            p["pageToken"] = token
        try:
            seite = api("playlistItems", **p)
        except urllib.error.HTTPError as e:
            if e.code == 404:  # noch kein öffentliches Video -> keine Uploads-Liste
                break
            raise
        ids += [i["contentDetails"]["videoId"] for i in seite.get("items", [])]
        token = seite.get("nextPageToken")
        if not token:
            break
    videos = {}
    plan = plan_von(zeilen, "YouTube")
    for i in range(0, len(ids), 50):
        antwort = api("videos", part="snippet,statistics", id=",".join(ids[i:i + 50]))
        for v in antwort.get("items", []):
            zeit = datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00")).timestamp()
            thema = zuordnen(v["snippet"].get("description", "") + " " + v["snippet"].get("title", ""), zeit, plan)
            if not thema:
                log(f"YouTube: Video {v['id']} ({v['snippet'].get('title', '')[:40]}) keinem Thema zugeordnet")
                continue
            if thema in videos:
                log(f"YouTube: zwei Videos für {thema} ({videos[thema]['id']}, {v['id']})")
            s = v.get("statistics", {})
            videos[thema] = {
                "id": v["id"],
                "aufrufe": int(s.get("viewCount", 0)),
                "likes": int(s.get("likeCount", 0)),
                "kommentare": int(s.get("commentCount", 0)),
                "veroeffentlicht": v["snippet"].get("publishedAt"),
            }
    for d in videos.values():  # eigene Kommentare (Kanal selbst) nicht mitzählen
        if d["kommentare"]:
            try:
                alle = youtube_kommentare(d["id"])
                zeiten = [k["zeit"] for k in alle if k["kanal"] == KANAL_ID]
                d["eigene_zeiten"] = zeiten
                d["zuschauer"] = [{"name": k["name"], "text": k["text"], "zeit": k["zeit"]}
                                  for k in alle if k["kanal"] != KANAL_ID]
                d["kommentare"] = max(0, d["kommentare"] - len(zeiten))
            except Exception as e:  # Kommentare abgeschaltet o. Ä. -> Gesamtzahl bleiben lassen
                log(f"YouTube eigene Kommentare {d['id']}: {str(e)[:80]}")
    st = kanal["statistics"]
    return {
        "stand": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "abonnenten": None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0)),
        "kanal_aufrufe": int(st.get("viewCount", 0)),
        "videos": videos,
    }


def fmt(n):
    return "–" if n is None else f"{int(n):,}".replace(",", ".")


def std(ms):
    if not ms:
        return "–"
    h = ms / 3_600_000
    return (f"{h:.1f}".replace(".", ",") + " Std.") if h < 100 else fmt(round(h)) + " Std."


def sek(ms):
    return "–" if not ms else f"{ms / 1000:.1f}".replace(".", ",") + " s"


def watch(rs):
    """Gesamt-Watchtime und gewichteter Schnitt (ms) über Videos mit Watchtime-Daten."""
    mit = [r for r in rs if r.get("watch_ms")]
    gesamt = sum(int(r["watch_ms"]) for r in mit)
    auf = sum(int(r.get("aufrufe") or 0) for r in mit)
    return gesamt, (gesamt / auf if auf else None)


def verlauf_merken(punkt):
    """Hängt den aktuellen Stand an verlauf.json an (höchstens alle 10 Minuten ein Punkt)."""
    daten = json.loads(VERLAUF.read_text(encoding="utf-8")) if VERLAUF.exists() else []
    jetzt = datetime.now().astimezone()
    if daten and (jetzt - datetime.fromisoformat(daten[-1]["t"])).total_seconds() < 600:
        daten[-1] = {"t": daten[-1]["t"], **punkt}  # Wert aktualisieren statt neuen Punkt
    else:
        daten.append({"t": jetzt.isoformat(timespec="minutes"), **punkt})
    VERLAUF.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    return daten


def nullen_abfangen(neu, alt):
    """Instagram meldet manchmal (Störung bei Meta) 0 Aufrufe, 0 Reichweite und 0 Watchtime, obwohl ein
    Video Likes hat. Dann die letzten echten Zahlen behalten statt mit Nullen zu überschreiben.
    Gibt die Zahl der betroffenen Videos zurück."""
    n = 0
    for thema, v in neu.get("videos", {}).items():
        if (v.get("aufrufe") or 0) > 0 or not (v.get("likes") or 0):
            continue
        n += 1
        a = alt.get("videos", {}).get(thema, {})
        if (a.get("aufrufe") or 0) > 0:
            for k in ("aufrufe", "schnitt_ms", "watch_ms"):
                if not v.get(k):
                    v[k] = a.get(k)
        else:
            v["aufrufe"] = None  # unbekannt statt 0
        v["aufrufe_gemerkt"] = True
    return n


def wann(iso):
    d = datetime.fromisoformat(iso)
    tage = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
    return f"{tage[d.weekday()]} {d.day}.{d.month}. {d:%H:%M} Uhr"


def seite_bauen(zeilen, yt, tt=None, ig=None):
    tt, ig = tt or {}, ig or {}
    yt_watch = json.loads(YT_WATCH.read_text(encoding="utf-8")) if YT_WATCH.exists() else {}
    tt_watch = json.loads(TT_WATCH.read_text(encoding="utf-8")) if TT_WATCH.exists() else {}
    jetzt = datetime.now().astimezone()
    SOLO.update(r["thema"] for r in zeilen if r.get("stil") == "solo")
    DIALOG.update(r["thema"] for r in zeilen if r.get("stil") == "gruppe")
    for r in zeilen:
        r["_t"] = datetime.fromisoformat(r["online"])
        if r["plattform"] == "YouTube" and r["thema"] in yt.get("videos", {}):
            r.update({k: yt["videos"][r["thema"]].get(k) for k in ("aufrufe", "likes", "kommentare", "watch_ms")})
            r["status"] = "hochgeladen"
            w = yt_watch.get("videos", {}).get(r["thema"])
            if w:
                r["bleiben_pct"] = w.get("bleiben_pct")
                if not r.get("watch_ms"):  # API-Daten (Analytics) haben Vorrang
                    r["watch_ms"] = int(w["schnitt_ms"] * int(r.get("aufrufe") or 0))
        if r["plattform"] == "TikTok" and r["thema"] in tt.get("videos", {}):
            r.update({k: tt["videos"][r["thema"]][k] for k in ("aufrufe", "likes", "kommentare")})
            w = tt_watch.get("videos", {}).get(r["thema"])
            if w and w.get("schnitt_ms") is not None:
                # Ø-Zeit aus Studio, Gesamt = Ø × aktuelle Aufrufe (Studio-Gesamtzeit nur grob gerundet)
                r["schnitt_ms"] = w["schnitt_ms"]
                r["watch_ms"] = int(w["schnitt_ms"] * int(r.get("aufrufe") or 0))
                r["ganz_pct"] = w.get("ganz_pct")
        if r["plattform"] == "Instagram" and r["thema"] in ig.get("videos", {}):
            r.update({k: ig["videos"][r["thema"]].get(k) for k in ("aufrufe", "likes", "kommentare", "schnitt_ms", "watch_ms")})
        r["_on"] = r["status"] == "hochgeladen" and r["_t"] <= jetzt

    PLATT = ("TikTok", "YouTube", "Instagram")
    KURZ = {"TikTok": "tt", "YouTube": "yt", "Instagram": "ig"}
    LINK = {"TikTok": "https://www.tiktok.com/tiktokstudio/content",
            "YouTube": "https://studio.youtube.com/channel/UCjd45gigqsFilwsulgQqF9A/videos/short",
            "Instagram": "https://business.facebook.com/latest/posts/scheduled_posts"}
    esc = html.escape
    ab14 = datetime.fromisoformat("2026-12-14T00:00:00+01:00")

    def stil_von(r):
        """solo (Uwe redet selbst allein), gruppe (mehrere Figuren), erzaehler (Erzähler über Uwe)."""
        st = r.get("stil")
        if st in ("solo", "gruppe", "erzaehler"):
            return st
        if st == "dialog" or r["thema"] in DIALOG:
            return "gruppe"
        return "solo" if r["thema"] in SOLO else "erzaehler"

    def ist_dialog(r):
        return stil_von(r) == "gruppe"

    def pct(a, b):
        return f"{a / b * 100:.1f}".replace(".", ",") + " %" if b else "–"

    def schnitt_watch(rs):
        return watch(rs)[1] if any(r.get("watch_ms") for r in rs) else None

    # ---- Zahlen pro Plattform ----
    S, punkt = {}, {}
    for p in PLATT:
        v = [r for r in zeilen if r["plattform"] == p]
        on = [r for r in v if r["_on"]]
        plan = [r for r in v if r["status"] == "hochgeladen" and not r["_on"]]
        summe = lambda f: sum(int(r.get(f) or 0) for r in on)
        fans = {"YouTube": yt.get("abonnenten"), "TikTok": tt.get("follower"), "Instagram": ig.get("follower")}[p]
        w_ges, w_schnitt = watch(on)
        S[p] = dict(v=v, on=on, plan=plan, fehlt=len(v) - len(on) - len(plan), auf=summe("aufrufe"), likes=summe("likes"),
                    komm=summe("kommentare"), fans=fans, w_ges=w_ges, w_schnitt=w_schnitt)
        punkt[p] = {"aufrufe": S[p]["auf"], "follower": fans, "kommentare": S[p]["komm"], "ohne_eigene": True,
                    # Watchtime in Minuten und die Aufrufe der Videos, für die es Watchtime gibt (für den Schnitt)
                    "likes": S[p]["likes"], "watch_min": round(w_ges / 60000), "watch_auf": round(w_ges / w_schnitt) if w_schnitt else 0}
    verlauf = verlauf_merken(punkt)
    verlauf_json = json.dumps(verlauf, ensure_ascii=False).replace("</", "<\\/")

    # ---- Veränderung in den letzten 24 Stunden ----
    ziel = jetzt - timedelta(hours=24)
    alt = [x for x in verlauf if datetime.fromisoformat(x["t"]) <= ziel]
    vor = alt[-1] if alt else None

    def zuwachs(p, key, jetzt_wert):
        if not vor or not vor.get(p) or vor[p].get(key) is None or jetzt_wert is None:
            return None
        return int(jetzt_wert) - int(vor[p][key])

    def delta_html(d, einheit=" in 24 Std."):
        if d is None:
            return f'<span class="delta null">24-Std.-Änderung noch nicht bekannt</span>'
        if d == 0:
            return f'<span class="delta null">±0{einheit}</span>'
        return f'<span class="delta{" neg" if d < 0 else ""}">{"▲ +" if d > 0 else "▼ "}{fmt(abs(d)) if d > 0 else "−" + fmt(abs(d))}{einheit}</span>'

    def spark(p):
        pts = []
        for x in verlauf:
            if x.get(p) and x[p].get("aufrufe") is not None:
                pts.append((datetime.fromisoformat(x["t"]).timestamp(), x[p]["aufrufe"]))
        pts = [q for q in pts if q[0] >= jetzt.timestamp() - 7 * 86400]
        if len(pts) < 2:
            return ""
        if len(pts) > 60:
            pts = [pts[round(i * (len(pts) - 1) / 59)] for i in range(60)]
        t0, t1 = pts[0][0], pts[-1][0]
        lo, hi = min(q[1] for q in pts), max(q[1] for q in pts)
        px = lambda t: 2 + (t - t0) / max(t1 - t0, 1) * 126
        py = lambda a: 40 - (a - lo) / max(hi - lo, 1) * 36
        d = "M" + "L".join(f"{px(t):.1f},{py(a):.1f}" for t, a in pts)
        return (f'<svg class="spark" viewBox="0 0 130 44" aria-hidden="true"><path class="f" d="{d}L{px(t1):.1f},44L{px(t0):.1f},44Z"/>'
                f'<path class="l" d="{d}"/></svg>')

    # ---- Kennzahlen ganz oben ----
    alle_on = [r for r in zeilen if r["_on"]]
    ges = lambda f: sum(int(r.get(f) or 0) for r in alle_on)
    fans_liste = [S[p]["fans"] for p in PLATT if S[p]["fans"] is not None]
    ges_auf = ges("aufrufe")
    w_alle, w_alle_schnitt = watch(alle_on)
    w_quellen = sorted({r["plattform"] for r in alle_on if r.get("watch_ms")})
    w_hinweis = ("nur " + " + ".join(w_quellen)) if w_quellen and len(w_quellen) < 3 else "alle drei Plattformen"
    d_auf = [zuwachs(p, "aufrufe", S[p]["auf"]) for p in PLATT]
    d_auf_sum = sum(d_auf) if all(d is not None for d in d_auf) else None
    d_fans = [zuwachs(p, "follower", S[p]["fans"]) for p in PLATT if S[p]["fans"] is not None]
    d_fans_sum = sum(d_fans) if d_fans and all(d is not None for d in d_fans) else None
    d_komm = [zuwachs(p, "kommentare", S[p]["komm"]) for p in PLATT]
    d_komm_sum = sum(d_komm) if all(d is not None for d in d_komm) else None
    d_likes = [zuwachs(p, "likes", S[p]["likes"]) for p in PLATT]
    d_likes_sum = sum(d_likes) if all(d is not None for d in d_likes) else None
    d_watch = [zuwachs(p, "watch_min", punkt[p]["watch_min"]) for p in PLATT]
    d_watch_std = sum(d_watch) / 60 if all(d is not None for d in d_watch) else None
    d_schnitt = None
    if d_watch_std is not None and w_alle_schnitt:
        auf_vor = sum(vor[p].get("watch_auf") or 0 for p in PLATT)
        if auf_vor:
            d_schnitt = w_alle_schnitt / 1000 - sum(vor[p]["watch_min"] for p in PLATT) * 60 / auf_vor

    def delta_komma(d, einheit):
        """Wie delta_html, aber mit einer Nachkommastelle, z. B. „▲ +12,3 Std. in 24 Std.“"""
        if d is None:
            return delta_html(None)
        wert = f"{abs(d):.1f}".replace(".", ",") + " " + einheit + " in 24 Std."
        if round(abs(d), 1) == 0:
            return f'<span class="delta null">±{wert}</span>'
        return f'<span class="delta{" neg" if d < 0 else ""}">{"▲ +" if d > 0 else "▼ −"}{wert}</span>'
    plan_alle = sum(len(S[p]["plan"]) for p in PLATT)

    def kpi(titel, wert, zeile):
        return f'<div class="kpi"><small>{titel}</small><b>{wert}</b><em>{zeile}</em></div>'
    kpis = "".join([
        kpi("Aufrufe gesamt", fmt(ges_auf), delta_html(d_auf_sum)),
        kpi("Follower &amp; Abonnenten", fmt(sum(fans_liste)) if fans_liste else "–", delta_html(d_fans_sum)),
        kpi("Likes", fmt(ges("likes")), f"{delta_html(d_likes_sum)}<br>{pct(ges('likes'), ges_auf)} der Aufrufe"),
        kpi("Kommentare", fmt(ges("kommentare")), delta_html(d_komm_sum)),
        kpi("Watchtime", std(w_alle), f"{delta_komma(d_watch_std, 'Std.')}<br>{w_hinweis}"),
        kpi("Ø geschaut pro Aufruf", sek(w_alle_schnitt), f"{delta_komma(d_schnitt, 's')}<br>{w_hinweis}"),
        kpi("Videos online", str(len(alle_on)), f"auf allen 3 Plattformen zusammen · {plan_alle} weitere geplant"),
    ])

    # ---- Plattformkarten ----
    karten = []
    for p in PLATT:
        s, k = S[p], KURZ[p]
        beste = max(s["on"], key=lambda r: int(r.get("aufrufe") or 0), default=None)
        auto = (p == "YouTube" and yt.get("stand")) or (p == "TikTok" and tt.get("stand") and not tt.get("fehler")) \
            or (p == "Instagram" and ig.get("stand") and not ig.get("fehler"))
        fans_name = "Abonnenten" if p == "YouTube" else "Follower"
        karten.append(f"""
    <article class="card {k}">
      <div class="head"><h3><i></i>{p}</h3><a href="{LINK[p]}" target="_blank" rel="noopener">Studio öffnen ↗</a></div>
      <div class="cardtop"><div><div class="big">{fmt(s['auf'])}</div>
        <div class="lbl">Aufrufe · {'automatisch' if auto else 'von Claude abgelesen'}</div>
        <div style="margin-top:4px;font-size:13px">{delta_html(d_auf[PLATT.index(p)])}</div></div>{spark(p)}</div>
      <dl class="stats">
        <div><dt>{fans_name}</dt><dd>{fmt(s['fans'])}</dd></div>
        <div><dt>Likes</dt><dd>{fmt(s['likes'])}</dd></div>
        <div><dt>Kommentare</dt><dd>{fmt(s['komm'])}</dd></div>
        <div><dt>Online</dt><dd>{len(s['on'])}</dd></div>
        <div><dt>Geplant</dt><dd>{len(s['plan'])}</dd></div>
        <div><dt>Fehlt noch</dt><dd class="{'warn' if s['fehlt'] else ''}">{s['fehlt']}</dd></div>
        <div style="grid-column:span 2"><dt>Watchtime gesamt</dt><dd>{std(s['w_ges'])}</dd></div>
        <div><dt>Ø geschaut</dt><dd>{sek(s['w_schnitt'])}</dd></div>
      </dl>
      <div class="best">{('Stärkstes Video: <b>' + esc(beste['thema']) + '</b> mit ' + fmt(beste.get('aufrufe')) + ' Aufrufen') if beste else 'Noch kein Video online'}
        {('· Ø ' + fmt(round(s['auf'] / len(s['on']))) + ' pro Video') if s['on'] else ''}</div>
    </article>""")

    # ---- Stil-Test ----
    def gruppe(rs):
        a = [int(r.get("aufrufe") or 0) for r in rs]
        alter = [(jetzt - r["_t"]).total_seconds() / 3600 for r in rs]
        return dict(n=len(rs), mittel=sum(a) / len(a), median=statistics.median(a), likes=pct(sum(int(r.get("likes") or 0) for r in rs), sum(a)),
                    lq=(sum(int(r.get("likes") or 0) for r in rs) / sum(a) * 100) if sum(a) else None, w=schnitt_watch(rs),
                    alter=sum(alter) / len(alter))

    def dl(neu, alt_, hoeher_gut=True):
        if neu is None or alt_ in (None, 0):
            return '<span class="dl z">–</span>'
        d = (neu / alt_ - 1) * 100
        if abs(d) < 3:
            return '<span class="dl z">≈ gleich</span>'
        gut = (d > 0) == hoeher_gut
        return f'<span class="dl {"p" if gut else "n"}">{"+" if d > 0 else "−"}{abs(d):.0f} %</span>'

    stil_html, stil_ok = "", False
    for p in PLATT:
        rs = [r for r in S[p]["on"] if r["_t"] >= ab14]
        # Solo gegen Gruppe, sobald Solo-Folgen online sind; sonst Gruppe gegen Erzähler
        if any(stil_von(r) == "solo" for r in rs):
            neu_r = [r for r in rs if stil_von(r) == "gruppe"]
            alt_r = [r for r in rs if stil_von(r) == "solo"]
            kopf = ("Gruppe", "Solo")
        else:
            neu_r = [r for r in rs if stil_von(r) == "gruppe"]
            alt_r = [r for r in rs if stil_von(r) == "erzaehler"]
            kopf = ("Gruppe", "Erzähler")
        if not neu_r or not alt_r:
            continue
        stil_ok = True
        g, a_ = gruppe(neu_r), gruppe(alt_r)
        zeilen_s = [
            ("Videos", str(g["n"]), str(a_["n"]), ""),
            ("Ø Aufrufe", fmt(round(g["mittel"])), fmt(round(a_["mittel"])), dl(g["mittel"], a_["mittel"])),
            ("Median", fmt(round(g["median"])), fmt(round(a_["median"])), dl(g["median"], a_["median"])),
            ("Likes pro 100 Aufrufe", g["likes"].replace(" %", ""), a_["likes"].replace(" %", ""), dl(g["lq"], a_["lq"])),
            ("Ø geschaut", sek(g["w"]), sek(a_["w"]), dl(g["w"], a_["w"])),
            ("Ø Alter", f"{g['alter']:.0f} Std.", f"{a_['alter']:.0f} Std.", ""),
        ]
        stil_html += (f'<div class="sbox"><h4><i class="punkt" style="background:var(--c-{KURZ[p]})"></i>{p}</h4><div class="sgrid">'
                      f'<div></div><div class="r">{kopf[0]}</div><div class="r">{kopf[1]}</div><div></div>'
                      + "".join(f'<div>{n}</div><div class="r"><b>{x}</b></div><div class="r">{y}</div><div>{d}</div>' for n, x, y, d in zeilen_s)
                      + "</div></div>")
    if not stil_ok:
        stil_html = '<div class="sbox">Noch keine Gruppen-Folge online.</div>'
    stil_hinweis = ("Fairer Vergleich erst nach 3–5 Tagen: Die Dialog-Folgen sind jünger (siehe Ø Alter) und hatten weniger Zeit, Aufrufe zu sammeln. "
                    "Likes pro Aufruf und die Sehdauer hängen weniger vom Alter ab und sagen früher etwas aus.")

    # ---- Bestenliste und Sendezeit ----
    nach = {}
    for r in zeilen:
        nach.setdefault(r["thema"], {})[r["plattform"]] = r
    summe_thema = {t: sum(int(x.get("aufrufe") or 0) for x in z.values() if x["_on"]) for t, z in nach.items()}
    top = sorted((t for t in nach if summe_thema[t] > 0), key=lambda t: summe_thema[t], reverse=True)[:8]
    top_max = max([summe_thema[t] for t in top] or [1])
    top_html = "".join(
        f'<div class="n">{i}</div><div class="t"><b>{esc(t)}</b> {"<span class=\"badge dia\">Gruppe</span>" if t in DIALOG else ("<span class=\"badge solo\">Solo</span>" if t in SOLO else "")}'
        f'<br><small>' + " · ".join(f"{p} {fmt(nach[t][p].get('aufrufe'))}" for p in PLATT if p in nach[t] and nach[t][p]["_on"])
        + f'</small></div><div class="v">{fmt(summe_thema[t])}</div><span class="bar ac" style="--w:{summe_thema[t] / top_max * 100:.0f}%"></span>'
        for i, t in enumerate(top, 1)) or "<div></div><div>Noch keine Zahlen.</div>"

    slot_zeilen = ""
    for p in PLATT:
        m = [int(r.get("aufrufe") or 0) for r in S[p]["on"] if r["_t"].hour < 14 and r["_t"] >= ab14]
        a = [int(r.get("aufrufe") or 0) for r in S[p]["on"] if r["_t"].hour >= 14 and r["_t"] >= ab14]
        if len(m) < 2 or len(a) < 2:
            continue
        mm, aa = sum(m) / len(m), sum(a) / len(a)
        mx = max(mm, aa) or 1
        slot_zeilen += (f'<div style="margin-bottom:12px"><div style="display:flex;justify-content:space-between;font-size:13px"><b>{p}</b>'
                        f'<span class="note">{"morgens" if mm >= aa else "abends"} läuft besser</span></div>'
                        f'<div style="font-size:12px;color:var(--muted)">Morgens (Ø {fmt(round(mm))}, {len(m)} Videos)</div>'
                        f'<span class="bar {KURZ[p]}" style="--w:{mm / mx * 100:.0f}%"></span>'
                        f'<div style="font-size:12px;color:var(--muted)">Abends (Ø {fmt(round(aa))}, {len(a)} Videos)</div>'
                        f'<span class="bar {KURZ[p]}" style="--w:{aa / mx * 100:.0f}%"></span></div>')
    slot_zeilen = slot_zeilen or '<p class="note">Noch zu wenige Videos für einen Vergleich.</p>'

    # ---- Auffälligkeiten ----
    insights = []
    if top:
        insights.append(("Stärkstes Video", f"<b>{esc(top[0])}</b> mit {fmt(summe_thema[top[0]])} Aufrufen über alle Plattformen."))
    pro_video = {p: S[p]["auf"] / len(S[p]["on"]) for p in PLATT if S[p]["on"]}
    if pro_video:
        bp = max(pro_video, key=pro_video.get)
        insights.append(("Stärkste Plattform", f"<b>{bp}</b> holt pro Video im Schnitt {fmt(round(pro_video[bp]))} Aufrufe – "
                         + ", ".join(f"{p} {fmt(round(v))}" for p, v in pro_video.items() if p != bp) + "."))
    if d_auf_sum:
        beste_p = max(PLATT, key=lambda p: d_auf[PLATT.index(p)] or 0)
        insights.append(("Letzte 24 Stunden", f"<b>+{fmt(d_auf_sum)}</b> Aufrufe, davon {fmt(d_auf[PLATT.index(beste_p)])} auf {beste_p}."))
    try:
        gt = gruppe([r for r in alle_on if ist_dialog(r)])
        ga = gruppe([r for r in alle_on if stil_von(r) == "erzaehler" and r["_t"] >= ab14])
        insights.append(("Gruppen-Folgen", f"{gt['n']} Gruppen-Folgen online (Ø {fmt(round(gt['mittel']))} Aufrufe) gegen {ga['n']} Erzähler-Folgen seit 14.12. (Ø {fmt(round(ga['mittel']))}). Siehe Stil-Test."))
    except (ValueError, ZeroDivisionError, statistics.StatisticsError):
        pass
    insights_html = "".join(f'<div class="insight"><small>{t}</small>{x}</div>' for t, x in insights)

    # ---- Sendeplan ----
    plan_rows = sorted([r for r in zeilen if r["status"] == "hochgeladen" and not r["_on"]], key=lambda r: r["_t"])
    tage_plan = []
    for r in plan_rows:
        d = r["_t"].astimezone(jetzt.tzinfo).date()
        if d not in tage_plan:
            tage_plan.append(d)
    WT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
    plan_html = ""
    for d in tage_plan[:14]:
        am_tag = [r for r in plan_rows if r["_t"].astimezone(jetzt.tzinfo).date() == d]
        badge = ""
        if d == jetzt.date():
            badge = '<span class="badge">Heute</span>'
        elif d == (jetzt + timedelta(days=1)).date():
            badge = '<span class="badge grau">Morgen</span>'
        slots = ""
        for name, bed in (("Vormittag", lambda r: r["_t"].hour < 14), ("Abend", lambda r: r["_t"].hour >= 14)):
            rs = [r for r in am_tag if bed(r)]
            if not rs:
                continue
            chips = "".join(f'<span class="pchip {KURZ[r["plattform"]]}{" d" if ist_dialog(r) else ""}">{r["plattform"]} <small>{r["_t"]:%H:%M}</small> · {esc(r["thema"])}</span>'
                            for r in sorted(rs, key=lambda r: PLATT.index(r["plattform"])))
            slots += f'<div class="slot"><span>{name}</span><div class="chips">{chips}</div></div>'
        plan_html += f'<div class="tag"><h4>{WT[d.weekday()]} {d.day}.{d.month}. {badge}</h4>{slots}</div>'
    plan_html = plan_html or '<div class="tag">Gerade ist nichts geplant.</div>'

    # ---- Videotabelle ----
    themen = sorted(nach, key=lambda t: min(x["_t"] for x in nach[t].values()), reverse=True)
    maxp = {p: max([int(r.get("aufrufe") or 0) for r in S[p]["on"]] or [1]) or 1 for p in PLATT}

    def zelle(r, p, best):
        if not r:
            return "<td class=\"vz leer\">–</td>"
        if r["status"] != "hochgeladen":
            return "<td class=\"vz leer\"><span class=warn>fehlt noch</span></td>"
        if not r["_on"]:
            return f"<td class=\"vz leer\">geplant<br><small>{wann(r['online'])}</small></td>"
        a = int(r.get("aufrufe") or 0)
        extra = f" · {sek(watch([r])[1])}" if r.get("watch_ms") else ""
        return (f'<td class="vz{" best" if best else ""}"><b>{fmt(r.get("aufrufe"))}</b>'
                f'<span class="bar {KURZ[p]}" style="--w:{a / maxp[p] * 100:.0f}%"></span>'
                f'<small>{fmt(r.get("likes"))} Likes · {fmt(r.get("kommentare"))} Komm.{extra}</small></td>')

    reihen = []
    for t in themen:
        zs = nach[t]
        online = {p: int(zs[p].get("aufrufe") or 0) for p in PLATT if p in zs and zs[p]["_on"]}
        top_p = max(online.values()) if len(online) > 1 else 0
        stil_t = stil_von(next(iter(zs.values())))
        STIL_NAME = {"solo": "Solo", "gruppe": "Gruppe", "erzaehler": "Erzähler"}
        STIL_KLASSE = {"gruppe": "dia", "solo": "solo", "erzaehler": "alt"}
        erst = min(x["_t"] for x in zs.values())
        zellen = "".join(zelle(zs.get(p), p, top_p > 0 and online.get(p) == top_p) for p in PLATT)
        gesamt = sum(online.values())
        reihen.append(
            f'<tr data-t="{esc(t.lower())}" data-stil="{stil_t}" data-datum="{int(erst.timestamp())}" data-gesamt="{gesamt}" '
            f'data-tt="{online.get("TikTok", 0)}" data-yt="{online.get("YouTube", 0)}" data-ig="{online.get("Instagram", 0)}" data-t0="0">'
            f'<th scope="row">{esc(t)}<small><span class="badge {STIL_KLASSE[stil_t]}">{STIL_NAME[stil_t]}</span></small></th>'
            f'<td>{erst.astimezone(jetzt.tzinfo):%d.%m. %H:%M}</td><td class="num"><b>{fmt(gesamt) if online else "–"}</b></td>{zellen}</tr>')
    summen = ""
    for p in PLATT:
        s = S[p]
        summen += (f'<td class="vz"><b>{fmt(s["auf"])}</b><small>{fmt(s["likes"])} Likes · {fmt(s["komm"])} Komm. · {len(s["on"])} online</small></td>')
    reihen.append(f'<tr class="summe"><th scope="row">Gesamt</th><td></td><td class="num"><b>{fmt(ges_auf)}</b></td>{summen}</tr>')

    # ---- Zuletzt veröffentlicht ----
    zuletzt = sorted([r for r in zeilen if r["_on"]], key=lambda r: r["_t"], reverse=True)[:12]
    zuletzt_html = "".join(
        f"<tr><td>{wann(r['online'])}</td>"
        f"<td><i class=punkt style=\"background:var(--c-{KURZ[r['plattform']]})\"></i>{r['plattform']}</td>"
        f"<td>{esc(r['thema'])}</td><td class=num>{fmt(r.get('aufrufe'))}</td>"
        f"<td class=num>{fmt(r.get('likes'))}</td><td class=num>{fmt(r.get('kommentare'))}</td>"
        f"<td class=num>{sek(watch([r])[1]) if r.get('watch_ms') else '–'}</td></tr>"
        for r in zuletzt) or "<tr><td colspan=7>Noch nichts veröffentlicht.</td></tr>"

    # ---- Kommentare ----
    komm = []
    for plattform, quelle in (("YouTube", yt), ("Instagram", ig)):
        for thema, v in quelle.get("videos", {}).items():
            komm += [dict(k, plattform=plattform, thema=thema) for k in v.get("zuschauer", [])]
    komm += [dict(k, plattform="TikTok") for k in tiktok_zuschauer()]

    def k_zeit(k):
        try:
            return datetime.fromisoformat(k["zeit"].replace("Z", "+00:00").replace("+0000", "+00:00"))
        except (AttributeError, ValueError):
            return datetime.min.replace(tzinfo=timezone.utc)
    komm.sort(key=k_zeit, reverse=True)
    # TikTok nennt über die Schnittstelle nur die Anzahl. Sind es mehr als abgelesene Texte, steht ein Hinweis oben.
    texte = {}
    for k in tiktok_zuschauer():
        texte[k["thema"]] = texte.get(k["thema"], 0) + 1
    fehlt = [(t, (v.get("kommentare") or 0) - texte.get(t, 0)) for t, v in tt.get("videos", {}).items()]
    neu_html = "".join(
        f'<div class="k tt neu"><div class="m"><b>{n} {"neuer Kommentar" if n == 1 else "neue Kommentare"}</b> · TikTok · {esc(t)}</div>'
        '<p>Text noch nicht abgelesen. <a href="https://www.tiktok.com/tiktokstudio/comment" target="_blank" rel="noopener">In TikTok Studio lesen ↗</a></p></div>'
        for t, n in fehlt if n > 0)
    kommentare_html = neu_html + "".join(
        f'<div class="k {KURZ[k["plattform"]]}"><div class="m"><b>{esc(k.get("name") or "")}</b> · {k["plattform"]} · '
        f'{esc(k.get("thema") or "")} · {k_zeit(k).astimezone():%d.%m. %H:%M}</div>'
        f'<p>{esc(k.get("text") or "") or "<span class=leer>(nur Bild oder Sticker)</span>"}</p></div>'
        for k in komm[:10]) or '<div class="k ig"><p class="leer">Noch keine Kommentare von Zuschauern.</p></div>'

    # ---- Quellen / Aktualität ----
    def quelle(name, stand, fehler=None, handarbeit=False):
        if not stand:
            return f'<span class="chip aus"><i></i><b>{name}</b> keine Daten</span>'
        try:
            d = datetime.fromisoformat(stand)
            if d.tzinfo is None:
                d = d.replace(tzinfo=jetzt.tzinfo)
        except ValueError:
            return ""
        minuten = (jetzt - d).total_seconds() / 60
        wie = "vor " + (f"{int(minuten)} Min." if minuten < 90 else f"{minuten / 60:.0f} Std." if minuten < 2880 else f"{minuten / 1440:.0f} Tagen")
        klasse = "" if (minuten < 150 or (handarbeit and minuten < 4320)) else " alt"
        if fehler:
            klasse = " aus"
        return f'<span class="chip{klasse}" data-t="{d.isoformat()}" data-h="{1 if handarbeit else 0}" data-f="{1 if fehler else 0}" title="{d.astimezone(jetzt.tzinfo):%d.%m.%Y %H:%M} Uhr{" · " + esc(fehler) if fehler else ""}"><i></i><b>{name}</b> {wie}</span>'
    quellen = "".join([
        quelle("YouTube", yt.get("stand"), yt.get("fehler")), quelle("TikTok", tt.get("stand"), tt.get("fehler")),
        quelle("Instagram", ig.get("stand"), ig.get("fehler")),
        (quelle("YouTube-Watchtime", yt.get("stand"), yt.get("fehler")) if (any(v.get("watch_ms") for v in yt.get("videos", {}).values()) and not yt.get("watch_fehler"))
         else quelle("YouTube-Watchtime", yt_watch.get("stand"), handarbeit=True) if yt_watch.get("stand") else ""),
        quelle("TikTok-Watchtime", tt_watch.get("stand"), handarbeit=True) if tt_watch.get("stand") else "",
    ])
    if yt.get("watch_fehler"):
        quellen += ('<span class="chip aus"><i></i><b>YouTube-Watchtime</b> Anmeldung abgelaufen – am PC im Ordner Films '
                    '<code>python -I uebersicht\\youtube_analytics.py</code> ausführen</span>')
    stand_text = ""
    if ig.get("stand") and not ig.get("aufrufe_verfuegbar"):
        stand_text += "Instagram-Aufrufe noch ohne Berechtigung. "

    # ---- Knopf ----
    repo = os.environ.get("GITHUB_REPOSITORY")
    knopf_token = os.environ.get("KNOPF_TOKEN", "").strip()
    gh_js = "null"
    if repo and knopf_token:
        knopf_html = '<button id="erneuern" type="button">↻ Zahlen erneuern</button>'
        knopf_info = "Startet die Abfrage bei GitHub, nach ca. 3 Minuten lädt die Seite neu."
        gh_js = json.dumps({"repo": repo, "token": knopf_token})
    elif repo:
        knopf_html = (f'<a id="erneuern" href="https://github.com/{repo}/actions/workflows/zahlen.yml" '
                      'target="_blank" rel="noopener">↻ Zahlen erneuern</a>')
        knopf_info = "Der Knopf öffnet GitHub: dort „Run workflow“ tippen, nach ca. 2 Minuten neu laden."
    else:
        knopf_html = '<button id="erneuern" type="button">↻ Zahlen erneuern</button>'
        knopf_info = ""

    js = JS.replace("%%VERLAUF%%", verlauf_json).replace("%%GH%%", gh_js)
    ersatz = {"%%CSS%%": CSS, "%%JS%%": js, "%%KNOPF%%": knopf_html, "%%KNOPFINFO%%": knopf_info, "%%QUELLEN%%": quellen,
              "%%KPIS%%": kpis, "%%KARTEN%%": "".join(karten), "%%INSIGHTS%%": insights_html, "%%PLAN%%": plan_html,
              "%%STIL%%": stil_html, "%%STILHINWEIS%%": stil_hinweis, "%%TOP%%": top_html, "%%SLOTS%%": slot_zeilen,
              "%%VIDEOS%%": "".join(reihen), "%%ZULETZT%%": zuletzt_html, "%%KOMMENTARE%%": kommentare_html,
              "%%GEBAUT%%": f"{jetzt:%d.%m.%Y %H:%M} Uhr", "%%STAND%%": stand_text}
    seite = TEMPLATE
    for k, v in ersatz.items():
        seite = seite.replace(k, v)
    return seite


def main():
    zeilen = json.loads(VIDEOS.read_text(encoding="utf-8"))
    yt = json.loads(YT_CACHE.read_text(encoding="utf-8")) if YT_CACHE.exists() else {}
    if not schluessel():
        yt["fehler"] = "Kein YOUTUBE_API_KEY in my-film/.env"
        log(yt["fehler"])
    else:
        try:
            yt_alt = yt
            yt = youtube_holen(zeilen)
            YT_CACHE.write_text(json.dumps(yt, ensure_ascii=False, indent=1), encoding="utf-8")
            log(f"YouTube ok: {len(yt['videos'])} öffentliche Videos, {fmt(yt['kanal_aufrufe'])} Kanal-Aufrufe")
            if youtube_analytics.ZUGANG.exists():
                try:
                    wt = youtube_analytics.watchtime_holen()
                    for d in yt["videos"].values():
                        if d.get("id") in wt:
                            d["watch_ms"] = wt[d["id"]]["watch_ms"]
                            d["schnitt_ms"] = wt[d["id"]]["schnitt_ms"]
                    YT_CACHE.write_text(json.dumps(yt, ensure_ascii=False, indent=1), encoding="utf-8")
                    log(f"YouTube-Watchtime ok: {len(wt)} Videos")
                except Exception as e:
                    meldung = str(e)
                    for g in youtube_analytics.geheimnisse():
                        meldung = meldung.replace(g, "***")
                    log("YouTube-Watchtime Fehler: " + meldung[:200])
                    yt["watch_fehler"] = True
                    # Anmeldung abgelaufen: letzte echte Watchtime behalten, sonst springt die Gesamtzahl
                    for thema, d in yt["videos"].items():
                        a = yt_alt.get("videos", {}).get(thema, {})
                        if a.get("watch_ms") and not d.get("watch_ms"):
                            d["watch_ms"], d["schnitt_ms"] = a["watch_ms"], a.get("schnitt_ms")
                    YT_CACHE.write_text(json.dumps(yt, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as e:  # Netz weg, Kontingent voll, falscher Schlüssel …
            meldung = str(e)
            if schluessel():
                meldung = meldung.replace(schluessel(), "***")
            yt["fehler"] = meldung[:200]
            log("YouTube Fehler: " + yt["fehler"])
    tt = json.loads(TT_CACHE.read_text(encoding="utf-8")) if TT_CACHE.exists() else {}
    try:
        tt = tiktok.tiktok_holen(zeilen, zuordnen)
        for e in tiktok_eigene():  # eigene Kommentare nicht mitzählen
            v = tt["videos"].get(e["thema"])
            if v:
                v["kommentare"] = max(0, v["kommentare"] - 1)
        TT_CACHE.write_text(json.dumps(tt, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"TikTok ok: {tt['anzahl_api']} Videos, {len(tt['videos'])} zugeordnet")
    except Exception as e:
        meldung = str(e)
        for g in tiktok.geheimnisse():
            meldung = meldung.replace(g, "***")
        tt["fehler"] = meldung[:200]
        log("TikTok Fehler: " + tt["fehler"])
    ig = json.loads(IG_CACHE.read_text(encoding="utf-8")) if IG_CACHE.exists() else {}
    try:
        ig_alt = ig
        ig = instagram.instagram_holen(zeilen, zuordnen)
        n = nullen_abfangen(ig, ig_alt)
        if n:
            log(f"Instagram meldet bei {n} Videos 0 Aufrufe trotz Likes – letzte echte Zahlen behalten")
        IG_CACHE.write_text(json.dumps(ig, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"Instagram ok: {ig['anzahl_api']} Beiträge, {len(ig['videos'])} zugeordnet")
    except Exception as e:
        meldung = str(e)
        if instagram.schluessel():
            meldung = meldung.replace(instagram.schluessel(), "***")
        ig["fehler"] = meldung[:200]
        log("Instagram Fehler: " + ig["fehler"])
    AUSGABE.write_text(seite_bauen(zeilen, yt, tt, ig), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
