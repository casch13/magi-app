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

import tema_magi

try:
    from zoneinfo import ZoneInfo
    TZ_LOCAL = ZoneInfo("America/Santiago")
except Exception:
    TZ_LOCAL = None

st.set_page_config(page_title="MAGI", page_icon="⚖️", layout="wide")

REPO_HISTORIAL = "casch13/magi-historial"
ARCHIVO_USO = "uso_sistema.json"
DIAS_SESION_DEFAULT = 7

# Tiempos y límites optimizados
TIMEOUT_INTENTO = 14.0
TIMEOUT_INTENTO_CASPER = 9.0
LIMITE_GLOBAL_NODOS = 32.0
TIMEOUT_BUSQUEDA_WEB = 7.5
TIMEOUT_BUSQUEDA_WEB_FORZADA = 10.0
MAX_FUENTES_WEB = 8
MAX_FUENTES_WEB_FORZADA = 10
MAX_TOKENS_CONCISO = 1500
MAX_TOKENS_DETALLADO = 2600

REGION_DDG = "cl-es"
IDIOMA_NOTICIAS = "es-419"
PAIS_NOTICIAS = "CL"
UA_NAVEGADOR = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
UA_WIKIPEDIA = "MAGI-DeliberationApp/1.0 (https://github.com/casch13/magi-app)"


def ahora_local():
    return datetime.now(TZ_LOCAL) if TZ_LOCAL else datetime.now()

def hora_actual():
    return ahora_local().strftime("%d/%m %H:%M")

def fecha_iso_actual():
    return ahora_local().strftime("%Y-%m-%d")

def _obtener_param(clave):
    try:
        val = st.query_params.get(clave)
        return val[0] if isinstance(val, list) else val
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


if "tema" not in st.session_state:
    st.session_state.tema = "claro" if str(_obtener_param("tema") or "").lower() == "claro" else "oscuro"

def cambiar_tema():
    nuevo = "claro" if st.session_state.tema == "oscuro" else "oscuro"
    st.session_state.tema = nuevo
    if nuevo == "claro":
        _guardar_param("tema", "claro")
    else:
        _borrar_param("tema")
    st.rerun()

tema_magi.aplicar_tema_magi(st.session_state.tema)

# --- Autenticación y sesión persistente ---
def obtener_usuarios_secrets():
    return {str(k).strip().lower(): str(v) for k, v in st.secrets.get("USUARIOS", {}).items()}

def obtener_admins():
    raw = st.secrets.get("ADMINS")
    if not raw:
        return {"admin"}
    items = raw.split(",") if isinstance(raw, str) else raw
    return {str(x).strip().lower() for x in items if str(x).strip()}

def _clave_sesion():
    s = str(st.secrets.get("SESSION_SECRET", "")).strip()
    if s:
        return s.encode("utf-8")
    return hashlib.sha256((str(st.secrets.get("GITHUB_HISTORIAL_TOKEN", "")) + ":magi-session-v1").encode()).digest()

def _huella_password(u, g):
    return hashlib.sha256(f"{u}:{g}".encode()).hexdigest()[:12]

def crear_token_sesion(u, g):
    dias = max(1, int(st.secrets.get("SESSION_DAYS", DIAS_SESION_DEFAULT)))
    raw = json.dumps({"u": u, "exp": int(time.time()) + dias * 86400, "p": _huella_password(u, str(g))}, separators=(",", ":")).encode()
    p = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_clave_sesion(), p.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{p}.{sig}"

def validar_token_sesion(tok, usuarios):
    if not tok or "." not in tok:
        return None
    try:
        p, sig = tok.rsplit(".", 1)
        if not hmac.compare_digest(sig, hmac.new(_clave_sesion(), p.encode("ascii"), hashlib.sha256).hexdigest()):
            return None
        data = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)).decode())
        u = str(data.get("u", "")).lower()
        if time.time() > int(data.get("exp", 0)) or u not in usuarios:
            return None
        return u if hmac.compare_digest(str(data.get("p", "")), _huella_password(u, str(usuarios[u]))) else None
    except Exception:
        return None

def verificar_password(ing, guard):
    guard = str(guard)
    if guard.startswith("sha256:"):
        return hmac.compare_digest(hashlib.sha256(ing.encode()).hexdigest().encode(), guard.split(":", 1)[1].strip().encode())
    return hmac.compare_digest(ing.encode(), guard.encode())

