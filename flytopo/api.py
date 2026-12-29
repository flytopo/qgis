# -*- coding: utf-8 -*-
"""Conversa com o FlyTopo Hub: login pelo navegador, sessão e as tabelas da conta.

Usa só o que a pessoa já pode fazer no site, com o login dela: as regras do banco
(RLS) decidem o que ela vê e grava. O token de renovação fica no cofre de senhas do
QGIS (QgsAuthManager), nunca em arquivo de texto.
"""

import json
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import quote

from .config import SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL
from .core import login_url, mission_row, new_pkce, read_callback, updated_mission
from .i18n import t


PAGE = 1000  # o máximo de linhas que o banco devolve por pedido


class FlyTopoError(Exception):
    pass


class FlyTopoOffline(FlyTopoError):
    """Sem internet, ou o servidor fora do ar: não quer dizer que o login acabou."""


def _http(method, url, body=None, token=None, extra=None, timeout=30):
    """Pela rede do QGIS: usa o proxy e os certificados que a pessoa configurou nele.
    QgsBlockingNetworkRequest pode ser chamado fora da linha da tela."""
    # Aqui dentro para os testes de tests/ rodarem sem o QGIS.
    from qgis.core import QgsBlockingNetworkRequest, QgsNetworkAccessManager
    from qgis.PyQt.QtCore import QByteArray, QEventLoop, QUrl
    from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

    headers = {"apikey": SUPABASE_PUBLISHABLE_KEY, "Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if extra:
        headers.update(extra)
    req = QNetworkRequest(QUrl(url))
    for name, value in headers.items():
        req.setRawHeader(name.encode("ascii"), value.encode("utf-8"))
    if hasattr(req, "setTransferTimeout"):  # Qt 5.15 em diante; antes vale o prazo do QGIS
        req.setTransferTimeout(timeout * 1000)
    if method == "PATCH":  # o pedido pronto do QGIS não tem PATCH: vai pela mesma rede, esperando a resposta aqui
        reply = QgsNetworkAccessManager.instance().sendCustomRequest(req, b"PATCH", QByteArray(json.dumps(body).encode("utf-8")))
        loop = QEventLoop()
        reply.finished.connect(loop.quit)
        if not reply.isFinished():
            loop.exec()
        out = _result(reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute), bytes(reply.readAll()) if reply.isOpen() else b"",
                      reply.error() != QNetworkReply.NetworkError.NoError)
        reply.deleteLater()
        return out
    net = QgsBlockingNetworkRequest()
    if method == "POST":
        net.post(req, QByteArray(json.dumps(body).encode("utf-8")), True)
    else:
        net.get(req, True)
        # O QGIS guarda em disco o que baixa: missões e e-mail da conta não podem ficar lá depois do Sair.
        cache = QgsNetworkAccessManager.instance().cache()
        if cache:
            cache.remove(req.url())
    reply = net.reply()
    return _result(reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute), bytes(reply.content()),
                   reply.error() != QNetworkReply.NetworkError.NoError)


def _result(status, raw, failed):
    if not status:
        raise FlyTopoOffline(t("Sem conexão com o FlyTopo. Confira a internet e tente de novo."))
    if 200 <= status < 300:
        if failed:  # a resposta parou no meio
            raise FlyTopoOffline(t("Sem conexão com o FlyTopo. Confira a internet e tente de novo."))
        return json.loads(raw) if raw else None
    try:
        detail = json.loads(raw or b"{}")
    except ValueError:
        detail = {}
    kind = FlyTopoOffline if status >= 500 or status == 429 else FlyTopoError
    raise kind(_message(status, detail if isinstance(detail, dict) else {}))


def _message(status, detail):
    text = str(detail.get("message") or detail.get("msg") or detail.get("error_description") or detail.get("error") or "")
    if status == 401:
        return t("A sessão terminou. Entre de novo.")
    if "is_pro_user" in text or "row-level security" in text or status == 403:
        return t("O plugin é dos planos PRO e Studio. Veja os planos em flytopo.com.")
    return text or t("Erro {codigo} do FlyTopo.", codigo=status)


class _CallbackHandler(BaseHTTPRequestHandler):
    timeout = 5  # uma conexão que não manda nada não segura o login

    def do_GET(self):  # noqa: N802 (nome do http.server)
        code = read_callback(self.path, self.server.expected_state)
        self.send_response(200 if code else 400)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        msg = t("Pronto! Volte ao QGIS: esta aba pode ser fechada.") if code else t("Pedido inválido.")
        self.wfile.write(f"<!doctype html><meta charset=utf-8><title>FlyTopo</title><p style='font:16px sans-serif'>{msg}</p>".encode("utf-8"))
        if code:
            self.server.code = code

    def log_message(self, *args):  # sem log no console do QGIS
        pass


def login_in_browser(timeout_s=300, open_url=webbrowser.open):
    """Abre o login do site e espera o código no 127.0.0.1. Devolve a sessão."""
    verifier, challenge, state = new_pkce()
    server = HTTPServer(("127.0.0.1", 0), _CallbackHandler)
    server.expected_state = state
    server.code = None
    server.timeout = 0.5
    port = server.server_address[1]
    try:
        open_url(login_url(port, state, challenge))
        deadline = time.time() + timeout_s
        while server.code is None and time.time() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if not server.code:
        raise FlyTopoError(t("O login não foi concluído no navegador."))
    redeemed = _http("POST", f"{SUPABASE_URL}/functions/v1/desktop-auth", {"action": "redeem", "code": server.code, "verifier": verifier})
    if not redeemed or not redeemed.get("token_hash"):
        raise FlyTopoError(t("Não foi possível concluir o login."))
    session = _http("POST", f"{SUPABASE_URL}/auth/v1/verify", {"type": "magiclink", "token_hash": redeemed["token_hash"]})
    if not session or not session.get("access_token"):
        raise FlyTopoError(t("Não foi possível concluir o login."))
    return session


