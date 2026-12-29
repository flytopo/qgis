# -*- coding: utf-8 -*-
"""Contas puras do plugin, sem QGIS: o login pelo navegador (PKCE), o endereço que
abre a área no Planner, a leitura das missões salvas e a soma de uma pasta.
Testado em tests/test_core.py (python -m unittest, sem QGIS)."""

import base64
import hashlib
import json
import math
import os
import re
import secrets
import time
import unicodedata
from urllib.parse import parse_qs, urlencode, urlparse

from .config import SITE_URL
from .i18n import lang, t

# Os limites do Planner (src/zones.js e src/missionTypes.js): o que passa deles o site descarta sem avisar.
MAX_VERTICES = 2000
MAX_ZONES = 30
HOLE_SIDES = 12  # lados do furo que vai ao Planner
ZONE_MARGIN_M = 10
MAX_BATCH = 200  # missões por vez
MAX_LINK = 200000  # caracteres do link que o site lê (src/lib/qgisLink.ts)


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def new_pkce():
    """Par verificador/desafio do login pelo navegador (a função desktop-auth confere)."""
    verifier = b64url(secrets.token_bytes(48))  # 64 caracteres
    challenge = b64url(hashlib.sha256(verifier.encode("ascii")).digest())  # 43 caracteres
    state = b64url(secrets.token_bytes(24))
    return verifier, challenge, state


def login_url(port: int, state: str, challenge: str, site: str = SITE_URL) -> str:
    q = urlencode({"port": port, "state": state, "challenge": challenge, "app": "qgis"})
    return f"{site}/desktop-login?{q}"


def login_page(ok: bool) -> str:
    """O que o navegador mostra ao voltar do login, no visual da página do FlyTopo Studio."""
    if ok:
        color, title, text = "#29d18b", t("Tudo certo!"), t("Pode voltar ao QGIS. Esta aba pode ser fechada.")
        icon = '<path d="M14 24.5l6.5 6.5L34 17.5" fill="none" stroke="#fff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>'
    else:
        color, title, text = "#f5a524", t("Link inválido"), t("Volte ao QGIS e clique em “Entrar pelo navegador” de novo.")
        icon = '<path d="M24 13v14" stroke="#fff" stroke-width="4.5" stroke-linecap="round"/><circle cx="24" cy="34.5" r="2.8" fill="#fff"/>'
    brand = t("{marca} para QGIS", marca='<span style="color:#54acfd">Fly</span>Topo')
    # O código do login já foi lido: sai da barra de endereço e do histórico.
    return f"""<!doctype html><html lang="{lang()}"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{title}</title>
<body style="font-family:system-ui,sans-serif;background:#0b1220;color:#e8eefc;display:grid;place-items:center;height:100vh;margin:0">
<div style="text-align:center;max-width:420px;padding:0 16px">
<svg viewBox="0 0 48 48" width="64" height="64" aria-hidden="true"><circle cx="24" cy="24" r="24" fill="{color}"/>{icon}</svg>
<div style="margin-top:14px;font:800 15px/1 system-ui,sans-serif;letter-spacing:-0.01em;color:#6fd79a">{brand}</div>
<h1 style="font-size:24px;margin:18px 0 8px">{title}</h1><p style="color:#9fb0cc;margin:0">{text}</p></div>
<script>history.replaceState(null, "", "/")</script></body></html>"""


def read_callback(path: str, expected_state: str):
    """Código devolvido pelo site em /callback?code=..&state=..; None se não for o nosso."""
    u = urlparse(path)
    if u.path != "/callback":
        return None
    q = parse_qs(u.query)
    code = (q.get("code") or [""])[0]
    state = (q.get("state") or [""])[0]
    if not code or not secrets.compare_digest(state, expected_state):
        return None
    return code


def _clean_points(points):
    pts = []
    for p in points:
        lng, lat = float(p[0]), float(p[1])
        if not (math.isfinite(lng) and math.isfinite(lat)) or abs(lng) > 180 or abs(lat) > 90:
            raise ValueError(t("coordenada fora do mundo: a camada está em WGS 84?"))
        q = [round(lng, 7), round(lat, 7)]
        if not pts or pts[-1] != q:
            pts.append(q)
    return pts


def clean_ring(points):
    """Anel [(lng, lat), ...] em WGS 84: confere, tira os vértices repetidos."""
    pts = _clean_points(points)
    if len(pts) > 3 and pts[0] == pts[-1]:
        pts.pop()
    if len(pts) < 3:
        raise ValueError(t("a área precisa de pelo menos 3 vértices"))
    if len(pts) > MAX_VERTICES:
        raise ValueError(t("a área tem {n} vértices; o limite é {limite}. Simplifique a geometria.", n=len(pts), limite=MAX_VERTICES))
    return pts