def registrar_metrica(nom, ok, t):
    m = st.session_state.setdefault("metricas_nodos", {}).setdefault(nom, {"ok": 0, "total": 0, "suma_tiempo": 0.0})
    m["total"] += 1
    m["ok"] += int(bool(ok))
    m["suma_tiempo"] += float(t)

def _ejecutar_con_timeout_real(fn, timeout_s):
    ex = ThreadPoolExecutor(max_workers=1)
    try:
        return ex.submit(fn).result(timeout=timeout_s)
    except FuturesTimeout:
        raise TimeoutError(f"Tiempo límite real de {int(timeout_s)}s excedido")
    finally:
        ex.shutdown(wait=False, cancel_futures=True)

# --- Búsqueda web independiente (DuckDuckGo + Wikipedia + Noticias RSS) ---
def _limpiar_texto_web(txt, max_len=260):
    limpio = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(txt or "")))).strip()
    return (limpio[:max_len].rsplit(" ", 1)[0].rstrip(".,;:") + "...") if len(limpio) > max_len else limpio

def _normalizar_url(url):
    try:
        p = urlparse(url.strip())
        net = p.netloc.lower().removeprefix("www.")
        path = p.path.rstrip("/")
        return f"{p.scheme.lower()}://{net}{path}" + (f"?{p.query}" if "curid=" in p.query else "")
    except Exception:
        return url.strip().lower()

def construir_consulta_busqueda(pregunta, historial=None):
    limpia = re.sub(r"\s+", " ", str(pregunta or "")).strip("¿?¡!\"' ")
    if not limpia or limpia.lower() in ("hola", "buenas", "gracias", "ok", "vale", "listo", "adios", "adiós", "chao"):
        return ""
    pistas = ("y el ", "y la ", "y los ", "y las ", "y eso", "y en ", "y si ", "profundiza", "explica mejor", "cual es mejor", "cuál es mejor")
    if (len(limpia.split()) <= 4 or limpia.lower().startswith(pistas)) and historial:
        prev = re.sub(r"\s+", " ", historial[-1].get("pregunta", "")).strip("¿?¡! ")
        if prev and prev.lower() not in limpia.lower():
            limpia = f"{prev[:65]} {limpia}"
    return limpia[:140].rsplit(" ", 1)[0].strip() if len(limpia) > 140 else limpia

class _DDGHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results, self.current, self.mode, self.tag, self.depth = [], None, None, None, 0

    def _href(self, h):
        h = html.unescape((h or "").strip())
        if not h or "ad_provider=" in h or "duckduckgo.com/y.js" in h:
            return ""
        if h.startswith("//"):
            h = "https:" + h
        if "uddg=" in h:
            qs = parse_qs(urlparse(h).query)
            if qs.get("uddg"):
                h = qs["uddg"][0]
        return h if h.startswith(("http://", "https://")) else ""

    def flush(self):
        if self.current and self.current.get("url") and self.current.get("titulo"):
            self.current["titulo"] = _limpiar_texto_web(self.current["titulo"], 160)
            self.current["snippet"] = _limpiar_texto_web(self.current["snippet"], 260)
            self.results.append(self.current)
        self.current = None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        cls = (d.get("class") or "").split()
        if tag == "a" and "result__a" in cls:
            self.flush()
            u = self._href(d.get("href", ""))
            self.current = {"titulo": "", "url": u, "snippet": "", "origen": "DuckDuckGo", "fecha": ""} if u else None
            if u:
                self.mode, self.tag, self.depth = "t", tag, 1
        elif self.mode and tag == self.tag:
            self.depth += 1
        elif "result__snippet" in cls and self.current:
            self.mode, self.tag, self.depth = "s", tag, 1

    def handle_data(self, data):
        if self.current and self.mode == "t":
            self.current["titulo"] += data
        elif self.current and self.mode == "s":
            self.current["snippet"] += data

    def handle_endtag(self, tag):
        if self.mode and tag == self.tag:
            self.depth -= 1
            if self.depth <= 0:
                if self.mode == "s":
                    self.flush()
                self.mode = None

