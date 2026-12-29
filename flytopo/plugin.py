# -*- coding: utf-8 -*-
"""Painel do FlyTopo no QGIS.

- Entrar: login pelo navegador, com a conta do site (o mesmo do FlyTopo Studio). Sem
  login o painel não faz nada.
- Enviar área: as feições selecionadas de uma camada de polígonos (áreas) ou de linhas
  (corredores). Uma abre no Planner pelo navegador; uma ou várias viram missões salvas,
  numa pasta. Os recortes internos vão como áreas de restrição.
- Missões: a lista das missões salvas, por pasta. Mostrar no mapa cria duas camadas
  temporárias, áreas e rotas; de novo, ou em Recarregar lista, as mesmas camadas são refeitas.
  Mudou um talhão no QGIS? O painel avisa e atualiza as missões que saíram dele.
- Studio (só no plano Studio): manda a camada, ou as feições selecionadas, para o Mapa do
  FlyTopo Studio instalado no mesmo computador. Nada passa pela internet.

A internet fica fora da linha da tela (_bg): o QGIS continua respondendo.
"""

import json
import os
import pathlib
import tempfile
import threading
import webbrowser

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsDistanceArea,
    QgsFeature,
    QgsFeatureRequest,
    QgsField,
    QgsGeometry,
    QgsJsonExporter,
    QgsMapLayerProxyModel,
    QgsPointXY,
    QgsProject,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.gui import QgsFieldComboBox, QgsMapLayerComboBox
