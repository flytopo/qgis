# -*- coding: utf-8 -*-
"""python -m unittest discover -s qgis-plugin/tests (sem QGIS)."""
import base64
import hashlib
import json
import os
import sys
import threading
import unittest
from urllib import request as urlrequest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from flytopo import api, core  # noqa: E402


def b64dec(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode("utf-8")


class Core(unittest.TestCase):
    def test_pkce(self):
        v, c, st = core.new_pkce()
        self.assertEqual(len(c), 43)
        self.assertGreaterEqual(len(v), 43)
        self.assertEqual(c, core.b64url(hashlib.sha256(v.encode()).digest()))
        self.assertRegex(st, r"^[A-Za-z0-9_-]{16,128}$")

    def test_login_url_pede_o_plugin(self):
        u = core.login_url(5555, "s" * 32, "c" * 43, site="https://x")
        self.assertTrue(u.startswith("https://x/desktop-login?"))
        self.assertIn("app=qgis", u)

    def test_login_page(self):
        ok, bad = core.login_page(True), core.login_page(False)
        self.assertIn("Tudo certo!", ok)
        self.assertIn("Link inválido", bad)
        self.assertIn("replaceState", ok)

    def test_callback(self):
        self.assertEqual(core.read_callback("/callback?code=abc&state=xyz", "xyz"), "abc")
        self.assertIsNone(core.read_callback("/callback?code=abc&state=outro", "xyz"))
        self.assertIsNone(core.read_callback("/outra?code=abc&state=xyz", "xyz"))

    def test_planner_url_igual_ao_que_o_site_le(self):
        ring = [(-51.52, -9.164), (-51.5158, -9.1636), (-51.515, -9.166), (-51.52, -9.164)]
        u = core.planner_url({"name": "  Talhão   3 ", "ring": ring}, site="https://x")
        self.assertTrue(u.startswith("https://x/planner#qgis="))
        data = json.loads(b64dec(u.split("#qgis=")[1]))
        self.assertEqual(data["v"], 1)
        self.assertEqual(data["name"], "Talhão 3")
        self.assertEqual(len(data["area"]), 3)
        self.assertNotIn("zones", data)

    def test_furos_e_corredor_no_link(self):
        ring = [(-51.52, -9.16), (-51.51, -9.16), (-51.51, -9.17), (-51.52, -9.16)]
        hole = [(-51.515, -9.162), (-51.514, -9.162), (-51.514, -9.163), (-51.515, -9.162)]
        d = json.loads(b64dec(core.planner_url({"name": "A", "ring": ring, "holes": [hole]}).split("#qgis=")[1]))
        self.assertEqual([len(z) for z in d["zones"]], [3])
        d = json.loads(b64dec(core.planner_url({"name": "Estrada", "line": ring[:2]}).split("#qgis=")[1]))
        self.assertEqual(d["line"], [[-51.52, -9.16], [-51.51, -9.16]])
        self.assertNotIn("area", d)

    def test_furo_detalhado_vai_simplificado_por_fora(self):
        import math
        import random
        rnd = random.Random(7)
        def shape(n, rx, ry, noise):
            pts = []
            for i in range(n):
                a, k = 2 * math.pi * i / n, 1 - noise * rnd.random()
                pts.append((-51 + rx * k * math.cos(a) / 97300, -29 + ry * k * math.sin(a) / 111195))
            return pts
        def area(p):
            return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2
        for n, rx, ry, noise in ((13, 40, 40, 0), (500, 60, 60, 0), (1200, 300, 20, 0.3), (3000, 900, 700, 0.5), (200, 100, 2, 0.1)):
            hole = shape(n, rx, ry, noise)
            for h in (hole, hole[::-1], hole + hole[:1]):
                out = core.clean_holes([h])[0]
                self.assertLessEqual(len(out), 2 * core.HOLE_SIDES)
                self.assertLess(area(out), area(core.convex_hull(hole)) * 1.08)
                for x, y in hole:  # nenhuma parte do furo fica de fora
                    for (ax, ay), (bx, by) in zip(out, out[1:] + out[:1]):
                        self.assertGreaterEqual((bx - ax) * (y - ay) - (by - ay) * (x - ax), 0)
        ele = [(-51, -29), (-50.99, -29), (-50.99, -28.995), (-50.995, -28.995), (-50.995, -28.99), (-51, -28.99)]
        self.assertEqual(core.clean_holes([ele]), [[list(p) for p in ele]])  # furo simples não muda
        with self.assertRaises(ValueError):
            core.clean_holes([[(-51, -29), (-51.1, -29), (-51.1, -9.1)]] * 31)

    def test_link_grande_demais_avisa(self):
        ring = [(-51 + i * 1e-5, -29 + (i % 2) * 1e-5) for i in range(100)]
        orig, core.MAX_LINK = core.MAX_LINK, 1000
        self.addCleanup(setattr, core, "MAX_LINK", orig)
        with self.assertRaises(ValueError):
            core.planner_url({"name": "A", "ring": ring})
        core.MAX_LINK = orig
        self.assertNotIn("</script>", core.redirect_page(core.planner_url({"name": "</script>", "ring": ring})).replace("</script>", "", 1))

    def test_nomes_sem_repetir(self):
        self.assertEqual(core.unique_names(["Talhão 1", "", "talhão 1", " Talhão  1"], "Lavoura"),
                         ["Talhão 1", "Lavoura 2", "talhão 1 (2)", "Talhão 1 (3)"])
        self.assertEqual(core.guess_name_field(["fid", "AREA", "NM_TALHAO", "Nome"]), "Nome")
        self.assertEqual(core.guess_name_field(["fid", "NM_TALHAO"]), "NM_TALHAO")
        self.assertIsNone(core.guess_name_field(["fid"]))

    def test_linha_da_missao(self):
        ring = [(-51.52, -9.16), (-51.51, -9.16), (-51.51, -9.17)]
        row = core.mission_row("U", {"name": "A", "ring": ring, "holes": [ring]}, "P")
        self.assertEqual((row["config"]["missionType"], row["project_id"], len(row["polygon"])), ("area", "P", 3))
        zone = row["config"]["shapes"]["zones"][0]
        self.assertEqual((zone["kind"], zone["margin"], zone["name"]), ("polygon", 10, "Recorte 1"))
        self.assertRegex(zone["id"], r"^[\w-]{1,40}$")
        row = core.mission_row("U", {"name": "R", "line": ring})
        self.assertEqual((row["config"]["missionType"], row["polygon"], len(row["config"]["shapes"]["corridor"]["coords"])), ("corridor", None, 3))
        self.assertEqual(core.mission_line({"type": "area"}, 12.4), "12,40 ha · falta concluir no Planner")

    def test_ring_invalido(self):
        with self.assertRaises(ValueError):
            core.clean_ring([(500000, 6800000), (500100, 6800000), (500100, 6800100)])
        with self.assertRaises(ValueError):
            core.clean_ring([(-51, -29), (-51.1, -29)])

    def test_resumo_e_soma(self):
        s = {"v": 1, "timeMin": 12.5, "distanceM": 4200, "batteries": 2, "photos": 100, "areaM2": 50000, "route": [[-9.1, -51.5], [-29.2, -51.6]]}
        m = [{"summary": s}, {"summary": s}, {"summary": None}]
        t = core.totals(m)
        self.assertEqual((t["missions"], t["missing"], t["batteries"]), (3, 1, 4))
        self.assertEqual(core.mission_summary(s)["route"][0], (-51.5, -9.1))
        self.assertIn("8,4 km", core.totals_text(t))
        self.assertIn("1 sem resumo", core.totals_text(t))
        self.assertEqual(core.mission_area([[-51, -29], [-51.1, -29], [-51.1, -9.1]])[0], (-51.0, -29.0))

    def test_planos(self):
        self.assertTrue(core.tier_has_pro("trial"))
        self.assertFalse(core.tier_has_pro("starter"))
        self.assertEqual(core.tier_label(None), "Starter (grátis)")


class Mem:
    def __init__(self, v=None): self.v = v
    def load(self): return self.v
    def save(self, t): self.v = t
    def clear(self): self.v = None


class Sessao(unittest.TestCase):
    def rodar(self, fake):
        orig, api._http = api._http, fake
        self.addCleanup(setattr, api, "_http", orig)

    def test_sem_internet_o_login_continua(self):
        def fora(*_a, **_k): raise api.FlyTopoOffline("sem rede")
        self.rodar(fora)
        store = Mem("RT")
        with self.assertRaises(api.FlyTopoOffline):
            api.Session(store).token()
        self.assertEqual(store.v, "RT")

    def test_sessao_recusada_sai_e_avisa(self):
        def recusa(*_a, **_k): raise api.FlyTopoError("inválida")
        self.rodar(recusa)
        store = Mem("RT")
        with self.assertRaises(api.FlyTopoError) as e:
            api.Session(store).require()
        self.assertIn("Entre com a sua conta", str(e.exception))
        self.assertIsNone(store.v)

    def test_missoes_em_paginas_sem_as_excluidas(self):
        urls = []
        def fake(_m, url, *_a, **_k):
            urls.append(url)
            return [{"id": i} for i in range(api.PAGE if "offset=0" in url else 5)]
        self.rodar(fake)
        s = api.Session(Mem())
        s.apply({"access_token": "AT"})
        self.assertEqual(len(s.missions()), api.PAGE + 5)
        self.assertEqual(len(urls), 2)
        self.assertTrue(all("deleted_at=is.null" in u for u in urls))

    def test_sair_so_deste_computador(self):
        urls = []
        self.rodar(lambda _m, url, *_a, **_k: urls.append(url))
        s = api.Session(Mem())
        s.apply({"access_token": "AT"})
        s.logout()
        self.assertTrue(urls[0].endswith("/logout?scope=local"))


class LoginPeloNavegador(unittest.TestCase):
    """O fluxo inteiro, com o navegador e o servidor de mentira."""

    def test_fluxo(self):
        chamadas = []

        def fake_http(method, url, body=None, token=None, extra=None, timeout=30):
            chamadas.append((url.split("/")[-1], body))
            if url.endswith("/functions/v1/desktop-auth"):
                assert body["action"] == "redeem" and body["code"] == "CODIGO"
                return {"email": "a@b.c", "token_hash": "HASH"}
            if "/auth/v1/verify" in url:
                assert body == {"type": "magiclink", "token_hash": "HASH"}
                return {"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "user": {"email": "a@b.c"}}
            raise AssertionError(url)

        def fake_browser(url):
            # O "site" devolve o código ao 127.0.0.1, como o DesktopLogin.tsx.
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(url).query)
            cb = f"http://127.0.0.1:{q['port'][0]}/callback?code=CODIGO&state={q['state'][0]}"
            threading.Thread(target=lambda: urlrequest.urlopen(cb, timeout=5).read(), daemon=True).start()
            return True

        orig = api._http
        api._http = fake_http
        try:
            s = api.login_in_browser(timeout_s=10, open_url=fake_browser)
        finally:
            api._http = orig
        self.assertEqual(s["access_token"], "AT")

        class Mem:
            v = None
            def load(self): return self.v
            def save(self, t): self.v = t
            def clear(self): self.v = None

        store = Mem()
        sess = api.Session(store)
        sess.apply(s)
        self.assertEqual(store.v, "RT")
        self.assertEqual(sess.token(), "AT")
        self.assertEqual(sess.email, "a@b.c")


class Update(unittest.TestCase):
    R = [[-51.52, -29.16], [-51.51, -29.16], [-51.51, -29.17], [-51.52, -29.17]]
    H = [[-51.516, -29.163], [-51.515, -29.163], [-51.515, -29.164], [-51.516, -29.164]]

    def item(self, **k):
        return {"fid": 3, "part": 1, "ring": self.R, "holes": [], "name": "A", **k}

    def test_link_sees_outline_and_holes(self):
        link = core.new_link("L", self.item(holes=[self.H]), True)
        self.assertFalse(core.link_changed(link, self.item(holes=[self.H])))
        self.assertTrue(core.link_changed(link, self.item()))
        moved = [[-51.5201, -29.16]] + self.R[1:]
        self.assertTrue(core.link_changed(link, self.item(ring=moved, holes=[self.H])))
        # quem mandou sem os furos não é avisado quando só o furo muda
        self.assertFalse(core.link_changed(core.new_link("L", self.item(holes=[self.H]), False), self.item(holes=[self.H, self.H])))
        # recorte desenhado depois do envio, com a opção desmarcada, conta: ela não tinha o que recusar
        self.assertTrue(core.link_changed(core.new_link("L", self.item(), False), self.item(holes=[self.H])))

    def test_edited_in_planner(self):
        link = core.new_link("L", self.item(), True)
        sent = core.mission_row("U", self.item(), None)
        self.assertFalse(core.edited_in_planner(link, {"type": "area", "polygon": sent["polygon"]}))
        self.assertTrue(core.edited_in_planner(link, {"type": "area", "polygon": [[-51.6, -29.16]] + self.R[1:]}))
        self.assertTrue(core.edited_in_planner(link, {"type": "area", "polygon": None}))
        # recorte alargado, apagado ou virado círculo no Planner
        link = core.new_link("L", self.item(holes=[self.H]), True)
        sent = core.mission_row("U", self.item(holes=[self.H]), None)
        zones = sent["config"]["shapes"]["zones"]
        m = {"type": "area", "polygon": sent["polygon"], "zones": zones + [{"id": "z1", "kind": "circle"}]}
        self.assertFalse(core.edited_in_planner(link, m))
        wide = [{**zones[0], "coords": [[-51.517, -29.163]] + self.H[1:]}]
        for z in (wide, [], [{"id": "qgis1", "kind": "circle", "center": [0, 0]}]):
            self.assertTrue(core.edited_in_planner(link, {**m, "zones": z}))
        line = {"fid": 1, "part": 1, "line": self.R[:3]}
        self.assertFalse(core.edited_in_planner(core.new_link("L", line, False), {"type": "corridor", "axis": self.R[:3]}))

    def test_old_link_with_the_drawing_already_in_flytopo(self):
        # o projeto do QGIS foi fechado sem salvar depois da atualização: o vínculo é o antigo e o desenho, o novo
        old = core.new_link("L", self.item(), True)
        now = self.item(ring=[[-51.5201, -29.16]] + self.R[1:], holes=[self.H])
        m = core.updated_mission({}, now, True)
        saved = {"type": "area", "polygon": m["polygon"], "zones": m["config"]["shapes"]["zones"]}
        self.assertTrue(core.link_changed(old, now) and core.edited_in_planner(old, saved))
        self.assertFalse(core.edited_in_planner(core.new_link("L", now, old["holes"]), saved))

    def test_updated_mission_keeps_the_rest(self):
        cfg = {"drone": "mini4pro", "targetAGL": 90, "summary": {"v": 1}, "missionType": "area", "shapes": {
            "facade": {"x": 1}, "zones": [{"id": "qgis1", "margin": 25, "coords": []}, {"id": "z9", "kind": "circle", "margin": 5}]}}
        out = core.updated_mission(cfg, self.item(holes=[self.H]), True)
        self.assertNotIn("summary", out["config"])
        self.assertIn("summary", cfg)
        self.assertEqual((out["config"]["drone"], out["config"]["targetAGL"], out["config"]["shapes"]["facade"]), ("mini4pro", 90, {"x": 1}))
        self.assertEqual([(z["id"], z["margin"]) for z in out["config"]["shapes"]["zones"]], [("qgis1", 25), ("z9", 5)])
        self.assertEqual(out["polygon"], core.clean_ring(self.R))
        # sem os furos, as restrições ficam como estão
        self.assertEqual(core.updated_mission(cfg, self.item(), False)["config"]["shapes"]["zones"], cfg["shapes"]["zones"])
        line = core.updated_mission({"shapes": {"corridor": {"coords": [], "width": 60}}}, {"line": self.R[:2]}, False)
        self.assertEqual(("polygon" in line, line["config"]["shapes"]["corridor"]), (False, {"coords": core.clean_line(self.R[:2]), "width": 60}))

    def test_update_only_if_untouched(self):
        calls = []

        def fake(method, url, body=None, token=None, extra=None, timeout=30):
            calls.append((method, url))
            if method == "GET":
                return [{"id": "a", "config": {}}, {"id": "b", "config": {}}]
            return [{"id": "a"}] if "id=eq.a&" in url else []
        orig, api._http = api._http, fake
        self.addCleanup(setattr, api, "_http", orig)
        s = api.Session.__new__(api.Session)
        s.require = lambda: "T"
        ch = [{"id": i, "updated_at": "2026-12-29T10:00:00.5+00:00", "item": self.item(), "holes": True} for i in "abc"]
        self.assertEqual(s.update_missions(ch), (["a"], ["b", "c"], None))
        self.assertIn("updated_at=eq.2026-12-29T10%3A00%3A00.5%2B00%3A00", calls[1][1])
        self.assertEqual([c[0] for c in calls], ["GET", "PATCH", "PATCH"])

    def test_plans(self):
        self.assertEqual(core.account_plan({"tier": "starter", "plan": "pessoal"}), "pessoal")
        self.assertEqual(core.account_plan({"tier": "studio", "plan": "pessoal"}), "studio")
        self.assertEqual(core.account_plan(None), "starter")
        self.assertFalse(core.tier_has_pro("pessoal"))
        self.assertEqual(core.tier_label("pessoal"), "Pessoal")


class StudioTest(unittest.TestCase):
    def test_grava_com_nome_e_devolve_o_endereco(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            folder = core.studio_folder(home)
            self.assertEqual(folder, os.path.join(home, ".flytopo", "qgis"))
            os.makedirs(folder)
            old, other = os.path.join(folder, "a.geojson"), os.path.join(folder, "nota.txt")
            for p in (old, other):
                open(p, "w").close()
                os.utime(p, (0, 0))
            link = core.write_for_studio('Talhões "A"', '{\n "type": "FeatureCollection", "features": []}', folder)
            self.assertRegex(link, r"^flytopo-studio://qgis/[0-9a-f]{32}$")
            with open(os.path.join(folder, link.rsplit("/", 1)[1] + ".geojson"), encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"name": 'Talhões "A"', "type": "FeatureCollection", "features": []})
            self.assertFalse(os.path.exists(old))  # envio de ontem
            self.assertTrue(os.path.exists(other))  # o que não é nosso fica

    def test_so_o_studio_ve_a_aba(self):
        self.assertEqual([x for x in ("starter", "pessoal", "trial", "pro", "studio", "teams") if core.tier_has_studio(x)], ["studio", "teams"])


if __name__ == "__main__":
    unittest.main()
