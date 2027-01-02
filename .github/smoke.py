"""Plays through a new installation in the real images: first setup, login, lists, publishing, converting a sound.

Runs inside the web container, goes through nginx like a visitor. LINK is the setup link from the log.
"""
import base64
import http.client
import io
import json
import math
import os
import re
import struct
import sys
import time
import urllib.parse
import wave

sys.path.insert(0, "/app")
import server  # noqa: E402

PASSWORD = "three green cats on the phone"
cookies, last = {}, 0


def ask(path, form=None, data=None):
    headers = {"Host": "kerberos.example.org", "X-Forwarded-Proto": "https", "Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items())}
    body = None
    if form is not None:
        body, headers["Content-Type"] = urllib.parse.urlencode(form), "application/x-www-form-urlencoded"
    if data is not None:
        body, headers["Content-Type"], headers["X-Requested-With"] = json.dumps(data), "application/json", "web-ui"
    connection = http.client.HTTPConnection("nginx", 8080, timeout=60)
    connection.request("POST" if body is not None else "GET", path, body, headers)
    answer = connection.getresponse()
    for value in answer.headers.get_all("Set-Cookie") or ():
        name, _, rest = value.partition("=")
        cookies[name] = rest.split(";")[0]
    text = answer.read().decode("utf-8", "replace")
    connection.close()
    return answer.status, text


def check(what, fine, more=""):
    print("ok  " if fine else "FAIL", what, flush=True)
    if not fine:
        sys.exit(str(more)[:1500])


def code(secret):
    """Every code works once, so wait for the next one if needed."""
    global last
    while int(time.time()) // 30 + 1 <= last:
        time.sleep(1)
    last = int(time.time()) // 30 + 1
    return server.Totp(secret).code(last)


for _ in range(20):  # nginx may still be starting
    try:
        status, page = ask("/")
        break
    except OSError:
        time.sleep(2)
check("setup is announced", "noch nicht eingerichtet" in page, page)
status, page = ask("/" + os.environ["LINK"])
check("setup link opens the form", status == 200 and "Benutzername" in page, page)
secret = re.search(r'class="secret">([A-Z2-7 ]+)<', page)[1].replace(" ", "")
status, page = ask("/" + os.environ["LINK"], form={"username": "anna", "password": PASSWORD, "again": PASSWORD, "code": code(secret)})
check("administrator created by the helper", status == 200 and "Zugang eingerichtet" in page, page)
ask("/login", form={"user": "anna", "password": PASSWORD})
status, page = ask("/login", form={"code": code(secret)})
check("login", status == 303 and "__Host-session" in cookies, page)
ask("/language/en")
status, page = ask("/")
check("English on request", 'lang="en"' in page and "/static/en.js" in page, page)

status, text = ask("/api/lists", data={"action": "save", "number": "0171 1234567", "name": "Test", "list": "blacklist"})
check("list entry", status == 200 and "+491711234567" in text, text)
status, text = ask("/api/admin")
check("Asterisk answers", status == 200 and json.loads(text)["running"], text)

sound = io.BytesIO()
with wave.open(sound, "wb") as f:
    f.setparams((1, 2, 16000, 0, "NONE", ""))
    f.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(i * 0.2))) for i in range(32000)))
status, text = ask("/api/sounds/add", data={"kind": "hinweis", "label": "Hinweis", "text": "", "audio": base64.b64encode(sound.getvalue()).decode()})
check("announcement converted to all codecs", status == 200, text)
notice = json.loads(text)["name"]

# Uses every application of the dialplan that the helper looks for before publishing
config = json.loads(ask("/api/config/export")[1])
config["lists"] = [{"id": "liste", "name": "Liste", "order": "shuffle", "first": False, "items": [[notice]], "inserts": []}]
config["times"] = [{"id": "urlaub", "name": "Urlaub", "kind": "manual"}]
config["flows"].append({"id": "test", "name": "Test", "limit": 60, "end": [], "steps": [
    {"type": "say", "sounds": [notice]}, {"type": "record", "mail": True}, {"type": "play", "list": "liste", "amount": "pieces", "count": 1},
    {"type": "switch", "by": "random", "ways": [{"when": 50, "steps": []}], "else": [{"type": "hangup"}]},
    {"type": "menu", "sound": notice, "seconds": 5, "tries": 2, "fallback": "", "keys": {"1": [{"type": "back"}]}, "wrong": [], "none": [
        {"type": "ring", "phones": ["haustelefon"], "seconds": 20, "list": "liste", "busy": [{"type": "hangup"}]},
        {"type": "say", "sounds": [notice]}, {"type": "voicemail", "seconds": 60}]}]})
config["routes"]["default"]["blacklist"] = {"": "test", "urlaub": "direkt"}
when = {"list": "blacklist", "line": "1", "at": "2027-08-02T10:00", "manual": [], "keys": "", "phones": "noanswer", "dice": 1, "flow": ""}
status, text = ask("/api/config/try", data={"value": config, "when": when})
check("trial run", status == 200 and json.loads(text)["outcome"] == {"ends": "voicemail", "rings": ["haustelefon"], "recorded": True}, text)
config["cases"] = [{"id": "fall", "name": "Fall", "when": when, "expect": json.loads(text)["outcome"]}]
status, text = ask("/api/config/draft", data={"stamp": "", "value": config, "note": "Test"})
check("draft", status == 200 and not json.loads(text)["problems"], text)
stamp = json.loads(text)["draft"]["stamp"]
status, text = ask("/api/config/publish", data={"stamp": stamp, "code": code(secret)})
check("published and loaded by Asterisk", status == 200 and json.loads(text)["active"]["version"] == 2, text)
status, text = ask("/api/switch", data={"id": "urlaub", "until": int(time.time()) + 600})
check("switch turned on", status == 200 and json.loads(text)["switches"][0]["until"] > time.time(), text)
status, text = ask("/api/backup")
check("backup", status == 200 and text.startswith("PK") and f"ansagen/{notice}.g722" in text, text[:200])
print("all fine")