def _buscar_ddg(q, n):
    for mod_name in ("ddgs", "duckduckgo_search"):
        try:
            DDGS = __import__(mod_name).DDGS
            with DDGS() as ddgs:
                rows = [
                    {
                        "titulo": _limpiar_texto_web(x.get("title"), 160),
                        "url": (x.get("href") or x.get("url") or "").strip(),
                        "snippet": _limpiar_texto_web(x.get("body") or x.get("snippet"), 260),
                        "origen": "DuckDuckGo",
                        "fecha": ""
                    }
                    for x in (ddgs.text(q, max_results=n) or [])
                ]
                rows = [r for r in rows if r["url"].startswith(("http://", "https://")) and r["titulo"]]
                if rows:
                    return rows, None
        except Exception:
            pass
    r = httpx.post(
        "https://html.duckduckgo.com/html/",
        data={"q": q, "kl": REGION_DDG},
        headers={"User-Agent": UA_NAVEGADOR, "Content-Type": "application/x-www-form-urlencoded"},
        timeout=5.5,
        follow_redirects=True
    )
    if r.status_code != 200 or "anomaly-modal" in r.text:
        return [], f"DDG {r.status_code}"
    p = _DDGHTMLParser()
    p.feed(r.text)
    p.close()
    p.flush()
    return p.results[:n], None

def _buscar_wiki(q, lang, n):
    r = httpx.get(
        f"https://{lang}.wikipedia.org/w/api.php",
        params={"action": "query", "list": "search", "srsearch": q, "srlimit": n, "format": "json", "utf8": 1},
        headers={"User-Agent": UA_WIKIPEDIA},
        timeout=5.5
    )
    if r.status_code != 200:
        return [], f"Wiki {lang.upper()} {r.status_code}"
    return [
        {
            "titulo": _limpiar_texto_web(i.get("title"), 140),
            "url": f"https://{lang}.wikipedia.org/?curid={i['pageid']}",
            "snippet": _limpiar_texto_web(i.get("snippet"), 260),
            "origen": f"Wikipedia {lang.upper()}",
            "fecha": str(i.get("timestamp", ""))[:10]
        }
        for i in r.json().get("query", {}).get("search", []) if i.get("pageid")
    ], None

def _buscar_news(q, n):
    r = httpx.get(
        "https://news.google.com/rss/search",
        params={"q": q, "hl": IDIOMA_NOTICIAS, "gl": PAIS_NOTICIAS, "ceid": f"{PAIS_NOTICIAS}:{IDIOMA_NOTICIAS}"},
        headers={"User-Agent": UA_NAVEGADOR},
        timeout=5.5,
        follow_redirects=True
    )
    if r.status_code != 200:
        return [], f"News {r.status_code}"
    try:
        root = ET.fromstring(r.text)
    except ET.ParseError:
        return [], "News XML"
    out = []
    for it in root.findall(".//item")[:n]:
        t = _limpiar_texto_web(it.findtext("title"), 170)
        u = (it.findtext("link") or "").strip()
        if not t or not u.startswith(("http://", "https://")):
            continue
        src = it.find("source")
        med = _limpiar_texto_web(src.text, 60) if src is not None and src.text else ""
        pub = (it.findtext("pubDate") or "").strip()
        try:
            fec = parsedate_to_datetime(pub).strftime("%d/%m/%Y") if pub else ""
        except Exception:
            fec = pub[:16]
        out.append({
            "titulo": t,
            "url": u,
            "snippet": f"Nota publicada por {med}." if med else "",
            "origen": f"Noticias ({med})" if med else "Noticias",
            "fecha": fec
        })
    return out, None

