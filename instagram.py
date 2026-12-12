"""Instagram-Zahlen über die offizielle Meta-API (App "Uwe Statistik", Systemnutzer-Schlüssel ohne Ablauf).

Schlüssel: INSTAGRAM_ACCESS_TOKEN in my-film/.env. Aufrufe (views) brauchen zusätzlich die
Berechtigung instagram_manage_insights; fehlt sie, bleiben Aufrufe leer und Likes/Kommentare kommen trotzdem.
"""
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import tiktok  # für env()

IG_ID = "17841442283485654"  # @uweloestdas
NAME = "uweloestdas"
BASIS = "https://graph.facebook.com/v23.0/"


def schluessel():
    return tiktok.env("INSTAGRAM_ACCESS_TOKEN")


def _get(pfad, **params):
    params["access_token"] = schluessel()
    with urllib.request.urlopen(BASIS + pfad + "?" + urllib.parse.urlencode(params), timeout=30) as r:
        return json.load(r)


def _insights(media_id):
    """Aufrufe + Watchtime (Millisekunden) eines Reels; bei Fehler None-Werte."""
    try:
        d = _get(media_id + "/insights", metric="views,ig_reels_avg_watch_time,ig_reels_video_view_total_time")
        w = {i["name"]: int(i["values"][0]["value"]) for i in d["data"]}
    except (urllib.error.HTTPError, KeyError, IndexError, ValueError):
        try:  # z. B. kein Reel -> nur Aufrufe
            d = _get(media_id + "/insights", metric="views")
            w = {"views": int(d["data"][0]["values"][0]["value"])}
        except (urllib.error.HTTPError, KeyError, IndexError, ValueError):
            w = {}
    return w.get("views"), w.get("ig_reels_avg_watch_time"), w.get("ig_reels_video_view_total_time")


def _kommentare(media_id):
    """Alle Kommentare und Antworten eines Beitrags: [{name, text, zeit}, …] (bei Fehler leer)."""
    try:
        d = _get(media_id + "/comments", fields="username,text,timestamp,replies{username,text,timestamp}", limit=50)
    except urllib.error.HTTPError:
        return []
    liste = []
    for c in d.get("data", []):
        for x in [c] + c.get("replies", {}).get("data", []):
            liste.append({"name": x.get("username", ""), "text": x.get("text", ""), "zeit": x.get("timestamp")})
    return liste


def instagram_holen(zeilen, thema_aus):
    if not schluessel():
        raise RuntimeError("Kein INSTAGRAM_ACCESS_TOKEN in my-film/.env")
    profil = _get(IG_ID, fields="followers_count,media_count")
    alle, url = [], None
    seite = _get(IG_ID + "/media", fields="id,caption,timestamp,like_count,comments_count", limit=50)
    for _ in range(10):
        alle += seite.get("data", [])
        url = seite.get("paging", {}).get("next")
        if not url:
            break
        with urllib.request.urlopen(url, timeout=30) as r:
            seite = json.load(r)

    plan = [(datetime.fromisoformat(r["online"]).timestamp(), r["thema"]) for r in zeilen if r["plattform"] == "Instagram"]
    videos, insights_ok = {}, False
    for m in alle:
        zeit = datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").timestamp()
        thema = thema_aus(m.get("caption") or "")
        if not thema and plan:
            abstand, kandidat = min((abs(t - zeit), th) for t, th in plan)
            thema = kandidat if abstand < 3 * 3600 else None
        if not thema:
            continue
        alle_k = _kommentare(m["id"]) if m.get("comments_count") else []
        eigene = [k["zeit"] for k in alle_k if k["name"] == NAME]
        aufrufe, schnitt_ms, gesamt_ms = _insights(m["id"])
        insights_ok = insights_ok or aufrufe is not None
        videos[thema] = {
            "aufrufe": aufrufe,
            "schnitt_ms": schnitt_ms,
            "watch_ms": gesamt_ms,
            "likes": int(m.get("like_count") or 0),
            "kommentare": max(0, int(m.get("comments_count") or 0) - len(eigene)),  # ohne eigene
            "eigene_zeiten": eigene,
            "zuschauer": [k for k in alle_k if k["name"] != NAME],
            "veroeffentlicht": m["timestamp"],
        }
    return {
        "stand": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "follower": profil.get("followers_count"),
        "anzahl_api": len(alle),
        "aufrufe_verfuegbar": insights_ok,
        "videos": videos,
    }
