# SPDX-License-Identifier: AGPL-3.0-or-later
"""E-Mail bei neuer Voicemail und auf Wunsch bei Aufnahmen aus der Hotline. Einstellungen liest server.py, verschickt wird nur aus agent.py.

Der Webprozess hat kein Internet und sieht das Kennwort des Postfachs nicht.
"""
import base64
import json
import os
import re
import smtplib
import socket
import ssl
import sys
import threading
import time
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

import anlage
import lists
import sprache
import system
from sprache import tr

SETTINGS, SECRET, STATE = "post.json", "post-zugang.json", "post-stand.json"
EMPTY = {"on": False, "host": "", "port": 465, "user": "", "from": "", "to": [], "attach": False, "hotline": False, "link": "", "language": "de"}
RECORDINGS = os.environ.get("RECORDINGS_DIR", "/opt/asterisk/recordings")
CALLS = os.environ.get("CALLS_FILE", "/var/log/asterisk/calls.csv")
SETTLE, MIN_SECONDS, GIVE_UP, TEST_PAUSE = 8, 2, 24 * 3600, 20
MAX_ATTACHMENT = 15 * 1024 * 1024  # gut acht Minuten. In der E-Mail ein Drittel mehr, viele Postfaecher nehmen hoechstens 25 MB
LOCK = threading.Lock()
ADDRESS = r"[A-Za-z0-9][A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]*@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+"


def matches(pattern, value, longest):
    return isinstance(value, str) and len(value) <= longest and re.fullmatch(pattern, value, re.ASCII) is not None


def check(value):
    """Verstaendliche Maengel der Einstellungen."""
    if not isinstance(value, dict) or value.keys() != EMPTY.keys() or not all(type(value[k]) is bool for k in ("on", "attach", "hotline")) \
            or not isinstance(value["to"], list) or len(value["to"]) > 5 or not (value["link"] == "" or matches(r"https://[A-Za-z0-9.-]+(:\d+)?", value["link"], 200)) or value["language"] not in sprache.NAMES:
        return [tr("Die Angaben sind unvollständig.")]
    problems = []
    if not value["on"] and not value["host"]:
        return []
    if not matches(r"([a-z0-9-]+\.)+[a-z][a-z0-9-]+", value["host"], 200):
        problems.append(tr("Der Postausgangsserver muss ein Name sein, zum Beispiel smtp.example.org."))
    if value["port"] not in (465, 587) or type(value["port"]) is not int:
        problems.append(tr("Als Port gehen nur 465 und 587, beide verschlüsselt."))
    if not (isinstance(value["user"], str) and 0 < len(value["user"]) <= 200 and value["user"].isprintable()):
        problems.append(tr("Der Benutzername des Postfachs fehlt."))
    if not matches(ADDRESS, value["from"], 200):
        problems.append(tr("Die Absenderadresse ist ungültig."))
    if not value["to"] or not all(matches(ADDRESS, a, 200) for a in value["to"]):
        problems.append(tr("Bitte mindestens eine gültige Empfängeradresse angeben."))
    return problems


def settings():
    found = anlage.raw(SETTINGS)
    if isinstance(found, dict):
        found = {"language": "de", "hotline": False, **found}  # fehlt in aelteren Einstellungen
    return found if isinstance(found, dict) and not check(found) else dict(EMPTY)


def state():
    found = anlage.raw(STATE)
    return found if isinstance(found, dict) else {}


def remember(**more):
    anlage.write(anlage.path(STATE), anlage.dump({**state(), **more}))


def has_password():
    return os.path.exists(anlage.path(SECRET))


def password():
    found = anlage.raw(SECRET)
    return found.get("password", "") if isinstance(found, dict) else ""


def save(value, new_password):
    if check(value) or not isinstance(new_password, str) or len(new_password) > 200 or not (new_password == "" or new_password.isprintable()):
        raise ValueError("ungueltige Einstellungen")
    with LOCK:
        before = settings()
        if new_password:
            anlage.write(anlage.path(SECRET), anlage.dump({"password": new_password}), 0o600)
        elif before["host"] and before["host"] != value["host"] and has_password():
            os.unlink(anlage.path(SECRET))  # ein Kennwort geht nie an einen anderen Server
        if value["on"] and not before["on"]:
            remember(until=[time.time(), ""], tries=0, next=0)  # aeltere Nachrichten nicht nachholen
        if value["hotline"] and not before["hotline"]:
            remember(hotline=time.time())  # auch hier nur, was ab jetzt kommt
        anlage.write(anlage.path(SETTINGS), anlage.dump(value))


