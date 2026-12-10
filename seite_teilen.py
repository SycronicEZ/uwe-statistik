"""Zeigt die Kanal-Übersicht im Heim-WLAN an: http://<PC-Adresse>:8080

Liefert ausschließlich Kanal-Uebersicht.html aus – keine anderen Dateien.
POST /aktualisieren holt die Zahlen sofort neu (Knopf auf der Seite),
höchstens einmal pro Minute.
Startet automatisch bei der Anmeldung (Aufgabe "Uwe Kanal-Seite").
"""
import http.server
import subprocess
import sys
import threading
import time
from pathlib import Path

SEITE = Path(__file__).resolve().parent / "Kanal-Uebersicht.html"
PORT = 8080
HOLEN = Path(__file__).resolve().parent / "zahlen_holen.py"
SPERRE = threading.Lock()
ZULETZT = [0.0]


class NurDieSeite(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] not in ("/", "/index.html") or not SEITE.exists():
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Nicht gefunden".encode("utf-8"))
            return
        daten = SEITE.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)

    def antwort(self, code, text):
        daten = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)

    def do_POST(self):
        if self.path != "/aktualisieren":
            return self.antwort(404, "Nicht gefunden")
        with SPERRE:  # nur ein Abruf gleichzeitig
            if time.time() - ZULETZT[0] < 60:
                return self.antwort(200, "Gerade erst erneuert")
            exe = Path(sys.executable)
            py = exe.with_name("python.exe") if exe.name.lower() == "pythonw.exe" else exe
            try:
                r = subprocess.run([str(py), "-I", str(HOLEN)], cwd=str(HOLEN.parent), timeout=120,
                                   capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired:
                return self.antwort(500, "Zeitüberschreitung")
            if r.returncode != 0:
                return self.antwort(500, "Abruf fehlgeschlagen")
            ZULETZT[0] = time.time()
        return self.antwort(200, "ok")

    def do_HEAD(self):
        self.send_response(200 if SEITE.exists() else 404)
        self.end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), NurDieSeite).serve_forever()
