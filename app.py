import base64
import csv
import hashlib
import hmac
import html
import io
import json
import random
import re
import time
import uuid
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeout
from datetime import datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse
import httpx
import streamlit as st
from google import genai
from google.genai import types
from openai import OpenAI

try:
    from zoneinfo import ZoneInfo
    TZ_LOCAL = ZoneInfo("America/Santiago")
except Exception:
    TZ_LOCAL = None

# Configuración de la página
st.set_page_config(page_title="MAGI", page_icon="⚖️", layout="wide")

# Helpers de parámetros de URL (se usan desde el inicio para tema y sesión)
def _obtener_param(clave):
    try:
        val = st.query_params.get(clave)
        if isinstance(val, list):
            return val[0] if val else None
        return val
    except Exception:
        return None

def _guardar_param(clave, valor):
    try:
        st.query_params[clave] = valor
    except Exception:
        pass

def _borrar_param(clave):
    try:
        if clave in st.query_params:
            del st.query_params[clave]
    except Exception:
        pass

# Estado inicial del tema visual (oscuro por defecto, persistente en URL)
if "tema" not in st.session_state:
    tema_url = str(_obtener_param("tema") or "").strip().lower()
    st.session_state.tema = "claro" if tema_url == "claro" else "oscuro"

def cambiar_tema():
    nuevo = "claro" if st.session_state.tema == "oscuro" else "oscuro"
    st.session_state.tema = nuevo
    if nuevo == "claro":
        _guardar_param("tema", "claro")
    else:
        _borrar_param("tema")
    st.rerun()

