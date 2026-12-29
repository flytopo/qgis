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
    "Pessoal": ("Personal", "Personal"),
    "Teste PRO": ("PRO Trial", "Prueba PRO"),
    "Tudo certo!": ("All set!", "¡Todo listo!"),
    "Pode voltar ao QGIS. Esta aba pode ser fechada.": (
        "You can go back to QGIS. This tab can be closed.",
        "Puedes volver a QGIS. Esta pestaña se puede cerrar."),
    "Link inválido": ("Invalid link", "Enlace no válido"),
    "Volte ao QGIS e clique em “Entrar pelo navegador” de novo.": (
        "Go back to QGIS and click “Sign in with browser” again.",
        "Vuelve a QGIS y haz clic en “Iniciar sesión con el navegador” otra vez."),
    "{marca} para QGIS": ("{marca} for QGIS", "{marca} para QGIS"),
    "O login não foi concluído no navegador.": (
        "Sign-in was not completed in the browser.",
        "El inicio de sesión no se completó en el navegador."),
    "Não foi possível concluir o login.": ("Could not complete the sign-in.", "No se pudo completar el inicio de sesión."),
    "A sessão terminou. Entre de novo.": ("Your session has ended. Sign in again.", "La sesión terminó. Vuelve a iniciar sesión."),
    "Sem conexão com o FlyTopo. Confira a internet e tente de novo.": (
        "Could not connect to FlyTopo. Check your internet connection and try again.",
        "Sin conexión con FlyTopo. Revisa la conexión a internet e inténtalo de nuevo."),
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
    "a área tem {n} recortes internos; o limite é {limite}": (
        "the area has {n} holes; the limit is {limite}",
        "el área tiene {n} huecos; el límite es {limite}"),
    "O desenho tem vértices demais para abrir no navegador. Simplifique a geometria ou use Salvar como missão.": (
        "The drawing has too many vertices to open in the browser. Simplify the geometry or use Save as mission.",
        "El dibujo tiene demasiados vértices para abrirlo en el navegador. Simplifica la geometría o usa Guardar como misión."),
    "Levar os recortes internos como áreas de restrição": (
        "Send the holes as keep-out areas",
        "Llevar los huecos como áreas de restricción"),
    "Recorte interno é uma parte tirada de dentro da área, como um açude ou uma mata. A rota desvia dele com 10 m de margem, que você muda no Planner.": (
        "A hole is a part cut out of the inside of the area, such as a pond or a patch of woods. The route goes around it with a 10 m margin, which you can change in the Planner.",
        "Un hueco es una parte recortada de dentro del área, como una laguna o un monte. La ruta lo rodea con 10 m de margen, que puedes cambiar en el Planner."),
    "Recorte {n}": ("Hole {n}", "Hueco {n}"),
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
    "coordenada fora do mundo: a camada está em WGS 84?": (
        "coordinate outside the world: is the layer in WGS 84?",
        "coordenada fuera del mundo: ¿la capa está en WGS 84?"),
    "a área precisa de pelo menos 3 vértices": (
        "the area needs at least 3 vertices", "el área necesita al menos 3 vértices"),
    "a área tem {n} vértices; o limite é {limite}. Simplifique a geometria.": (
        "the area has {n} vertices; the limit is {limite}. Simplify the geometry.",
        "el área tiene {n} vértices; el límite es {limite}. Simplifica la geometría."),
    "Não foi possível salvar a missão.": ("Could not save the mission.", "No se pudo guardar la misión."),
    # Planos e atualização das missões (1.0.1)
    # Studio
    "Envie uma camada vetorial para o Mapa do FlyTopo Studio neste computador.": (
        "Send a vector layer to the FlyTopo Studio Map on this computer.",
        "Envía una capa vectorial al Mapa de FlyTopo Studio en este ordenador."),
    "Enviar camadas ao FlyTopo Studio": ("Send layers to FlyTopo Studio", "Enviar capas a FlyTopo Studio"),
    "Leve pontos, linhas e polígonos do QGIS direto para o Mapa do Studio, neste computador.": (
        "Take points, lines and polygons from QGIS straight to the Studio Map, on this computer.",
        "Lleva puntos, líneas y polígonos de QGIS directamente al Mapa de Studio, en este ordenador."),
    "Faz parte do plano Studio, que tem tudo do PRO e mais o programa para processar as fotos do voo.": (
        "It is part of the Studio plan, which has everything in PRO plus the program that processes your flight photos.",
        "Forma parte del plan Studio, que tiene todo lo de PRO y además el programa para procesar las fotos del vuelo."),
    "Conhecer o Studio": ("See FlyTopo Studio", "Conocer Studio"),
    "Enviar ao Studio": ("Send to Studio", "Enviar a Studio"),
    "O Studio abre e pergunta em qual projeto a camada entra. A camada do QGIS não muda.": (
        "Studio opens and asks which project the layer goes into. The QGIS layer does not change.",
        "Studio se abre y pregunta en qué proyecto entra la capa. La capa de QGIS no cambia."),
    "Abra no QGIS uma camada de pontos, linhas ou polígonos.": (
        "Open a point, line or polygon layer in QGIS.",
        "Abre en QGIS una capa de puntos, líneas o polígonos."),
    "Vai só a feição selecionada.": ("Only the selected feature will be sent.", "Solo se envía la entidad seleccionada."),
    "Vão só as {n} feições selecionadas.": (
        "Only the {n} selected features will be sent.", "Solo se envían las {n} entidades seleccionadas."),
    "Esta camada está vazia.": ("This layer is empty.", "Esta capa está vacía."),
    "Vai a camada inteira. Para enviar uma parte, selecione as feições no mapa.": (
        "The whole layer will be sent. To send part of it, select the features on the map.",
        "Se envía la capa completa. Para enviar una parte, selecciona las entidades en el mapa."),
    "A camada é grande demais para enviar de uma vez. Selecione menos feições.": (
        "The layer is too large to send at once. Select fewer features.",
        "La capa es demasiado grande para enviarla de una vez. Selecciona menos entidades."),
    "Não foi possível gravar a camada para o Studio. Confira o espaço em disco e tente de novo.": (
        "The layer could not be saved for Studio. Check the disk space and try again.",
        "No se pudo guardar la capa para Studio. Comprueba el espacio en disco e inténtalo de nuevo."),
    "Camada enviada. Se o FlyTopo Studio não abrir, atualize o programa e envie de novo.": (
        "Layer sent. If FlyTopo Studio does not open, update the program and send it again.",
        "Capa enviada. Si FlyTopo Studio no se abre, actualiza el programa y envíala de nuevo."),
    "O FlyTopo Studio não abriu. Instale ou atualize o programa neste computador e envie de novo.": (
        "FlyTopo Studio did not open. Install or update the program on this computer and send the layer again.",
        "FlyTopo Studio no se abrió. Instala o actualiza el programa en este ordenador y envía la capa de nuevo."),
    "O plugin não funciona no seu plano": (
        "The plugin does not work on your plan",
        "El plugin no funciona en tu plan"),
    "Sua conta está no plano {plano}. Levar áreas do QGIS ao Planner, salvar e atualizar missões por aqui faz parte dos planos PRO e Studio.": (
        "Your account is on the {plano} plan. Sending areas from QGIS to the Planner and saving and updating missions from here are part of the PRO and Studio plans.",
        "Tu cuenta está en el plan {plano}. Llevar áreas de QGIS al Planner y guardar y actualizar misiones desde aquí forma parte de los planes PRO y Studio."),
    "Sem o plugin, você pode desenhar a área direto no Planner, pelo site.": (
        "Without the plugin, you can draw the area directly in the Planner, on the website.",
        "Sin el plugin, puedes dibujar el área directamente en el Planner, en el sitio."),
    "O plugin é dos planos PRO e Studio. Veja os planos em flytopo.com.": (
        "The plugin is for the PRO and Studio plans. See the plans at flytopo.com.",
        "El plugin es de los planes PRO y Studio. Mira los planes en flytopo.com."),
    "Já assinei: conferir de novo": (
        "I already subscribed: check again",
        "Ya me suscribí: comprobar de nuevo"),
    "Nenhuma feição pronta para enviar.": (
        "No features ready to send.",
        "Ninguna entidad lista para enviar."),
    "Ver os planos": (
        "See the plans",
        "Ver los planes"),
    "Recarregar lista": (
        "Reload list",
        "Recargar lista"),
    "a missão ficaria com {n} áreas de restrição; o limite é {limite}": (
        "the mission would have {n} keep-out areas; the limit is {limite}",
        "la misión quedaría con {n} áreas de restricción; el límite es {limite}"),
    "1 desenho mudou no QGIS depois do envio.": (
        "1 drawing changed in QGIS after it was sent.",
        "1 dibujo cambió en QGIS después del envío."),
    "{n} desenhos mudaram no QGIS depois do envio.": (
        "{n} drawings changed in QGIS after they were sent.",
        "{n} dibujos cambiaron en QGIS después del envío."),
    "Não dá para atualizar: {n}. O desenho está com problema ou mudou demais. Confira a geometria ou salve como missão nova.": (
        "Cannot be updated: {n}. The drawing has a problem or changed too much. Check the geometry or save it as a new mission.",
        "No se puede actualizar: {n}. El dibujo tiene un problema o cambió demasiado. Revisa la geometría o guárdalo como misión nueva."),
    "Salve a edição da camada no QGIS para conferir se algo mudou: {nomes}.": (
        "Save the layer edits in QGIS to check whether anything changed: {nomes}.",
        "Guarda la edición de la capa en QGIS para comprobar si algo cambió: {nomes}."),
    "Atualizar 1 missão": (
        "Update 1 mission",
        "Actualizar 1 misión"),
    "Atualizar {n} missões": (
        "Update {n} missions",
        "Actualizar {n} misiones"),
    "Atualizar com o desenho do QGIS: {nomes}.": (
        "Update with the drawing from QGIS: {nomes}.",
        "Actualizar con el dibujo de QGIS: {nomes}."),
    "O desenho muda. O drone, a altura e a decolagem continuam. A rota é calculada de novo: abra cada missão no Planner, confira, salve e envie de novo ao drone antes de voar.": (
        "The drawing changes. The drone, the height and the takeoff point stay the same. The route is calculated again: open each mission in the Planner, check it, save it and send it to the drone again before flying.",
        "El dibujo cambia. El dron, la altura y el despegue siguen igual. La ruta se calcula de nuevo: abre cada misión en el Planner, revísala, guárdala y envíala de nuevo al dron antes de volar."),
    "O desenho destas também foi mudado no Planner, e essa mudança será perdida: {nomes}.": (
        "The drawing of these was also changed in the Planner, and that change will be lost: {nomes}.",
        "El dibujo de estas también se cambió en el Planner, y ese cambio se perderá: {nomes}."),
    "de {antes} para {depois}": ("from {antes} to {depois}", "de {antes} a {depois}"),
    "Os recortes destas não vão, porque a opção estava desmarcada no envio, e a rota passa por cima deles: {nomes}.": (
        "The holes of these are not sent, because the option was cleared when they were saved, and the route flies over them: {nomes}.",
        "Los huecos de estas no van, porque la opción estaba desmarcada en el envío, y la ruta pasa por encima de ellos: {nomes}."),
    "Atualizando…": (
        "Updating…",
        "Actualizando…"),
    "Antes de voar, confira no Planner e envie de novo ao drone. Missões atualizadas: {n}.": (
        "Before flying, check in the Planner and send to the drone again. Missions updated: {n}.",
        "Antes de volar, revisa en el Planner y envía de nuevo al dron. Misiones actualizadas: {n}."),
    "Mudaram no FlyTopo agora há pouco e ficaram como estavam: {n}. Confira a lista e tente de novo.": (
        "Just changed in FlyTopo and were left as they were: {n}. Check the list and try again.",
        "Cambiaron en FlyTopo hace un momento y quedaron como estaban: {n}. Revisa la lista e inténtalo de nuevo."),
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
