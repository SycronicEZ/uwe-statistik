"""Holt die YouTube-Zahlen für "Uwe löst das" und baut daraus Kanal-Uebersicht.html.

Läuft ohne Browser und ohne Claude. Der Schlüssel steht nur in my-film/.env (YOUTUBE_API_KEY).
TikTok kommt über die TikTok-API (tiktok.py, Test-App), Instagram über die Meta-API (instagram.py).
"""
import html
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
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
IG_CACHE = HIER / "instagram_zahlen.json"
YT_WATCH = HIER / "youtube_watchtime.json"  # von Claude in YouTube Studio abgelesen, bis die Analytics-API Daten hat
TT_WATCH = HIER / "tiktok_watchtime.json"
TT_EIGENE = HIER / "tiktok_eigene_kommentare.json"  # eigene TikTok-Kommentare (API listet keine Kommentare)
TT_ZUSCHAUER = HIER / "tiktok_zuschauer_kommentare.json"  # Zuschauer-Kommentare auf TikTok (von Claude abgelesen)
VERLAUF = HIER / "verlauf.json"  # ein Messpunkt pro Abruf (für das Diagramm)  # von Claude in TikTok Studio abgelesen (API liefert keine Watchtime)
KANAL_ID = "UCjd45gigqsFilwsulgQqF9A"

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

    karten = []
    punkt = {}
    for p, link in [("TikTok", "https://www.tiktok.com/tiktokstudio/content"),
                    ("YouTube", "https://studio.youtube.com/channel/UCjd45gigqsFilwsulgQqF9A/videos/short"),
                    ("Instagram", "https://business.facebook.com/latest/posts/scheduled_posts")]:
        v = [r for r in zeilen if r["plattform"] == p]
        on = [r for r in v if r["_on"]]
        plan = [r for r in v if r["status"] == "hochgeladen" and not r["_on"]]
        fehlt = len(v) - len(on) - len(plan)
        summe = lambda f: sum(int(r.get(f) or 0) for r in on)
        extra = ""
        if p == "YouTube" and yt.get("abonnenten") is not None:
            extra = f"<div><dt>Abonnenten</dt><dd>{fmt(yt['abonnenten'])}</dd></div>"
        if p == "TikTok" and tt.get("follower") is not None:
            extra = f"<div><dt>Follower</dt><dd>{fmt(tt['follower'])}</dd></div>"
        if p == "Instagram" and ig.get("follower") is not None:
            extra = f"<div><dt>Follower</dt><dd>{fmt(ig['follower'])}</dd></div>"
        auto = (p == "YouTube" and yt.get("stand")) or (p == "TikTok" and tt.get("stand") and not tt.get("fehler"))             or (p == "Instagram" and ig.get("stand") and not ig.get("fehler"))
        quelle = "automatisch" if auto else "von Claude abgelesen"
        w_ges, w_schnitt = watch(on)
        fans = {"YouTube": yt.get("abonnenten"), "TikTok": tt.get("follower"), "Instagram": ig.get("follower")}[p]
        punkt[p] = {"aufrufe": summe("aufrufe"), "follower": fans, "kommentare": summe("kommentare"), "ohne_eigene": True}
        karten.append(f"""
      <article class="card">
        <div class="head"><h3>{p}</h3><a href="{link}" target="_blank" rel="noopener">Studio öffnen</a></div>
        <div class="big">{fmt(summe('aufrufe'))}</div><div class="lbl">Aufrufe · {quelle}</div>
        <dl>
          <div><dt>Videos</dt><dd>{len(v)}</dd></div>
          <div><dt>Likes</dt><dd>{fmt(summe('likes'))}</dd></div>
          <div><dt>Online</dt><dd>{len(on)}</dd></div>
          <div><dt>Kommentare</dt><dd>{fmt(summe('kommentare'))}</dd></div>
          <div><dt>Geplant</dt><dd>{len(plan)}</dd></div>
          <div><dt>Fehlt noch</dt><dd class="{'warn' if fehlt else ''}">{fehlt}</dd></div>
          {extra}
          <div class="breit"><dt>Watchtime gesamt</dt><dd>{std(w_ges)}</dd></div>
          <div class="breit"><dt>Ø geschaut pro Aufruf</dt><dd>{sek(w_schnitt)}</dd></div>
        </dl>
      </article>""")

    # Alle drei Konten zusammen
    alle_on = [r for r in zeilen if r["_on"]]
    ges = lambda f: sum(int(r.get(f) or 0) for r in alle_on)
    fans = [x for x in (yt.get("abonnenten"), tt.get("follower"), ig.get("follower")) if x is not None]
    ges_auf = ges("aufrufe")
    w_alle, w_alle_schnitt = watch(alle_on)
    w_quellen = sorted({r["plattform"] for r in alle_on if r.get("watch_ms")})
    w_hinweis = ("nur " + " + ".join(w_quellen)) if w_quellen and len(w_quellen) < 3 else ""
    likes_quote = f"{ges('likes') / ges_auf * 100:.1f}".replace(".", ",") + " %" if ges_auf else "–"
    gesamt_html = f"""
  <section class="panel gesamt"><h2>Alle drei Konten zusammen</h2>
    <div class="kacheln">
      <div><div class="big">{fmt(ges_auf)}</div><div class="lbl">Aufrufe</div></div>
      <div><div class="big">{fmt(ges('likes'))}</div><div class="lbl">Likes</div></div>
      <div><div class="big">{fmt(ges('kommentare'))}</div><div class="lbl">Kommentare</div></div>
      <div><div class="big">{fmt(sum(fans)) if fans else '–'}</div><div class="lbl">Follower &amp; Abonnenten</div></div>
      <div><div class="big">{len(alle_on)}</div><div class="lbl">Videos online</div></div>
      <div><div class="big">{likes_quote}</div><div class="lbl">Likes pro Aufruf</div></div>
      <div><div class="big">{std(w_alle)}</div><div class="lbl">Watchtime{' · ' + w_hinweis if w_hinweis else ''}</div></div>
      <div><div class="big">{sek(w_alle_schnitt)}</div><div class="lbl">Ø geschaut pro Aufruf{' · ' + w_hinweis if w_hinweis else ''}</div></div>
    </div></section>"""

    verlauf = verlauf_merken(punkt)
    verlauf_json = json.dumps(verlauf, ensure_ascii=False).replace("</", "<\\/")
    diagramm_html = """
  <section class="panel" id="verlauf">
    <div class="vkopf"><h2>Verlauf</h2>
      <div class="tabs" role="tablist">
        <button role="tab" data-m="aufrufe" aria-selected="true">Aufrufe</button>
        <button role="tab" data-m="follower" aria-selected="false">Abonnenten &amp; Follower</button>
        <button role="tab" data-m="kommentare" aria-selected="false">Kommentare</button>
      </div></div>
    <div class="legende"><span><i style="background:var(--c-tt)"></i>TikTok</span><span><i style="background:var(--c-yt)"></i>YouTube</span><span><i style="background:var(--c-ig)"></i>Instagram</span></div>
    <div class="vbox"><svg id="vsvg" viewBox="0 0 1000 340" role="img" aria-label="Verlauf"></svg><div id="vtip" hidden></div></div>
    <p class="note" id="vnote" style="margin:6px 0 0"></p>
  </section>"""

    # Neueste Zuschauer-Kommentare (ohne eigene), alle Plattformen zusammen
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
    PL_FARBE = {"TikTok": "--c-tt", "YouTube": "--c-yt", "Instagram": "--c-ig"}
    kommentare_html = "".join(
        f"<tr><td>{k_zeit(k).astimezone():%d.%m. %H:%M}</td>"
        f"<td><i class=punkt style=\"background:var({PL_FARBE[k['plattform']]})\"></i>{k['plattform']}</td>"
        f"<td>{html.escape(k.get('thema') or '')}</td><td>{html.escape(k.get('name') or '')}</td>"
        f"<td class=ktext>{html.escape(k.get('text') or '') or '<span class=leer>(nur Bild oder Sticker)</span>'}</td></tr>"
        for k in komm[:10]) or "<tr><td colspan=5>Noch keine Kommentare von Zuschauern.</td></tr>"

    naechste = sorted([r for r in zeilen if r["status"] == "hochgeladen" and not r["_on"]], key=lambda r: r["_t"])[:6]
    naechste_html = "".join(
        f"<tr><td>{wann(r['online'])}</td><td>{r['plattform']}</td><td>{html.escape(r['thema'])}</td></tr>"
        for r in naechste) or "<tr><td colspan=3>Gerade ist nichts geplant.</td></tr>"

    zuletzt = sorted([r for r in zeilen if r["_on"]], key=lambda r: r["_t"], reverse=True)[:12]
    zuletzt_html = "".join(
        f"<tr><td>{wann(r['online'])}</td>"
        f"<td><i class=punkt style=\"background:var({PL_FARBE[r['plattform']]})\"></i>{r['plattform']}</td>"
        f"<td>{html.escape(r['thema'])}</td><td class=num>{fmt(r.get('aufrufe'))}</td>"
        f"<td class=num>{fmt(r.get('likes'))}</td><td class=num>{fmt(r.get('kommentare'))}</td>"
        f"<td class=num>{sek(watch([r])[1]) if r.get('watch_ms') else '–'}</td></tr>"
        for r in zuletzt) or "<tr><td colspan=7>Noch nichts veröffentlicht.</td></tr>"

    # Vergleich: eine Zeile pro Video, die drei Plattformen nebeneinander
    PLATT = ("TikTok", "YouTube", "Instagram")
    nach = {}
    for r in zeilen:
        nach.setdefault(r["thema"], {})[r["plattform"]] = r
    themen = sorted(nach, key=lambda t: min(x["_t"] for x in nach[t].values()))

    def zelle(r, best):
        if not r:
            return "<td class=leer>–</td>"
        if r["status"] != "hochgeladen":
            return "<td class=leer><span class=warn>fehlt noch</span></td>"
        if not r["_on"]:
            return f"<td class=leer>geplant<br><small>{wann(r['online'])}</small></td>"
        cls = " best" if best else ""
        return (f"<td class=\"zahl{cls}\"><b>{fmt(r.get('aufrufe'))}</b>"
                f"<br><small>online seit {wann(r['online'])}</small>"
                f"<br><small>{fmt(r.get('likes'))} Likes · {fmt(r.get('kommentare'))} Komm."
                + (f"<br>Ø {sek(watch([r])[1])} geschaut" if r.get("watch_ms") else "")
                + (f" · {str(r['ganz_pct']).replace('.', ',')} % ganz" if r.get("ganz_pct") is not None else "")
                + (f" · {str(r['bleiben_pct']).replace('.', ',')} % bleiben" if r.get("bleiben_pct") is not None else "") + "</small></td>")

    reihen = []
    for t in themen:
        zs = nach[t]
        online = {p: int(zs[p].get("aufrufe") or 0) for p in PLATT if p in zs and zs[p]["_on"]}
        top = max(online.values()) if len(online) > 1 else 0
        zellen = "".join(zelle(zs.get(p), top > 0 and online.get(p) == top) for p in PLATT)
        reihen.append(f"<tr><th scope=row>{html.escape(t)}</th>{zellen}</tr>")
    summen = ""
    for p in PLATT:
        on = [r for r in zeilen if r["plattform"] == p and r["_on"]]
        sm = lambda f: sum(int(r.get(f) or 0) for r in on)
        summen += (f"<td class=zahl><b>{fmt(sm('aufrufe'))}</b><br><small>{fmt(sm('likes'))} Likes · "
                   f"{fmt(sm('kommentare'))} Komm. · {len(on)} online</small></td>")
    reihen.append(f"<tr class=summe><th scope=row>Gesamt</th>{summen}</tr>")

    yt_stand = ""
    if yt.get("stand"):
        yt_stand = "YouTube-Zahlen automatisch geholt: " + datetime.fromisoformat(yt["stand"]).astimezone().strftime("%d.%m.%Y %H:%M Uhr")
    if yt.get("fehler"):
        yt_stand += f" · Letzter Versuch fehlgeschlagen: {html.escape(yt['fehler'])}"
    if yt.get("watch_fehler"):
        yt_stand += (" · <b class=warn>YouTube-Watchtime: Anmeldung abgelaufen – "
                     "am PC im Ordner Films <code>python -I uebersicht\\youtube_analytics.py</code> ausführen</b>")
    if tt.get("stand"):
        yt_stand += " · TikTok-Zahlen automatisch geholt: " + datetime.fromisoformat(tt["stand"]).astimezone().strftime("%d.%m.%Y %H:%M Uhr")
    if yt_watch.get("stand"):
        yt_stand += " · YouTube-Watchtime von Claude abgelesen: " + datetime.fromisoformat(yt_watch["stand"]).strftime("%d.%m.%Y %H:%M Uhr")
    if tt_watch.get("stand"):
        yt_stand += " · TikTok-Watchtime von Claude abgelesen: " + datetime.fromisoformat(tt_watch["stand"]).strftime("%d.%m.%Y %H:%M Uhr")
    if tt.get("fehler"):
        yt_stand += f" · TikTok: {html.escape(tt['fehler'])}"
    if ig.get("stand"):
        yt_stand += " · Instagram-Zahlen automatisch geholt: " + datetime.fromisoformat(ig["stand"]).astimezone().strftime("%d.%m.%Y %H:%M Uhr")
        if not ig.get("aufrufe_verfuegbar"):
            yt_stand += " (Instagram-Aufrufe noch ohne Berechtigung)"
    if ig.get("fehler"):
        yt_stand += f" · Instagram: {html.escape(ig['fehler'])}"

    repo = os.environ.get("GITHUB_REPOSITORY")
    knopf_token = os.environ.get("KNOPF_TOKEN", "").strip()
    knopf_js = "null"
    if repo and knopf_token:
        # Knopf startet den Ablauf direkt. Der Schlüssel darf nur diesen Ablauf starten und steht nur
        # in der mit dem Seiten-Passwort verschlüsselten Seite (staticrypt), nie offen im Netz.
        knopf_html = '<button id="erneuern" type="button">Zahlen jetzt erneuern</button>'
        knopf_info = "Startet die Abfrage bei GitHub, nach ca. 3 Minuten lädt die Seite neu."
        knopf_js = json.dumps({"repo": repo, "token": knopf_token})
    elif repo:  # bei GitHub ohne Schlüssel: Knopf öffnet die GitHub-Seite
        knopf_html = (f'<a id="erneuern" href="https://github.com/{repo}/actions/workflows/zahlen.yml" '
                      'target="_blank" rel="noopener">Zahlen jetzt erneuern</a>')
        knopf_info = "Öffnet GitHub: dort „Run workflow“ tippen, nach ca. 2 Minuten neu laden."
    else:
        knopf_html = '<button id="erneuern" type="button">Zahlen jetzt erneuern</button>'
        knopf_info = ""

    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Uwe löst das – Kanal-Übersicht</title>
