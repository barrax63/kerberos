#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Kerberos, die Weboberflaeche der Telefonanlage: Uebersicht, Anrufe, Anruflisten, Aufnahmen.

Laeuft im Container "web" hinter nginx, nginx liefert auch die Tondateien aus.
Nur Python-Standardbibliothek. Laeuft als eigener Benutzer ohne Rechte an
Asterisk, siehe agent.py. Ohne Verwalter beginnt die Ersteinrichtung, siehe Setup.
"""
import base64
import collections
import csv
import functools
import hashlib
import hmac
import ipaddress
import html
import json
import math
import os
import re
import secrets
import socket
import socketserver
import struct
import sys
import threading
import time
import zipfile
from datetime import datetime, timezone
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, quote, unquote, urlsplit

import anlage
import ansagen
import benutzer
import post
import probelauf
import sprache
import system
from lists import LISTS, clean_name, load, normalize, render
from sprache import tr

CALLS = os.environ.get("CALLS_FILE", "/var/log/asterisk/calls.csv")
EVENTS = os.environ.get("EVENTS_FILE", "/var/log/asterisk/cel-custom/cel.csv")
SOUNDS = os.environ.get("SOUNDS_DIR", "/var/lib/asterisk/sounds/de")
RECORDINGS = os.environ.get("RECORDINGS_DIR", "/opt/asterisk/recordings")
AUDIT = os.environ.get("AUDIT_FILE", "/var/log/asterisk/kerberos-audit.log")
PORT = int(os.environ.get("WEB_PORT", "8000"))
AGENT = os.environ.get("AGENT_SOCKET", "/run/web-agent/agent.sock")
USER = os.environ.get("WEB_USER", "")
PASSWORD_HASH = os.environ.get("WEB_PASSWORD_HASH", "").strip()
TOTP = re.sub(r"[\s=-]", "", os.environ.get("WEB_TOTP_SECRET", "")).upper()
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

PATHS = (*LISTS, "unbekannt")
MAX_BODY = 4096
BIG_BODIES = {"/api/config/draft": anlage.MAX_BYTES + 4096, "/api/config/check": anlage.MAX_BYTES + 4096, "/api/config/try": anlage.MAX_BYTES + 4096, "/api/sounds/add": ansagen.MAX_WAV * 4 // 3 + 8192,
              "/api/sounds/restore": ansagen.MAX_WAV * 4 // 3 + 8192, "/api/lists/import": anlage.MAX_BYTES}
# Was ein Benutzer darf. Jede Adresse in GET_RIGHTS und POST_RIGHTS verlangt genau eines davon.
RIGHTS = {"calls": "Anrufe und Live sehen", "lists": "Anruflisten ändern", "recordings": "Aufnahmen und live hören",
          "delete": "Aufnahmen löschen", "admin": "Verwaltung und Sicherheitsprotokoll", "config": "Einrichtung sehen und Entwürfe ändern",
          "publish": "Einrichtung veröffentlichen", "switch": "Schalter umlegen", "users": "Benutzer verwalten"}
ROLES = {"verwalter": frozenset(RIGHTS), "bedienung": frozenset({"calls", "lists", "recordings", "switch"}), "ansicht": frozenset({"calls"})}
GET_RIGHTS = (("/api/state", None), ("/api/admin", "admin"), ("/api/live/audio/", "recordings"), ("/api/live", "calls"),
              ("/api/calls/", "calls"), ("/lists/listen.conf", "lists"), ("/recordings/file/", "recordings"),
              ("/api/config/export", "config"), ("/api/backup", "publish"), ("/api/config", "config"),
              ("/api/sounds/file/", "config"), ("/api/sounds", "config"), ("/api/users", "users"))
POST_RIGHTS = {"/api/logout": None, "/api/logout-all": "admin", "/api/lists": "lists", "/api/switch": "switch", "/api/lists/import": "publish", "/api/system": "publish", "/api/sounds/restore": "publish", "/api/recordings/delete": "delete", "/api/clear": "delete",
               "/api/config/draft": "config", "/api/config/check": "config", "/api/config/try": "config", "/api/config/discard": "config", "/api/config/restore": "config", "/api/config/publish": "publish",
               "/api/sounds/add": "config", "/api/sounds/edit": "config", "/api/sounds/delete": "config",
               "/api/mail/save": "publish", "/api/mail/test": "publish",
               "/api/users/invite": "users", "/api/users/role": "users", "/api/users/remove": "users"}
MAX_ROWS = 500
MAX_EVENTS = 20 * 1024 * 1024  # so weit wird das Ereignisprotokoll zurueckgelesen
SAMPLE_SECONDS, SAMPLES = 30, 2880  # Ueberwachung: 24 Stunden
STEP = 0.1  # Sekunden je Punkt der Lautstaerkekurve
# NIST SP 800-63B-4 (AAL2): nach 24 Stunden oder einer Stunde ohne Bedienung neu anmelden
SESSION_SECONDS, IDLE_SECONDS, MAX_SESSIONS = 24 * 3600, 3600, 20
LOCK_AFTER, LOCK_SECONDS, LOCK_MAX = 5, 60, 3600  # Sperre verdoppelt sich bis LOCK_MAX
ACCOUNT_AFTER, ACCOUNT_SECONDS, ACCOUNT_MAX = 100, 30, 900  # Fehlversuche in Folge auf das Konto, von ueberall zusammen
MIN_PASSWORD = 15
CODE_SECONDS, CODE_TRIES = 300, 5  # nach dem Passwort: Zeit und Versuche fuer den TOTP-Code
LOCK = threading.Lock()

def agent(wait=8, **request):
    """Bittet den Helfer mit Asterisk-Rechten, siehe agent.py."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(wait)
        s.connect(AGENT)
        s.sendall(json.dumps({**request, "language": sprache.language()}).encode() + b"\n")
        with s.makefile("rb") as f:
            answer = json.loads(f.readline() or b"{}")
    if "result" not in answer:
        raise OSError(f"Helfer meldet {answer.get('error', 'keine Antwort')}")
    return answer["result"]


def audit_log(limit=100):
    """Neueste Eintraege des Sicherheitsprotokolls, geschrieben von agent.py."""
    out = []
    for path in (AUDIT, AUDIT + ".1"):
        try:
            with open(path, "rb") as f:
                f.seek(0, os.SEEK_END)
                f.seek(max(0, f.tell() - 128 * 1024))
                lines = f.read().decode("utf-8", "replace").splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
            if len(out) == limit:
                return out
    return out


class UserError(Exception):
    """Falsche Eingabe, der Text wird angezeigt."""


def change_list(form):
    """action save (number, name, list, old) oder delete (number)."""
    get = lambda k: str(form.get(k) or "")
    number = normalize(get("number"))
    if not number:
        raise UserError(tr("Das ist keine gültige Rufnummer. Beispiel: 0171 1234567"))
    with LOCK:
        data = load()
        for entries in data.values():
            entries.pop(number, None)
        if get("action") == "save":
            name, target, old = clean_name(get("name")), get("list"), normalize(get("old"))
            if not name:
                raise UserError(tr("Bitte einen Namen angeben."))
            if target not in LISTS:
                raise UserError(tr("Bitte eine Liste wählen."))
            for entries in data.values():
                entries.pop(old, None)
            data[target][number] = name
        elif get("action") != "delete":
            raise UserError(tr("Unbekannte Aktion"))
        agent(save=data)


def import_lists(form):
    """Anruflisten aus einer Sicherung: kommen dazu, was hier schon steht, bleibt."""
    with LOCK:
        data = load()
        for key in LISTS:
            entries = form.get(key)
            if not isinstance(entries, dict) or len(entries) > 20000:
                raise UserError(tr("Das ist keine Sicherung von Kerberos."))
            for raw, name in entries.items():
                number = normalize(raw)
                if number and not any(number in known for known in data.values()):
                    data[key][number] = clean_name(str(name)) or tr("Ohne Namen")
        agent(wait=20, save=data)


class Pipe:
    """Schreibt eine ZIP-Datei direkt in die Antwort, ohne sie vorher irgendwo abzulegen."""
    def __init__(self, out):
        self.out, self.at = out, 0

    def write(self, data):
        self.out.write(data)
        self.at += len(data)
        return len(data)

    def tell(self):
        return self.at

    def flush(self):
        self.out.flush()


def write_backup(out):
    """Einrichtung, Anruflisten und Ansagen. Nicht darin: Aufnahmen, Kennwoerter, Benutzer und das Postfach."""
    current, names = anlage.active(), sorted(anlage.available() - {"beep"})
    known = ansagen.meta()
    with zipfile.ZipFile(Pipe(out), "w", zipfile.ZIP_STORED) as z:
        for name, value in (("kerberos.json", current["config"]), ("listen.json", load()),
                            ("ansagen.json", {n: {"label": str(known.get(n, {}).get("label", n)), "text": str(known.get(n, {}).get("text", ""))} for n in names})):
            z.writestr(name, anlage.dump(value))
        for name in names:
            for codec_ in ansagen.CODECS:
                with open(ansagen.target(name, codec_), "rb") as f:
                    z.writestr(f"ansagen/{name}.{codec_}", f.read())


def list_difference(before, after):
    show = lambda data: {(key, number): name for key, entries in data.items() for number, name in entries.items()}
    old, new = show(before), show(after)
    text = lambda items: "; ".join(f"{key} {number} {name}" for (key, number), name in items)[:500]
    return {"removed": text((k, v) for k, v in old.items() if new.get(k) != v), "added": text((k, v) for k, v in new.items() if old.get(k) != v)}


def codec(raw):
    return raw.strip("()").split("|")[0]


def quality(raw):
    """verloren/empfangen/verloren gesendet/gesendet/Jitter/Laufzeit, siehe extensions.conf"""
    try:
        lost, received, lost_out, sent, jitter, rtt = (float(v) for v in raw.split("/"))
    except ValueError:
        return None
    if not received and not sent:
        return None
    share = lambda part, count: round(100 * part / (part + count), 2) if part + count else None
    return {"lossIn": share(lost, received) if received else None, "lossOut": min(round(100 * lost_out / sent, 2), 100) if sent else None,
            "jitter": round(jitter * 1000, 1), "rtt": round(rtt * 1000, 1) or None}


