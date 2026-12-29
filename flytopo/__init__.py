# -*- coding: utf-8 -*-
"""FlyTopo para QGIS: leva áreas do QGIS ao Planner do FlyTopo Hub e traz as missões
salvas para o mapa. Exige entrar com a conta FlyTopo."""


def classFactory(iface):  # noqa: N802 (nome exigido pelo QGIS)
    from .plugin import FlyTopoPlugin

    return FlyTopoPlugin(iface)
