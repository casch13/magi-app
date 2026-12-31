import html
import streamlit as st
import streamlit.components.v1 as components


def _es_claro(tema: str | None) -> bool:
    return str(tema or "").strip().lower() == "claro"


def _clasificar_estado(estado: str) -> str:
    s = str(estado or "").lower()
    if "✅" in s or "ok" in s or "fuentes" in s or "listo" in s:
        return "ok"
    if "❌" in s or "err" in s or "timeout" in s or "error" in s or "fallo" in s:
        return "err"
    return "busy"


def _colapsar_sidebar_en_movil() -> None:
    """En pantallas móviles (<= 768px), colapsa el sidebar una sola vez al entrar."""
    if st.session_state.get("_magi_mobile_sidebar_init"):
        return
    st.session_state["_magi_mobile_sidebar_init"] = True
    components.html(
        """
        <script>
        (function() {
            if (window.innerWidth > 768) return;
            const doc = window.parent ? window.parent.document : document;
            let tries = 0;
            const iv = setInterval(() => {
                tries += 1;
                const sidebar = doc.querySelector('[data-testid="stSidebar"]');
                const isExpanded = sidebar && sidebar.getAttribute('aria-expanded') === 'true';
                const closeBtn = doc.querySelector(
                    '[data-testid="stSidebarCollapseButton"] button, [data-testid="stSidebar"] button[aria-label*="Close"], [data-testid="stSidebar"] button[title*="Close"]'
                );
                if (isExpanded && closeBtn) {
                    closeBtn.click();
                    clearInterval(iv);
                } else if (tries >= 20) {
                    clearInterval(iv);
                }
            }, 150);
        })();
        </script>
        """,
        height=0,
    )


def _asegurar_borde_toggle_sidebar() -> None:
    """Marca el botón de expandir el sidebar si su data-testid varía entre versiones de Streamlit."""
    components.html(
        """
        <script>
        (function() {
            const doc = window.parent ? window.parent.document : document;
            let tries = 0;
            const iv = setInterval(() => {
                tries += 1;
                const candidates = doc.querySelectorAll(
                    '[data-testid="stHeader"] button, [data-testid="stHeader"] a, [data-testid="collapsedControl"] button, [data-testid="stSidebarCollapsedControl"] button'
                );
                let marked = false;
                candidates.forEach((el) => {
                    const label = ((el.getAttribute('aria-label') || '') + ' ' + (el.getAttribute('title') || '')).toLowerCase();
                    const hasSvg = !!el.querySelector('svg');
                    if (hasSvg && (label.includes('sidebar') || label.includes('expand') || label.includes('open') || el.closest('[data-testid="collapsedControl"], [data-testid="stSidebarCollapsedControl"]'))) {
                        el.setAttribute('data-magi-toggle', 'expand');
                        marked = true;
                    }
                });
                if (marked || tries >= 20) {
                    clearInterval(iv);
                }
            }, 200);
        })();
        </script>
        """,
        height=0,
    )


