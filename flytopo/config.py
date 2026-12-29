# -*- coding: utf-8 -*-
"""Endereços públicos do FlyTopo Hub (os mesmos do site e do FlyTopo Studio).

A chave abaixo é a chave publicável do Supabase, a mesma que vai no site: ela só
identifica o projeto. Quem decide o que cada conta vê e grava são as regras do
banco (RLS) e o login da pessoa.
"""

SITE_URL = "https://flytopo.com"
SUPABASE_URL = "https://yajyiyaspasyyziemmwr.supabase.co"
# Public client key, not a secret: it is served to every visitor of flytopo.com and grants nothing without a login.
SUPABASE_PUBLISHABLE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InlhanlpeWFzcGFzeXl6aWVtbXdyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzYxMTU2MDUsImV4cCI6MjA5MTY5MTYwNX0.Yrpgb-1PumNeBHaAzgnEcq1oAtcjCw_TR1827nMkTgk"  # pragma: allowlist secret

# Área máxima do plano grátis (ha), a mesma de MAX_AREA_STARTER_HA no site. Vale só se a conta não disser a dela.
STARTER_MAX_HA = 2.0