def buscar_web_independiente(pregunta, historial=None, forzar_web=False):
    t0 = time.time()
    q = construir_consulta_busqueda(pregunta, historial)
    if not q:
        return {"fuentes": [], "consulta": "", "motores_ok": [], "motores_error": [], "tiempo": 0.0, "omitida": True}
    lim = TIMEOUT_BUSQUEDA_WEB_FORZADA if forzar_web else TIMEOUT_BUSQUEDA_WEB
    max_f = MAX_FUENTES_WEB_FORZADA if forzar_web else MAX_FUENTES_WEB
    buckets, ok, err = {}, [], []
    ex = ThreadPoolExecutor(max_workers=4)
    try:
        tasks = {
            ex.submit(_buscar_ddg, q, 5 if forzar_web else 4): "DDG",
            ex.submit(_buscar_wiki, q, "es", 2): "Wiki ES",
            ex.submit(_buscar_news, q, 3 if forzar_web else 2): "Noticias",
        }
        if forzar_web:
            tasks[ex.submit(_buscar_wiki, q, "en", 2)] = "Wiki EN"
        try:
            for fut in as_completed(tasks, timeout=lim):
                m = tasks[fut]
                try:
                    rows, e = fut.result()
                    if rows:
                        buckets[m] = rows
                        ok.append(m)
                    elif e:
                        err.append(e)
                except Exception as ex_e:
                    err.append(f"{m}:{str(ex_e)[:60]}")
        except FuturesTimeout:
            err.append("Timeout web")
    finally:
        ex.shutdown(wait=False, cancel_futures=True)

    finales, vistas, cnt = [], set(), {}
    for i in range(max((len(v) for v in buckets.values()), default=0)):
        for m in ("DDG", "Wiki ES", "Noticias", "Wiki EN"):
            if i < len(buckets.get(m, [])):
                it = buckets[m][i]
                un = _normalizar_url(it["url"])
                dom = urlparse(un).netloc.lower().removeprefix("www.")
                k = f"news:{it['origen'].lower()}" if "news.google.com" in dom else dom
                if un not in vistas and cnt.get(k, 0) < (1 if k.startswith("news:") else 2):
                    vistas.add(un)
                    cnt[k] = cnt.get(k, 0) + 1
                    finales.append(it)
                    if len(finales) >= max_f:
                        break
        if len(finales) >= max_f:
            break
    return {"fuentes": finales, "consulta": q, "motores_ok": ok, "motores_error": err, "tiempo": round(time.time() - t0, 1), "omitida": False}

