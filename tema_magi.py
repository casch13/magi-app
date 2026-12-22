import html
import streamlit as st


def aplicar_tema_magi(tema="oscuro"):
    claro = (tema == "claro")
    vars_css = (
        ":root{color-scheme:light;--bg:#f4f1ea;--panel:#fbfaf7;--surf:#eae5da;--amber:#d96200;--amber-s:rgba(217,98,0,.34);"
        "--amber-f:rgba(217,98,0,.09);--amber-t:#a34300;--ok:#007a60;--ok-s:rgba(0,122,96,.32);--ok-bg:#e5f5f0;"
        "--err:#c81e32;--err-bg:#fdecef;--warn:#a86400;--txt:#18202c;--muted:#526074;--link:#006d57;"
        "--sub:rgba(24,32,44,.16);--hdr:rgba(244,241,234,.92);--side:linear-gradient(180deg,#ece8df,#f4f1ea);"
        "--u-bg:#f7f3ea;--a-bg:#fdfcf9;--inp:#fff;--h-fill:#f8f5ee;--h-str:#b5a790;--h-in:rgba(217,98,0,.38);"
        "--h-txt:#5a4a35;--h-wait:#fff1e2;--h-ok:#e4f5ef;--h-err:#fdecef;--h-frm:rgba(217,98,0,.40);"
        "--p-bg:linear-gradient(135deg,#d96200,#b44a00);--p-fg:#fff;}"
        if claro else
        ":root{color-scheme:dark;--bg:#07090d;--panel:#0d1118;--surf:#121822;--amber:#ff7a00;--amber-s:rgba(255,122,0,.28);"
        "--amber-f:rgba(255,122,0,.10);--amber-t:#ffb266;--ok:#00d8a7;--ok-s:rgba(0,216,167,.28);--ok-bg:rgba(0,216,167,.11);"
        "--err:#ff3347;--err-bg:rgba(255,51,71,.13);--warn:#f59e0b;--txt:#e6edf3;--muted:#8b9bb4;--link:#4fd1c5;"
        "--sub:rgba(139,155,180,.18);--hdr:rgba(7,9,13,.82);--side:linear-gradient(180deg,#0a0d13,#0d121a);"
        "--u-bg:#10151e;--a-bg:#0c1219;--inp:#0d121a;--h-fill:#0d121a;--h-str:rgba(255,122,0,.50);--h-in:rgba(255,122,0,.25);"
        "--h-txt:#ffb266;--h-wait:rgba(255,122,0,.12);--h-ok:rgba(0,216,167,.12);--h-err:rgba(255,51,71,.14);--h-frm:rgba(255,122,0,.30);"
        "--p-bg:linear-gradient(135deg,#ff7a00,#e06200);--p-fg:#07090d;}"
    )

    extra_modo = (
        ".stApp p,.stApp li,.stApp label,[data-testid='stWidgetLabel'] p,[data-testid='stRadio'] label div,"
        "[data-testid='stToggle'] label div,[data-testid='stCheckbox'] label span,"
        "section[data-testid='stSidebar'] p,section[data-testid='stSidebar'] label{color:var(--txt)}"
        "[data-testid='stCaptionContainer'] p{color:var(--muted)!important}"
        "header[data-testid='stHeader'] button,header[data-testid='stHeader'] svg,"
        "[data-testid='stExpandSidebarButton'] svg,[data-testid='collapsedControl'] svg{color:var(--txt)!important;fill:var(--txt)!important}"
        ".stButton>button:not([kind='primary']),.stDownloadButton>button,"
        "section[data-testid='stSidebar'] div[class*='st-key-sel_'] button:not([kind='primary']),"
        "div[class*='st-key-del_'] button{background:#fff!important;color:var(--txt)!important;border-color:var(--amber-s)!important}"
        ".stButton>button:not([kind='primary']) p,.stButton>button:not([kind='primary']) span,"
        "div[class*='st-key-del_'] button svg,div[class*='st-key-del_'] button span{color:var(--txt)!important;fill:var(--txt)!important}"
        ".stButton>button:not([kind='primary']):hover,.stDownloadButton>button:hover{background:#fff4e8!important;border-color:var(--amber)!important}"
        "div[class*='st-key-del_'] button:hover{background:var(--err-bg)!important;border-color:var(--err)!important}"
        "div[class*='st-key-del_'] button:hover svg,div[class*='st-key-del_'] button:hover span{color:var(--err)!important;fill:var(--err)!important}"
        "[data-baseweb='input'],[data-baseweb='base-input'],[data-baseweb='select']>div,input,textarea,"
        "[data-testid='stChatInput'],[data-testid='stChatInput']>div,[data-testid='stChatInput'] [data-baseweb='textarea']{background:#fff!important;color:var(--txt)!important}"
        "[data-testid='stBottom'],[data-testid='stBottom']>div,[data-testid='stBottomBlockContainer'],"
        ".stChatFloatingInputContainer{background:var(--bg)!important;background-image:none!important;border-top:1px solid var(--amber-s)!important;box-shadow:0 -4px 14px rgba(24,32,44,.06)!important}"
        "[data-testid='stChatInput'] [data-testid='stChatInputSubmitButton'] svg{fill:var(--amber)!important}"
        "[data-testid='stAlert'],[data-testid='stToast'],[data-testid='stExpanderDetails']{background:#fff7eb!important;color:var(--txt)!important}"
        "[data-testid='stDataFrame'],[data-testid='stVegaLiteChart'],[data-testid='stArrowVegaLiteChart']{filter:invert(.92) hue-rotate(180deg)}"
        if claro else
        ".stApp::before{content:'';position:fixed;inset:0;pointer-events:none;z-index:0;background:repeating-linear-gradient(to bottom,transparent 0 3px,rgba(0,0,0,.14) 4px);opacity:.35}"
        ".magi-hex-group.is-ok .magi-hex-outer{filter:drop-shadow(0 0 5px rgba(0,216,167,.30))}"
        ".magi-hex-group.is-err .magi-hex-outer{filter:drop-shadow(0 0 5px rgba(255,51,71,.34))}"
    )

    st.markdown(f"""<style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600;700&family=IBM+Plex+Sans:wght@400;500;600;700&family=Share+Tech+Mono&display=swap');
        {vars_css}
        #MainMenu,footer,[data-testid='stAppDeployButton'],[data-testid='stToolbarActions'],[data-testid='stDecoration']{{display:none!important}}
        [data-testid='stElementContainer']:has(style){{display:none!important}}
        .stApp{{background:var(--bg);background-image:radial-gradient(circle at 12% 0%,var(--amber-f),transparent 40%),linear-gradient(var(--amber-f) 1px,transparent 1px),linear-gradient(90deg,var(--amber-f) 1px,transparent 1px);background-size:100% 100%,42px 42px,42px 42px;color:var(--txt);font-family:'IBM Plex Sans',sans-serif}}
        header[data-testid='stHeader']{{background:var(--hdr)!important;backdrop-filter:blur(8px);border-bottom:1px solid var(--amber-s)}}
        .main .block-container{{padding-top:3.4rem;padding-bottom:5.4rem;max-width:1020px;position:relative;z-index:1}}
        section[data-testid='stSidebar']{{background:var(--side)!important;border-right:1px solid var(--amber-s)}}
        h1,h2,h3{{font-family:'Share Tech Mono','IBM Plex Mono',monospace!important;letter-spacing:.04em}}
        h1{{color:var(--amber)!important;text-transform:uppercase}}
        code{{font-family:'IBM Plex Mono',monospace!important;color:var(--amber-t)!important;background:var(--amber-f)!important;border:1px solid var(--amber-s);border-radius:3px;padding:.05rem .3rem!important}}
        .stButton>button,.stDownloadButton>button,[data-testid='stFormSubmitButton']>button{{border-radius:3px!important;font-family:'Share Tech Mono',monospace!important;border:1px solid var(--amber-s)!important;background:var(--surf)!important;color:var(--txt)!important}}
        .stButton>button[kind='primary'],[data-testid='stFormSubmitButton']>button[kind='primary']{{background:var(--p-bg)!important;border-color:var(--amber)!important;color:var(--p-fg)!important;font-weight:700!important}}
        .stButton>button[kind='primary'] p,.stButton>button[kind='primary'] span,[data-testid='stFormSubmitButton']>button[kind='primary'] p{{color:var(--p-fg)!important}}
        section[data-testid='stSidebar'] div[class*='st-key-sel_'] button{{justify-content:flex-start!important;text-align:left!important;font-family:'IBM Plex Sans',sans-serif!important;font-size:.83rem!important;overflow:hidden}}
        section[data-testid='stSidebar'] div[class*='st-key-sel_'] button p{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:0}}
        div[class*='st-key-del_'] button{{padding-left:.25rem!important;padding-right:.25rem!important}}
        div[class*='st-key-del_'] button:hover{{border-color:var(--err)!important;color:var(--err)!important;background:var(--err-bg)!important}}
        [data-testid='stForm']{{background:var(--panel);border:1px solid var(--amber-s);border-top:3px solid var(--amber);border-radius:3px;padding:1.3rem}}
        [data-testid='stChatMessage']{{background:var(--panel);border:1px solid var(--sub);border-radius:3px;padding:.9rem 1.05rem;margin-bottom:.8rem;gap:.75rem}}
        [data-testid='stChatMessage']:has([data-testid='stChatMessageAvatarUser']){{background:var(--u-bg);border-left:3px solid var(--amber)}}
        [data-testid='stChatMessage']:has([data-testid='stChatMessageAvatarAssistant']){{background:var(--a-bg);border-left:3px solid var(--ok)}}
        [data-testid='stChatMessageContent'] h3{{font-size:.96rem!important;color:var(--amber)!important;text-transform:uppercase;border-bottom:1px solid var(--amber-s);padding-bottom:.25rem;margin-top:1rem!important}}
        [data-testid='stChatMessageContent'] h3:first-child{{margin-top:.1rem!important;color:var(--ok)!important;border-bottom-color:var(--ok-s)}}
        [data-testid='stChatMessageContent'] a{{color:var(--link)!important}}
        [data-testid='stExpander']{{background:var(--panel);border:1px solid var(--amber-s)!important;border-radius:3px!important}}
        button[data-baseweb='tab']{{font-family:'Share Tech Mono',monospace!important}}
        button[data-baseweb='tab'][aria-selected='true']{{color:var(--amber)!important}}
        div[data-baseweb='tab-highlight']{{background:var(--amber)!important}}
        [data-testid='stChatInput']{{border-color:var(--amber-s)!important;border-radius:3px!important;background:var(--inp)!important}}
        [data-testid='stMetric']{{background:var(--panel);border:1px solid var(--amber-s);border-top:2px solid var(--amber);border-radius:3px;padding:.7rem .85rem}}
        [data-testid='stMetricValue']{{font-family:'IBM Plex Mono',monospace!important;color:var(--ok)!important}}
        .magi-sidebar-brand{{display:flex;align-items:center;gap:.6rem;border:1px solid var(--amber-s);border-left:4px solid var(--amber);background:linear-gradient(135deg,var(--amber-f),var(--panel) 75%);padding:.55rem .7rem;border-radius:2px;margin-bottom:.5rem}}
        .magi-mini-triad{{width:40px;height:36px;flex-shrink:0}}
        .magi-mini-hex{{fill:var(--h-fill);stroke:var(--amber);stroke-width:2.1}}.magi-mini-core{{fill:var(--ok)}}
        .magi-sidebar-title{{font-family:'Share Tech Mono',monospace;font-size:1.35rem;font-weight:700;letter-spacing:.16em;color:var(--amber);line-height:1}}
        .magi-sidebar-sub{{font-family:'Share Tech Mono',monospace;font-size:.62rem;letter-spacing:.09em;color:var(--muted);text-transform:uppercase;margin-top:.2rem}}
        .magi-login-hero{{text-align:center;padding:.8rem;border-bottom:1px solid var(--amber-s);margin-bottom:.6rem}}
        .magi-login-code{{font-family:'Share Tech Mono',monospace;font-size:.68rem;letter-spacing:.18em;color:var(--ok)}}
        .magi-login-title{{font-family:'Share Tech Mono',monospace;font-size:2.8rem;font-weight:700;letter-spacing:.24em;color:var(--amber);line-height:1}}
        .magi-login-sub{{font-family:'Share Tech Mono',monospace;font-size:.72rem;color:var(--muted);margin-top:.4rem}}
        .magi-topbar{{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.6rem;padding:.55rem .85rem;margin-bottom:.9rem;background:linear-gradient(90deg,var(--amber-f),var(--panel) 50%,var(--ok-bg) 100%);border:1px solid var(--amber-s);border-left:4px solid var(--amber);border-radius:2px}}
        .magi-topbar-name{{font-family:'Share Tech Mono',monospace;font-size:1.22rem;font-weight:700;letter-spacing:.18em;color:var(--amber)}}
        .magi-topbar-tag{{font-family:'Share Tech Mono',monospace;font-size:.68rem;color:var(--muted);text-transform:uppercase}}
        .magi-topbar-badges{{display:flex;flex-wrap:wrap;gap:.35rem}}
        .magi-pill{{font-family:'Share Tech Mono',monospace;font-size:.66rem;padding:.14rem .45rem;border-radius:2px;border:1px solid var(--sub);background:var(--surf);color:var(--txt)}}
        .magi-pill-amber{{border-color:var(--amber);color:var(--amber-t)}}.magi-pill-ok{{border-color:var(--ok);color:var(--ok)}}
        .magi-triad-wrap{{display:flex;flex-direction:column;align-items:center;margin:.3rem 0 .6rem}}.magi-triad-wrap.is-compact{{margin:.2rem 0 .4rem}}
        .magi-triad-svg{{width:100%;max-width:420px;height:auto;overflow:visible}}.magi-triad-wrap.is-compact .magi-triad-svg{{max-width:300px}}
        .magi-triad-frame{{stroke:var(--h-frm);stroke-width:1.4;fill:none}}.magi-triad-link{{stroke:var(--amber-s);stroke-width:1.3}}
        .magi-triad-core{{fill:var(--ok);stroke:var(--panel);stroke-width:1.2}}.magi-triad-core.is-wait{{fill:var(--amber);animation:magiPulse 1.1s infinite}}.magi-triad-core.is-err{{fill:var(--err)}}
        .magi-hex-outer{{stroke-width:2.4}}.magi-hex-inner{{fill:none;stroke-width:1.05}}.magi-hex-sep{{stroke-width:1;opacity:.6}}
        .magi-hex-kicker{{font-family:'Share Tech Mono',monospace;font-size:8.5px;letter-spacing:.14em;fill:var(--muted);text-anchor:middle}}
        .magi-hex-name{{font-family:'Share Tech Mono',monospace;font-weight:700;letter-spacing:.09em;text-anchor:middle;fill:var(--txt)}}
        .magi-hex-status{{font-family:'Share Tech Mono',monospace;font-size:10.5px;font-weight:700;text-anchor:middle}}
        .magi-hex-group.is-idle .magi-hex-outer{{fill:var(--h-fill);stroke:var(--h-str)}}.magi-hex-group.is-idle .magi-hex-inner,.magi-hex-group.is-idle .magi-hex-sep{{stroke:var(--h-in)}}.magi-hex-group.is-idle .magi-hex-status{{fill:var(--h-txt)}}
        .magi-hex-group.is-wait .magi-hex-outer{{fill:var(--h-wait);stroke:var(--amber);animation:magiHexPulse 1.15s infinite}}.magi-hex-group.is-wait .magi-hex-inner,.magi-hex-group.is-wait .magi-hex-sep{{stroke:var(--amber-s)}}.magi-hex-group.is-wait .magi-hex-status{{fill:var(--amber)}}
        .magi-hex-group.is-ok .magi-hex-outer{{fill:var(--h-ok);stroke:var(--ok)}}.magi-hex-group.is-ok .magi-hex-inner,.magi-hex-group.is-ok .magi-hex-sep{{stroke:var(--ok-s)}}.magi-hex-group.is-ok .magi-hex-status{{fill:var(--ok)}}
        .magi-hex-group.is-err .magi-hex-outer{{fill:var(--h-err);stroke:var(--err)}}.magi-hex-group.is-err .magi-hex-inner,.magi-hex-group.is-err .magi-hex-sep{{stroke:rgba(255,51,71,.42)}}.magi-hex-group.is-err .magi-hex-status{{fill:var(--err)}}
        .magi-triad-caption{{font-family:'Share Tech Mono',monospace;font-size:.68rem;letter-spacing:.14em;color:var(--muted);text-transform:uppercase}}
        .magi-web-bar{{width:100%;max-width:420px;margin-top:.4rem;padding:.34rem .6rem;font-family:'Share Tech Mono',monospace;font-size:.74rem;border-radius:2px;border:1px solid var(--sub);background:var(--panel);color:var(--muted);display:flex;align-items:center;justify-content:center;gap:.45rem}}
        .magi-dot{{width:7px;height:7px;border-radius:50%;background:var(--muted)}}
        .magi-web-bar.is-ok{{border-color:var(--ok);color:var(--ok);background:var(--ok-bg)}}.magi-web-bar.is-ok .magi-dot{{background:var(--ok)}}
        .magi-web-bar.is-warn{{border-color:var(--warn);color:var(--warn)}}.magi-web-bar.is-warn .magi-dot{{background:var(--warn)}}
        .magi-web-bar.is-wait{{border-color:var(--amber);color:var(--amber)}}.magi-web-bar.is-wait .magi-dot{{background:var(--amber);animation:magiPulse 1.1s infinite}}
        .magi-web-bar.is-err{{border-color:var(--err);color:var(--err);background:var(--err-bg)}}.magi-web-bar.is-err .magi-dot{{background:var(--err)}}
        .magi-empty-state{{text-align:center;padding:1.4rem 1rem;margin:.7rem 0 1.2rem;border:1px dashed var(--amber-s);background:var(--panel);border-radius:3px}}
        .magi-empty-title{{font-family:'Share Tech Mono',monospace;font-size:1rem;letter-spacing:.14em;color:var(--amber);margin-top:.5rem}}
        .magi-empty-sub{{font-size:.87rem;color:var(--muted);margin-top:.25rem}}
        @keyframes magiPulse{{0%,100%{{opacity:1;transform:scale(1)}}50%{{opacity:.35;transform:scale(.8)}}}}
        @keyframes magiHexPulse{{0%,100%{{fill-opacity:1;stroke-opacity:1}}50%{{fill-opacity:.45;stroke-opacity:.42}}}}
        @media (max-width:768px){{.main .block-container{{padding-top:3rem;padding-left:.7rem;padding-right:.7rem}}.magi-triad-svg{{max-width:340px}}}}
        {extra_modo}
    </style>""", unsafe_allow_html=True)