def sign_in(server, user, secret):
    if (user + secret).isascii():
        return server.login(user, secret)
    # smtplib kann nur ASCII, nach RFC 4616 gilt hier UTF-8
    server.ehlo_or_helo_if_needed()
    code, answer = server.docmd("AUTH", "PLAIN " + base64.b64encode(f"\0{user}\0{secret}".encode()).decode())
    if code != 235:
        raise smtplib.SMTPAuthenticationError(code, answer)


def deliver(value, message):
    """Nur verschluesselt und mit geprueftem Zertifikat."""
    context = ssl.create_default_context()
    if value["port"] == 465:
        server = smtplib.SMTP_SSL(value["host"], 465, timeout=20, context=context)
    else:
        server = smtplib.SMTP(value["host"], 587, timeout=20)
    with server:
        if value["port"] == 587:
            server.starttls(context=context)
        sign_in(server, value["user"], password())
        server.send_message(message)


def explain(err):
    for kind, text in ((smtplib.SMTPAuthenticationError, tr("Das Postfach hat Benutzername oder Kennwort abgelehnt.")),
                       (smtplib.SMTPRecipientsRefused, tr("Der Server nimmt die Empfängeradresse nicht an.")),
                       (smtplib.SMTPSenderRefused, tr("Der Server nimmt die Absenderadresse nicht an.")),
                       (smtplib.SMTPNotSupportedError, tr("Der Server bietet keine verschlüsselte Anmeldung an.")),
                       (ssl.SSLError, tr("Die verschlüsselte Verbindung kam nicht zustande, passt der Port?")),
                       (socket.gaierror, tr("Der Postausgangsserver wurde nicht gefunden.")),
                       (TimeoutError, tr("Der Postausgangsserver antwortet nicht."))):
        if isinstance(err, kind):
            return text
    return tr("Der Versand ist fehlgeschlagen ({0}).", type(err).__name__)


def compose(value, subject, text, attachment=None, filename="nachricht.wav"):
    message = EmailMessage()
    message["Subject"], message["From"], message["To"] = subject, f"Kerberos <{value['from']}>", ", ".join(value["to"])
    message["Date"], message["Message-ID"] = formatdate(localtime=True), make_msgid(domain=value["from"].rpartition("@")[2])
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(text)
    if attachment:
        message.add_attachment(attachment, maintype="audio", subtype="wav", filename=filename)
    return message


def report(err=None):
    remember(last={"time": int(time.time()), "ok": err is None, "error": explain(err) if err else ""})
    if err:
        print(f"web-agent: E-Mail nicht verschickt: {type(err).__name__}: {err}", file=sys.stderr, flush=True)


def test():
    value = settings()
    if not value["host"]:
        raise ValueError("nicht eingerichtet")
    sprache.use(value["language"])
    with LOCK:
        if time.time() - state().get("tested", 0) < TEST_PAUSE:
            return tr("Bitte einen Moment warten, die letzte Testnachricht ist gerade erst raus.")
        remember(tested=time.time())
    try:
        deliver(value, compose(value, tr("Kerberos: Testnachricht"), tr("Der Versand funktioniert. Bei einer neuen Voicemail kommt eine E-Mail wie diese.") + f"\n\n{value['link']}\n"))
    except (OSError, smtplib.SMTPException, UnicodeError) as err:
        report(err)
        return explain(err)
    report()
    return ""


def call_of(number, start):
    """Zeile des Anrufs im Protokoll, sie entsteht beim Auflegen."""
    try:
        with open(CALLS, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 64 * 1024))
            rows = [line.split(",") for line in f.read().decode("utf-8", "replace").splitlines()]
    except OSError:
        return None
    for row in reversed(rows):
        if len(row) in (12, 13) and row[0].isdigit() and row[3].isdigit() and row[2] == number and int(row[0]) - 5 <= start <= int(row[0]) + int(row[3]) + 5:
            return row
    return None


def is_message(name):
    return name.endswith("-nachricht.wav16")


def from_hotline(row, config):
    """Ob der Anruf nur Ablaeufe durchlief, in denen weder ein Telefon klingelt noch eine Voicemail wartet. Wie isHotline in app.js."""
    flows = {flow["id"]: {step["type"] for step in anlage.every_step(flow)} for flow in config["flows"]}
    passed = row[11].split("+")
    return all(name in flows and not flows[name] & {"ring", "voicemail"} for name in passed)


