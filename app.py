import base64
import hashlib
import hmac
import json
import random
import re
import time
import uuid
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeout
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
MAX_TOKENS_CONCISO = 1500
MAX_TOKENS_DETALLADO = 2600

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
        enfoque_m = m.get("enfoque", "MAGI")
        lineas.append(f"## Consulta {i}{fecha_m} (Enfoque: {enfoque_m})\n**Usuario:** {m['pregunta']}\n")
        lineas.append(f"### Veredicto de NAOKO\n{m['veredicto']}\n")
        lineas.append("---\n")
    return "\n".join(lineas)

# 2. Barra lateral: Usuario, sincronización, modos, métricas e historial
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
    modo_enfoque = st.radio(
        "Enfoque de deliberación:",
        ["Neutro", "MAGI"],
        index=1,
        horizontal=True,
        help=(
            "Neutro: los 3 nodos reciben la misma instrucción objetiva (veredicto sobrio y directo). "
            "MAGI: perfiles científico, práctico y crítico con rúbrica compensada (veredicto más natural y matizado)."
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

# 3. Perfiles de razonamiento con formato estrictamente unificado
REGLA_FORMATO = (
    " REGLAS ESTRICTAS DE FORMATO: "
    "1) PROHIBIDO saludar, presentarte o decir 'Hola, soy...'. "
    "2) PROHIBIDO usar títulos grandes (# o ##). Usa solo negritas para subtítulos. "
    "3) Usa exactamente esta estructura: "
    "**Respuesta directa:** (2 a 3 líneas máximo) | "
    "**Puntos clave:** (viñetas cortas y concretas) | "
    "**Matiz crítico:** (1 o 2 líneas con el dato o advertencia más importante)."
)

PERFIL_NEUTRO = (
    "Responde en español de manera neutral, objetiva, precisa y bien fundamentada, "
    "sin adoptar ningún personaje ni sesgo de estilo." + REGLA_FORMATO
)
PERFIL_MELCHIOR = "Eres MELCHIOR. Responde en español con enfoque científico, técnico y riguroso." + REGLA_FORMATO
PERFIL_BALTHASAR = "Eres BALTHASAR. Responde en español con enfoque práctico, estructurado y protector." + REGLA_FORMATO
PERFIL_CASPER = "Eres CASPER. Responde en español con enfoque crítico, detectando matices y excepciones." + REGLA_FORMATO

def obtener_perfil(nombre_nodo, enfoque):
    if enfoque == "Neutro":
        return PERFIL_NEUTRO
    mapa = {
        "MELCHIOR": PERFIL_MELCHIOR,
        "BALTHASAR": PERFIL_BALTHASAR,
        "CASPER": PERFIL_CASPER
    }
    return mapa.get(nombre_nodo, PERFIL_NEUTRO)

def armar_mensajes(perfil, historial, pregunta_actual, modo):
    extra_modo = " Sé muy breve y ve directo al grano." if modo == "Conciso" else " Desarrolla con buen nivel de detalle técnico."
    mensajes = [{"role": "system", "content": perfil + extra_modo}]
    for m in historial[-4:]:
        mensajes.append({"role": "user", "content": m["pregunta"]})
        mensajes.append({"role": "assistant", "content": m["veredicto"]})
    mensajes.append({"role": "user", "content": pregunta_actual})
    return mensajes

def _extraer_error_corto(e):
    texto = str(e).replace("\n", " ")
    texto = re.sub(r"\b(MELCHIOR|BALTHASAR|CASPER)\b", "nodo", texto, flags=re.IGNORECASE)
    return texto[:140]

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
def consultar_melchior(groq_key, historial, pregunta, modo, enfoque):
    inicio = time.time()
    modelos_intento = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    max_tok = _max_tokens_por_modo(modo)
    perfil = obtener_perfil("MELCHIOR", enfoque)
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
                    messages=armar_mensajes(perfil, historial, pregunta, modo),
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

def consultar_balthasar(groq_key, openrouter_key, historial, pregunta, modelos_groq, modo, enfoque):
    inicio = time.time()
    max_tok = _max_tokens_por_modo(modo)
    perfil = obtener_perfil("BALTHASAR", enfoque)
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
                    messages=armar_mensajes(perfil, historial, pregunta, modo),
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

def consultar_casper(groq_key, openrouter_key, historial, pregunta, modelos_or, modelo_respaldo_groq, modo, enfoque, offset=0):
    inicio = time.time()
    max_tok = _max_tokens_por_modo(modo)
    perfil = obtener_perfil("CASPER", enfoque)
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
                    messages=armar_mensajes(perfil, historial, pregunta, modo),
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

# 5. Función del Juez (NAOKO / Gemini) a ciegas, con historial, enfoque alternable y fuentes web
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

def _extraer_fuentes(res):
    fuentes = []
    consultas = []
    vistos = set()
    try:
        candidates = getattr(res, "candidates", None) or []
        if not candidates:
            return fuentes, consultas
        gm = getattr(candidates[0], "grounding_metadata", None)
        if not gm:
            return fuentes, consultas
        consultas = list(getattr(gm, "web_search_queries", None) or [])
        for ch in (getattr(gm, "grounding_chunks", None) or []):
            web = getattr(ch, "web", None)
            if not web:
                continue
            uri = getattr(web, "uri", None)
            title = getattr(web, "title", None) or uri
            if uri and uri not in vistos:
                vistos.add(uri)
                fuentes.append({"titulo": title, "url": uri})
    except Exception:
        pass
    return fuentes, consultas

def arbitrar_naoko(pregunta, r_m, r_b, r_c, modo, enfoque="MAGI", historial=None, forzar_web=False):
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

    instruccion_ext = (
        "Mantén el veredicto breve, escaneable y directo."
        if modo == "Conciso"
        else "Entrega un veredicto completo, bien fundamentado y detallado."
    )
    regla_web = (
        "OBLIGATORIO: Ejecuta al menos una búsqueda en Google Search antes de redactar el veredicto para verificar los datos principales."
        if forzar_web
        else (
            "VERIFICACIÓN PREVENTIVA: Usa Google Search no solo cuando haya contradicciones, "
            "sino también si la consulta involucra datos actuales, precios, leyes, normas, versiones de software, "
            "estadísticas o fechas —incluso si las tres respuestas coinciden—."
        )
    )

    if enfoque == "Neutro":
        temperatura = 0.0
        regla_enfoque = (
            "Criterio y tono (Modo Neutro): evalúa con rigor estrictamente factual y analítico. "
            "Redacta el veredicto en un tono sobrio, directo, neutral e impersonal, sin otorgar ventaja por estilo ni extensión."
        )
    else:
        temperatura = 0.25
        regla_enfoque = (
            "Criterio y tono (Modo MAGI - compensación de imparcialidad): las tres propuestas pueden adoptar ángulos "
            "distintos (técnico, práctico o crítico); una advertencia, excepción o matiz práctico/humano tiene exactamente "
            "el mismo peso de auditoría que una explicación técnica o formal. Redacta el veredicto final con tono claro, "
            "natural, fluido y cercano, sin perder precisión factual ni sonar robótico."
        )

    system_prompt = f"""Eres NAOKO, un núcleo árbitro imparcial e integrador.
Evalúas tres respuestas anónimas (RESPUESTA A, RESPUESTA B y RESPUESTA C) sin conocer su origen.
Rúbrica de objetividad:
1) Prioriza exactitud factual, lógica interna y vigencia por sobre extensión, tono seguro, tablas o estilo.
2) No asumas que la mayoría tiene la razón si existe evidencia verificable en contrario.
3) {regla_enfoque}
4) {regla_web}
5) No inventes datos sin respaldo de las respuestas o de la búsqueda web. Si todas comparten un error evidente contradicho por búsqueda o hechos establecidos, corrígelo indicando 'Corrección verificada por NAOKO'.
6) Al citar cada propuesta usa exactamente RESPUESTA A, RESPUESTA B o RESPUESTA C, sin el artículo "la" (ej. "ausencia de RESPUESTA A").
7) {instruccion_ext}

Entrega tu veredicto usando exactamente estas 3 secciones:
### 🎯 Respuesta Única Veraz
(Respuesta definitiva, clara y precisa).

### 🔍 Auditoría y Contradicciones
(Coincidencias reales, contradicciones, errores detectados o fallos técnicos de RESPUESTA A, RESPUESTA B y RESPUESTA C).

### 📊 Nivel de Consenso
(Indica Unanimidad 3/3, Mayoría 2/3 o Conflicto, aclarando si alguna unidad tuvo fallo técnico)."""

    prompt_usuario = f"{contexto_hist}CONSULTA ACTUAL:\n{pregunta}\n\n{bloques}"

    config_web = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=temperatura,
        tools=[types.Tool(google_search=types.GoogleSearch())]
    )
    config_sin_web = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=temperatura
    )

    ultimo_error = None
    error_web = ""

    for intento in range(2):
        try:
            res = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt_usuario,
                config=config_web
            )
            if not res.text:
                raise ValueError("NAOKO devolvió una respuesta vacía")
            fuentes, consultas = _extraer_fuentes(res)
            return {
                "texto": _restaurar_nombres(res.text, mapa_ciego),
                "fuentes": fuentes,
                "consultas_web": consultas,
                "mapa_ciego": mapa_ciego,
                "web_activa": True,
                "error_web": ""
            }
        except Exception as e:
            ultimo_error = e
            error_web = _extraer_error_corto(e)
            es_temporal = any(k in error_web.lower() for k in ("503", "429", "timeout", "unavailable", "connection", "vacía"))
            if intento == 0 and es_temporal:
                time.sleep(1.5)
                continue
            break

    if forzar_web:
        raise ultimo_error

    for intento in range(2):
        try:
            res = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt_usuario,
                config=config_sin_web
            )
            if not res.text:
                raise ValueError("NAOKO devolvió una respuesta vacía")
            return {
                "texto": _restaurar_nombres(res.text, mapa_ciego),
                "fuentes": [],
                "consultas_web": [],
                "mapa_ciego": mapa_ciego,
                "web_activa": False,
                "error_web": error_web
            }
        except Exception as e2:
            ultimo_error = e2
            if intento == 0:
                time.sleep(1.5)
    raise ultimo_error

