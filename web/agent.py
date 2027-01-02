#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Helfer der Weboberflaeche mit den Rechten von Asterisk.

Der Webprozess laeuft als eigener Benutzer ohne Zugriff auf Asterisk und
pjsip.conf. Er kann diesen Helfer nur um die hier festgelegten Dinge bitten,
alle Angaben werden noch einmal geprueft.
"""
import base64
import json
import os
import re
import secrets
import socketserver
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

import anlage
import ansagen
import benutzer
import lists
import post
import sprache
import system

SOCKET = os.environ.get("AGENT_SOCKET", "/run/web-agent/agent.sock")
RECORDINGS = os.environ.get("RECORDINGS_DIR", "/opt/asterisk/recordings")
ASTERISK = os.environ.get("ASTERISK_CLI", "asterisk").split()
CALLS = os.environ.get("CALLS_FILE", "/var/log/asterisk/calls.csv")
EVENTS = os.environ.get("EVENTS_FILE", "/var/log/asterisk/cel-custom/cel.csv")
MESSAGES = os.environ.get("MESSAGES_FILE", "/var/log/asterisk/messages")
MAX_REQUEST = ansagen.MAX_WAV * 4 // 3 + 64 * 1024  # eine Ansage in Base64
AUDIT = os.environ.get("AUDIT_FILE", "/var/log/asterisk/kerberos-audit.log")
AUDIT_BYTES, AUDIT_FILES = 5 * 1024 * 1024, 5
AUDIT_LOCK = threading.Lock()
AUDIT_EVENTS = {"login", "login-password", "login-totp", "login-locked", "logout", "logout-all", "list-change",
                "lists-export", "recording-open", "recording-delete", "live-listen",
                "config-draft", "config-discard", "config-publish", "config-export", "code",
                "sound-add", "sound-edit", "sound-delete", "mail-save", "mail-test",
                "system-save", "switch", "cleanup", "clear-calls", "clear-recordings", "backup-export", "sound-restore",
                "user-first", "user-invite", "user-join", "user-role", "user-remove"}
AUDIT_FIELDS = {"event", "success", "client", "user", "session", "agent", "file", "call", "removed", "added", "version", "target"}
CONFIG_LOCK, REGISTER_SECONDS = threading.Lock(), 20
COMMANDS = {
    "registrations": "pjsip show registrations",
    "contacts": "pjsip show contacts",
    "channels": "core show channels concise",
    "channelstats": "pjsip show channelstats",
    "version": "core show version",
    "uptime": "core show uptime seconds",
}


def ask(request):
    if request["ask"] == "passwords":
        return sorted(anlage.passwords())  # nur die Kennzeichen
    command = COMMANDS.get(request["ask"])
    if request["ask"] == "channel" and re.fullmatch(r"PJSIP/[\w-]{1,80}", request["name"]):
        command = f"core show channel {request['name']}"
    if request["ask"] == "endpoint" and re.fullmatch(anlage.ID, request["box"], re.ASCII):
        command = f"pjsip show endpoint {request['box']}_endpoint"
    if not command:
        raise ValueError("unbekannte Abfrage")
    return run(command)


def run(command):
    done = subprocess.run([*ASTERISK, "-rx", command], capture_output=True, text=True, timeout=5,
                          stdin=subprocess.DEVNULL, errors="replace")
    return re.sub(r"\x1b\[[0-9;]*m", "", done.stdout) if done.returncode == 0 else ""


def save(request):
    data = {}
    for key in lists.LISTS:
        entries = request["save"][key]
        for number, name in entries.items():
            if lists.normalize(number) != number or not name or lists.clean_name(name) != name:
                raise ValueError("ungueltiger Eintrag")
        data[key] = entries
    lists.save(data)
    return True


def delete(request):
    name = request["delete"]
    if name != os.path.basename(name) or not re.search(r"\.wav(16)?$", name, re.IGNORECASE):
        raise ValueError("ungueltiger Dateiname")
    os.unlink(os.path.join(RECORDINGS, name))
    try:
        os.unlink(os.path.join(RECORDINGS, "stimme", name))
    except FileNotFoundError:
        pass
    return True


def audit(request):
    """Haengt an das Sicherheitsprotokoll an. Der Webprozess kann es lesen, aber nichts daran aendern."""
    entry = request["audit"]
    if entry.get("event") not in AUDIT_EVENTS or not entry.keys() <= AUDIT_FIELDS or not all(isinstance(v, (str, bool)) for v in entry.values()):
        raise ValueError("ungueltiger Protokolleintrag")
    line = json.dumps({"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}, ensure_ascii=False)  # Uhrzeit immer von hier
    if len(line) > 4000:
        raise ValueError("Protokolleintrag zu lang")
    with AUDIT_LOCK:
        if os.path.exists(AUDIT) and os.path.getsize(AUDIT) > AUDIT_BYTES:
            for number in range(AUDIT_FILES - 1, 0, -1):
                older = AUDIT if number == 1 else f"{AUDIT}.{number - 1}"
                if os.path.exists(older):
                    os.replace(older, f"{AUDIT}.{number}")
        with open(AUDIT, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    return True


def config(request):
    """Entwurf ablegen, verwerfen, veroeffentlichen. stamp ist der Stand, den der Benutzer gesehen hat."""
    action, user, note = request["config"], request.get("user", ""), request.get("note", "")
    if not all(isinstance(v, str) and len(v) <= 200 and (v.isprintable() or not v) for v in (user, note)):
        raise ValueError("ungueltige Angaben")
    with CONFIG_LOCK:
        draft = anlage.draft()
        if (draft["stamp"] if draft else "") != request.get("stamp"):
            return {"state": "changed"}
        target = anlage.path("entwurf.json")
        if action == "draft":
            value, new_passwords = request["value"], request.get("passwords", {})
            if anlage.check(value) or not all(map(anlage.password_ok, new_passwords.values())):
                raise ValueError("ungueltiger Aufbau")
            for line in value["lines"]:
                if str(line["id"]) in new_passwords:
                    line["password"] = anlage.add_password(new_passwords[str(line["id"])])
            new = anlage.entry(value, user, note, stamp=secrets.token_hex(8))
            anlage.write(target, anlage.dump(new))
            anlage.forget_passwords()
            return {"state": "ok"}
        if action == "discard":
            if draft:
                os.unlink(target)
                anlage.forget_passwords()
            return {"state": "ok"}
        if action == "publish" and draft:
            return publish(draft, user, target)
    raise ValueError("unbekannte Aktion")


def sound(request):
    """Eigene Ansagen anlegen, umbenennen, loeschen."""
    action, name = request["sound"], request.get("name")
    with CONFIG_LOCK:
        if action == "add":
            return ansagen.add(request["kind"], request["label"], request["text"], str(request["user"])[:60], base64.b64decode(request["audio"], validate=True), run, request.get("set"))
        if action == "restore":
            return ansagen.restore(name, request["label"], request["text"], str(request["user"])[:60], {codec: base64.b64decode(request["files"][codec], validate=True) for codec in ansagen.CODECS}, request.get("set"))
        if action == "edit" and name in anlage.available():
            ansagen.remember(name, request["label"], request["text"])
            return True
        if action == "delete":
            ansagen.delete(name)
            return True
    raise ValueError("unbekannte Aktion")


def mail(request):
    """Einstellungen fuer den Versand speichern oder ausprobieren."""
    if request["mail"] == "save":
        post.save(request["value"], request.get("password", ""))
        return True
    if request["mail"] == "test":
        return post.test()
    raise ValueError("unbekannte Aktion")


def switch(request):
    """Legt einen Schalter der aktiven Einrichtung um. Asterisk liest die Datei beim naechsten Anruf."""
    with CONFIG_LOCK:
        current = anlage.active()
        if not current or request["switch"] not in anlage.switches(current["config"]) or not anlage.until_ok(request["until"]):
            raise ValueError("unbekannter Schalter oder ungueltige Zeit")
        anlage.save_switches(current["config"], **{request["switch"]: request["until"]})
    return True


def settings(request):
    """Land und Aufbewahrung, siehe system.py."""
    value = request["system"]
    if not system.check(value):
        raise ValueError("ungueltige Angaben")
    with CONFIG_LOCK:
        anlage.write(anlage.path(system.FILE), anlage.dump(value))
        current = anlage.active()
        if current:  # fuer den naechsten Start, und sofort ohne laufende Anrufe zu stoeren
            anlage.write(anlage.path(anlage.DIALPLAN), anlage.render_dialplan(current["config"], current["version"]))
        run(f"dialplan set global LAND {value['country']}")
        trunk = system.COUNTRIES[value["country"]]
        run(f"dialplan set global VORWAHL {trunk}" if trunk else 'dialplan set global VORWAHL ""')
    return True


def cleanup():
    """Loescht Aufnahmen und Anrufe nach Ablauf der Aufbewahrung. Liefert, wie viel es war."""
    keep = system.settings()["keep"]
    if not keep:
        return 0
    gone, since = 0, time.time() - keep * 86400
    for folder in (RECORDINGS, os.path.join(RECORDINGS, "stimme")):
        for entry in os.scandir(folder) if os.path.isdir(folder) else ():
            if re.search(r"\.wav(16)?$", entry.name, re.IGNORECASE) and entry.is_file(follow_symlinks=False) and entry.stat().st_mtime < since:
                os.unlink(entry.path)
                gone += folder == RECORDINGS
    # Die Protokolle schreibt Asterisk. Nur ersetzen, solange niemand telefoniert, sonst fehlte eine Zeile
    number = lambda text: float(text) if re.fullmatch(r"\d+(\.\d+)?", text) else None
    for path, started in ((CALLS, lambda line: number(line.split(",")[0])), (EVENTS, lambda line: number(line.split(",")[0].strip('"')))):
        if not os.path.exists(path) or not re.search(r"(?m)^0 active channels", run("core show channels count")):
            continue
        lines = system.outdated(path, started, keep)
        gone += lines if path == CALLS else 0
    return gone


def clear(request):
    """Leert Anrufverlauf oder Aufnahmen auf einmal. Liefert, wie viel es war, None solange jemand telefoniert."""
    what = request["clear"]
    if what not in ("calls", "recordings"):
        raise ValueError("unbekannte Aktion")
    # Ein laufender Anruf schreibt noch ins Protokoll und in seine Aufnahme
    if not re.search(r"(?m)^0 active channels", run("core show channels count")):
        return None
    gone = 0
    if what == "calls":
        for path in (CALLS, EVENTS):
            if os.path.exists(path):
                with open(path, "r+", encoding="utf-8", errors="replace") as f:
                    gone += sum(not line.startswith("telefon,") for line in f) if path == CALLS else 0
                    f.truncate(0)
        return gone
    for folder in (os.path.join(RECORDINGS, "stimme"), RECORDINGS):
        for entry in list(os.scandir(folder)) if os.path.isdir(folder) else ():
            if re.search(r"\.wav(16)?$", entry.name, re.IGNORECASE) and entry.is_file(follow_symlinks=False):
                os.unlink(entry.path)
                gone += folder == RECORDINGS
    return gone


def tidy():
    """Jede Stunde aufraeumen, zuerst eine Stunde nach dem Start: Zeit, die Frist nach einem Update noch zu aendern."""
    while True:
        time.sleep(3600)
        try:
            gone = cleanup()
            if gone:
                audit({"audit": {"event": "cleanup", "success": True, "client": "-", "file": str(gone)}})
            if os.path.exists(MESSAGES) and os.path.getsize(MESSAGES) > 5 * 1024 * 1024:
                run("logger rotate")
                for name in os.listdir(os.path.dirname(MESSAGES)):
                    if re.fullmatch(re.escape(os.path.basename(MESSAGES)) + r"\.\d+", name) and not name.endswith(".0"):
                        os.unlink(os.path.join(os.path.dirname(MESSAGES), name))
        except Exception as err:  # das Aufraeumen darf den Helfer nie anhalten
            print(f"web-agent: Aufraeumen: {type(err).__name__}: {err}", file=sys.stderr, flush=True)


def users(request):
    action, name = request["users"], request.get("name")
    with CONFIG_LOCK:
        if action == "invite":
            benutzer.invite(name, request["role"], request["totp"], request["token"])
        elif action == "join":
            benutzer.accept(request["token"], request["password"])
        elif action == "first":
            benutzer.first(name, request["totp"], request["password"])
            anlage.translate_default()
        elif action == "role":
            benutzer.change(name, request["role"])
        elif action == "remove":
            benutzer.remove(name)
        else:
            raise ValueError("unbekannte Aktion")
    return True


def loaded(text, version):
    """Asterisk uebernimmt auch Unsinn ohne Fehlermeldung, deshalb nachsehen."""
    contexts = re.findall(r"(?m)^\[([\w-]+)\]$", text)
    for routine, app in (("nachricht", "Record"), ("aufzeichnen", "MixMonitor")):
        # Fehlt das Modul, legt Asterisk an dieser Stelle einfach auf
        about = run(f"core show application {app}") if f"Gosub({routine}," in text else app
        if app not in about or "not registered" in about:  # den Namen nennt auch die Fehlermeldung
            print(f"web-agent: {app} fehlt in Asterisk, der Ablauf ginge nicht. Ist das Image neu gebaut?", file=sys.stderr, flush=True)
            return False
    shown = run("dialplan show")
    return (re.search(rf"(?m)^\s*KERBEROS_VERSION={version}\s*$", run("dialplan show globals")) is not None
            and all(f"[ Context '{name}' " in shown for name in contexts))


def registered():
    """Nummern der angemeldeten Anschluesse."""
    return {int(m[1] or 1) for m in re.finditer(r"(?m)^\s*fritzbox(\d?)/\S+\s+\S+\s+Registered\b", run("pjsip show registrations"))}


def missing_lines(before, config, had):
    """Wartet auf die Anmeldung. Liefert neue, geaenderte oder vorher angemeldete Anschluesse, denen sie fehlt."""
    def login(c):
        addresses = {"": c["fritzbox"], **{box["id"]: box["address"] for box in c["boxes"]}}
        return {line["id"]: (addresses[line["box"]], line["box"], line["user"], line["password"]) for line in c["lines"]}
    old, new = login(before), login(config)
    wanted = {number for number, value in new.items() if old.get(number) != value or number in had}
    until = time.monotonic() + REGISTER_SECONDS
    while time.monotonic() < until:
        time.sleep(1)
        if wanted <= registered():
            return []
    fine = registered()
    return [anlage.line_title(line) for line in config["lines"] if line["id"] in wanted - fine]


def publish(draft, user, target):
    if anlage.problems(draft["config"], anlage.passwords()):
        raise ValueError("Entwurf hat Maengel")
    before = anlage.active()
    count = re.search(r"(\d+) active channel", run("core show channels count"))
    if not before or not count:
        return {"state": "down"}
    if int(count[1]):  # ein laufender Anruf landete sonst mitten im neuen Ablauf
        return {"state": "busy"}
    version = max([before["version"], *anlage.numbers()]) + 1

    # Nur Zugangsdaten zaehlen, bei einem neuen Namen muss sich nichts neu anmelden
    access = lambda c: (c["fritzbox"], [(box["id"], box["address"]) for box in c["boxes"]], [(line["id"], line["box"], line["user"], line["password"]) for line in c["lines"]])
    new_access, had, missing = access(draft["config"]) != access(before["config"]), registered(), []

    def apply(config, number):
        anlage.generate(config, number)
        if new_access:
            run("module reload res_pjsip.so")
        run("moh reload")
        run("dialplan reload")
        return loaded(anlage.render_dialplan(config, number), number)

    try:
        fine = apply(draft["config"], version)
        if fine and new_access:
            missing = missing_lines(before["config"], draft["config"], had)
            fine = not missing
        if fine:
            anlage.store(anlage.entry(draft["config"], user, draft["note"], version=version))
    except Exception as err:
        print(f"web-agent: Veroeffentlichen fehlgeschlagen: {type(err).__name__}: {err}", file=sys.stderr, flush=True)
        fine = False
    if not fine:
        # aktiv.json kann schon ersetzt sein, wenn erst danach etwas schiefging
        anlage.write(anlage.path("aktiv.json"), anlage.dump(before))
        if os.path.exists(anlage.path("versionen", f"{version}.json")):
            os.unlink(anlage.path("versionen", f"{version}.json"))
        return {"state": "failed", "missing": missing, "restored": apply(before["config"], before["version"])}
    anlage.save_switches(draft["config"])
    os.unlink(target)
    anlage.forget_passwords()
    return {"state": "ok", "version": version}


class Handler(socketserver.StreamRequestHandler):
    timeout = 10

    def handle(self):
        try:
            request = json.loads(self.rfile.readline(MAX_REQUEST))
            sprache.use(request.get("language"))
            action = next(f for key, f in (("ask", ask), ("save", save), ("delete", delete), ("audit", audit), ("config", config), ("sound", sound), ("mail", mail), ("system", settings), ("switch", switch), ("clear", clear), ("users", users)) if key in request)
            answer = {"result": action(request)}
        except Exception as err:  # jede Stoerung wird gemeldet, der Helfer laeuft weiter
            print(f"web-agent: abgelehnt oder fehlgeschlagen: {type(err).__name__}: {err}", file=sys.stderr, flush=True)
            answer = {"error": type(err).__name__}
        self.wfile.write(json.dumps(answer).encode() + b"\n")


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


if __name__ == "__main__":
    if os.path.exists(SOCKET):
        os.unlink(SOCKET)
    os.umask(0o117)  # Socket nur fuer Eigentuemer und Gruppe
    with Server(SOCKET, Handler) as server:
        os.umask(0o022)
        print("web-agent: bereit", file=sys.stderr, flush=True)
        threading.Thread(target=post.watch, daemon=True).start()
        threading.Thread(target=tidy, daemon=True).start()
        server.serve_forever()
