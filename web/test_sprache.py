# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web"""
import ast
import json
import os
import re
import unittest

import anlage
import benutzer
import server
import sprache

HERE = os.path.dirname(os.path.abspath(__file__))
PYTHON = [name for name in sorted(os.listdir(HERE)) if name.endswith(".py") and not name.startswith("test_")]
# Texte, die erst zur Laufzeit nachgeschlagen werden
LOOKED_UP = {*anlage.ROUTES.values(), *anlage.ORDERS.values(), *benutzer.ROLES.values(), *server.CONFIG_ANSWERS.values(), *(named["name"] for named in (*anlage.DEFAULT["phones"], *anlage.DEFAULT["flows"])), "Grundeinrichtung", "Musik", "Spots", "Ansagen"}
SAME = {"Whitelist", "Blacklist", "Spots"}  # heissen auf Englisch genauso


def read(*parts):
    with open(os.path.join(HERE, *parts), encoding="utf-8") as f:
        return f.read()


def python_texts(source):
    """Texte in tr("..."), und was sonst noch nach Deutsch aussieht."""
    used, stray = set(), []
    tree = ast.parse(source)
    inside = {id(n) for call in ast.walk(tree) if isinstance(call, ast.Call) and getattr(call.func, "id", "") in ("tr", "print", "ValueError") for a in call.args for n in ast.walk(a)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr" and isinstance(node.args[0], ast.Constant):
            used.add(node.args[0].value)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in inside and re.search("[äöüÄÖÜß„]", node.value):
            stray.append(node.value)
    return used, stray


def script_texts(source):
    """Dasselbe fuer app.js. Liefert auch, was ausserhalb von tr`...` noch nach Deutsch aussieht."""
    used, rest = set(), []

    def template(i):
        """Ab dem Zeichen hinter dem Gravis: (Text mit {0}, Stelle hinter dem Ende)."""
        text, count = "", 0
        while source[i] != "`":
            if source[i] == "\\":
                text, i = text + source[i + 1], i + 2
            elif source.startswith("${", i):
                text, count, i = text + "{%d}" % count, count + 1, code(i + 2, "}")
            else:
                text, i = text + source[i], i + 1
        return text, i + 1

    def code(i, end):
        while i < len(source) and source[i] != end:
            if source.startswith("//", i) and source[i - 1] in " \n\t":
                i = source.find("\n", i)
            elif source[i] == "{":
                i = code(i + 1, "}")
            elif source[i] == "`":
                marked = re.search(r"\btr$", source[max(0, i - 3):i])
                text, i = template(i + 1)
                (used.add if marked else rest.append)(text)
            elif source[i] == '"':
                found = re.compile(r'"((?:[^"\\]|\\.)*)"').match(source, i)
                rest.append(found[1])
                i = found.end()
            else:
                i += 1
        return i + 1

    code(0, "")
    return used, rest


class Language(unittest.TestCase):
    def setUp(self):
        self.addCleanup(sprache.use, "de")
        self.texts = sprache.TEXTS["en"]
        self.script, self.rest = script_texts(read("static", "app.js"))
        self.used = set(LOOKED_UP) | self.script
        self.stray = []
        for name in PYTHON:
            used, stray = python_texts(read(name))
            self.used |= used
            self.stray += stray

    def test_every_text_is_translated(self):
        self.assertEqual(sorted(self.used - self.texts.keys() - SAME), [])
        self.assertEqual(sorted(self.texts.keys() - self.used), [])  # nichts Altes

    def test_placeholders_match(self):
        for german, english in self.texts.items():
            places = lambda text: sorted(set(re.findall(r"\{\d\}|%[A-Za-z]", text)))
            self.assertEqual(places(german), places(english), german)
            self.assertEqual(german[:1] == " ", english[:1] == " ", german)
            self.assertEqual(german[-1:] == " ", english[-1:] == " ", german)
            self.assertNotRegex(english, "[äöüÄÖÜß„]")

    def test_nothing_german_is_left_out(self):
        self.assertEqual([t for t in self.rest if re.search("[äöüÄÖÜß„]", t)], [])
        self.assertEqual(sorted(set(self.stray) - LOOKED_UP - {*server.RIGHTS.values()}), [])

    def test_translate(self):
        self.assertEqual(sprache.tr("{0} Minuten", 5), "5 Minuten")
        sprache.use("en")
        self.assertEqual(sprache.tr("{0} Minuten", 5), "5 minutes")
        self.assertEqual(sprache.tr("{0}: Ansage fehlt.", "{1}"), "{1}: An announcement is missing.")  # Namen werden nie ersetzt
        self.assertEqual(anlage.days_text([1, 3]), "Mon, Wed")
        sprache.use("xx")
        self.assertEqual(sprache.language(), "de")

    def test_wanted(self):
        for header, language in (("", "de"), ("de-DE,de;q=0.9,en;q=0.8", "de"), ("en-US,en;q=0.9,de;q=0.8", "en"), ("fr-FR,fr;q=0.9", "en"),
                                 ("fr,de;q=0.5,en;q=0.3", "de"), ("de;q=0,en", "en"), (";;;,q=x", "en"), ("en;q=0.1,de;q=0.9", "de")):
            self.assertEqual(sprache.wanted(header), language, header)

    def test_file_is_sorted(self):
        self.assertEqual(list(json.loads(read("en.json"))), sorted(self.texts))
