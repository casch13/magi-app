import html
import math
import re
import streamlit as st


def _es_claro(tema: str | None) -> bool:
    return str(tema or "").strip().lower() == "claro"


def _clasificar_estado(estado: str) -> str:
    s = str(estado or "").lower()
    if "✅" in s or "ok" in s or "fuentes" in s or "listo" in s:
        return "ok"
    if "❌" in s or "err" in s or "timeout" in s or "error" in s or "fallo" in s:
        return "err"
    return "busy"


def aplicar_tema_magi(tema: str = "oscuro") -> None:
    claro = _es_claro(tema)

    bg_base = "#f6f7f9" if claro else "#0b0f14"
    bg_dot = "rgba(15, 23, 42, 0.06)" if claro else "rgba(148, 163, 184, 0.07)"
    sidebar_bg = "#eef1f5" if claro else "#0e131a"
    panel_bg = "#ffffff" if claro else "#121822"
    panel_alt = "#f8fafc" if claro else "#161d29"
    border_col = "rgba(15, 23, 42, 0.14)" if claro else "rgba(148, 163, 184, 0.22)"
    text_main = "#0f172a" if claro else "#f1f5f9"
    text_muted = "#475569" if claro else "#94a3b8"

    accent_main = "#0369a1" if claro else "#7dd3fc"
    accent_busy = "#b45309" if claro else "#d97757"
    accent_ok = "#047857" if claro else "#34d399"
    accent_err = "#be123c" if claro else "#fb7185"

    btn_bg = "#e2e8f0" if claro else "#1b2432"
    btn_fg = "#0f172a" if claro else "#f1f5f9"
    input_bg = "#ffffff" if claro else "#0f151f"

    font_sans = "'Space Grotesk', 'Inter', ui-sans-serif, system-ui, -apple-system, sans-serif"
    font_mono = "'JetBrains Mono', 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');

        :root {{
            --magi-bg: {bg_base};
            --magi-sidebar: {sidebar_bg};
            --magi-panel: {panel_bg};
            --magi-panel-alt: {panel_alt};
            --magi-border: {border_col};
            --magi-text: {text_main};
            --magi-muted: {text_muted};
            --magi-accent: {accent_main};
            --magi-busy: {accent_busy};
            --magi-ok: {accent_ok};
            --magi-err: {accent_err};
            --magi-font-sans: {font_sans};
            --magi-font-mono: {font_mono};
        }}

        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        [data-testid="stStatusWidget"],
        .stDeployButton,
        header [data-testid="stBaseButton-headerNoPadding"]:has(svg[aria-label*="GitHub"]),
        a[href*="github.com"] {{
            display: none !important;
        }}

        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        .main .block-container {{
            background-color: var(--magi-bg) !important;
            background-image: radial-gradient({bg_dot} 1px, transparent 1px) !important;
            background-size: 24px 24px !important;
            color: var(--magi-text) !important;
            font-family: var(--magi-font-sans) !important;
        }}

        [data-testid="stHeader"] {{
            background: transparent !important;
        }}

        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div {{
            background-color: var(--magi-sidebar) !important;
            color: var(--magi-text) !important;
            border-right: 1px solid var(--magi-border) !important;
        }}

        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] .stMarkdown,
        [data-testid="stSidebar"] .stCaption {{
            color: var(--magi-text) !important;
        }}

        [data-testid="stBottom"],
        [data-testid="stBottom"] > div,
        [data-testid="stChatInput"],
        [data-testid="stChatInput"] > div,
        [data-testid="stChatInput"] textarea {{
            background-color: {input_bg} !important;
            color: var(--magi-text) !important;
            border-color: var(--magi-border) !important;
        }}

        [data-testid="stChatMessage"] {{
            background-color: var(--magi-panel) !important;
            border: 1px solid var(--magi-border) !important;
            border-radius: 12px !important;
            color: var(--magi-text) !important;
        }}

        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"],
        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p,
        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li,
        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h1,
        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h2,
        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h3,
        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] strong {{
            color: var(--magi-text) !important;
        }}

        [data-testid="stChatMessage"] [data-testid="stCaptionContainer"],
        [data-testid="stChatMessage"] .stCaption {{
            color: var(--magi-muted) !important;
        }}

        [data-testid="stExpander"],
        [data-testid="stExpander"] details,
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary span,
        [data-testid="stExpander"] summary p {{
            background-color: var(--magi-panel) !important;
            color: var(--magi-text) !important;
            border-color: var(--magi-border) !important;
            border-radius: 10px !important;
        }}

        [data-testid="stForm"] {{
            background-color: var(--magi-panel) !important;
            border: 1px solid var(--magi-border) !important;
            border-radius: 14px !important;
            padding: 20px 22px !important;
        }}

        [data-testid="stForm"] label,
        [data-testid="stForm"] [data-testid="stWidgetLabel"] p {{
            color: var(--magi-muted) !important;
            font-family: var(--magi-font-mono) !important;
            font-size: 0.76rem !important;
            letter-spacing: 0.1em !important;
        }}

        [data-baseweb="input"],
        [data-baseweb="base-input"],
        .stTextInput input,
        .stTextInput input::placeholder {{
            background-color: {input_bg} !important;
            color: var(--magi-text) !important;
            border-color: var(--magi-border) !important;
            border-radius: 8px !important;
        }}

        .stButton > button,
        .stDownloadButton > button,
        [data-testid="stBaseButton-secondary"],
        [data-testid="stBaseButton-headerNoPadding"] {{
            background-color: {btn_bg} !important;
            color: {btn_fg} !important;
            border: 1px solid var(--magi-border) !important;
            border-radius: 8px !important;
            font-family: var(--magi-font-sans) !important;
            font-weight: 600 !important;
            opacity: 1 !important;
        }}

        .stButton > button:hover,
        .stDownloadButton > button:hover {{
            border-color: var(--magi-accent) !important;
            color: var(--magi-accent) !important;
        }}

        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"],
        [data-testid="stBaseButton-primary"] {{
            background-color: var(--magi-accent) !important;
            color: {"#ffffff" if claro else "#081018"} !important;
            border-color: var(--magi-accent) !important;
            font-weight: 700 !important;
        }}

        .magi-topbar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding: 12px 18px;
            margin-bottom: 14px;
            background: var(--magi-panel);
            border: 1px solid var(--magi-border);
            border-radius: 12px;
        }}

        .magi-topbar-name {{
            font-family: var(--magi-font-mono);
            font-weight: 700;
            letter-spacing: 0.12em;
            color: var(--magi-accent);
            font-size: 0.92rem;
        }}

        .magi-topbar-tag {{
            font-family: var(--magi-font-mono);
            color: var(--magi-muted);
            font-size: 0.76rem;
            letter-spacing: 0.06em;
            margin-left: 8px;
        }}

        .magi-pill {{
            font-family: var(--magi-font-mono);
            font-size: 0.72rem;
            font-weight: 600;
            padding: 4px 10px;
            border-radius: 999px;
            border: 1px solid var(--magi-border);
            white-space: nowrap;
        }}

        .magi-pill-ok {{
            color: var(--magi-ok);
            background: rgba(52, 211, 153, 0.10);
        }}

        .magi-pill-amber {{
            color: var(--magi-busy);
            background: rgba(217, 119, 87, 0.12);
        }}

        .magi-login-banner, .magi-empty-box {{
            background: var(--magi-panel);
            border: 1px solid var(--magi-border);
            border-radius: 14px;
            padding: 20px 22px;
            margin: 10px 0 14px;
        }}

        .magi-login-title, .magi-empty-title {{
            font-family: var(--magi-font-sans);
            font-weight: 700;
            letter-spacing: 0.08em;
            color: var(--magi-text);
            font-size: 1.2rem;
            margin-bottom: 4px;
        }}

        .magi-login-sub, .magi-empty-sub {{
            color: var(--magi-muted);
            font-size: 0.9rem;
            line-height: 1.45;
        }}

        .magi-sidebar-brand {{
            padding: 12px 14px;
            margin-bottom: 10px;
            background: var(--magi-panel);
            border: 1px solid var(--magi-border);
            border-radius: 10px;
        }}

        .magi-sidebar-title {{
            font-family: var(--magi-font-mono);
            font-weight: 700;
            letter-spacing: 0.16em;
            color: var(--magi-accent);
            font-size: 1.05rem;
        }}

        .magi-sidebar-meta {{
            font-family: var(--magi-font-mono);
            font-size: 0.72rem;
            color: var(--magi-muted);
            margin-top: 2px;
        }}

        .magi-triada-strip {{
            background: var(--magi-panel-alt);
            border: 1px solid var(--magi-border);
            border-radius: 12px;
            padding: 14px 16px;
            margin: 6px 0 14px;
        }}

        .magi-triada-strip svg {{
            width: 100% !important;
            max-width: 560px !important;
            height: auto !important;
        }}

        .magi-nodos-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
            gap: 8px;
            margin: 10px 0 4px;
        }}

        .magi-nodo-card {{
            background: var(--magi-panel-alt);
            border: 1px solid var(--magi-border);
            border-radius: 10px;
            padding: 8px 12px;
            font-family: var(--magi-font-mono);
        }}

        .magi-nodo-card.is-ok {{ border-color: var(--magi-ok); }}
        .magi-nodo-card.is-err {{ border-color: var(--magi-err); }}
        .magi-nodo-card.is-busy {{ border-color: var(--magi-busy); }}

        .magi-nodo-name {{
            font-size: 0.7rem;
            letter-spacing: 0.08em;
            color: var(--magi-muted);
        }}

        .magi-nodo-val {{
            font-size: 0.85rem;
            font-weight: 600;
            color: var(--magi-text);
            margin-top: 2px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _hex_points(cx: float, cy: float, r: float) -> str:
    return " ".join(
        f"{cx + r * math.cos(math.radians(60 * i - 30)):.1f},{cy + r * math.sin(math.radians(60 * i - 30)):.1f}"
        for i in range(6)
    )


def render_login_banner() -> None:
    logo_estados = {"BALTHASAR": "⏳", "MELCHIOR": "⏳", "CASPER": "⏳"}
    logo_svg = render_triada_svg(logo_estados, compacta=True, animada=True, modo_logo=True)
    st.markdown(
        '<div class="magi-login-banner">'
        '<div class="magi-login-title">MAGI</div>'
        '<div class="magi-login-sub" style="margin-bottom:10px;">Tríada deliberativa con arbitraje ciego NAOKO.</div>'
        f'{logo_svg}</div>',
        unsafe_allow_html=True,
    )


def render_sidebar_brand(usuario: str, es_admin: bool) -> None:
    rol = "ADMIN" if es_admin else "OPERADOR"
    u_esc = html.escape(str(usuario or "").upper())
    st.markdown(
        f'<div class="magi-sidebar-brand"><div class="magi-sidebar-title">MAGI</div>'
        f'<div class="magi-sidebar-meta">{u_esc} · {rol}</div></div>',
        unsafe_allow_html=True,
    )


def render_topbar(modo: str, usar_web: bool, tema: str) -> None:
    m_esc = html.escape(str(modo or "Directo").upper())
    web_txt = "WEB ON" if usar_web else "WEB OFF"
    web_cls = "magi-pill-ok" if usar_web else "magi-pill-amber"
    t_esc = html.escape(str(tema or "oscuro").upper())
    st.markdown(
        f'<div class="magi-topbar"><div><span class="magi-topbar-name">MAGI</span>'
        f'<span class="magi-topbar-tag">{m_esc} · {t_esc}</span></div>'
        f'<span class="magi-pill {web_cls}">{web_txt}</span></div>',
        unsafe_allow_html=True,
    )


def render_empty_chat() -> None:
    st.markdown(
        '<div class="magi-empty-box"><div class="magi-empty-title">Listo para deliberar</div>'
        '<div class="magi-empty-sub">Envía una consulta para ejecutar la tríada y la auditoría de NAOKO.</div></div>',
        unsafe_allow_html=True,
    )


def render_triada_svg(estados: dict, compacta: bool = False, animada: bool = False, modo_logo: bool = False) -> str:
    est = estados or {}
    claro = _es_claro(st.session_state.get("tema", "oscuro"))

    texto_nodo = "#0f172a" if claro else "#f1f5f9"
    fill_hex = "#ffffff" if claro else "#121822"
    ring_bg = "#f1f5f9" if claro else "#0b0f14"

    paleta = {
        "ok": ("#047857" if claro else "#34d399", "rgba(52,211,153,0.14)"),
        "err": ("#be123c" if claro else "#fb7185", "rgba(251,113,133,0.16)"),
        "busy": ("#b45309" if claro else "#d97757", "rgba(217,119,87,0.14)"),
    }

    cx, cy = 240.0, 156.0
    radio_orbita = 92.0
    radio_hex = 52.0 if modo_logo else 56.0
    nodos = [
        ("BALTHASAR", -90.0, est.get("BALTHASAR", "⏳")),
        ("MELCHIOR", 30.0, est.get("MELCHIOR", "⏳")),
        ("CASPER", 150.0, est.get("CASPER", "⏳")),
    ]

    coords = []
    for nombre, ang_deg, val in nodos:
        ang = math.radians(ang_deg)
        coords.append((nombre, cx + radio_orbita * math.cos(ang), cy + radio_orbita * math.sin(ang), val))

    # Triángulo sutil de unión entre los 3 hexágonos
    tri_pts = " ".join(f"{x:.1f},{y:.1f}" for _, x, y, _ in coords)
    conexiones = [f'<polygon points="{tri_pts}" fill="none" stroke="{"rgba(15,23,42,0.16)" if claro else "rgba(148,163,184,0.22)"}" stroke-width="1.2"/>']

    activos = 0
    hex_elems = []
    for nombre, x, y, val in coords:
        kind = "busy" if modo_logo else _clasificar_estado(val)
        stroke, glow = paleta[kind]
        if animada and kind == "busy":
            activos += 1

        size_map = {"BALTHASAR": 12.2, "MELCHIOR": 13.0, "CASPER": 14.6}
        fs = size_map.get(nombre, 13.0) * (radio_hex / 56.0)

        hex_elems.append(
            '<g>'
            f'<polygon points="{_hex_points(x, y, radio_hex + 4)}" fill="{glow}" stroke="none"/>'
            f'<polygon points="{_hex_points(x, y, radio_hex)}" fill="{fill_hex}" stroke="{stroke}" stroke-width="2.2"/>'
            f'<polygon points="{_hex_points(x, y, radio_hex - 6)}" fill="none" stroke="{stroke}" stroke-opacity="0.28" stroke-width="1"/>'
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{texto_nodo}" font-size="{fs:.1f}" font-weight="700" letter-spacing="1.2" '
            f'font-family="Space Grotesk, Inter, system-ui, sans-serif">{nombre}</text>'
            '</g>'
        )

    auditando = "auditando" in str(est.get("NAOKO", "")).lower()
    centro_activo = bool(animada and (activos > 0 or auditando))
    centro_color = "#d97757" if activos > 0 else ("#0369a1" if claro else "#7dd3fc")
    alto = 266 if (compacta or modo_logo) else 296

    centro_svg = (
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="18" fill="{ring_bg}" stroke="{centro_color}" stroke-opacity="0.35" stroke-width="1.2"/>'
        + (
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="14" fill="none" stroke="{centro_color}" stroke-width="2" stroke-dasharray="18 22">'
            f'<animateTransform attributeName="transform" type="rotate" from="0 {cx:.1f} {cy:.1f}" to="360 {cx:.1f} {cy:.1f}" dur="1.8s" repeatCount="indefinite"/></circle>'
            if centro_activo else ""
        )
        + f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" fill="{centro_color}"/>'
    )

    return (
        '<div style="display:flex;justify-content:center;width:100%;margin:2px 0 4px;">'
        f'<svg viewBox="0 0 480 296" width="540" height="{alto}" style="width:100%;max-width:540px;height:auto;overflow:visible;">'
        f'{"".join(conexiones)}'
        f'{centro_svg}'
        f'{"".join(hex_elems)}'
        '</svg></div>'
    )


def render_panel_nodos(estados: dict) -> str:
    est = estados or {}
    orden = [k for k in ("MELCHIOR", "BALTHASAR", "CASPER", "WEB", "NAOKO") if k in est] or ["MELCHIOR", "BALTHASAR", "CASPER"]

    cards = "".join(
        f'<div class="magi-nodo-card is-{_clasificar_estado(str(est.get(k, "⏳")))}">'
        f'<div class="magi-nodo-name">{html.escape(k)}</div>'
        f'<div class="magi-nodo-val">{html.escape(str(est.get(k, "⏳")))}</div></div>'
        for k in orden
    )

    hay_busy = any(_clasificar_estado(str(est.get(n, "⏳"))) == "busy" for n in ("MELCHIOR", "BALTHASAR", "CASPER") if n in est)
    auditando = "auditando" in str(est.get("NAOKO", "")).lower()
    svg = render_triada_svg(est, compacta=False, animada=(hay_busy or auditando))
    return (
        '<div class="magi-empty-box" style="padding:14px 16px;margin:4px 0 12px;">'
        f'{svg}<div class="magi-nodos-grid">{cards}</div></div>'
    )
