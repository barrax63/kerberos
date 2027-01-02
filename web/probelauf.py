# SPDX-License-Identifier: AGPL-3.0-or-later
"""Probelauf: geht eine gepruefte Einrichtung fuer einen gedachten Anruf durch, ohne Asterisk.

Muss denselben Weg nehmen wie der Waehlplan aus anlage.render_dialplan(). Zeit misst er nicht:
Die Hoechstdauer wirkt nur dort, wo es sonst kein Ende gaebe.
"""
from datetime import datetime, timedelta

import anlage
from sprache import tr

LOOPS = 20  # so oft geht es hoechstens zurueck zum Menue, danach gilt die Hoechstdauer als erreicht


class Ended(Exception):
    """Der Anruf ist zu Ende."""


class Limit(Exception):
    """Die Hoechstdauer ist erreicht."""


def holds(entry, now, manual):
    """Gilt diese Zeit gerade? Wie anlage.jumps()."""
    if entry["kind"] == "manual":
        return entry["id"] in manual
    if entry["kind"] == "dates":
        return any(first <= now.date().isoformat() <= last for first, last in entry["ranges"])
    hour, today, yesterday = now.strftime("%H:%M"), now.isoweekday(), (now - timedelta(days=1)).isoweekday()
    if entry["from"] < entry["to"]:
        return today in entry["days"] and entry["from"] <= hour < entry["to"]
    return today in entry["days"] and hour >= entry["from"] or yesterday in entry["days"] and hour < entry["to"]


def run(config, when):
    """Liefert den Weg [(Ablauf, Schluessel des Bausteins wie in app.js, Art, Wert)]."""
    now, keys, trace = datetime.fromisoformat(when["at"]), list(when["keys"]), []
    flows, times = {f["id"]: f for f in config["flows"]}, config["times"]
    loops = [0]

    def steps(items, at, flow, menu=None):
        for i, step in enumerate(items):
            kind, key = step["type"], f"{at}.{i}"
            note = lambda what, value=None: trace.append((flow, key, what, value))
            if kind == "say":
                note("say", step["sounds"])
            elif kind == "pause":
                note("pause", step["seconds"])
            elif kind == "play":
                note("play", step)
                if step["amount"] == "endless":
                    raise Limit
            elif kind == "ring":
                note("ring", step["phones"])
                if when["phones"] == "answered":
                    note("talk")
                    raise Ended
                note("busy" if when["phones"] == "busy" else "noanswer")
                if when["phones"] == "busy" and step["busy"]:
                    steps(step["busy"], f"{key}.b", flow, menu)
                    raise Ended
            elif kind in ("record", "voicemail"):
                note(kind)
            elif kind == "hangup":
                note("hangup")
                raise Ended
            elif kind == "flow":
                start(step["flow"], key, flow)
            elif kind == "back":
                note("back")
                ask(*menu)
            elif kind == "menu":
                ask(step, key, flow)
            elif kind == "repeat":
                # Jede Runde verliefe gleich, deshalb reicht eine
                note("repeat", step["times"])
                steps(step["steps"], f"{key}.s", flow, menu)
                if not step["times"]:
                    raise Limit
            elif kind == "switch":
                taken = choose(step)
                note("way", (step, taken))
                steps(step["else"] if taken is None else step["ways"][taken]["steps"], f"{key}.e" if taken is None else f"{key}.v{taken}", flow, menu)

    def choose(step):
        total = 0
        for i, way in enumerate(step["ways"]):
            if step["by"] == "random":
                total += way["when"]
                fits = when["dice"] <= total
            elif step["by"] == "time":
                fits = holds(next(t for t in times if t["id"] == way["when"]), now, when["manual"])
            else:
                fits = way["when"] == when[step["by"]]
            if fits:
                return i
        return None

    def ask(step, key, flow):
        loops[0] += 1
        if loops[0] > LOOPS:
            raise Limit
        menu = (step, key, flow)
        for _ in range(step["tries"]):
            trace.append((flow, key, "say", [step["sound"]]))
            pressed = keys.pop(0) if keys else None
            if pressed in step["keys"]:
                trace.append((flow, key, "key", pressed))
                steps(step["keys"][pressed], f"{key}.k{pressed}", flow, menu)
                raise Ended
            if pressed:
                trace.append((flow, key, "wrong", pressed))
                steps(step["wrong"], f"{key}.w", flow, menu)
        trace.append((flow, key, "nokey", None))
        if step["fallback"]:
            steps(step["keys"][step["fallback"]], f"{key}.k{step['fallback']}", flow, menu)
        else:
            steps(step["none"], f"{key}.n", flow, menu)
        raise Ended

    def start(name, key="", before=""):
        trace.append((before, key, "flow", name))
        try:
            steps(flows[name]["steps"], "b", name)
        except Limit:
            trace.append((name, "", "limit", None))
            steps(flows[name]["end"], "e", name)
        raise Ended

    choice = config["routes"].get(when["line"], config["routes"]["default"])[when["list"]]
    first = when["flow"] or next((choice[t["id"]] for t in times if t["id"] in choice and holds(t, now, when["manual"])), choice[""])
    try:
        start(first)
    except Ended:
        trace.append(("", "", "end", None))
    return trace


