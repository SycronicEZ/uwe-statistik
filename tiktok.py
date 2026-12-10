"""TikTok-Zahlen über die offizielle API (Test-App "Statistik", Sandbox).

Einmalig: tiktok_anmelden.py ausführen -> TikTok fragt nach Erlaubnis -> Zugang landet in my-film/tiktok_zugang.json.
Danach erneuert zahlen_holen.py den Zugang selbst (gilt laut TikTok rund ein Jahr).
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parent
ENV = HIER.parent / "my-film" / ".env"
# Zugänge: lokal in my-film/, bei GitHub in einem Ordner aus ZUGANG_ORDNER
ZUGANG_ORDNER = Path(os.environ.get("ZUGANG_ORDNER") or HIER.parent / "my-film")
ZUGANG = ZUGANG_ORDNER / "tiktok_zugang.json"
REDIRECT = "http://localhost:8765/callback"
SCOPES = "user.info.basic,user.info.stats,video.list"


def env(name):
    """Erst Umgebungsvariable (GitHub-Secret), sonst my-film/.env."""
    if os.environ.get(name):
        return os.environ[name].strip()
    if not ENV.exists():
        return None
    for zeile in ENV.read_text(encoding="utf-8").splitlines():
        if zeile.strip().startswith(name + "="):
            return zeile.split("=", 1)[1].strip().strip('"').strip("'") or None
    return None


def geheimnisse():
    """Alles, was nie in Logs/Seiten auftauchen darf."""
    g = [env("TIKTOK_CLIENT_SECRET"), env("TIKTOK_CLIENT_KEY")]
    if ZUGANG.exists():
        z = json.loads(ZUGANG.read_text(encoding="utf-8"))
        g += [z.get("access_token"), z.get("refresh_token")]
    return [x for x in g if x]


def _post_form(url, daten):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(daten).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def token_speichern(antwort):
    if "access_token" not in antwort:
        raise RuntimeError("TikTok-Anmeldung abgelehnt: " + str(antwort.get("error_description") or antwort.get("error") or antwort)[:150])
    jetzt = time.time()
    z = {
        "access_token": antwort["access_token"],
        "refresh_token": antwort["refresh_token"],
        "laeuft_ab": jetzt + int(antwort.get("expires_in", 86400)) - 300,
        "refresh_laeuft_ab": jetzt + int(antwort.get("refresh_expires_in", 31536000)),
        "scope": antwort.get("scope"),
    }
    ZUGANG.write_text(json.dumps(z, indent=1), encoding="utf-8")
    return z


def code_eintauschen(code, verifier):
    return token_speichern(_post_form("https://open.tiktokapis.com/v2/oauth/token/", {
        "client_key": env("TIKTOK_CLIENT_KEY"), "client_secret": env("TIKTOK_CLIENT_SECRET"),
        "code": code, "grant_type": "authorization_code", "redirect_uri": REDIRECT, "code_verifier": verifier,
    }))


def zugang():
    if not ZUGANG.exists():
        raise RuntimeError("TikTok noch nicht verbunden (tiktok_anmelden.py einmal ausführen)")
    z = json.loads(ZUGANG.read_text(encoding="utf-8"))
    if time.time() < z["laeuft_ab"]:
        return z["access_token"]
    if time.time() > z.get("refresh_laeuft_ab", 0):
        raise RuntimeError("TikTok-Zugang abgelaufen (tiktok_anmelden.py erneut ausführen)")
    z = token_speichern(_post_form("https://open.tiktokapis.com/v2/oauth/token/", {
        "client_key": env("TIKTOK_CLIENT_KEY"), "client_secret": env("TIKTOK_CLIENT_SECRET"),
        "grant_type": "refresh_token", "refresh_token": z["refresh_token"],
    }))
    return z["access_token"]


def _api(methode, pfad, felder, body=None):
    url = "https://open.tiktokapis.com/v2/" + pfad + "?fields=" + felder
    req = urllib.request.Request(url, method=methode, headers={"Authorization": "Bearer " + zugang(),
                                                               "Content-Type": "application/json"},
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=30) as r:
        antwort = json.load(r)
    fehler = antwort.get("error", {})
    if fehler.get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok: {fehler.get('code')} {fehler.get('message', '')}"[:150])
    return antwort.get("data", {})


def tiktok_holen(zeilen, thema_aus):
    """zeilen = videos.json; thema_aus = Hashtag-Erkennung aus zahlen_holen.py."""
    nutzer = _api("GET", "user/info/", "follower_count,likes_count,video_count").get("user", {})
    alle, cursor = [], None
    for _ in range(10):
        body = {"max_count": 20}
        if cursor:
            body["cursor"] = cursor
        d = _api("POST", "video/list/", "id,title,video_description,create_time,view_count,like_count,comment_count", body)
        alle += d.get("videos", [])
        if not d.get("has_more"):
            break
        cursor = d.get("cursor")

    # Fallback: Thema über die geplante Uhrzeit in videos.json finden (± 3 Stunden)
    plan = [(datetime.fromisoformat(r["online"]).timestamp(), r["thema"]) for r in zeilen if r["plattform"] == "TikTok"]
    videos = {}
    for v in alle:
        text = (v.get("video_description") or "") + " " + (v.get("title") or "")
        thema = thema_aus(text)
        if not thema and plan:
            abstand, kandidat = min((abs(t - v.get("create_time", 0)), th) for t, th in plan)
            thema = kandidat if abstand < 3 * 3600 else None
        if not thema:
            continue
        videos[thema] = {
            "aufrufe": int(v.get("view_count") or 0),
            "likes": int(v.get("like_count") or 0),
            "kommentare": int(v.get("comment_count") or 0),
            "veroeffentlicht": datetime.fromtimestamp(v.get("create_time", 0), timezone.utc).isoformat(),
        }
    return {
        "stand": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "follower": nutzer.get("follower_count"),
        "likes_gesamt": nutzer.get("likes_count"),
        "anzahl_api": len(alle),
        "videos": videos,
    }