def _clasificar_estado(texto, es_web=False):
    val = str(texto or "")
    if val.startswith("IDLE:"):
        return "is-idle", val.split("IDLE:", 1)[1].strip().upper()
    if "⏳" in val:
        return "is-wait", val.replace("⏳", "").strip().upper() or ("BUSCANDO" if es_web else "ESPERANDO")
    if "✅" in val:
        t = val.replace("✅", "").strip()
        return "is-ok", f"OK · {t}" if t else "OK"
    if "🌐" in val:
        return "is-ok", val.replace("🌐", "").strip().upper()
    if "❌" in val:
        t = val.replace("❌", "").strip()
        return "is-err", f"ERR · {t}" if t else "ERROR"
    if "⏱️" in val:
        return "is-err", f"LÍMITE {val.replace('⏱️', '').strip()}"
    if "⚠️" in val:
        return "is-warn", val.replace("⚠️", "").strip().upper()
    if "⏭️" in val:
        return "is-skip", val.replace("⏭️", "").strip().upper()
    return "is-idle", val.upper()


def render_triada_svg(estados, compacta=False, mostrar_web=False, pie=None):
    geo = (
        ("BALTHASAR", 230, 82, 12, "230,12 292,47 292,117 230,152 168,117 168,47", "230,20 285,51 285,113 230,144 175,113 175,51"),
        ("CASPER", 161, 200, 13, "161,130 223,165 223,235 161,270 99,235 99,165", "161,138 216,169 216,231 161,262 106,231 106,169"),
        ("MELCHIOR", 299, 200, 12.5, "299,130 361,165 361,235 299,270 237,235 237,165", "299,138 354,169 354,231 299,262 244,231 244,169"),
    )
    clases, grupos = [], []
    for nom, cx, cy, fs, outer, inner in geo:
        cl, etq = _clasificar_estado(estados.get(nom, "IDLE:STANDBY"))
        clases.append(cl)
        grupos.append(
            f'<g class="magi-hex-group {cl}"><polygon class="magi-hex-outer" points="{outer}"/>'
            f'<polygon class="magi-hex-inner" points="{inner}"/>'
            f'<text class="magi-hex-kicker" x="{cx}" y="{cy - 17}">MAGI // NODO</text>'
            f'<text class="magi-hex-name" x="{cx}" y="{cy + 3}" font-size="{fs}">{nom}</text>'
            f'<line class="magi-hex-sep" x1="{cx - 32}" y1="{cy + 12}" x2="{cx + 32}" y2="{cy + 12}"/>'
            f'<text class="magi-hex-status" x="{cx}" y="{cy + 29}">{html.escape(etq[:14])}</text></g>'
        )
    core = "is-wait" if "is-wait" in clases else ("is-err" if "is-err" in clases else "is-ok")
    deco = (
        '<path class="magi-triad-frame" d="M 80 165 L 62 165 L 62 235 L 80 235 M 380 165 L 398 165 L 398 235 L 380 235"/>'
        '<line class="magi-triad-frame" x1="138" y1="82" x2="156" y2="82"/>'
        '<line class="magi-triad-frame" x1="304" y1="82" x2="322" y2="82"/>'
        f'<line class="magi-triad-link" x1="230" y1="152" x2="230" y2="161"/>'
        f'<circle class="magi-triad-core {core}" cx="230" cy="161" r="4.2"/>'
    )
    out = f'<div class="magi-triad-wrap{" is-compact" if compacta else ""}"><svg class="magi-triad-svg" viewBox="0 0 460 280">{deco}{"".join(grupos)}</svg>'
    if pie:
        out += f'<div class="magi-triad-caption">{html.escape(pie)}</div>'
    if mostrar_web and "WEB" in estados:
        cw, ew = _clasificar_estado(estados["WEB"], es_web=True)
        out += f'<div class="magi-web-bar {cw}"><span class="magi-dot"></span><span>WEB // {html.escape(ew)}</span></div>'
    return out + "</div>"


