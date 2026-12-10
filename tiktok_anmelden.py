"""Einmalig ausführen: verbindet die Kanal-Übersicht mit deinem TikTok-Konto.

Öffnet den Browser, TikTok fragt nach Erlaubnis, danach ist alles gespeichert.
"""
import hashlib
import http.server
import secrets
import sys
import urllib.parse
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tiktok  # noqa: E402

ergebnis = {}


class Antwort(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if not urllib.parse.urlparse(self.path).path.startswith("/callback"):
            self.send_response(404)
            self.end_headers()
            return
        ergebnis.update({k: v[0] for k, v in q.items()})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        ok = "code" in q
        text = "Fertig! Du kannst dieses Fenster schließen." if ok else "Das hat nicht geklappt. Bitte Claude Bescheid sagen."
        self.wfile.write(f"<html><body style='font:20px sans-serif;padding:40px'>{text}</body></html>".encode("utf-8"))

    def log_message(self, *a):
        pass


def main():
    if not tiktok.env("TIKTOK_CLIENT_KEY") or not tiktok.env("TIKTOK_CLIENT_SECRET"):
        print("TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET fehlen in my-film/.env")
        return 1
    verifier = secrets.token_urlsafe(48)
    challenge = hashlib.sha256(verifier.encode()).hexdigest()  # TikTok Desktop: SHA256 als Hex
    state = secrets.token_urlsafe(16)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": tiktok.env("TIKTOK_CLIENT_KEY"), "scope": tiktok.SCOPES, "response_type": "code",
        "redirect_uri": tiktok.REDIRECT, "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256",
    })
    server = http.server.HTTPServer(("127.0.0.1", 8765), Antwort)
    server.timeout = 600
    print("Browser öffnet sich – bitte bei TikTok auf 'Erlauben' klicken …")
    webbrowser.open(url)
    for _ in range(20):  # ein paar Anfragen (z. B. favicon) zulassen, dann aufgeben
        server.handle_request()
        if "code" in ergebnis or "error" in ergebnis:
            break
    server.server_close()
    if ergebnis.get("state") != state or "code" not in ergebnis:
        print("TikTok hat keine Erlaubnis zurückgegeben:", ergebnis.get("error"), ergebnis.get("error_description", ""))
        return 1
    tiktok.code_eintauschen(ergebnis["code"], verifier)
    print("TikTok verbunden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