def describe(name, info, value):
    """(Betreff, Text), None solange der Anruf noch laeuft, () wenn dazu keine E-Mail gehoert."""
    seconds = max(0, info.st_size - 44) // 32000
    start, digits = info.st_mtime - seconds, name.split("-")[0]
    number = f"+{digits}" if digits else ""
    row = call_of(number, start)
    if not row and time.time() - info.st_mtime < 120:
        return None
    config, message = anlage.active(), is_message(name)
    if not message and not (row and config and from_hotline(row, config["config"])):
        return ()
    known = next((entries[number] for entries in lists.load().values() if number in entries), "") if number else ""
    shown = system.national(number) or tr("unterdrückter Nummer")
    who = f"{known} ({shown})" if known else shown
    lines = [tr("Neue Nachricht von {0}", who) if message else tr("Neue Aufnahme aus der Hotline von {0}", who), "", time.strftime(tr("Aufgenommen am %d.%m.%Y um %H:%M Uhr"), time.localtime(start)), tr("Länge: {0} Minuten", f"{seconds // 60}:{seconds % 60:02d}")]
    line = next((e for e in config["config"]["lines"] if row and str(e["id"]) == row[10]), None) if config else None
    if line:
        lines.append(tr("Angerufen: {0}", anlage.line_title(line)))
    if value["attach"] and info.st_size > MAX_ATTACHMENT:
        lines.append(tr("Zu lang für einen Anhang."))
    if value["link"]:
        lines += ["", tr("Anhören: ") + value["link"] + (f"/calls/{row[6]}" if row and re.fullmatch(r"[\w.-]+", row[6]) else "/recordings/")]
    return (tr("Voicemail von {0}", known or shown) if message else tr("Hotline: Aufnahme von {0}", known or shown)), "\n".join(lines) + "\n"


def waiting(until, hotline=None):
    """Fertige Nachrichten nach dem letzten verschickten Stand, aelteste zuerst. hotline: ab wann auch andere Aufnahmen, None nie."""
    found = []
    try:
        for entry in os.scandir(RECORDINGS):
            if entry.name.endswith(".wav16") and entry.is_file(follow_symlinks=False):
                info = entry.stat()
                if not is_message(entry.name) and (hotline is None or info.st_mtime <= hotline):
                    continue
                if [info.st_mtime, entry.name] > until and time.time() - info.st_mtime > SETTLE:
                    found.append((info.st_mtime, entry.name, info))
    except OSError:
        pass
    return sorted(found, key=lambda e: e[:2])


def turn():
    """Eine Runde: verschickt, was ansteht. Klappt es nicht, spaeter noch einmal, hoechstens einen Tag lang."""
    value, now = settings(), state()
    if not value["on"] or time.time() < now.get("next", 0):
        return
    sprache.use(value["language"])
    for changed, name, info in waiting(now.get("until") or [time.time(), ""], now.get("hotline", time.time()) if value["hotline"] else None):
        done = {"until": [changed, name], "tries": 0, "next": 0}
        if (info.st_size - 44) / 32000 < MIN_SECONDS:
            remember(**done)
            continue
        text = describe(name, info, value)
        if text is None:
            return
        if not text:
            remember(**done)
            continue
        try:
            sound = None
            if value["attach"] and info.st_size <= MAX_ATTACHMENT:
                with open(os.path.join(RECORDINGS, name), "rb") as f:
                    sound = f.read()
            deliver(value, compose(value, *text, sound, "nachricht.wav" if is_message(name) else "aufnahme.wav"))
        except FileNotFoundError:  # inzwischen geloescht
            remember(**done)
            continue
        except (OSError, smtplib.SMTPException, UnicodeError) as err:
            report(err)
            tries = state().get("tries", 0) + 1
            if time.time() - changed > GIVE_UP:
                remember(**done)
            else:
                remember(tries=tries, next=time.time() + min(30 * 2 ** tries, 1800))
            return
        remember(**done)
        report()


def watch():
    while True:
        try:
            with LOCK:
                turn()
        except Exception as err:  # der Versand darf den Helfer nie anhalten
            print(f"web-agent: E-Mail: {type(err).__name__}: {err}", file=sys.stderr, flush=True)
        time.sleep(5)


def view():
    """Fuer die Oberflaeche, ohne Kennwort."""
    last = state().get("last")
    return {"settings": settings(), "password": has_password(), "last": last if isinstance(last, dict) else None}


if __name__ == "__main__":
    print(json.dumps(view(), indent=1))