def calls(rows=MAX_ROWS, size=256 * 1024):
    """Neueste zuerst, aus dem Protokoll des Dialplans."""
    try:
        with open(CALLS, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - size))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except FileNotFoundError:
        return []
    out = []
    phone = {p[1]: p[2] for p in (line.split(",") for line in lines) if len(p) == 3 and p[0] == "telefon"}
    for line in reversed(lines):
        part = line.split(",")
        if len(part) not in (10, 11, 12, 13) or not part[0].isdigit() or part[1] not in PATHS:
            continue
        number = lambda v: int(v) if v.isdigit() else 0
        out.append({"start": int(part[0]), "path": part[1], "number": part[2], "seconds": number(part[3]),
                    "result": part[4], "talk": number(part[5]), "id": part[6],
                    "codecs": [codec(part[7]), codec(part[8])], "quality": [quality(part[9]), quality(phone.get(part[6], ""))],
                    "line": number(part[10]) if len(part) > 10 else 0,
                    "flow": part[11] if len(part) > 11 else "",
                    # None: von frueher, da stand es noch nicht im Protokoll
                    "voicemail": part[12] == "1" if len(part) > 12 else None})
        if len(out) == rows:
            break
    # Geschrieben wird beim Auflegen, sortiert nach Beginn
    return sorted(out, key=lambda c: c["start"], reverse=True)


@functools.lru_cache(maxsize=1)
def month(_changed, _hour):
    """Anrufe der letzten 30 Tage je Liste und Ablauf, auch ueber die angezeigten hinaus."""
    since = time.time() - 30 * 86400
    counted = collections.Counter((c["path"], c["flow"]) for c in calls(None, 8 * 1024 * 1024) if c["start"] >= since)
    return [{"path": path, "flow": flow, "count": count} for (path, flow), count in counted.items()]


def recordings():
    """Neueste zuerst."""
    found = []
    try:
        entries = list(os.scandir(RECORDINGS))
    except FileNotFoundError:
        return found
    for entry in entries:
        ext = os.path.splitext(entry.name)[1].lower()
        if ext not in (".wav", ".wav16") or not entry.is_file(follow_symlinks=False):
            continue
        info = entry.stat()
        # Das Ende der Aufnahme steht im Dateisystem, daraus ergibt sich der Anfang in jeder Zeitzone
        seconds = duration(entry.name, info.st_size)
        start, number = info.st_mtime - seconds, ""
        m = re.fullmatch(r"(?:(\+?[0-9]{6,15})|.*?)-([0-9]{8}-[0-9]{6})(?:-nachricht|-mail)?\.\w+", entry.name)
        if m:
            try:
                named = datetime.strptime(m[2], "%Y%m%d-%H%M%S")
                # Aeltere Namen sind in UTC. Passt keins von beiden, wurde die Datei kopiert und der Name zaehlt
                if all(abs(t.timestamp() - start) > 120 for t in (named.astimezone(), named.replace(tzinfo=timezone.utc))):
                    start = named.astimezone().timestamp()
            except (ValueError, OverflowError, OSError):
                pass
            digits = m[1] or ""
            number = normalize(digits if digits[:1] in "0+" else "+" + digits) or ""
        found.append({"file": entry.name, "start": int(start), "number": number, "seconds": seconds, "voicemail": "-nachricht." in entry.name})
    return sorted(found, key=lambda r: r["start"], reverse=True)


@functools.lru_cache(maxsize=2000)
def duration(name, size):
    """Laenge in Sekunden, die Byterate steht im WAV-Kopf."""
    try:
        with open(os.path.join(RECORDINGS, name), "rb") as f:
            head = f.read(44)
    except OSError:
        return 0
    rate = int.from_bytes(head[28:32], "little")
    return (size - 44) // rate if head[:4] == b"RIFF" and size > 44 and rate else 0


# ---- Ablauf eines Anrufs ----

def magnitudes(signed):
    """Tabelle: Byte -> Betrag 0..127, zum schnellen Umrechnen ganzer Dateien."""
    return bytes(min(127, abs(signed(b)) >> 8) for b in range(256))


def alaw(b):
    b ^= 0x55
    exponent, value = (b >> 4) & 7, ((b & 15) << 4) + 8
    if exponent:
        value = (value + 256) << (exponent - 1)
    return value if b & 128 else -value


ALAW = magnitudes(alaw)
ALAW_LOW, ALAW_HIGH = (bytes(alaw(b) >> shift & 255 for b in range(256)) for shift in (0, 8))
PCM_HIGH = magnitudes(lambda b: b << 8 if b < 128 else (255 - b) << 8)


def curve(levels, per_second):
    """Lautstaerke je STEP Sekunden, 0 (still) bis 100 (sehr laut)."""
    size, out = int(per_second * STEP), []
    for i in range(0, len(levels), size):
        part = levels[i:i + size]
        mean = sum(part) / len(part) / 127
        out.append(max(0, min(100, round((20 * math.log10(mean) + 48) / 38 * 100))) if mean else 0)
    return out


@functools.lru_cache(maxsize=128)
def sound(name, _changed):
    """(Dauer, Kurve) einer Ansage."""
    with open(os.path.join(SOUNDS, name + ".alaw"), "rb") as f:
        data = f.read()
    return len(data) / 8000, curve(data.translate(ALAW), 8000)


@functools.lru_cache(maxsize=16)
def voice(path, _changed):
    with open(path, "rb") as f:
        head = f.read(44)
        rate = int.from_bytes(head[24:28], "little")
        return curve(f.read()[1::2].translate(PCM_HIGH), rate) if head[:4] == b"RIFF" and rate else []


def measured(function, name, path):
    try:
        return function(name, os.stat(path).st_mtime_ns)
    except OSError:
        return None


def playlist(name):
    entries, active = [], False
    try:
        with open(anlage.path(anlage.MUSIC), encoding="utf-8") as f:
            for line in f:
                line = line.split(";", 1)[0].strip()
                if line.startswith("["):
                    active = line == f"[{name}]"
                elif active and line.startswith("entry="):
                    entries.append(os.path.basename(line[6:].strip()))
    except OSError:
        pass
    return entries


def texts():
    """{Ansage: [Name, Text]}"""
    return {"beep": [tr("Signalton"), ""], **{name: [str(v.get("label", name)), str(v.get("text", ""))] for name, v in ansagen.meta().items()}}


def sound_list():
    """Alle Ansagen, Spots und Musikstuecke fuer die Seite Ansagen."""
    known, meta, out = texts(), ansagen.meta(), []
    configs = [(e["config"], note) for e, note in ((anlage.active(), ""), (anlage.draft(), tr(" (Entwurf)"))) if e]
    uses = {}
    for config, note in configs:
        for flow in config["flows"]:
            for name in anlage.step_sounds(flow):
                uses.setdefault(name, []).append(flow["name"] + note)
        for entry in config["lists"]:
            for name in anlage.list_sounds(entry):
                uses.setdefault(name, []).append(tr("Liste {0}", entry["name"]) + note)
    for name in anlage.available():
        kind, number = ansagen.kind(name), name.rpartition("-")[2]
        label, text = known.get(name) or [tr("Ohne Namen") + f", Teil {number}" if kind == "musik" else name, ""]
        used = list(dict.fromkeys(uses.get(name, [])))
        used = [u for u in used if u.removesuffix(tr(" (Entwurf)")) == u or u.removesuffix(tr(" (Entwurf)")) not in used]
        out.append({"name": name, "label": label, "text": text, "kind": kind, "notice": bool(anlage.NOTICES.fullmatch(name)),
                    "seconds": round(os.path.getsize(ansagen.target(name, "alaw")) / 8000, 1), "used": used,
                    "time": meta.get(name, {}).get("time", ""), "user": meta.get(name, {}).get("user", "")})
    return sorted(out, key=lambda s: s["label"].casefold())


def change_sound(action, form, account):
    """Liefert den Namen der Ansage fuers Protokoll."""
    name, label, text = form.get("name"), clean_name(str(form.get("label") or "")), ansagen.clean_text(form.get("text") or "")
    if action != "delete" and not label:
        raise UserError(tr("Bitte einen Namen angeben."))
    if action == "add":
        if str(form.get("kind")) not in {**ansagen.PREFIX, **ansagen.MUSIC}:
            raise UserError(tr("Bitte eine Art wählen."))
        try:
            ansagen.samples(base64.b64decode(str(form.get("audio") or ""), validate=True))
        except (ValueError, EOFError, ansagen.wave.Error):
            raise UserError(tr("Die Aufnahme ist leer, zu lang oder unlesbar. Erlaubt sind höchstens zwei Minuten.")) from None
        if len(anlage.available()) >= ansagen.MAX_OWN:
            raise UserError(tr("Mehr als {0} Ansagen gehen nicht. Bitte erst alte löschen.", ansagen.MAX_OWN))
        return agent(wait=30, sound="add", kind=form["kind"], label=label, text=text, user=account.name, audio=form["audio"],
                     set=form["set"] if type(form.get("set")) is int else None)
    if not isinstance(name, str) or name not in anlage.available():
        raise UserError(tr("Diese Ansage gibt es nicht mehr."))
    if action == "delete":
        if name == "beep":
            raise UserError(tr("Den Signalton braucht die Voicemail."))
        if ansagen.in_use(name):
            raise UserError(tr("Diese Ansage wird noch benutzt. Bitte zuerst unter Einrichtung ersetzen und veröffentlichen."))
        agent(sound="delete", name=name)
    else:
        agent(sound="edit", name=name, label=label, text=text)
    return name


def sound_wav(name):
    """Zum Anhoeren im Browser, aus der Fassung fuer das Telefonnetz."""
    with open(ansagen.target(name, "alaw"), "rb") as f:
        data = f.read()
    raw = bytearray(len(data) * 2)
    raw[0::2], raw[1::2] = data.translate(ALAW_LOW), data.translate(ALAW_HIGH)
    return ansagen.wav(bytes(raw), 8000)


def events(call_id):
    """Alle Ereignisse eines Anrufs aus dem CEL-Protokoll."""
    needle = f'"{call_id}"'.encode()
    found = []
    try:
        with open(EVENTS, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - MAX_EVENTS))
            for line in f:
                if needle in line:
                    found.append(line.decode("utf-8", "replace"))
    except FileNotFoundError:
        pass
    keys = ("time", "type", "id", "channel", "context", "exten", "app", "data", "extra", "number")
    rows = [dict(zip(keys, row)) for row in csv.reader(found) if len(row) == len(keys) and row[2] == call_id]
    for row in rows:
        row["time"] = float(row["time"])
    return sorted(rows, key=lambda row: row["time"])


def line_of(exten):
    found = re.fullmatch(r"leitung([1-5])", exten)
    return int(found[1]) if found else 1


def running_call(call_id, rows):
    """Angaben zu einem laufenden Anruf, die sonst erst am Ende im Protokoll stehen."""
    contexts = {row["context"].split("-menue-")[0] for row in rows}  # fuer Anrufe vor den Regeln je Anschluss
    notes = [row["data"].split() for row in rows if row["app"] == "NoOp"]
    noted = lambda word: "+".join(n[1] for n in notes if len(n) > 1 and n[0] == word)
    peer = next((row["channel"] for row in rows if row["app"] == "AppDial"), "")
    return {"id": call_id, "start": int(rows[0]["time"]), "number": normalize(rows[0]["number"]) or "", "result": "", "talk": 0,
            "flow": noted("ABLAUF"), "path": noted("PFAD") or ("whitelist" if "whitelist" in contexts else "blacklist" if contexts & {"blacklist", "hotline"} else "unbekannt"),
            "seconds": int(time.time() - rows[0]["time"]), "codecs": [channel_codec(rows[0]["channel"]), channel_codec(peer)],
            "quality": [None, None], "live": True, "line": line_of(rows[0]["exten"])}