def render_panel_nodos(estados):
    return render_triada_svg(estados, mostrar_web=("WEB" in estados), pie="AUDITORÍA CENTRAL → NAOKO")


def render_login_banner():
    idle = {"BALTHASAR": "IDLE:STANDBY", "CASPER": "IDLE:STANDBY", "MELCHIOR": "IDLE:STANDBY"}
    st.markdown(
        '<div class="magi-login-hero"><div class="magi-login-code">NODO DE AUDITORÍA // ACCESO RESTRINGIDO</div>'
        '<div class="magi-login-title">MAGI</div>'
        '<div class="magi-login-sub">MELCHIOR &bull; BALTHASAR &bull; CASPER &rarr; NAOKO</div></div>'
        + render_triada_svg(idle, compacta=True),
        unsafe_allow_html=True
    )


def render_sidebar_brand(usuario, es_admin):
    mini = (
        '<svg class="magi-mini-triad" viewBox="0 0 64 56">'
        '<polygon class="magi-mini-hex" points="32,3 44,10 44,24 32,31 20,24 20,10"/>'
        '<polygon class="magi-mini-hex" points="18,26 30,33 30,47 18,54 6,47 6,33"/>'
        '<polygon class="magi-mini-hex" points="46,26 58,33 58,47 46,54 34,47 34,33"/>'
        '<circle class="magi-mini-core" cx="32" cy="32.5" r="2.1"/></svg>'
    )
    rol = "ADMIN" if es_admin else "OPERADOR"
    st.markdown(
        f'<div class="magi-sidebar-brand">{mini}<div>'
        f'<div class="magi-sidebar-title">MAGI</div>'
        f'<div class="magi-sidebar-sub">{rol} // {html.escape(str(usuario).upper())}</div>'
        '</div></div>',
        unsafe_allow_html=True
    )


