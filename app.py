import base64
import json
import time
import uuid
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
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

def hora_actual():
    ahora = datetime.now(TZ_LOCAL) if TZ_LOCAL else datetime.now()
    return ahora.strftime("%d/%m %H:%M")

# --- Funciones de sincronización con GitHub (Historial en la nube) ---
def _headers_github():
    return {
        "Authorization": f"Bearer {st.secrets['GITHUB_HISTORIAL_TOKEN']}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

def cargar_historial_github(usuario):
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/historial_{usuario}.json"
    try:
        r = httpx.get(url, headers=_headers_github(), timeout=10.0)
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

def guardar_historial_github(usuario, chats):
    url = f"https://api.github.com/repos/{REPO_HISTORIAL}/contents/historial_{usuario}.json"
    headers = _headers_github()
    try:
        # Obtiene el SHA actual si el archivo ya existe (evita conflictos entre dispositivos)
        sha = None
        r_get = httpx.get(url, headers=headers, timeout=10.0)
        if r_get.status_code == 200:
            sha = r_get.json().get("sha")

        contenido_str = json.dumps(chats, ensure_ascii=False, indent=2)
        contenido_b64 = base64.b64encode(contenido_str.encode("utf-8")).decode("utf-8")

        payload = {
            "message": f"Sync historial {usuario} ({hora_actual()})",
            "content": contenido_b64
        }
        if sha:
            payload["sha"] = sha

        r_put = httpx.put(url, headers=headers, json=payload, timeout=15.0)
        if r_put.status_code not in (200, 201):
            return f"No se pudo guardar en GitHub (HTTP {r_put.status_code})"
        return None
    except Exception as e:
        return f"Error al sincronizar historial: {e}"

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
            usuarios_validos = {k.lower(): v for k, v in st.secrets["USUARIOS"].items()}
            if usuario_in in usuarios_validos and usuarios_validos[usuario_in] == password_in:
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

if "reintentar_texto" not in st.session_state:
    st.session_state.reintentar_texto = None

def crear_nuevo_chat():
    nuevo_id = str(uuid.uuid4())
    st.session_state.chats[nuevo_id] = {
        "titulo": "Nueva conversación",
        "fecha": hora_actual(),
        "mensajes": []
    }
    st.session_state.chat_actual = nuevo_id

def exportar_chat_md(chat):
    lineas = [f"# MAGI - {chat['titulo']} ({chat.get('fecha', '')})\n"]
    for i, m in enumerate(chat["mensajes"], 1):
        fecha_m = f" [{m.get('fecha', '')}]" if m.get("fecha") else ""
        lineas.append(f"## Consulta {i}{fecha_m}\n**Usuario:** {m['pregunta']}\n")
        lineas.append(f"### Veredicto de NAOKO\n{m['veredicto']}\n")
        lineas.append("---\n")
    return "\n".join(lineas)

# 2. Barra lateral: Usuario, sincronización, modo e historial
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
            for clave in ("usuario_actual", "chats", "chat_actual", "reintentar_texto"):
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

    chat_para_exportar = st.session_state.chats[st.session_state.chat_actual]
    if chat_para_exportar["mensajes"]:
        st.download_button(
            label="📥 Exportar chat (.md)",
            data=exportar_chat_md(chat_para_exportar),
            file_name=f"MAGI_{chat_para_exportar['titulo'][:20].replace(' ', '_')}.md",
            mime="text/markdown",
            use_container_width=True
        )

    st.divider()
    st.caption("Historial sincronizado")

    for cid, datos in list(st.session_state.chats.items())[::-1]:
        col_chat, col_del = st.columns([5, 1])
        es_actual = (cid == st.session_state.chat_actual)
        fecha_tag = f" ({datos['fecha']})" if datos.get("fecha") else ""
        etiqueta = f"💬 {datos['titulo']}"
        with col_chat:
            if st.button(
                etiqueta,
                key=f"sel_{cid}",
                use_container_width=True,
                type="secondary" if not es_actual else "primary",
                help=f"Creado: {fecha_tag.strip(' ()')}"
            ):
                st.session_state.chat_actual = cid
                st.rerun()
        with col_del:
            if len(st.session_state.chats) > 1:
                if st.button("🗑️", key=f"del_{cid}", help="Eliminar chat"):
                    del st.session_state.chats[cid]
                    if st.session_state.chat_actual == cid:
                        st.session_state.chat_actual = list(st.session_state.chats.keys())[-1]
                    err_save = guardar_historial_github(usuario, st.session_state.chats)
                    if err_save:
                        st.toast(err_save, icon="⚠️")
                    st.rerun()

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

PERFIL_MELCHIOR = "Eres MELCHIOR. Responde en español con enfoque científico, técnico y riguroso." + REGLA_FORMATO
PERFIL_BALTHASAR = "Eres BALTHASAR. Responde en español con enfoque práctico, estructurado y protector." + REGLA_FORMATO
PERFIL_CASPER = "Eres CASPER. Responde en español con enfoque crítico, detectando matices y excepciones." + REGLA_FORMATO

def armar_mensajes(perfil, historial, pregunta_actual, modo):
    extra_modo = " Sé muy breve y ve directo al grano." if modo == "Conciso" else " Desarrolla con buen nivel de detalle técnico."
    mensajes = [{"role": "system", "content": perfil + extra_modo}]
    for m in historial[-4:]:
        mensajes.append({"role": "user", "content": m["pregunta"]})
        mensajes.append({"role": "assistant", "content": m["veredicto"]})
    mensajes.append({"role": "user", "content": pregunta_actual})
    return mensajes

def obtener_modelo_balthasar():
    if "modelo_balthasar" not in st.session_state:
        try:
            client = OpenAI(
                api_key=st.secrets["GROQ_API_KEY"],
                base_url="https://api.groq.com/openai/v1",
                timeout=10.0,
                max_retries=0
            )
            modelos = client.models.list().data
            ignorar = ("whisper", "tts", "guard", "playai", "orpheus", "safeguard", "compound", "gpt-oss")
            candidatos = [m.id for m in modelos if not any(x in m.id.lower() for x in ignorar)]
            st.session_state.modelo_balthasar = candidatos[0] if candidatos else "llama-3.3-70b-versatile"
        except Exception:
            st.session_state.modelo_balthasar = "llama-3.3-70b-versatile"
    return st.session_state.modelo_balthasar

# 4. Funciones de los 3 nodos (Timeout 15s + 1 reintento + medición de tiempo)
def consultar_melchior(historial, pregunta, modo):
    inicio = time.time()
    ultimo_error = ""
    for intento in range(2):
        try:
            client = OpenAI(
                api_key=st.secrets["GROQ_API_KEY"],
                base_url="https://api.groq.com/openai/v1",
                timeout=15.0,
                max_retries=0
            )
            res = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=armar_mensajes(PERFIL_MELCHIOR, historial, pregunta, modo)
            )
            return {
                "texto": res.choices[0].message.content,
                "ok": True,
                "tiempo": round(time.time() - inicio, 1),
                "modelo": "openai/gpt-oss-120b"
            }
        except Exception as e:
            ultimo_error = str(e)
            if intento == 0:
                time.sleep(1)
    return {
        "texto": f"[ERROR EN MELCHIOR tras 2 intentos: {ultimo_error}]",
        "ok": False,
        "tiempo": round(time.time() - inicio, 1),
        "modelo": "openai/gpt-oss-120b"
    }