CODECS = {}


def channel_codec(channel):
    if channel not in CODECS and re.fullmatch(r"PJSIP/[\w-]+", channel):
        found = re.search(r"NativeFormats: \((\w+)", Monitor.ask("channel", name=channel))
        if not found:
            return ""
        if len(CODECS) > 100:
            CODECS.clear()
        CODECS[channel] = found[1]
    return CODECS.get(channel, "")


def call_detail(call_id):
    call = next((c for c in calls() if c["id"] == call_id), None)
    live = not call and call_id in MONITOR.active_ids()
    rows = events(call_id) if call or live else []
    if not rows:
        return {"call": call, "flow": None} if call else None
    call = call or running_call(call_id, rows)
    zero, own = rows[0]["time"], rows[0]["channel"]
    at = lambda row: round(row["time"] - zero, 2)
    end = next((at(row) for row in rows if row["type"] == "HANGUP" and row["channel"] == own), round(time.time() - zero, 2) if live else at(rows[-1]))
    known, heard, keys, rings, talks = texts(), [], [], [], []
    answered = record = by = None

    def add(names, start, stop, skip=0.0):
        """skip: So viele Sekunden der Folge liefen schon."""
        for name in names:
            if start >= stop - 0.02:
                return
            info = measured(sound, name, os.path.join(SOUNDS, name + ".alaw"))
            if not info:
                continue
            if skip >= info[0]:
                skip -= info[0]
                continue
            rest, first = info[0] - skip, int(skip / STEP)
            finish = min(start + rest, stop)
            kind = "spot" if name.startswith("spot-") else "musik" if re.match(r"(hold|song)-|music", name) else "ansage"
            number = name.rpartition("-")[2]
            label, text = known.get(name) or [tr("Musik {0}", number) if kind == "musik" else name, ""]
            if part := re.fullmatch(r"(.+), Teil (\d+)", label):  # so sind Lieder immer gespeichert
                label = tr("{0}, Teil {1}", *part.groups())
            heard.append({"start": round(start, 2), "end": round(finish, 2), "kind": kind, "file": name, "label": label,
                          "text": text, "cut": finish < start + rest - 0.3 and not (live and finish >= end),
                          "levels": info[1][first:first + max(1, math.ceil((finish - start) / STEP))]})
            start, skip = finish, 0.0

    played, menu, noted_keys = {}, False, any(row["data"] == "TASTE ?" for row in rows)
    for index, row in enumerate(rows):
        mine, app = row["channel"] == own, row["app"].lower()
        if row["type"] == "ANSWER" and mine and answered is None:
            answered = at(row)
        elif row["type"] == "HANGUP" and mine:
            try:
                extra = json.loads(row["extra"])
            except ValueError:
                extra = {}
            source = extra.get("hangupsource", "")
            by = "anrufer" if source == own else "telefon" if source.startswith("PJSIP/") else "anlage"
        elif row["type"] == "BRIDGE_ENTER" and mine:
            talks.append([at(row), end])
        elif row["type"] == "BRIDGE_EXIT" and mine and talks:
            talks[-1][1] = at(row)
        if row["type"] != "APP_START" or not mine:
            continue
        if app == "noop":
            if row["data"].startswith("TASTE "):
                keys.append({"at": at(row), "key": row["data"][6:]})
            continue
        stop = next((at(r) for r in rows[index + 1:] if r["type"] == "APP_END" and r["channel"] == own and r["app"] == row["app"]), end)
        # Falsche Tasten, und alle Tasten aus der Zeit vor TASTE: daran, wo der Dialplan weitermacht
        if menu and (row["exten"] == "i" and not noted_keys or row["context"] == "hotline" and row["exten"] in ("1", "2")):
            keys.append({"at": at(row), "key": row["exten"] if row["exten"] != "i" else "?"})
        if app in ("playback", "background"):
            add(row["data"].split(",")[0].split("&"), at(row), stop)
            menu = app == "background"
        elif app == "mixmonitor":
            record = {"start": at(row), "file": os.path.basename(row["data"].split(",")[0])}
        elif app == "record":
            record = {"start": at(row), "file": os.path.basename(row["data"].split(",")[0]), "voicemail": True, "before": bool(record)}
        elif app == "dial":
            picked = next((at(r) for r in rows[index + 1:] if r["type"] == "ANSWER" and r["app"] == "AppDial"), None)
            until = picked if picked is not None and picked <= stop else stop
            rings.append([at(row), until])
            music = re.search(r"m\(([\w-]+)\)", row["data"])
            entries = playlist(music[1]) if music else []
            # Klingelt es noch einmal, macht Asterisk in derselben Mischung weiter, wo es aufgehoert hat
            whole = sum((measured(sound, n, os.path.join(SOUNDS, n + ".alaw")) or [0])[0] for n in entries)
            skip = played.get(music[1], 0.0) % whole if whole else 0.0
            if music:
                played[music[1]] = played.get(music[1], 0.0) + until - at(row)
            while entries and until - at(row) > 0.05:
                before = len(heard)
                add(entries, at(row) if not heard or heard[-1]["end"] < at(row) else heard[-1]["end"], until, skip)
                skip = 0.0
                if len(heard) == before or heard[-1]["end"] >= until - 0.05:
                    break
    if record:
        # Auf der Voicemail ist nur der Anrufer zu hoeren, dort gibt es keine eigene Datei fuer die Stimme
        path = os.path.join(RECORDINGS, "" if record.get("voicemail") else "stimme", record["file"])
        record["voice"] = measured(voice, path, path)
        record["exists"] = not live and any(r["file"] == record["file"] for r in recordings())
    return {"call": call, "flow": {"zero": zero, "end": end, "answered": answered, "step": STEP, "heard": heard, "keys": keys,
                                   "rings": rings, "talks": talks, "record": record, "hangup": by}}


def live_calls():
    """Laufende Anrufe, aeltester zuerst."""
    out = []
    for call_id in sorted(MONITOR.active_ids()):
        rows = events(call_id)
        if rows and not any(r["type"] == "HANGUP" and r["channel"] == rows[0]["channel"] for r in rows):
            call = running_call(call_id, rows)
            out.append({k: call[k] for k in ("id", "start", "number", "path")})
    return out


def live_recording(call_id):
    """Pfad der gerade wachsenden Aufnahme oder None."""
    if call_id not in MONITOR.active_ids():
        return None
    row = next((r for r in events(call_id) if r["type"] == "APP_START" and r["app"] in ("MixMonitor", "Record")), None)
    path = os.path.join(RECORDINGS, os.path.basename(row["data"].split(",")[0])) if row else ""
    return path if os.path.isfile(path) else None


# ---- Ueberwachung ----

class Monitor(threading.Thread):
    """Fragt Asterisk regelmaessig ab und merkt sich den Verlauf bis zum Neustart."""
    def __init__(self):
        super().__init__(daemon=True)
        self.lock, self.samples, self.changes, self.value, self.until = threading.Lock(), [], [], None, 0.0
        self.started = int(time.time())
        self.ids, self.ids_until = frozenset(), 0.0

    @staticmethod
    def ask(what, **more):
        try:
            return agent(ask=what, **more)
        except (OSError, ValueError):
            return ""

    def active_ids(self):
        """Kennungen der Anrufer-Kanaele, die gerade bestehen."""
        with self.lock:
            if time.monotonic() > self.ids_until:
                lines = [line.split("!") for line in self.ask("channels").splitlines()]
                self.ids = frozenset(p[-1] for p in lines if len(p) > 6 and p[5] != "AppDial" and re.fullmatch(r"[\w.-]+", p[-1]))
                self.ids_until = time.monotonic() + 1
            return self.ids

    def run(self):
        while True:
            self.current(max_age=0)
            time.sleep(SAMPLE_SECONDS)

    def current(self, max_age=8):
        with self.lock:
            if self.value and time.monotonic() - self.until < max_age:
                return self.value
            registration = self.ask("registrations")
            running = bool(registration)
            contacts = self.ask("contacts") if running else ""
            channels = self.ask("channels") if running else ""
            lines = []
            for found in re.finditer(r"(?m)^\s*fritzbox(\d?)/\S+\s+\S+\s+(\w+)(?:\s*\(exp\.\s*(\d+)s\))?", registration):
                lines.append({"line": int(found[1] or 1), "registered": found[2] == "Registered", "expires": int(found[3]) if found[3] else None})
            lines.sort(key=lambda entry: entry["line"])
            pings = {m[1]: m for m in re.finditer(r"(?<!\S)([a-z][a-z0-9-]*)_monitor_aor/\S+\s+\S+\s+(Avail|Unavail|Unknown|NonQual)\s+(\S+)", contacts)}
            boxes = {name: {"Avail": True, "Unavail": False}.get(m[2]) for name, m in sorted(pings.items(), key=lambda entry: entry[0] != anlage.FRITZBOX)}
            ping = next((pings[name] for name in boxes), None)
            rtt = ping and ping[2] == "Avail" and re.fullmatch(r"[\d.]+", ping[3])
            self.value = {
                "running": running,
                "registered": bool(lines) and all(entry["registered"] for entry in lines),
                "lines": lines,
                "reachable": False if False in boxes.values() else None if not boxes or None in boxes.values() else True,
                "boxes": boxes,
                "rtt": round(float(ping[3]), 1) if rtt else None,
                # AppDial ist das angerufene Telefon, nicht der Anrufer
                "active": sum(1 for line in channels.splitlines() if line.count("!") > 6 and line.split("!")[5] != "AppDial"),
            }
            self.until = time.monotonic()
            self.note()
            return self.value

    def note(self):
        now, v = int(time.time()), self.value
        condition = "stopped" if not v["running"] else "unregistered" if not v["registered"] else "unreachable" if v["reachable"] is False else "ok"
        if not self.changes or self.changes[-1]["state"] != condition:
            self.changes = [*self.changes[-49:], {"time": now, "state": condition}]
        if not self.samples or now - self.samples[-1][0] >= SAMPLE_SECONDS - 5:
            self.samples = [*self.samples[-(SAMPLES - 1):], [now, condition, v["rtt"]]]

    def details(self):
        value = self.current(max_age=4)
        box = next(iter(value["boxes"]), anlage.FRITZBOX)
        endpoint = self.ask("endpoint", box=box) if value["running"] else ""
        stats = self.ask("channelstats") if value["running"] else ""
        version = self.ask("version") if value["running"] else ""
        uptime = self.ask("uptime") if value["running"] else ""
        find = lambda pattern, text: (re.search(pattern, text) or ["", ""])[1]
        channels = []
        for line in stats.splitlines():
            m = re.search(r"(\d\d:\d\d:\d\d)\s+(\w+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s*$", line)
            if m:
                channels.append({"up": m[1], "codec": m[2], "received": int(m[3]), "lost": int(m[4]), "jitter": round(float(m[6]) * 1000, 1),
                                 "sent": int(m[7]), "lostOut": int(m[8])})
        with self.lock:
            samples, changes = list(self.samples), list(reversed(self.changes))
        return {**value, "server": find(rf"Contact:\s+{box}_aor/sip:(\S+)", endpoint), "user": find(r"OutAuth:\s+\S+/(\S+)", endpoint),
                "codecs": [c for c in find(r"\n allow\s+: \(([^)]*)\)", endpoint).split("|") if c],
                "transport": find(r"Transport:\s+transport-udp\s+(\w+)", endpoint).upper(), "version": find(r"Asterisk (\d[\d.]*)", version),
                "uptime": int(find(r"System uptime: (\d+)", uptime) or 0), "channels": channels, "samples": samples,
                "changes": changes, "since": self.started, "every": SAMPLE_SECONDS, "security": {"sessions": SESSIONS.count(), "audit": audit_log()}}