def clean_line(points):
    """Eixo do corredor [(lng, lat), ...] em WGS 84."""
    pts = _clean_points(points)
    if len(pts) < 2:
        raise ValueError(t("a linha precisa de pelo menos 2 vértices"))
    if len(pts) > MAX_VERTICES:
        raise ValueError(t("a linha tem {n} vértices; o limite é {limite}. Simplifique a geometria.", n=len(pts), limite=MAX_VERTICES))
    return pts


def convex_hull(points):
    """Contorno convexo, que sempre contém o desenho inteiro."""
    pts = sorted({(p[0], p[1]) for p in points})
    if len(pts) < 3:
        return [list(p) for p in pts]

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    return [list(p) for p in half(pts) + half(reversed(pts))]


def _outer_outline(points, sides):
    """Contorno convexo de até `sides` lados (o dobro, em furo grande ou comprido) que contém todos os pontos. Tira um lado por vez,
    prolongando os vizinhos até se encontrarem (só cresce), e escolhe o que avança menos: pela
    área, a ponta de um furo comprido e fino avançava dezenas de metros."""
    lng0 = sum(p[0] for p in points) / len(points)
    lat0 = sum(p[1] for p in points) / len(points)
    kx, ky = 111195 * math.cos(math.radians(lat0)), 111195
    hull = convex_hull([((p[0] - lng0) * kx, (p[1] - lat0) * ky) for p in points])
    while len(hull) > sides:
        n, best = len(hull), None
        for i in range(n):
            a, b, c, d = hull[i - 1], hull[i], hull[(i + 1) % n], hull[(i + 2) % n]
            u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - d[0], c[1] - d[1])
            den = u[0] * v[1] - u[1] * v[0]
            if den >= -1e-9:
                continue  # os vizinhos não se encontram do lado de fora
            k = ((c[0] - b[0]) * v[1] - (c[1] - b[1]) * v[0]) / den
            p = [b[0] + u[0] * k, b[1] + u[1] * k]
            grow = abs((c[0] - b[0]) * (p[1] - b[1]) - (c[1] - b[1]) * (p[0] - b[0])) / (math.hypot(c[0] - b[0], c[1] - b[1]) or 1)
            if best is None or grow < best[0]:
                best = (grow, i, p)
        if best is None or (best[0] > 5 and len(hull) <= 2 * sides):
            break  # até o dobro de lados, para não avançar mais de 5 m
        _, i, p = best
        j = (i + 1) % n
        hull[i] = p
        hull.pop(j)
    # Folga de até 3 cm, para o arredondamento das coordenadas (1 cm). Em furo com menos de 1 m de
    # largura ela encolhe e podem sobrar milímetros, dentro da margem da restrição.
    cx, cy = sum(p[0] for p in hull) / len(hull), sum(p[1] for p in hull) / len(hull)
    near = min(((b[0] - a[0]) * (cy - a[1]) - (b[1] - a[1]) * (cx - a[0])) / (math.hypot(b[0] - a[0], b[1] - a[1]) or 1)
               for a, b in zip(hull, hull[1:] + hull[:1]))
    s = 1 + min(0.05, 0.03 / max(near, 1e-6))
    return [[round(lng0 + (cx + (x - cx) * s) / kx, 7), round(lat0 + (cy + (y - cy) * s) / ky, 7)] for x, y in hull]


def clean_holes(holes):
    """Furos da área, no formato das áreas de restrição. O desvio leva um ponto por vértice, e
    o Planner desvia pelo contorno convexo: furo detalhado (açude, mata) vai com até
    HOLE_SIDES lados (o dobro, se for grande ou comprido), por fora do desenho."""
    out = []
    for hole in holes:
        pts = _clean_points(hole)
        if len(pts) > 1 and pts[0] == pts[-1]:
            pts.pop()
        if len(pts) > HOLE_SIDES:
            pts = _outer_outline(pts, HOLE_SIDES)
        if len(pts) >= 3:
            out.append(pts)
    if len(out) > MAX_ZONES:
        raise ValueError(t("a área tem {n} recortes internos; o limite é {limite}", n=len(out), limite=MAX_ZONES))
    return out


def clean_name(name: str) -> str:
    return re.sub(r"\s+", " ", name or "").strip()[:120]