# --- GitHub sync y telemetría ---
def _hdr_gh():
    return {
        "Authorization": f"Bearer {st.secrets['GITHUB_HISTORIAL_TOKEN']}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

def _leer_json_gh(name):
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/{name}"
    try:
        r = httpx.get(url, headers={**_hdr_gh(), "Cache-Control": "no-cache"}, params={"_ts": int(time.time() * 1000)}, timeout=10.0)
        if r.status_code == 404:
            return {}, None, None
        if r.status_code != 200:
            return {}, None, f"HTTP {r.status_code}"
        d = r.json()
        txt = base64.b64decode(d["content"]).decode() if d.get("content") else "{}"
        dat = json.loads(txt)
        return (dat if isinstance(dat, dict) else {}), d.get("sha"), None
    except Exception as e:
        return {}, None, str(e)

def cargar_historial_github(u):
    datos, _, err = _leer_json_gh(f"historial_{u}.json")
    return datos, err

def listar_usuarios_gh():
    try:
        r = httpx.get(f"https://api.github.com/repos/{REPO_HISTORIAL}/contents", headers={**_hdr_gh(), "Cache-Control": "no-cache"}, timeout=10.0)
        if r.status_code != 200:
            return [], f"HTTP {r.status_code}"
        return sorted({i["name"][10:-5] for i in r.json() if i.get("type") == "file" and i["name"].startswith("historial_") and i["name"].endswith(".json")}), None
    except Exception as e:
        return [], str(e)

def fusionar_chats(rem, loc, id_del=None, id_edit=None):
    out = {k: v for k, v in (rem or {}).items() if k != id_del}
    for k, v in (loc or {}).items():
        if k == id_del:
            continue
        if k not in out or k == id_edit:
            out[k] = v
        elif float(v.get("actualizado_ts", 0)) > float(out[k].get("actualizado_ts", 0)) or len(v.get("mensajes", [])) >= len(out[k].get("mensajes", [])):
            out[k] = v
    return out

def guardar_historial_github(u, chats, id_eliminado=None, id_editado=None):
    fn = f"historial_{u}.json"
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/{fn}"
    for i in range(3):
        try:
            rem, sha, err = _leer_json_gh(fn)
            if err and sha is None:
                return chats, err
            merged = fusionar_chats(rem, chats, id_eliminado, id_editado)
            payload = {
                "message": f"Sync {u} ({hora_actual()})",
                "content": base64.b64encode(json.dumps(merged, ensure_ascii=False, indent=2).encode()).decode()
            }
            if sha:
                payload["sha"] = sha
            rp = httpx.put(url, headers={**_hdr_gh(), "Cache-Control": "no-cache"}, json=payload, timeout=15.0)
            if rp.status_code in (200, 201):
                return merged, None
            if rp.status_code == 409:
                time.sleep(0.4)
                continue
            return chats, f"HTTP {rp.status_code}"
        except Exception as e:
            if i == 2:
                return chats, str(e)
            time.sleep(0.4)
    return chats, "Conflicto 409"

def registrar_evento_uso(usuario, ev):
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/{ARCHIVO_USO}"
    for _ in range(3):
        try:
            cur, sha, _ = _leer_json_gh(ARCHIVO_USO)
            rec = cur.setdefault("usuarios", {}).setdefault(usuario, {
                "total_logins": 0, "ultimo_login": "", "ultima_actividad": "", "ultima_actividad_ts": 0,
                "consultas": 0, "consenso_3_3": 0, "consultas_web": 0, "fuentes_web_total": 0,
                "reauditorias": 0, "reintentos": 0, "chats_eliminados": 0, "nodos": {}, "modelos": {}, "por_dia": {}
            })
            ts, now, t = time.time(), hora_actual(), ev.get("tipo")
            if t == "login":
                rec["total_logins"] += 1
                rec["ultimo_login"] = now
            elif t == "consulta":
                rec["consultas"] += 1
                rec["consenso_3_3"] += int(bool(ev.get("consenso_3_3")))
                if ev.get("web_activa"):
                    rec["consultas_web"] += 1
                    rec["fuentes_web_total"] += int(ev.get("fuentes_web", 0))
                rec["por_dia"][fecha_iso_actual()] = rec["por_dia"].get(fecha_iso_actual(), 0) + 1
                for nom, info in (ev.get("nodos") or {}).items():
                    nd = rec["nodos"].setdefault(nom, {"ok": 0, "total": 0, "suma_tiempo": 0.0})
                    nd["total"] += 1
                    nd["ok"] += int(bool(info.get("ok")))
                    nd["suma_tiempo"] = round(nd["suma_tiempo"] + float(info.get("tiempo", 0)), 2)
                    md = rec["modelos"].setdefault(str(info.get("modelo") or "desconocido"), {"ok": 0, "error": 0})
                    md["ok" if info.get("ok") else "error"] += 1
            elif t == "reauditoria":
                rec["reauditorias"] += 1
                rec["fuentes_web_total"] += int(ev.get("fuentes_web", 0))
            elif t == "reintento":
                rec["reintentos"] += 1
            elif t == "chat_eliminado":
                rec["chats_eliminados"] += 1
            rec["ultima_actividad"] = now
            rec["ultima_actividad_ts"] = ts
            payload = {
                "message": f"Uso {usuario}:{t}",
                "content": base64.b64encode(json.dumps(cur, ensure_ascii=False, indent=2).encode()).decode()
            }
            if sha:
                payload["sha"] = sha
            rp = httpx.put(url, headers={**_hdr_gh(), "Cache-Control": "no-cache"}, json=payload, timeout=12.0)
            if rp.status_code in (200, 201):
                return
            if rp.status_code == 409:
                time.sleep(0.35)
        except Exception:
            return

def inicializar_chats_usuario(usuario):
    chats, err = cargar_historial_github(usuario)
    if err:
        st.toast(f"Sync: {err}", icon="⚠️")
    if not chats:
        chats = {str(uuid.uuid4()): {"titulo": "Nueva conversación", "fecha": hora_actual(), "actualizado_ts": time.time(), "mensajes": []}}
    st.session_state.chats = chats
    st.session_state.chat_actual = list(chats.keys())[-1]

# --- Panel Admin ---
def mostrar_panel_admin(usuarios_validos, admins):
    st.markdown(
        '<div class="magi-topbar"><div><span class="magi-topbar-name">MAGI // ADMIN</span> '
        '<span class="magi-topbar-tag">TELEMETRÍA</span></div>'
        '<span class="magi-pill magi-pill-amber">ELEVADO</span></div>',
        unsafe_allow_html=True
    )
    c1, c2 = st.columns([4, 1])
    if c2.button("Actualizar", use_container_width=True, type="primary"):
        st.session_state.pop("admin_cache", None)
        st.rerun()
    if "admin_cache" not in st.session_state:
        with st.spinner("Cargando métricas..."):
            uso, _, _ = _leer_json_gh(ARCHIVO_USO)
            repo_u, _ = listar_usuarios_gh()
            hists = {u: cargar_historial_github(u)[0] for u in repo_u}
            st.session_state.admin_cache = {
                "users": sorted(set(usuarios_validos) | set(repo_u) | set((uso.get("usuarios") or {}))),
                "uso": uso.get("usuarios") or {},
                "hists": hists,
                "at": hora_actual()
            }
    cache = st.session_state.admin_cache
    c1.caption(f"Actualizado: **{cache['at']}**")
    filas, por_dia, modelos = [], {}, {}
    for u in cache["users"]:
        tel = cache["uso"].get(u) or {}
        hs = cache["hists"].get(u) or {}
        hc = sum(len(d.get("mensajes") or []) for d in hs.values() if isinstance(d, dict))
        cons = max(int(tel.get("consultas") or 0), hc)
        for dk, dv in (tel.get("por_dia") or {}).items():
            por_dia[dk] = por_dia.get(dk, 0) + int(dv)
        for mk, mv in (tel.get("modelos") or {}).items():
            m = modelos.setdefault(mk, {"OK": 0, "Error": 0})
            m["OK"] += int(mv.get("ok", 0))
            m["Error"] += int(mv.get("error", 0))
        filas.append({
            "Usuario": u,
            "Rol": "Admin" if u in admins else "Usuario",
            "Chats": len(hs),
            "Consultas": cons,
            "Logins": int(tel.get("total_logins") or 0),
            "Web": int(tel.get("consultas_web") or 0),
            "Fuentes": int(tel.get("fuentes_web_total") or 0),
            "Última": tel.get("ultima_actividad") or "—"
        })
    k1, k2, k3 = st.columns(3)
    k1.metric("Usuarios", len(filas))
    k2.metric("Chats", sum(f["Chats"] for f in filas))
    k3.metric("Consultas", sum(f["Consultas"] for f in filas))
    st.dataframe(filas, use_container_width=True, hide_index=True)
    if filas:
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
        st.download_button("Descargar CSV", buf.getvalue(), f"MAGI_uso_{fecha_iso_actual()}.csv", "text/csv", use_container_width=True)
    if por_dia:
        st.subheader("Consultas por día")
        st.bar_chart(dict(sorted(por_dia.items())))
    if modelos:
        st.subheader("Modelos")
        st.dataframe([{"Modelo": k, **v} for k, v in modelos.items()], use_container_width=True, hide_index=True)

# --- Login y sesión ---
usuarios_validos = obtener_usuarios_secrets()
admins = obtener_admins()
st.session_state.setdefault("usuario_actual", None)

if not st.session_state.usuario_actual:
    tok = _obtener_param("sesion")
    if tok:
        u_ok = validar_token_sesion(tok, usuarios_validos)
        if u_ok:
            st.session_state.usuario_actual = u_ok
            st.session_state.es_admin = u_ok in admins
            st.session_state.vista_actual = "admin" if (_obtener_param("vista") == "admin" and u_ok in admins) else "chat"
            inicializar_chats_usuario(u_ok)
        else:
            _borrar_param("sesion")
            _borrar_param("vista")

if not st.session_state.usuario_actual:
    _, col, _ = st.columns([1, 1.5, 1])
    with col:
        if st.button("Modo oscuro" if st.session_state.tema == "claro" else "Modo claro", key="btn_tema_login"):
            cambiar_tema()
        tema_magi.render_login_banner()
        with st.form("login"):
            u_in = st.text_input("USUARIO").strip().lower()
            p_in = st.text_input("CONTRASEÑA", type="password")
            if st.form_submit_button("ACCEDER A MAGI", type="primary", use_container_width=True):
                if u_in in usuarios_validos and verificar_password(p_in, usuarios_validos[u_in]):
                    st.session_state.usuario_actual = u_in
                    st.session_state.es_admin = u_in in admins
                    st.session_state.vista_actual = "chat"
                    _guardar_param("sesion", crear_token_sesion(u_in, usuarios_validos[u_in]))
                    _borrar_param("vista")
                    inicializar_chats_usuario(u_in)
                    registrar_evento_uso(u_in, {"tipo": "login"})
                    st.rerun()
                else:
                    st.error("Credenciales inválidas.")
    st.stop()

usuario = st.session_state.usuario_actual
es_admin = usuario in admins
st.session_state.setdefault("vista_actual", "chat")
if st.session_state.vista_actual == "admin" and not es_admin:
    st.session_state.vista_actual = "chat"
if "chats" not in st.session_state or not st.session_state.chats:
    inicializar_chats_usuario(usuario)
if "chat_actual" not in st.session_state or st.session_state.chat_actual not in st.session_state.chats:
    st.session_state.chat_actual = list(st.session_state.chats.keys())[-1]
st.session_state.setdefault("reintentar_texto", None)
st.session_state.setdefault("casper_offset", 0)

# --- Barra lateral ---
with st.sidebar:
    tema_magi.render_sidebar_brand(usuario, es_admin)
    if es_admin:
        v1, v2 = st.columns(2)
        if v1.button("Chat", use_container_width=True, type="primary" if st.session_state.vista_actual == "chat" else "secondary"):
            st.session_state.vista_actual = "chat"
            _borrar_param("vista")
            st.rerun()
        if v2.button("Admin", use_container_width=True, type="primary" if st.session_state.vista_actual == "admin" else "secondary"):
            st.session_state.vista_actual = "admin"
            st.session_state.pop("admin_cache", None)
            _guardar_param("vista", "admin")
            st.rerun()
    s1, s2 = st.columns(2)
    if s1.button("Sync", use_container_width=True):
        inicializar_chats_usuario(usuario)
        st.toast("Sincronizado", icon="✅")
        st.rerun()
    if s2.button("Salir", use_container_width=True):
        _borrar_param("sesion")
        _borrar_param("vista")
        for k in ("usuario_actual", "es_admin", "vista_actual", "chats", "chat_actual", "reintentar_texto", "metricas_nodos", "casper_offset", "admin_cache"):
            st.session_state.pop(k, None)
        st.rerun()
    if st.button("Nueva consulta", type="primary", use_container_width=True):
        nid = str(uuid.uuid4())
        st.session_state.chats[nid] = {"titulo": "Nueva conversación", "fecha": hora_actual(), "actualizado_ts": time.time(), "mensajes": []}
        st.session_state.chat_actual = nid
        st.session_state.vista_actual = "chat"
        st.rerun()
    st.divider()
    modo_profundidad = st.radio("Modo de respuesta:", ["Conciso", "Detallado"], index=0, horizontal=True)
    usar_web = st.toggle("Búsqueda web independiente", value=True)
    if st.button("Cambiar a modo claro" if st.session_state.tema == "oscuro" else "Cambiar a modo oscuro", use_container_width=True):
        cambiar_tema()
    chat_act = st.session_state.chats[st.session_state.chat_actual]
    if chat_act["mensajes"]:
        md = "\n".join([f"# {chat_act['titulo']}\n"] + [f"## {m['pregunta']}\n{m['veredicto']}\n" for m in chat_act["mensajes"]])
        st.download_button("Exportar (.md)", md, f"MAGI_{chat_act['titulo'][:18]}.md", "text/markdown", use_container_width=True)
    if st.session_state.get("metricas_nodos"):
        with st.expander("Salud de nodos"):
            for nom in ("MELCHIOR", "BALTHASAR", "CASPER"):
                m = st.session_state.metricas_nodos.get(nom)
                if m and m["total"]:
                    st.caption(f"**{nom}**: {round(m['ok'] / m['total'] * 100)}% • ~{round(m['suma_tiempo'] / m['total'], 1)}s")
    st.divider()
    st.caption("HISTORIAL SINCRONIZADO")
    for cid, dat in list(st.session_state.chats.items())[::-1]:
        c_ch, c_dl = st.columns([7, 2], gap="small", vertical_alignment="center")
        es_sel = (cid == st.session_state.chat_actual and st.session_state.vista_actual == "chat")
        if c_ch.button(dat["titulo"], key=f"sel_{cid}", use_container_width=True, type="
