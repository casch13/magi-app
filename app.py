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

if "reintentar_texto" not in st.session_state:
    st.session_state.reintentar_texto = None

def crear_nuevo_chat():
    nuevo_id = str(uuid.uuid4())
    st.session_state.chats[nuevo_id] = {"titulo": "Nueva conversación", "mensajes": []}
    st.session_state.chat_actual = nuevo_id

def exportar_chat_md(chat):
    lineas = [f"# MAGI - {chat['titulo']}\n"]
    for i, m in enumerate(chat["mensajes"], 1):
        lineas.append(f"## Consulta {i}\n**Usuario:** {m['pregunta']}\n")
        lineas.append(f"### Veredicto de NAOKO\n{m['veredicto']}\n")
        lineas.append("---\n")
    return "\n".join(lineas)

# Barra lateral: Controles, modo de profundidad e historial
with st.sidebar:
    st.title("⚖️ MAGI")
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

# Función auxiliar para dibujar el registro en pestañas limpias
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

# Mostrar historial del chat actual
for idx, turno in enumerate(chat_activo["mensajes"]):
    with st.chat_message("user"):
        st.markdown(turno["pregunta"])
    with st.chat_message("assistant", avatar="⚖️"):
        st.markdown(turno["veredicto"])
        mostrar_registro_deliberacion(turno)

        # Botón de reintento rápido solo si algún nodo falló en el último mensaje
        hubo_fallo = not (turno["melchior"]["ok"] and turno["balthasar"]["ok"] and turno["casper"]["ok"])
        if hubo_fallo and idx == len(chat_activo["mensajes"]) - 1:
            if st.button("🔄 Reintentar consulta para buscar 3/3", key=f"retry_{idx}"):
                st.session_state.reintentar_texto = turno["pregunta"]
                chat_activo["mensajes"].pop()
                st.rerun()

# Entrada de chat (envía directo con Enter o botón)
pregunta_usuario = st.chat_input("Escribe tu consulta para MAGI...")
pregunta = st.session_state.reintentar_texto or pregunta_usuario
if st.session_state.reintentar_texto:
    st.session_state.reintentar_texto = None

if pregunta:
    if len(chat_activo["mensajes"]) == 0:
        chat_activo["titulo"] = pregunta[:28] + ("..." if len(pregunta) > 28 else "")

    modelo_b = obtener_modelo_balthasar()

    with st.chat_message("user"):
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
            "pregunta": pregunta,
            "veredicto": veredicto,
            "melchior": r_melchior,
            "balthasar": r_balthasar,
            "casper": r_casper
        }
        chat_activo["mensajes"].append(nuevo_turno)
        st.rerun()