def unique_names(names, fallback):
    """Nomes limpos e sem repetição: vazio vira "camada 3"; repetido ganha (2), (3)…"""
    out, used = [], set()
    for i, raw in enumerate(names, 1):
        base = clean_name(raw) or clean_name(f"{fallback} {i}")
        name, k = base, 2
        while name.casefold() in used:
            name, k = f"{base[:112]} ({k})", k + 1
        used.add(name.casefold())
        out.append(name)
    return out


def planner_url(item, site: str = SITE_URL) -> str:
    """Endereço que abre o desenho no Planner. Vai no fragmento (#): não chega ao servidor.
    item: {"name", "ring", "holes"} (área) ou {"name", "line"} (corredor)."""
    data = {"v": 1, "name": clean_name(item["name"])}
    if item.get("line"):
        data["line"] = clean_line(item["line"])
    else:
        data["area"] = clean_ring(item["ring"])
        holes = clean_holes(item.get("holes") or [])
        if holes:
            data["zones"] = holes
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    code = b64url(payload.encode("utf-8"))
    if len(code) > MAX_LINK:
        raise ValueError(t("O desenho tem vértices demais para abrir no navegador. Simplifique a geometria ou use Salvar como missão."))
    return f"{site}/planner#qgis={code}"


def redirect_page(url: str) -> str:
    """Página local que leva ao Planner: o Windows não abre endereços muito longos direto."""
    return f'<!doctype html><meta charset="utf-8"><script>location.replace({json.dumps(url)})</script>'


def mission_row(user_id, item, project_id=None):
    """Linha da tabela missions, no formato que o site grava (config.shapes)."""
    line = item.get("line")
    zones = [{"id": f"qgis{i}", "kind": "polygon", "coords": h, "margin": ZONE_MARGIN_M, "name": t("Recorte {n}", n=i)}
             for i, h in enumerate(clean_holes(item.get("holes") or []), 1)]
    return {
        "user_id": user_id,
        "name": clean_name(item["name"]),
        "config": {
            "missionType": "corridor" if line else "area",
            "shapes": {"facade": None, "corridor": {"coords": clean_line(line)} if line else None, "manual": None, "zones": zones},
        },
        "polygon": None if line else clean_ring(item["ring"]),
        "project_id": project_id or None,
    }


def _sign(points):
    return hashlib.sha256(json.dumps([[round(p[0], 6), round(p[1], 6)] for p in points]).encode("ascii")).hexdigest()[:16]


def outline_sign(item):
    """Marca do contorno (ou do eixo) que foi ao FlyTopo, para saber depois se ele mudou."""
    return _sign(clean_line(item["line"]) if item.get("line") else clean_ring(item["ring"]))


def holes_sign(item):
    return _sign([p for h in clean_holes(item.get("holes") or []) for p in h + [[0, 0]]])


def new_link(layer_id, item, with_holes):
    """O que a camada guarda de cada missão salva: a feição de origem e as marcas do desenho enviado."""
    # Sem recorte no envio, a opção não vale como recusa: o recorte desenhado depois tem de ser levado.
    holes = bool(with_holes) or not (item.get("holes") or item.get("left_out"))
    return {"layer": layer_id, "fid": item["fid"], "part": item["part"], "holes": holes,
            "outline": outline_sign(item), "inner": holes_sign(item) if holes else ""}


def link_changed(link, item):
    return outline_sign(item) != link.get("outline") or (bool(link.get("holes")) and holes_sign(item) != link.get("inner"))


def edited_in_planner(link, mission):
    """O contorno ou os recortes salvos no FlyTopo já não são os que o plugin mandou."""
    if mission.get("type") != "corridor" and link.get("holes"):
        zones = mission.get("zones") if isinstance(mission.get("zones"), list) else []
        ours = sorted((z for z in zones if isinstance(z, dict) and re.fullmatch(r"qgis\d+", str(z.get("id")))), key=lambda z: int(z["id"][4:]))
        try:
            if _sign([p for z in ours for p in z["coords"] + [[0, 0]]]) != link.get("inner"):
                return True
        except (KeyError, TypeError, IndexError):
            return True  # virou círculo, por exemplo
    pts = mission_axis(mission.get("axis")) if mission.get("type") == "corridor" else mission_area(mission.get("polygon"))
    try:
        return _sign(clean_line(pts) if mission.get("type") == "corridor" else clean_ring(pts)) != link.get("outline")
    except ValueError:
        return True