def outcome(trace):
    """Was ein Prueffall festhaelt."""
    kinds = {what for _, _, what, _ in trace}
    return {"ends": "talk" if "talk" in kinds else "voicemail" if "voicemail" in kinds else "hangup",
            "rings": sorted({phone for _, _, what, value in trace if what == "ring" for phone in value}), "recorded": "record" in kinds}


def told(config, trace, label):
    """Der Weg als Text: [{flow, key, text}]"""
    flows, phones, lists = ({x["id"]: x["name"] for x in config[key]} for key in ("flows", "phones", "lists"))
    names = {"time": {t["id"]: t["name"] for t in config["times"]}, "list": {k: tr(v) for k, v in anlage.ROUTES.items()}, "line": {str(line["id"]): anlage.line_title(line) for line in config["lines"]}}

    def way(step, taken):
        if taken is None:
            return tr("Weiche: sonst")
        found = step["ways"][taken]["when"]
        return tr("Weiche: {0}", tr("{0} Prozent", found) if step["by"] == "random" else names[step["by"]].get(found, found))

    texts = {
        "flow": lambda v: tr("Ablauf „{0}“", flows[v]), "say": lambda v: tr("Ansage: ") + ", ".join(map(label, v)), "pause": lambda v: tr("{0} Stille", anlage.duration(v)),
        "play": lambda v: tr("Wiedergabeliste „{0}“", lists[v["list"]]), "ring": lambda v: tr("Es klingelt: {0}", ", ".join(phones[p] for p in v)), "talk": lambda v: tr("Jemand hebt ab"),
        "busy": lambda v: tr("Besetzt"), "noanswer": lambda v: tr("Niemand hebt ab"), "record": lambda v: tr("Ab hier wird aufgezeichnet"), "voicemail": lambda v: tr("Voicemail, der Anrufer beendet sie mit #"),
        "hangup": lambda v: tr("Auflegen"), "back": lambda v: tr("Zurück zum Menü"), "repeat": lambda v: tr("{0}-mal wiederholen:", v) if v else tr("Bis zur Höchstdauer wiederholen:"),
        "way": lambda v: way(*v), "key": lambda v: tr("Taste {0}", v), "wrong": lambda v: tr("Falsche Taste {0}", v), "nokey": lambda v: tr("Keine Taste mehr"), "limit": lambda v: tr("Höchstdauer erreicht"), "end": lambda v: tr("Ende des Anrufs"),
    }
    return [{"flow": flow, "key": key, "text": texts[what](value)} for flow, key, what, value in trace]


def told_outcome(config, found):
    phones = {p["id"]: p["name"] for p in config["phones"]}
    parts = [{"talk": tr("Gespräch"), "voicemail": "Voicemail", "hangup": tr("aufgelegt")}[found["ends"]],
             tr("es klingelt {0}", ", ".join(phones.get(p, p) for p in found["rings"])) if found["rings"] else tr("nichts klingelt")]
    return ", ".join(parts + ([tr("wird aufgezeichnet")] if found["recorded"] else []))


def cases(config):
    """Alle Prueffaelle mit Ergebnis. got ist None, wenn es den Ablauf nicht mehr gibt."""
    out, flows = [], {f["id"] for f in config["flows"]}
    for case in config["cases"]:
        got = outcome(run(config, case["when"])) if case["when"]["flow"] in {"", *flows} else None
        fine = got == {**case["expect"], "rings": sorted(case["expect"]["rings"])}
        text = tr("Erwartet: {0}.", told_outcome(config, case["expect"])) + ("" if fine else " " + (tr("Jetzt: {0}.", told_outcome(config, got)) if got else tr("Den Ablauf gibt es nicht mehr.")))
        out.append({"id": case["id"], "name": case["name"], "fine": fine, "when": anlage.case_text(config, case["when"]), "text": text, "got": got})
    return out


def hints(config):
    """Was auffaellt, aber nicht gegen eine Veroeffentlichung spricht. Nur fuer gepruefte Einrichtungen."""
    return anlage.hints(config) + [tr("Prüffall „{0}“: {1}", case["name"], case["text"]) for case in cases(config) if not case["fine"]]