def render_topbar(modo, usar_web, tema):
    st.markdown(
        f'<div class="magi-topbar"><div><span class="magi-topbar-name">MAGI</span> '
        f'<span class="magi-topbar-tag">// CONSENSO NEUTRO &bull; NAOKO CIEGO</span></div>'
        f'<div class="magi-topbar-badges">'
        f'<span class="magi-pill magi-pill-amber">{html.escape(str(modo).upper())}</span>'
        f'<span class="magi-pill{" magi-pill-ok" if usar_web else ""}">{"WEB INDEP." if usar_web else "SIN WEB"}</span>'
        f'<span class="magi-pill">{"CLARO" if tema == "claro" else "OSCURO"}</span>'
        '</div></div>',
        unsafe_allow_html=True
    )


def render_empty_chat():
    idle = {"BALTHASAR": "IDLE:LISTO", "CASPER": "IDLE:LISTO", "MELCHIOR": "IDLE:LISTO"}
    st.markdown(
        '<div class="magi-empty-state">'
        + render_triada_svg(idle, pie="SISTEMA EN LÍNEA // NAOKO")
        + '<div class="magi-empty-title">TERMINAL LISTA</div>'
        '<div class="magi-empty-sub">Envía una consulta para deliberar en paralelo entre MELCHIOR, BALTHASAR y CASPER.</div>'
        '</div>',
        unsafe_allow_html=True
    )