from qgis.PyQt.QtCore import QEvent, QEventLoop, QObject, QTimer, QUrl, QVariant, Qt
from qgis.PyQt.QtGui import QColor, QDesktopServices, QIcon, QPixmap
from qgis.PyQt.QtWidgets import (
    QAction,
    QApplication,
    QCheckBox,
    QComboBox,
    QDockWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from .api import FlyTopoError, FlyTopoOffline, Session, login_in_browser
from .config import SITE_URL
from .core import (
    MAX_BATCH,
    account_plan,
    clean_holes,
    clean_line,
    clean_name,
    clean_ring,
    edited_in_planner,
    fmt_num,
    guess_name_field,
    link_changed,
    mission_area,
    mission_axis,
    mission_line,
    mission_summary,
    mission_url,
    new_link,
    planner_url,
    redirect_page,
    studio_folder,
    tier_has_pro,
    tier_has_studio,
    tier_label,
    totals,
    totals_text,
    unique_names,
    write_for_studio,
)
from .i18n import t
from .store import TokenStore
from .ui import MISSION_ROLE, MissionDelegate, Thumb, colors, stylesheet, is_dark

HERE = os.path.dirname(__file__)
WGS84 = QgsCoordinateReferenceSystem("EPSG:4326")
LAYER_KEY = "flytopo/camada"
LINKS_KEY = "flytopo/envios"  # na camada de origem: {id da missão: new_link}
SEND, MISSIONS, STUDIO = 0, 1, 2
LOCKED = 3  # a página de quem não tem PRO nem Studio
OFFER = 4  # aba Studio no plano PRO


class _ThemeWatcher(QObject):
    """Refaz as cores quando a pessoa troca o tema do QGIS com o painel aberto."""

    def __init__(self, widget, apply):
        super().__init__(widget)
        self.apply, self.busy = apply, False
        widget.installEventFilter(self)

    def eventFilter(self, _obj, event):  # noqa: N802
        if event.type() == QEvent.Type.PaletteChange and not self.busy:
            self.busy = True
            self.apply()
            self.busy = False
        return False


def _logo_file():
    """O símbolo sem fundo: cores fechadas no tema claro, as originais no escuro."""
    return os.path.join(HERE, "icon_dark.png" if is_dark(QApplication.palette()) else "icon.png")


def _label(text="", kind=None, wrap=True):
    w = QLabel(text)
    w.setWordWrap(wrap)
    # Nome de camada, feição ou missão vem de fora: nunca vira HTML.
    w.setTextFormat(Qt.TextFormat.PlainText)
    if kind:
        w.setProperty("ft", kind)
    return w


def _button(text, kind, slot):
    b = QPushButton(text)
    b.setProperty("ft", kind)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(lambda _c=False: slot())
    return b


def _browse(url):
    """Abre o desenho no navegador. Endereço longo vai por uma página temporária, apagada em seguida."""
    if len(url) < 2000:
        webbrowser.open(url)
        return
    with tempfile.NamedTemporaryFile("w", suffix=".html", prefix="flytopo-", delete=False, encoding="utf-8") as f:
        f.write(redirect_page(url))

    def clean():
        try:
            os.remove(f.name)
        except OSError:
            pass

    QTimer.singleShot(60000, clean)
    webbrowser.open(pathlib.Path(f.name).as_uri())


class FlyTopoPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.session = Session(TokenStore())
        self.tier = None
        self.dock = None
        self.action = None
        self.items = []  # o que a seleção vira: áreas e corredores prontos para enviar
        self.missions = None  # None = ainda não carregadas
        self.area_ha = {}
        self.changes = []  # missões cujo desenho mudou no QGIS depois do envio
        self._watched = None
        self._linked = []
        self.footers = []
        self.logos = []

    # ── QGIS ──
    def initGui(self):  # noqa: N802
        self.action = QAction("FlyTopo", self.iface.mainWindow())
        self._icon()
        self._icon_watcher = _ThemeWatcher(self.iface.mainWindow(), self._icon)
        self.action.setCheckable(True)
        self.action.toggled.connect(self._toggle)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToWebMenu("FlyTopo", self.action)

    def unload(self):
        if self.dock:
            self._watch(None)
            self._watch_linked([])
            self.cmb_studio.setLayer(None)
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None
        self.iface.mainWindow().removeEventFilter(self._icon_watcher)
        self._icon_watcher.deleteLater()
        self.iface.removePluginWebMenu("FlyTopo", self.action)
        self.iface.removeToolBarIcon(self.action)

    def _icon(self):
        self.action.setIcon(QIcon(_logo_file()))

    def _toggle(self, on):
        if on and not self.dock:
            self._build()
        if self.dock:
            self.dock.setVisible(on)

    # ── Painel ──
    def _build(self):
        self.dock = QDockWidget("FlyTopo", self.iface.mainWindow())
        self.dock.setObjectName("FlyTopoDock")
        self.root = QWidget()
        lay = QVBoxLayout(self.root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.pages = QStackedWidget()
        self.pages.addWidget(self._login_page())
        self.pages.addWidget(self._main_page())
        lay.addWidget(self.pages, 1)
        self.dock.setWidget(self.root)
        self._theme()
        self._watcher = _ThemeWatcher(self.dock, self._theme)
        self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
        self.dock.visibilityChanged.connect(lambda v: self.action.setChecked(v))

        self._later = QTimer(self.dock)
        self._later.setSingleShot(True)
        self._later.setInterval(120)
        self._later.timeout.connect(self._update_selection)
        self._later_changes = QTimer(self.dock)
        self._later_changes.setSingleShot(True)
        self._later_changes.setInterval(300)
        self._later_changes.timeout.connect(self._changes_later)
        self.cmb_layer.layerChanged.connect(self._layer_changed)
        self._layer_changed(self.cmb_layer.currentLayer())
        self._watch_studio()
        self._refresh_account()

    def _theme(self):
        theme = QApplication.palette()
        self.root.setStyleSheet(stylesheet(theme))
        ratio = self.root.devicePixelRatioF()
        for w, height in self.logos:
            pix = QPixmap(_logo_file()).scaledToHeight(round(height * ratio), Qt.TransformationMode.SmoothTransformation)
            pix.setDevicePixelRatio(ratio)
            w.setPixmap(pix)
        link, how = colors(theme)["link"], t("Como usar")
        for foot in self.footers:
            foot.setText(f'<a style="color:{link}" href="{SITE_URL}/documentacao#plugin-qgis">{how}</a> · '
                         f'<a style="color:{link}" href="{SITE_URL}">flytopo.com</a>')

    def _logo(self, height):
        w = QLabel()
        self.logos.append((w, height))  # a imagem entra no _theme
        return w

    def _login_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 26, 18, 18)
        lay.setSpacing(10)
        lay.addWidget(self._logo(84), 0, Qt.AlignmentFlag.AlignHCenter)
        self.lbl_login = _label()
        self.lbl_login.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(self.lbl_login)
        self.btn_login = _button(t("Entrar pelo navegador"), "main", self._login)
        lay.addWidget(self.btn_login)
        self.btn_retry = _button(t("Tentar de novo"), "plain", self._refresh_account)
        lay.addWidget(self.btn_retry)
        lay.addStretch(1)
        lay.addWidget(self._footer())
        return page

    def _footer(self):
        foot = QLabel()  # o texto vem do _theme, com a cor do link
        foot.setOpenExternalLinks(True)
        self.footers.append(foot)
        return foot

    def _main_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        head = QFrame()
        head.setObjectName("ftHeader")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(12, 9, 12, 9)
        hl.addWidget(self._logo(36))
        who = QVBoxLayout()
        who.setSpacing(0)
        self.lbl_account = _label(wrap=False)
        self.lbl_account.setObjectName("ftAccount")
        self.lbl_account.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.lbl_plan = _label(wrap=False)
        self.lbl_plan.setObjectName("ftPlan")
        who.addWidget(self.lbl_account)
        who.addWidget(self.lbl_plan)
        hl.addLayout(who, 1)
        hl.addWidget(_button(t("Sair"), "link", self._logout))
        lay.addWidget(head)

        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(True)
        self.tabs.addTab(t("Enviar área"))
        self.tabs.addTab(t("Missões"))
        self.tabs.addTab("Studio")
        self.tabs.currentChanged.connect(self._tab_changed)
        lay.addWidget(self.tabs)

        self.body = QStackedWidget()
        self.body.addWidget(self._send_page())
        self.body.addWidget(self._missions_page())
        self.body.addWidget(self._studio_page())
        self.body.addWidget(self._locked_page())
        self.body.addWidget(self._offer_page())
        lay.addWidget(self.body, 1)
        return page

    def _locked_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 26, 18, 12)
        lay.setSpacing(10)
        self.lbl_why = _label()  # o plano da conta entra no _refresh_account
        for lbl in (_label(t("O plugin não funciona no seu plano"), "title"), self.lbl_why,
                    _label(t("Sem o plugin, você pode desenhar a área direto no Planner, pelo site."), "muted")):
            lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            lay.addWidget(lbl)
        self.btn_plans = _button(t("Ver os planos"), "main", lambda: webbrowser.open(f"{SITE_URL}/#planos"))
        lay.addWidget(self.btn_plans)
        lay.addWidget(_button(t("Abrir o Planner"), "plain", lambda: webbrowser.open(f"{SITE_URL}/planner")))
        lay.addWidget(_button(t("Já assinei: conferir de novo"), "plain", self._refresh_account))
        lay.addStretch(1)
        lay.addWidget(self._footer())
        return page

    def _send_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(6)

        lay.addWidget(_label(t("Camada"), "label"))
        self.cmb_layer = QgsMapLayerComboBox()
        self.cmb_layer.setFilters(QgsMapLayerProxyModel.Filter.PolygonLayer | QgsMapLayerProxyModel.Filter.LineLayer)
        lay.addWidget(self.cmb_layer)
        row = QHBoxLayout()
        self.btn_pick = _button(t("Selecionar no mapa"), "plain", self._pick_on_map)
        self.btn_all = _button(t("Selecionar tudo"), "plain", self._select_all)
        row.addWidget(self.btn_pick)
        row.addWidget(self.btn_all)
        lay.addLayout(row)

        self.card = QFrame()
        self.card.setObjectName("ftCard")
        cl = QHBoxLayout(self.card)
        cl.setContentsMargins(10, 9, 10, 9)
        cl.setSpacing(12)
        self.thumb = Thumb()
        cl.addWidget(self.thumb)
        ct = QVBoxLayout()
        ct.setSpacing(1)
        self.lbl_count = _label("", "muted")
        self.lbl_size = _label()
        self.lbl_size.setObjectName("ftBig")
        self.lbl_names = _label("", "muted")
        for w in (self.lbl_count, self.lbl_size, self.lbl_names):
            ct.addWidget(w)
        cl.addLayout(ct, 1)
        lay.addWidget(self.card)

        self.lbl_warn = _label("", "warn")
        lay.addWidget(self.lbl_warn)
        self.chk_holes = QCheckBox(t("Levar os recortes internos como áreas de restrição"))
        self.chk_holes.setChecked(True)
        self.chk_holes.setToolTip(t("Recorte interno é uma parte tirada de dentro da área, como um açude ou uma mata. A rota desvia dele com 10 m de margem, que você muda no Planner."))
        self.chk_holes.toggled.connect(lambda _on: self._update_selection())
        lay.addWidget(self.chk_holes)

        self.lbl_name = _label(t("Nome da missão"), "label")
        self.txt_name = QLineEdit()
        self.txt_name.setMaxLength(120)
        self.lbl_field = _label(t("Coluna com o nome"), "label")
        self.cmb_field = QgsFieldComboBox()
        self.cmb_field.fieldChanged.connect(lambda _f: self._update_selection())
        self.lbl_folder = _label(t("Pasta"), "label")
        self.cmb_save_folder = QComboBox()
        for w in (self.lbl_name, self.txt_name, self.lbl_field, self.cmb_field, self.lbl_folder, self.cmb_save_folder):
            lay.addWidget(w)
        lay.addSpacing(6)
        self.btn_open = _button(t("Abrir no Planner"), "main", self._open_planner)
        self.btn_open.setToolTip(t("Abre o Planner no navegador com o desenho selecionado."))
        self.btn_save = _button("", "plain", self._save)
        lay.addWidget(self.btn_open)
        lay.addWidget(self.btn_save)
        lay.addStretch(1)
        lay.addWidget(self._footer())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        return scroll

    def _missions_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(6)
        self.lbl_changes = _label("", "warn")
        self.btn_update = _button("", "main", self._update_missions)
        for w in (self.lbl_changes, self.btn_update):
            w.setVisible(False)
            lay.addWidget(w)
        self.cmb_folder = QComboBox()
        self.cmb_folder.setAccessibleName(t("Pasta"))
        self.cmb_folder.currentIndexChanged.connect(lambda _i: self._show_missions())
        lay.addWidget(self.cmb_folder)
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText(t("Buscar missão"))
        self.txt_search.setClearButtonEnabled(True)
        self.txt_search.textChanged.connect(lambda _t: self._filter_missions())
        lay.addWidget(self.txt_search)

        self.list_or_empty = QStackedWidget()
        self.lst = QListWidget()
        self.lst.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.lst.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        delegate = MissionDelegate(self.lst)
        delegate.opened.connect(self._open_mission)
        self.lst.setItemDelegate(delegate)
        self.lst.itemActivated.connect(lambda i: self._open_mission(i.data(MISSION_ROLE)))
        self.list_or_empty.addWidget(self.lst)

        empty = QWidget()
        el = QVBoxLayout(empty)
        el.setContentsMargins(8, 22, 8, 0)
        el.setSpacing(8)
        el.addWidget(Thumb(72, 60), 0, Qt.AlignmentFlag.AlignHCenter)
        self.lbl_empty = _label("", "title")
        self.lbl_empty_tip = _label("", "muted")
        for w in (self.lbl_empty, self.lbl_empty_tip):
            w.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            el.addWidget(w)
        self.btn_empty_send = _button(t("Enviar uma área"), "main", lambda: self.tabs.setCurrentIndex(SEND))
        self.btn_empty_planner = _button(t("Abrir o Planner"), "plain", lambda: webbrowser.open(f"{SITE_URL}/planner"))
        el.addWidget(self.btn_empty_send)
        el.addWidget(self.btn_empty_planner)
        el.addStretch(1)
        self.list_or_empty.addWidget(empty)
        lay.addWidget(self.list_or_empty, 1)

        self.lbl_totals = _label("", "label")
        lay.addWidget(self.lbl_totals)
        self.btn_show = _button(t("Mostrar no mapa"), "main", self._show_on_map)
        self.btn_reload = _button(t("Recarregar lista"), "plain", self._reload)
        lay.addWidget(self.btn_show)
        lay.addWidget(self.btn_reload)
        return page

    def _msg(self, text, level=Qgis.MessageLevel.Info, button=None):
        bar = self.iface.messageBar()
        if not button:
            bar.pushMessage("FlyTopo", text, level=level, duration=8)
            return
        item = bar.createMessage("FlyTopo", text)
        b = QPushButton(button[0])
        b.clicked.connect(lambda _c=False: button[1]())
        item.layout().addWidget(b)
        bar.pushWidget(item, level, 15)

    def _bg(self, work, done):
        """Roda work() fora da linha da tela e entrega done(resultado, erro) nela. O cofre do
        QGIS só é tocado aqui, antes: ele pode pedir a senha mestra."""
        try:
            self.session.require()
        except FlyTopoError as e:
            done(None, e)
            return
        self._thread(work, done)

    def _thread(self, work, done):
        box = {}

        def run():
            _loop = QEventLoop()  # noqa: F841 — sem ele o Qt não marca tempo (o limite da rede) nesta thread
            try:
                box["out"] = work()
            except FlyTopoError as e:
                box["error"] = e
            except Exception:  # noqa: BLE001 — nada de detalhe técnico na tela
                box["error"] = FlyTopoError(t("Não foi possível concluir agora. Tente de novo."))
            box["done"] = True

        threading.Thread(target=run, daemon=True).start()
        timer = QTimer(self.dock)

        def check():
            if not box.get("done"):
                return
            timer.stop()
            timer.deleteLater()
            done(box.get("out"), box.get("error"))

        timer.timeout.connect(check)
        timer.start(150)

    # ── Conta ──
    # ── FlyTopo Studio ──
    def _studio_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(6)
        lay.addWidget(_label(t("Envie uma camada vetorial para o Mapa do FlyTopo Studio neste computador."), "muted"))
        lay.addWidget(_label(t("Camada"), "label"))
        self.cmb_studio = QgsMapLayerComboBox()
        self.cmb_studio.setFilters(QgsMapLayerProxyModel.Filter.HasGeometry)
        self.cmb_studio.layerChanged.connect(lambda _l: self._watch_studio())
        lay.addWidget(self.cmb_studio)
        self.lbl_studio = _label("", "muted")
        lay.addWidget(self.lbl_studio)
        lay.addSpacing(6)
        self.btn_studio = _button(t("Enviar ao Studio"), "main", self._send_studio)
        lay.addWidget(self.btn_studio)
        lay.addWidget(_label(t("O Studio abre e pergunta em qual projeto a camada entra. A camada do QGIS não muda."), "muted"))
        lay.addStretch(1)
        lay.addWidget(self._footer())
        self._studio_layer = None
        return page

    def _offer_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 26, 18, 12)
        lay.setSpacing(10)
        for lbl in (_label(t("Enviar camadas ao FlyTopo Studio"), "title"),
                    _label(t("Leve pontos, linhas e polígonos do QGIS direto para o Mapa do Studio, neste computador.")),
                    _label(t("Faz parte do plano Studio, que tem tudo do PRO e mais o programa para processar as fotos do voo."), "muted")):
            lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            lay.addWidget(lbl)
        self.btn_offer = _button(t("Conhecer o Studio"), "main", lambda: webbrowser.open(f"{SITE_URL}/studio"))
        lay.addWidget(self.btn_offer)
        lay.addWidget(_button(t("Já assinei: conferir de novo"), "plain", self._refresh_account))
        lay.addStretch(1)
        lay.addWidget(self._footer())
        return page

    def _watch_studio(self):
        if self._studio_layer is not None:
            try:
                self._studio_layer.selectionChanged.disconnect(self._update_studio)
            except (RuntimeError, TypeError):
                pass  # a camada já saiu do projeto
        self._studio_layer = self.cmb_studio.currentLayer()
        if self._studio_layer is not None:
            self._studio_layer.selectionChanged.connect(self._update_studio)
        self._update_studio()

    def _update_studio(self, *_args):
        layer = self.cmb_studio.currentLayer()
        picked = layer.selectedFeatureCount() if layer else 0
        total = layer.featureCount() if layer else 0  # -1: o provedor não sabe contar
        if not layer:
            text = t("Abra no QGIS uma camada de pontos, linhas ou polígonos.")
        elif picked:
            text = t("Vai só a feição selecionada.") if picked == 1 else t("Vão só as {n} feições selecionadas.", n=picked)
        elif total == 0:
            text = t("Esta camada está vazia.")
        else:
            text = t("Vai a camada inteira. Para enviar uma parte, selecione as feições no mapa.")
        self.lbl_studio.setText(text)
        self.btn_studio.setEnabled(bool(layer) and (picked > 0 or total != 0))

    def _send_studio(self):
        layer = self.cmb_studio.currentLayer()
        if not layer:
            return
        if not layer.crs().isValid():
            self._msg(t("A camada está sem sistema de coordenadas. Defina o SRC dela no QGIS."), Qgis.MessageLevel.Warning)
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            feats = layer.selectedFeatures() if layer.selectedFeatureCount() else list(layer.getFeatures())
            exporter = QgsJsonExporter(layer, 9)  # converte para WGS 84, como o GeoJSON pede
            link = write_for_studio(layer.name(), exporter.exportFeatures(feats), studio_folder())
        except (ValueError, QgsCsException) as e:
            self._msg(str(e), Qgis.MessageLevel.Warning)
            return
        except OSError:
            self._msg(t("Não foi possível gravar a camada para o Studio. Confira o espaço em disco e tente de novo."), Qgis.MessageLevel.Warning)
            return
        finally:
            QApplication.restoreOverrideCursor()
        if QDesktopServices.openUrl(QUrl(link)):
            self._msg(t("Camada enviada. Se o FlyTopo Studio não abrir, atualize o programa e envie de novo."))
        else:
            self._msg(t("O FlyTopo Studio não abriu. Instale ou atualize o programa neste computador e envie de novo."), Qgis.MessageLevel.Warning)

    def _show_login(self, text, retry=False):
        self.tier, self.missions = None, None
        self.lbl_login.setText(text)
        self.btn_retry.setVisible(retry)
        self.btn_login.setVisible(not retry)
        self.pages.setCurrentIndex(0)

    def _refresh_account(self):
        try:
            if not self.session.token():
                self._show_login(t("Entre com a sua conta FlyTopo para usar o plugin. O login abre no navegador, como no FlyTopo Studio."))
                return
            status = self.session.plan_status()
            self.tier = account_plan(status)
            email = self.session.user_email() or t("Conta FlyTopo")
            self.lbl_account.setText(email)
            self.lbl_account.setToolTip(email)
            self.lbl_plan.setText(t("Plano {plano}", plano=tier_label(self.tier)))
            allowed = tier_has_pro(self.tier)
            if allowed:
                self._fill_folders(self.session.projects())
        except FlyTopoOffline as e:
            self._show_login(str(e), retry=True)
            return
        except FlyTopoError as e:
            self._show_login(str(e))
            return
        self.pages.setCurrentIndex(1)
        self.tabs.setVisible(allowed)
        if not allowed:  # grátis e Pessoal: nada do plugin fica liberado (decisão do dono, 29/12/2026)
            self.missions, self.changes = None, []
            self.lbl_why.setText(t("Sua conta está no plano {plano}. Levar áreas do QGIS ao Planner, salvar e atualizar missões por aqui faz parte dos planos PRO e Studio.",
                                   plano=tier_label(self.tier)))
            self.body.setCurrentIndex(LOCKED)
            return
        self._update_selection()
        self._tab_changed(self.tabs.currentIndex())

    def _fill_folders(self, folders):
        for combo, first in ((self.cmb_folder, [(t("Todas as missões"), ""), (t("Sem pasta"), "none")]), (self.cmb_save_folder, [(t("Sem pasta"), "")])):
            keep = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            for name, pid in first + [(f["name"], f["id"]) for f in folders]:
                combo.addItem(name, pid)
            combo.setCurrentIndex(max(0, combo.findData(keep)))
            combo.blockSignals(False)

    def _login(self):
        self.btn_login.setEnabled(False)
        self.lbl_login.setText(t("Conclua o login no navegador que abriu. Volte aqui depois."))

        def done(session, error):
            self.btn_login.setEnabled(True)
            if session:
                self.session.apply(session)
            self._refresh_account()
            if error:
                self.lbl_login.setText(str(error))

        self._thread(login_in_browser, done)

    def _logout(self):
        self.session.logout()
        self._refresh_account()

    def _tab_changed(self, i):
        if i == STUDIO and not tier_has_studio(self.tier):
            self.body.setCurrentIndex(OFFER)  # no PRO, a aba explica o que é e de qual plano faz parte
            return
        self.body.setCurrentIndex(i)
        if i == STUDIO:
            self._update_studio()
        if i != MISSIONS or not self.tier:
            return
        if self.missions is None:
            self._reload()
        else:
            self._show_changes()

    # ── Seleção ──
    def _watch(self, layer):
        """Ouve a camada escolhida, e não o mapa: o mapa só avisa das camadas visíveis."""
        if self._watched is not None:
            try:
                self._watched.selectionChanged.disconnect(self._selection_changed)
                self._watched.editingStopped.disconnect(self._selection_changed)
                self._watched.afterCommitChanges.disconnect(self._selection_changed)
            except (RuntimeError, TypeError):
                pass  # a camada já saiu do projeto
        self._watched = layer
        if layer is not None:
            layer.selectionChanged.connect(self._selection_changed)
            layer.editingStopped.connect(self._selection_changed)
            layer.afterCommitChanges.connect(self._selection_changed)  # salvou sem sair da edição

    def _layer_changed(self, layer):
        self._watch(layer)
        self.cmb_field.blockSignals(True)
        self.cmb_field.setLayer(layer)
        if layer:
            names = [f.name() for f in layer.fields()]
            self.cmb_field.setField(guess_name_field(names) or (names[0] if names else ""))
        self.cmb_field.blockSignals(False)
        self._update_selection()

    def _selection_changed(self, *_args):
        self._later.start()

    def _pick_on_map(self):
        layer = self.cmb_layer.currentLayer()
        if not layer:
            return
        self.iface.setActiveLayer(layer)
        self.iface.actionSelect().trigger()

    def _select_all(self):
        layer = self.cmb_layer.currentLayer()
        if layer:
            layer.selectAll()

    def _shapes(self, feature, is_line, tr):
        """As partes de uma feição, em WGS 84. ValueError se o desenho não serve."""
        geom = QgsGeometry(feature.geometry())
        if geom.isEmpty():
            raise ValueError(t("a feição está sem desenho"))
        if not is_line and not geom.isGeosValid():
            raise ValueError(t("o contorno cruza com ele mesmo. Corrija a geometria."))
        geom.transform(tr)
        geom.convertToMultiType()
        out = []
        for k, part in enumerate(geom.asMultiPolyline() if is_line else geom.asMultiPolygon(), 1):
            src = {"fid": feature.id(), "part": k}
            if is_line:
                out.append({**src, "line": clean_line([(p.x(), p.y()) for p in part])})
            else:
                out.append({**src, "ring": clean_ring([(p.x(), p.y()) for p in part[0]]),
                            "holes": [[(p.x(), p.y()) for p in hole] for hole in part[1:]]})
        return out

    def _read_selection(self):
        """(itens prontos, motivos do que ficou de fora). Cada parte de uma feição é um item."""
        layer = self.cmb_layer.currentLayer()
        if not layer or layer.selectedFeatureCount() == 0:
            return [], []
        if layer.selectedFeatureCount() > MAX_BATCH:
            raise FlyTopoError(t("Selecione até {n} feições por vez.", n=MAX_BATCH))
        if not layer.crs().isValid():
            raise FlyTopoError(t("A camada está sem sistema de coordenadas. Defina o SRC dela no QGIS."))
        is_line = layer.geometryType() == QgsWkbTypes.GeometryType.LineGeometry
        tr = QgsCoordinateTransform(layer.crs(), WGS84, QgsProject.instance())
        meter = QgsDistanceArea()
        meter.setSourceCrs(WGS84, QgsProject.instance().transformContext())
        meter.setEllipsoid("WGS84")
        field = self.cmb_field.currentField()
        has_field = bool(field) and layer.fields().indexOf(field) >= 0
        items, problems = [], []
        # O QGIS devolve a seleção fora de ordem: pelo id, a lista e os nomes saem sempre iguais.
        for f in sorted(layer.selectedFeatures(), key=lambda x: x.id()):
            raw = f.attribute(field) if has_field else None
            name = "" if raw is None or (isinstance(raw, QVariant) and raw.isNull()) else clean_name(str(raw))
            try:
                ready = self._shapes(f, is_line, tr)
                for item in ready:
                    item["name"] = t("{nome} (parte {n})", nome=name, n=item["part"]) if name and len(ready) > 1 else name
                    pts = [QgsPointXY(x, y) for x, y in item.get("line") or item["ring"]]
                    item["size"] = meter.measureLine(pts) if is_line else meter.measurePolygon(pts) / 10000
                    if not is_line and self.chk_holes.isChecked():
                        clean_holes(item["holes"])  # recusa já aqui, e não ao enviar
                items += ready
            except QgsCsException:
                problems.append((name, t("a posição não pôde ser convertida para WGS 84")))
            except ValueError as e:
                problems.append((name, str(e)))
        if len(items) > MAX_BATCH:
            raise FlyTopoError(t("Selecione até {n} feições por vez.", n=MAX_BATCH))
        for item, name in zip(items, unique_names([i["name"] for i in items], layer.name())):
            item["name"] = name
        return items, problems

    def _update_selection(self):
        if not self.dock:
            return
        layer = self.cmb_layer.currentLayer()
        notes = []
        try:
            self.items, problems = self._read_selection()
        except FlyTopoError as e:
            self.items, problems = [], []
            notes.append(str(e))
        n = len(self.items)
        is_line = bool(layer) and layer.geometryType() == QgsWkbTypes.GeometryType.LineGeometry

        self.thumb.set_shapes([(i.get("line") or i["ring"], "ring" in i) for i in self.items])
        total = sum(i["size"] for i in self.items)
        if not layer:
            self.lbl_count.setText(t("Abra no QGIS uma camada de polígonos (áreas) ou de linhas (corredores)."))
        elif not n:
            self.lbl_count.setText(t("Nenhuma feição pronta para enviar.") if problems or notes
                                   else t("Nada selecionado. Selecione uma ou mais feições da camada."))
        elif is_line:
            self.lbl_count.setText(t("1 corredor selecionado") if n == 1 else t("{n} corredores selecionados", n=n))
        else:
            self.lbl_count.setText(t("1 área selecionada") if n == 1 else t("{n} áreas selecionadas", n=n))
        if is_line:
            size = f"{fmt_num(total / 1000, 2)} km" if total >= 1000 else f"{round(total)} m"
        else:
            size = f"{fmt_num(total, 2)} ha"
        self.lbl_size.setText(size)
        self.lbl_size.setVisible(n > 0)
        names = ", ".join(i["name"] for i in self.items[:3])
        if n > 3:
            names = t("{nomes} e mais {n}", nomes=names, n=n - 3)
        self.lbl_names.setText(names)
        self.lbl_names.setVisible(n > 1)

        if problems:
            name, why = problems[0]
            first = f"{name}: {why}" if name else why
            notes.append(t("Ficou de fora: {n}. {motivo}", n=len(problems), motivo=first))
        self.lbl_warn.setText("\n".join(notes))
        self.lbl_warn.setVisible(bool(notes))
        self.chk_holes.setVisible(any(i.get("holes") for i in self.items))

        for w in (self.lbl_name, self.txt_name):
            w.setVisible(n == 1)
        if n == 1:
            self.txt_name.setText(self.items[0]["name"])
        for w in (self.lbl_field, self.cmb_field):
            w.setVisible(n > 1)
        for w in (self.lbl_folder, self.cmb_save_folder):
            w.setVisible(n > 0)
        self.btn_pick.setEnabled(bool(layer))
        self.btn_all.setEnabled(bool(layer))

        self.btn_open.setVisible(n <= 1)
        self.btn_open.setEnabled(n == 1)
        self.btn_save.setText(t("Salvar {n} missões", n=n) if n > 1 else t("Salvar como missão"))
        self.btn_save.setEnabled(n > 0)
        kind = "main" if n > 1 else "plain"
        if self.btn_save.property("ft") != kind:
            self.btn_save.setProperty("ft", kind)
            self.btn_save.style().unpolish(self.btn_save)
            self.btn_save.style().polish(self.btn_save)

    def _to_send(self):
        items = [dict(i) for i in self.items]
        if len(items) == 1:
            items[0]["name"] = clean_name(self.txt_name.text()) or items[0]["name"]
        if not self.chk_holes.isChecked():
            for i in items:
                i["left_out"] = bool(i.get("holes"))  # recorte que a pessoa preferiu não levar
                i["holes"] = []
        return items

    def _open_planner(self):
        try:
            _browse(planner_url(self._to_send()[0]))
            self._msg(t("Desenho enviado ao Planner no navegador. Entre com a mesma conta, se pedir."))
        except (FlyTopoError, ValueError) as e:
            self._msg(str(e), Qgis.MessageLevel.Warning)

    def _save(self):
        items = self._to_send()
        folder = self.cmb_save_folder.currentData() or ""
        layer, with_holes = self.cmb_layer.currentLayer(), self.chk_holes.isChecked()
        self.btn_save.setEnabled(False)

        def done(saved, error):
            self.btn_save.setEnabled(bool(self.items))
            if error:
                self._msg(str(error), Qgis.MessageLevel.Warning)
                return
            self.missions = None
            ids = {m["name"]: m["id"] for m in saved}
            self._add_links(layer, {ids[i["name"]]: new_link(layer.id(), i, with_holes) for i in items if i["name"] in ids} if self._alive(layer) else {})
            if len(saved) == 1:
                self._msg(t('Missão "{nome}" salva.', nome=saved[0]["name"]), Qgis.MessageLevel.Success,
                          (t("Abrir no Planner"), lambda: webbrowser.open(mission_url(saved[0]["id"]))))
            else:
                self._msg(t("{n} missões salvas. Abra cada uma no Planner para marcar a decolagem e escolher o drone.", n=len(saved)), Qgis.MessageLevel.Success)
            self.cmb_folder.setCurrentIndex(max(0, self.cmb_folder.findData(folder or "none")))
            self.tabs.setCurrentIndex(MISSIONS)

        self._bg(lambda: self.session.save_missions(items, folder or None), done)

    # ── Missões ligadas ao desenho do QGIS ──
    def _alive(self, layer):
        """A camada continua no projeto? (o pedido ao FlyTopo leva alguns segundos)"""
        return any(lyr is layer for lyr in QgsProject.instance().mapLayers().values())

    def _links(self, layer):
        """{id da missão: vínculo} desta camada. Camada duplicada leva a cópia dos vínculos da outra: não valem."""
        try:
            data = json.loads(layer.customProperty(LINKS_KEY) or "{}")
        except (TypeError, ValueError):
            return {}
        return {k: v for k, v in data.items() if isinstance(v, dict) and v.get("layer") == layer.id()} if isinstance(data, dict) else {}

    def _add_links(self, layer, links):
        """Fica na camada e vai junto quando a pessoa salva o projeto do QGIS."""
        if links and self._alive(layer):
            layer.setCustomProperty(LINKS_KEY, json.dumps({**self._links(layer), **links}))
            QgsProject.instance().setDirty(True)

    def _same_place(self, item, mission):
        """É o mesmo talhão? A parte em comum tem de ser pelo menos metade do maior dos dois. Em alguns formatos o número
        da feição muda quando se apaga outra, e sem isto a missão receberia o contorno do vizinho ou da fazenda inteira."""
        def geom(ring, line):
            if line:
                return QgsGeometry.fromPolylineXY([QgsPointXY(x, y) for x, y in line]).buffer(0.00008, 4)  # uns 8 m: não pega a estrada paralela
            return QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in ring]]).makeValid()

        new = geom(item.get("ring"), item.get("line"))
        axis = mission_axis(mission.get("axis")) if item.get("line") else []
        ring = [] if item.get("line") else mission_area(mission.get("polygon"))
        if not axis and not ring:
            return False
        old = geom(ring, axis)
        big = max(new.area(), old.area())
        return big > 0 and new.intersection(old).area() >= 0.5 * big

    def _sizes(self, item, mission):
        """"de 4,00 ha para 4,50 ha", para a pessoa conferir antes de trocar."""
        meter = QgsDistanceArea()
        meter.setSourceCrs(WGS84, QgsProject.instance().transformContext())
        meter.setEllipsoid("WGS84")

        def size(pts):
            pts = [QgsPointXY(x, y) for x, y in pts]
            return f"{fmt_num(meter.measureLine(pts))} m" if item.get("line") else f"{fmt_num(meter.measurePolygon(pts) / 10000, 2)} ha"

        before = mission_axis(mission.get("axis")) if item.get("line") else mission_area(mission.get("polygon"))
        return t("de {antes} para {depois}", antes=size(before), depois=size(item.get("line") or item["ring"]))

    def _find_changes(self):
        """(missões a atualizar, quantas não dá, camadas em edição)."""
        by_id = {m["id"]: m for m in self.missions or []}
        changes, bad, editing, linked = [], 0, [], []
        for layer in QgsProject.instance().mapLayers().values():
            if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
                continue
            links = {k: v for k, v in self._links(layer).items() if k in by_id}
            if not links:
                continue
            linked.append(layer)
            if layer.isModified():
                editing.append(layer.name())
                continue
            is_line = layer.geometryType() == QgsWkbTypes.GeometryType.LineGeometry
            tr = QgsCoordinateTransform(layer.crs(), WGS84, QgsProject.instance())
            request = QgsFeatureRequest().setFilterFids(list({v["fid"] for v in links.values() if isinstance(v.get("fid"), int)}))
            features = {f.id(): f for f in layer.getFeatures(request)}
            for mid, link in links.items():
                feature, mission = features.get(link.get("fid")), by_id[mid]
                if feature is None:
                    continue  # apagada no QGIS: a missão continua como está
                try:
                    item = next((i for i in self._shapes(feature, is_line, tr) if i["part"] == link.get("part")), None)
                    if item is None:
                        bad += 1
                        continue
                    if not link_changed(link, item):
                        continue
                    fresh = new_link(layer.id(), item, link.get("holes"))
                    if not edited_in_planner(fresh, mission):
                        # O desenho do FlyTopo já é este: o projeto do QGIS foi fechado sem salvar depois da atualização.
                        self._add_links(layer, {mid: fresh})
                        continue
                    if (mission.get("type") or "area") != ("corridor" if is_line else "area") or not self._same_place(item, mission):
                        bad += 1
                        continue
                except (ValueError, QgsCsException):
                    bad += 1
                    continue
                changes.append({"id": mid, "updated_at": mission["updated_at"], "item": item, "holes": bool(link.get("holes")),
                                "layer": layer, "name": clean_name(mission.get("name") or "") or t("Missão sem nome"),
                                "sizes": self._sizes(item, mission), "edited": edited_in_planner(link, mission)})
        self._watch_linked(linked)
        return changes, bad, editing

    def _watch_linked(self, layers):
        """Ouve as camadas de onde saíram missões: o aviso muda assim que a edição é salva, sem trocar de aba."""
        for old in self._linked:
            try:
                for signal in (old.layerModified, old.editingStopped, old.afterCommitChanges):
                    signal.disconnect(self._drawing_changed)
            except (RuntimeError, TypeError):
                pass  # a camada já saiu do projeto
        self._linked = layers
        for layer in layers:
            for signal in (layer.layerModified, layer.editingStopped, layer.afterCommitChanges):
                signal.connect(self._drawing_changed)

    def _drawing_changed(self, *_args):
        self._later_changes.start()

    def _changes_later(self):
        if self.tier and self.pages.currentIndex() == 1 and self.tabs.currentIndex() == MISSIONS and self.btn_update.isEnabled():
            self._show_changes()

    def _show_changes(self):
        if self.missions is None:
            self.changes, bad, editing = [], 0, []
            self._watch_linked([])
        else:
            self.changes, bad, editing = self._find_changes()
        n, notes = len(self.changes), []
        if n:
            notes.append(t("1 desenho mudou no QGIS depois do envio.") if n == 1 else t("{n} desenhos mudaram no QGIS depois do envio.", n=n))
        if bad:
            notes.append(t("Não dá para atualizar: {n}. O desenho está com problema ou mudou demais. Confira a geometria ou salve como missão nova.", n=bad))
        if editing:
            notes.append(t("Salve a edição da camada no QGIS para conferir se algo mudou: {nomes}.", nomes=", ".join(editing[:3])))
        self.lbl_changes.setText("\n".join(notes))
        self.lbl_changes.setVisible(bool(notes))
        self.btn_update.setText(t("Atualizar 1 missão") if n == 1 else t("Atualizar {n} missões", n=n))
        self.btn_update.setVisible(n > 0)

    def _confirm(self, text, button):
        box = QMessageBox(QMessageBox.Icon.Question, "FlyTopo", text, QMessageBox.StandardButton.Cancel, self.dock)
        box.setTextFormat(Qt.TextFormat.PlainText)  # nome de missão nunca vira HTML
        ok = box.addButton(button, QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        return box.clickedButton() is ok

    def _update_missions(self):
        self._show_changes()  # o desenho pode ter mudado de novo desde o aviso
        changes = self.changes[:MAX_BATCH]
        if not changes:
            return

        def names(cs, sizes=False):
            txt = ", ".join(f"{c['name']} ({c['sizes']})" if sizes else c["name"] for c in cs[:5])
            return t("{nomes} e mais {n}", nomes=txt, n=len(cs) - 5) if len(cs) > 5 else txt

        text = [t("Atualizar com o desenho do QGIS: {nomes}.", nomes=names(changes, True)),
                t("O desenho muda. O drone, a altura e a decolagem continuam. A rota é calculada de novo: abra cada missão no Planner, confira, salve e envie de novo ao drone antes de voar.")]
        left = [c for c in changes if not c["holes"] and c["item"].get("holes")]
        if left:
            text.append(t("Os recortes destas não vão, porque a opção estava desmarcada no envio, e a rota passa por cima deles: {nomes}.", nomes=names(left)))
        edited = [c for c in changes if c["edited"]]
        if edited:
            text.append(t("O desenho destas também foi mudado no Planner, e essa mudança será perdida: {nomes}.", nomes=names(edited)))
        if not self._confirm("\n\n".join(text), self.btn_update.text()):
            return
        self.btn_update.setEnabled(False)
        self.btn_update.setText(t("Atualizando…"))

        def done(out, error):
            self.btn_update.setEnabled(True)
            ids, skipped, stopped = out or ([], [], error)
            for c in changes:
                if c["id"] in ids and self._alive(c["layer"]):
                    self._add_links(c["layer"], {c["id"]: new_link(c["layer"].id(), c["item"], c["holes"])})
            if ids:
                self._msg(t("Antes de voar, confira no Planner e envie de novo ao drone. Missões atualizadas: {n}.", n=len(ids)), Qgis.MessageLevel.Success)
            if skipped:
                self._msg(t("Mudaram no FlyTopo agora há pouco e ficaram como estavam: {n}. Confira a lista e tente de novo.", n=len(skipped)), Qgis.MessageLevel.Warning)
            if stopped:
                self._msg(str(stopped), Qgis.MessageLevel.Warning)
            self._reload()

        self._bg(lambda: self.session.update_missions(changes), done)

    # ── Missões ──
    def _reload(self):
        self.btn_reload.setEnabled(False)
        self.btn_reload.setText(t("Carregando…"))

        def done(out, error):
            self.btn_reload.setEnabled(True)
            self.btn_reload.setText(t("Recarregar lista"))
            if error:
                self._msg(str(error), Qgis.MessageLevel.Warning)
                if self.missions is None:
                    self._empty(t("Não foi possível carregar as missões"), str(error), False)
                return
            folders, self.missions = out
            self._fill_folders(folders)
            self._measure()
            self._show_missions()
            self._show_changes()
            self._refresh_layers()

        self._bg(lambda: (self.session.projects(), self.session.missions()), done)

    def _measure(self):
        meter = QgsDistanceArea()
        meter.setSourceCrs(WGS84, QgsProject.instance().transformContext())
        meter.setEllipsoid("WGS84")
        self.area_ha = {}
        for m in self.missions:
            ring = mission_area(m.get("polygon"))
            if ring:
                self.area_ha[m["id"]] = meter.measurePolygon([QgsPointXY(x, y) for x, y in ring]) / 10000

    def _in_folder(self, folder):
        ms = self.missions or []
        if not folder:
            return ms
        return [m for m in ms if (not m.get("project_id") if folder == "none" else m.get("project_id") == folder)]

    def _empty(self, title, tip, actions):
        self.lbl_empty.setText(title)
        self.lbl_empty_tip.setText(tip)
        self.btn_empty_send.setVisible(actions)
        self.btn_empty_planner.setVisible(actions)
        self.list_or_empty.setCurrentIndex(1)
        for w in (self.txt_search, self.lbl_totals, self.btn_show):
            w.setVisible(False)

    def _show_missions(self):
        if self.missions is None:
            return
        ms = self._in_folder(self.cmb_folder.currentData())
        self.lst.clear()
        if not ms:
            title = t("Nenhuma missão nesta pasta") if self.missions else t("Nenhuma missão salva")
            self._empty(title, t("Envie uma área do QGIS ou crie a missão no Planner."), True)
            return
        for m in ms:
            s = mission_summary(m.get("summary"))
            corridor = m.get("type") == "corridor"
            ring, axis = mission_area(m.get("polygon")), mission_axis(m.get("axis"))
            shapes = [(axis, False)] if corridor and axis else [(ring, True)] if ring and not corridor else []
            if not shapes and s and len(s["route"]) > 1:
                shapes = [(s["route"], False)]
            data = {"id": m["id"], "name": clean_name(m.get("name") or "") or t("Missão sem nome"),
                    "line": mission_line(m, self.area_ha.get(m["id"])), "shapes": shapes}
            item = QListWidgetItem(self.lst)
            item.setData(MISSION_ROLE, data)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, f"{data['name']}, {data['line']}")
            item.setToolTip(data["line"])
        self.list_or_empty.setCurrentIndex(0)
        self.txt_search.setVisible(len(ms) > 8)
        self.lbl_totals.setText(totals_text(totals(ms)))
        self.lbl_totals.setVisible(True)
        self.btn_show.setVisible(True)
        self._filter_missions()

    def _filter_missions(self):
        q = self.txt_search.text().strip().casefold() if self.txt_search.isVisibleTo(self.body) else ""
        for i in range(self.lst.count()):
            it = self.lst.item(i)
            it.setHidden(bool(q) and q not in it.data(MISSION_ROLE)["name"].casefold())

    def _open_mission(self, m):
        webbrowser.open(mission_url(m["id"]))

    # ── Missões no mapa ──
    def _our_layer(self, key):
        for lyr in QgsProject.instance().mapLayers().values():
            if lyr.customProperty(LAYER_KEY) == key and isinstance(lyr, QgsVectorLayer) and lyr.isValid():
                return lyr
        return None

    def _show_on_map(self):
        folder = self.cmb_folder.currentData() or ""
        layers = self._draw(folder, create=True)
        box = None
        for lyr in layers:
            lyr.updateExtents()
            e = lyr.extent()
            if lyr.featureCount() and not e.isNull():
                box = e if box is None else box
                box.combineExtentWith(e)
        if box is None:
            self._msg(t("Estas missões ainda não têm desenho para mostrar."), Qgis.MessageLevel.Info)
            return
        canvas = self.iface.mapCanvas()
        tr = QgsCoordinateTransform(WGS84, canvas.mapSettings().destinationCrs(), QgsProject.instance())
        try:
            canvas.setExtent(tr.transformBoundingBox(box))
            canvas.zoomByFactor(1.15)
        except QgsCsException:
            pass
        canvas.refresh()

    def _refresh_layers(self):
        """Depois de Atualizar: refaz só as camadas que já estão no mapa, sem mexer na vista."""
        folders = {""}
        for lyr in QgsProject.instance().mapLayers().values():
            key = lyr.customProperty(LAYER_KEY)
            if isinstance(key, str) and "|" in key:
                folders.add(key.split("|", 1)[1])
        for folder in folders:
            self._draw(folder, create=False)

    def _draw(self, folder, create):
        label = self.cmb_folder.itemText(max(0, self.cmb_folder.findData(folder)))
        fa, fr = [], []
        for m in self._in_folder(folder):
            s = mission_summary(m.get("summary"))
            attrs = [
                m.get("name") or "",
                round(s["time_min"], 1) if s else None,
                round(s["distance_m"] / 1000, 2) if s else None,
                s["batteries"] if s else None,
                s["photos"] if s else None,
                s["drone"] if s else None,
                mission_url(m["id"]),
            ]
            corridor = m.get("type") == "corridor"
            ring = [] if corridor else mission_area(m.get("polygon"))
            if ring:
                fa.append((QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in ring + [ring[0]]]]), attrs))
            line = s["route"] if s and len(s["route"]) > 1 else mission_axis(m.get("axis")) if corridor else []
            if len(line) > 1:
                fr.append((QgsGeometry.fromPolylineXY([QgsPointXY(x, y) for x, y in line]), attrs))
        out = []
        for key, kind, title, rows in (
            (f"areas|{folder}", "Polygon", t("FlyTopo · {pasta} · áreas", pasta=label), fa),
            (f"routes|{folder}", "LineString", t("FlyTopo · {pasta} · rotas", pasta=label), fr),
        ):
            lyr = self._our_layer(key)
            if not lyr and (not create or not rows):
                continue
            if lyr and lyr.isEditable():
                self._msg(t('A camada "{nome}" está em edição e não foi atualizada.', nome=lyr.name()), Qgis.MessageLevel.Warning)
                continue
            if not lyr:
                lyr = self._new_layer(key, kind, title)
            self._fill(lyr, rows)
            out.append(lyr)
        return out

    def _new_layer(self, key, kind, title):
        lyr = QgsVectorLayer(f"{kind}?crs=EPSG:4326", title, "memory")
        lyr.dataProvider().addAttributes([
            QgsField("nome", QVariant.String),
            QgsField("tempo_min", QVariant.Double),
            QgsField("dist_km", QVariant.Double),
            QgsField("baterias", QVariant.Int),
            QgsField("fotos", QVariant.Int),
            QgsField("drone", QVariant.String),
            QgsField("abrir", QVariant.String),
        ])
        lyr.updateFields()
        lyr.setCustomProperty(LAYER_KEY, key)
        # Cores do mapa do Planner: área em azul, rota em âmbar.
        symbol = lyr.renderer().symbol()
        if kind == "Polygon":
            symbol.symbolLayer(0).setFillColor(QColor(84, 172, 253, 40))
            symbol.symbolLayer(0).setStrokeColor(QColor("#54acfd"))
        else:
            symbol.setColor(QColor("#ffc53d"))
        # No topo da lista: criada junto da camada ativa, ela podia ficar escondida atrás de outra.
        QgsProject.instance().addMapLayer(lyr, False)
        QgsProject.instance().layerTreeRoot().insertLayer(0, lyr)
        return lyr

    def _fill(self, lyr, rows):
        """Troca as feições e mantém a camada: o estilo e a ordem que a pessoa escolheu ficam."""
        dp = lyr.dataProvider()
        dp.truncate()
        names = ["nome", "tempo_min", "dist_km", "baterias", "fotos", "drone", "abrir"]
        feats = []
        for geom, attrs in rows:
            f = QgsFeature(lyr.fields())
            f.setGeometry(geom)
            for name, value in zip(names, attrs):
                i = lyr.fields().indexOf(name)
                if i >= 0:
                    f.setAttribute(i, value)
            feats.append(f)
        dp.addFeatures(feats)
        lyr.updateExtents()
        lyr.triggerRepaint()
