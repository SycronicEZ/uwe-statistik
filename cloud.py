"""Verschlüsselter Zustand für den Betrieb bei GitHub.

Alle Zahlen-Dateien und Zugänge (TikTok/YouTube) liegen im Repository nur als zustand.enc,
verschlüsselt mit ZUSTAND_SCHLUESSEL (GitHub-Secret bzw. my-film/.env). Verfahren: AES-256 über openssl.

  python -I cloud.py auf   -> zustand.enc entschlüsseln und Dateien an ihren Platz legen
  python -I cloud.py zu    -> Dateien einsammeln und neu als zustand.enc verschlüsseln
"""
import io
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
import tiktok  # noqa: E402

ZUSTAND = HIER / "zustand.enc"
DATEN = ["videos.json", "verlauf.json", "youtube_zahlen.json", "tiktok_zahlen.json", "instagram_zahlen.json",
         "tiktok_watchtime.json", "youtube_watchtime.json", "tiktok_eigene_kommentare.json",
         "tiktok_zuschauer_kommentare.json"]
ZUGAENGE = ["tiktok_zugang.json", "youtube_zugang.json"]  # liegen in tiktok.ZUGANG_ORDNER


def _openssl():
    for p in (shutil.which("openssl"), r"C:\Program Files\Git\usr\bin\openssl.exe", r"C:\Program Files\Git\mingw64\bin\openssl.exe"):
        if p and Path(p).exists():
            return p
    raise RuntimeError("openssl nicht gefunden")


def _ssl(daten, *args):
    schluessel = tiktok.env("ZUSTAND_SCHLUESSEL")
    if not schluessel:
        raise RuntimeError("ZUSTAND_SCHLUESSEL fehlt")
    r = subprocess.run([_openssl(), "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-salt", *args,
                        "-pass", "env:ZUSTAND_SCHLUESSEL"], input=daten, capture_output=True,
                       env={**os.environ, "ZUSTAND_SCHLUESSEL": schluessel})
    if r.returncode:
        raise RuntimeError("Entschlüsseln/Verschlüsseln fehlgeschlagen (falscher Schlüssel?)")
    return r.stdout


def _orte():
    return [(n, HIER / n) for n in DATEN] + [(n, tiktok.ZUGANG_ORDNER / n) for n in ZUGAENGE]


def auf():
    if not ZUSTAND.exists():
        print("Noch kein zustand.enc")
        return
    roh = _ssl(ZUSTAND.read_bytes(), "-d")
    with zipfile.ZipFile(io.BytesIO(roh)) as z:
        for name, ziel in _orte():
            if name in z.namelist():
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes(z.read(name))
    print("Zustand entschlüsselt")


def zu():
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        for name, quelle in _orte():
            if quelle.exists():
                z.writestr(name, quelle.read_bytes())
    ZUSTAND.write_bytes(_ssl(puffer.getvalue()))
    print("Zustand verschlüsselt")


if __name__ == "__main__":
    {"auf": auf, "zu": zu}[sys.argv[1]]()
