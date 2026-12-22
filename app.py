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
        /* Botones secundarios, historial y papelera en modo claro */
        .stButton > button:not([kind="primary"]),
        .stDownloadButton > button,
        section[data-testid="stSidebar"] .stButton > button:not([kind="primary"]),
        section[data-testid="stSidebar"] div[class*="st-key-sel_"] button:not([kind="primary"]),
        div[class*="st-key-del_"] button {
            background-color: #ffffff !important;
            color: var(--magi-text) !important;
            border: 1px solid rgba(217, 98, 0, 0.34) !important;
        }
        .stButton > button:not([kind="primary"]) p,
        .stButton > button:not([kind="primary"]) span,
        .stDownloadButton > button p,
        section[data-testid="stSidebar"] div[class*="st-key-sel_"] button:not([kind="primary"]) p,
        div[class*="st-key-del_"] button svg,
        div[class*="st-key-del_"] button span {
            color: var(--magi-text) !important;
            fill: var(--magi-text) !important;
        }
        .stButton > button:not([kind="primary"]):hover,
        .stDownloadButton > button:hover,
        section[data-testid="stSidebar"] div[class*="st-key-sel_"] button:not([kind="primary"]):hover {
            background-color: #fff4e8 !important;
            color: #9e4000 !important;
            border-color: var(--magi-amber) !important;
        }
        div[class*="st-key-del_"] button:hover {
            background-color: var(--magi-err-bg) !important;
            border-color: var(--magi-err) !important;
            color: var(--magi-err) !important;
        }
        div[class*="st-key-del_"] button:hover svg,
        div[class*="st-key-del_"] button:hover span {
            color: var(--magi-err) !important;
            fill: var(--magi-err) !important;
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
        /* Franja inferior fija completa (stBottom) y chat input en modo claro */
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div,
        [data-testid="stBottomBlockContainer"],
        .stChatFloatingInputContainer {
            background-color: var(--magi-bg) !important;
            background-image: none !important;
            border-top: 1px solid var(--magi-amber-soft) !important;
            box-shadow: 0 -4px 16px rgba(24, 32, 44, 0.06) !important;
        }
        [data-testid="stChatInput"],
        [data-testid="stChatInput"] > div,
        [data-testid="stChatInput"] [data-baseweb="textarea"],
        [data-testid="stChatInput"] [data-baseweb="base-input"] {
            background-color: #ffffff !important;
            color: var(--magi-text) !important;
        }
        [data-testid="stChatInput"] {
            border: 1px solid rgba(217, 98, 0, 0.42) !important;
        }
        [data-testid="stChatInput"] [data-testid="stChatInputSubmitButton"] {
            background-color: transparent !important;
            color: var(--magi-amber) !important;
        }
        [data-testid="stChatInput"] [data-testid="stChatInputSubmitButton"] svg {
            fill: var(--magi-amber) !important;
            color: var(--magi-amber) !important;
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
        payload_b64, sig = token.rsplit(".", 1)
        esperada = hmac.new(_clave_sesion(), payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, esperada):
            return None
        pad = "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64 + pad).decode("utf-8"))
        usuario_tok = str(payload.get("u", "")).lower()
        exp = int(payload.get("exp", 0))
        if time.time() > exp or usuario_tok not in usuarios_validos:
            return None
        huella_esperada = _huella_password(usuario_tok, str(usuarios_validos[usuario_tok]))
        if not hmac.compare_digest(str(payload.get("p", "")), huella_esperada):
            return None
        return usuario_tok
    except Exception:
        return None

def verificar_password(ingresada, guardada):
    """Acepta texto plano (compatibilidad actual) o hash con prefijo 'sha256:'."""
    guardada = str(guardada)
    if guardada.startswith("sha256:"):
        esperado = guardada.split("sha256:", 1)[1].strip()
        calculado = hashlib.sha256(ingresada.encode("utf-8")).hexdigest()
        return hmac.compare_digest(calculado.encode("utf-8"), esperado.encode("utf-8"))
    return hmac.compare_digest(ingresada.encode("utf-8"), guardada.encode("utf-8"))

def registrar_metrica(nombre, ok, tiempo):
    if "metricas_nodos" not in st.session_state:
        st.session_state.metricas_nodos = {}
    m = st.session_state.metricas_nodos.setdefault(
        nombre, {"ok": 0, "total": 0, "suma_tiempo": 0.0}
    )
    m["total"] += 1
    if ok:
        m["ok"] += 1
    m["suma_tiempo"] += float(tiempo)

def _ejecutar_con_timeout_real(fn, timeout_s):
    """Corta una llamada por reloj real aunque la librería reinicie el timeout de lectura."""
    ex = ThreadPoolExecutor(max_workers=1)
    fut = ex.submit(fn)
    try:
        return fut.result(timeout=timeout_s)
    except FuturesTimeout:
        raise TimeoutError(f"Tiempo límite real de {int(timeout_s)}s excedido")
    finally:
        ex.shutdown(wait=False, cancel_futures=True)

# --- Funciones de búsqueda web gratuita independiente (multi-fuente) ---
def _limpiar_texto_web(texto, max_len=260):
    if not texto:
        return ""
    limpio = re.sub(r"<[^>]+>", " ", str(texto))
    limpio = html.unescape(limpio)
    limpio = re.sub(r"\s+", " ", limpio).strip()
    if len(limpio) > max_len:
        limpio = limpio[:max_len].rsplit(" ", 1)[0].rstrip(".,;:") + "..."
    return limpio

def _normalizar_url(url):
    try:
        p = urlparse(url.strip())
        netloc = p.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        path = p.path.rstrip("/")
        if "curid=" in p.query:
            return f"{p.scheme.lower()}://{netloc}{path}?{p.query}"
        return f"{p.scheme.lower()}://{netloc}{path}"
    except Exception:
        return url.strip().lower()

def construir_consulta_busqueda(pregunta, historial=None):
    limpia = re.sub(r"\s+", " ", pregunta or "").strip()
    limpia = limpia.strip("¿?¡!\"' ")
    if not limpia:
        return ""

    bajo = limpia.lower()
    saludos = ("hola", "buenas", "gracias", "ok", "vale", "listo", "adios", "adiós", "chao")
    if bajo in saludos:
        return ""

    palabras = limpia.split()
    pistas_seguimiento = (
        "y el ", "y la ", "y los ", "y las ", "y eso", "y en ", "y si ",
        "profundiza", "explica mejor", "dame un ejemplo", "cual es mejor",
        "cuál es mejor", "comparalos", "compáralos", "resumelo", "resúmelo"
    )
    es_seguimiento = len(palabras) <= 4 or any(bajo.startswith(p) for p in pistas_seguimiento)
    if es_seguimiento and historial:
        previa = re.sub(r"\s+", " ", historial[-1].get("pregunta", "")).strip("¿?¡! ")
        if previa and previa.lower() not in bajo:
            limpia = f"{previa[:65]} {limpia}"

    if len(limpia) > 140:
        limpia = limpia[:140].rsplit(" ", 1)[0]
    return limpia.strip()

class _DDGHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self.current = None
        self.in_title = False
        self.title_tag = None
        self.title_depth = 0
        self.in_snippet = False
        self.snippet_tag = None
        self.snippet_depth = 0

    def _decodificar_href(self, href):
        if not href:
            return ""
        href = html.unescape(href.strip())
        if "ad_provider=" in href or "duckduckgo.com/y.js" in href:
            return ""
        if href.startswith("//"):
            href = "https:" + href
        if "uddg=" in href:
            qs = parse_qs(urlparse(href).query)
            if qs.get("uddg"):
                href = qs["uddg"][0]
        if href.startswith("http://") or href.startswith("https://"):
            return href
        return ""

    def flush(self):
        if self.current and self.current.get("url") and self.current.get("titulo"):
            self.current["titulo"] = _limpiar_texto_web(self.current["titulo"], 160)
            self.current["snippet"] = _limpiar_texto_web(self.current["snippet"], 260)
            self.results.append(self.current)
        self.current = None

    def handle_starttag(self, tag, attrs):
        attr_d = dict(attrs)
        clases = (attr_d.get("class") or "").split()

        if tag == "a" and "result__a" in clases:
            if self.current is not None:
                self.flush()
            url = self._decodificar_href(attr_d.get("href", ""))
            if not url:
                self.current = None
                return
            self.current = {
                "titulo": "",
                "url": url,
                "snippet": "",
                "origen": "DuckDuckGo",
                "fecha": ""
            }
            self.in_title = True
            self.title_tag = tag
            self.title_depth = 1
        elif self.in_title and tag == self.title_tag:
            self.title_depth += 1
        elif "result__snippet" in clases and self.current is not None:
            self.in_snippet = True
            self.snippet_tag = tag
            self.snippet_depth = 1
        elif self.in_snippet and tag == self.snippet_tag:
            self.snippet_depth += 1

    def handle_data(self, data):
        if self.in_title and self.current is not None:
            self.current["titulo"] += data
        elif self.in_snippet and self.current is not None:
            self.current["snippet"] += data

    def handle_endtag(self, tag):
        if self.in_title and tag == self.title_tag:
            self.title_depth -= 1
            if self.title_depth <= 0:
                self.in_title = False
        if self.in_snippet and tag == self.snippet_tag:
            self.snippet_depth -= 1
            if self.snippet_depth <= 0:
                self.in_snippet = False
                self.flush()

def _buscar_ddg_libreria(consulta, max_res):
    ddgs_cls = None
    try:
        from ddgs import DDGS as ddgs_cls
    except ImportError:
        try:
            from duckduckgo_search import DDGS as ddgs_cls
        except ImportError:
            return None

    resultados = []
    with ddgs_cls() as ddgs:
        try:
            crudos = ddgs.text(consulta, region=REGION_DDG, safesearch="moderate", max_results=max_res)
        except TypeError:
            crudos = ddgs.text(consulta, max_results=max_res)
        for item in (crudos or []):
            url = (item.get("href") or item.get("url") or "").strip()
            titulo = _limpiar_texto_web(item.get("title", ""), 160)
            snippet = _limpiar_texto_web(item.get("body") or item.get("snippet") or "", 260)
            if url.startswith(("http://", "https://")) and titulo:
                resultados.append({
                    "titulo": titulo,
                    "url": url,
                    "snippet": snippet,
                    "origen": "DuckDuckGo",
                    "fecha": ""
                })
    return resultados

def _buscar_duckduckgo(consulta, max_res=5):
    try:
        via_lib = _buscar_ddg_libreria(consulta, max_res)
        if via_lib:
            return via_lib, None
    except Exception:
        pass

    r = httpx.post(
        "https://html.duckduckgo.com/html/",
        data={"q": consulta, "kl": REGION_DDG},
        headers={
            "User-Agent": UA_NAVEGADOR,
            "Accept-Language": "es-CL,es;q=0.9,en;q=0.8",
            "Content-Type": "application/x-www-form-urlencoded"
        },
        timeout=6.0,
        follow_redirects=True
    )
    if r.status_code == 202 or "anomaly-modal" in r.text or "challenge-form" in r.text:
        return [], "DuckDuckGo solicitó verificación temporal"
    if r.status_code != 200:
        return [], f"DuckDuckGo HTTP {r.status_code}"

    parser = _DDGHTMLParser()
    parser.feed(r.text)
    parser.close()
    parser.flush()
    return parser.results[:max_res], None

def _buscar_wikipedia(consulta, idioma="es", max_res=2):
    url_api = f"https://{idioma}.wikipedia.org/w/api.php"
    r = httpx.get(
        url_api,
        params={
            "action": "query",
            "list": "search",
            "srsearch": consulta,
            "srlimit": max_res,
            "format": "json",
            "utf8": 1
        },
        headers={"User-Agent": UA_WIKIPEDIA},
        timeout=6.0
    )
    if r.status_code != 200:
        return [], f"Wikipedia {idioma.upper()} HTTP {r.status_code}"

    items = r.json().get("query", {}).get("search", [])
    resultados = []
    for it in items:
        titulo = _limpiar_texto_web(it.get("title", ""), 140)
        pageid = it.get("pageid")
        if not titulo or not pageid:
            continue
        ts = str(it.get("timestamp", ""))[:10]
        resultados.append({
            "titulo": titulo,
            "url": f"https://{idioma}.wikipedia.org/?curid={pageid}",
            "snippet": _limpiar_texto_web(it.get("snippet", ""), 260),
            "origen": f"Wikipedia {idioma.upper()}",
            "fecha": ts
        })
    return resultados, None

def _buscar_noticias_rss(consulta, max_res=3):
    r = httpx.get(
        "https://news.google.com/rss/search",
        params={
            "q": consulta,
            "hl": IDIOMA_NOTICIAS,
            "gl": PAIS_NOTICIAS,
            "ceid": f"{PAIS_NOTICIAS}:{IDIOMA_NOTICIAS}"
        },
        headers={"User-Agent": UA_NAVEGADOR},
        timeout=6.0,
        follow_redirects=True
    )
    if r.status_code != 200:
        return [], f"Noticias RSS HTTP {r.status_code}"

    try:
        root = ET.fromstring(r.text)
    except ET.ParseError:
        return [], "Noticias RSS devolvió XML inválido"

    resultados = []
    for item in root.findall(".//item")[:max_res]:
        titulo = _limpiar_texto_web(item.findtext("title") or "", 170)
        url = (item.findtext("link") or "").strip()
        if not titulo or not url.startswith(("http://", "https://")):
            continue

        source_el = item.find("source")
        medio = _limpiar_texto_web(source_el.text, 60) if (source_el is not None and source_el.text) else ""
        fecha_fmt = ""
        pub_raw = (item.findtext("pubDate") or "").strip()
        if pub_raw:
            try:
                fecha_fmt = parsedate_to_datetime(pub_raw).strftime("%d/%m/%Y")
            except Exception:
                fecha_fmt = pub_raw[:16]

        desc = _limpiar_texto_web(item.findtext("description") or "", 240)
        if not desc or desc.lower().startswith(titulo[:30].lower()):
            desc = f"Nota publicada por {medio}." if medio else ""

        origen = f"Noticias ({medio})" if medio else "Noticias"
        resultados.append({
            "titulo": titulo,
            "url": url,
            "snippet": desc,
            "origen": origen,
            "fecha": fecha_fmt
        })
    return resultados, None

def _seleccionar_fuentes_diversas(buckets, max_total):
    """Combina resultados por turnos entre motores para asegurar diversidad de fuentes."""
    finales = []
    urls_vistas = set()
    conteo_origen = {}

    def intentar_agregar(item):
        url_norm = _normalizar_url(item.get("url", ""))
        if not url_norm or url_norm in urls_vistas:
            return False
        dominio = urlparse(url_norm).netloc.lower()
        if dominio.startswith("www."):
            dominio = dominio[4:]
        clave_fuente = (
            f"news:{item.get('origen', '').lower()}"
            if "news.google.com" in dominio
            else dominio
        )
        limite_dom = 2 if not clave_fuente.startswith("news:") else 1
        if conteo_origen.get(clave_fuente, 0) >= limite_dom:
            return False
        urls_vistas.add(url_norm)
        conteo_origen[clave_fuente] = conteo_origen.get(clave_fuente, 0) + 1
        finales.append(item)
        return True

    max_len = max((len(v) for v in buckets.values()), default=0)
    orden = ["DuckDuckGo", "Wikipedia ES", "Noticias", "Wikipedia EN"]
    for i in range(max_len):
        for motor in orden:
            lista = buckets.get(motor, [])
            if i < len(lista):
                intentar_agregar(lista[i])
                if len(finales) >= max_total:
                    return finales
    return finales

def buscar_web_independiente(pregunta, historial=None, forzar_web=False):
    inicio = time.time()
    consulta = construir_consulta_busqueda(pregunta, historial)
    if not consulta:
        return {
            "fuentes": [],
            "consulta": "",
            "motores_ok": [],
            "motores_error": [],
            "tiempo": 0.0,
            "omitida": True
        }

    t_limite = TIMEOUT_BUSQUEDA_WEB_FORZADA if forzar_web else TIMEOUT_BUSQUEDA_WEB
    max_total = MAX_FUENTES_WEB_FORZADA if forzar_web else MAX_FUENTES_WEB

    buckets = {}
    motores_ok = []
    motores_error = []

    sub_ex = ThreadPoolExecutor(max_workers=4)
    try:
        tareas = {
            sub_ex.submit(_buscar_duckduckgo, consulta, 5 if forzar_web else 4): "DuckDuckGo",
            sub_ex.submit(_buscar_wikipedia, consulta, "es", 2): "Wikipedia ES",
            sub_ex.submit(_buscar_noticias_rss, consulta, 3 if forzar_web else 2): "Noticias",
        }
        if forzar_web:
            tareas[sub_ex.submit(_buscar_wikipedia, consulta, "en", 2)] = "Wikipedia EN"

        try:
            for fut in as_completed(tareas, timeout=t_limite):
                motor = tareas[fut]
                try:
                    lista, err = fut.result()
                    if lista:
                        buckets[motor] = lista
                        motores_ok.append(motor)
                    elif err:
                        motores_error.append(err)
                except Exception as e:
                    motores_error.append(f"{motor}: {str(e)[:80]}")
        except FuturesTimeout:
            motores_error.append("Algún motor excedió el tiempo de espera")
    finally:
        sub_ex.shutdown(wait=False, cancel_futures=True)

    fuentes = _seleccionar_fuentes_diversas(buckets, max_total)

    if not forzar_web and len(fuentes) < 3 and (time.time() - inicio) < (t_limite - 1.5):
        try:
            lista_en, err_en = _buscar_wikipedia(consulta, "en", 2)
            if lista_en:
                buckets["Wikipedia EN"] = lista_en
                motores_ok.append("Wikipedia EN")
                fuentes = _seleccionar_fuentes_diversas(buckets, max_total)
            elif err_en:
                motores_error.append(err_en)
        except Exception:
            pass

    return {
        "fuentes": fuentes,
        "consulta": consulta,
        "motores_ok": motores_ok,
        "motores_error": motores_error,
        "tiempo": round(time.time() - inicio, 1),
        "omitida": False
    }

# --- Funciones de sincronización con GitHub (Historial y telemetría) ---
def _headers_github():
    return {
        "Authorization": f"Bearer {st.secrets['GITHUB_HISTORIAL_TOKEN']}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

def _leer_json_github(nombre_archivo):
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/{nombre_archivo}"
    headers = {**_headers_github(), "Cache-Control": "no-cache"}
    try:
        r = httpx.get(url, headers=headers, params={"_ts": int(time.time() * 1000)}, timeout=10.0)
        if r.status_code == 404:
            return {}, None, None
        if r.status_code != 200:
            return {}, None, f"Error al leer {nombre_archivo} (HTTP {r.status_code})"
        data = r.json()
        sha = data.get("sha")
        contenido_b64 = data.get("content", "")
        if contenido_b64:
            texto = base64.b64decode(contenido_b64).decode("utf-8")
        elif data.get("download_url"):
            r_dl = httpx.get(data["download_url"], headers=headers, timeout=15.0)
            texto = r_dl.text if r_dl.status_code == 200 else "{}"
        else:
            texto = "{}"
        datos = json.loads(texto)
        if isinstance(datos, dict):
            return datos, sha, None
        return {}, sha, None
    except Exception as e:
        return {}, None, f"Error de conexión al leer {nombre_archivo}: {e}"

def cargar_historial_github(usuario):
    datos, _, err = _leer_json_github(f"historial_{usuario}.json")
    return (datos if isinstance(datos, dict) else {}), err

def listar_usuarios_con_historial_github():
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents"
    headers = {**_headers_github(), "Cache-Control": "no-cache"}
    try:
        r = httpx.get(url, headers=headers, params={"_ts": int(time.time() * 1000)}, timeout=10.0)
        if r.status_code != 200:
            return [], f"Error al listar archivos del repositorio (HTTP {r.status_code})"
        items = r.json()
        if not isinstance(items, list):
            return [], "Respuesta inesperada de GitHub al listar historiales."
        usuarios = []
        for it in items:
            nombre = it.get("name", "")
            if it.get("type") == "file" and nombre.startswith("historial_") and nombre.endswith(".json"):
                u = nombre[len("historial_"):-len(".json")]
                if u:
                    usuarios.append(u)
        return sorted(set(usuarios)), None
    except Exception as e:
        return [], f"Error de conexión al listar historiales: {e}"

def fusionar_chats(remoto, local, id_eliminado=None, id_editado=None):
    fusion = {}
    if isinstance(remoto, dict):
        for cid, datos in remoto.items():
            if cid != id_eliminado:
                fusion[cid] = datos
    if isinstance(local, dict):
        for cid, datos in local.items():
            if cid == id_eliminado:
                continue
            if cid not in fusion or cid == id_editado:
                fusion[cid] = datos
            else:
                msgs_rem = fusion[cid].get("mensajes", [])
                msgs_loc = datos.get("mensajes", [])
                ts_rem = fusion[cid].get("actualizado_ts", 0)
                ts_loc = datos.get("actualizado_ts", 0)
                if ts_loc > ts_rem or (ts_loc == ts_rem and len(msgs_loc) >= len(msgs_rem)):
                    fusion[cid] = datos
    return fusion

def guardar_historial_github(usuario, chats, id_eliminado=None, id_editado=None):
    nombre_archivo = f"historial_{usuario}.json"
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/{nombre_archivo}"
    headers = {**_headers_github(), "Cache-Control": "no-cache"}
    for intento in range(3):
        try:
            remoto, sha, err_get = _leer_json_github(nombre_archivo)
            if err_get and sha is None and "HTTP" in err_get:
                return chats, err_get

            chats_merged = fusionar_chats(
                remoto, chats, id_eliminado=id_eliminado, id_editado=id_editado
            )
            contenido_str = json.dumps(chats_merged, ensure_ascii=False, indent=2)
            contenido_b64 = base64.b64encode(contenido_str.encode("utf-8")).decode("utf-8")

            payload = {
                "message": f"Sync historial {usuario} ({hora_actual()})",
                "content": contenido_b64
            }
            if sha:
                payload["sha"] = sha

            r_put = httpx.put(url, headers=headers, json=payload, timeout=15.0)
            if r_put.status_code in (200, 201):
                return chats_merged, None
            if r_put.status_code == 409:
                time.sleep(0.5)
                continue
            return chats, f"No se pudo guardar en GitHub (HTTP {r_put.status_code})"
        except Exception as e:
            if intento == 2:
                return chats, f"Error al sincronizar historial: {e}"
            time.sleep(0.5)
    return chats, "Conflicto persistente al guardar historial (HTTP 409)"

def _registro_uso_vacio():
    return {
        "total_logins": 0,
        "ultimo_login": "",
        "ultimo_login_ts": 0,
        "ultima_actividad": "",
        "ultima_actividad_ts": 0,
        "consultas": 0,
        "consenso_3_3": 0,
        "consultas_web": 0,
        "fuentes_web_total": 0,
        "modo_conciso": 0,
        "modo_detallado": 0,
        "reauditorias": 0,
        "reintentos": 0,
        "chats_eliminados": 0,
        "nodos": {},
        "modelos": {},
        "por_dia": {}
    }

def _aplicar_evento_uso(uso_global, usuario, evento):
    if not isinstance(uso_global, dict):
        uso_global = {}
    mapa_u = uso_global.setdefault("usuarios", {})
    rec = mapa_u.setdefault(usuario, _registro_uso_vacio())
    for k, v in _registro_uso_vacio().items():
        rec.setdefault(k, v if not isinstance(v, dict) else {})

    ahora_ts = time.time()
    ahora_txt = hora_actual()
    dia_iso = fecha_iso_actual()
    tipo = evento.get("tipo")

    if tipo == "login":
        rec["total_logins"] += 1
        rec["ultimo_login"] = ahora_txt
        rec["ultimo_login_ts"] = ahora_ts
        if ahora_ts >= rec.get("ultima_actividad_ts", 0):
            rec["ultima_actividad"] = ahora_txt
            rec["ultima_actividad_ts"] = ahora_ts
    elif tipo == "consulta":
        rec["consultas"] += 1
        rec["ultima_actividad"] = ahora_txt
        rec["ultima_actividad_ts"] = ahora_ts
        if evento.get("consenso_3_3"):
            rec["consenso_3_3"] += 1
        if evento.get("web_activa"):
            rec["consultas_web"] += 1
            rec["fuentes_web_total"] += int(evento.get("fuentes_web", 0))
        if evento.get("modo") == "Detallado":
            rec["modo_detallado"] += 1
        else:
            rec["modo_conciso"] += 1
        rec["por_dia"][dia_iso] = int(rec["por_dia"].get(dia_iso, 0)) + 1
        for nom, info_n in (evento.get("nodos") or {}).items():
            nd = rec["nodos"].setdefault(nom, {"ok": 0, "total": 0, "suma_tiempo": 0.0})
            nd["total"] += 1
            if info_n.get("ok"):
                nd["ok"] += 1
            nd["suma_tiempo"] = round(float(nd["suma_tiempo"]) + float(info_n.get("tiempo", 0.0)), 2)
            mod_name = str(info_n.get("modelo") or "desconocido")
            md = rec["modelos"].setdefault(mod_name, {"ok": 0, "error": 0})
            if info_n.get("ok"):
                md["ok"] += 1
            else:
                md["error"] += 1
    elif tipo == "reauditoria":
        rec["reauditorias"] += 1
        rec["ultima_actividad"] = ahora_txt
        rec["ultima_actividad_ts"] = ahora_ts
        if evento.get("fuentes_web", 0):
            rec["fuentes_web_total"] += int(evento.get("fuentes_web", 0))
    elif tipo == "reintento":
        rec["reintentos"] += 1
        rec["ultima_actividad"] = ahora_txt
        rec["ultima_actividad_ts"] = ahora_ts
    elif tipo == "chat_eliminado":
        rec["chats_eliminados"] += 1
        rec["ultima_actividad"] = ahora_txt
        rec["ultima_actividad_ts"] = ahora_ts

    return uso_global

def registrar_evento_uso(usuario, evento):
    """Registra métricas de uso globales en uso_sistema.json con reintento ante HTTP 409."""
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/{ARCHIVO_USO}"
    headers = {**_headers_github(), "Cache-Control": "no-cache"}
    for intento in range(3):
        try:
            actual, sha, err_get = _leer_json_github(ARCHIVO_USO)
            if err_get and sha is None and "HTTP" in err_get:
                return err_get
            actualizado = _aplicar_evento_uso(actual, usuario, evento)
            contenido_str = json.dumps(actualizado, ensure_ascii=False, indent=2)
            contenido_b64 = base64.b64encode(contenido_str.encode("utf-8")).decode("utf-8")
            payload = {
                "message": f"Uso {usuario}: {evento.get('tipo', 'evento')} ({hora_actual()})",
                "content": contenido_b64
            }
            if sha:
                payload["sha"] = sha
            r_put = httpx.put(url, headers=headers, json=payload, timeout=12.0)
            if r_put.status_code in (200, 201):
                return None
            if r_put.status_code == 409:
                time.sleep(0.4)
                continue
            return f"No se pudo actualizar {ARCHIVO_USO} (HTTP {r_put.status_code})"
        except Exception as e:
            if intento == 2:
                return f"Error al registrar uso: {e}"
            time.sleep(0.4)
    return "Conflicto persistente al registrar uso"

def inicializar_chats_usuario(usuario):
    chats, err = cargar_historial_github(usuario)
    if err:
        st.toast(err, icon="⚠️")
    if not chats:
        primer_id = str(uuid.uuid4())
        chats = {
            primer_id: {
                "titulo": "Nueva conversación",
                "fecha": hora_actual(),
                "actualizado_ts": time.time(),
                "mensajes": []
            }
        }
    st.session_state.chats = chats
    st.session_state.chat_actual = list(chats.keys())[-1]

# --- Panel de administración (datos de uso de todos los usuarios) ---
def _fecha_a_dia_clave(turno, chat_datos):
    if turno.get("fecha_iso"):
        return str(turno["fecha_iso"])
    ts = chat_datos.get("actualizado_ts")
    if ts:
        try:
            dt = datetime.fromtimestamp(float(ts), TZ_LOCAL) if TZ_LOCAL else datetime.fromtimestamp(float(ts))
            return dt.strftime("%Y-%m-%d")
        except Exception:
            pass
    fecha_txt = str(turno.get("fecha") or chat_datos.get("fecha") or "")
    if re.match(r"^\d{2}/\d{2}", fecha_txt):
        return f"??-{fecha_txt[3:5]}-{fecha_txt[0:2]}"
    return "Sin fecha"

def _cargar_datos_admin(usuarios_validos):
    uso_global, _, err_uso = _leer_json_github(ARCHIVO_USO)
    usuarios_repo, err_list = listar_usuarios_con_historial_github()
    errores = [e for e in (err_uso, err_list) if e]

    uso_usuarios = (uso_global or {}).get("usuarios") or {}
    todos_usuarios = sorted(
        set(usuarios_validos.keys()) | set(usuarios_repo) | set(uso_usuarios.keys())
    )

    historiales = {}
    for u in usuarios_repo:
        hist_u, err_u = cargar_historial_github(u)
        if err_u:
            errores.append(f"{u}: {err_u}")
        historiales[u] = hist_u if isinstance(hist_u, dict) else {}

    return {
        "todos_usuarios": todos_usuarios,
        "historiales": historiales,
        "uso_usuarios": uso_usuarios,
        "errores": errores,
        "cargado_en": hora_actual()
    }

def _calcular_estadisticas_admin(datos_admin, usuarios_validos, admins):
    filas = []
    por_dia_global = {}
    modelos_global = {}
    nodos_global = {
        "MELCHIOR": {"ok": 0, "total": 0, "suma_tiempo": 0.0},
        "BALTHASAR": {"ok": 0, "total": 0, "suma_tiempo": 0.0},
        "CASPER": {"ok": 0, "total": 0, "suma_tiempo": 0.0}
    }

    for u in datos_admin["todos_usuarios"]:
        chats_u = datos_admin["historiales"].get(u) or {}
        tel = datos_admin["uso_usuarios"].get(u) or {}

        hist_chats = len(chats_u)
        hist_consultas = 0
        hist_3_3 = 0
        hist_web = 0
        hist_fuentes = 0
        hist_nodos = {
            "MELCHIOR": {"ok": 0, "total": 0, "suma_tiempo": 0.0},
            "BALTHASAR": {"ok": 0, "total": 0, "suma_tiempo": 0.0},
            "CASPER": {"ok": 0, "total": 0, "suma_tiempo": 0.0}
        }
        hist_modelos = {}
        hist_dias = {}
        ultima_fecha_hist = ""
        ultimo_ts_hist = 0.0

        for cid, cdatos in chats_u.items():
            if not isinstance(cdatos, dict):
                continue
            ts_c = float(cdatos.get("actualizado_ts") or 0.0)
            f_c = str(cdatos.get("fecha") or "")
            if ts_c >= ultimo_ts_hist and (ts_c > 0 or f_c):
                ultimo_ts_hist = ts_c
                ultima_fecha_hist = f_c
            for t in (cdatos.get("mensajes") or []):
                if not isinstance(t, dict):
                    continue
                hist_consultas += 1
                if t.get("fecha") and ts_c >= ultimo_ts_hist:
                    ultima_fecha_hist = str(t["fecha"])
                if t.get("web_activa") is True or (t.get("fuentes") or []):
                    hist_web += 1
                    hist_fuentes += len(t.get("fuentes") or [])

                dia_k = _fecha_a_dia_clave(t, cdatos)
                hist_dias[dia_k] = hist_dias.get(dia_k, 0) + 1

                todos_ok = True
                for nom_lower, nom_may in (("melchior", "MELCHIOR"), ("balthasar", "BALTHASAR"), ("casper", "CASPER")):
                    info_n = t.get(nom_lower)
                    if not isinstance(info_n, dict):
                        todos_ok = False
                        continue
                    ok_n = bool(info_n.get("ok"))
                    if not ok_n:
                        todos_ok = False
                    tiempo_n = float(info_n.get("tiempo") or 0.0)
                    hist_nodos[nom_may]["total"] += 1
                    if ok_n:
                        hist_nodos[nom_may]["ok"] += 1
                    hist_nodos[nom_may]["suma_tiempo"] += tiempo_n

                    mod_n = str(info_n.get("modelo") or "desconocido")
                    hm = hist_modelos.setdefault(mod_n, {"ok": 0, "error": 0})
                    if ok_n:
                        hm["ok"] += 1
                    else:
                        hm["error"] += 1
                if todos_ok:
                    hist_3_3 += 1

        tel_consultas = int(tel.get("consultas") or 0)
        usar_tel_consultas = tel_consultas >= hist_consultas and tel_consultas > 0

        consultas_tot = tel_consultas if usar_tel_consultas else hist_consultas
        consenso_3_3_tot = int(tel.get("consenso_3_3") or 0) if usar_tel_consultas else hist_3_3
        web_tot = int(tel.get("consultas_web") or 0) if usar_tel_consultas else hist_web
        fuentes_tot = max(int(tel.get("fuentes_web_total") or 0), hist_fuentes) if usar_tel_consultas else hist_fuentes

        tel_nodos = tel.get("nodos") or {}
        nodos_u = {}
        for nom in ("MELCHIOR", "BALTHASAR", "CASPER"):
            tn = tel_nodos.get(nom) or {}
            hn = hist_nodos[nom]
            base_n = tn if int(tn.get("total") or 0) >= hn["total"] else hn
            nodos_u[nom] = {
                "ok": int(base_n.get("ok") or 0),
                "total": int(base_n.get("total") or 0),
                "suma_tiempo": float(base_n.get("suma_tiempo") or 0.0)
            }
            nodos_global[nom]["ok"] += nodos_u[nom]["ok"]
            nodos_global[nom]["total"] += nodos_u[nom]["total"]
            nodos_global[nom]["suma_tiempo"] += nodos_u[nom]["suma_tiempo"]

        tel_modelos = tel.get("modelos") or {}
        total_tel_m = sum(int(v.get("ok", 0)) + int(v.get("error", 0)) for v in tel_modelos.values())
        total_hist_m = sum(v["ok"] + v["error"] for v in hist_modelos.values())
        modelos_u = tel_modelos if total_tel_m >= total_hist_m else hist_modelos
        for mod_k, mod_v in modelos_u.items():
            mg = modelos_global.setdefault(mod_k, {"ok": 0, "error": 0})
            mg["ok"] += int(mod_v.get("ok") or 0)
            mg["error"] += int(mod_v.get("error") or 0)

        tel_dias = tel.get("por_dia") or {}
        dias_u = tel_dias if sum(int(v) for v in tel_dias.values()) >= sum(hist_dias.values()) else hist_dias
        for dk, dv in dias_u.items():
            por_dia_global[dk] = por_dia_global.get(dk, 0) + int(dv)

        ts_tel = float(tel.get("ultima_actividad_ts") or 0.0)
        if ts_tel >= ultimo_ts_hist and tel.get("ultima_actividad"):
            ultima_act = str(tel["ultima_actividad"])
        else:
            ultima_act = ultima_fecha_hist or str(tel.get("ultimo_login") or "—")

        suma_t_u = sum(nodos_u[n]["suma_tiempo"] for n in ("MELCHIOR", "BALTHASAR", "CASPER"))
        tot_n_u = sum(nodos_u[n]["total"] for n in ("MELCHIOR", "BALTHASAR", "CASPER"))

        filas.append({
            "Usuario": u,
            "Estado": "Activo" if u in usuarios_validos else "Sin clave activa",
            "Rol": "Admin" if u in admins else "Usuario",
            "Chats": hist_chats,
            "Consultas": consultas_tot,
            "Guardadas": hist_consultas,
            "Logins": int(tel.get("total_logins") or 0),
            "3/3 %": round((consenso_3_3_tot / consultas_tot) * 100) if consultas_tot else 0,
            "Web %": round((web_tot / consultas_tot) * 100) if consultas_tot else 0,
            "Fuentes": fuentes_tot,
            "MELCHIOR OK%": round((nodos_u["MELCHIOR"]["ok"] / nodos_u["MELCHIOR"]["total"]) * 100) if nodos_u["MELCHIOR"]["total"] else 0,
            "BALTHASAR OK%": round((nodos_u["BALTHASAR"]["ok"] / nodos_u["BALTHASAR"]["total"]) * 100) if nodos_u["BALTHASAR"]["total"] else 0,
            "CASPER OK%": round((nodos_u["CASPER"]["ok"] / nodos_u["CASPER"]["total"]) * 100) if nodos_u["CASPER"]["total"] else 0,
            "Latencia prom. (s)": round(suma_t_u / tot_n_u, 1) if tot_n_u else 0.0,
            "Re-auditorías": int(tel.get("reauditorias") or 0),
            "Reintentos": int(tel.get("reintentos") or 0),
            "Borrados": int(tel.get("chats_eliminados") or 0),
            "Última actividad": ultima_act,
            "_consenso_3_3": consenso_3_3_tot,
            "_web_tot": web_tot
        })

    return {
        "filas": filas,
        "por_dia_global": por_dia_global,
        "modelos_global": modelos_global,
        "nodos_global": nodos_global
    }

def _filas_a_csv(filas):
    if not filas:
        return ""
    cols = [k for k in filas[0].keys() if not k.startswith("_")]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=cols)
    writer.writeheader()
    for f in filas:
        writer.writerow({c: f.get(c, "") for c in cols})
    return buf.getvalue()

def mostrar_panel_admin(usuarios_validos, admins):
    st.markdown(
        '<div class="magi-topbar">'
        '<div class="magi-topbar-left">'
        '<span class="magi-topbar-name">MAGI // ADMIN</span>'
        '<span class="magi-topbar-tag">TELEMETRÍA Y AUDITORÍA DE USUARIOS</span>'
        '</div>'
        '<div class="magi-topbar-badges">'
        '<span class="magi-pill magi-pill-amber">ACCESO ELEVADO</span>'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

    col_info, col_ref = st.columns([4, 1], vertical_alignment="center")
    with col_ref:
        if st.button("Actualizar datos", use_container_width=True, type="primary"):
            st.session_state.pop("admin_cache", None)
            st.rerun()

    if "admin_cache" not in st.session_state:
        with st.spinner("Consultando datos de uso en GitHub..."):
            st.session_state.admin_cache = _cargar_datos_admin(usuarios_validos)

    datos_admin = st.session_state.admin_cache
    with col_info:
        st.caption(
            f"Fuente: `{REPO_HISTORIAL}` (`historial_*.json` + `{ARCHIVO_USO}`) • "
            f"Actualizado: **{datos_admin['cargado_en']}**"
        )

    for err in datos_admin["errores"]:
        st.warning(err)

    resumen = _calcular_estadisticas_admin(datos_admin, usuarios_validos, admins)
    filas = resumen["filas"]

    tot_usuarios = len(filas)
    tot_chats = sum(f["Chats"] for f in filas)
    tot_consultas = sum(f["Consultas"] for f in filas)
    tot_3_3 = sum(f["_consenso_3_3"] for f in filas)
    tot_web = sum(f["_web_tot"] for f in filas)
    pct_3_3 = round((tot_3_3 / tot_consultas) * 100) if tot_consultas else 0
    pct_web = round((tot_web / tot_consultas) * 100) if tot_consultas else 0

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Usuarios", tot_usuarios)
    k2.metric("Chats guardados", tot_chats)
    k3.metric("Consultas", tot_consultas)
    k4.metric("Consenso 3/3", f"{pct_3_3}%")
    k5.metric("Con búsqueda web", f"{pct_web}%")

    st.caption(
        "Para consultas anteriores a la telemetría, las métricas se calculan desde cada historial guardado; "
        f"logins, reintentos, re-auditorías y borrados se acumulan en `{ARCHIVO_USO}`."
    )

    tab_res, tab_graf, tab_aud = st.tabs([
        "📊 Resumen por usuario",
        "📈 Actividad y modelos",
        "🧾 Auditoría por usuario"
    ])

    with tab_res:
        filas_visibles = [{k: v for k, v in f.items() if not k.startswith("_")} for f in filas]
        if filas_visibles:
            st.dataframe(filas_visibles, use_container_width=True, hide_index=True)
            c_csv, c_json = st.columns(2)
            with c_csv:
                st.download_button(
                    "Descargar tabla (.csv)",
                    data=_filas_a_csv(filas),
                    file_name=f"MAGI_uso_usuarios_{fecha_iso_actual()}.csv",
                    mime="text/csv",
                    use_container_width=True
                )
            with c_json:
                export_json = {
                    "generado_en": hora_actual(),
                    "resumen_usuarios": filas_visibles,
                    "uso_sistema": datos_admin["uso_usuarios"]
                }
                st.download_button(
                    "Descargar reporte (.json)",
                    data=json.dumps(export_json, ensure_ascii=False, indent=2),
                    file_name=f"MAGI_uso_reporte_{fecha_iso_actual()}.json",
                    mime="application/json",
                    use_container_width=True
                )
        else:
            st.info("Todavía no hay datos de uso registrados.")

    with tab_graf:
        col_g1, col_g2 = st.columns(2)
        with col_g1:
            st.subheader("Consultas por usuario")
            mapa_cu = {f["Usuario"]: f["Consultas"] for f in filas if f["Consultas"] > 0}
            if mapa_cu:
                st.bar_chart(mapa_cu)
            else:
                st.caption("Sin consultas registradas aún.")

        with col_g2:
            st.subheader("Latencia promedio por nodo (s)")
            mapa_lat = {}
            for nom in ("MELCHIOR", "BALTHASAR", "CASPER"):
                ng = resumen["nodos_global"][nom]
                if ng["total"] > 0:
                    mapa_lat[nom] = round(ng["suma_tiempo"] / ng["total"], 2)
            if mapa_lat:
                st.bar_chart(mapa_lat)
            else:
                st.caption("Sin mediciones de tiempo aún.")

        st.subheader("Consultas por día")
        dias_ord = dict(sorted(resumen["por_dia_global"].items()))
        if dias_ord:
            st.bar_chart(dias_ord)
        else:
            st.caption("Sin datos diarios aún.")

        st.subheader("Desempeño por modelo")
        filas_mod = []
        for mod_k, mv in resumen["modelos_global"].items():
            total_m = mv["ok"] + mv["error"]
            filas_mod.append({
                "Modelo": mod_k,
                "OK": mv["ok"],
                "Errores": mv["error"],
                "Total": total_m,
                "% OK": round((mv["ok"] / total_m) * 100) if total_m else 0
            })
        if filas_mod:
            filas_mod.sort(key=lambda x: x["Total"], reverse=True)
            st.dataframe(filas_mod, use_container_width=True, hide_index=True)
        else:
            st.caption("Sin métricas por modelo aún.")

    with tab_aud:
        if not datos_admin["todos_usuarios"]:
            st.info("No hay usuarios disponibles para auditar.")
            return
        u_sel = st.selectbox("Selecciona un usuario:", datos_admin["todos_usuarios"])
        fila_u = next((f for f in filas if f["Usuario"] == u_sel), None)
        tel_u = datos_admin["uso_usuarios"].get(u_sel) or {}
        if fila_u:
            a1, a2, a3, a4 = st.columns(4)
            a1.metric("Logins registrados", fila_u["Logins"])
            a2.metric("Último login", tel_u.get("ultimo_login") or "—")
            a3.metric("Re-auditorías", fila_u["Re-auditorías"])
            a4.metric("Chats eliminados", fila_u["Borrados"])

        mostrar_contenido = st.checkbox(
            "Mostrar texto de preguntas y veredictos (datos sensibles de conversación)",
            value=False
        )
        chats_sel = datos_admin["historiales"].get(u_sel) or {}
        if not chats_sel:
            st.info(f"El usuario **{u_sel}** no tiene chats guardados actualmente.")
            return

        for cid, cdatos in list(chats_sel.items())[::-1]:
            if not isinstance(cdatos, dict):
                continue
            msgs = cdatos.get("mensajes") or []
            titulo_c = cdatos.get("titulo", "Sin título")
            fecha_c = cdatos.get("fecha", "")
            with st.expander(f"💬 {titulo_c} — {fecha_c} ({len(msgs)} turnos)"):
                filas_t = []
                for idx_t, t in enumerate(msgs, 1):
                    if not isinstance(t, dict):
                        continue
                    def _etq_n(clave):
                        n = t.get(clave) or {}
                        return f"{'✅' if n.get('ok') else '❌'} {n.get('tiempo', '—')}s"
                    filas_t.append({
                        "#": idx_t,
                        "Fecha": t.get("fecha", ""),
                        "Modo": t.get("modo", "—"),
                        "MELCHIOR": _etq_n("melchior"),
                        "BALTHASAR": _etq_n("balthasar"),
                        "CASPER": _etq_n("casper"),
                        "Fuentes web": len(t.get("fuentes") or [])
                    })
                if filas_t:
                    st.dataframe(filas_t, use_container_width=True, hide_index=True)

                if mostrar_contenido:
                    for idx_t, t in enumerate(msgs, 1):
                        if not isinstance(t, dict):
                            continue
                        st.markdown(f"**Turno {idx_t} — Pregunta:** {t.get('pregunta', '')}")
                        st.markdown(t.get("veredicto", ""))
                        if idx_t < len(msgs):
                            st.divider()

# 1. Control de acceso con Usuario y Contraseña + sesión persistente
usuarios_validos = obtener_usuarios_secrets()
admins = obtener_admins()

if "usuario_actual" not in st.session_state:
    st.session_state.usuario_actual = None

if not st.session_state.usuario_actual:
    token_url = _obtener_param("sesion")
    if token_url:
        usuario_restaurado = validar_token_sesion(token_url, usuarios_validos)
        if usuario_restaurado:
            st.session_state.usuario_actual = usuario_restaurado
            st.session_state.es_admin = (usuario_restaurado in admins)
            if _obtener_param("vista") == "admin" and st.session_state.es_admin:
                st.session_state.vista_actual = "admin"
            else:
                st.session_state.vista_actual = "chat"
            with st.spinner("Restaurando sesión..."):
                inicializar_chats_usuario(usuario_restaurado)
        else:
            _borrar_param("sesion")
            _borrar_param("vista")
            st.warning("Tu sesión expiró o dejó de ser válida. Inicia sesión nuevamente.")

if not st.session_state.usuario_actual:
    _, col_centro, _ = st.columns([1, 1.5, 1])
    with col_centro:
        _, col_btn_tema = st.columns([2, 1.25])
        with col_btn_tema:
            lbl_tema_login = "Modo claro" if st.session_state.tema == "oscuro" else "Modo oscuro"
            ico_tema_login = ":material/light_mode:" if st.session_state.tema == "oscuro" else ":material/dark_mode:"
            if st.button(lbl_tema_login, icon=ico_tema_login, key="btn_tema_login", use_container_width=True):
                cambiar_tema()

        render_login_banner()
        with st.form("form_login"):
            usuario_in = st.text_input("USUARIO", placeholder="ej: camilo").strip().lower()
            password_in = st.text_input("CONTRASEÑA", type="password", placeholder="••••••••")
            entrar = st.form_submit_button("ACCEDER A MAGI", type="primary", use_container_width=True)
            if entrar:
                if usuario_in in usuarios_validos and verificar_password(password_in, usuarios_validos[usuario_in]):
                    st.session_state.usuario_actual = usuario_in
                    st.session_state.es_admin = (usuario_in in admins)
                    st.session_state.vista_actual = "chat"
                    token_nuevo = crear_token_sesion(usuario_in, usuarios_validos[usuario_in])
                    _guardar_param("sesion", token_nuevo)
                    _borrar_param("vista")
                    with st.spinner("Cargando historial sincronizado..."):
                        inicializar_chats_usuario(usuario_in)
                        registrar_evento_uso(usuario_in, {"tipo": "login"})
                    st.rerun()
                else:
                    st.error("Credenciales inválidas.")
    st.stop()

usuario = st.session_state.usuario_actual
es_admin = bool(usuario in admins)
st.session_state.es_admin = es_admin

if "vista_actual" not in st.session_state:
    st.session_state.vista_actual = "chat"
if st.session_state.vista_actual == "admin" and not es_admin:
    st.session_state.vista_actual = "chat"
    _borrar_param("vista")

if "chats" not in st.session_state or not st.session_state.chats:
    inicializar_chats_usuario(usuario)

if "chat_actual" not in st.session_state or st.session_state.chat_actual not in st.session_state.chats:
    st.session_state.chat_actual = list(st.session_state.chats.keys())[-1]

if "reintentar_texto" not in st.session_state:
    st.session_state.reintentar_texto = None

if "casper_offset" not in st.session_state:
    st.session_state.casper_offset = 0

def crear_nuevo_chat():
    nuevo_id = str(uuid.uuid4())
    st.session_state.chats[nuevo_id] = {
        "titulo": "Nueva conversación",
        "fecha": hora_actual(),
        "actualizado_ts": time.time(),
        "mensajes": []
    }
    st.session_state.chat_actual = nuevo_id

def exportar_chat_md(chat):
    lineas = [f"# MAGI - {chat['titulo']} ({chat.get('fecha', '')})\n"]
    for i, m in enumerate(chat["mensajes"], 1):
        fecha_m = f" [{m.get('fecha', '')}]" if m.get("fecha") else ""
        lineas.append(f"## Consulta {i}{fecha_m}\n**Usuario:** {m['pregunta']}\n")
        lineas.append(f"### Veredicto de NAOKO\n{m['veredicto']}\n")
        fuentes = m.get("fuentes") or []
        if fuentes:
            lineas.append("### Fuentes consultadas")
            for idx_f, f in enumerate(fuentes, 1):
                origen = f" ({f['origen']})" if f.get("origen") else ""
                lineas.append(f"- [F{idx_f}] [{f['titulo']}]({f['url']}){origen}")
            lineas.append("")
        lineas.append("---\n")
    return "\n".join(lineas)

# 2. Barra lateral: Marca, usuario, navegación admin, tema, controles e historial
with st.sidebar:
    render_sidebar_brand(usuario, es_admin)

    if es_admin:
        col_v1, col_v2 = st.columns(2)
        with col_v1:
            if st.button(
                "Chat",
                icon=":material/chat:",
                use_container_width=True,
                type="primary" if st.session_state.vista_actual == "chat" else "secondary"
            ):
                st.session_state.vista_actual = "chat"
                _borrar_param("vista")
                st.rerun()
        with col_v2:
            if st.button(
                "Admin",
                icon=":material/shield_person:",
                use_container_width=True,
                type="primary" if st.session_state.vista_actual == "admin" else "secondary"
            ):
                st.session_state.vista_actual = "admin"
                st.session_state.pop("admin_cache", None)
                _guardar_param("vista", "admin")
                st.rerun()

    col_sync, col_out = st.columns(2)
    with col_sync:
        if st.button("Sync", icon=":material/sync:", use_container_width=True, help="Recargar historial desde la nube"):
            inicializar_chats_usuario(usuario)
            st.session_state.pop("admin_cache", None)
            st.toast("Datos sincronizados", icon="✅")
            st.rerun()
    with col_out:
        if st.button("Salir", icon=":material/logout:", use_container_width=True):
            _borrar_param("sesion")
            _borrar_param("vista")
            for clave in (
                "usuario_actual", "es_admin", "vista_actual", "chats",
                "chat_actual", "reintentar_texto", "metricas_nodos",
                "casper_offset", "admin_cache"
            ):
                st.session_state.pop(clave, None)
            st.rerun()

    if st.button("Nueva consulta", icon=":material/add:", use_container_width=True, type="primary"):
        crear_nuevo_chat()
        st.session_state.vista_actual = "chat"
        _borrar_param("vista")
        st.rerun()

    st.divider()
    modo_profundidad = st.radio(
        "Modo de respuesta:",
        ["Conciso", "Detallado"],
        index=0,
        horizontal=True,
        help="Conciso: ideal para lectura rápida y celular. Detallado: análisis profundo."
    )
    usar_web = st.toggle(
        "Búsqueda web independiente",
        value=True,
        help=(
            "Consulta DuckDuckGo, Wikipedia y Noticias en paralelo con los 3 nodos, "
            "sin depender de la cuota de Google Search de Gemini."
        )
    )

    lbl_tema = "Cambiar a modo claro" if st.session_state.tema == "oscuro" else "Cambiar a modo oscuro"
    ico_tema = ":material/light_mode:" if st.session_state.tema == "oscuro" else ":material/dark_mode:"
    if st.button(lbl_tema, icon=ico_tema, key="btn_tema_sidebar", use_container_width=True):
        cambiar_tema()

    chat_para_exportar = st.session_state.chats[st.session_state.chat_actual]
    if chat_para_exportar["mensajes"]:
        st.download_button(
            label="Exportar chat (.md)",
            icon=":material/download:",
            data=exportar_chat_md(chat_para_exportar),
            file_name=f"MAGI_{chat_para_exportar['titulo'][:20].replace(' ', '_')}.md",
            mime="text/markdown",
            use_container_width=True
        )

    if st.session_state.get("metricas_nodos"):
        with st.expander("Salud de nodos (sesión)"):
            for nom in ("MELCHIOR", "BALTHASAR", "CASPER"):
                m = st.session_state.metricas_nodos.get(nom)
                if m and m["total"] > 0:
                    pct = round((m["ok"] / m["total"]) * 100)
                    prom = round(m["suma_tiempo"] / m["total"], 1)
                    st.caption(f"**{nom}**: {pct}% OK ({m['ok']}/{m['total']}) • ~{prom}s")

    st.divider()
    st.caption("HISTORIAL SINCRONIZADO")

    for cid, datos in list(st.session_state.chats.items())[::-1]:
        col_chat, col_del = st.columns([7, 2], gap="small", vertical_alignment="center")
        es_actual = (cid == st.session_state.chat_actual and st.session_state.vista_actual == "chat")
        fecha_tag = datos.get("fecha", "")
        with col_chat:
            if st.button(
                datos["titulo"],
                key=f"sel_{cid}",
                use_container_width=True,
                type="secondary" if not es_actual else "primary",
                help=f"Creado: {fecha_tag}" if fecha_tag else None
            ):
                st.session_state.chat_actual = cid
                st.session_state.vista_actual = "chat"
                _borrar_param("vista")
                st.rerun()
        with col_del:
            if len(st.session_state.chats) > 1:
                if st.button(
                    ":material/delete:",
                    key=f"del_{cid}",
                    help="Eliminar chat",
                    use_container_width=True
                ):
                    del st.session_state.chats[cid]
                    chats_sync, err_save = guardar_historial_github(
                        usuario, st.session_state.chats, id_eliminado=cid
                    )
                    registrar_evento_uso(usuario, {"tipo": "chat_eliminado"})
                    st.session_state.pop("admin_cache", None)
                    if not chats_sync:
                        nuevo_id = str(uuid.uuid4())
                        chats_sync = {
                            nuevo_id: {
                                "titulo": "Nueva conversación",
                                "fecha": hora_actual(),
                                "actualizado_ts": time.time(),
                                "mensajes": []
                            }
                        }
                    st.session_state.chats = chats_sync
                    if st.session_state.chat_actual not in st.session_state.chats:
                        st.session_state.chat_actual = list(st.session_state.chats.keys())[-1]
                    if err_save:
                        st.toast(err_save, icon="⚠️")
                    st.rerun()

# Si el usuario admin está viendo el Panel Admin, renderizarlo aquí y detener el chat
if st.session_state.vista_actual == "admin" and es_admin:
    mostrar_panel_admin(usuarios_validos, admins)
    st.stop()

# 3. Instrucción neutra y formato estrictamente unificado para los 3 nodos
REGLA_FORMATO = (
    " REGLAS ESTRICTAS DE FORMATO: "
    "1) PROHIBIDO saludar, presentarte o decir 'Hola, soy...'. "
    "2) PROHIBIDO usar títulos grandes (# o ##). Usa solo negritas para subtítulos. "
    "3) Usa exactamente esta estructura: "
    "**Respuesta directa:** (2 a 3 líneas máximo) | "
    "**Puntos clave:** (viñetas cortas y concretas) | "
    "**Matiz crítico:** (1 o 2 líneas con el dato o advertencia más importante)."
)

INSTRUCCION_NODO = (
    "Responde en español de manera neutral, objetiva, precisa y bien fundamentada, "
    "sin adoptar ningún personaje ni sesgo de estilo." + REGLA_FORMATO
)

def armar_mensajes(historial, pregunta_actual, modo):
    extra_modo = " Sé muy breve y ve directo al grano." if modo == "Conciso" else " Desarrolla con buen nivel de detalle técnico."
    mensajes = [{"role": "system", "content": INSTRUCCION_NODO + extra_modo}]
    for m in historial[-4:]:
        mensajes.append({"role": "user", "content": m["pregunta"]})
        mensajes.append({"role": "assistant", "content": m["veredicto"]})
    mensajes.append({"role": "user", "content": pregunta_actual})
    return mensajes

def _extraer_error_corto(e):
    texto = str(e).replace("\n", " ")
    texto = re.sub(r"\b(MELCHIOR|BALTHASAR|CASPER)\b", "nodo", texto, flags=re.IGNORECASE)
    return texto[:140]

def _es_error_cuota_o_auth(e):
    bajo = str(e).lower()
    return any(
        k in bajo
        for k in ("exceeded your current quota", "billing", "insufficient quota", "plan and billing", "api_key", "401", "403")
    )

def _resumir_error_gemini(e):
    bajo = str(e).lower()
    if any(k in bajo for k in ("exceeded your current quota", "billing", "insufficient quota", "plan and billing")):
        return "Cuota de la API de Gemini agotada (revisa Usage/Billing en AI Studio)."
    if "429" in bajo or "resource_exhausted" in bajo:
        return "Límite temporal de peticiones en Gemini (429). Intenta nuevamente en unos segundos."
    if any(k in bajo for k in ("api_key", "401", "403")):
        return "Clave de API de Gemini inválida o sin permisos."
    return _extraer_error_corto(e)

def _max_tokens_por_modo(modo):
    return MAX_TOKENS_CONCISO if modo == "Conciso" else MAX_TOKENS_DETALLADO

def obtener_modelos_balthasar(groq_key):
    if "modelos_balthasar" not in st.session_state:
        try:
            client = OpenAI(
                api_key=groq_key,
                base_url="https://api.groq.com/openai/v1",
                timeout=8.0,
                max_retries=0
            )
            modelos = client.models.list().data
            ignorar = ("whisper", "tts", "guard", "playai", "orpheus", "safeguard", "compound", "gpt-oss")
            candidatos = [m.id for m in modelos if not any(x in m.id.lower() for x in ignorar)]
            st.session_state.modelos_balthasar = candidatos[:3] if candidatos else ["llama-3.3-70b-versatile"]
        except Exception:
            st.session_state.modelos_balthasar = ["llama-3.3-70b-versatile"]
    return st.session_state.modelos_balthasar

def obtener_modelos_casper(openrouter_key):
    if "modelos_casper" not in st.session_state:
        gratuitos = []
        try:
            r = httpx.get(
                "https://openrouter.ai/api/v1/models",
                headers={"Authorization": f"Bearer {openrouter_key}"},
                timeout=6.0
            )
            if r.status_code == 200:
                datos = r.json().get("data", [])
                excluir = (
                    "embed", "whisper", "tts", "guard", "image", "vision",
                    "-vl", "r1", "think", "reason", "audio", "moderation", "safeguard"
                )
                for m in datos:
                    mid = m.get("id", "")
                    pricing = m.get("pricing") or {}
                    es_gratis = (
                        mid.endswith(":free")
                        and str(pricing.get("prompt")) == "0"
                        and str(pricing.get("completion")) == "0"
                    )
                    if es_gratis and (m.get("context_length") or 0) >= 8192:
                        if not any(x in mid.lower() for x in excluir):
                            gratuitos.append(mid)
        except Exception:
            pass
        random.shuffle(gratuitos)
        st.session_state.modelos_casper = gratuitos[:6] + ["openrouter/free"]
    return st.session_state.modelos_casper

# 4. Funciones de los 3 nodos (corte real por reloj + fallback inteligente, sin st.secrets)
def consultar_melchior(groq_key, historial, pregunta, modo):
    inicio = time.time()
    modelos_intento = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    max_tok = _max_tokens_por_modo(modo)
    ultimo_error = ""
    modelo_final = modelos_intento[0]
    detalle_intentos = []

    for intento, modelo in enumerate(modelos_intento):
        modelo_final = modelo
        try:
            def _llamada(k=groq_key, mod=modelo):
                client = OpenAI(
                    api_key=k,
                    base_url="https://api.groq.com/openai/v1",
                    timeout=TIMEOUT_INTENTO,
                    max_retries=0
                )
                return client.chat.completions.create(
                    model=mod,
                    messages=armar_mensajes(historial, pregunta, modo),
                    max_tokens=max_tok
                )

            res = _ejecutar_con_timeout_real(_llamada, TIMEOUT_INTENTO)
            texto = (res.choices[0].message.content or "").strip()
            if not texto:
                raise ValueError("Respuesta vacía del modelo")
            detalle_intentos.append(f"{modelo}: OK")
            return {
                "texto": texto,
                "ok": True,
                "tiempo": round(time.time() - inicio, 1),
                "modelo": modelo,
                "error_resumen": "",
                "detalle_intentos": detalle_intentos
            }
        except Exception as e:
            ultimo_error = _extraer_error_corto(e)
            detalle_intentos.append(f"{modelo}: {ultimo_error}")
            if intento == 0:
                time.sleep(0.3)
    return {
        "texto": f"[ERROR EN MELCHIOR tras {len(modelos_intento)} intentos: {ultimo_error}]",
        "ok": False,
        "tiempo": round(time.time() - inicio, 1),
        "modelo": modelo_final,
        "error_resumen": ultimo_error,
        "detalle_intentos": detalle_intentos
    }

def consultar_balthasar(groq_key, openrouter_key, historial, pregunta, modelos_groq, modo):
    inicio = time.time()
    max_tok = _max_tokens_por_modo(modo)
    ultimo_error = ""
    modelo_final = modelos_groq[0]
    detalle_intentos = []

    for intento in range(2):
        usar_respaldo_or = (
            intento == 1
            and any(k in ultimo_error.lower() for k in ("429", "rate", "503", "502", "500", "timeout", "tiempo", "connection"))
        )
        if usar_respaldo_or:
            api_key = openrouter_key
            base_url = "https://openrouter.ai/api/v1"
            modelo = "openrouter/free"
        else:
            api_key = groq_key
            base_url = "https://api.groq.com/openai/v1"
            idx_m = intento if intento < len(modelos_groq) else 0
            modelo = modelos_groq[idx_m]

        modelo_final = modelo
        try:
            def _llamada(k=api_key, u=base_url, mod=modelo):
                client = OpenAI(
                    api_key=k,
                    base_url=u,
                    timeout=TIMEOUT_INTENTO,
                    max_retries=0
                )
                return client.chat.completions.create(
                    model=mod,
                    messages=armar_mensajes(historial, pregunta, modo),
                    max_tokens=max_tok
                )

            res = _ejecutar_con_timeout_real(_llamada, TIMEOUT_INTENTO)
            texto = (res.choices[0].message.content or "").strip()
            if not texto:
                raise ValueError("Respuesta vacía del modelo")
            etq_modelo = f"{modelo} (respaldo OpenRouter)" if usar_respaldo_or else modelo
            detalle_intentos.append(f"{etq_modelo}: OK")
            return {
                "texto": texto,
                "ok": True,
                "tiempo": round(time.time() - inicio, 1),
                "modelo": etq_modelo,
                "error_resumen": "",
                "detalle_intentos": detalle_intentos
            }
        except Exception as e:
            ultimo_error = _extraer_error_corto(e)
            detalle_intentos.append(f"{modelo}: {ultimo_error}")
            if intento == 0:
                time.sleep(0.3)
    return {
        "texto": f"[ERROR EN BALTHASAR tras 2 intentos: {ultimo_error}]",
        "ok": False,
        "tiempo": round(time.time() - inicio, 1),
        "modelo": modelo_final,
        "error_resumen": ultimo_error,
        "detalle_intentos": detalle_intentos
    }

def consultar_casper(groq_key, openrouter_key, historial, pregunta, modelos_or, modelo_respaldo_groq, modo, offset=0):
    inicio = time.time()
    max_tok = _max_tokens_por_modo(modo)
    ultimo_error = ""
    detalle_intentos = []

    concretos = [m for m in modelos_or if m != "openrouter/free"]
    if concretos:
        off = offset % len(concretos)
        concretos = concretos[off:] + concretos[:off]

    intentos = []
    if concretos:
        intentos.append((openrouter_key, "https://openrouter.ai/api/v1", concretos[0], "", TIMEOUT_INTENTO_CASPER))
        intentos.append((openrouter_key, "https://openrouter.ai/api/v1", "openrouter/free", "", TIMEOUT_INTENTO_CASPER))
    else:
        intentos.append((openrouter_key, "https://openrouter.ai/api/v1", "openrouter/free", "", TIMEOUT_INTENTO_CASPER))

    if modelo_respaldo_groq:
        intentos.append((groq_key, "https://api.groq.com/openai/v1", modelo_respaldo_groq, " (respaldo Groq)", 10.0))
    elif len(concretos) > 1:
        intentos.append((openrouter_key, "https://openrouter.ai/api/v1", concretos[1], "", 10.0))

    modelo_final = intentos[0][2]

    for idx, (api_key, base_url, modelo, sufijo, t_lim) in enumerate(intentos):
        modelo_final = f"{modelo}{sufijo}"
        try:
            def _llamada(k=api_key, u=base_url, mod=modelo, tl=t_lim):
                client = OpenAI(
                    api_key=k,
                    base_url=u,
                    timeout=tl,
                    max_retries=0
                )
                return client.chat.completions.create(
                    model=mod,
                    messages=armar_mensajes(historial, pregunta, modo),
                    max_tokens=max_tok
                )

            res = _ejecutar_con_timeout_real(_llamada, t_lim)
            texto = (res.choices[0].message.content or "").strip()
            if not texto:
                raise ValueError("Respuesta vacía del modelo")
            detalle_intentos.append(f"{modelo_final}: OK")
            return {
                "texto": texto,
                "ok": True,
                "tiempo": round(time.time() - inicio, 1),
                "modelo": modelo_final,
                "error_resumen": "",
                "detalle_intentos": detalle_intentos
            }
        except Exception as e:
            ultimo_error = _extraer_error_corto(e)
            detalle_intentos.append(f"{modelo_final}: {ultimo_error}")
            if idx < len(intentos) - 1:
                time.sleep(0.3)

    resumen_todos = " | ".join(detalle_intentos)
    return {
        "texto": f"[ERROR EN CASPER tras {len(intentos)} intentos]\n\n{resumen_todos}",
        "ok": False,
        "tiempo": round(time.time() - inicio, 1),
        "modelo": modelo_final,
        "error_resumen": ultimo_error,
        "detalle_intentos": detalle_intentos
    }

# 5. Función del Juez (NAOKO / Gemini) a ciegas, criterio estrictamente neutro y evidencia web independiente
def _texto_para_juez(r, etiqueta):
    if r.get("ok"):
        return re.sub(
            r"\b(MELCHIOR|BALTHASAR|CASPER)\b",
            f"RESPUESTA {etiqueta}",
            r["texto"],
            flags=re.IGNORECASE
        )
    motivo = r.get("error_resumen") or "Sin respuesta o tiempo agotado"
    return f"[FALLO TÉCNICO EN RESPUESTA {etiqueta}: {motivo}]"

def _restaurar_nombres(texto, mapa_ciego):
    def reemplazar(match):
        letra = match.group(1).upper()
        dos_puntos = match.group(2) or ""
        nombre = mapa_ciego.get(letra)
        return f"**{nombre}{dos_puntos}**" if nombre else match.group(0)

    resultado = re.sub(
        r"(?:\*\*|\[)?\bRESPUESTA\s+([ABC])\b(\s*:)?(?:\*\*|\])?",
        reemplazar,
        texto,
        flags=re.IGNORECASE
    )
    resultado = re.sub(
        r"\b[Ll]a\s+(?=\*\*(?:MELCHIOR|BALTHASAR|CASPER)\b)",
        "",
        resultado
    )
    return resultado

def _formatear_evidencia_web(fuentes):
    if not fuentes:
        return ""
    lineas = []
    for i, f in enumerate(fuentes, 1):
        meta = [f.get("origen", "Web")]
        if f.get("fecha"):
            meta.append(f["fecha"])
        bloque = f"[F{i}] ({', '.join(meta)}) {f['titulo']}\nURL: {f['url']}"
        if f.get("snippet"):
            bloque += f"\nExtracto: {f['snippet']}"
        lineas.append(bloque)
    return "\n\n".join(lineas)

def arbitrar_naoko(pregunta, r_m, r_b, r_c, modo, historial=None, datos_web=None):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

    pares = [("MELCHIOR", r_m), ("BALTHASAR", r_b), ("CASPER", r_c)]
    random.shuffle(pares)
    etiquetas = ["A", "B", "C"]
    mapa_ciego = {etq: nombre for etq, (nombre, _) in zip(etiquetas, pares)}
    bloques = "\n\n".join(
        f"--- RESPUESTA {etq} ---\n{_texto_para_juez(r, etq)}"
        for etq, (_, r) in zip(etiquetas, pares)
    )

    contexto_hist = ""
    if historial:
        lineas = []
        for h in historial[-4:]:
            ver_corto = h.get("veredicto", "").split("### 🔍")[0].strip()[:600]
            lineas.append(f"Usuario: {h['pregunta']}\nVeredicto previo: {ver_corto}")
        contexto_hist = "CONTEXTO PREVIO DE LA CONVERSACIÓN:\n" + "\n\n".join(lineas) + "\n\n"

    fuentes_web = (datos_web or {}).get("fuentes") or []
    consulta_web = (datos_web or {}).get("consulta", "")
    motores_ok = (datos_web or {}).get("motores_ok") or []
    motores_error = (datos_web or {}).get("motores_error") or []
    web_omitida = (datos_web is None) or bool((datos_web or {}).get("omitida"))

    evidencia_txt = _formatear_evidencia_web(fuentes_web)
    bloque_web = (
        f"\n\n--- EVIDENCIA WEB INDEPENDIENTE (consulta: {consulta_web}) ---\n{evidencia_txt}"
        if evidencia_txt
        else ""
    )

    instruccion_ext = (
        "Mantén el veredicto breve, escaneable y directo."
        if modo == "Conciso"
        else "Entrega un veredicto completo, bien fundamentado y detallado."
    )

    if evidencia_txt:
        regla_web = (
            "EVIDENCIA EXTERNA INDEPENDIENTE: Se incluyen fuentes recopiladas de varios motores externos "
            "numeradas [F1], [F2], etc. Contrasta las tres respuestas contra ellas antes de decidir. "
            "Evalúa la calidad y coincidencia entre varias fuentes (no tomes un único fragmento promocional o descontextualizado como verdad). "
            "Cuando respaldes o corrijas un dato factual con ellas, cita la etiqueta correspondiente ([F1], [F2], etc.). "
            "No inventes URLs ni fuentes que no figuren en la lista."
        )
    else:
        regla_web = (
            "No se recibieron fuentes web externas en esta corrida. Limítate a evaluar con rigor las tres respuestas "
            "y hechos establecidos, sin inventar citas ni enlaces. Si todas comparten un error evidente, corrígelo "
            "indicando 'Corrección verificada por NAOKO'."
        )

    system_prompt = f"""Eres NAOKO, un núcleo árbitro imparcial e integrador.
Evalúas tres respuestas anónimas (RESPUESTA A, RESPUESTA B y RESPUESTA C) sin conocer su origen.
Rúbrica de objetividad:
1) Prioriza exactitud factual, lógica interna y vigencia por sobre extensión, tono seguro, tablas o estilo.
2) No asumas que la mayoría tiene la razón si existe evidencia verificable en contrario.
3) Evalúa con rigor estrictamente factual y analítico. Redacta el veredicto en un tono sobrio, directo, neutral e impersonal, sin otorgar ventaja por estilo ni extensión.
4) {regla_web}
5) No inventes datos sin respaldo de las respuestas o de la evidencia externa. Si las tres coinciden en un error contradicho por varias fuentes fiables, corrígelo indicando 'Corrección verificada por NAOKO'.
6) Al citar cada propuesta usa exactamente RESPUESTA A, RESPUESTA B o RESPUESTA C, sin el artículo "la" (ej. "ausencia de RESPUESTA A").
7) {instruccion_ext}

Entrega tu veredicto usando exactamente estas 3 secciones:
### 🎯 Respuesta Única Veraz
(Respuesta definitiva, clara y precisa).

### 🔍 Auditoría y Contradicciones
(Coincidencias reales, contradicciones, errores detectados o fallos técnicos de RESPUESTA A, RESPUESTA B y RESPUESTA C, contrastados con [F1], [F2]... si aplica).

### 📊 Nivel de Consenso
(Indica Unanimidad 3/3, Mayoría 2/3 o Conflicto, aclarando si alguna unidad tuvo fallo técnico)."""

    prompt_usuario = f"{contexto_hist}CONSULTA ACTUAL:\n{pregunta}\n\n{bloques}{bloque_web}"

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=0.0
    )

    ultimo_error = None
    for intento in range(2):
        try:
            res = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt_usuario,
                config=config
            )
            if not res.text:
                raise ValueError("NAOKO devolvió una respuesta vacía")
            return {
                "texto": _restaurar_nombres(res.text, mapa_ciego),
                "fuentes": fuentes_web,
                "consultas_web": [consulta_web] if consulta_web else [],
                "motores_web_ok": motores_ok,
                "motores_web_error": motores_error,
                "mapa_ciego": mapa_ciego,
                "web_activa": not web_omitida,
                "web_desactivada": datos_web is None,
                "error_web": " | ".join(motores_error) if motores_error else ""
            }
        except Exception as e:
            ultimo_error = e
            if _es_error_cuota_o_auth(e):
                break
            if intento == 0:
                time.sleep(1.5)
    raise RuntimeError(_resumir_error_gemini(ultimo_error))

# Registro en pestañas limpias + triada compacta + fuentes verificadas
def mostrar_registro_deliberacion(turno):
    fuentes = turno.get("fuentes") or []
    consultas = turno.get("consultas_web") or []
    motores_ok = turno.get("motores_web_ok") or []
    motores_err = turno.get("motores_web_error") or []

    if fuentes:
        with st.expander(f"Fuentes web consultadas ({len(fuentes)})"):
            info_meta = []
            if consultas:
                info_meta.append("Búsqueda: " + " • ".join(f"`{q}`" for q in consultas))
            if motores_ok:
                info_meta.append("Motores activos: " + ", ".join(motores_ok))
            if info_meta:
                st.caption(" | ".join(info_meta))
            if motores_err:
                st.caption("Avisos: " + " • ".join(motores_err))
            for idx_f, f in enumerate(fuentes, 1):
                etiquetas = []
                if f.get("origen"):
                    etiquetas.append(f["origen"])
                if f.get("fecha"):
                    etiquetas.append(f["fecha"])
                sufijo = f" — *{', '.join(etiquetas)}*" if etiquetas else ""
                st.markdown(f"- **`[F{idx_f}]`** [{f['titulo']}]({f['url']}){sufijo}")
                if f.get("snippet"):
                    st.caption(f["snippet"])
    elif turno.get("web_desactivada"):
        st.caption("ℹ️ Búsqueda web desactivada para esta consulta.")
    elif turno.get("web_activa") is True:
        detalle = f" — {' • '.join(motores_err)}" if motores_err else ""
        st.caption(f"ℹ️ Se consultó la web pero no se obtuvieron fuentes relevantes{detalle}.")
    elif turno.get("web_activa") is False:
        detalle_web = f" — motivo: `{turno['error_web']}`" if turno.get("error_web") else ""
        st.caption(f"⚠️ Esta auditoría se ejecutó sin búsqueda web activa{detalle_web}.")

    m = turno.get("melchior") or {}
    b = turno.get("balthasar") or {}
    c = turno.get("casper") or {}
    etq_m = f"MELCHIOR {'✅' if m.get('ok') else '❌'} {m.get('tiempo', '—')}s"
    etq_b = f"BALTHASAR {'✅' if b.get('ok') else '❌'} {b.get('tiempo', '—')}s"
    etq_c = f"CASPER {'✅' if c.get('ok') else '❌'} {c.get('tiempo', '—')}s"

    estados_turno = {
        "MELCHIOR": f"{'✅' if m.get('ok') else '❌'} {m.get('tiempo', '—')}s",
        "BALTHASAR": f"{'✅' if b.get('ok') else '❌'} {b.get('tiempo', '—')}s",
        "CASPER": f"{'✅' if c.get('ok') else '❌'} {c.get('tiempo', '—')}s",
    }

    with st.expander(f"Registro de Deliberación  |  {etq_m}  •  {etq_b}  •  {etq_c}"):
        st.markdown(render_triada_svg(estados_turno, compacta=True), unsafe_allow_html=True)
        mapa = turno.get("mapa_ciego")
        if mapa:
            leyenda = " • ".join(f"**{k}** → {v}" for k, v in sorted(mapa.items()))
            st.caption(f"Orden ciego evaluado por NAOKO: {leyenda}")
        tab1, tab2, tab3 = st.tabs([etq_m, etq_b, etq_c])
        with tab1:
            st.caption(f"Motor: `{m.get('modelo', 'desconocido')}`")
            if m.get("detalle_intentos") and len(m["detalle_intentos"]) > 1:
                st.caption("Intentos: " + " → ".join(m["detalle_intentos"]))
            st.markdown(m.get("texto", ""))
        with tab2:
            st.caption(f"Motor: `{b.get('modelo', 'desconocido')}`")
            if b.get("detalle_intentos") and len(b["detalle_intentos"]) > 1:
                st.caption("Intentos: " + " → ".join(b["detalle_intentos"]))
            st.markdown(b.get("texto", ""))
        with tab3:
            st.caption(f"Motor: `{c.get('modelo', 'desconocido')}`")
            if c.get("detalle_intentos") and len(c["detalle_intentos"]) > 1:
                st.caption("Intentos: " + " → ".join(c["detalle_intentos"]))
            st.markdown(c.get("texto", ""))

# 6. Interfaz principal del chat activo
chat_id = st.session_state.chat_actual
chat_activo = st.session_state.chats[chat_id]
render_topbar(modo_profundidad, usar_web, st.session_state.tema)

if not chat_activo["mensajes"]:
    render_empty_chat()

for idx, turno in enumerate(chat_activo["mensajes"]):
    with st.chat_message("user"):
        if turno.get("fecha"):
            st.caption(turno["fecha"])
        st.markdown(turno["pregunta"])
    with st.chat_message("assistant", avatar="⚖️"):
        st.markdown(turno["veredicto"])
        mostrar_registro_deliberacion(turno)

        if idx == len(chat_activo["mensajes"]) - 1:
            m_t = turno.get("melchior") or {}
            b_t = turno.get("balthasar") or {}
            c_t = turno.get("casper") or {}
            hubo_fallo = not (m_t.get("ok") and b_t.get("ok") and c_t.get("ok"))

            def ejecutar_reauditoria():
                with st.spinner("Buscando en fuentes independientes y re-auditando..."):
                    try:
                        datos_web_frescos = buscar_web_independiente(
                            turno["pregunta"],
                            historial=chat_activo["mensajes"][:idx],
                            forzar_web=True
                        )
                        res_n = arbitrar_naoko(
                            turno["pregunta"],
                            m_t,
                            b_t,
                            c_t,
                            modo_profundidad,
                            historial=chat_activo["mensajes"][:idx],
                            datos_web=datos_web_frescos
                        )
                        turno["veredicto"] = res_n["texto"]
                        turno["fuentes"] = res_n["fuentes"]
                        turno["consultas_web"] = res_n["consultas_web"]
                        turno["motores_web_ok"] = res_n["motores_web_ok"]
                        turno["motores_web_error"] = res_n["motores_web_error"]
                        turno["mapa_ciego"] = res_n["mapa_ciego"]
                        turno["web_activa"] = res_n["web_activa"]
                        turno["web_desactivada"] = False
                        turno["error_web"] = res_n.get("error_web", "")
                        chat_activo["actualizado_ts"] = time.time()
                        chats_sync, err_save = guardar_historial_github(
                            usuario, st.session_state.chats, id_editado=chat_id
                        )
                        registrar_evento_uso(usuario, {
                            "tipo": "reauditoria",
                            "fuentes_web": len(res_n["fuentes"])
                        })
                        st.session_state.pop("admin_cache", None)
                        st.session_state.chats = chats_sync
                        if err_save:
                            st.toast(err_save, icon="⚠️")
                        st.rerun()
                    except Exception as e:
                        st.error(f"No se pudo completar la re-auditoría web (se conservó el veredicto anterior): {e}")

            if hubo_fallo:
                col_b1, col_b2 = st.columns(2)
                with col_b1:
                    if st.button("Reintentar para buscar 3/3", icon=":material/refresh:", key=f"retry_{idx}", use_container_width=True):
                        st.session_state.reintentar_texto = turno["pregunta"]
                        chat_activo["mensajes"].pop()
                        chat_activo["actualizado_ts"] = time.time()
                        chats_sync, err_save = guardar_historial_github(
                            usuario, st.session_state.chats, id_editado=chat_id
                        )
                        registrar_evento_uso(usuario, {"tipo": "reintento"})
                        st.session_state.pop("admin_cache", None)
                        st.session_state.chats = chats_sync
                        if err_save:
                            st.toast(err_save, icon="⚠️")
                        st.rerun()
                with col_b2:
                    if st.button("Re-auditar con web forzada", icon=":material/travel_explore:", key=f"reaudit_{idx}", use_container_width=True):
                        ejecutar_reauditoria()
            else:
                if st.button("Re-auditar con web forzada", icon=":material/travel_explore:", key=f"reaudit_{idx}", use_container_width=True):
                    ejecutar_reauditoria()

# Entrada de chat
pregunta_usuario = st.chat_input("Escribe tu consulta para MAGI...")
pregunta = st.session_state.reintentar_texto or pregunta_usuario
if st.session_state.reintentar_texto:
    st.session_state.reintentar_texto = None

if pregunta:
    if len(chat_activo["mensajes"]) == 0:
        chat_activo["titulo"] = pregunta[:28] + ("..." if len(pregunta) > 28 else "")
        chat_activo["fecha"] = hora_actual()

    groq_key = st.secrets["GROQ_API_KEY"]
    openrouter_key = st.secrets["OPENROUTER_API_KEY"]
    modelos_b = obtener_modelos_balthasar(groq_key)
    modelos_c = obtener_modelos_casper(openrouter_key)
    modelo_b_principal = modelos_b[0] if modelos_b else "llama-3.3-70b-versatile"
    if len(modelos_b) > 1 and modelos_b[1] != modelo_b_principal:
        modelo_respaldo_groq = modelos_b[1]
    elif modelo_b_principal != "openai/gpt-oss-20b":
        modelo_respaldo_groq = "openai/gpt-oss-20b"
    else:
        modelo_respaldo_groq = None

    casper_offset = st.session_state.get("casper_offset", 0)
    historial_copia = list(chat_activo["mensajes"])

    with st.chat_message("user"):
        st.caption(hora_actual())
        st.markdown(pregunta)

    with st.chat_message("assistant", avatar="⚖️"):
        estado_box = st.empty()
        estados = {"MELCHIOR": "⏳ esperando", "BALTHASAR": "⏳ esperando", "CASPER": "⏳ esperando"}
        if usar_web:
            estados["WEB"] = "⏳ buscando"
        estado_box.markdown(render_panel_nodos(estados), unsafe_allow_html=True)

        resultados = {}
        datos_web = None
        limite_total = time.time() + LIMITE_GLOBAL_NODOS
        executor = ThreadPoolExecutor(max_workers=4 if usar_web else 3)
        try:
            mapa_futuros = {
                executor.submit(consultar_melchior, groq_key, historial_copia, pregunta, modo_profundidad): ("MELCHIOR", "openai/gpt-oss-120b"),
                executor.submit(consultar_balthasar, groq_key, openrouter_key, historial_copia, pregunta, modelos_b, modo_profundidad): ("BALTHASAR", modelo_b_principal),
                executor.submit(consultar_casper, groq_key, openrouter_key, historial_copia, pregunta, modelos_c, modelo_respaldo_groq, modo_profundidad, casper_offset): ("CASPER", modelos_c[0]),
            }
            if usar_web:
                mapa_futuros[executor.submit(buscar_web_independiente, pregunta, historial_copia, False)] = ("WEB", "multi-fuente")

            restante = max(0.1, limite_total - time.time())
            try:
                for futuro in as_completed(mapa_futuros, timeout=restante):
                    nombre, modelo_def = mapa_futuros[futuro]
                    if nombre == "WEB":
                        try:
                            datos_web = futuro.result()
                            n_f = len(datos_web.get("fuentes") or [])
                            t_w = datos_web.get("tiempo", 0.0)
                            if datos_web.get("omitida"):
                                estados["WEB"] = "⏭️ omitida"
                            elif n_f > 0:
                                estados["WEB"] = f"🌐 {n_f} fuentes ({t_w}s)"
                            else:
                                estados["WEB"] = f"⚠️ 0 fuentes ({t_w}s)"
                        except Exception as e:
                            datos_web = {
                                "fuentes": [],
                                "consulta": pregunta[:120],
                                "motores_ok": [],
                                "motores_error": [f"Web: {_extraer_error_corto(e)}"],
                                "tiempo": 0.0,
                                "omitida": False
                            }
                            estados["WEB"] = "⚠️ error"
                        estado_box.markdown(render_panel_nodos(estados), unsafe_allow_html=True)
                        continue

                    try:
                        res = futuro.result()
                    except Exception as e:
                        res = {
                            "texto": f"[ERROR EN {nombre}: {_extraer_error_corto(e)}]",
                            "ok": False,
                            "tiempo": round(max(0.0, LIMITE_GLOBAL_NODOS - max(0.0, limite_total - time.time())), 1),
                            "modelo": modelo_def,
                            "error_resumen": _extraer_error_corto(e),
                            "detalle_intentos": []
                        }
                    resultados[nombre] = res
                    estados[nombre] = f"{'✅' if res['ok'] else '❌'} {res['tiempo']}s"
                    estado_box.markdown(render_panel_nodos(estados), unsafe_allow_html=True)
            except FuturesTimeout:
                pass

            for _, (nombre, modelo_def) in mapa_futuros.items():
                if nombre == "WEB":
                    if datos_web is None:
                        datos_web = {
                            "fuentes": [],
                            "consulta": pregunta[:120],
                            "motores_ok": [],
                            "motores_error": ["Tiempo límite global excedido en búsqueda web"],
                            "tiempo": round(TIMEOUT_BUSQUEDA_WEB, 1),
                            "omitida": False
                        }
                        estados["WEB"] = "⏱️ límite"
                    continue
                if nombre not in resultados:
                    resultados[nombre] = {
                        "texto": f"[ERROR EN {nombre}: Tiempo límite global de {int(LIMITE_GLOBAL_NODOS)}s excedido]",
                        "ok": False,
                        "tiempo": round(LIMITE_GLOBAL_NODOS, 1),
                        "modelo": modelo_def,
                        "error_resumen": f"Tiempo límite global de {int(LIMITE_GLOBAL_NODOS)}s excedido",
                        "detalle_intentos": []
                    }
                    estados[nombre] = f"⏱️ {int(LIMITE_GLOBAL_NODOS)}s"
            estado_box.markdown(render_panel_nodos(estados), unsafe_allow_html=True)
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        r_melchior = resultados["MELCHIOR"]
        r_balthasar = resultados["BALTHASAR"]
        r_casper = resultados["CASPER"]

        if not r_casper["ok"] or "respaldo Groq" in r_casper.get("modelo", ""):
            st.session_state.casper_offset = casper_offset + 1

        for nombre, res in (("MELCHIOR", r_melchior), ("BALTHASAR", r_balthasar), ("CASPER", r_casper)):
            registrar_metrica(nombre, res["ok"], res["tiempo"])

        with st.spinner("NAOKO está auditando a ciegas con fuentes independientes..."):
            try:
                res_n = arbitrar_naoko(
                    pregunta, r_melchior, r_balthasar, r_casper,
                    modo_profundidad, historial=historial_copia, datos_web=datos_web
                )
                veredicto_txt = res_n["texto"]
                fuentes = res_n["fuentes"]
                consultas_web = res_n["consultas_web"]
                motores_web_ok = res_n["motores_web_ok"]
                motores_web_error = res_n["motores_web_error"]
                mapa_ciego = res_n["mapa_ciego"]
                web_activa = res_n["web_activa"]
                web_desactivada = res_n["web_desactivada"]
                error_web = res_n.get("error_web", "")
            except Exception as e:
                veredicto_txt = f"❌ **Error en NAOKO (Gemini):** {e}"
                fuentes = (datos_web or {}).get("fuentes") or []
                consultas_web = [(datos_web or {}).get("consulta")] if (datos_web or {}).get("consulta") else []
                motores_web_ok = (datos_web or {}).get("motores_ok") or []
                motores_web_error = (datos_web or {}).get("motores_error") or []
                mapa_ciego = {}
                web_activa = bool(usar_web)
                web_desactivada = not usar_web
                error_web = _extraer_error_corto(e)

        nuevo_turno = {
            "fecha": hora_actual(),
            "fecha_iso": fecha_iso_actual(),
            "pregunta": pregunta,
            "veredicto": veredicto_txt,
            "modo": modo_profundidad,
            "fuentes": fuentes,
            "consultas_web": consultas_web,
            "motores_web_ok": motores_web_ok,
            "motores_web_error": motores_web_error,
            "mapa_ciego": mapa_ciego,
            "web_activa": web_activa,
            "web_desactivada": web_desactivada,
            "error_web": error_web,
            "melchior": r_melchior,
            "balthasar": r_balthasar,
            "casper": r_casper
        }
        chat_activo["mensajes"].append(nuevo_turno)
        chat_activo["actualizado_ts"] = time.time()

        chats_sync, err_save = guardar_historial_github(
            usuario, st.session_state.chats, id_editado=chat_id
        )
        registrar_evento_uso(usuario, {
            "tipo": "consulta",
            "modo": modo_profundidad,
            "consenso_3_3": bool(r_melchior["ok"] and r_balthasar["ok"] and r_casper["ok"]),
            "web_activa": bool(web_activa),
            "fuentes_web": len(fuentes),
            "nodos": {
                "MELCHIOR": {"ok": r_melchior["ok"], "tiempo": r_melchior["tiempo"], "modelo": r_melchior["modelo"]},
                "BALTHASAR": {"ok": r_balthasar["ok"], "tiempo": r_balthasar["tiempo"], "modelo": r_balthasar["modelo"]},
                "CASPER": {"ok": r_casper["ok"], "tiempo": r_casper["tiempo"], "modelo": r_casper["modelo"]}
            }
        })
        st.session_state.pop("admin_cache", None)
        st.session_state.chats = chats_sync
        if err_save:
            st.toast(err_save, icon="⚠️")

        st.rerun()
