# -*- coding: utf-8 -*-
"""Token de renovação no cofre de senhas do QGIS (QgsAuthManager), cifrado com a
senha mestra. Nas configurações comuns fica só a referência do cofre."""

from qgis.core import QgsApplication, QgsAuthMethodConfig, QgsSettings

_KEY = "flytopo/authcfg"
_NAME = "FlyTopo (plugin)"


class TokenStore:
    def _manager(self):
        am = QgsApplication.authManager()
        if am.isDisabled():
            return None
        return am

    def load(self):
        am = self._manager()
        ref = QgsSettings().value(_KEY, "")
        if not am or not ref:
            return None
        cfg = QgsAuthMethodConfig()
        if not am.loadAuthenticationConfig(ref, cfg, True):
            return None
        return cfg.config("password") or None

    def save(self, token):
        am = self._manager()
        if not am:
            return
        ref = QgsSettings().value(_KEY, "")
        cfg = QgsAuthMethodConfig()
        if ref:
            am.loadAuthenticationConfig(ref, cfg, True)
        cfg.setName(_NAME)
        cfg.setMethod("Basic")
        cfg.setConfig("username", "flytopo")
        cfg.setConfig("password", token)
        if ref and cfg.id():
            am.updateAuthenticationConfig(cfg)
        else:
            am.storeAuthenticationConfig(cfg)
            QgsSettings().setValue(_KEY, cfg.id())

    def clear(self):
        am = self._manager()
        ref = QgsSettings().value(_KEY, "")
        if am and ref:
            am.removeAuthenticationConfig(ref)
        QgsSettings().remove(_KEY)