def updated_mission(config, item, with_holes):
    """config e polygon da missão com o desenho novo. Drone, altura e o resto ficam; o resumo (rota, tempo e baterias)
    sai, porque é do desenho antigo: o Planner recalcula ao abrir."""
    cfg = {k: v for k, v in (config if isinstance(config, dict) else {}).items() if k != "summary"}
    shapes = dict(cfg.get("shapes") if isinstance(cfg.get("shapes"), dict) else {})
    line = item.get("line")
    if line:
        shapes["corridor"] = {**(shapes.get("corridor") if isinstance(shapes.get("corridor"), dict) else {}), "coords": clean_line(line)}
    elif with_holes:
        zones = [z for z in (shapes.get("zones") if isinstance(shapes.get("zones"), list) else []) if isinstance(z, dict)]
        old = [z for z in zones if re.fullmatch(r"qgis\d+", str(z.get("id")))]
        # Os furos trocam; as restrições desenhadas no Planner ficam. Vale a maior margem que os furos já tinham.
        margin = max([ZONE_MARGIN_M] + [z["margin"] for z in old if isinstance(z.get("margin"), (int, float))])
        new = [{"id": f"qgis{i}", "kind": "polygon", "coords": h, "margin": margin, "name": t("Recorte {n}", n=i)}
               for i, h in enumerate(clean_holes(item.get("holes") or []), 1)]
        shapes["zones"] = new + [z for z in zones if z not in old]
        if len(shapes["zones"]) > MAX_ZONES:
            raise ValueError(t("a missão ficaria com {n} áreas de restrição; o limite é {limite}", n=len(shapes["zones"]), limite=MAX_ZONES))
    cfg["shapes"] = shapes
    # Corredor: a área que a missão também tiver guardada fica como está.
    return {"config": cfg} if line else {"config": cfg, "polygon": clean_ring(item["ring"])}


def mission_url(mission_id: str, site: str = SITE_URL) -> str:
    return f"{site}/planner#missao={mission_id}"


def mission_area(polygon):
    """Contorno de uma missão salva (coluna polygon, [lng, lat]) como lista de (lng, lat)."""
    if not isinstance(polygon, list):
        return []
    out = []
    for p in polygon:
        if isinstance(p, (list, tuple)) and len(p) >= 2:
            out.append((float(p[0]), float(p[1])))
        elif isinstance(p, dict) and "lat" in p and "lng" in p:
            out.append((float(p["lng"]), float(p["lat"])))
    return out if len(out) >= 3 else []


def mission_axis(coords):
    """Eixo de um corredor salvo, como lista de (lng, lat)."""
    if not isinstance(coords, list):
        return []
    out = [(float(p[0]), float(p[1])) for p in coords if isinstance(p, (list, tuple)) and len(p) >= 2]
    return out if len(out) >= 2 else []


def mission_summary(s):
    """O resumo que o site grava ao salvar (config.summary); None nas missões antigas."""
    if not isinstance(s, dict) or s.get("v") != 1:
        return None

    def num(k):
        v = s.get(k)
        return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else 0.0

    route = []
    for p in s.get("route") if isinstance(s.get("route"), list) else []:
        # A rota do resumo é [lat, lng]; no QGIS vai (lng, lat).
        if isinstance(p, list) and len(p) == 2 and abs(p[0]) <= 90 and abs(p[1]) <= 180:
            route.append((float(p[1]), float(p[0])))
    return {
        "time_min": num("timeMin"),
        "distance_m": num("distanceM"),
        "batteries": int(num("batteries")),
        "files": int(num("files")),
        "waypoints": int(num("waypoints")),
        "photos": int(num("photos")),
        "area_m2": num("areaM2"),
        "drone": s.get("drone") if isinstance(s.get("drone"), str) else "",
        "route": route,
    }


def totals(missions):
    """Soma das missões (as que têm resumo); as sem resumo ficam contadas à parte."""
    t = {"missions": len(missions), "missing": 0, "time_min": 0.0, "distance_m": 0.0, "batteries": 0, "area_m2": 0.0, "photos": 0}
    for m in missions:
        s = mission_summary(m.get("summary"))
        if not s:
            t["missing"] += 1
            continue
        t["time_min"] += s["time_min"]
        t["distance_m"] += s["distance_m"]
        t["batteries"] += s["batteries"]
        t["area_m2"] += s["area_m2"]
        t["photos"] += s["photos"]
    return t


def fmt_minutes(m: float) -> str:
    m = round(m)
    if m < 60:
        return f"{m} min"
    h, r = divmod(m, 60)
    return f"{h} h {r} min" if r else f"{h} h"


