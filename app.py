import time
import uuid
import streamlit as st
from concurrent.futures import ThreadPoolExecutor
from google import genai
from google.genai import types
from openai import OpenAI

# Configuración de la página
st.set_page_config(page_title="MAGI", page_icon="⚖️", layout="wide")

# 1. Control de acceso con PIN (funciona con Enter o botón)
if "autenticado" not in st.session_state:
    st.session_state.autenticado = False

if not st.session_state.autenticado:
    st.title("⚖️ MAGI")
    with st.form("form_pin"):
        pin = st.text_input("Ingresa tu PIN de acceso:", type="password")
        entrar = st.form_submit_button("Entrar", type="primary")
        if entrar:
            if pin == st.secrets["MI_PIN"]:
                st.session_state.autenticado = True
                st.rerun()
            else:
                st.error("PIN incorrecto.")
    st.stop()

# 2. Gestión de múltiples conversaciones (estilo Gemini)
if "chats" not in st.session_state:
    primer_id = str(uuid.uuid4())
    st.session_state.chats = {
        primer_id: {"titulo": "Nueva conversación", "mensajes": []}
    }
    st.session_state.chat_actual = primer_id

def crear_nuevo_chat():
    nuevo_id = str(uuid.uuid4())
    st.session_state.chats[nuevo_id] = {"titulo": "Nueva conversación", "mensajes": []}
    st.session_state.chat_actual = nuevo_id

# Barra lateral con historial de chats
with st.sidebar:
    st.title("⚖️ MAGI")
    if st.button("➕ Nueva conversación", use_container_width=True, type="primary"):
        crear_nuevo_chat()
        st.rerun()

    st.divider()
    st.caption("Conversaciones de esta sesión")

    for cid, datos in list(st.session_state.chats.items())[::-1]:
        col_chat, col_del = st.columns([5, 1])
        es_actual = (cid == st.session_state.chat_actual)
        etiqueta = f"💬 {datos['titulo']}"
        with col_chat:
            if st.button(
                etiqueta,
                key=f"sel_{cid}",
                use_container_width=True,
                type="secondary" if not es_actual else "primary"
            ):
                st.session_state.chat_actual = cid
                st.rerun()
        with col_del:
            if len(st.session_state.chats) > 1:
                if st.button("🗑️", key=f"del_{cid}", help="Eliminar chat"):
                    del st.session_state.chats[cid]
                    if st.session_state.chat_actual == cid:
                        st.session_state.chat_actual = list(st.session_state.chats.keys())[-1]
                    st.rerun()

# 3. Perfiles de razonamiento MAGI
PERFIL_MELCHIOR = (
    "Eres MELCHIOR. Responde en español con enfoque científico, técnico y riguroso. "
    "Prioriza precisión factual, datos concretos y explicaciones directas sin relleno."
)
PERFIL_BALTHASAR = (
    "Eres BALTHASAR. Responde en español con enfoque práctico, estructurado y protector. "
    "Prioriza claridad, pasos accionables, seguridad y evitar errores comunes."
)
PERFIL_CASPER = (
    "Eres CASPER. Responde en español con enfoque crítico y analítico. "
    "Prioriza detectar matices, excepciones, riesgos ocultos y perspectivas alternativas."
)

def armar_mensajes(perfil, historial, pregunta_actual):
    mensajes = [{"role": "system", "content": perfil}]
    for m in historial[-4:]:
        mensajes.append({"role": "user", "content": m["pregunta"]})
        mensajes.append({"role": "assistant", "content": m["veredicto"]})
    mensajes.append({"role": "user", "content": pregunta_actual})
    return mensajes

# Detectar modelo alternativo de Groq una sola vez por sesión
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

# 4. Funciones de los 3 nodos (Timeout estricto 15s + 1 reintento, sin reintentos ocultos)
def consultar_melchior(historial, pregunta):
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
                messages=armar_mensajes(PERFIL_MELCHIOR, historial, pregunta)
            )
            return res.choices[0].message.content
        except Exception as e:
            ultimo_error = str(e)
            if intento == 0:
                time.sleep(1)
    return f"[ERROR EN MELCHIOR tras 2 intentos: {ultimo_error}]"

def consultar_balthasar(historial, pregunta, modelo_elegido):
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
                messages=armar_mensajes(PERFIL_BALTHASAR, historial, pregunta)
            )
            return f"*(Modelo usado: `{modelo_elegido}`)*\n\n" + res.choices[0].message.content
        except Exception as e:
            ultimo_error = str(e)
            if intento == 0:
                time.sleep(1)
    return f"[ERROR EN BALTHASAR tras 2 intentos: {ultimo_error}]"