def consultar_balthasar(historial, pregunta, modelo_elegido, modo):
    inicio = time.time()
    ultimo_error = ""
    for intento in range(2):
        try:
            client = OpenAI(
                api_key=st.secrets["GROQ_API_KEY"],
                base_url="https://api.groq.com/openai/v1",
                timeout=15.0,
                max_retries=0
            )
            res = client.chat.completions.create(
                model=modelo_elegido,
                messages=armar_mensajes(PERFIL_BALTHASAR, historial, pregunta, modo)
            )
            return {
                "texto": res.choices[0].message.content,
                "ok": True,
                "tiempo": round(time.time() - inicio, 1),
                "modelo": modelo_elegido
            }
        except Exception as e:
            ultimo_error = str(e)
            if intento == 0:
                time.sleep(1)
    return {
        "texto": f"[ERROR EN BALTHASAR tras 2 intentos: {ultimo_error}]",
        "ok": False,
        "tiempo": round(time.time() - inicio, 1),
        "modelo": modelo_elegido
    }

def consultar_casper(historial, pregunta, modo):
    inicio = time.time()
    ultimo_error = ""
    for intento in range(2):
        try:
            client = OpenAI(
                api_key=st.secrets["OPENROUTER_API_KEY"],
                base_url="https://openrouter.ai/api/v1",
                timeout=15.0,
                max_retries=0
            )
            res = client.chat.completions.create(
                model="openrouter/free",
                messages=armar_mensajes(PERFIL_CASPER, historial, pregunta, modo)
            )
            return {
                "texto": res.choices[0].message.content,
                "ok": True,
                "tiempo": round(time.time() - inicio, 1),
                "modelo": "openrouter/free"
            }
        except Exception as e:
            ultimo_error = str(e)
            if intento == 0:
                time.sleep(1)
    return {
        "texto": f"[ERROR EN CASPER tras 2 intentos: {ultimo_error}]",
        "ok": False,
        "tiempo": round(time.time() - inicio, 1),
        "modelo": "openrouter/free"
    }