def fmt_num(v: float, digits: int = 1) -> str:
    """Vírgula decimal em português e espanhol, ponto em inglês."""
    txt = f"{v:.{digits}f}"
    return txt if lang() == "en" else txt.replace(".", ",")


def totals_text(total) -> str:
    dist = f"{fmt_num(total['distance_m'] / 1000)} km" if total["distance_m"] >= 1000 else f"{round(total['distance_m'])} m"
    if total["missing"] == total["missions"]:
        return t("Missões: {n}. Abra cada uma no Planner e salve para ver tempo e baterias.", n=total["missions"])
    txt = t("Missões: {missoes} · {tempo} · {distancia} · baterias: {baterias} · {area} ha",
            missoes=total["missions"], tempo=fmt_minutes(total["time_min"]), distancia=dist,
            baterias=total["batteries"], area=fmt_num(total["area_m2"] / 10000))
    if total["missing"]:
        txt += " " + t("({n} sem resumo: abra no Planner e salve de novo)", n=total["missing"])
    return txt


def mission_line(m, area_ha=None) -> str:
    """Segunda linha da missão na lista: área, tempo e baterias, ou o que falta."""
    s = mission_summary(m.get("summary"))
    parts = []
    if s and s["area_m2"] > 0:
        area_ha = s["area_m2"] / 10000
    if m.get("type") == "corridor":
        parts.append(t("Corredor"))
    elif area_ha:
        parts.append(f"{fmt_num(area_ha, 2)} ha")
    if s:
        parts.append(fmt_minutes(s["time_min"]))
        parts.append(t("baterias: {n}", n=s["batteries"]))
    else:
        parts.append(t("falta concluir no Planner"))
    return " · ".join(parts)


def guess_name_field(names):
    """Coluna que parece ter o nome de cada feição; None se nenhuma parecer."""
    def plain(n):
        return "".join(c for c in unicodedata.normalize("NFD", n.casefold()) if not unicodedata.combining(c))

    wanted = ("nome", "name", "nombre", "talhao", "lote", "field", "gleba", "imovel", "parcela", "descricao", "label", "rotulo")
    low = {plain(n): n for n in reversed(list(names))}
    for w in wanted:
        if w in low:
            return low[w]
    for w in wanted:
        for k, n in low.items():
            if w in k:
                return n
    return None


def account_plan(status) -> str:
    """O plano da conta: o nível ou "pessoal", que para o servidor não é um nível (o tier segue "starter")."""
    s = status if isinstance(status, dict) else {}
    tier = s.get("tier") or "starter"
    return "pessoal" if tier == "starter" and s.get("plan") == "pessoal" else tier


def tier_label(tier: str) -> str:
    if tier == "trial":
        return t("Teste PRO")
    if tier == "pessoal":
        return t("Pessoal")
    return {"pro": "PRO", "studio": "Studio", "teams": "Teams"}.get(tier) or t("Starter (grátis)")


def tier_has_studio(tier: str) -> bool:
    return tier in ("studio", "teams")


def tier_has_pro(tier: str) -> bool:
    return tier in ("trial", "pro", "studio", "teams")


# ── Envio de camada ao FlyTopo Studio ──
# O arquivo fica nesta pasta e o endereço leva só o código dele. O Studio lê o arquivo, pergunta em qual projeto
# a camada entra e o apaga. O outro lado é desktop/src/main/qgisLink.ts: mudou aqui, mude lá.
STUDIO_MAX_BYTES = 200 * 1024 * 1024
STUDIO_KEEP_S = 24 * 3600


def studio_folder(home=None) -> str:
    return os.path.join(home or os.path.expanduser("~"), ".flytopo", "qgis")


def write_for_studio(name: str, features: str, folder: str) -> str:
    """Grava a coleção GeoJSON (texto do QGIS) com o nome da camada e devolve o endereço que abre o Studio."""
    data = ('{"name": ' + json.dumps(clean_name(name)) + ", " + features.lstrip()[1:]).encode("utf-8")
    if len(data) > STUDIO_MAX_BYTES:
        raise ValueError(t("A camada é grande demais para enviar de uma vez. Selecione menos feições."))
    os.makedirs(folder, exist_ok=True)
    for old in os.listdir(folder):  # envio que o Studio não chegou a buscar
        path = os.path.join(folder, old)
        try:
            if old.endswith(".geojson") and time.time() - os.path.getmtime(path) > STUDIO_KEEP_S:
                os.remove(path)
        except OSError:
            pass
    code = secrets.token_hex(16)
    with open(os.path.join(folder, code + ".geojson"), "wb") as f:
        f.write(data)
    return f"flytopo-studio://qgis/{code}"