# --- Tema visual MAGI (NERV / Evangelion — Modo oscuro y modo claro) ---
def aplicar_tema_magi(tema="oscuro"):
    es_claro = (tema == "claro")

    if es_claro:
        css_vars = """
        :root {
            color-scheme: light;
            --magi-bg: #f4f1ea;
            --magi-panel: #fbfaf7;
            --magi-surface: #eae5da;
            --magi-amber: #d96200;
            --magi-amber-soft: rgba(217, 98, 0, 0.34);
            --magi-amber-faint: rgba(217, 98, 0, 0.09);
            --magi-amber-text: #a34300;
            --magi-ok: #007a60;
            --magi-ok-soft: rgba(0, 122, 96, 0.32);
            --magi-ok-bg: #e5f5f0;
            --magi-err: #c81e32;
            --magi-err-bg: #fdecef;
            --magi-warn: #a86400;
            --magi-text: #18202c;
            --magi-muted: #526074;
            --magi-link: #006d57;
            --magi-border-subtle: rgba(24, 32, 44, 0.16);
            --magi-header-bg: rgba(244, 241, 234, 0.90);
            --magi-sidebar-bg: linear-gradient(180deg, #ece8df 0%, #f4f1ea 100%);
            --magi-msg-user-bg: #f7f3ea;
            --magi-msg-ai-bg: #fdfcf9;
            --magi-input-bg: #ffffff;
            --magi-hex-idle-fill: #f8f5ee;
            --magi-hex-idle-stroke: #b5a790;
            --magi-hex-idle-inner: rgba(217, 98, 0, 0.38);
            --magi-hex-idle-text: #5a4a35;
            --magi-hex-wait-fill: #fff1e2;
            --magi-hex-ok-fill: #e4f5ef;
            --magi-hex-err-fill: #fdecef;
            --magi-hex-frame: rgba(217, 98, 0, 0.40);
            --magi-primary-bg: linear-gradient(135deg, #d96200 0%, #b44a00 100%);
            --magi-primary-hover: linear-gradient(135deg, #eb6e00 0%, #c95400 100%);
            --magi-primary-fg: #ffffff;
            --magi-font-mono: 'Share Tech Mono', 'IBM Plex Mono', monospace;
            --magi-font-sans: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        """
    else:
        css_vars = """
        :root {
            color-scheme: dark;
            --magi-bg: #07090d;
            --magi-panel: #0d1118;
            --magi-surface: #121822;
            --magi-amber: #ff7a00;
            --magi-amber-soft: rgba(255, 122, 0, 0.28);
            --magi-amber-faint: rgba(255, 122, 0, 0.10);
            --magi-amber-text: #ffb266;
            --magi-ok: #00d8a7;
            --magi-ok-soft: rgba(0, 216, 167, 0.28);
            --magi-ok-bg: rgba(0, 216, 167, 0.11);
            --magi-err: #ff3347;
            --magi-err-bg: rgba(255, 51, 71, 0.13);
            --magi-warn: #f59e0b;
            --magi-text: #e6edf3;
            --magi-muted: #8b9bb4;
            --magi-link: #4fd1c5;
            --magi-border-subtle: rgba(139, 155, 180, 0.18);
            --magi-header-bg: rgba(7, 9, 13, 0.80);
            --magi-sidebar-bg: linear-gradient(180deg, #0a0d13 0%, #0d121a 100%);
            --magi-msg-user-bg: #10151e;
            --magi-msg-ai-bg: #0c1219;
            --magi-input-bg: #0d121a;
            --magi-hex-idle-fill: #0d121a;
            --magi-hex-idle-stroke: rgba(255, 122, 0, 0.50);
            --magi-hex-idle-inner: rgba(255, 122, 0, 0.25);
            --magi-hex-idle-text: #ffb266;
            --magi-hex-wait-fill: rgba(255, 122, 0, 0.12);
            --magi-hex-ok-fill: rgba(0, 216, 167, 0.12);
            --magi-hex-err-fill: rgba(255, 51, 71, 0.14);
            --magi-hex-frame: rgba(255, 122, 0, 0.30);
            --magi-primary-bg: linear-gradient(135deg, #ff7a00 0%, #e06200 100%);
            --magi-primary-hover: linear-gradient(135deg, #ff9129 0%, #ff7a00 100%);
            --magi-primary-fg: #07090d;
            --magi-font-mono: 'Share Tech Mono', 'IBM Plex Mono', monospace;
            --magi-font-sans: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        """

    css_base = """
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&family=Share+Tech+Mono&display=swap');

        /* Oculta elementos internos de Streamlit (mantiene visible el botón » del menú lateral) */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        [data-testid="stAppDeployButton"] {display: none !important;}
        [data-testid="stToolbarActions"] {display: none !important;}
        [data-testid="stDecoration"] {display: none !important;}

        /* Fondo base y trama táctica */
        .stApp {
            background-color: var(--magi-bg);
            color: var(--magi-text);
            font-family: var(--magi-font-sans);
        }

        header[data-testid="stHeader"] {
            background: var(--magi-header-bg) !important;
            backdrop-filter: blur(8px);
            border-bottom: 1px solid var(--magi-amber-soft);
        }

        .main .block-container {
            padding-top: 3.6rem;
            padding-bottom: 5.5rem;
            max-width: 1020px;
            position: relative;
            z-index: 1;
        }

        /* Quita el espacio vertical de bloques que solo contienen <style> */
        [data-testid="stElementContainer"]:has(style) {
            display: none !important;
        }

        /* Barra lateral estilo consola */
        section[data-testid="stSidebar"] {
            background: var(--magi-sidebar-bg) !important;
            border-right: 1px solid var(--magi-amber-soft);
        }
        section[data-testid="stSidebar"] hr {
            border-color: var(--magi-amber-soft) !important;
            margin: 0.9rem 0 !important;
        }

        /* Tipografía base y encabezados */
        h1, h2, h3 {
            font-family: var(--magi-font-mono) !important;
            letter-spacing: 0.04em;
        }
        h1 {
            color: var(--magi-amber) !important;
            text-transform: uppercase;
        }
        h2 {
            color: var(--magi-amber-text) !important;
        }
        code {
            font-family: var(--magi-font-mono) !important;
            color: var(--magi-amber-text) !important;
            background: var(--magi-amber-faint) !important;
            border: 1px solid var(--magi-amber-soft);
            border-radius: 3px;
            padding: 0.06rem 0.32rem !important;
        }

        /* Botones tácticos */
        .stButton > button,
        .stDownloadButton > button,
        [data-testid="stFormSubmitButton"] > button {
            border-radius: 3px !important;
            font-family: var(--magi-font-mono) !important;
            letter-spacing: 0.03em;
            font-size: 0.85rem !important;
            transition: all 0.16s ease !important;
            border: 1px solid var(--magi-amber-soft) !important;
            background-color: var(--magi-surface) !important;
            color: var(--magi-text) !important;
        }
        .stButton > button:hover,
        .stDownloadButton > button:hover,
        [data-testid="stFormSubmitButton"] > button:hover {
            border-color: var(--magi-amber) !important;
            box-shadow: 0 0 10px rgba(255, 122, 0, 0.22);
        }
        .stButton > button[kind="primary"],
        [data-testid="stFormSubmitButton"] > button[kind="primary"] {
            background: var(--magi-primary-bg) !important;
            border-color: var(--magi-amber) !important;
            color: var(--magi-primary-fg) !important;
            font-weight: 700 !important;
        }
        .stButton > button[kind="primary"] p,
        .stButton > button[kind="primary"] span,
        [data-testid="stFormSubmitButton"] > button[kind="primary"] p,
        [data-testid="stFormSubmitButton"] > button[kind="primary"] span {
            color: var(--magi-primary-fg) !important;
        }
        .stButton > button[kind="primary"]:hover,
        [data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
            background: var(--magi-primary-hover) !important;
            box-shadow: 0 0 14px rgba(255, 122, 0, 0.36);
        }

        /* Botones de historial en barra lateral alineados a la izquierda */
        section[data-testid="stSidebar"] div[class*="st-key-sel_"] button {
            justify-content: flex-start !important;
            text-align: left !important;
            font-family: var(--magi-font-sans) !important;
            font-size: 0.83rem !important;
            overflow: hidden;
        }
        section[data-testid="stSidebar"] div[class*="st-key-sel_"] button p {
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            margin: 0;
        }

        /* Botón de papelera compacto y nítido */
        div[class*="st-key-del_"] button {
            padding-left: 0.25rem !important;
            padding-right: 0.25rem !important;
            border-color: var(--magi-border-subtle) !important;
            color: var(--magi-muted) !important;
        }
        div[class*="st-key-del_"] button:hover {
            border-color: var(--magi-err) !important;
            color: var(--magi-err) !important;
            background: var(--magi-err-bg) !important;
            box-shadow: 0 0 8px rgba(255, 51, 71, 0.22);
        }

        /* Formularios (Login) */
        [data-testid="stForm"] {
            background: var(--magi-panel);
            border: 1px solid var(--magi-amber-soft);
            border-top: 3px solid var(--magi-amber);
            border-radius: 3px;
            padding: 1.4rem 1.35rem 1.2rem 1.35rem;
            box-shadow: 0 10px 26px rgba(0, 0, 0, 0.20);
        }

        /* Mensajes de chat */
        [data-testid="stChatMessage"] {
            background: var(--magi-panel);
            border: 1px solid var(--magi-border-subtle);
            border-radius: 3px;
            padding: 0.95rem 1.1rem;
            margin-bottom: 0.85rem;
            gap: 0.8rem;
        }
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
            background: var(--magi-msg-user-bg);
            border-left: 3px solid var(--magi-amber);
        }
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
            background: var(--magi-msg-ai-bg);
            border-left: 3px solid var(--magi-ok);
        }
        [data-testid="stChatMessageAvatarUser"],
        [data-testid="stChatMessageAvatarAssistant"] {
            border-radius: 3px !important;
            background: var(--magi-panel) !important;
        }
        [data-testid="stChatMessageAvatarUser"] {
            border: 1px solid var(--magi-amber) !important;
        }
        [data-testid="stChatMessageAvatarAssistant"] {
            border: 1px solid var(--magi-ok) !important;
        }

        /* Subtítulos de sección del veredicto de NAOKO */
        [data-testid="stChatMessageContent"] h3 {
            font-size: 0.98rem !important;
            color: var(--magi-amber) !important;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            border-bottom: 1px solid var(--magi-amber-soft);
            padding-bottom: 0.28rem;
            margin-top: 1.05rem !important;
            margin-bottom: 0.6rem !important;
        }
        [data-testid="stChatMessageContent"] h3:first-child {
            margin-top: 0.1rem !important;
            color: var(--magi-ok) !important;
            border-bottom-color: var(--magi-ok-soft);
        }
        [data-testid="stChatMessageContent"] p,
        [data-testid="stChatMessageContent"] li {
            line-height: 1.58;
            color: var(--magi-text);
        }
        [data-testid="stChatMessageContent"] a {
            color: var(--magi-link) !important;
        }

        /* Desplegables (Registro / Fuentes / Salud) */
        [data-testid="stExpander"] {
            background: var(--magi-panel);
            border: 1px solid var(--magi-amber-soft) !important;
            border-radius: 3px !important;
            margin-top: 0.45rem;
        }
        [data-testid="stExpander"] summary {
            font-family: var(--magi-font-mono) !important;
            font-size: 0.84rem !important;
            color: var(--magi-amber-text) !important;
        }

        /* Pestañas dentro del registro y admin */
        button[data-baseweb="tab"] {
            font-family: var(--magi-font-mono) !important;
            font-size: 0.82rem !important;
            letter-spacing: 0.03em;
            color: var(--magi-muted) !important;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: var(--magi-amber) !important;
        }
        div[data-baseweb="tab-highlight"] {
            background-color: var(--magi-amber) !important;
        }

        /* Barra inferior de entrada de chat */
        [data-testid="stChatInput"] {
            border-color: var(--magi-amber-soft) !important;
            border-radius: 3px !important;
            background: var(--magi-input-bg) !important;
        }
        [data-testid="stChatInput"]:focus-within {
            border-color: var(--magi-amber) !important;
            box-shadow: 0 0 12px rgba(255, 122, 0, 0.22) !important;
        }
        [data-testid="stChatInput"] textarea {
            font-family: var(--magi-font-sans) !important;
            color: var(--magi-text) !important;
        }

        /* Tarjetas de métricas del Panel Admin */
        [data-testid="stMetric"] {
            background: var(--magi-panel);
            border: 1px solid var(--magi-amber-soft);
            border-top: 2px solid var(--magi-amber);
            border-radius: 3px;
            padding: 0.7rem 0.85rem;
        }
        [data-testid="stMetricLabel"] {
            font-family: var(--magi-font-mono) !important;
            text-transform: uppercase;
            font-size: 0.72rem !important;
            letter-spacing: 0.05em;
            color: var(--magi-muted) !important;
        }
        [data-testid="stMetricValue"] {
            font-family: var(--magi-font-mono) !important;
            color: var(--magi-ok) !important;
        }

        /* Scrollbars discretas */
        ::-webkit-scrollbar {
            width: 7px;
            height: 7px;
        }
        ::-webkit-scrollbar-track {
            background: var(--magi-bg);
        }
        ::-webkit-scrollbar-thumb {
            background: var(--magi-amber-soft);
            border-radius: 2px;
        }
        ::-webkit-scrollbar-thumb:hover {
            background: var(--magi-amber);
        }

        /* --- Componentes HTML propios de MAGI --- */
        .magi-sidebar-brand {
            display: flex;
            align-items: center;
            gap: 0.62rem;
            border: 1px solid var(--magi-amber-soft);
            border-left: 4px solid var(--magi-amber);
            background: linear-gradient(135deg, var(--magi-amber-faint) 0%, var(--magi-panel) 75%);
            padding: 0.58rem 0.72rem;
            margin-bottom: 0.5rem;
            border-radius: 2px;
        }
        .magi-mini-triad {
            width: 40px;
            height: 36px;
            flex-shrink: 0;
        }
        .magi-mini-hex {
            fill: var(--magi-hex-idle-fill);
            stroke: var(--magi-amber);
            stroke-width: 2.1;
        }
        .magi-mini-core {
            fill: var(--magi-ok);
        }
        .magi-sidebar-info {
            min-width: 0;
        }
        .magi-sidebar-title {
            font-family: var(--magi-font-mono);
            font-size: 1.38rem;
            font-weight: 700;
            letter-spacing: 0.16em;
            color: var(--magi-amber);
            line-height: 1.05;
        }
        .magi-sidebar-sub {
            font-family: var(--magi-font-mono);
            font-size: 0.62rem;
            letter-spacing: 0.09em;
            color: var(--magi-muted);
            margin-top: 0.22rem;
            text-transform: uppercase;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        .magi-login-hero {
            text-align: center;
            padding: 0.85rem 1rem 0.8rem 1rem;
            margin-bottom: 0.65rem;
            border-bottom: 1px solid var(--magi-amber-soft);
        }
        .magi-login-code {
            font-family: var(--magi-font-mono);
            font-size: 0.68rem;
            letter-spacing: 0.18em;
            color: var(--magi-ok);
            text-transform: uppercase;
            margin-bottom: 0.28rem;
        }
        .magi-login-title {
            font-family: var(--magi-font-mono);
            font-size: 2.85rem;
            font-weight: 700;
            letter-spacing: 0.24em;
            color: var(--magi-amber);
            line-height: 1;
        }
        .magi-login-sub {
            font-family: var(--magi-font-mono);
            font-size: 0.72rem;
            letter-spacing: 0.10em;
            color: var(--magi-muted);
            margin-top: 0.45rem;
            text-transform: uppercase;
        }

        .magi-topbar {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.65rem;
            padding: 0.58rem 0.9rem;
            margin-bottom: 0.95rem;
            background: linear-gradient(90deg, var(--magi-amber-faint) 0%, var(--magi-panel) 50%, var(--magi-ok-bg) 100%);
            border: 1px solid var(--magi-amber-soft);
            border-left: 4px solid var(--magi-amber);
            border-radius: 2px;
        }
        .magi-topbar-left {
            display: flex;
            align-items: baseline;
            gap: 0.6rem;
            flex-wrap: wrap;
        }
        .magi-topbar-name {
            font-family: var(--magi-font-mono);
            font-size: 1.25rem;
            font-weight: 700;
            letter-spacing: 0.18em;
            color: var(--magi-amber);
        }
        .magi-topbar-tag {
            font-family: var(--magi-font-mono);
            font-size: 0.70rem;
            letter-spacing: 0.08em;
            color: var(--magi-muted);
            text-transform: uppercase;
        }
        .magi-topbar-badges {
            display: flex;
            flex-wrap: wrap;
            gap: 0.35rem;
        }
        .magi-pill {
            font-family: var(--magi-font-mono);
            font-size: 0.67rem;
            letter-spacing: 0.06em;
            padding: 0.14rem 0.48rem;
            border-radius: 2px;
            text-transform: uppercase;
            border: 1px solid var(--magi-border-subtle);
            background: var(--magi-surface);
            color: var(--magi-text);
        }
        .magi-pill-amber {
            border-color: var(--magi-amber);
            color: var(--magi-amber-text);
        }
        .magi-pill-ok {
            border-color: var(--magi-ok);
            color: var(--magi-ok);
        }

        /* --- Triada hexagonal clásica MAGI (SVG) --- */
        .magi-triad-wrap {
            display: flex;
            flex-direction: column;
            align-items: center;
            margin: 0.35rem 0 0.65rem 0;
        }
        .magi-triad-wrap.is-compact {
            margin: 0.25rem 0 0.45rem 0;
        }
        .magi-triad-svg {
            width: 100%;
            max-width: 420px;
            height: auto;
            display: block;
            overflow: visible;
        }
        .magi-triad-wrap.is-compact .magi-triad-svg {
            max-width: 300px;
        }
        .magi-triad-frame {
            stroke: var(--magi-hex-frame);
            stroke-width: 1.4;
            fill: none;
        }
        .magi-triad-link {
            stroke: var(--magi-amber-soft);
            stroke-width: 1.3;
        }
        .magi-triad-core {
            fill: var(--magi-ok);
            stroke: var(--magi-panel);
            stroke-width: 1.2;
        }
        .magi-triad-core.is-wait {
            fill: var(--magi-amber);
            animation: magiPulse 1.1s infinite ease-in-out;
        }
        .magi-triad-core.is-err {
            fill: var(--magi-err);
        }
        .magi-hex-outer {
            stroke-width: 2.4;
            transition: fill 0.25s ease, stroke 0.25s ease;
        }
        .magi-hex-inner {
            fill: none;
            stroke-width: 1.05;
        }
        .magi-hex-sep {
            stroke-width: 1;
            opacity: 0.6;
        }
        .magi-hex-kicker {
            font-family: var(--magi-font-mono);
            font-size: 8.5px;
            letter-spacing: 0.14em;
            fill: var(--magi-muted);
            text-anchor: middle;
        }
        .magi-hex-name {
            font-family: var(--magi-font-mono);
            font-weight: 700;
            letter-spacing: 0.09em;
            text-anchor: middle;
            fill: var(--magi-text);
        }
        .magi-hex-status {
            font-family: var(--magi-font-mono);
            font-size: 10.5px;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-anchor: middle;
        }

        /* Estados de cada hexágono */
        .magi-hex-group.is-idle .magi-hex-outer {
            fill: var(--magi-hex-idle-fill);
            stroke: var(--magi-hex-idle-stroke);
        }
        .magi-hex-group.is-idle .magi-hex-inner,
        .magi-hex-group.is-idle .magi-hex-sep {
            stroke: var(--magi-hex-idle-inner);
        }
        .magi-hex-group.is-idle .magi-hex-status {
            fill: var(--magi-hex-idle-text);
        }

        .magi-hex-group.is-wait .magi-hex-outer {
            fill: var(--magi-hex-wait-fill);
            stroke: var(--magi-amber);
            animation: magiHexPulse 1.15s infinite ease-in-out;
        }
        .magi-hex-group.is-wait .magi-hex-inner,
        .magi-hex-group.is-wait .magi-hex-sep {
            stroke: var(--magi-amber-soft);
        }
        .magi-hex-group.is-wait .magi-hex-status {
            fill: var(--magi-amber);
        }

        .magi-hex-group.is-ok .magi-hex-outer {
            fill: var(--magi-hex-ok-fill);
            stroke: var(--magi-ok);
        }
        .magi-hex-group.is-ok .magi-hex-inner,
        .magi-hex-group.is-ok .magi-hex-sep {
            stroke: var(--magi-ok-soft);
        }
        .magi-hex-group.is-ok .magi-hex-status {
            fill: var(--magi-ok);
        }

        .magi-hex-group.is-err .magi-hex-outer {
            fill: var(--magi-hex-err-fill);
            stroke: var(--magi-err);
        }
        .magi-hex-group.is-err .magi-hex-inner,
        .magi-hex-group.is-err .magi-hex-sep {
            stroke: rgba(255, 51, 71, 0.42);
        }
        .magi-hex-group.is-err .magi-hex-status {
            fill: var(--magi-err);
        }

        .magi-triad-caption {
            font-family: var(--magi-font-mono);
            font-size: 0.68rem;
            letter-spacing: 0.14em;
            color: var(--magi-muted);
            text-transform: uppercase;
            margin-top: 0.18rem;
        }

        .magi-web-bar {
            width: 100%;
            max-width: 420px;
            margin-top: 0.42rem;
            padding: 0.34rem 0.62rem;
            font-family: var(--magi-font-mono);
            font-size: 0.74rem;
            letter-spacing: 0.05em;
            border-radius: 2px;
            border: 1px solid var(--magi-border-subtle);
            background: var(--magi-panel);
            color: var(--magi-muted);
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 0.45rem;
        }
        .magi-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            display: inline-block;
            flex-shrink: 0;
            background: var(--magi-muted);
        }
        .magi-web-bar.is-ok {
            border-color: var(--magi-ok);
            color: var(--magi-ok);
            background: var(--magi-ok-bg);
        }
        .magi-web-bar.is-ok .magi-dot {
            background: var(--magi-ok);
        }
        .magi-web-bar.is-warn {
            border-color: var(--magi-warn);
            color: var(--magi-warn);
        }
        .magi-web-bar.is-warn .magi-dot {
            background: var(--magi-warn);
        }
        .magi-web-bar.is-wait {
            border-color: var(--magi-amber);
            color: var(--magi-amber);
        }
        .magi-web-bar.is-wait .magi-dot {
            background: var(--magi-amber);
            animation: magiPulse 1.1s infinite ease-in-out;
        }
        .magi-web-bar.is-err {
            border-color: var(--magi-err);
            color: var(--magi-err);
            background: var(--magi-err-bg);
        }
        .magi-web-bar.is-err .magi-dot {
            background: var(--magi-err);
        }

        .magi-empty-state {
            text-align: center;
            padding: 1.5rem 1rem 1.4rem 1rem;
            margin: 0.7rem 0 1.2rem 0;
            border: 1px dashed var(--magi-amber-soft);
            background: var(--magi-panel);
            border-radius: 3px;
        }
        .magi-empty-title {
            font-family: var(--magi-font-mono);
            font-size: 1rem;
            letter-spacing: 0.14em;
            color: var(--magi-amber);
            text-transform: uppercase;
            margin-top: 0.55rem;
        }
        .magi-empty-sub {
            font-size: 0.87rem;
            color: var(--magi-muted);
            margin-top: 0.3rem;
        }

        @keyframes magiPulse {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.35; transform: scale(0.8); }
        }
        @keyframes magiHexPulse {
            0%, 100% { fill-opacity: 1; stroke-opacity: 1; }
            50% { fill-opacity: 0.45; stroke-opacity: 0.42; }
        }

        /* Ajustes móviles */
        @media (max-width: 768px) {
            .main .block-container {
                padding-top: 3.1rem;
                padding-left: 0.72rem;
                padding-right: 0.72rem;
                padding-bottom: 5.2rem;
            }
            .magi-login-title {
                font-size: 2.35rem;
                letter-spacing: 0.20em;
            }
            .magi-topbar {
                padding: 0.5rem 0.7rem;
            }
            .magi-topbar-name {
                font-size: 1.08rem;
            }
            .magi-triad-svg {
                max-width: 340px;
            }
            .magi-triad-wrap.is-compact .magi-triad-svg {
                max-width: 265px;
            }
            [data-testid="stChatMessage"] {
                padding: 0.75rem 0.72rem;
                gap: 0.55rem;
            }
        }
    """

    if es_claro:
        css_modo = """
        .stApp {
            background-image:
                radial-gradient(circle at 10% 0%, rgba(217, 98, 0, 0.06), transparent 38%),
                radial-gradient(circle at 92% 100%, rgba(0, 122, 96, 0.05), transparent 36%),
                linear-gradient(rgba(217, 98, 0, 0.036) 1px, transparent 1px),
                linear-gradient(90deg, rgba(217, 98, 0, 0.036) 1px, transparent 1px);
            background-size: 100% 100%, 100% 100%, 42px 42px, 42px 42px;
        }
        /* Textos y controles nativos en modo claro (sobrescribe base dark de config.toml) */
        .stApp p, .stApp li, .stApp label,
        [data-testid="stWidgetLabel"] p,
        [data-testid="stRadio"] label div,
        [data-testid="stToggle"] label div,
        [data-testid="stCheckbox"] label span,
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] label {
            color: var(--magi-text);
        }
        [data-testid="stCaptionContainer"] p,
        section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
            color: var(--magi-muted) !important;
        }
        header[data-testid="stHeader"] button,
        header[data-testid="stHeader"] svg,
        [data-testid="stExpandSidebarButton"] svg,
        [data-testid="collapsedControl"] svg {
            color: var(--magi-text) !important;
            fill: var(--magi-text) !important;
        }
        /* Botones secundarios claros con relieve suave */
        .stButton > button:not([kind="primary"]),
        .stDownloadButton > button {
            background-color: #ffffff !important;
            color: var(--magi-text) !important;
            border-color: rgba(217, 98, 0, 0.34) !important;
        }
        .stButton > button:not([kind="primary"]):hover,
        .stDownloadButton > button:hover {
            background-color: #fff4e8 !important;
            color: #9e4000 !important;
            border-color: var(--magi-amber) !important;
        }
        /* Inputs, áreas de texto y selectbox */
        [data-baseweb="input"],
        [data-baseweb="base-input"],
        [data-baseweb="select"] > div {
            background-color: #ffffff !important;
            color: var(--magi-text) !important;
            border-color: rgba(24, 32, 44, 0.24) !important;
        }
        input, textarea {
            color: var(--magi-text) !important;
            caret-color: var(--magi-amber) !important;
            background-color: #ffffff !important;
        }
        input::placeholder, textarea::placeholder {
            color: #708096 !important;
        }
        [data-baseweb="popover"],
        [data-baseweb="popover"] ul[role="listbox"],
        [data-baseweb="popover"] li[role="option"] {
            background-color: #ffffff !important;
            color: var(--magi-text) !important;
        }
        [data-baseweb="popover"] li[role="option"]:hover {
            background-color: #fff2e3 !important;
        }
        /* Chat input en modo claro */
        [data-testid="stChatInput"],
        [data-testid="stChatInput"] > div,
        [data-testid="stChatInput"] [data-baseweb="textarea"],
        [data-testid="stChatInput"] [data-baseweb="base-input"] {
            background-color: #ffffff !important;
            color: var(--magi-text) !important;
        }
        [data-testid="stChatInput"] [data-testid="stChatInputSubmitButton"] {
            background-color: transparent !important;
            color: var(--magi-amber) !important;
        }
        [data-testid="stChatInput"] [data-testid="stChatInputSubmitButton"] svg {
            fill: var(--magi-amber) !important;
        }
        /* Desplegables, alertas, spinner y toast */
        [data-testid="stExpander"] summary svg {
            color: var(--magi-amber-text) !important;
            fill: var(--magi-amber-text) !important;
        }
        [data-testid="stExpanderDetails"] {
            background-color: var(--magi-panel) !important;
        }
        [data-testid="stAlert"] {
            background-color: #fff7eb !important;
            border: 1px solid rgba(217, 98, 0, 0.30) !important;
        }
        [data-testid="stAlert"] p {
            color: var(--magi-text) !important;
        }
        [data-testid="stToast"] {
            background-color: #ffffff !important;
            color: var(--magi-text) !important;
            border: 1px solid var(--magi-amber-soft) !important;
        }
        [data-testid="stToast"] p {
            color: var(--magi-text) !important;
        }
        /* Tablas y gráficos de Admin (invierte el lienzo oscuro nativo para integrarlos) */
        [data-testid="stDataFrame"] {
            filter: invert(0.92) hue-rotate(180deg);
            border: 1px solid rgba(217, 98, 0, 0.28);
            border-radius: 3px;
            overflow: hidden;
        }
        [data-testid="stVegaLiteChart"],
        [data-testid="stArrowVegaLiteChart"] {
            filter: invert(0.90) hue-rotate(180deg);
            border-radius: 3px;
        }
        /* Formulario login con sombra más suave */
        [data-testid="stForm"] {
            box-shadow: 0 8px 22px rgba(24, 32, 44, 0.08);
        }
        """
    else:
        css_modo = """
        .stApp {
            background-image:
                radial-gradient(circle at 12% 0%, rgba(255, 122, 0, 0.06), transparent 40%),
                radial-gradient(circle at 90% 100%, rgba(0, 216, 167, 0.04), transparent 36%),
                linear-gradient(rgba(255, 122, 0, 0.018) 1px, transparent 1px),
                linear-gradient(90deg, rgba(255, 122, 0, 0.018) 1px, transparent 1px);
            background-size: 100% 100%, 100% 100%, 42px 42px, 42px 42px;
        }
        /* Líneas de escaneo muy tenues (solo modo oscuro, sin bloquear clics) */
        .stApp::before {
            content: "";
            position: fixed;
            inset: 0;
            pointer-events: none;
            z-index: 0;
            background: repeating-linear-gradient(
                to bottom,
                transparent 0px,
                transparent 3px,
                rgba(0, 0, 0, 0.14) 4px
            );
            opacity: 0.35;
        }
        .magi-login-title {
            text-shadow: 0 0 22px rgba(255, 122, 0, 0.26);
        }
        .magi-hex-group.is-ok .magi-hex-outer {
            filter: drop-shadow(0 0 5px rgba(0, 216, 167, 0.30));
        }
        .magi-hex-group.is-err .magi-hex-outer {
            filter: drop-shadow(0 0 5px rgba(255, 51, 71, 0.34));
        }
        """

    st.markdown(f"<style>{css_vars}{css_base}{css_modo}</style>", unsafe_allow_html=True)