def consultar_casper(historial, pregunta):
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
                messages=armar_mensajes(PERFIL_CASPER, historial, pregunta)
            )
            return res.choices[0].message.content
        except Exception as e:
            ultimo_error = str(e)
            if intento == 0:
                time.sleep(1)
    return f"[ERROR EN CASPER tras 2 intentos: {ultimo_error}]"

# 5. Función del Juez (NAOKO / Gemini) con búsqueda web y reintentos
def arbitrar_naoko(pregunta, r_melchior, r_balthasar, r_casper):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    prompt_juez = f"""
    Eres NAOKO, el núcleo auditor e integrador de MAGI.
    Tu trabajo es analizar 3 respuestas independientes a una misma consulta, detectar contradicciones o alucinaciones y entregar una única respuesta veraz.
    Cuando menciones a los nodos, llámalos exactamente MELCHIOR, BALTHASAR y CASPER (sin números).
    Si hay contradicciones en datos factuales o actuales, usa Google Search para verificar quién tiene la razón.

    CONSULTA ORIGINAL:
    {pregunta}

    --- RESPUESTA MELCHIOR (Enfoque científico/técnico) ---
    {r_melchior}

    --- RESPUESTA BALTHASAR (Enfoque práctico/estructurado) ---
    {r_balthasar}

    --- RESPUESTA CASPER (Enfoque crítico/matices) ---
    {r_casper}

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

# 6. Interfaz principal del chat activo
chat_activo = st.session_state.chats[st.session_state.chat_actual]
st.caption("MELCHIOR (Científico) • BALTHASAR (Práctico) • CASPER (Crítico) → Juez: NAOKO (Gemini + Web)")

# Mostrar historial del chat actual
for turno in chat_activo["mensajes"]:
    with st.chat_message("user"):
        st.markdown(turno["pregunta"])
    with st.chat_message("assistant", avatar="⚖️"):
        st.markdown(turno["veredicto"])
        with st.expander("📂 Registro de Deliberación (MELCHIOR / BALTHASAR / CASPER)"):
            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown("**MELCHIOR**")
                st.markdown(turno["melchior"])
            with c2:
                st.markdown("**BALTHASAR**")
                st.markdown(turno["balthasar"])
            with c3:
                st.markdown("**CASPER**")
                st.markdown(turno["casper"])

# Entrada de chat (envía directo con Enter o botón)
pregunta = st.chat_input("Escribe tu consulta para MAGI...")

if pregunta:
    if len(chat_activo["mensajes"]) == 0:
        chat_activo["titulo"] = pregunta[:28] + ("..." if len(pregunta) > 28 else "")

    modelo_b = obtener_modelo_balthasar()

    with st.chat_message("user"):
        st.markdown(pregunta)

    with st.chat_message("assistant", avatar="⚖️"):
        with st.spinner("Consultando a MELCHIOR, BALTHASAR y CASPER en paralelo..."):
            with ThreadPoolExecutor() as executor:
                f1 = executor.submit(consultar_melchior, chat_activo["mensajes"], pregunta)
                f2 = executor.submit(consultar_balthasar, chat_activo["mensajes"], pregunta, modelo_b)
                f3 = executor.submit(consultar_casper, chat_activo["mensajes"], pregunta)

                r_melchior = f1.result()
                r_balthasar = f2.result()
                r_casper = f3.result()

        with st.spinner("NAOKO está auditando las respuestas y verificando datos..."):
            try:
                veredicto = arbitrar_naoko(pregunta, r_melchior, r_balthasar, r_casper)
            except Exception as e:
                veredicto = f"❌ **Error en NAOKO (Gemini):** {e}"

        st.markdown(veredicto)
        with st.expander("📂 Registro de Deliberación (MELCHIOR / BALTHASAR / CASPER)"):
            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown("**MELCHIOR**")
                st.markdown(r_melchior)
            with c2:
                st.markdown("**BALTHASAR**")
                st.markdown(r_balthasar)
            with c3:
                st.markdown("**CASPER**")
                st.markdown(r_casper)

    chat_activo["mensajes"].append({
        "pregunta": pregunta,
        "veredicto": veredicto,
        "melchior": r_melchior,
        "balthasar": r_balthasar,
        "casper": r_casper
    })
    st.rerun()