# Registro en pestañas limpias + fuentes verificadas
def mostrar_registro_deliberacion(turno):
    fuentes = turno.get("fuentes") or []
    consultas = turno.get("consultas_web") or []
    if fuentes:
        with st.expander(f"🌐 Fuentes verificadas por NAOKO ({len(fuentes)})"):
            if consultas:
                st.caption("Búsquedas: " + " • ".join(f"`{q}`" for q in consultas))
            for f in fuentes:
                st.markdown(f"- [{f['titulo']}]({f['url']})")
    elif turno.get("web_activa") is False:
        detalle_web = f" — motivo: `{turno['error_web']}`" if turno.get("error_web") else ""
        st.caption(f"⚠️ Esta auditoría se ejecutó sin búsqueda web activa{detalle_web}.")

    m, b, c = turno["melchior"], turno["balthasar"], turno["casper"]
    etq_m = f"MELCHIOR {'✅' if m['ok'] else '❌'} {m['tiempo']}s"
    etq_b = f"BALTHASAR {'✅' if b['ok'] else '❌'} {b['tiempo']}s"
    etq_c = f"CASPER {'✅' if c['ok'] else '❌'} {c['tiempo']}s"

    enfoque_nodos = turno.get("enfoque", "MAGI")
    enfoque_juez = turno.get("enfoque_juez", enfoque_nodos)
    etq_n_m = "Enfoque neutro" if enfoque_nodos == "Neutro" else "Enfoque científico"
    etq_n_b = "Enfoque neutro" if enfoque_nodos == "Neutro" else "Enfoque práctico"
    etq_n_c = "Enfoque neutro" if enfoque_nodos == "Neutro" else "Enfoque crítico"

    with st.expander(f"📂 Registro de Deliberación ({etq_m} | {etq_b} | {etq_c})"):
        mapa = turno.get("mapa_ciego")
        meta = f"Enfoque nodos: **{enfoque_nodos}** • Rúbrica NAOKO: **{enfoque_juez}**"
        if mapa:
            leyenda = " • ".join(f"**{k}** → {v}" for k, v in sorted(mapa.items()))
            meta += f" • Orden ciego: {leyenda}"
        st.caption(meta)
        tab1, tab2, tab3 = st.tabs([etq_m, etq_b, etq_c])
        with tab1:
            st.caption(f"Motor: `{m['modelo']}` • {etq_n_m}")
            if m.get("detalle_intentos") and len(m["detalle_intentos"]) > 1:
                st.caption("Intentos: " + " → ".join(m["detalle_intentos"]))
            st.markdown(m["texto"])
        with tab2:
            st.caption(f"Motor: `{b['modelo']}` • {etq_n_b}")
            if b.get("detalle_intentos") and len(b["detalle_intentos"]) > 1:
                st.caption("Intentos: " + " → ".join(b["detalle_intentos"]))
            st.markdown(b["texto"])
        with tab3:
            st.caption(f"Motor: `{c['modelo']}` • {etq_n_c}")
            if c.get("detalle_intentos") and len(c["detalle_intentos"]) > 1:
                st.caption("Intentos: " + " → ".join(c["detalle_intentos"]))
            st.markdown(c["texto"])