def _clasificar_estado(texto, es_web=False):
    val = str(texto or "")
    if val.startswith("IDLE:"):
        return "is-idle", val.split("IDLE:", 1)[1].strip().upper()
    if "⏳" in val:
        etq = val.replace("⏳", "").strip().upper() or ("BUSCANDO" if es_web else "ESPERANDO")
        return "is-wait", etq
    if "✅" in val:
        tiempo = val.replace("✅", "").strip()
        return "is-ok", f"OK · {tiempo}" if tiempo else "OK"
    if "🌐" in val:
        return "is-ok", val.replace("🌐", "").strip().upper()
    if "❌" in val:
        tiempo = val.replace("❌", "").strip()
        return "is-err", f"ERR · {tiempo}" if tiempo else "ERROR"
    if "⏱️" in val:
        return "is-err", f"LÍMITE {val.replace('⏱️', '').strip()}"
    if "⚠️" in val:
        return "is-warn", val.replace("⚠️", "").strip().upper()
    if "⏭️" in val:
        return "is-skip", val.replace("⏭️", "").strip().upper()
    return "is-idle", val.upper()

def render_triada_svg(estados, compacta=False, mostrar_web=False, pie=None):
    # Disposición hexagonal clásica MAGI (BALTHASAR arriba, CASPER izq., MELCHIOR der.)
    hex_geo = (
        ("BALTHASAR", 230, 82, 12, "230,12 292,47 292,117 230,152 168,117 168,47", "230,20 285,51 285,113 230,144 175,113 175,51"),
        ("CASPER", 161, 200, 13, "161,130 223,165 223,235 161,270 99,235 99,165", "161,138 216,169 216,231 161,262 106,231 106,169"),
        ("MELCHIOR", 299, 200, 12.5, "299,130 361,165 361,235 299,270 237,235 237,165", "299,138 354,169 354,231 299,262 244,231 244,169"),
    )

    clases_nodos = []
    grupos = []
    for nombre, cx, cy, fsize, outer, inner in hex_geo:
        clase, etq = _clasificar_estado(estados.get(nombre, "IDLE:STANDBY"))
        clases_nodos.append(clase)
        etq_esc = html.escape(etq[:14])
        grupos.append(
            f'<g class="magi-hex-group {clase}">'
            f'<polygon class="magi-hex-outer" points="{outer}"/>'
            f'<polygon class="magi-hex-inner" points="{inner}"/>'
            f'<text class="magi-hex-kicker" x="{cx}" y="{cy - 17}">MAGI // NODO</text>'
            f'<text class="magi-hex-name" x="{cx}" y="{cy + 3}" font-size="{fsize}">{nombre}</text>'
            f'<line class="magi-hex-sep" x1="{cx - 32}" y1="{cy + 12}" x2="{cx + 32}" y2="{cy + 12}"/>'
            f'<text class="magi-hex-status" x="{cx}" y="{cy + 29}">{etq_esc}</text>'
            f'</g>'
        )

    if any(c == "is-wait" for c in clases_nodos):
        clase_core = "is-wait"
    elif any(c == "is-err" for c in clases_nodos):
        clase_core = "is-err"
    else:
        clase_core = "is-ok"

    decoracion = (
        '<path class="magi-triad-frame" d="M 80 165 L 62 165 L 62 235 L 80 235"/>'
        '<path class="magi-triad-frame" d="M 380 165 L 398 165 L 398 235 L 380 235"/>'
        '<line class="magi-triad-frame" x1="138" y1="82" x2="156" y2="82"/>'
        '<line class="magi-triad-frame" x1="304" y1="82" x2="322" y2="82"/>'
        '<line class="magi-triad-link" x1="230" y1="152" x2="230" y2="161"/>'
        '<line class="magi-triad-link" x1="223" y1="165" x2="230" y2="161"/>'
        '<line class="magi-triad-link" x1="237" y1="165" x2="230" y2="161"/>'
        f'<circle class="magi-triad-core {clase_core}" cx="230" cy="161" r="4.2"/>'
    )

    wrap_cls = "magi-triad-wrap is-compact" if compacta else "magi-triad-wrap"
    svg_html = (
        f'<div class="{wrap_cls}">'
        '<svg class="magi-triad-svg" viewBox="0 0 460 280" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Triada MAGI: BALTHASAR, CASPER y MELCHIOR">'
        f'{decoracion}{"".join(grupos)}'
        '</svg>'
    )
    if pie:
        svg_html += f'<div class="magi-triad-caption">{html.escape(pie)}</div>'
    if mostrar_web and "WEB" in estados:
        clase_w, etq_w = _clasificar_estado(estados["WEB"], es_web=True)
        svg_html += (
            f'<div class="magi-web-bar {clase_w}">'
            f'<span class="magi-dot"></span>'
            f'<span>WEB // {html.escape(etq_w)}</span>'
            f'</div>'
        )
    svg_html += '</div>'
    return svg_html

