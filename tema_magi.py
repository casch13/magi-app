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

    bg_base = "#f4f6f9" if claro else "#06080c"
    bg_grid = "rgba(15, 23, 42, 0.06)" if claro else "rgba(255, 153, 0, 0.06)"
    sidebar_bg = "#e9eef5" if claro else "#090d14"
    panel_bg = "#ffffff" if claro else "#0b0f17"
    panel_alt = "#f1f5f9" if claro else "#101622"
    panel_border = "rgba(15, 23, 42, 0.18)" if claro else "rgba(255, 153, 0, 0.32)"
    text_main = "#0f172a" if claro else "#eef4ff"
    text_muted = "#334155" if claro else "#8fa3be"
    accent_amber = "#c96a00" if claro else "#ff9900"
    accent_cyan = "#0f766e" if claro else "#00f5d4"
    accent_crimson = "#dc2626" if claro else "#ff2a55"
    btn_bg = "#dbe3ec" if claro else "#161f2e"
    btn_fg = "#0f172a" if claro else "#f1f5f9"
    btn_border = "rgba(15, 23, 42, 0.22)" if claro else "rgba(255, 153, 0, 0.4)"
    input_bg = "#ffffff" if claro else "#0d121c"
    topbar_grad = (
        "linear-gradient(90deg, rgba(201,106,0,0.14), rgba(15,118,110,0.08))"
        if claro
        else "linear-gradient(90deg, rgba(255,153,0,0.18), rgba(255,65,0,0.08) 55%, rgba(0,245,212,0.07))"
    )

    st.markdown(
        f"""
        <style>
        :root {{
            --magi-bg: {bg_base};
            --magi-sidebar: {sidebar_bg};
            --magi-panel: {panel_bg};
            --magi-panel-alt: {panel_alt};
            --magi-border: {panel_border};
            --magi-text: {text_main};
            --magi-muted: {text_muted};
            --magi-amber: {accent_amber};
            --magi-cyan: {accent_cyan};
            --magi-red: {accent_crimson};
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
            background-image:
                linear-gradient(to right, {bg_grid} 1px, transparent 1px),
                linear-gradient(to bottom, {bg_grid} 1px, transparent 1px) !important;
            background-size: 36px 36px !important;
            color: var(--magi-text) !important;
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
        }}

        [data-testid="stForm"] {{
            background-color: var(--magi-panel) !important;
            border: 1px solid var(--magi-border) !important;
            border-radius: 6px !important;
            padding: 18px 20px !important;
        }}

        [data-testid="stForm"] label,
        [data-testid="stForm"] [data-testid="stWidgetLabel"] p {{
            color: var(--magi-text) !important;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace !important;
            letter-spacing: 0.08em !important;
        }}

        [data-baseweb="input"],
        [data-baseweb="base-input"],
        .stTextInput input,
        .stTextInput input::placeholder {{
            background-color: {input_bg} !important;
            color: var(--magi-text) !important;
            border-color: {btn_border} !important;
        }}

        .stButton > button,
        .stDownloadButton > button,
        [data-testid="stBaseButton-secondary"],
        [data-testid="stBaseButton-headerNoPadding"] {{
            background-color: {btn_bg} !important;
            color: {btn_fg} !important;
            border: 1px solid {btn_border} !important;
            opacity: 1 !important;
        }}

        .stButton > button:hover,
        .stDownloadButton > button:hover {{
            border-color: var(--magi-amber) !important;
            color: var(--magi-amber) !important;
        }}

        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"],
        [data-testid="stBaseButton-primary"] {{
            background-color: var(--magi-amber) !important;
            color: #0b0f17 !important;
            border-color: var(--magi-amber) !important;
            font-weight: 700 !important;
        }}

        .magi-triada-strip {{
            background: var(--magi-panel-alt);
            border: 1px solid var(--magi-border);
            border-left: 4px solid var(--magi-amber);
            padding: 14px 16px;
            margin: 6px 0 14px;
        }}

        .magi-triada-strip svg {{
            width: 100% !important;
            max-width: 640px !important;
            height: auto !important;
        }}

        .magi-topbar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding: 10px 16px;
            margin-bottom: 14px;
            background: {topbar_grad};
            border: 1px solid var(--magi-border);
            border-left: 4px solid var(--magi-amber);
            clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 0 100%);
        }}

        .magi-topbar-name {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-weight: 800;
            letter-spacing: 0.14em;
            color: var(--magi-amber);
            font-size: 0.95rem;
        }}

        .magi-topbar-tag {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            color: var(--magi-muted);
            font-size: 0.78rem;
            letter-spacing: 0.08em;
            margin-left: 6px;
        }}

        .magi-pill {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 3px 9px;
            border-radius: 2px;
            letter-spacing: 0.08em;
            border: 1px solid currentColor;
            white-space: nowrap;
        }}

        .magi-pill-ok {{
            color: var(--magi-cyan);
            background: rgba(15, 118, 110, 0.12);
        }}

        .magi-pill-amber {{
            color: var(--magi-amber);
            background: rgba(201, 106, 0, 0.14);
        }}

        .magi-login-banner, .magi-empty-box {{
            background: var(--magi-panel);
            border: 1px solid var(--magi-border);
            border-top: 3px solid var(--magi-amber);
            padding: 18px 20px;
            margin: 10px 0 14px;
            clip-path: polygon(0 0, calc(100% - 18px) 0, 100% 18px, 100% 100%, 18px 100%, 0 calc(100% - 18px));
        }}

        .magi-login-title, .magi-empty-title {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-weight: 800;
            letter-spacing: 0.16em;
            color: var(--magi-amber);
            font-size: 1.2rem;
            margin-bottom: 6px;
        }}

        .magi-login-sub, .magi-empty-sub {{
            color: var(--magi-muted);
            font-size: 0.9rem;
            line-height: 1.45;
        }}

        .magi-sidebar-brand {{
            padding: 10px 12px;
            margin-bottom: 10px;
            background: {topbar_grad};
            border: 1px solid var(--magi-border);
            border-left: 3px solid var(--magi-amber);
        }}

        .magi-sidebar-title {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-weight: 800;
            letter-spacing: 0.16em;
            color: var(--magi-amber);
            font-size: 1.05rem;
        }}

        .magi-sidebar-meta {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.74rem;
            color: var(--magi-muted);
            margin-top: 2px;
        }}

        .magi-nodos-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
            gap: 8px;
            margin: 8px 0 4px;
        }}

        .magi-nodo-card {{
            background: var(--magi-panel-alt);
            border: 1px solid var(--magi-border);
            padding: 8px 10px;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        }}

        .magi-nodo-card.is-ok {{ border-color: rgba(15, 118, 110, 0.65); }}
        .magi-nodo-card.is-err {{ border-color: rgba(220, 38, 38, 0.7); }}
        .magi-nodo-card.is-busy {{ border-color: rgba(201, 106, 0, 0.7); }}

        .magi-nodo-name {{
            font-size: 0.72rem;
            letter-spacing: 0.1em;
            color: var(--magi-muted);
        }}

        .magi-nodo-val {{
            font-size: 0.86rem;
            font-weight: 700;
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
    logo_estados = {
        "BALTHASAR": "NODO 01",
        "CASPER": "NODO 02",
        "MELCHIOR": "NODO 03",
    }
    logo_svg = render_triada_svg(logo_estados, compacta=True, animada=True, modo_logo=True)
    st.markdown(
        '<div class="magi-login-banner">'
        '<div class="magi-login-title">MAGI // SYSTEM 01</div>'
        '<div class="magi-login-sub" style="margin-bottom:8px;">Deliberación multi-nodo con arbitraje ciego NAOKO.</div>'
        f'{logo_svg}</div>',
        unsafe_allow_html=True,
    )


def render_sidebar_brand(usuario: str, es_admin: bool) -> None:
    rol = "ADMIN" if es_admin else "OPERADOR"
    u_esc = html.escape(str(usuario or "").upper())
    st.markdown(
        f'<div class="magi-sidebar-brand"><div class="magi-sidebar-title">MAGI</div>'
        f'<div class="magi-sidebar-meta">{u_esc} // {rol}</div></div>',
        unsafe_allow_html=True,
    )


def render_topbar(modo: str, usar_web: bool, tema: str) -> None:
    m_esc = html.escape(str(modo or "Directo").upper())
    web_txt = "WEB: ON" if usar_web else "WEB: OFF"
    web_cls = "magi-pill-ok" if usar_web else "magi-pill-amber"
    t_esc = html.escape(str(tema or "oscuro").upper())
    st.markdown(
        f'<div class="magi-topbar"><div><span class="magi-topbar-name">MAGI // BUS</span>'
        f'<span class="magi-topbar-tag">MODO {m_esc} · {t_esc}</span></div>'
        f'<span class="magi-pill {web_cls}">{web_txt}</span></div>',
        unsafe_allow_html=True,
    )


def render_empty_chat() -> None:
    st.markdown(
        '<div class="magi-empty-box"><div class="magi-empty-title">TERMINAL LISTA</div>'
        '<div class="magi-empty-sub">Envía una consulta para iniciar la Etapa 1 (triada + búsqueda web independiente) '
        'y la Etapa 2 (auditoría ciega de NAOKO).</div></div>',
        unsafe_allow_html=True,
    )


def render_triada_svg(estados: dict, compacta: bool = False, animada: bool = False, modo_logo: bool = False) -> str:
    est = estados or {}
    claro = _es_claro(st.session_state.get("tema", "oscuro"))

    texto_nodo = "#0f172a" if claro else "#f4f8ff"
    label_pie = "#334155" if claro else "#9ab0c9"
    grid_hex = "rgba(15,23,42,0.08)" if claro else "rgba(255,153,0,0.09)"

    paleta = {
        "ok": ("#0f766e" if claro else "#00f5d4", "gradOk", "rgba(15,118,110,0.12)" if claro else "rgba(0,245,212,0.14)"),
        "err": ("#dc2626" if claro else "#ff2a55", "gradErr", "rgba(220,38,38,0.12)" if claro else "rgba(255,42,85,0.16)"),
        "busy": ("#c96a00" if claro else "#ff9900", "gradBusy", "rgba(201,106,0,0.12)" if claro else "rgba(255,153,0,0.16)"),
    }

    cx, cy = 240.0, 162.0
    radio_orbita = 86.0
    radio_hex = 52.0 if modo_logo else 58.0
    definiciones_nodos = [
        ("BALTHASAR", "01", -90.0, est.get("BALTHASAR", "⏳")),
        ("MELCHIOR", "03", 30.0, est.get("MELCHIOR", "⏳")),
        ("CASPER", "02", 150.0, est.get("CASPER", "⏳")),
    ]

    partes_lineas = []
    partes_pulsos = []
    partes_hex = []
    activos = 0

    for idx, (nombre, cod_nodo, ang_deg, val) in enumerate(definiciones_nodos):
        ang_rad = math.radians(ang_deg)
        x = cx + radio_orbita * math.cos(ang_rad)
        y = cy + radio_orbita * math.sin(ang_rad)

        kind = "busy" if modo_logo else _clasificar_estado(val)
        stroke, grad_id, _ = paleta[kind]
        es_busy = bool(animada and kind == "busy")
        if es_busy:
            activos += 1

        dx, dy = x - cx, y - cy
        dist = math.hypot(dx, dy) or 1.0
        x0, y0 = cx + (dx / dist) * 20.0, cy + (dy / dist) * 20.0
        x1, y1 = x - (dx / dist) * (radio_hex + 2.0), y - (dy / dist) * (radio_hex + 2.0)
        ruta = f"M {x0:.1f} {y0:.1f} L {x1:.1f} {y1:.1f}"
        angulo_deg = math.degrees(math.atan2(dy, dx))

        # Canal base + línea de bus con muescas NERV
        partes_lineas.append(
            f'<path d="{ruta}" stroke="{stroke}" stroke-opacity="0.24" stroke-width="5.5" fill="none"/>'
            f'<path d="{ruta}" stroke="{stroke}" stroke-opacity="{"0.85" if es_busy else "0.55"}" '
            f'stroke-width="1.6" {"stroke-dasharray=\"7 6\"" if es_busy else ""} fill="none">'
            + ('<animate attributeName="stroke-dashoffset" from="0" to="-26" dur="0.7s" repeatCount="indefinite"/>' if es_busy else "")
            + "</path>"
        )

        if es_busy:
            dur = 1.2 + idx * 0.14
            begin = idx * 0.32
            partes_pulsos.append(
                '<g filter="url(#nervBloom)">'
                f'<polygon points="9,0 -7,-3.5 -3,0 -7,3.5" fill="{stroke}" transform="rotate({angulo_deg:.1f})">'
                f'<animateMotion path="{ruta}" dur="{dur:.2f}s" begin="{begin:.2f}s" rotate="auto" repeatCount="indefinite"/></polygon>'
                '</g>'
            )

        escala_hex = radio_hex / 58.0
        tamanos_base = {"BALTHASAR": 13.0, "MELCHIOR": 13.8, "CASPER": 15.6}
        font_size_nombre = tamanos_base.get(nombre, 13.5) * escala_hex
        clip_id = f"clipHex_{nombre.lower()}_{'logo' if modo_logo else 'main'}"

        # Escuadras técnicas en vértices exteriores
        vx, vy = x + radio_hex * 0.78, y - radio_hex * 0.45
        partes_hex.append(
            '<g>'
            f'<defs><clipPath id="{clip_id}"><polygon points="{_hex_points(x, y, radio_hex - 5)}"/></clipPath></defs>'
            # Halo sutil exterior
            f'<polygon points="{_hex_points(x, y, radio_hex + 3.5)}" fill="none" stroke="{stroke}" stroke-opacity="0.22" stroke-width="1"/>'
            # Cuerpo con gradiente radial y retícula CRT interna
            f'<polygon points="{_hex_points(x, y, radio_hex)}" fill="url(#{grad_id})" stroke="{stroke}" stroke-width="2.4"/>'
            f'<g clip-path="url(#{clip_id})">'
            f'<line x1="{x - radio_hex}" y1="{y}" x2="{x + radio_hex}" y2="{y}" stroke="{grid_hex}" stroke-width="1"/>'
            f'<line x1="{x}" y1="{y - radio_hex}" x2="{x}" y2="{y + radio_hex}" stroke="{grid_hex}" stroke-width="1"/>'
            f'<polygon points="{_hex_points(x, y, radio_hex - 7.5)}" fill="none" stroke="{stroke}" stroke-opacity="0.42" stroke-width="1"/>'
            f'<text x="{x:.1f}" y="{y - radio_hex + 17:.1f}" text-anchor="middle" fill="{stroke}" fill-opacity="0.8" font-size="7.2" letter-spacing="1.6" font-family="monospace">MAGI-{cod_nodo}</text>'
            '</g>'
            # Nombre limpio y dominante
            f'<text x="{x:.1f}" y="{y + 2.0:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{texto_nodo}" font-size="{font_size_nombre:.1f}" font-weight="800" '
            f'letter-spacing="1.0" font-family="monospace">{nombre}</text>'
            # Micro-marca de calibración inferior
            f'<line x1="{x - 14:.1f}" y1="{y + radio_hex - 12:.1f}" x2="{x + 14:.1f}" y2="{y + radio_hex - 12:.1f}" stroke="{stroke}" stroke-opacity="0.55" stroke-width="1.2"/>'
            f'<circle cx="{vx:.1f}" cy="{vy:.1f}" r="1.6" fill="{stroke}"/>'
            '</g>'
        )

    naoko_val = str(est.get("NAOKO", "")).lower()
    auditando = "auditando" in naoko_val
    if modo_logo:
        pie_txt = "MAGI-01/02/03 // SYNC BUS"
    elif auditando:
        pie_txt = "NAOKO ARBITRAJE // CONVERGENCIA ACTIVA"
    elif activos > 0:
        pie_txt = f"NERV-BUS // {activos} NODO(S) EN DELIBERACIÓN"
    else:
        pie_txt = "MAGI SYSTEM // AUDITORÍA COMPLETA"

    core_color = "#ff9900" if activos > 0 else ("#0f766e" if claro else "#00f5d4")
    alto = 286 if (compacta or modo_logo) else 326

    return (
        '<div style="display:flex;justify-content:center;width:100%;margin:2px 0 4px;">'
        f'<svg viewBox="0 0 480 326" width="580" height="{alto}" style="width:100%;max-width:580px;height:auto;overflow:visible;">'
        '<defs>'
        '<radialGradient id="gradBusy" cx="50%" cy="45%" r="60%">'
        '<stop offset="0%" stop-color="#ff9900" stop-opacity="0.22"/>'
        '<stop offset="100%" stop-color="#0b0f17" stop-opacity="0.92"/>'
        '</radialGradient>'
        '<radialGradient id="gradOk" cx="50%" cy="45%" r="60%">'
        '<stop offset="0%" stop-color="#00f5d4" stop-opacity="0.20"/>'
        '<stop offset="100%" stop-color="#0b0f17" stop-opacity="0.92"/>'
        '</radialGradient>'
        '<radialGradient id="gradErr" cx="50%" cy="45%" r="60%">'
        '<stop offset="0%" stop-color="#ff2a55" stop-opacity="0.24"/>'
        '<stop offset="100%" stop-color="#0b0f17" stop-opacity="0.92"/>'
        '</radialGradient>'
        '<filter id="nervBloom" x="-60%" y="-60%" width="220%" height="220%">'
        '<feGaussianBlur stdDeviation="2.0" result="b"/><feMerge>'
        '<feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        '</defs>'
        # Marcos de consola NERV laterales
        '<path d="M 34 166 L 20 166 L 20 278 L 34 278" fill="none" stroke="#ff9900" stroke-opacity="0.55" stroke-width="1.4"/>'
        '<path d="M 446 166 L 460 166 L 460 278 L 446 278" fill="none" stroke="#ff9900" stroke-opacity="0.55" stroke-width="1.4"/>'
        f'{"".join(partes_lineas)}'
        # Radar / retícula central tipo Evangelion
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="22" fill="none" stroke="{core_color}" stroke-opacity="0.25" stroke-width="1" stroke-dasharray="4 5">'
        + ('<animateTransform attributeName="transform" type="rotate" from="0 240 162" to="360 240 162" dur="7s" repeatCount="indefinite"/>' if (activos > 0 or auditando) else "")
        + '</circle>'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="12" fill="#0b0f17" stroke="{core_color}" stroke-width="1.6"/>'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" fill="{core_color}"/>'
        f'{"".join(partes_pulsos)}{"".join(partes_hex)}'
        f'<text x="240" y="314" text-anchor="middle" fill="{label_pie}" font-size="9.5" letter-spacing="2.4" font-family="monospace">{html.escape(pie_txt)}</text>'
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