# 5. Función del Juez (NAOKO / Gemini) con búsqueda web y reintentos
def arbitrar_naoko(pregunta, r_m, r_b, r_c, modo):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    instruccion_ext = (
        "Mantén el veredicto breve, escaneable y directo."
        if modo == "Conciso"
        else "Entrega un veredicto completo, bien fundamentado y detallado."
    )
    prompt_juez = f"""
    Eres NAOKO, el núcleo auditor e integrador de MAGI.
    Tu trabajo es analizar 3 respuestas independientes a una misma consulta, detectar contradicciones o alucinaciones y entregar una única respuesta veraz.
    Cuando menciones a los nodos, llámalos exactamente MELCHIOR, BALTHASAR y CASPER (sin números).
    Si hay contradicciones en datos factuales o actuales, usa Google Search para verificar quién tiene la razón.
    {instruccion_ext}

    CONSULTA ORIGINAL:
    {pregunta}

    --- RESPUESTA MELCHIOR (Científico) ---
    {r_m['texto']}

    --- RESPUESTA BALTHASAR (Práctico) ---
    {r_b['texto']}

    --- RESPUESTA CASPER (Crítico) ---
    {r_c['texto']}

    Entrega tu veredicto usando exactamente estas 3 secciones:
    ### 🎯 Respuesta Única Veraz
    (Redacta la respuesta definitiva, clara y precisa integrando lo mejor de los nodos confiables).

    ### 🔍 Auditoría y Contradicciones
    (Resume brevemente en qué coincidieron y señala exactamente dónde hubo contradicciones o errores, indicando qué unidad falló).

    ### 📊 Nivel de Consenso
    (Indica si hubo Unanimidad 3/3, Mayoría 2/3 o Conflicto, y si algún nodo dio error técnico).
    """
    ultimo_error = None
    for intento in range(2):
        try:
            res = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt_juez,
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_search=types.GoogleSearch())]
                )
            )
            return res.text
        except Exception as e:
            ultimo_error = e
            try:
                res = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt_juez
                )
                return res.text
            except Exception as e2:
                ultimo_error = e2
                time.sleep(2)
    raise ultimo_error