MONITOR = Monitor()


def known_passwords():
    """Kennzeichen der hinterlegten Kennwoerter, None wenn der Helfer nicht antwortet."""
    try:
        return agent(ask="passwords")
    except (OSError, ValueError):
        return None


def sound_label():
    known = texts()
    return lambda name: known[name][0] if name in known else tr("Ohne Namen") + ", Teil 1" if ansagen.kind(name) == "musik" else name


def all_hints(config):
    """Auch, was nur zusammen mit den Einstellungen der E-Mail auffaellt."""
    found = probelauf.hints(config)
    if anlage.mails_recordings(config) and not post.settings()["on"]:
        found.append(tr("Aufnahmen sollen per E-Mail verschickt werden, aber der Versand ist noch ausgeschaltet."))
    return found


def config_state():
    """Alles fuer die Seite Einrichtung."""
    current, draft, secrets_, label = anlage.active(), anlage.draft(), known_passwords(), sound_label()
    shown = (draft or current or {}).get("config")
    fine = shown is not None and not anlage.check(shown)
    view = lambda entry: entry and {**entry, "about": anlage.describe(entry["config"], label)}
    return {"active": view(current), "draft": view(draft), "problems": anlage.problems(draft["config"], secrets_) if draft else [], "passwords": secrets_ or [],
            "hints": all_hints(shown) if fine else [], "cases": probelauf.cases(shown) if fine else [],
            "sounds": [{k: s[k] for k in ("name", "label", "kind", "notice")} for s in sound_list() if s["kind"] in ("ansage", "spot", "musik")],
            "mail": post.view(), "system": {**system.settings(), "countries": list(system.COUNTRIES), "keeps": system.KEEP},
            "versions": [{**{k: v[k] for k in ("version", "time", "user")}, "note": tr(v["note"]) if v["note"] == "Grundeinrichtung" else v["note"]} for v in anlage.versions()]}


CONFIG_ANSWERS = {
    "changed": "Der Entwurf wurde inzwischen geändert. Bitte die Seite neu laden und noch einmal ansehen.",
    "busy": "Gerade läuft ein Anruf. Bitte danach veröffentlichen.",
    "down": "Asterisk antwortet nicht, deshalb wurde nichts geändert.",
}


class NotApplied(UserError):
    """Asterisk hat die Einrichtung abgelehnt."""


def change_config(action, form, account, confirm):
    """Liefert, was ins Protokoll kommt. confirm prueft den TOTP-Code, erst wenn sonst nichts dagegen spricht."""
    stamp, note = str(form.get("stamp") or ""), clean_name(str(form.get("note") or ""))
    request = {"config": action, "stamp": stamp, "user": account.name}
    if action == "restore":
        number = form.get("version")
        old = anlage.read("versionen", f"{number}.json") if type(number) is int else None
        if not old:
            raise UserError(tr("Diese Version gibt es nicht mehr."))
        request.update(config="draft", value=old["config"], note=tr("Zurück auf Version {0}", number))
    elif action == "draft":
        value, new = anlage.upgrade(form.get("value")), form.get("passwords") or {}
        bad = anlage.check(value)
        if bad:
            raise UserError(" ".join(bad[:3]))
        if not isinstance(new, dict) or not all(map(anlage.password_ok, new.values())):
            raise UserError(tr("Das Kennwort darf höchstens 128 Zeichen haben, keinen umgekehrten Schrägstrich und am Rand keine Leerzeichen."))
        request.update(value=value, note=note, passwords=new)
    elif action == "publish":
        draft = anlage.draft()
        bad = anlage.problems(draft["config"], known_passwords()) if draft else []
        if bad:
            raise UserError(" ".join(bad[:3]))
        if MONITOR.active_ids():
            raise UserError(tr(CONFIG_ANSWERS["busy"]))
        confirm()
    answer = agent(wait=50, **request)
    if answer["state"] == "failed":
        names = ", ".join(answer.get("missing") or [])
        raise NotApplied((tr("Die Anmeldung wurde nicht angenommen: {0}. Bitte Adresse, Benutzername und Kennwort prüfen. ", names) if names else
                          tr("Asterisk hat die neue Einrichtung nicht übernommen. ")) + (tr("Die vorige läuft weiter.") if answer.get("restored") else tr("Auch die vorige ließ sich nicht wiederherstellen, bitte ins Container-Log sehen.")))
    if answer["state"] != "ok":
        raise UserError(tr(CONFIG_ANSWERS[answer["state"]]))
    return {"version": str(answer.get("version") or form.get("version") or "")}


def flow_facts(config):
    """Was die Oberflaeche ueber die Ablaeufe wissen muss, auch ohne das Recht an der Einrichtung."""
    flows = {}
    for flow in config["flows"]:
        kinds = {step["type"] for step in anlage.every_step(flow)}
        flows[flow["id"]] = {"name": flow["name"], "ring": "ring" in kinds, "voicemail": "voicemail" in kinds}
    return {"flows": flows, "ways": {key: flows[choice[""]]["name"] for key, choice in config["routes"]["default"].items()}}


def switch_list(config):
    until = anlage.switches(config)
    return [{"id": t["id"], "name": t["name"], "until": until[t["id"]]} for t in config["times"] if t["id"] in until]