def aplicar_tema_magi(tema: str = "oscuro") -> None:
    claro = _es_claro(tema)

    bg_base = "#f3f5f7" if claro else "#050608"
    bg_grid = "rgba(15, 23, 42, 0.05)" if claro else "rgba(76, 111, 145, 0.06)"
    sidebar_bg = "#e7ecf1" if claro else "#090c10"
    panel_bg = "#ffffff" if claro else "#0c1016"
    panel_alt = "#eef2f6" if claro else "#111720"
    border_col = "rgba(184, 101, 39, 0.45)" if claro else "rgba(184, 101, 39, 0.58)"
    text_main = "#0f172a" if claro else "#e8eef5"
    text_muted = "#334155" if claro else "#8ea2b8"

    accent_copper = "#b86527" if claro else "#c86d28"
    accent_ok = "#1f8a6b" if claro else "#2f9e7a"
    accent_err = "#be123c" if claro else "#fb7185"

    btn_bg = "#dde4ec" if claro else "#16202c"
    btn_fg = "#0f172a" if claro else "#e8eef5"
    input_bg = "#ffffff" if claro else "#0d1219"

    font_mono = "'JetBrains Mono', 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600;700&family=JetBrains Mono:wght@500;700;800&display=swap');

        :root {{
            --magi-bg: {bg_base};
            --magi-sidebar: {sidebar_bg};
            --magi-panel: {panel_bg};
            --magi-panel-alt: {panel_alt};
            --magi-border: {border_col};
            --magi-text: {text_main};
            --magi-muted: {text_muted};
            --magi-copper: {accent_copper};
            --magi-ok: {accent_ok};
            --magi-err: {accent_err};
            --magi-font: {font_mono};
        }}

        @keyframes magiVoltBeat {{
            0% {{ opacity: 0.42; stroke-width: 6.2; filter: drop-shadow(0 0 0px rgba(255, 209, 128, 0)); }}
            45% {{ opacity: 1; stroke-width: 9.8; filter: drop-shadow(0 0 8px rgba(255, 209, 128, 0.92)); }}
            70% {{ opacity: 0.72; stroke-width: 7.4; filter: drop-shadow(0 0 4px rgba(255, 179, 71, 0.6)); }}
            100% {{ opacity: 0.42; stroke-width: 6.2; filter: drop-shadow(0 0 0px rgba(255, 209, 128, 0)); }}
        }}

        @keyframes magiCoreBeat {{
            0%, 100% {{ opacity: 0.65; transform: scale(0.94); }}
            45% {{ opacity: 1; transform: scale(1.16); }}
        }}

        .magi-volt-bus {{ animation: magiVoltBeat 1.15s ease-in-out infinite; }}
        .magi-volt-core {{ transform-box: fill-box; transform-origin: center; animation: magiCoreBeat 1.15s ease-in-out infinite; }}

        /* Ocultar solo los botones de Cloud/GitHub sin ocultar el botón de abrir el sidebar */
        #MainMenu,
        [data-testid="stToolbarActions"],
        [data-testid="stDecoration"],
        [data-testid="stStatusWidget"],
        [data-testid="manage-app-button"],
        .stDeployButton,
        .viewerBadge_container__r5tak,
        .styles_viewerBadge__CvC9N,
        iframe[title*="Manage app"],
        header [data-testid="stBaseButton-headerNoPadding"]:has(svg[aria-label*="GitHub"]),
        header a[href*="github.com"] {{
            display: none !important;
        }}

        [data-testid="stToolbar"] {{
            background: transparent !important;
        }}

        /* Header transparente pero siempre clicable para reabrir el sidebar en móvil y escritorio */
        [data-testid="stHeader"] {{
            background: transparent !important;
            z-index: 100 !important;
            left: 0 !important;
            right: 0 !important;
        }}

        /* Contenedores del toggle: sin borde doble */
        [data-testid="stExpandSidebarButton"],
        [data-testid="stSidebarCollapseButton"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] {{
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            visibility: visible !important;
            opacity: 1 !important;
            pointer-events: auto !important;
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
            z-index: 130 !important;
        }}

        /* Botón real (abrir >> y cerrar <<): recuadro cobre uniforme */
        [data-testid="stExpandSidebarButton"] :is(button, a),
        [data-testid="stSidebarCollapseButton"] :is(button, a),
        [data-testid="collapsedControl"] :is(button, a),
        [data-testid="stSidebarCollapsedControl"] :is(button, a),
        [data-testid="stHeader"] [data-testid="stBaseButton-headerNoPadding"],
        [data-magi-toggle="expand"] {{
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            visibility: visible !important;
            opacity: 1 !important;
            pointer-events: auto !important;
            color: var(--magi-copper) !important;
            background-color: var(--magi-panel) !important;
            border: 1px solid var(--magi-border) !important;
            outline: 1px solid var(--magi-border) !important;
            outline-offset: -1px !important;
            border-radius: 4px !important;
            min-width: 2.25rem !important;
            min-height: 2.25rem !important;
            box-sizing: border-box !important;
        }}

        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] {{
            margin-top: 0.35rem !important;
            margin-left: 0.35rem !important;
        }}

        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        .main .block-container {{
            background-color: var(--magi-bg) !important;
            background-image:
                linear-gradient(to right, {bg_grid} 1px, transparent 1px),
                linear-gradient(to bottom, {bg_grid} 1px, transparent 1px) !important;
            background-size: 32px 32px !important;
            color: var(--magi-text) !important;
            font-family: var(--magi-font) !important;
        }}

        [data-testid="stSidebar"], [data-testid="stSidebar"] > div {{
            background-color: var(--magi-sidebar) !important;
            color: var(--magi-text) !important;
            border-right: 1px solid var(--magi-border) !important;
            z-index: 120 !important;
        }}
        [data-testid="stSidebar"] label, [data-testid="stSidebar"] .stMarkdown, [data-testid="stSidebar"] .stCaption {{
            color: var(--magi-text) !important;
        }}

        [data-testid="stBottom"], [data-testid="stBottom"] > div,
        [data-testid="stChatInput"], [data-testid="stChatInput"] > div, [data-testid="stChatInput"] textarea {{
            background-color: {input_bg} !important;
            color: var(--magi-text) !important;
            border-color: var(--magi-border) !important;
        }}

        [data-testid="stChatMessage"] {{
            background-color: var(--magi-panel) !important;
            border: 1px solid var(--magi-border) !important;
            border-radius: 2px !important;
            color: var(--magi-text) !important;
        }}
        [data-testid="stChatMessage"] > div:last-child {{ min-width: 0 !important; flex: 1 1 auto !important; }}
        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] {{
            padding-right: 6px !important;
            overflow-wrap: break-word !important;
            word-break: normal !important;
            color: var(--magi-text) !important;
        }}
        [data-testid="stChatMessage"] h3 .st-emotion-cache-10trblm, [data-testid="stChatMessage"] h3 a {{ display: none !important; }}
        [data-testid="stChatMessage"] [data-testid="stCaptionContainer"], [data-testid="stChatMessage"] .stCaption {{ color: var(--magi-muted) !important; }}

        [data-testid="stExpander"], [data-testid="stExpander"] details, [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary span, [data-testid="stExpander"] summary p {{
            background-color: var(--magi-panel) !important;
            color: var(--magi-text) !important;
            border-color: var(--magi-border) !important;
        }}

        [data-testid="stTabs"] [data-baseweb="tab-list"] {{ overflow-x: auto !important; scrollbar-width: thin !important; gap: 4px !important; }}
        [data-testid="stTabs"] [data-baseweb="tab"] {{ flex: 0 0 auto !important; white-space: nowrap !important; padding: 0 10px !important; }}

        [data-testid="stForm"] {{ background-color: var(--magi-panel) !important; border: 1px solid var(--magi-border) !important; border-radius: 2px !important; padding: 18px 20px !important; }}
        [data-testid="stForm"] label, [data-testid="stForm"] [data-testid="stWidgetLabel"] p {{ color: var(--magi-copper) !important; font-family: var(--magi-font) !important; font-size: 0.78rem !important; letter-spacing: 0.1em !important; }}

        [data-baseweb="input"], [data-baseweb="base-input"], .stTextInput input, .stTextInput input::placeholder {{
            background-color: {input_bg} !important; color: var(--magi-text) !important; border-color: var(--magi-border) !important; border-radius: 2px !important;
        }}

        .stButton > button, .stDownloadButton > button, [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-headerNoPadding"] {{
            background-color: {btn_bg} !important; color: {btn_fg} !important; border: 1px solid var(--magi-border) !important; border-radius: 2px !important; font-family: var(--magi-font) !important; font-weight: 600 !important; opacity: 1 !important;
        }}
        .stButton > button:hover, .stDownloadButton > button:hover {{ border-color: var(--magi-copper) !important; color: var(--magi-copper) !important; }}
        .stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"], [data-testid="stBaseButton-primary"] {{
            background-color: var(--magi-copper) !important; color: #07090c !important; border-color: var(--magi-copper) !important; font-weight: 700 !important;
        }}

        .magi-topbar {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 16px; margin-bottom: 14px; background: var(--magi-panel); border: 1px solid var(--magi-border); border-left: 4px solid var(--magi-copper); }}
        .magi-topbar-name {{ font-family: var(--magi-font); font-weight: 800; letter-spacing: 0.16em; color: var(--magi-copper); font-size: 0.94rem; }}
        .magi-topbar-tag {{ font-family: var(--magi-font); color: var(--magi-muted); font-size: 0.76rem; letter-spacing: 0.08em; margin-left: 8px; }}
        .magi-pill {{ font-family: var(--magi-font); font-size: 0.72rem; font-weight: 700; padding: 3px 10px; border: 1px solid currentColor; white-space: nowrap; }}
        .magi-pill-ok {{ color: var(--magi-ok); background: rgba(47, 158, 122, 0.12); }}
        .magi-pill-amber {{ color: var(--magi-copper); background: rgba(200, 109, 40, 0.14); }}

        .magi-login-banner, .magi-empty-box {{ background: var(--magi-panel); border: 1px solid var(--magi-border); border-top: 3px solid var(--magi-copper); padding: 16px 18px; margin: 10px 0 14px; }}
        .magi-login-title, .magi-empty-title {{ font-family: var(--magi-font); font-weight: 800; letter-spacing: 0.14em; color: var(--magi-copper); font-size: 1.15rem; margin-bottom: 4px; }}
        .magi-login-sub, .magi-empty-sub {{ color: var(--magi-muted); font-size: 0.86rem; line-height: 1.45; }}

        .magi-sidebar-brand {{ padding: 10px 12px; margin-bottom: 10px; background: var(--magi-panel); border: 1px solid var(--magi-border); border-left: 3px solid var(--magi-copper); }}
        .magi-sidebar-title {{ font-family: var(--magi-font); font-weight: 800; letter-spacing: 0.18em; color: var(--magi-copper); font-size: 1.05rem; }}
        .magi-sidebar-meta {{ font-family: var(--magi-font); font-size: 0.72rem; color: var(--magi-muted); margin-top: 2px; }}

        .magi-triada-strip {{ background: var(--magi-panel-alt); border: 1px solid var(--magi-border); padding: 12px 14px; margin: 6px 0 14px; }}
        .magi-triada-strip svg {{ width: 100% !important; max-width: 680px !important; height: auto !important; }}

        .magi-nodos-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 8px; margin: 10px 0 4px; }}
        .magi-nodo-card {{ background: var(--magi-panel-alt); border: 1px solid var(--magi-border); padding: 8px 12px; font-family: var(--magi-font); }}
        .magi-nodo-card.is-ok {{ border-color: var(--magi-ok); }}
        .magi-nodo-card.is-err {{ border-color: var(--magi-err); }}
        .magi-nodo-card.is-busy {{ border-color: var(--magi-copper); }}
        .magi-nodo-name {{ font-size: 0.7rem; letter-spacing: 0.08em; color: var(--magi-muted); }}
        .magi-nodo-val {{ font-size: 0.85rem; font-weight: 700; color: var(--magi-text); margin-top: 2px; }}

        @media (max-width: 768px) {{
            .main .block-container {{
                padding-left: 12px !important;
                padding-right: 12px !important;
                padding-top: 3.6rem !important;
            }}
            [data-testid="collapsedControl"],
            [data-testid="stSidebarCollapsedControl"] {{
                position: fixed !important;
                top: 0.6rem !important;
                left: 0.6rem !important;
                margin: 0 !important;
            }}
            [data-testid="stChatMessage"] {{ padding: 12px 14px !important; gap: 10px !important; }}
            [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] {{ padding-left: 2px !important; padding-right: 4px !important; }}
            .magi-triada-strip {{ padding: 8px 8px !important; }}
            .magi-topbar {{ padding: 10px 12px !important; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    _colapsar_sidebar_en_movil()
    _asegurar_borde_toggle_sidebar()


def render_login_banner() -> None:
    logo_svg = render_triada_svg({"BALTHASAR": "⏳", "CASPER": "⏳", "MELCHIOR": "⏳"}, compacta=True, animada=True, modo_logo=True)
    st.markdown(
        '<div class="magi-login-banner"><div class="magi-login-title">MAGI // SYSTEM</div>'
        '<div class="magi-login-sub" style="margin-bottom:8px;">FILE:MAGI_SYS · PRIORITY:AAA</div>'
        f'{logo_svg}</div>',
        unsafe_allow_html=True,
    )


def render_sidebar_brand(usuario: str, es_admin: bool) -> None:
    rol = "ADMIN" if es_admin else "OPERADOR"
    st.markdown(
        f'<div class="magi-sidebar-brand"><div class="magi-sidebar-title">MAGI</div>'
        f'<div class="magi-sidebar-meta">{html.escape(str(usuario or "").upper())} // {rol}</div></div>',
        unsafe_allow_html=True,
    )


def render_topbar(modo: str, usar_web: bool, tema: str) -> None:
    web_txt = "WEB: ON" if usar_web else "WEB: OFF"
    web_cls = "magi-pill-ok" if usar_web else "magi-pill-amber"
    st.markdown(
        f'<div class="magi-topbar"><div><span class="magi-topbar-name">MAGI</span>'
        f'<span class="magi-topbar-tag">{html.escape(str(modo or "Directo").upper())} · {html.escape(str(tema or "oscuro").upper())}</span></div>'
        f'<span class="magi-pill {web_cls}">{web_txt}</span></div>',
        unsafe_allow_html=True,
    )


def render_empty_chat() -> None:
    st.markdown(
        '<div class="magi-empty-box"><div class="magi-empty-title">STANDBY // MAGI</div>'
        '<div class="magi-empty-sub">Envía una consulta para deliberar en BALTHASAR-2, CASPER-3 y MELCHIOR-1.</div></div>',
        unsafe_allow_html=True,
    )


def render_triada_svg(estados: dict, compacta: bool = False, animada: bool = False, modo_logo: bool = False) -> str:
    est = estados or {}
    claro = _es_claro(st.session_state.get("tema", "oscuro"))

    cobre = "#b86527" if claro else "#c86d28"
    rail_cyan = "#0f766e" if claro else "#3e7b8a"
    texto_defecto = "#0b1118" if claro else "#090d12"
    marco_bg = "#f8fafc" if claro else "#050608"

    fill_por_estado = {"ok": "#1f8a6b" if claro else "#2f9e7a", "err": "#c95b6c" if claro else "#a94a5a", "busy": "#3b8ea5" if claro else "#4d88a8"}
    texto_por_estado = {"ok": "#081410" if claro else "#07110d", "err": "#19070a" if claro else "#140608", "busy": texto_defecto}

    poly_balthasar = "226,24 454,24 454,190 376,244 304,244 226,190"
    poly_casper = "36,254 244,254 244,394 36,394"
    poly_melchior = "436,254 644,254 644,394 436,394"

    b_kind = "busy" if modo_logo else _clasificar_estado(est.get("BALTHASAR", "⏳"))
    c_kind = "busy" if modo_logo else _clasificar_estado(est.get("CASPER", "⏳"))
    m_kind = "busy" if modo_logo else _clasificar_estado(est.get("MELCHIOR", "⏳"))

    b_busy, c_busy, m_busy = (animada and b_kind == "busy"), (animada and c_kind == "busy"), (animada and m_kind == "busy")
    enlace_izq_activo = b_busy or c_busy
    enlace_der_activo = b_busy or m_busy
    enlace_centro_activo = c_busy or m_busy

    auditando = "auditando" in str(est.get("NAOKO", "")).lower()
    badge_txt = "審議中" if (b_busy or c_busy or m_busy or auditando) else "完了"
    alto = 296 if (compacta or modo_logo) else 348

    enlace_izq, enlace_der, enlace_centro = "M 304 244 L 244 268", "M 376 244 L 436 268", "M 244 334 L 436 334"

    def _latido_bus(ruta: str, activo: bool, x1: float, y1: float, x2: float, y2: float, delay_s: float) -> str:
        if not activo:
            return ""
        delay_style = f"animation-delay:{delay_s:.2f}s;"
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        return (
            f'<path d="{ruta}" stroke="#ffd180" stroke-linecap="round" fill="none" class="magi-volt-bus" style="{delay_style}"/>'
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#ffe4a8" stroke-width="4.5" stroke-linecap="round" opacity="0.55"/>'
            f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="5.5" fill="#fff0c2" class="magi-volt-core" style="{delay_style}"/>'
        )

    rails_svg = (
        f'<line x1="28" y1="42" x2="212" y2="42" stroke="{rail_cyan}" stroke-width="2.2"/>'
        f'<line x1="28" y1="50" x2="212" y2="50" stroke="{rail_cyan}" stroke-width="2.2"/>'
        f'<line x1="468" y1="42" x2="652" y2="42" stroke="{rail_cyan}" stroke-width="2.2"/>'
        f'<line x1="468" y1="50" x2="652" y2="50" stroke="{rail_cyan}" stroke-width="2.2"/>'
        f'<line x1="28" y1="138" x2="212" y2="138" stroke="{rail_cyan}" stroke-width="2.2"/>'
        f'<line x1="28" y1="146" x2="212" y2="146" stroke="{rail_cyan}" stroke-width="2.2"/>'
        f'<line x1="468" y1="138" x2="652" y2="138" stroke="{rail_cyan}" stroke-width="2.2"/>'
        f'<line x1="468" y1="146" x2="652" y2="146" stroke="{rail_cyan}" stroke-width="2.2"/>'
        f'<path d="{enlace_izq}" stroke="{cobre}" stroke-width="11" stroke-linecap="round" fill="none"/>'
        f'<path d="{enlace_der}" stroke="{cobre}" stroke-width="11" stroke-linecap="round" fill="none"/>'
        f'<path d="{enlace_centro}" stroke="{cobre}" stroke-width="11" stroke-linecap="square" fill="none"/>'
        f'{_latido_bus(enlace_izq, enlace_izq_activo, 304.0, 244.0, 244.0, 268.0, 0.0)}'
        f'{_latido_bus(enlace_der, enlace_der_activo, 376.0, 244.0, 436.0, 268.0, 0.2)}'
        f'{_latido_bus(enlace_centro, enlace_centro_activo, 252.0, 334.0, 428.0, 334.0, 0.4)}'
    )

    meta_izq_svg = (
        f'<text x="32" y="96" fill="{cobre}" font-size="28" font-weight="800" letter-spacing="4" font-family="monospace">提訴</text>'
        f'<text x="32" y="128" fill="{cobre}" font-size="21" font-weight="700" letter-spacing="1.5" font-family="monospace">CODE:378</text>'
        f'<text x="34" y="174" fill="{cobre}" font-size="11.5" font-weight="600" font-family="monospace">FILE:MAGI_SYS</text>'
        f'<text x="34" y="189" fill="{cobre}" font-size="11.5" font-weight="600" font-family="monospace">EXTENTION:6008</text>'
        f'<text x="34" y="204" fill="{cobre}" font-size="11.5" font-weight="600" font-family="monospace">EX_MODE:OFF</text>'
        f'<text x="34" y="219" fill="{cobre}" font-size="11.5" font-weight="600" font-family="monospace">PRIORITY:AAA</text>'
    )

    meta_der_svg = (
        f'<text x="474" y="96" fill="{cobre}" font-size="28" font-weight="800" letter-spacing="4" font-family="monospace">決議</text>'
        f'<rect x="474" y="164" width="174" height="58" fill="none" stroke="{cobre}" stroke-width="2"/>'
        f'<rect x="479" y="169" width="164" height="48" fill="none" stroke="{cobre}" stroke-width="1"/>'
        f'<text x="561" y="202" text-anchor="middle" fill="{cobre}" font-size="25" font-weight="800" letter-spacing="3" font-family="monospace">{html.escape(badge_txt)}</text>'
    )

    bloques_svg = (
        f'<polygon points="{poly_balthasar}" fill="{fill_por_estado[b_kind]}" stroke="{cobre}" stroke-width="2.5"/>'
        f'<text x="340" y="168" text-anchor="middle" fill="{texto_por_estado[b_kind]}" font-size="25" font-weight="800" letter-spacing="1.1" font-family="monospace">BALTHASAR-2</text>'
        f'<polygon points="{poly_casper}" fill="{fill_por_estado[c_kind]}" stroke="{cobre}" stroke-width="2.5"/>'
        f'<text x="140" y="316" text-anchor="middle" fill="{texto_por_estado[c_kind]}" font-size="24" font-weight="800" letter-spacing="1.0" font-family="monospace">CASPER-3</text>'
        f'<polygon points="{poly_melchior}" fill="{fill_por_estado[m_kind]}" stroke="{cobre}" stroke-width="2.5"/>'
        f'<text x="540" y="316" text-anchor="middle" fill="{texto_por_estado[m_kind]}" font-size="24" font-weight="800" letter-spacing="1.0" font-family="monospace">MELCHIOR-1</text>'
    )

    return (
        f'<div style="display:flex;justify-content:center;width:100%;background:{marco_bg};padding:6px 4px;">'
        f'<svg viewBox="0 0 680 416" width="680" height="{alto}" style="width:100%;max-width:680px;height:auto;overflow:visible;">'
        f'{rails_svg}{meta_izq_svg}{meta_der_svg}{bloques_svg}</svg></div>'
    )


def render_panel_nodos(estados: dict) -> str:
    est = estados or {}
    orden = [k for k in ("MELCHIOR", "BALTHASAR", "CASPER", "WEB", "NAOKO") if k in est] or ["MELCHIOR", "BALTHASAR", "CASPER"]
    etiquetas = {"MELCHIOR": "MELCHIOR-1", "BALTHASAR": "BALTHASAR-2", "CASPER": "CASPER-3"}
    cards = "".join(
        f'<div class="magi-nodo-card is-{_clasificar_estado(str(est.get(k, "⏳")))}">'
        f'<div class="magi-nodo-name">{html.escape(etiquetas.get(k, k))}</div>'
        f'<div class="magi-nodo-val">{html.escape(str(est.get(k, "⏳")))}</div></div>'
        for k in orden
    )
    hay_busy = any(_clasificar_estado(str(est.get(n, "⏳"))) == "busy" for n in ("MELCHIOR", "BALTHASAR", "CASPER") if n in est)
    auditando = "auditando" in str(est.get("NAOKO", "")).lower()
    svg = render_triada_svg(est, compacta=False, animada=(hay_busy or auditando))
    return f'<div class="magi-empty-box" style="padding:12px 14px;margin:4px 0 12px;">{svg}<div class="magi-nodos-grid">{cards}</div></div>'
