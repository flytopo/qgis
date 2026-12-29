# -*- coding: utf-8 -*-
"""Idiomas do plugin: nenhuma frase fora do t(), nenhuma sem inglês e espanhol, campos iguais."""
import ast
import configparser
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)

from flytopo import core, i18n  # noqa: E402

FILES = ("api.py", "core.py", "plugin.py", "store.py", "ui.py", "__init__.py")
FIELD = re.compile(r"\{(\w+)\}")
# Textos que não mudam de idioma (nome do programa, também em duas cores, cabeçalhos, comparações com a resposta do servidor).
TECHNICAL = {"FlyTopo", "Fly Topo", "FlyTopoDock", "Content-Type", "Accept", "Authorization", "Bearer ", "Prefer", "Studio", "Teams",
             "row-level security", "Basic", "Polygon"}
CSS = re.compile(r"\dpx|#ft")  # folha de estilo do painel (ui.py)


def scan(name):
    """(chamadas do t() [(texto, campos, linha)], frases soltas)."""
    with open(os.path.join(ROOT, "flytopo", name), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    keys, skip, loose = [], set(), []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node):
            skip.add(id(node.body[0].value))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t":
            arg = node.args[0]
            if not isinstance(arg, ast.Constant):
                loose.append(f"{name}:{node.lineno} t() sem texto fixo")
                continue
            skip.add(id(arg))
            keys.append((arg.value, sorted(k.arg for k in node.keywords), f"{name}:{node.lineno}"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip and node.value not in TECHNICAL and not CSS.search(node.value):
            text = re.sub(r"<[^>]*>?", " ", node.value)
            if re.search(r"[^\W\d_]{2,} [^\W\d_]|[À-ÿ]", text) or re.fullmatch(r"[A-ZÀ-Ý][a-zà-ÿ]{2,}\.?", text.strip()):
                if text.strip() not in TECHNICAL:
                    loose.append(f"{name}:{node.lineno} {node.value}")
    return keys, loose


class Idiomas(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_lang, None)

    def test_toda_frase_passa_pelo_t(self):
        self.assertEqual([x for f in FILES for x in scan(f)[1]], [])

    def test_tudo_traduzido_e_nada_sobrando(self):
        keys = {k for f in FILES for k, _p, _w in scan(f)[0]}
        self.assertGreater(len(keys), 40)
        self.assertEqual(sorted(keys - set(i18n.TEXTS)), [], "sem tradução")
        self.assertEqual(sorted(set(i18n.TEXTS) - keys), [], "tradução que o código não usa mais")

    def test_campos_iguais(self):
        for f in FILES:
            for key, params, where in scan(f)[0]:
                self.assertEqual(sorted(set(FIELD.findall(key))), params, where)
        for key, pair in i18n.TEXTS.items():
            self.assertEqual(len(pair), 2, key)
            for text in pair:
                self.assertEqual(sorted(FIELD.findall(text)), sorted(FIELD.findall(key)), key)
                self.assertNotRegex(text, r"(?i)whatsapp|\bpix\b")

    def test_idioma_do_qgis(self):
        self.assertEqual([i18n.from_locale(x) for x in ("pt_BR", "pt_PT", "es_MX", "es", "en_US", "fr", "")],
                         ["pt", "pt", "es", "es", "en", "en", "en"])
        self.assertEqual(i18n.lang(), "pt")  # sem QGIS

    def test_textos_nos_tres_idiomas(self):
        total = {"missions": 3, "missing": 1, "time_min": 25, "distance_m": 8400, "batteries": 4, "area_m2": 100000, "photos": 0}
        self.assertEqual(core.totals_text(total), "Missões: 3 · 25 min · 8,4 km · baterias: 4 · 10,0 ha (1 sem resumo: abra no Planner e salve de novo)")
        i18n.set_lang("en")
        self.assertEqual(core.totals_text(total), "Missions: 3 · 25 min · 8.4 km · batteries: 4 · 10.0 ha (1 without a summary: open in the Planner and save again)")
        self.assertEqual(core.tier_label(None), "Starter (free)")
        i18n.set_lang("es")
        self.assertIn("8,4 km", core.totals_text(total))
        self.assertEqual(core.tier_label("trial"), "Prueba PRO")

    def test_metadata_nos_tres_idiomas(self):
        cp = configparser.ConfigParser()
        cp.read(os.path.join(ROOT, "flytopo", "metadata.txt"), encoding="utf-8")
        for field in ("description", "about", "tags"):
            self.assertEqual(len({cp.get("general", f) for f in (field, f"{field}[pt]", f"{field}[es]")}), 3)


if __name__ == "__main__":
    unittest.main()