def render_panel_nodos(estados):
    return render_triada_svg(
        estados,
        compacta=False,
        mostrar_web=("WEB" in estados),
        pie="AUDITORÍA CENTRAL → NAOKO"
    )

def render_login_banner():
    estados_idle = {
        "BALTHASAR": "IDLE:STANDBY",
        "CASPER": "IDLE:STANDBY",
        "MELCHIOR": "IDLE:STANDBY"
    }
    st.markdown(
        '<div class="magi-login-hero">'
        '<div class="magi-login-code">NODO DE AUDITORÍA // ACCESO RESTRINGIDO</div>'
        '<div class="magi-login-title">MAGI</div>'
        '<div class="magi-login-sub">MELCHIOR &bull; BALTHASAR &bull; CASPER &rarr; NAOKO</div>'
        '</div>'
        + render_triada_svg(estados_idle, compacta=True),
        unsafe_allow_html=True
    )

def render_sidebar_brand(usuario, es_admin):
    rol_txt = "ADMIN" if es_admin else "OPERADOR"
    u_esc = html.escape(str(usuario).upper())
    mini_svg = (
        '<svg class="magi-mini-triad" viewBox="0 0 64 56" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        '<polygon class="magi-mini-hex" points="32,3 44,10 44,24 32,31 20,24 20,10"/>'
        '<polygon class="magi-mini-hex" points="18,26 30,33 30,47 18,54 6,47 6,33"/>'
        '<polygon class="magi-mini-hex" points="46,26 58,33 58,47 46,54 34,47 34,33"/>'
        '<circle class="magi-mini-core" cx="32" cy="32.5" r="2.1"/>'
        '</svg>'
    )
    st.markdown(
        '<div class="magi-sidebar-brand">'
        f'{mini_svg}'
        '<div class="magi-sidebar-info">'
        '<div class="magi-sidebar-title">MAGI</div>'
        f'<div class="magi-sidebar-sub">{rol_txt} // {u_esc}</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

def render_topbar(modo_profundidad, usar_web, tema):
    modo_esc = html.escape(str(modo_profundidad).upper())
    web_clase = "magi-pill-ok" if usar_web else ""
    web_txt = "WEB INDEP." if usar_web else "SIN WEB"
    tema_txt = "CLARO" if tema == "claro" else "OSCURO"
    st.markdown(
        '<div class="magi-topbar">'
        '<div class="magi-topbar-left">'
        '<span class="magi-topbar-name">MAGI</span>'
        '<span class="magi-topbar-tag">// CONSENSO NEUTRO &bull; NAOKO CIEGO</span>'
        '</div>'
        '<div class="magi-topbar-badges">'
        f'<span class="magi-pill magi-pill-amber">{modo_esc}</span>'
        f'<span class="magi-pill {web_clase}">{web_txt}</span>'
        f'<span class="magi-pill">{tema_txt}</span>'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

def render_empty_chat():
    estados_listos = {
        "BALTHASAR": "IDLE:LISTO",
        "CASPER": "IDLE:LISTO",
        "MELCHIOR": "IDLE:LISTO"
    }
    st.markdown(
        '<div class="magi-empty-state">'
        + render_triada_svg(estados_listos, compacta=False, pie="SISTEMA EN LÍNEA // NAOKO")
        + '<div class="magi-empty-title">TERMINAL LISTA</div>'
        '<div class="magi-empty-sub">Envía una consulta para deliberar en paralelo entre MELCHIOR, BALTHASAR y CASPER con auditoría ciega de NAOKO.</div>'
        '</div>',
        unsafe_allow_html=True
    )

aplicar_tema_magi(st.session_state.tema)

REPO_HISTORIAL = "casch13/magi-historial"
ARCHIVO_USO = "uso_sistema.json"
DIAS_SESION_DEFAULT = 7

# Límites de ejecución y salida (prioriza 3/3 sin bloqueos largos)
TIMEOUT_INTENTO = 15.0
TIMEOUT_INTENTO_CASPER = 12.0
LIMITE_GLOBAL_NODOS = 40.0
TIMEOUT_BUSQUEDA_WEB = 8.5
TIMEOUT_BUSQUEDA_WEB_FORZADA = 11.0
MAX_FUENTES_WEB = 8
MAX_FUENTES_WEB_FORZADA = 10
MAX_TOKENS_CONCISO = 1500
MAX_TOKENS_DETALLADO = 2600

# Región e idioma para búsqueda web independiente
REGION_DDG = "cl-es"
IDIOMA_NOTICIAS = "es-419"
PAIS_NOTICIAS = "CL"
UA_NAVEGADOR = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
UA_WIKIPEDIA = "MAGI-DeliberationApp/1.0 (https://github.com/casch13/magi-app)"

def ahora_local():
    return datetime.now(TZ_LOCAL) if TZ_LOCAL else datetime.now()

def hora_actual():
    return ahora_local().strftime("%d/%m %H:%M")

def fecha_iso_actual():
    return ahora_local().strftime("%Y-%m-%d")

# --- Autenticación, roles y sesión persistente (sin librerías externas) ---
def obtener_usuarios_secrets():
    if "USUARIOS" not in st.secrets:
        return {}
    return {str(k).strip().lower(): str(v) for k, v in st.secrets["USUARIOS"].items()}

def obtener_admins():
    if "ADMINS" in st.secrets:
        raw = st.secrets["ADMINS"]
        if isinstance(raw, str):
            return {x.strip().lower() for x in raw.split(",") if x.strip()}
        return {str(x).strip().lower() for x in raw if str(x).strip()}
    return {"admin"}

def obtener_dias_sesion():
    try:
        return max(1, int(st.secrets.get("SESSION_DAYS", DIAS_SESION_DEFAULT)))
    except Exception:
        return DIAS_SESION_DEFAULT

def _clave_sesion():
    if "SESSION_SECRET" in st.secrets and str(st.secrets["SESSION_SECRET"]).strip():
        return str(st.secrets["SESSION_SECRET"]).encode("utf-8")
    base = str(st.secrets.get("GITHUB_HISTORIAL_TOKEN", "")) + ":magi-session-v1"
    return hashlib.sha256(base.encode("utf-8")).digest()

def _huella_password(usuario, guardada):
    return hashlib.sha256(f"{usuario}:{guardada}".encode("utf-8")).hexdigest()[:12]

def crear_token_sesion(usuario, password_guardada):
    dias = obtener_dias_sesion()
    payload = {
        "u": usuario,
        "exp": int(time.time()) + (dias * 86400),
        "p": _huella_password(usuario, str(password_guardada))
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_clave_sesion(), payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"

def validar_token_sesion(token, usuarios_validos):
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig = token.rsplit(".", 1