def state(account):
    data, may, current = load(), account.rights, anlage.active()
    chosen = system.settings()
    return {
        "me": {"name": account.name, "rights": sorted(may)},
        "keep": chosen["keep"], "country": [chosen["country"], system.COUNTRIES[chosen["country"]]],
        "lists": {k: [{"number": n, "name": v} for n, v in data[k].items()] for k in LISTS},
        "calls": calls() if "calls" in may else [],
        "month": month(os.stat(CALLS).st_mtime_ns, time.time() // 3600) if "calls" in may and os.path.exists(CALLS) else [],
        "status": MONITOR.current(),
        "recordings": recordings()[:MAX_ROWS] if "recordings" in may else [],
        "switches": switch_list(current["config"]) if current else [],
        "boxes": {"fritzbox": "Fritzbox", **({box["id"]: box["name"] for box in current["config"]["boxes"]} if current else {})},
        "ready": bool(current and current["config"]["lines"]),
        "lines": {line["id"]: line["name"] for line in current["config"]["lines"] if line["name"]} if current else {},
        **(flow_facts(current["config"]) if current else {"flows": {}, "ways": {}}),
    }


class Sessions:
    """Anmeldungen im Speicher: Abmelden und Neustart machen sie ungueltig."""
    def __init__(self):
        self.lock, self.active, self.failed, self.pending, self.account = threading.Lock(), {}, {}, {}, {}

    def create(self, name):
        token, now = secrets.token_urlsafe(32), time.time()
        with self.lock:
            alive = sorted(((k, v) for k, v in self.active.items() if self.fresh(v, now)), key=lambda e: e[1][1])
            self.active = dict(alive[-(MAX_SESSIONS - 1):])
            self.active[self.key(token)] = [now, now, name]
        return token

    @staticmethod
    def key(token):
        return hashlib.sha256(token.encode()).digest()

    @staticmethod
    def fresh(session, now):
        return now - session[0] < SESSION_SECONDS and now - session[1] < IDLE_SECONDS

    def valid(self, token, touch=True):
        """Benutzername der Sitzung oder None."""
        now = time.time()
        with self.lock:
            session = self.active.get(self.key(token)) if token else None
            if not session or not self.fresh(session, now):
                return None
            if touch:
                session[1] = now
            return session[2]

    def await_code(self, name):
        """Passwort stimmt: Kennung fuer den zweiten Schritt, noch keine Anmeldung."""
        token, now = secrets.token_urlsafe(32), time.time()
        with self.lock:
            alive = [(k, v) for k, v in self.pending.items() if v[0] > now]
            self.pending = dict(alive[-(MAX_SESSIONS - 1):])
            self.pending[self.key(token)] = [now + CODE_SECONDS, CODE_TRIES, name]
        return token

    def awaits_code(self, token, attempt=False):
        """Benutzername, dessen Passwort schon stimmte, oder None."""
        with self.lock:
            entry = self.pending.get(self.key(token)) if token else None
            if not entry or entry[0] < time.time() or entry[1] <= 0:
                return None
            entry[1] -= attempt
            return entry[2]

    def drop_pending(self, token):
        with self.lock:
            self.pending.pop(self.key(token), None)

    def drop(self, token):
        with self.lock:
            self.active.pop(self.key(token), None)

    def drop_user(self, name):
        with self.lock:
            self.active = {k: v for k, v in self.active.items() if v[2] != name}
            self.pending = {k: v for k, v in self.pending.items() if v[2] != name}

    def drop_all(self):
        with self.lock:
            self.active.clear()

    @staticmethod
    def group(client):
        """IPv6: Ein Anschluss hat ein ganzes /64, deshalb zaehlt das Netz."""
        try:
            address = ipaddress.ip_address(client)
        except ValueError:
            return client
        return str(ipaddress.ip_network(f"{address}/64", strict=False)) if address.version == 6 else str(address)

    def wait(self, client, name=""):
        """Sekunden, bis der naechste Versuch erlaubt ist."""
        with self.lock:
            count, since = self.failed.get(self.group(client), (0, 0))
            total, last = self.account.get(name, (0, 0.0)) if name else (0, 0.0)
        until = 0.0
        if count >= LOCK_AFTER:
            until = since + min(LOCK_SECONDS * 2 ** min(count - LOCK_AFTER, 10), LOCK_MAX)
        if total >= ACCOUNT_AFTER:
            until = max(until, last + min(ACCOUNT_SECONDS * 2 ** min((total - ACCOUNT_AFTER) // 10, 10), ACCOUNT_MAX))
        return max(0, math.ceil(until - time.time()))

    def record(self, client, success, name=""):
        """name: das Konto, dem der Versuch galt. Unbekannte zaehlen genauso, sonst verriete die Sperre, wen es gibt."""
        now, group = time.time(), self.group(client)
        with self.lock:
            if success:
                self.failed.pop(group, None)
                self.account.pop(name, None)
            else:
                if name:
                    self.account[name] = (self.account.get(name, (0, 0.0))[0] + 1, now)
                if len(self.account) > 5000:  # nur erfundene Namen vergessen
                    self.account = {k: v for k, v in self.account.items() if not k.startswith("?")}
                if len(self.failed) > 5000:
                    self.failed = {k: v for k, v in self.failed.items() if now - v[1] < LOCK_MAX}
                count, since = self.failed.get(group, (0, 0))
                self.failed[group] = ((count if now - since < 86400 else 0) + 1, now)

    def count(self):
        now = time.time()
        with self.lock:
            return sum(1 for v in self.active.values() if self.fresh(v, now))


class Password:
    """scrypt nach OWASP: N=2^14, r=8, p=5. Format ohne "$", damit die .env es vertraegt."""
    COST, BLOCK, PARALLEL = 2 ** 14, 8, 5
    TURN = threading.Semaphore(2)  # fuer alle Konten zusammen: je Pruefung 16 MB und spuerbar Rechenzeit

    def __init__(self, stored):
        m = re.fullmatch(r"scrypt:(\d+):(\d+):(\d+):([\w-]+):([\w-]+)", stored)
        self.parts = (int(m[1]), int(m[2]), int(m[3]), self.decode(m[4]), self.decode(m[5])) if m else None

    @staticmethod
    def decode(text):
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))

    @staticmethod
    def derive(password, cost, block, parallel, salt):
        return hashlib.scrypt(password.encode(), salt=salt, n=cost, r=block, p=parallel, maxmem=128 * 1024 * 1024, dklen=32)

    @classmethod
    def create(cls, password):
        salt = secrets.token_bytes(16)
        encode = lambda raw: base64.urlsafe_b64encode(raw).decode().rstrip("=")
        return f"scrypt:{cls.COST}:{cls.BLOCK}:{cls.PARALLEL}:{encode(salt)}:{encode(cls.derive(password, cls.COST, cls.BLOCK, cls.PARALLEL, salt))}"

    def check(self, password):
        with self.TURN:
            return hmac.compare_digest(self.derive(password, *self.parts[:4]), self.parts[4])


class Totp:
    """Einmalcodes nach RFC 6238, jeder Code gilt nur einmal."""
    def __init__(self, secret):
        try:
            self.key = base64.b32decode(secret + "=" * (-len(secret) % 8))
        except ValueError:
            self.key = b""
        self.used, self.lock = int(time.time()) // 30 - 1, threading.Lock()  # Codes von vor dem Start gelten nicht

    def code(self, step):
        digest = hmac.new(self.key, struct.pack(">Q", step), hashlib.sha1).digest()
        offset = digest[-1] & 15
        return f"{(struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1000000:06d}"

    def step(self, code):
        """Zeitschritt des Codes oder None."""
        now, found = int(time.time()) // 30, None
        for step in (now - 1, now, now + 1):
            if hmac.compare_digest(self.code(step).encode(), code.encode()):
                found = step
        return found

    def use(self, step):
        with self.lock:
            if step <= self.used:
                return False
            self.used = step
            return True


SESSIONS = Sessions()
ASSETS = {}


def load_assets():
    for name, ctype in (("app.css", "text/css"), ("app.js", "text/javascript"), ("icon.svg", "image/svg+xml")):
        with open(os.path.join(STATIC, name), "rb") as f:
            ASSETS[name] = (f.read(), ctype + "; charset=utf-8")
    texts = json.dumps(sprache.TEXTS["en"], ensure_ascii=False)
    ASSETS["en.js"] = (f"window.KERBEROS_TEXTS = {texts};\n".encode(), "text/javascript; charset=utf-8")
    return hashlib.sha256(b"".join(a[0] for a in ASSETS.values())).hexdigest()[:12]


VERSION = load_assets()


class Account:
    """Ein Benutzer: der aus der .env oder ein eingeladener, siehe benutzer.py."""
    def __init__(self, name, password, totp, role):
        self.name, self.first, self.second, self.rights = name, Password(password), Totp(totp), ROLES[role]

    def may(self, right):
        return right is None or right in self.rights


class Accounts(dict):
    """Fest: der Benutzer aus der .env, falls es ihn gibt. Dazu die anderen, neu gelesen sobald sich die Datei aendert."""
    def __init__(self, fixed):
        super().__init__(fixed)
        self.lock, self.seen, self.others = threading.Lock(), None, {}

    def get(self, name, default=None):
        found = super().get(name)
        if found or BROKEN or name is None:
            return found or default
        try:
            stamp = os.stat(anlage.path(benutzer.FILE)).st_mtime_ns
        except OSError:
            stamp = None
        with self.lock:
            if stamp != self.seen:
                # Unveraenderte behalten ihr Objekt, es merkt sich verbrauchte TOTP-Codes
                before, self.others, self.seen = self.others, {}, stamp
                for key, entry in benutzer.load().items() if stamp else ():
                    if entry["password"]:
                        mark = (entry["password"], entry["totp"], entry["role"])
                        self.others[key] = before[key] if key in before and before[key][0] == mark else (mark, Account(key, *mark))
            return self.others[name][1] if name in self.others else default

    def __contains__(self, name):
        return self.get(name) is not None


def owner_from_env():
    """Der Benutzer aus der .env: (Konto, was daran falsch ist). Beides leer, wenn dort nichts steht."""
    if not PASSWORD_HASH and not TOTP:
        return None, []
    account = Account(USER, PASSWORD_HASH, TOTP, "verwalter")
    wrong = [name for name, fine in (("WEB_USER", USER), ("WEB_PASSWORD_HASH", account.first.parts), ("WEB_TOTP_SECRET", len(account.second.key) >= 16)) if not fine]
    return None if wrong else account, wrong


# BROKEN: halb ausgefuellte .env. Dann kommt niemand hinein, auch die Einrichtung beginnt nicht
OWNER, BROKEN = owner_from_env()
ACCOUNTS = Accounts({OWNER.name: OWNER} if OWNER else {})
NOBODY = Password(Password.create(secrets.token_urlsafe(16)))  # unbekannte Namen rechnen genauso lange wie bekannte


class Setup:
    """Ersteinrichtung: Solange es keinen Verwalter gibt, legt ein einmaliger Link den ersten an.
    Er steht nur im Container-Log, damit auf einer oeffentlich erreichbaren Anlage kein Fremder schneller ist."""
    def __init__(self):
        self.lock, self.told = threading.Lock(), False
        self.renew()

    def renew(self):
        self.token, self.secret, self.told = secrets.token_urlsafe(32), base64.b32encode(secrets.token_bytes(20)).decode(), False

    @staticmethod
    def open():
        return not OWNER and not BROKEN and not benutzer.administrators()

    def tell(self):
        with self.lock:
            if not self.told:
                self.told = True
                # Englisch wie die README: Welche Sprache jemand spricht, ist hier noch nicht bekannt
                print(f"\n  Kerberos is not set up yet. Open this link in your browser, with your own address in front:\n\n"
                      f"    https://your-address/first/{self.token}\n\n  It works once.\n", file=sys.stderr, flush=True)

    def fits(self, token):
        return self.open() and hmac.compare_digest(token.encode(), self.token.encode())


SETUP = Setup()


def document(title, body, script=False):
    files = (["en.js"] if sprache.language() == "en" else []) + ["app.js"]
    tag = "".join(f'<script src="/static/{name}?v={VERSION}" defer></script>' for name in files) if script else ""
    others = " · ".join(f'<a href="/language/{key}" lang="{key}">{name}</a>' for key, name in sprache.NAMES.items() if key != sprache.language())
    body = body.replace("</main>", f'<p class="language">{others}</p></main>')  # app.js hat einen eigenen Umschalter
    return f"""<!DOCTYPE html>
<html lang="{sprache.language()}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="dark"><title>{title}</title><link rel="icon" href="/static/icon.svg?v={VERSION}">
<link rel="stylesheet" href="/static/app.css?v={VERSION}">{tag}</head>{body}</html>"""


def login_page(error="", user="", code=False):
    if BROKEN:
        error = tr("Der Zugang in der .env ist unvollständig. Was fehlt, steht im Container-Log.")
    e = lambda v: html.escape(v, quote=True)
    note = f'<p class="login-error" role="alert">{e(error)}</p>' if error else ""
    focus_user, focus_password = ("", " autofocus") if user else (" autofocus", "")
    if code:
        fields = """<label>TOTP-Code<input name="code" class="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9 ]{6,7}" maxlength="7" required autofocus></label>
<button class="primary">%s</button><a href="/login?neu">%s</a>""" % (tr("Bestätigen"), tr("Zurück zur Anmeldung"))
    else:
        fields = f"""<label>{tr("Benutzername")}<input name="user" autocomplete="username" autocapitalize="none" spellcheck="false" required value="{e(user)}"{focus_user}></label>
<label>{tr("Passwort")}<input name="password" type="password" autocomplete="current-password" required{focus_password}></label>
<button class="primary">{tr("Anmelden")}</button>"""
    return document(tr("Anmelden") + " · Kerberos", f"""<body class="login"><main>
<img src="/static/icon.svg?v={VERSION}" alt="" width="72" height="72"><h1>Kerberos</h1>{note}
<form method="post" action="/login">{fields}</form></main></body>""")


def welcome_page():
    return document(tr("Kerberos einrichten"), f"""<body class="login invite"><main><img src="/static/icon.svg?v={VERSION}" alt="" width="72" height="72">
<h1>{tr("Kerberos ist noch nicht eingerichtet")}</h1><p>{tr("Der Link zur Einrichtung steht im Log des Containers. So findest du ihn auf deinem Server:")}</p>
<p class="secret">docker compose logs web | grep address/first | tail -1</p><p>{tr("Setze die Adresse dieser Seite davor und öffne ihn hier im Browser.")}</p></main></body>""")


def invite_page(token, name="", secret="", error="", status="", first=False):
    e = lambda v: html.escape(v, quote=True)
    note = f'<p class="login-error" role="alert">{e(error)}</p>' if error else ""
    if not name:
        return document(tr("Einladung") + " · Kerberos", f"""<body class="login"><main><img src="/static/icon.svg?v={VERSION}" alt="" width="72" height="72">
<h1>{tr("Zugang eingerichtet") if status else tr("Einladung ungültig")}</h1><p>{e(status) or tr("Sie ist abgelaufen oder wurde schon benutzt. Bitte lass dir eine neue schicken.")}</p>
<p><a href="/login">{tr("Zur Anmeldung")}</a></p></main></body>""")
    link = f"otpauth://totp/Kerberos{'' if first else ':' + quote(name)}?secret={secret}&issuer=Kerberos"
    shown = " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))
    who = f"""<label>{tr("Benutzername")}<input name="username" autocomplete="username" autocapitalize="none" spellcheck="false" minlength="2" maxlength="32" required value="{e(name.strip())}" autofocus></label>""" if first else \
        f"""<input type="hidden" name="username" autocomplete="username" value="{e(name)}">"""
    task = tr("1. Lege einen Benutzernamen und ein Passwort mit mindestens {0} Zeichen fest. Gut sind mehrere zufällige Wörter.", MIN_PASSWORD) if first else \
        tr("1. Lege ein Passwort mit mindestens {0} Zeichen fest. Gut sind mehrere zufällige Wörter.", MIN_PASSWORD)
    app = tr("2. Füge Kerberos zu deiner Authenticator-App hinzu: am Handy {0}, sonst diesen Schlüssel von Hand eingeben (zeitbasiert, 6 Stellen):", f'<a href="{e(link)}">{tr("hier tippen")}</a>')
    return document(tr("Einladung") + " · Kerberos", f"""<body class="login invite"><main><img src="/static/icon.svg?v={VERSION}" alt="" width="72" height="72">
<h1>{tr("Kerberos einrichten") if first else tr("Willkommen, {0}", e(name))}</h1>{note}<form method="post" action="/{"first" if first else "invite"}/{e(token)}">
<p>{task}</p>
{who}
<label>{tr("Passwort")}<input name="password" type="password" autocomplete="new-password" minlength="{MIN_PASSWORD}" maxlength="200" required{"" if first else " autofocus"}></label>
<label>{tr("Passwort wiederholen")}<input name="again" type="password" autocomplete="new-password" maxlength="200" required></label>
<p>{app}</p>
<p class="secret">{e(shown)}</p>
<label>{tr("TOTP-Code aus der App")}<input name="code" class="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9 ]{{6,7}}" maxlength="7" required></label>
<button class="primary">{tr("Zugang einrichten")}</button></form></main></body>""")


def user_list():
    now = time.time()
    others = [{"name": name, "role": e["role"], "state": "active" if e["password"] else "invited" if e["until"] > now else "expired", "until": e["until"], "fixed": False}
              for name, e in sorted(benutzer.load().items(), key=lambda item: item[0].casefold())]
    return {"users": [*([{"name": OWNER.name, "role": "verwalter", "state": "active", "until": 0, "fixed": True}] if OWNER else []), *others], "roles": {role: tr(name) for role, name in benutzer.ROLES.items()}}


def change_user(action, form, account, confirm):
    """Liefert (Name, Einladung)."""
    name, role = str(form.get("name") or "").strip(), str(form.get("role"))
    known = benutzer.load()
    if action != "remove" and role not in benutzer.ROLES:
        raise UserError(tr("Bitte eine Rolle wählen."))
    if OWNER and name.casefold() == OWNER.name.casefold():
        raise UserError(tr("Dieser Benutzer steht in der .env und lässt sich hier nicht ändern."))
    if action == "invite":
        if not benutzer.name_ok(name):
            raise UserError(tr("Der Benutzername darf nur aus 2 bis 32 Buchstaben, Ziffern, Punkt, Binde- und Unterstrich bestehen."))
        if name not in known and (len(known) >= benutzer.MAX_USERS or name.casefold() in map(str.casefold, known)):
            raise UserError(tr("Diesen Benutzer gibt es schon, oder es sind zu viele."))
    elif name not in known:
        raise UserError(tr("Diesen Benutzer gibt es nicht mehr."))
    if name == account.name:
        raise UserError(tr("Den eigenen Zugang kann nur ein anderer Verwalter ändern."))
    confirm()
    token = secrets.token_urlsafe(32) if action == "invite" else ""
    if action == "invite":
        agent(users="invite", name=name, role=role, totp=base64.b32encode(secrets.token_bytes(20)).decode(), token=hashlib.sha256(token.encode()).hexdigest())
    else:
        agent(users=action, name=name, **({"role": role} if action == "role" else {}))
    SESSIONS.drop_user(name)  # neue Rechte gelten sofort, alte enden sofort
    return name, token


def missing_page():
    return document(tr("Nicht gefunden") + " · Kerberos", f"""<body class="login"><main>
<img src="/static/icon.svg?v={VERSION}" alt="" width="72" height="72"><h1>{tr("Diese Seite gibt es nicht")}</h1>
<p><a href="/">{tr("Zur Übersicht")}</a></p></main></body>""")


def app_page():
    return document("Kerberos", f"""<body><div id="app"></div>
<noscript><p class="empty">{tr("Für die Oberfläche muss JavaScript eingeschaltet sein.")}</p></noscript></body>""", script=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "web-ui"
    sys_version = ""
    timeout = 15

    def client(self):
        return self.headers.get("X-Real-IP", "-") if getattr(self, "headers", None) else "-"

    address_string = client

    @staticmethod
    def cookie(value, age, name="session"):
        return f"__Host-{name}={value}; Path=/; Max-Age={age}; HttpOnly; SameSite=Strict; Secure"

    def log_request(self, code="-", size="-"):
        if str(code) >= "400":  # die regelmaessigen Abfragen sollen das Log nicht fluten
            super().log_request(code, size)

    def reply(self, code, body="", ctype="text/html; charset=utf-8", **headers):
        raw = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        base = {
            "Content-Type": ctype,
            "Content-Length": str(len(raw)),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                                       "media-src 'self'; connect-src 'self'; form-action 'self'; "
                                       "base-uri 'none'; frame-ancestors 'none'; require-trusted-types-for 'script'",
            "Cross-Origin-Opener-Policy": "same-origin",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Permissions-Policy": "camera=(), microphone=(self), geolocation=(), payment=(), usb=()",
            "X-Robots-Tag": "noindex, nofollow, noarchive",
            "Strict-Transport-Security": "max-age=31536000",
        }
        for k, v in {**base, **{k.replace("_", "-"): v for k, v in headers.items()}}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)

    def changes(self, value, have):
        """Der ganze Stand nur, wenn er sich geaendert hat: Die Seite fragt alle 15 Sekunden."""
        status = value.pop("status")
        tag = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:16]
        self.json(200, {"tag": tag, "status": status, **({} if have == tag else value)})

    def json(self, code, value):
        self.reply(code, json.dumps(value, ensure_ascii=False), "application/json; charset=utf-8")

    def audit(self, event, success=True, **more):
        """Wer hat was wann von wo getan. Nie Passwoerter, Codes oder eingegebene Benutzernamen."""
        token = self.token()
        entry = {"event": event, "success": success, "client": self.client(), **more}
        name = SESSIONS.valid(token, touch=False)
        if name:
            entry.update(user=name, session=SESSIONS.key(token).hex()[:12])
        print("audit " + json.dumps(entry, ensure_ascii=False), file=sys.stderr, flush=True)
        agent(audit=entry)

    def audit_or_refuse(self, event, **more):
        """Fuer Zugriffe auf Aufnahmen und Listen: ohne Protokoll kein Zugriff."""
        try:
            self.audit(event, **more)
            return True
        except OSError as err:
            print(f"web-ui: Protokoll nicht geschrieben, Zugriff verweigert: {err}", file=sys.stderr, flush=True)
            self.reply(503, tr("Gerade nicht möglich, siehe Container-Log"))
            return False

    def try_audit(self, event, success=True, **more):
        try:
            self.audit(event, success, **more)
        except OSError as err:
            print(f"web-ui: Protokoll nicht geschrieben: {err}", file=sys.stderr, flush=True)

    def signed_in(self):
        # Das automatische Aktualisieren haelt eine verlassene Sitzung nicht am Leben
        return ACCOUNTS.get(SESSIONS.valid(self.token(), touch=self.headers.get("X-Background") != "1"))

    def confirm_code(self, account, code):
        """Frischer TOTP-Code fuer heikle Aenderungen, mit denselben Sperren wie bei der Anmeldung."""
        client = self.client()
        if SESSIONS.wait(client, account.name):
            raise UserError(tr("Zu viele falsche Codes. Bitte später noch einmal."))
        step = account.second.step(re.sub(r"\s", "", str(code or "")))
        if step is None:
            SESSIONS.record(client, False, account.name)
            self.try_audit("code", False)
            time.sleep(0.5)
            raise UserError(tr("Der Code ist falsch oder abgelaufen."))
        if not account.second.use(step):
            raise UserError(tr("Dieser Code wurde schon benutzt. Bitte den nächsten abwarten."))
        SESSIONS.record(client, True, account.name)

    def token(self, name="session"):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get(f"__Host-{name}")
        except CookieError:
            return ""
        return cookie.value if cookie else ""

    def listen(self, call_id):
        """Mithoeren: haengt sich an die wachsende Aufnahme, bis der Anruf endet."""
        path = live_recording(call_id)
        if not path:
            return self.reply(404, tr("Dieser Anruf wird nicht aufgezeichnet"))
        with open(path, "rb", buffering=0) as f:
            head = f.read(44) or b""
            if head[:4] != b"RIFF":
                return self.reply(404, tr("Noch kein Ton vorhanden"))
            if not self.audit_or_refuse("live-listen", call=call_id):
                return
            rate = int.from_bytes(head[24:28], "little")
            # Als Server-Sent Events: Diese Art Antwort reichen Cloudflare und nginx sofort
            # weiter, alles andere sammeln sie erst
            self.send_response(200)
            for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-store, no-transform"),
                         ("X-Accel-Buffering", "no"), ("X-Content-Type-Options", "nosniff")):
                self.send_header(k, v)
            self.end_headers()
            self.close_connection = True
            if self.command == "HEAD":
                return
            f.seek(max(44, 44 + (os.fstat(f.fileno()).st_size - 44) // 2 * 2))
            quiet, rest, checked = time.monotonic(), b"", 0.0
            try:
                self.wfile.write(f"event: rate\ndata: {rate}\n\n".encode())
                while time.monotonic() - quiet < 5:
                    if time.monotonic() - checked > 1:
                        if not SESSIONS.valid(self.token(), touch=False):
                            break
                        checked = time.monotonic()
                    data = rest + (f.read(8192) or b"")
                    whole = len(data) // 2 * 2  # 16 Bit je Wert
                    data, rest = data[:whole], data[whole:]
                    if data:
                        self.wfile.write(b"data: " + base64.b64encode(data) + b"\n\n")
                        quiet = time.monotonic()
                    else:
                        time.sleep(0.04)
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                pass

    def do_HEAD(self):
        self.do_GET()

    def choose_language(self):
        chosen = self.token("language")
        sprache.use(chosen if chosen in sprache.NAMES else sprache.wanted(self.headers.get("Accept-Language", "")))

    def do_GET(self):
        self.choose_language()
        path, _, query = self.path.partition("?")
        if path.startswith("/language/") and path[len("/language/"):] in sprache.NAMES:
            # Zurueck auf die Seite mit dem Link, aber nie zu einer fremden
            came = urlsplit(self.headers.get("Referer", ""))
            back = came.path if came.netloc == self.headers.get("Host") and re.fullmatch(r"/[\w./-]*", came.path) and not came.path.startswith("//") else "/"
            return self.reply(302, Location=back, Set_Cookie=self.cookie(path[len("/language/"):], 365 * 86400, "language"))
        if path == "/health":
            return self.reply(200, "ok", "text/plain")
        if path.startswith("/static/"):
            asset = ASSETS.get(path[len("/static/"):])
            if not asset:
                return self.reply(404, tr("Nicht gefunden"))
            return self.reply(200, *asset, Cache_Control="public, max-age=31536000, immutable")
        if SETUP.open():
            if path.startswith("/first/") and SETUP.fits(path[len("/first/"):]):
                return self.reply(200, invite_page(SETUP.token, " ", SETUP.secret, first=True))
            if path.startswith("/api/"):
                return self.json(401, {"error": tr("Bitte neu anmelden")})
            SETUP.tell()
            return self.reply(200 if path in ("/", "/login") else 404, welcome_page())
        if path.startswith("/first/"):
            return self.reply(302, Location="/login")
        if path.startswith("/invite/"):
            token = path[len("/invite/"):]
            name = benutzer.invited(hashlib.sha256(token.encode()).hexdigest())
            return self.reply(200 if name else 404, invite_page(token, name, benutzer.load()[name]["totp"]) if name else invite_page(token))
        signed_in = self.signed_in()
        if path == "/login":
            if signed_in:
                return self.reply(302, Location="/")
            if query == "neu":
                SESSIONS.drop_pending(self.token("login"))
                return self.reply(302, Location="/login", Set_Cookie=self.cookie("", 0, "login"))
            return self.reply(200, login_page(code=bool(SESSIONS.awaits_code(self.token("login")))))
        if not signed_in:
            if path.startswith("/api/") or path.startswith("/recordings/file/"):
                return self.json(401, {"error": tr("Bitte neu anmelden")})
            return self.reply(302, Location="/login")
        # Die Seiten selbst sind leer, geschuetzt sind die Daten. Ohne Eintrag gilt eine Adresse als verboten.
        if path.startswith("/api/") or path in ("/lists/listen.conf",) or path.startswith("/recordings/file/"):
            right = next((r for start, r in GET_RIGHTS if path == start or start.endswith("/") and path.startswith(start)), "")
            if not signed_in.may(right):
                return self.json(403, {"error": tr("Dafür fehlt dir die Berechtigung.")}) if right else self.json(404, {"error": tr("Nicht gefunden")})
        if path in ("/", "/calls/", "/lists/", "/admin/", "/live/", "/recordings/", "/setup/", "/sounds/") or re.fullmatch(r"/calls/[\w.-]+", path):
            self.reply(200, app_page())
        elif path in ("/calls", "/lists", "/recordings", "/admin", "/live", "/setup", "/sounds"):
            self.reply(302, Location=path + "/")
        elif path == "/api/state":
            self.changes(state(signed_in), parse_qs(query).get("have", [""])[0])
        elif path == "/api/config":
            self.json(200, config_state())
        elif path == "/api/users":
            self.json(200, user_list())
        elif path == "/api/sounds":
            self.json(200, {"sounds": sound_list()})
        elif path.startswith("/api/sounds/file/"):
            name = path[len("/api/sounds/file/"):]
            self.reply(200, sound_wav(name), "audio/wav") if name in anlage.available() else self.json(404, {"error": tr("Nicht gefunden")})
        elif path == "/api/config/export":
            current = anlage.active()
            if not current:
                return self.json(404, {"error": tr("Es gibt noch keine Einrichtung.")})
            if self.audit_or_refuse("config-export", version=str(current["version"])):
                self.reply(200, anlage.dump(current["config"]), "application/json; charset=utf-8",
                           Content_Disposition=f'attachment; filename="kerberos-version-{current["version"]}.json"')
        elif path == "/api/backup":
            if not anlage.active():
                return self.json(404, {"error": tr("Es gibt noch keine Einrichtung.")})
            if self.audit_or_refuse("backup-export"):
                self.send_response(200)
                for k, v in (("Content-Type", "application/zip"), ("Cache-Control", "no-store"), ("X-Accel-Buffering", "no"), ("X-Content-Type-Options", "nosniff"),
                             ("Content-Disposition", f'attachment; filename="kerberos-{time.strftime("%Y-%m-%d")}.zip"')):
                    self.send_header(k, v)
                self.end_headers()
                self.close_connection = True  # die Laenge steht erst am Ende fest
                if self.command != "HEAD":
                    write_backup(self.wfile)
        elif path == "/api/admin":
            self.json(200, MONITOR.details())
        elif path == "/api/live":
            running = live_calls()
            wanted = parse_qs(query).get("id", [""])[0]
            chosen = wanted or (running[0]["id"] if running else "")
            self.json(200, {"calls": running, "detail": call_detail(chosen) if chosen else None})
        elif path.startswith("/api/live/audio/"):
            self.listen(path[len("/api/live/audio/"):])
        elif path.startswith("/api/calls/"):
            detail = call_detail(path[len("/api/calls/"):])
            self.json(200, detail) if detail else self.json(404, {"error": tr("Diesen Anruf gibt es nicht mehr.")})
        elif path == "/lists/listen.conf":
            if not self.audit_or_refuse("lists-export"):
                return
            self.reply(200, render(load()), "text/plain; charset=utf-8",
                       Content_Disposition='attachment; filename="listen.conf"')
        elif path.startswith("/recordings/file/"):
            name = unquote(path[len("/recordings/file/"):])
            if not any(r["file"] == name for r in recordings()):
                return self.reply(404, tr("Nicht gefunden"))
            # Nicht jedes Vorspulen einzeln
            if self.headers.get("Range", "bytes=0-").startswith("bytes=0-") and not self.audit_or_refuse("recording-open", file=name):
                return
            # nginx liefert die Datei aus, damit Vorspulen funktioniert
            self.reply(200, ctype="audio/wav", X_Accel_Redirect="/_files/" + quote(name))
        else:
            self.reply(404, missing_page())

    def do_POST(self):
        self.choose_language()
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        # Grosses nur von Angemeldeten, die das Recht dazu haben
        sender = self.signed_in() if self.path in BIG_BODIES else None
        if not 0 <= length <= (BIG_BODIES[self.path] if sender and sender.may(POST_RIGHTS[self.path]) else MAX_BODY):
            self.close_connection = True
            return self.reply(413, tr("Anfrage ungültig"))
        body = self.rfile.read(length).decode("utf-8", "replace")
        if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
            return self.reply(403, tr("Anfrage von einer fremden Seite"))
        origin = self.headers.get("Origin")
        if origin is not None and urlsplit(origin).netloc != self.headers.get("Host"):
            return self.reply(403, tr("Anfrage von einer fremden Seite"))
        if self.path.startswith("/first/"):
            return self.first(self.path[len("/first/"):], parse_qs(body))
        if self.path == "/login":
            return self.login(parse_qs(body))
        if self.path.startswith("/invite/"):
            return self.join(self.path[len("/invite/"):], parse_qs(body))
        account = self.signed_in()
        if not account:
            return self.json(401, {"error": tr("Bitte neu anmelden")})
        # Eigene Kopfzeile: fremde Seiten koennen sie nicht mitschicken
        if self.headers.get("X-Requested-With") != "web-ui":
            return self.json(403, {"error": tr("Anfrage abgelehnt")})
        if self.path not in POST_RIGHTS:
            return self.json(404, {"error": tr("Nicht gefunden")})
        if not account.may(POST_RIGHTS[self.path]):
            return self.json(403, {"error": tr("Dafür fehlt dir die Berechtigung.")})
        try:
            form = json.loads(body or "{}")
            if not isinstance(form, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self.json(400, {"error": tr("Anfrage ungültig")})
        try:
            if self.path in ("/api/logout", "/api/logout-all"):
                everywhere = self.path == "/api/logout-all"
                self.try_audit("logout-all" if everywhere else "logout")
                SESSIONS.drop_all() if everywhere else SESSIONS.drop(self.token())
                return self.reply(200, "{}", "application/json", Set_Cookie=self.cookie("", 0), Clear_Site_Data='"cache", "storage"')
            if self.path == "/api/lists":
                before = load()
                change_list(form)
                self.audit("list-change", **list_difference(before, load()))
            elif self.path == "/api/lists/import":
                before = load()
                import_lists(form)
                self.audit("list-change", **list_difference(before, load()))
            elif self.path == "/api/switch":
                current, name, until = anlage.active(), form.get("id"), form.get("until")
                names = {t["id"]: t["name"] for t in current["config"]["times"] if t["kind"] == "manual"} if current else {}
                if not isinstance(name, str) or name not in names:
                    raise UserError(tr("Diesen Schalter gibt es nicht mehr."))
                if not anlage.until_ok(until):
                    raise UserError(tr("Der Zeitpunkt muss in der Zukunft liegen, höchstens ein Jahr."))
                agent(switch=name, until=until)
                end = "" if until in (0, anlage.FOREVER) else datetime.fromtimestamp(until).strftime(", %Y-%m-%d %H:%M")
                self.try_audit("switch", target=f"{'+' if until else '-'}{names[name]}{end}")
            elif self.path == "/api/system":
                value = form.get("value")
                if not system.check(value):
                    raise UserError(tr("Anfrage ungültig"))
                self.confirm_code(account, form.get("code"))
                agent(wait=30, system=value)
                self.try_audit("system-save", target=f"+{value['country']}, {value['keep']}")
                return self.json(200, config_state())
            elif self.path == "/api/sounds/restore":
                files = form.get("files")
                if not isinstance(files, dict) or not all(isinstance(files.get(codec_), str) for codec_ in ansagen.CODECS):
                    raise UserError(tr("Das ist keine Sicherung von Kerberos."))
                name = agent(wait=30, sound="restore", name=form.get("name"), label=str(form.get("label") or form.get("name")), text=str(form.get("text") or ""), user=account.name,
                             files={codec_: files[codec_] for codec_ in ansagen.CODECS}, set=form["set"] if type(form.get("set")) is int else None)
                self.try_audit("sound-restore", file=name)
                return self.json(200, {"name": name})
            elif self.path == "/api/recordings/delete":
                name = form.get("file")
                if not any(r["file"] == name for r in recordings()):
                    raise UserError(tr("Die Aufnahme gibt es nicht mehr."))
                self.audit("recording-delete", file=name)  # erst protokollieren, dann loeschen
                agent(delete=name)
            elif self.path == "/api/clear":
                what = form.get("what")
                if what not in ("calls", "recordings"):
                    raise UserError(tr("Anfrage ungültig"))
                if MONITOR.active_ids():
                    raise UserError(tr("Gerade läuft ein Anruf. Bitte danach leeren."))
                self.confirm_code(account, form.get("code"))
                self.audit(f"clear-{what}")  # erst protokollieren, dann loeschen
                count = agent(wait=60, clear=what)
                if count is None:
                    raise UserError(tr("Gerade läuft ein Anruf, oder Asterisk antwortet nicht. Es wurde nichts gelöscht."))
                return self.json(200, {"count": count})
            elif self.path.startswith("/api/sounds/"):
                action = self.path.rpartition("/")[2]
                name = change_sound(action, form, account)
                self.try_audit(f"sound-{action}", file=name)
                return self.json(200, {"sounds": sound_list(), "name": name})
            elif self.path.startswith("/api/users/"):
                action = self.path.rpartition("/")[2]
                name, token = change_user(action, form, account, lambda: self.confirm_code(account, form.get("code")))
                self.try_audit(f"user-{action}", target=name)
                return self.json(200, {**user_list(), "token": token})
            elif self.path == "/api/mail/save":
                value = {**post.EMPTY, **{k: v for k, v in (form.get("value") or {}).items() if k in post.EMPTY}} if isinstance(form.get("value") or {}, dict) else {}
                host = self.headers.get("Host", "")
                value["link"] = f"https://{host}" if re.fullmatch(r"[A-Za-z0-9.-]+(:\d+)?", host) else ""
                value["language"] = sprache.language()  # die Mails kommen in der Sprache, in der sie eingestellt wurden
                bad = post.check(value)
                if bad:
                    raise UserError(" ".join(bad))
                secret = str(form.get("password") or "")
                if value["on"] and not secret and (not post.has_password() or value["host"] != post.settings()["host"]):
                    raise UserError(tr("Bitte das Kennwort des Postfachs eintragen."))
                self.confirm_code(account, form.get("code"))
                agent(wait=60, mail="save", value=value, password=secret)
                self.try_audit("mail-save")
                return self.json(200, config_state())
            elif self.path == "/api/mail/test":
                if not post.settings()["host"]:
                    raise UserError(tr("Bitte zuerst das Postfach einrichten."))
                error = agent(wait=60, mail="test")
                self.try_audit("mail-test", not error)
                if error:
                    raise UserError(error)
                return self.json(200, config_state())
            elif self.path == "/api/config/check":
                value = anlage.upgrade(form.get("value"))
                bad = anlage.check(value)
                return self.json(200, {"problems": bad or anlage.problems(value), "hints": [] if bad else all_hints(value)})
            elif self.path == "/api/config/try":
                value, when = anlage.upgrade(form.get("value")), form.get("when")
                bad = anlage.check(value)
                if bad:
                    raise UserError(" ".join(bad[:3]))
                if not anlage.when_ok(when) or when["flow"] not in {"", *(f["id"] for f in value["flows"])}:
                    raise UserError(tr("Bitte Zeitpunkt und Tasten prüfen."))
                trace = probelauf.run(value, when)
                found = probelauf.outcome(trace)
                return self.json(200, {"trace": probelauf.told(value, trace, sound_label()), "outcome": found, "text": probelauf.told_outcome(value, found)})
            else:
                action = self.path.rpartition("/")[2]
                try:
                    more = change_config(action, form, account, lambda: self.confirm_code(account, form.get("code")))
                except NotApplied:
                    self.try_audit("config-publish", False)
                    raise
                self.try_audit("config-draft" if action == "restore" else f"config-{action}", **more)
                return self.json(200, config_state())
        except UserError as err:
            return self.json(400, {"error": str(err)})
        except OSError as err:
            print(f"web-ui: Speichern fehlgeschlagen: {err}", file=sys.stderr, flush=True)
            return self.json(500, {"error": tr("Speichern fehlgeschlagen, siehe Container-Log.")})
        self.json(200, state(account))

    @staticmethod
    def credentials_problem(client, secret, password, again, code):
        error = password_problem(password) or (tr("Die Passwörter sind verschieden.") if password != again else "")
        if not error and Totp(secret).step(re.sub(r"\s", "", code)) is None:
            SESSIONS.record(client, False)
            error = tr("Der TOTP-Code stimmt nicht. Ist der Schlüssel in der App eingetragen und die Uhr des Handys richtig?")
        return error

    def first(self, token, form):
        """Ersteinrichtung: legt den ersten Verwalter an."""
        name, password, again, code = (form.get(k, [""])[0].strip(" " if k == "username" else "") for k in ("username", "password", "again", "code"))
        client = self.client()
        if not SETUP.fits(token):
            return self.reply(404, missing_page())
        page = lambda status, error: self.reply(status, invite_page(SETUP.token, name or " ", SETUP.secret, error, first=True))
        if SESSIONS.wait(client):
            return page(429, tr("Zu viele Versuche. Bitte eine Minute warten."))
        error = "" if benutzer.name_ok(name) else tr("Der Benutzername darf nur aus 2 bis 32 Buchstaben, Ziffern, Punkt, Binde- und Unterstrich bestehen.")
        error = error or self.credentials_problem(client, SETUP.secret, password, again, code)
        if error:
            return page(400, error)
        try:
            agent(users="first", name=name, totp=SETUP.secret, password=Password.create(password))
        except OSError as err:
            print(f"web-ui: Einrichtung nicht gespeichert: {err}", file=sys.stderr, flush=True)
            return page(500, tr("Speichern fehlgeschlagen. Läuft der Asterisk-Container schon?"))
        SETUP.renew()  # Link und Schluessel gelten kein zweites Mal
        self.try_audit("user-first", target=name)
        self.reply(200, invite_page("", status=tr("Du kannst dich jetzt anmelden. Nimm dafür den nächsten Code aus der App.")))

    def join(self, token, form):
        """Eingeladener Benutzer legt Passwort und zweiten Faktor fest."""
        password, again, code = (form.get(k, [""])[0] for k in ("password", "again", "code"))
        token_hash, client = hashlib.sha256(token.encode()).hexdigest(), self.client()
        name = benutzer.invited(token_hash)
        if not name:
            return self.reply(404, invite_page(token))
        secret = benutzer.load()[name]["totp"]
        if SESSIONS.wait(client):
            return self.reply(429, invite_page(token, name, secret, tr("Zu viele Versuche. Bitte eine Minute warten.")))
        error = self.credentials_problem(client, secret, password, again, code)
        if error:
            return self.reply(400, invite_page(token, name, secret, error))
        try:
            agent(users="join", token=token_hash, password=Password.create(password))
        except OSError as err:
            print(f"web-ui: Einladung nicht angenommen: {err}", file=sys.stderr, flush=True)
            return self.reply(500, invite_page(token, name, secret, tr("Speichern fehlgeschlagen, bitte noch einmal versuchen.")))
        self.try_audit("user-join", target=name)
        self.reply(200, invite_page(token, status=tr("Du kannst dich jetzt anmelden. Nimm dafür den nächsten Code aus der App.")))

    def login(self, form):
        user, password, code = (form.get(k, [""])[0] for k in ("user", "password", "code"))
        second = "code" in form
        client = self.client()
        if BROKEN:
            return self.reply(503, login_page())
        target = (SESSIONS.awaits_code(self.token("login")) or "") if second else user if user in ACCOUNTS else "?" + user[:40]
        wait = SESSIONS.wait(client, target)
        if wait:
            self.try_audit("login-locked", False)
            return self.reply(429, login_page(tr("Zu viele Versuche. Bitte {0} Minuten warten.", math.ceil(wait / 60)) if wait > 60 else tr("Zu viele Versuche. Bitte eine Minute warten."), user, second), Retry_After=str(wait))
        if second:
            return self.confirm(client, re.sub(r"\s", "", code))
        # Immer beides pruefen, damit die Antwortzeit nicht verraet, was falsch war
        account = ACCOUNTS.get(user)
        right = (account.first if account else NOBODY).check(password)
        if not account or not right:
            SESSIONS.record(client, False, target)
            self.try_audit("login-password", False)
            time.sleep(0.5)
            return self.reply(401, login_page(tr("Die Anmeldedaten sind falsch."), user))
        # Fehlversuche bleiben gezaehlt, erst der richtige Code setzt sie zurueck
        self.try_audit("login-password")
        self.reply(303, Location="/login", Set_Cookie=self.cookie(SESSIONS.await_code(user), CODE_SECONDS, "login"))

    def confirm(self, client, code):
        """Zweiter Schritt: TOTP-Code, nur kurz nach dem richtigen Passwort."""
        token = self.token("login")
        account = ACCOUNTS.get(SESSIONS.awaits_code(token, attempt=True))
        if not account:
            return self.reply(401, login_page(tr("Bitte noch einmal von vorn anmelden.")), Set_Cookie=self.cookie("", 0, "login"))
        step = account.second.step(code)
        if step is None or not account.second.use(step):
            SESSIONS.record(client, False, account.name)
            self.try_audit("login-totp", False, target=account.name)
            time.sleep(0.5)
            again = bool(SESSIONS.awaits_code(token))
            return self.reply(401, login_page(tr("Der Code ist falsch oder abgelaufen.") if again else tr("Zu viele falsche Codes. Bitte noch einmal von vorn anmelden."), code=again))
        SESSIONS.drop_pending(token)
        SESSIONS.drop(self.token())  # eine alte Sitzung dieses Browsers endet hier
        SESSIONS.record(client, True, account.name)
        self.try_audit("login", target=account.name, agent=self.headers.get("User-Agent", "")[:150])
        self.reply(303, Location="/", Set_Cookie=self.cookie(SESSIONS.create(account.name), SESSION_SECONDS))


class Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64

    def handle_error(self, request, client_address):
        # Browser hat die Verbindung vorzeitig geschlossen: harmlos
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            super().handle_error(request, client_address)


def password_problem(password):
    """Warum ein Passwort nicht taugt, sonst leer."""
    lowered = password.lower()
    if len(password) < MIN_PASSWORD:
        return tr("Zu kurz, bitte mindestens {0} Zeichen. Gut sind mehrere zufällige Wörter.", MIN_PASSWORD)
    if len(password) > 200:
        return tr("Zu lang, höchstens 200 Zeichen.")
    if len(set(lowered)) < 6 or any(word in lowered for word in ("kerberos", "asterisk", "fritzbox", "passwort", "password", "12345", "qwertz")):
        return tr("Zu leicht zu erraten, bitte ein anderes wählen.")
    return ""


if __name__ == "__main__":
    for name in BROKEN:
        print(f"web-ui: {name} fehlt oder ist ungueltig, Anmeldung gesperrt", file=sys.stderr, flush=True)
    if SETUP.open():
        SETUP.tell()
    with Server(("", PORT), Handler) as server:
        MONITOR.start()
        print("web-ui: bereit", file=sys.stderr, flush=True)
        server.serve_forever()
