import base64
import hashlib
import hmac
import html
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

REPO_HISTORIAL = "casch13/magi-historial"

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

def hora_actual():
    ahora = datetime.now(TZ_LOCAL) if TZ_LOCAL else datetime.now()
    return ahora.strftime("%d/%m %H:%M")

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

# --- Funciones de sincronización con GitHub (Historial en la nube) ---
def _headers_github():
    return {
        "Authorization": f"Bearer {st.secrets['GITHUB_HISTORIAL_TOKEN']}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

def cargar_historial_github(usuario):
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/historial_{usuario}.json"
    headers = {**_headers_github(), "Cache-Control": "no-cache"}
    try:
        r = httpx.get(url, headers=headers, timeout=10.0)
        if r.status_code == 200:
            contenido_b64 = r.json().get("content", "")
            datos = json.loads(base64.b64decode(contenido_b64).decode("utf-8"))
            if isinstance(datos, dict) and datos:
                return datos, None
        elif r.status_code == 404:
            return {}, None
        else:
            return {}, f"Error al leer historial (HTTP {r.status_code})"
    except Exception as e:
        return {}, f"Error de conexión al leer historial: {e}"
    return {}, None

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
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/historial_{usuario}.json"
    headers = {**_headers_github(), "Cache-Control": "no-cache"}
    for intento in range(3):
        try:
            sha = None
            remoto = {}
            r_get = httpx.get(url, headers=headers, timeout=10.0)
            if r_get.status_code == 200:
                data_get = r_get.json()
                sha = data_get.get("sha")
                try:
                    contenido_rem = base64.b64decode(data_get.get("content", "")).decode("utf-8")
                    remoto = json.loads(contenido_rem)
                except Exception:
                    remoto = {}
            elif r_get.status_code != 404:
                return chats, f"Error al verificar historial antes de guardar (HTTP {r_get.status_code})"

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

# 1. Control de acceso con Usuario y Contraseña (funciona con Enter o botón)
if "usuario_actual" not in st.session_state:
    st.session_state.usuario_actual = None

if not st.session_state.usuario_actual:
    st.title("⚖️ MAGI")
    st.caption("Acceso restringido • Inicia sesión para cargar tu historial sincronizado")
    with st.form("form_login"):
        usuario_in = st.text_input("Usuario:").strip().lower()
        password_in = st.text_input("Contraseña:", type="password")
        entrar = st.form_submit_button("Iniciar sesión", type="primary")
        if entrar:
            usuarios_validos = {k.lower(): str(v) for k, v in st.secrets["USUARIOS"].items()}
            if usuario_in in usuarios_validos and verificar_password(password_in, usuarios_validos[usuario_in]):
                st.session_state.usuario_actual = usuario_in
                with st.spinner("Cargando historial sincronizado..."):
                    inicializar_chats_usuario(usuario_in)
                st.rerun()
            else:
                st.error("Usuario o contraseña incorrectos.")
    st.stop()

usuario = st.session_state.usuario_actual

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

# 2. Barra lateral: Usuario, sincronización, controles, métricas e historial
with st.sidebar:
    st.title("⚖️ MAGI")
    st.caption(f"👤 Sesión: **{usuario}**")

    col_sync, col_out = st.columns(2)
    with col_sync:
        if st.button("🔄 Sincronizar", use_container_width=True, help="Recargar historial desde la nube"):
            inicializar_chats_usuario(usuario)
            st.toast("Historial sincronizado", icon="✅")
            st.rerun()
    with col_out:
        if st.button("🚪 Salir", use_container_width=True):
            for clave in ("usuario_actual", "chats", "chat_actual", "reintentar_texto", "metricas_nodos", "casper_offset"):
                st.session_state.pop(clave, None)
            st.rerun()

    if st.button("➕ Nueva conversación", use_container_width=True, type="primary"):
        crear_nuevo_chat()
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
        "🌐 Búsqueda web independiente",
        value=True,
        help=(
            "Consulta DuckDuckGo, Wikipedia y Noticias en paralelo con los 3 nodos, "
            "sin depender de la cuota de Google Search de Gemini."
        )
    )

    chat_para_exportar = st.session_state.chats[st.session_state.chat_actual]
    if chat_para_exportar["mensajes"]:
        st.download_button(
            label="📥 Exportar chat (.md)",
            data=exportar_chat_md(chat_para_exportar),
            file_name=f"MAGI_{chat_para_exportar['titulo'][:20].replace(' ', '_')}.md",
            mime="text/markdown",
            use_container_width=True
        )

    if st.session_state.get("metricas_nodos"):
        with st.expander("📊 Salud de nodos (sesión)"):
            for nom in ("MELCHIOR", "BALTHASAR", "CASPER"):
                m = st.session_state.metricas_nodos.get(nom)
                if m and m["total"] > 0:
                    pct = round((m["ok"] / m["total"]) * 100)
                    prom = round(m["suma_tiempo"] / m["total"], 1)
                    st.caption(f"**{nom}**: {pct}% OK ({m['ok']}/{m['total']}) • ~{prom}s")

    st.divider()
    st.caption("Historial sincronizado")

    for cid, datos in list(st.session_state.chats.items())[::-1]:
        col_chat, col_del = st.columns([7, 2], gap="small", vertical_alignment="center")
        es_actual = (cid == st.session_state.chat_actual)
        fecha_tag = datos.get("fecha", "")
        etiqueta = f"💬 {datos['titulo']}"
        with col_chat:
            if st.button(
                etiqueta,
                key=f"sel_{cid}",
                use_container_width=True,
                type="secondary" if not es_actual else "primary",
                help=f"Creado: {fecha_tag}" if fecha_tag else None
            ):
                st.session_state.chat_actual = cid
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

    st.markdown(
        """
        <style>
        div[class*="st-key-del_"] button {
            padding-left: 0.25rem !important;
            padding-right: 0.25rem !important;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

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

# Registro en pestañas limpias + fuentes verificadas
def mostrar_registro_deliberacion(turno):
    fuentes = turno.get("fuentes") or []
    consultas = turno.get("consultas_web") or []
    motores_ok = turno.get("motores_web_ok") or []
    motores_err = turno.get("motores_web_error") or []

    if fuentes:
        with st.expander(f"🌐 Fuentes web consultadas ({len(fuentes)})"):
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

    m, b, c = turno["melchior"], turno["balthasar"], turno["casper"]
    etq_m = f"MELCHIOR {'✅' if m['ok'] else '❌'} {m['tiempo']}s"
    etq_b = f"BALTHASAR {'✅' if b['ok'] else '❌'} {b['tiempo']}s"
    etq_c = f"CASPER {'✅' if c['ok'] else '❌'} {c['tiempo']}s"

    with st.expander(f"📂 Registro de Deliberación ({etq_m} | {etq_b} | {etq_c})"):
        mapa = turno.get("mapa_ciego")
        if mapa:
            leyenda = " • ".join(f"**{k}** → {v}" for k, v in sorted(mapa.items()))
            st.caption(f"Orden ciego evaluado por NAOKO: {leyenda}")
        tab1, tab2, tab3 = st.tabs([etq_m, etq_b, etq_c])
        with tab1:
            st.caption(f"Motor: `{m['modelo']}`")
            if m.get("detalle_intentos") and len(m["detalle_intentos"]) > 1:
                st.caption("Intentos: " + " → ".join(m["detalle_intentos"]))
            st.markdown(m["texto"])
        with tab2:
            st.caption(f"Motor: `{b['modelo']}`")
            if b.get("detalle_intentos") and len(b["detalle_intentos"]) > 1:
                st.caption("Intentos: " + " → ".join(b["detalle_intentos"]))
            st.markdown(b["texto"])
        with tab3:
            st.caption(f"Motor: `{c['modelo']}`")
            if c.get("detalle_intentos") and len(c["detalle_intentos"]) > 1:
                st.caption("Intentos: " + " → ".join(c["detalle_intentos"]))
            st.markdown(c["texto"])

# 6. Interfaz principal del chat activo
chat_id = st.session_state.chat_actual
chat_activo = st.session_state.chats[chat_id]
etq_web_cabecera = "Web indep." if usar_web else "Sin web"
st.caption(f"MELCHIOR • BALTHASAR • CASPER → Juez: NAOKO (Ciego + {etq_web_cabecera}) • **{modo_profundidad}**")

for idx, turno in enumerate(chat_activo["mensajes"]):
    with st.chat_message("user"):
        if turno.get("fecha"):
            st.caption(turno["fecha"])
        st.markdown(turno["pregunta"])
    with st.chat_message("assistant", avatar="⚖️"):
        st.markdown(turno["veredicto"])
        mostrar_registro_deliberacion(turno)

        if idx == len(chat_activo["mensajes"]) - 1:
            hubo_fallo = not (turno["melchior"]["ok"] and turno["balthasar"]["ok"] and turno["casper"]["ok"])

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
                            turno["melchior"],
                            turno["balthasar"],
                            turno["casper"],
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
                        st.session_state.chats = chats_sync
                        if err_save:
                            st.toast(err_save, icon="⚠️")
                        st.rerun()
                    except Exception as e:
                        st.error(f"No se pudo completar la re-auditoría web (se conservó el veredicto anterior): {e}")

            if hubo_fallo:
                col_b1, col_b2 = st.columns(2)
                with col_b1:
                    if st.button("🔄 Reintentar consulta para buscar 3/3", key=f"retry_{idx}", use_container_width=True):
                        st.session_state.reintentar_texto = turno["pregunta"]
                        chat_activo["mensajes"].pop()
                        chat_activo["actualizado_ts"] = time.time()
                        chats_sync, err_save = guardar_historial_github(
                            usuario, st.session_state.chats, id_editado=chat_id
                        )
                        st.session_state.chats = chats_sync
                        if err_save:
                            st.toast(err_save, icon="⚠️")
                        st.rerun()
                with col_b2:
                    if st.button("🌐 Re-auditar con web forzada", key=f"reaudit_{idx}", use_container_width=True):
                        ejecutar_reauditoria()
            else:
                if st.button("🌐 Re-auditar con web forzada", key=f"reaudit_{idx}", use_container_width=True):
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
        estado_box.info(" • ".join(f"**{k}**: {v}" for k, v in estados.items()))

        resultados = {}
        datos_web = None
        limite_total = time.time() + LIMITE_GLOBAL_NODOS
        executor = Thread