# Registro en pestañas limpias
def mostrar_registro_deliberacion(turno):
    m, b, c = turno["melchior"], turno["balthasar"], turno["casper"]
    etq_m = f"MELCHIOR {'✅' if m['ok'] else '❌'} {m['tiempo']}s"
    etq_b = f"BALTHASAR {'✅' if b['ok'] else '❌'} {b['tiempo']}s"
    etq_c = f"CASPER {'✅' if c['ok'] else '❌'} {c['tiempo']}s"

    with st.expander(f"📂 Registro de Deliberación ({etq_m} | {etq_b} | {etq_c})"):
        tab1, tab2, tab3 = st.tabs([etq_m, etq_b, etq_c])
        with tab1:
            st.caption(f"Motor: `{m['modelo']}` • Enfoque científico")
            st.markdown(m["texto"])
        with tab2:
            st.caption(f"Motor: `{b['modelo']}` • Enfoque práctico")
            st.markdown(b["texto"])
        with tab3:
            st.caption(f"Motor: `{c['modelo']}` • Enfoque crítico")
            st.markdown(c["texto"])

# 6. Interfaz principal del chat activo
chat_activo = st.session_state.chats[st.session_state.chat_actual]
st.caption(f"MELCHIOR (Científico) • BALTHASAR (Práctico) • CASPER (Crítico) → Juez: NAOKO (Gemini + Web) • Modo: **{modo_profundidad}**")

for idx, turno in enumerate(chat_activo["mensajes"]):
    with st.chat_message("user"):
        if turno.get("fecha"):
            st.caption(turno["fecha"])
        st.markdown(turno["pregunta"])
    with st.chat_message("assistant", avatar="⚖️"):
        st.markdown(turno["veredicto"])
        mostrar_registro_deliberacion(turno)

        hubo_fallo = not (turno["melchior"]["ok"] and turno["balthasar"]["ok"] and turno["casper"]["ok"])
        if hubo_fallo and idx == len(chat_activo["mensajes"]) - 1:
            if st.button("🔄 Reintentar consulta para buscar 3/3", key=f"retry_{idx}"):
                st.session_state.reintentar_texto = turno["pregunta"]
                chat_activo["mensajes"].pop()
                guardar_historial_github(usuario, st.session_state.chats)
                st.rerun()

# Entrada de chat
pregunta_usuario = st.chat_input("Escribe tu consulta para MAGI...")
pregunta = st.session_state.reintentar_texto or pregunta_usuario
if st.session_state.reintentar_texto:
    st.session_state.reintentar_texto = None

if pregunta:
    if len(chat_activo["mensajes"]) == 0:
        chat_activo["titulo"] = pregunta[:28] + ("..." if len(pregunta) > 28 else "")
        chat_activo["fecha"] = hora_actual()

    modelo_b = obtener_modelo_balthasar()

    with st.chat_message("user"):
        st.caption(hora_actual())
        st.markdown(pregunta)

    with st.chat_message("assistant", avatar="⚖️"):
        with st.spinner("Consultando a MELCHIOR, BALTHASAR y CASPER en paralelo..."):
            with ThreadPoolExecutor() as executor:
                f1 = executor.submit(consultar_melchior, chat_activo["mensajes"], pregunta, modo_profundidad)
                f2 = executor.submit(consultar_balthasar, chat_activo["mensajes"], pregunta, modelo_b, modo_profundidad)
                f3 = executor.submit(consultar_casper, chat_activo["mensajes"], pregunta, modo_profundidad)

                r_melchior = f1.result()
                r_balthasar = f2.result()
                r_casper = f3.result()

        with st.spinner("NAOKO está auditando las respuestas y verificando datos..."):
            try:
                veredicto = arbitrar_naoko(pregunta, r_melchior, r_balthasar, r_casper, modo_profundidad)
            except Exception as e:
                veredicto = f"❌ **Error en NAOKO (Gemini):** {e}"

        nuevo_turno = {
            "fecha": hora_actual(),
            "pregunta": pregunta,
            "veredicto": veredicto,
            "melchior": r_melchior,
            "balthasar": r_balthasar,
            "casper": r_casper
        }
        chat_activo["mensajes"].append(nuevo_turno)

        err_save = guardar_historial_github(usuario, st.session_state.chats)
        if err_save:
            st.toast(err_save, icon="⚠️")

        st.rerun()
