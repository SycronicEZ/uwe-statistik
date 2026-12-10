"""YouTube-Watchtime über die offizielle YouTube Analytics API.

Einmalig anmelden:  python -I youtube_analytics.py
  -> Browser öffnet sich, Google fragt nach Erlaubnis (nur Lesen der Statistik),
     danach liegt der Zugang in my-film/youtube_zugang.json und zahlen_holen.py nutzt ihn selbst.
Schlüssel YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET stehen nur in my-film/.env.
"""
import base64
import hashlib
import http.server
import json
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import date
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
import tiktok  # noqa: E402  (für env())

ZUGANG = tiktok.ZUGANG_ORDNER / "youtube_zugang.json"
PORT = 8766
REDIRECT = f"http://127.0.0.1:{PORT}/"
SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def geheimnisse():
    g = [tiktok.env("YOUTUBE_CLIENT_ID"), tiktok.env("YOUTUBE_CLIENT_SECRET")]
    if ZUGANG.exists():
        z = json.loads(ZUGANG.read_text(encoding="utf-8"))
        g += [z.get("access_token"), z.get("refresh_token")]
    return [x for x in g if x]


def _post(daten):
    req = urllib.request.Request(TOKEN_URL, data=urllib.parse.urlencode(daten).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def _speichern(antwort, alter_refresh=None):
    z = {
        "access_token": antwort["access_token"],
        "refresh_token": antwort.get("refresh_token") or alter_refresh,
        "laeuft_ab": time.time() + int(antwort.get("expires_in", 3600)) - 120,
    }
    ZUGANG.write_text(json.dumps(z, indent=1), encoding="utf-8")
    return z


def zugang():
    if not ZUGANG.exists():
        raise RuntimeError("YouTube-Watchtime noch nicht verbunden (youtube_analytics.py einmal ausführen)")
    z = json.loads(ZUGANG.read_text(encoding="utf-8"))
    if time.time() < z["laeuft_ab"]:
        return z["access_token"]
    try:
        antwort = _post({"client_id": tiktok.env("YOUTUBE_CLIENT_ID"), "client_secret": tiktok.env("YOUTUBE_CLIENT_SECRET"),
                         "grant_type": "refresh_token", "refresh_token": z["refresh_token"]})
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"YouTube-Zugang abgelaufen ({e.code}) – youtube_analytics.py erneut ausführen")
    return _speichern(antwort, z["refresh_token"])["access_token"]


def watchtime_holen(seit="2026-11-01"):
    """{videoId: {"aufrufe", "watch_ms", "schnitt_ms"}} – Analytics-Daten hängen 1–2 Tage hinterher."""
    params = {"ids": "channel==MINE", "startDate": seit, "endDate": date.today().isoformat(),
              "metrics": "views,estimatedMinutesWatched,averageViewDuration",
              "dimensions": "video", "sort": "-views", "maxResults": 200}
    req = urllib.request.Request("https://youtubeanalytics.googleapis.com/v2/reports?" + urllib.parse.urlencode(params),
                                 headers={"Authorization": "Bearer " + zugang()})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    return {vid: {"aufrufe": int(v), "watch_ms": int(float(minuten) * 60_000), "schnitt_ms": int(float(sek) * 1000)}
            for vid, v, minuten, sek in d.get("rows", [])}


# ---------- einmalige Anmeldung ----------
ergebnis = {}


class Antwort(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if not q:
            self.send_response(404)
            self.end_headers()
            return
        ergebnis.update({k: v[0] for k, v in q.items()})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        text = "Fertig! Du kannst dieses Fenster schließen." if "code" in q else "Das hat nicht geklappt. Bitte Claude Bescheid sagen."
        self.wfile.write(f"<html><body style='font:20px sans-serif;padding:40px'>{text}</body></html>".encode("utf-8"))

    def log_message(self, *a):
        pass


def _git(*args):
    import subprocess
    return subprocess.run(["git", *args], cwd=HIER, capture_output=True, text=True)


def anmelden():
    mit_github = (HIER / ".git").exists() and (HIER / "zustand.enc").exists()
    if mit_github:  # erst den neuesten Stand von GitHub holen (z. B. den TikTok-Zugang)
        import cloud
        _git("pull", "-q", "--rebase")
        cloud.auf()
    cid, csec = tiktok.env("YOUTUBE_CLIENT_ID"), tiktok.env("YOUTUBE_CLIENT_SECRET")
    if not cid or not csec:
        print("YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET fehlen in my-film/.env")
        return 1
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPE,
        "access_type": "offline", "prompt": "consent", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})
    server = http.server.HTTPServer(("127.0.0.1", PORT), Antwort)
    server.timeout = 600
    print("Browser öffnet sich – bitte bei Google den Kanal wählen und erlauben …")
    webbrowser.open(url)
    for _ in range(20):
        server.handle_request()
        if "code" in ergebnis or "error" in ergebnis:
            break
    server.server_close()
    if ergebnis.get("state") != state or "code" not in ergebnis:
        print("Google hat keine Erlaubnis zurückgegeben:", ergebnis.get("error"))
        return 1
    _speichern(_post({"client_id": cid, "client_secret": csec, "code": ergebnis["code"], "grant_type": "authorization_code",
                      "redirect_uri": REDIRECT, "code_verifier": verifier}))
    n = len(watchtime_holen())
    print(f"YouTube-Watchtime verbunden ({n} Videos mit Daten).")
    if mit_github:  # neuen Zugang verschlüsselt zu GitHub schicken
        cloud.zu()
        _git("add", "zustand.enc")
        _git("commit", "-q", "-m", "YouTube-Anmeldung erneuert")
        r = _git("push", "-q")
        print("Zu GitHub geschickt." if r.returncode == 0 else "Hochladen zu GitHub fehlgeschlagen – bitte Claude Bescheid sagen.")
    return 0


if __name__ == "__main__":
    sys.exit(anmelden())