# 6. Interfaz principal del chat activo
chat_id = st.session_state.chat_actual
chat_activo = st.session_state.chats[chat_id]
resumen_nodos = (
    "MELCHIOR • BALTHASAR • CASPER (Prompts neutros)"
    if modo_enfoque == "Neutro"
    else "MELCHIOR (Científico) • BALTHASAR (Práctico) • CASPER (Crítico)"
)
st.caption(f"{resumen_nodos} → Juez: NAOKO (Ciego + Web) • **{modo_profundidad}** • **{modo_enfoque}**")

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
                with st.spinner(f"NAOKO está re-evaluando (modo {modo_enfoque}) con búsqueda web obligatoria..."):
                    try:
                        res_n = arbitrar_naoko(
                            turno["pregunta"],
                            turno["melchior"],
                            turno["balthasar"],
                            turno["casper"],
                            modo_profundidad,
                            enfoque=modo_enfoque,
                            historial=chat_activo["mensajes"][:idx],
                            forzar_web=True
                        )
                        turno["veredicto"] = res_n["texto"]
                        turno["fuentes"] = res_n["fuentes"]
                        turno["consultas_web"] = res_n["consultas_web"]
                        turno["mapa_ciego"] = res_n["mapa_ciego"]
                        turno["web_activa"] = res_n["web_activa"]
                        turno["error_web"] = res_n.get("error_web", "")
                        turno["enfoque_juez"] = modo_enfoque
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
        estado_box.info(" • ".join(f"**{k}**: {v}" for k, v in estados.items()))

        resultados = {}
        limite_total = time.time() + LIMITE_GLOBAL_NODOS
        executor = ThreadPoolExecutor(max_workers=3)
        try:
            mapa_futuros = {
                executor.submit(consultar_melchior, groq_key, historial_copia, pregunta, modo_profundidad, modo_enfoque): ("MELCHIOR", "openai/gpt-oss-120b"),
                executor.submit(consultar_balthasar, groq_key, openrouter_key, historial_copia, pregunta, modelos_b, modo_profundidad, modo_enfoque): ("BALTHASAR", modelo_b_principal),
                executor.submit(consultar_casper, groq_key, openrouter_key, historial_copia, pregunta, modelos_c, modelo_respaldo_groq, modo_profundidad, modo_enfoque, casper_offset): ("CASPER", modelos_c[0]),
            }
            restante = max(0.1, limite_total - time.time())
            try:
                for futuro in as_completed(mapa_futuros, timeout=restante):
                    nombre, modelo_def = mapa_futuros[futuro]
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
                    estado_box.info(" • ".join(f"**{k}**: {v}" for k, v in estados.items()))
            except FuturesTimeout:
                pass

            for _, (nombre, modelo_def) in mapa_futuros.items():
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
            estado_box.info(" • ".join(f"**{k}**: {v}" for k, v in estados.items()))
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        r_melchior = resultados["MELCHIOR"]
        r_balthasar = resultados["BALTHASAR"]
        r_casper = resultados["CASPER"]

        if not r_casper["ok"] or "respaldo Groq" in r_casper.get("modelo", ""):
            st.session_state.casper_offset = casper_offset + 1

        for nombre, res in (("MELCHIOR", r_melchior), ("BALTHASAR", r_balthasar), ("CASPER", r_casper)):
            registrar_metrica(nombre, res["ok"], res["tiempo"])

        with st.spinner(f"NAOKO está auditando a ciegas (modo {modo_enfoque}) y verificando datos..."):
            try:
                res_n = arbitrar_naoko(
                    pregunta, r_melchior, r_balthasar, r_casper,
                    modo_profundidad, enfoque=modo_enfoque,
                    historial=historial_copia, forzar_web=False
                )
                veredicto_txt = res_n["texto"]
                fuentes = res_n["fuentes"]
                consultas_web = res_n["consultas_web"]
                mapa_ciego = res_n["mapa_ciego"]
                web_activa = res_n["web_activa"]
                error_web = res_n.get("error_web", "")
            except Exception as e:
                veredicto_txt = f"❌ **Error en NAOKO (Gemini):** {e}"
                fuentes = []
                consultas_web = []
                mapa_ciego = {}
                web_activa = False
                error_web = _extraer_error_corto(e)

        nuevo_turno = {
            "fecha": hora_actual(),
            "pregunta": pregunta,
            "veredicto": veredicto_txt,
            "modo": modo_profundidad,
            "enfoque": modo_enfoque,
            "enfoque_juez": modo_enfoque,
            "fuentes": fuentes,
            "consultas_web": consultas_web,
            "mapa_ciego": mapa_ciego,
            "web_activa": web_activa,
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
        st.session_state.chats = chats_sync
        if err_save:
            st.toast(err_save, icon="⚠️")

        st.rerun()