def refresh(refresh_token):
    s = _http("POST", f"{SUPABASE_URL}/auth/v1/token?grant_type=refresh_token", {"refresh_token": refresh_token})
    if not s or not s.get("access_token"):
        raise FlyTopoError(t("A sessão terminou. Entre de novo."))
    return s


class Session:
    """Sessão em memória; a renovação usa o token guardado no cofre do QGIS."""

    def __init__(self, store):
        self.store = store  # .load() -> refresh token | None; .save(token); .clear()
        self.access = None
        self.expires_at = 0
        self.email = None
        self.lock = threading.Lock()

    def apply(self, s):
        self.access = s["access_token"]
        self.expires_at = time.time() + int(s.get("expires_in") or 3600) - 60
        self.email = (s.get("user") or {}).get("email") or self.email
        if s.get("refresh_token"):
            self.store.save(s["refresh_token"])

    def logout(self):
        token = self.access
        self.access, self.email, self.expires_at = None, None, 0
        self.store.clear()
        if token:
            try:
                _http("POST", f"{SUPABASE_URL}/auth/v1/logout?scope=local", {}, token=token)
            except FlyTopoError:
                pass

    def token(self):
        with self.lock:
            if self.access and time.time() < self.expires_at:
                return self.access
            rt = self.store.load()
            if not rt:
                return None
            try:
                self.apply(refresh(rt))
            except FlyTopoOffline:
                raise  # sem internet o login continua guardado
            except FlyTopoError:
                self.store.clear()
                self.access = None
                return None
            return self.access

    def require(self):
        access = self.token()
        if not access:
            raise FlyTopoError(t("Entre com a sua conta FlyTopo para usar o plugin."))
        return access

    # ── Conta ──
    def plan_status(self):
        return _http("POST", f"{SUPABASE_URL}/rest/v1/rpc/my_plan_status", {}, token=self.require()) or {}

    def user_email(self):
        if self.email:
            return self.email
        u = _http("GET", f"{SUPABASE_URL}/auth/v1/user", token=self.require()) or {}
        self.email = u.get("email")
        return self.email

    # ── Missões e projetos (as mesmas do "Minhas missões" do site) ──
    def projects(self):
        return _http("GET", f"{SUPABASE_URL}/rest/v1/mission_projects?select=id,name&order=name.asc", token=self.require()) or []

    def missions(self, project_id=None):
        """Só o que o painel mostra (o config inteiro pode ter megabytes), sem as excluídas pelo app."""
        q = ("select=id,name,polygon,project_id,updated_at,summary:config->summary,type:config->>missionType,"
             "axis:config->shapes->corridor->coords,zones:config->shapes->zones&deleted_at=is.null&order=updated_at.desc,id.asc")
        if project_id == "none":
            q += "&project_id=is.null"
        elif project_id:
            q += f"&project_id=eq.{project_id}"
        out = []
        while True:
            page = _http("GET", f"{SUPABASE_URL}/rest/v1/missions?{q}&limit={PAGE}&offset={len(out)}", token=self.require()) or []
            out += page
            if len(page) < PAGE:
                return out

    def save_missions(self, items, project_id=None):
        """Missões novas, só com o desenho (PRO e Studio). Um pedido só: entram todas ou nenhuma."""
        me = _http("GET", f"{SUPABASE_URL}/auth/v1/user", token=self.require()) or {}
        if not me.get("id"):
            raise FlyTopoError(t("A sessão terminou. Entre de novo."))
        rows = [mission_row(me["id"], item, project_id) for item in items]
        out = _http("POST", f"{SUPABASE_URL}/rest/v1/missions?select=id,name", rows, token=self.require(),
                    extra={"Prefer": "return=representation"})
        if not out or len(out) != len(rows):
            raise FlyTopoError(t("Não foi possível salvar a missão."))
        return out

    def update_missions(self, changes):
        """Troca o desenho de missões salvas. changes: [{"id", "updated_at", "item", "holes"}]. Só grava a missão que
        continua igual à da lista (updated_at): quem salvou no Planner nesse meio-tempo não perde nada.
        Devolve (ids atualizados, ids que mudaram no FlyTopo, erro que parou no meio ou None)."""
        done, skipped = [], []
        try:
            for i in range(0, len(changes), 20):
                part = changes[i:i + 20]
                ids = ",".join(quote(c["id"], safe="") for c in part)
                rows = _http("GET", f"{SUPABASE_URL}/rest/v1/missions?select=id,config&deleted_at=is.null&id=in.({ids})", token=self.require()) or []
                configs = {r["id"]: r.get("config") for r in rows}
                for c in part:
                    if c["id"] not in configs:
                        skipped.append(c["id"])
                        continue
                    out = _http("PATCH", f"{SUPABASE_URL}/rest/v1/missions?select=id&deleted_at=is.null&id=eq.{quote(c['id'], safe='')}"
                                f"&updated_at=eq.{quote(c['updated_at'], safe='')}",
                                updated_mission(configs[c["id"]], c["item"], c["holes"]), token=self.require(),
                                extra={"Prefer": "return=representation"})
                    (done if out else skipped).append(c["id"])
        except (FlyTopoError, ValueError) as e:
            return done, skipped, e
        return done, skipped, None
