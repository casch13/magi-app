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

    bg_base = "#f4f6f9" if claro else "#07090d"
    bg_grid = "rgba(18, 36, 56, 0.06)" if claro else "rgba(255, 157, 0, 0.055)"
    panel_bg = "rgba(255, 255, 255, 0.88)" if claro else "rgba(12, 16, 24, 0.88)"
    panel_border = "rgba(18, 36, 56, 0.16)" if claro else "rgba(255, 157, 0, 0.28)"
    text_main = "#0f172a" if claro else "#e6edf7"
    text_muted = "#475569" if claro else "#93a4bc"
    accent_amber = "#c96a00" if claro else "#ff9d00"
    accent_cyan = "#0284c7" if claro else "#00f0d8"
    accent_crimson = "#dc2626" if claro else "#ff3b5c"
    topbar_grad = (
        "linear-gradient(90deg, rgba(201,106,0,0.14), rgba(2,132,199,0.08))"
        if claro
        else "linear-gradient(90deg, rgba(255,157,0,0.16), rgba(255,60,0,0.07) 55%, rgba(0,240,216,0.06))"
    )

    st.markdown(
        f"""
        <style>
        :root {{
            --magi-bg: {bg_base};
            --magi-panel: {panel_bg};
            --magi-border: {panel_border};
            --magi-text: {text_main};
            --magi-muted: {text_muted};
            --magi-amber: {accent_amber};
            --magi-cyan: {accent_cyan};
            --magi-red: {accent_crimson};
        }}

        .stApp {{
            background-color: var(--magi-bg);
            background-image:
                linear-gradient(to right, {bg_grid} 1px, transparent 1px),
                linear-gradient(to bottom, {bg_grid} 1px, transparent 1px);
            background-size: 36px 36px;
            color: var(--magi-text);
        }}

        [data-testid="stSidebar"] {{
            border-right: 1px solid var(--magi-border);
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
            background: rgba(0, 240, 216, 0.08);
        }}

        .magi-pill-amber {{
            color: var(--magi-amber);
            background: rgba(255, 157, 0, 0.12);
        }}

        .magi-login-banner, .magi-empty-box {{
            background: var(--magi-panel);
            border: 1px solid var(--magi-border);
            border-top: 3px solid var(--magi-amber);
            padding: 20px 22px;
            margin: 12px 0 16px;
            clip-path: polygon(0 0, calc(100% - 18px) 0, 100% 18px, 100% 100%, 18px 100%, 0 calc(100% - 18px));
        }}

        .magi-login-title, .magi-empty-title {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-weight: 800;
            letter-spacing: 0.16em;
            color: var(--magi-amber);
            font-size: 1.25rem;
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
            grid-template-columns: repeat(auto-fit, minmax(125px, 1fr));
            gap: 8px;
            margin: 8px 0 6px;
        }}

        .magi-nodo-card {{
            background: var(--magi-panel);
            border: 1px solid var(--magi-border);
            padding: 8px 10px;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        }}

        .magi-nodo-card.is-ok {{
            border-color: rgba(0, 240, 216, 0.55);
        }}

        .magi-nodo-card.is-err {{
            border-color: rgba(255, 59, 92, 0.65);
        }}

        .magi-nodo-card.is-busy {{
            border-color: rgba(255, 157, 0, 0.6);
        }}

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


def render_login_banner() -> None:
    st.markdown(
        """
        <div class="magi-login-banner">
            <div class="magi-login-title">MAGI // SYSTEM 01</div>
            <div class="magi-login-sub">
                Deliberación multi-nodo (MELCHIOR · BALTHASAR · CASPER) con arbitraje ciego NAOKO.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand(usuario: str, es_admin: bool) -> None:
    rol = "ADMIN" if es_admin else "OPERADOR"
    u_esc = html.escape(str(usuario or "").upper())
    st.markdown(
        f"""
        <div class="magi-sidebar-brand">
            <div class="magi-sidebar-title">MAGI</div>
            <div class="magi-sidebar-meta">{u_esc} // {rol}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_topbar(modo: str, usar_web: bool, tema: str) -> None:
    m_esc = html.escape(str(modo or "Directo").upper())
    web_txt = "WEB: ON" if usar_web else "WEB: OFF"
    web_cls = "magi-pill-ok" if usar_web else "magi-pill-amber"
    t_esc = html.escape(str(tema or "oscuro").upper())
    st.markdown(
        f"""
        <div class="magi-topbar">
            <div>
                <span class="magi-topbar-name">MAGI // BUS</span>
                <span class="magi-topbar-tag">MODO {m_esc} · {t_esc}</span>
            </div>
            <span class="magi-pill {web_cls}">{web_txt}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_chat() -> None:
    st.markdown(
        """
        <div class="magi-empty-box">
            <div class="magi-empty-title">TERMINAL LISTA</div>
            <div class="magi-empty-sub">
                Envía una consulta para iniciar la Etapa 1 (triada + búsqueda web independiente)
                y la Etapa 2 (auditoría ciega de NAOKO).
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _hex_points(cx: float, cy: float, r: float) -> str:
    pts = []
    for i in range(6):
        ang = math.radians(60 * i - 30)
        pts.append(f"{cx + r * math.cos(ang):.1f},{cy + r * math.sin(ang):.1f}")
    return " ".join(pts)


def render_triada_svg(estados: dict, compacta: bool = False, animada: bool = False) -> str:
    est = estados or {}
    cx, cy = 210.0, 108.0
    nodos = [
        ("MELCHIOR", 210.0, 42.0, est.get("MELCHIOR", "⏳")),
        ("BALTHASAR", 332.0, 134.0, est.get("BALTHASAR", "⏳")),
        ("CASPER", 88.0, 134.0, est.get("CASPER", "⏳")),
    ]

    paleta = {
        "ok": ("#00f0d8", "rgba(0,240,216,0.14)"),
        "err": ("#ff3b5c", "rgba(255,59,92,0.16)"),
        "busy": ("#ff9d00", "rgba(255,157,0,0.14)"),
    }

    lineas_svg = []
    pulsos_svg = []
    hex_svg = []
    nodos_activos = 0

    for idx, (nombre, x, y, val) in enumerate(nodos):
        kind = _clasificar_estado(val)
        stroke, fill = paleta[kind]
        val_limpio = html.escape(re.sub(r"\s+", " ", str(val)).strip())
        activo = bool(animada and kind == "busy")
        if activo:
            nodos_activos += 1

        path_id = f"bus_{nombre.lower()}"
        dx, dy = x - cx, y - cy
        dist = math.hypot(dx, dy) or 1.0
        # Recorta extremos para que el bus salga del anillo central y llegue al borde del hexágono.
        x0, y0 = cx + (dx / dist) * 14.0, cy + (dy / dist) * 14.0
        x1, y1 = x - (dx / dist) * 33.0, y - (dy / dist) * 33.0
        angulo_deg = math.degrees(math.atan2(dy, dx))

        dash_attr = ' stroke-dasharray="5 7" class="eva-bus-line"' if activo else ""
        opacidad = "0.62" if activo else ("0.55" if kind == "ok" else "0.35")
        lineas_svg.append(
            f'<path id="{path_id}" d="M {x0:.1f} {y0:.1f} L {x1:.1f} {y1:.1f}" '
            f'stroke="{stroke}" stroke-opacity="{opacidad}" stroke-width="{"1.8" if activo else "1.3"}" '
            f'fill="none"{dash_attr}/>'
        )

        if activo:
            dur = f"{1.15 + idx * 0.14:.2f}s"
            begin = f"{idx * 0.22:.2f}s"
            pulsos_svg.append(
                f"""
                <g filter="url(#evaGlow)">
                  <rect x="-14" y="-2.2" width="14" height="4.4" rx="2" fill="url(#evaTrail)"
                        transform="rotate({angulo_deg:.1f})"/>
                  <polygon points="6,0 -2,-4.5 0,0 -2,4.5" fill="#ff9d00"
                           transform="rotate({angulo_deg:.1f})">
                    <animateTransform attributeName="transform" type="translate"
                                      values="{x0:.1f},{y0:.1f}; {x1:.1f},{y1:.1f}"
                                      keyTimes="0;1" dur="{dur}" begin="{begin}" repeatCount="indefinite"/>
                  </polygon>
                  <circle r="3.4" fill="#ffe19c">
                    <animateMotion path="M {x0:.1f} {y0:.1f} L {x1:.1f} {y1:.1f}"
                                   dur="{dur}" begin="{begin}" repeatCount="indefinite"/>
                  </circle>
                </g>
                """
            )

        hex_svg.append(
            f"""
            <g>
              <polygon points="{_hex_points(x, y, 34)}" fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>
              <polygon points="{_hex_points(x, y, 29)}" fill="none" stroke="{stroke}" stroke-opacity="0.35" stroke-width="0.8"/>
              <text x="{x}" y="{y - 5}" text-anchor="middle" fill="{stroke}" font-size="8.5" font-weight="700" font-family="monospace">{nombre}</text>
              <text x="{x}" y="{y + 10}" text-anchor="middle" fill="#e6edf7" font-size="8.2" font-family="monospace">{val_limpio}</text>
            </g>
            """
        )

    alto = 164 if compacta else 186
    core_color = "#ff9d00" if nodos_activos > 0 else ("#00f0d8" if animada else "#93a4bc")
    core_anim = ' class="eva-core-ring"' if (animada and (nodos_activos > 0 or "auditando" in str(est.get("NAOKO", "")).lower())) else ""

    anim_css = """
    <style>
      @keyframes evaDash {
        to { stroke-dashoffset: -24; }
      }
      @keyframes evaCorePulse {
        0%, 100% { r: 6; opacity: 0.95; }
        50% { r: 11.5; opacity: 0.25; }
      }
      .eva-bus-line {
        animation: evaDash 0.95s linear infinite;
      }
      .eva-core-ring {
        animation: evaCorePulse 1.35s ease-out infinite;
      }
    </style>
    """ if animada else ""

    return f"""
    <div style="display:flex;justify-content:center;margin:4px 0 8px;">
      <svg viewBox="0 0 420 182" width="420" height="{alto}" style="max-width:100%;height:auto;overflow:visible;">
        <defs>
          <filter id="evaGlow" x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur stdDeviation="3.0" result="blur"/>
            <feMerge>
              <feMergeNode in="blur"/>
              <feMergeNode in="SourceGraphic"/>
            </feMerge>
          </filter>
          <linearGradient id="evaTrail" x1="100%" y1="0%" x2="0%" y2="0%">
            <stop offset="0%" stop-color="#ff9d00" stop-opacity="0.95"/>
            <stop offset="100%" stop-color="#ff3b5c" stop-opacity="0"/>
          </linearGradient>
        </defs>
        {anim_css}

        {"".join(lineas_svg)}

        <!-- Retícula central NERV / MAGI -->
        <circle cx="{cx}" cy="{cy}" r="14" fill="none" stroke="{core_color}" stroke-opacity="0.38" stroke-width="1"/>
        <circle cx="{cx}" cy="{cy}" r="6" fill="none" stroke="{core_color}" stroke-width="1.4"{core_anim}/>
        <path d="M{cx} {cy-20} V{cy-9} M{cx} {cy+9} V{cy+20} M{cx-20} {cy} H{cx-9} M{cx+9} {cy} H{cx+20}"
              stroke="{core_color}" stroke-opacity="0.65" stroke-width="1"/>

        {"".join(pulsos_svg)}
        {"".join(hex_svg)}
      </svg>
    </div>
    """


def render_panel_nodos(estados: dict) -> str:
    est = estados or {}
    orden = [k for k in ("MELCHIOR", "BALTHASAR", "CASPER", "WEB", "NAOKO") if k in est]
    if not orden:
        orden = ["MELCHIOR", "BALTHASAR", "CASPER"]

    cards = []
    for k in orden:
        val = str(est.get(k, "⏳"))
        kind = _clasificar_estado(val)
        cards.append(
            f"""
            <div class="magi-nodo-card is-{kind}">
                <div class="magi-nodo-name">{html.escape(k)}</div>
                <div class="magi-nodo-val">{html.escape(val)}</div>
            </div>
            """
        )

    hay_nodos_pensando = any(
        _clasificar_estado(str(est.get(n, "⏳"))) == "busy"
        for n in ("MELCHIOR", "BALTHASAR", "CASPER")
        if n in est
    )
    esta_auditando_naoko = "auditando" in str(est.get("NAOKO", "")).lower()
    svg = render_triada_svg(est, compacta=True, animada=(hay_nodos_pensando or esta_auditando_naoko))
    return f"""
    <div class="magi-empty-box" style="padding:12px 14px;margin:4px 0 10px;">
        {svg}
        <div class="magi-nodos-grid">{"".join(cards)}</div>
    </div>
    """
