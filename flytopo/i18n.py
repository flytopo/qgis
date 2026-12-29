# -*- coding: utf-8 -*-
"""Idiomas do plugin: português, inglês e espanhol, pelo idioma do QGIS.

A chave é o texto em português, que fica no código: t("Baterias: {n}", n=2). Sem
tradução, aparece o português. Frase nova: escreva t("…") e ponha o inglês e o espanhol
em TEXTS; tests/test_i18n.py acusa a que faltar e a que tiver campos diferentes.
Fora do QGIS (testes) o idioma é o português.
"""

import re

TEXTS = {
    # Conta e login
    "Entre com a sua conta FlyTopo para usar o plugin.": (
        "Sign in with your FlyTopo account to use the plugin.",
        "Inicia sesión con tu cuenta de FlyTopo para usar el plugin."),
    "Entre com a sua conta FlyTopo para usar o plugin. O login abre no navegador, como no FlyTopo Studio.": (
        "Sign in with your FlyTopo account to use the plugin. The sign-in page opens in your browser, as in FlyTopo Studio.",
        "Inicia sesión con tu cuenta de FlyTopo para usar el plugin. El inicio de sesión se abre en el navegador, como en FlyTopo Studio."),
    "Entrar pelo navegador": ("Sign in with browser", "Iniciar sesión con el navegador"),
    "Sair": ("Sign out", "Cerrar sesión"),
    "Conclua o login no navegador que abriu. Volte aqui depois.": (
        "Finish signing in in the browser that opened. Then come back here.",
        "Termina de iniciar sesión en el navegador que se abrió. Después vuelve aquí."),
    "Conta FlyTopo": ("FlyTopo account", "Cuenta de FlyTopo"),
    "Starter (grátis)": ("Starter (free)", "Starter (gratis)"),
    "Teste PRO": ("PRO Trial", "Prueba PRO"),
    "Pronto! Volte ao QGIS: esta aba pode ser fechada.": (
        "All set! Go back to QGIS: you can close this tab.",
        "¡Listo! Vuelve a QGIS: puedes cerrar esta pestaña."),
    "Pedido inválido.": ("Invalid request.", "Solicitud no válida."),
    "O login não foi concluído no navegador.": (
        "Sign-in was not completed in the browser.",
        "El inicio de sesión no se completó en el navegador."),
    "Não foi possível concluir o login.": ("Could not complete the sign-in.", "No se pudo completar el inicio de sesión."),
    "A sessão terminou. Entre de novo.": ("Your session has ended. Sign in again.", "La sesión terminó. Vuelve a iniciar sesión."),
    "Sem conexão com o FlyTopo. Confira a internet e tente de novo.": (
        "Could not connect to FlyTopo. Check your internet connection and try again.",
        "Sin conexión con FlyTopo. Revisa la conexión a internet e inténtalo de nuevo."),
    "Esta ação é do plano PRO. Assine em flytopo.com para salvar missões e pastas.": (
        "This action requires the PRO plan. Subscribe at flytopo.com to save missions and folders.",
        "Esta acción es del plan PRO. Suscríbete en flytopo.com para guardar misiones y carpetas."),
    "Erro {codigo} do FlyTopo.": ("FlyTopo error {codigo}.", "Error {codigo} de FlyTopo."),
    # Enviar área
    "Plano {plano}": ("{plano} plan", "Plan {plano}"),
    "Tentar de novo": ("Try again", "Intentar de nuevo"),
    "Não foi possível concluir agora. Tente de novo.": (
        "Could not finish right now. Try again.",
        "No se pudo completar ahora. Inténtalo de nuevo."),
    "Enviar área": ("Send area", "Enviar área"),
    "Selecionar no mapa": ("Select on map", "Seleccionar en el mapa"),
    "Selecionar tudo": ("Select all", "Seleccionar todo"),
    "Abra no QGIS uma camada de polígonos (áreas) ou de linhas (corredores).": (
        "Open a polygon layer (areas) or a line layer (corridors) in QGIS.",
        "Abre en QGIS una capa de polígonos (áreas) o de líneas (corredores)."),
    "Nada selecionado. Selecione uma ou mais feições da camada.": (
        "Nothing selected. Select one or more features in the layer.",
        "Nada seleccionado. Selecciona una o más entidades de la capa."),
    "1 área selecionada": ("1 area selected", "1 área seleccionada"),
    "{n} áreas selecionadas": ("{n} areas selected", "{n} áreas seleccionadas"),
    "1 corredor selecionado": ("1 corridor selected", "1 corredor seleccionado"),
    "{n} corredores selecionados": ("{n} corridors selected", "{n} corredores seleccionados"),
    "{nomes} e mais {n}": ("{nomes} and {n} more", "{nomes} y {n} más"),
    "{nome} (parte {n})": ("{nome} (part {n})", "{nome} (parte {n})"),
    "Selecione até {n} feições por vez.": (
        "Select up to {n} features at a time.",
        "Selecciona hasta {n} entidades a la vez."),
    "A camada está sem sistema de coordenadas. Defina o SRC dela no QGIS.": (
        "The layer has no coordinate system. Set its CRS in QGIS.",
        "La capa no tiene sistema de coordenadas. Define su SRC en QGIS."),
    "Ficou de fora: {n}. {motivo}": ("Left out: {n}. {motivo}", "Quedaron fuera: {n}. {motivo}"),
    "a feição está sem desenho": ("the feature has no geometry", "la entidad no tiene geometría"),
    "o contorno cruza com ele mesmo. Corrija a geometria.": (
        "the outline crosses itself. Fix the geometry.",
        "el contorno se cruza consigo mismo. Corrige la geometría."),
    "a posição não pôde ser convertida para WGS 84": (
        "the position could not be converted to WGS 84",
        "la posición no se pudo convertir a WGS 84"),
    "a linha precisa de pelo menos 2 vértices": (
        "the line needs at least 2 vertices",
        "la línea necesita al menos 2 vértices"),
    "a linha tem {n} vértices; o limite é {limite}. Simplifique a geometria.": (
        "the line has {n} vertices; the limit is {limite}. Simplify the geometry.",
        "la línea tiene {n} vértices; el límite es {limite}. Simplifica la geometría."),
    "a área tem {n} furos; o limite é {limite}": (
        "the area has {n} holes; the limit is {limite}",
        "el área tiene {n} huecos; el límite es {limite}"),
    "O desenho tem vértices demais para abrir no navegador. Simplifique a geometria ou use Salvar como missão.": (
        "The drawing has too many vertices to open in the browser. Simplify the geometry or use Save as mission.",
        "El dibujo tiene demasiados vértices para abrirlo en el navegador. Simplifica la geometría o usa Guardar como misión."),
    "Corredor é do plano PRO.": ("Corridor missions require the PRO plan.", "El corredor es del plan PRO."),
    "Levar os furos como áreas de restrição": (
        "Send the holes as keep-out areas",
        "Llevar los huecos como áreas de restricción"),
    "A rota desvia do furo com 10 m de margem, que você muda no Planner.": (
        "The route goes around the hole with a 10 m margin, which you can change in the Planner.",
        "La ruta rodea el hueco con 10 m de margen, que puedes cambiar en el Planner."),
    "Furo {n}": ("Hole {n}", "Hueco {n}"),
    "Nome da missão": ("Mission name", "Nombre de la misión"),
    "Coluna com o nome": ("Name column", "Columna con el nombre"),
    "Abre o Planner no navegador com o desenho selecionado.": (
        "Opens the Planner in your browser with the selected drawing.",
        "Abre el Planner en el navegador con el dibujo seleccionado."),
    "Desenho enviado ao Planner no navegador. Entre com a mesma conta, se pedir.": (
        "Drawing sent to the Planner in your browser. Sign in with the same account if asked.",
        "Dibujo enviado al Planner en el navegador. Inicia sesión con la misma cuenta, si te lo pide."),
    "Salvar como missão": ("Save as mission", "Guardar como misión"),
    "Salvar {n} missões": ("Save {n} missions", "Guardar {n} misiones"),
    "Missão \"{nome}\" salva.": ("Mission \"{nome}\" saved.", "Misión \"{nome}\" guardada."),
    "{n} missões salvas. Abra cada uma no Planner para marcar a decolagem e escolher o drone.": (
        "{n} missions saved. Open each one in the Planner to set the takeoff point and choose the drone.",
        "{n} misiones guardadas. Abre cada una en el Planner para marcar el despegue y elegir el dron."),
    "Camada": ("Layer", "Capa"),
    "Pasta": ("Folder", "Carpeta"),
    "Abrir no Planner": ("Open in the Planner", "Abrir en el Planner"),
    "Salvar missões e pastas é do plano PRO.": (
        "Saving missions and folders requires the PRO plan.", "Guardar misiones y carpetas es del plan PRO."),
    "Acima de {limite} ha só no PRO: no plano grátis o Planner não aceita esta área.": (
        "Areas over {limite} ha require PRO: on the free plan, the Planner does not accept this area.",
        "Más de {limite} ha solo en el PRO: en el plan gratis, el Planner no acepta esta área."),
    "coordenada fora do mundo: a camada está em WGS 84?": (
        "coordinate outside the world: is the layer in WGS 84?",
        "coordenada fuera del mundo: ¿la capa está en WGS 84?"),
    "a área precisa de pelo menos 3 vértices": (
        "the area needs at least 3 vertices", "el área necesita al menos 3 vértices"),
    "a área tem {n} vértices; o limite é {limite}. Simplifique a geometria.": (
        "the area has {n} vertices; the limit is {limite}. Simplify the geometry.",
        "el área tiene {n} vértices; el límite es {limite}. Simplifica la geometría."),
    "Não foi possível salvar a missão.": ("Could not save the mission.", "No se pudo guardar la misión."),
    # Missões
    "Missões": ("Missions", "Misiones"),
    "Buscar missão": ("Search missions", "Buscar misión"),
    "Abrir": ("Open", "Abrir"),
    "Corredor": ("Corridor", "Corredor"),
    "baterias: {n}": ("batteries: {n}", "baterías: {n}"),
    "falta concluir no Planner": ("to be finished in the Planner", "falta terminar en el Planner"),
    "Missão sem nome": ("Unnamed mission", "Misión sin nombre"),
    "Missões: {n}. Abra cada uma no Planner e salve para ver tempo e baterias.": (
        "Missions: {n}. Open and save each one in the Planner to see time and batteries.",
        "Misiones: {n}. Abre cada una en el Planner y guárdala para ver tiempo y baterías."),
    "Mostrar no mapa": ("Show on map", "Mostrar en el mapa"),
    "Atualizar": ("Refresh", "Actualizar"),
    "Carregando…": ("Loading…", "Cargando…"),
    "Nenhuma missão salva": ("No saved missions", "Ninguna misión guardada"),
    "Nenhuma missão nesta pasta": ("No missions in this folder", "Ninguna misión en esta carpeta"),
    "Envie uma área do QGIS ou crie a missão no Planner.": (
        "Send an area from QGIS or create the mission in the Planner.",
        "Envía un área desde QGIS o crea la misión en el Planner."),
    "Enviar uma área": ("Send an area", "Enviar un área"),
    "Abrir o Planner": ("Open the Planner", "Abrir el Planner"),
    "Não foi possível carregar as missões": ("Could not load the missions", "No se pudieron cargar las misiones"),
    "Estas missões ainda não têm desenho para mostrar.": (
        "These missions have no drawing to show yet.",
        "Estas misiones aún no tienen un dibujo para mostrar."),
    "A camada \"{nome}\" está em edição e não foi atualizada.": (
        "The layer \"{nome}\" is being edited and was not updated.",
        "La capa \"{nome}\" está en edición y no se actualizó."),
    "Todas as missões": ("All missions", "Todas las misiones"),
    "Sem pasta": ("No folder", "Sin carpeta"),
    "FlyTopo · {pasta} · áreas": ("FlyTopo · {pasta} · areas", "FlyTopo · {pasta} · áreas"),
    "FlyTopo · {pasta} · rotas": ("FlyTopo · {pasta} · routes", "FlyTopo · {pasta} · rutas"),
    "Missões: {missoes} · {tempo} · {distancia} · baterias: {baterias} · {area} ha": (
        "Missions: {missoes} · {tempo} · {distancia} · batteries: {baterias} · {area} ha",
        "Misiones: {missoes} · {tempo} · {distancia} · baterías: {baterias} · {area} ha"),
    "({n} sem resumo: abra no Planner e salve de novo)": (
        "({n} without a summary: open in the Planner and save again)",
        "({n} sin resumen: abre en el Planner y guarda de nuevo)"),
    "Como usar": ("How to use", "Cómo usar"),
}

_COLUMN = {"en": 0, "es": 1}
_lang = None


def from_locale(locale):
    """pt_BR → pt, es_MX → es, qualquer outro → en (a mesma regra do site e do Studio)."""
    code = (locale or "").lower()[:2]
    return code if code in ("pt", "es") else "en"


def set_lang(value):
    global _lang
    _lang = value


def lang():
    global _lang
    if _lang is None:
        try:
            from qgis.core import QgsApplication

            _lang = from_locale(QgsApplication.locale())
        except Exception:  # noqa: BLE001 — sem QGIS (testes)
            _lang = "pt"
    return _lang


def t(text, **values):
    pair = TEXTS.get(text)
    out = pair[_COLUMN[lang()]] if pair and lang() in _COLUMN else text
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), out)