<style>
  :root {{ --bg:#faf9f5; --panel:#fff; --fg:#1f1e1d; --muted:#6b6a66; --line:#e6e3da; --ok:#2f7d4a; --warn:#b35c00; --accent:#c96442; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg:#1f1e1d; --panel:#2a2927; --fg:#f2f0ea; --muted:#a8a59d; --line:#3d3b37; --ok:#6cc08b; --warn:#f0a04b; }} }}
  body {{ margin:0; background:var(--bg); color:var(--fg); font:15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }}
  main {{ max-width:1100px; margin:0 auto; padding:24px 16px 48px; display:flex; flex-direction:column; gap:24px; }}
  h1 {{ font:400 30px/1.2 Georgia, serif; margin:0; }}
  .note {{ color:var(--muted); font-size:13px; margin:4px 0 0; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:16px; }}
  .card, .panel {{ background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:18px; }}
  .head {{ display:flex; justify-content:space-between; align-items:baseline; }}
  .head h3 {{ margin:0; font-size:18px; }} .head a {{ color:var(--muted); font-size:13px; }}
  .big {{ font:400 32px/1.1 Georgia, serif; margin-top:10px; font-variant-numeric:tabular-nums; }}
  .lbl {{ color:var(--muted); font-size:12px; margin-bottom:10px; }}
  dl {{ display:grid; grid-template-columns:1fr 1fr; gap:4px 16px; margin:0; }}
  dl div {{ display:flex; justify-content:space-between; }} dt {{ color:var(--muted); }} dd {{ margin:0; font-weight:600; font-variant-numeric:tabular-nums; }}
  .warn {{ color:var(--warn); }}
  .kopf {{ display:flex; justify-content:space-between; align-items:flex-start; gap:16px; flex-wrap:wrap; }}
  #erneuern {{ display:inline-block; text-decoration:none; font:600 15px system-ui, sans-serif; padding:10px 18px; border-radius:8px; border:none; background:var(--accent); color:#fff; cursor:pointer; }}
  #erneuern:disabled {{ opacity:.6; cursor:wait; }}
  #erneuern-info {{ color:var(--muted); font-size:13px; margin-top:6px; text-align:right; }}
  h2 {{ font-size:18px; margin:0 0 10px; }}
  dl div.breit {{ grid-column:1/-1; }} dd {{ white-space:nowrap; }}
  .kacheln {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:16px; }}
  .gesamt .big {{ margin-top:0; }} .gesamt .lbl {{ margin-bottom:0; }}
  .wrap {{ overflow-x:auto; }}
  table {{ width:100%; border-collapse:collapse; font-variant-numeric:tabular-nums; }}
  th {{ text-align:left; color:var(--muted); font-size:12px; font-weight:600; border-bottom:1px solid var(--line); padding:6px 8px; white-space:nowrap; }}
  .kommentare td.ktext {{ white-space:normal; min-width:220px; }} .kommentare .leer {{ color:var(--muted); }} i.punkt {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; }}
  td {{ border-bottom:1px solid var(--line); padding:6px 8px; white-space:nowrap; }} .num {{ text-align:right; }}
  .pill {{ display:inline-block; padding:0 8px; border-radius:99px; font-size:12px; border:1px solid var(--line); }}
  .pill.on {{ color:var(--ok); border-color:var(--ok); }} .pill.plan {{ color:var(--muted); }} .pill.miss {{ color:var(--warn); border-color:var(--warn); }}
  .vergleich th, .vergleich td {{ padding:8px 10px; vertical-align:top; }}
  .vergleich thead th {{ font-size:14px; color:var(--fg); text-align:right; }}
  .vergleich thead th:first-child, .vergleich tbody th {{ text-align:left; }}
  .vergleich tbody th {{ font-weight:600; font-size:15px; color:var(--fg); border-bottom:1px solid var(--line); white-space:nowrap; }}
  .vergleich td {{ text-align:right; }} .vergleich b {{ font-size:17px; }}
  .vergleich small {{ color:var(--muted); font-size:12px; }}
  .vergleich td.leer {{ color:var(--muted); font-size:13px; }}
  .vergleich td.best {{ background:color-mix(in srgb, var(--ok) 12%, transparent); }}
  .vergleich td.best b {{ color:var(--ok); }}
  .vergleich tr.summe th, .vergleich tr.summe td {{ border-top:2px solid var(--fg); border-bottom:none; }}
  :root {{ --c-tt:#257de0; --c-yt:#f47230; --c-ig:#00b894; --grid:#ece9e1; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --c-tt:#338ced; --c-yt:#e76624; --c-ig:#00a888; --grid:#3a3834; }} }}
  .vkopf {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; }}
  .vkopf h2 {{ margin:0; }}
  .tabs {{ display:flex; gap:4px; background:var(--bg); border:1px solid var(--line); border-radius:8px; padding:3px; }}
  .tabs button {{ font:600 13px system-ui, sans-serif; border:0; background:transparent; color:var(--muted); padding:6px 12px; border-radius:6px; cursor:pointer; }}
  .tabs button[aria-selected="true"] {{ background:var(--panel); color:var(--fg); box-shadow:0 1px 2px rgba(0,0,0,.12); }}
  .legende {{ display:flex; gap:16px; margin:12px 0 4px; font-size:13px; color:var(--muted); }}
  .legende i {{ display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; vertical-align:-1px; }}
  .vbox {{ position:relative; }}
  #vsvg {{ width:100%; height:auto; display:block; overflow:visible; }}
  #vsvg text {{ fill:var(--muted); font:12px system-ui, sans-serif; }}
  #vsvg text.wert {{ fill:var(--fg); font-weight:600; }}
  #vtip {{ position:absolute; pointer-events:none; background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:8px 10px; font-size:13px; box-shadow:0 4px 12px rgba(0,0,0,.12); white-space:nowrap; }}
  #vtip b {{ display:block; margin-bottom:4px; }} #vtip i {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; }}
  #vtip span {{ display:flex; justify-content:space-between; gap:14px; }}
</style></head>
<body><main>
  <header>
    <div class="kopf">
      <h1>Uwe löst das – Kanal-Übersicht</h1>
      <div>{knopf_html}<div id="erneuern-info">{knopf_info}</div></div>
    </div>
    <p class="note">Seite gebaut: {jetzt:%d.%m.%Y %H:%M} Uhr · {yt_stand}</p>
    <p class="note">Alle Zahlen kommen automatisch über die offiziellen Schnittstellen. Die Seite lädt sich alle 10 Minuten neu.</p>
  </header>
  <section class="cards">{''.join(karten)}</section>{gesamt_html}{diagramm_html}
  <section class="panel"><h2>Als Nächstes geht online</h2><div class="wrap"><table>
    <thead><tr><th>Wann</th><th>Plattform</th><th>Video</th></tr></thead><tbody>{naechste_html}</tbody></table></div></section>
  <section class="panel"><h2>Zuletzt veröffentlicht</h2>
    <p class="note" style="margin:0 0 10px">Die 12 neuesten Veröffentlichungen, neueste oben.</p>
    <div class="wrap"><table><thead><tr><th>Veröffentlicht</th><th>Plattform</th><th>Video</th><th class=num>Aufrufe</th><th class=num>Likes</th><th class=num>Komm.</th><th class=num>Ø geschaut</th></tr></thead>
    <tbody>{zuletzt_html}</tbody></table></div></section>
  <section class="panel"><h2>Videos im Vergleich</h2>
    <p class="note" style="margin:0 0 10px">Große Zahl = Aufrufe. Grün = auf dieser Plattform lief das Video am besten.</p>
    <div class="wrap"><table class="vergleich"><thead><tr><th>Video</th><th>TikTok</th><th>YouTube</th><th>Instagram</th></tr></thead>
    <tbody>{''.join(reihen)}</tbody></table></div></section>
  <section class="panel"><h2>Neueste Kommentare von Zuschauern</h2>
    <p class="note" style="margin:0 0 10px">Die 10 neuesten, ohne Kommentare von @uweloestdas selbst. TikTok gibt Kommentare nicht über die Schnittstelle heraus, die liest Claude im TikTok Studio ab.</p>
    <div class="wrap"><table class="kommentare"><thead><tr><th>Wann</th><th>Plattform</th><th>Video</th><th>Von</th><th>Kommentar</th></tr></thead>
    <tbody>{kommentare_html}</tbody></table></div></section>
</main>
<script>
  const VERLAUF = {verlauf_json};
  (() => {{
    const P = [["TikTok", "--c-tt"], ["YouTube", "--c-yt"], ["Instagram", "--c-ig"]];
    const svg = document.getElementById("vsvg"), tip = document.getElementById("vtip"), note = document.getElementById("vnote");
    const W = 1000, H = 340, L = 64, R = 150, T = 14, B = 34;
    const zahl = n => n == null ? "–" : Math.round(n).toLocaleString("de-DE");
    const datum = d => d.toLocaleString("de-DE", {{ weekday: "short", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" }});
    const NS = "http://www.w3.org/2000/svg";
    const el = (n, a, txt) => {{ const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; svg.appendChild(e); return e; }};
    const farbe = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
    function schritt(max) {{ const roh = max / 4, p = 10 ** Math.floor(Math.log10(roh || 1)); return [1, 2, 2.5, 5, 10].map(f => f * p).find(s => s >= roh) || p; }}
    let metrik = "aufrufe";
    function zeichnen() {{
      svg.textContent = ""; tip.hidden = true;
      const pkt = VERLAUF.map(v => ({{ t: new Date(v.t), w: P.map(([p]) => v[p] ? v[p][metrik] : null) }}));
      const t0 = +pkt[0].t, t1 = +pkt[pkt.length - 1].t, span = Math.max(t1 - t0, 3600e3);
      const max = Math.max(1, ...pkt.flatMap(p => p.w.filter(x => x != null)));
      const st = schritt(max), top = Math.ceil(max * 1.05 / st) * st || st;
      const x = t => L + (pkt.length < 2 ? (W - L - R) / 2 : (t - t0) / span * (W - L - R));
      const y = v => T + (1 - v / top) * (H - T - B);
      for (let v = 0; v <= top + 1e-9; v += st) {{
        el("line", {{ x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: farbe("--grid"), "stroke-width": 1 }});
        el("text", {{ x: L - 8, y: y(v) + 4, "text-anchor": "end" }}, zahl(v));
      }}
      const ticks = Math.min(6, pkt.length);
      for (let i = 0; i < ticks; i++) {{
        const t = pkt.length < 2 ? t0 : t0 + span * i / Math.max(ticks - 1, 1);
        el("text", {{ x: x(t), y: H - 10, "text-anchor": ticks < 2 ? "middle" : i === 0 ? "start" : i === ticks - 1 ? "end" : "middle" }},
          new Date(t).toLocaleString("de-DE", {{ day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" }}));
      }}
      const enden = [];
      P.forEach(([name, cv], i) => {{
        const reihe = pkt.filter(p => p.w[i] != null);
        if (!reihe.length) return;
        const c = farbe(cv);
        if (reihe.length > 1) el("path", {{ d: reihe.map((p, k) => (k ? "L" : "M") + x(+p.t) + "," + y(p.w[i])).join(""), fill: "none", stroke: c, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }});
        const last = reihe[reihe.length - 1];
        if (reihe.length < 30) reihe.forEach(p => el("circle", {{ cx: x(+p.t), cy: y(p.w[i]), r: 4, fill: c, stroke: farbe("--panel"), "stroke-width": 2 }}));
        enden.push({{ name, c, wert: last.w[i], ly: y(last.w[i]), lx: x(+last.t) }});
      }});
      enden.sort((a, b) => a.ly - b.ly);  // Beschriftungen am Linienende, nicht überlappend
      for (let k = 1; k < enden.length; k++) enden[k].ly = Math.max(enden[k].ly, enden[k - 1].ly + 18);
      enden.forEach(e => {{
        el("circle", {{ cx: e.lx + 14, cy: e.ly, r: 4, fill: e.c }});
        const w = el("text", {{ x: e.lx + 24, y: e.ly + 4, class: "wert" }}, zahl(e.wert));
        el("text", {{ x: e.lx + 24 + w.getBBox().width + 6, y: e.ly + 4 }}, e.name);
      }});
      const linie = el("line", {{ y1: T, y2: H - B, stroke: farbe("--muted"), "stroke-width": 1, "stroke-dasharray": "3 3", visibility: "hidden" }});
      const flaeche = el("rect", {{ x: L - 20, y: 0, width: W - L - R + 40, height: H, fill: "transparent" }});
      const zeigen = ev => {{
        const r = svg.getBoundingClientRect(), mx = (ev.clientX - r.left) / r.width * W;
        let best = pkt[0]; for (const p of pkt) if (Math.abs(x(+p.t) - mx) < Math.abs(x(+best.t) - mx)) best = p;
        const bx = x(+best.t); linie.setAttribute("x1", bx); linie.setAttribute("x2", bx); linie.setAttribute("visibility", "visible");
        tip.innerHTML = "<b>" + datum(best.t) + "</b>" + P.map(([n, cv], i) => "<span><span><i style='background:var(" + cv + ")'></i>" + n + "</span><strong>" + zahl(best.w[i]) + "</strong></span>").join("");
        tip.hidden = false;
        const px = bx / W * r.width, links = px > r.width * 0.6;
        tip.style.left = (links ? px - tip.offsetWidth - 12 : px + 12) + "px"; tip.style.top = "10px";
      }};
      flaeche.addEventListener("pointermove", zeigen);
      flaeche.addEventListener("pointerleave", () => {{ tip.hidden = true; linie.setAttribute("visibility", "hidden"); }});
      const tage = (t1 - t0) / 864e5;
      note.textContent = pkt.length < 2 ? "Der Verlauf startet gerade: Ab jetzt kommt bei jedem Abruf (stündlich) ein Punkt dazu."
        : pkt.length + " Messpunkte seit " + datum(pkt[0].t) + (tage < 1 ? " · füllt sich stündlich weiter" : "");
    }}
    document.querySelectorAll(".tabs button").forEach(b => b.addEventListener("click", () => {{
      document.querySelectorAll(".tabs button").forEach(o => o.setAttribute("aria-selected", o === b));
      metrik = b.dataset.m; zeichnen();
    }}));
    zeichnen();
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", zeichnen);
  }})();
  // Selbst neu laden: alle 10 Minuten und sobald man zur Seite zurückkommt (Handy-Tabs pausieren Timer).
  // Mit ?t=… an der Adresse, damit weder Browser noch GitHub-Cache eine alte Fassung liefern.
  const geladen = Date.now();
  const frisch = () => location.replace(location.pathname + "?t=" + Date.now() + location.hash);
  const vielleichtFrisch = () => {{ if (document.visibilityState === "visible" && Date.now() - geladen > 10 * 60e3) frisch(); }};
  setInterval(vielleichtFrisch, 60e3);
  document.addEventListener("visibilitychange", vielleichtFrisch);
  window.addEventListener("focus", vielleichtFrisch);
  window.addEventListener("pageshow", e => {{ if (e.persisted) vielleichtFrisch(); }});
  const knopf = document.getElementById("erneuern");
  const info = document.getElementById("erneuern-info");
  const gh = {knopf_js};
  if (knopf.tagName === "BUTTON" && gh) knopf.addEventListener("click", async () => {{
    knopf.disabled = true;
    knopf.textContent = "Wird gestartet …";
    try {{
      const r = await fetch("https://api.github.com/repos/" + gh.repo + "/actions/workflows/zahlen.yml/dispatches", {{
        method: "POST",
        headers: {{ "Authorization": "Bearer " + gh.token, "Accept": "application/vnd.github+json" }},
        body: JSON.stringify({{ ref: "main" }})
      }});
      if (r.status !== 204) throw new Error("GitHub antwortet " + r.status + (r.status === 401 ? " (Schlüssel abgelaufen?)" : ""));
      let rest = 180;
      const tick = () => {{
        knopf.textContent = "Läuft … " + Math.floor(rest / 60) + ":" + String(rest % 60).padStart(2, "0");
        info.textContent = "Die neuen Zahlen werden geholt. Die Seite lädt danach von selbst neu.";
        if (rest-- <= 0) frisch(); else setTimeout(tick, 1000);
      }};
      tick();
    }} catch (e) {{
      knopf.disabled = false;
      knopf.textContent = "Zahlen jetzt erneuern";
      info.textContent = "Hat nicht geklappt: " + (e.message || e);
    }}
  }});
  else if (knopf.tagName === "BUTTON") knopf.addEventListener("click", async () => {{
    knopf.disabled = true;
    knopf.textContent = "Wird erneuert …";
    info.textContent = "Das dauert ein paar Sekunden.";
    try {{
      const r = await fetch("/aktualisieren", {{ method: "POST" }});
      const t = await r.text();
      if (!r.ok) throw new Error(t);
      location.reload();
    }} catch (e) {{
      knopf.disabled = false;
      knopf.textContent = "Zahlen jetzt erneuern";
      info.textContent = location.protocol === "file:"
        ? "Geht nur über http://localhost:8080 (nicht als Datei geöffnet)."
        : "Hat nicht geklappt: " + (e.message || e);
    }}
  }});
</script>
</body></html>
"""


def main():
    zeilen = json.loads(VIDEOS.read_text(encoding="utf-8"))
    yt = json.loads(YT_CACHE.read_text(encoding="utf-8")) if YT_CACHE.exists() else {}
    if not schluessel():
        yt["fehler"] = "Kein YOUTUBE_API_KEY in my-film/.env"
        log(yt["fehler"])
    else:
        try:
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
