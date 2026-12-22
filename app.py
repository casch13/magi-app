import time
import streamlit as st
from concurrent.futures import ThreadPoolExecutor
from google import genai
from openai import OpenAI

# Configuración de la página
st.set_page_config(page_title="MAGI", page_icon="⚖️", layout="wide")
st.title("⚖️ MAGI")
st.caption("MELCHIOR (Groq/GPT-OSS) • BALTHASAR (Groq/Auto) • CASPER (OpenRouter) → Juez: NAOKO (Gemini)")

# 1. Control de acceso con PIN (funciona con Enter o botón)
if "autenticado" not in st.session_state:
    st.session_state.autenticado = False

if not st.session_state.autenticado:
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

# 2. Funciones de los 3 nodos deliberantes
INSTRUCCION_NODO = "Responde de forma clara, precisa, directa y bien fundamentada en español."

def consultar_melchior(pregunta):
    try:
        client = OpenAI(
            api_key=st.secrets["GROQ_API_KEY"],
            base_url="https://api.groq.com/openai/v1"
        )
        res = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "system", "content": INSTRUCCION_NODO},
                {"role": "user", "content": pregunta}
            ]
        )
        return res.choices[0].message.content
    except Exception as e:
        return f"[ERROR EN MELCHIOR: {e}]"

def consultar_balthasar(pregunta):
    try:
        client = OpenAI(
            api_key=st.secrets["GROQ_API_KEY"],
            base_url="https://api.groq.com/openai/v1"
        )
        # Busca automáticamente un modelo de texto activo en Groq distinto al de MELCHIOR
        modelos = client.models.list().data
        ignorar = ("whisper", "tts", "guard", "playai", "orpheus", "safeguard", "compound", "openai/gpt-oss-120b")
        candidatos = [m.id for m in modelos if not any(x in m.id.lower() for x in ignorar)]
        modelo_elegido = candidatos[0] if candidatos else "openai/gpt-oss-120b"

        res = client.chat.completions.create(
            model=modelo_elegido,
            messages=[
                {"role": "system", "content": INSTRUCCION_NODO},
                {"role": "user", "content": pregunta}
            ]
        )
        return f"*(Modelo usado: `{modelo_elegido}`)*\n\n" + res.choices[0].message.content
    except Exception as e:
        return f"[ERROR EN BALTHASAR: {e}]"

def consultar_casper(pregunta):
    try:
        client = OpenAI(
            api_key=st.secrets["OPENROUTER_API_KEY"],
            base_url="https://openrouter.ai/api/v1"
        )
        res = client.chat.completions.create(
            model="openrouter/free",
            messages=[
                {"role": "system", "content": INSTRUCCION_NODO},
                {"role": "user", "content": pregunta}
            ]
        )
        return res.choices[0].message.content
    except Exception as e:
        return f"[ERROR EN CASPER: {e}]"

# 3. Función del Juez (NAOKO / Gemini) con reintento automático
def arbitrar_naoko(pregunta, r_melchior, r_balthasar, r_casper):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    prompt_juez = f"""
    Eres NAOKO, el núcleo auditor e integrador de MAGI.
    Tu trabajo es analizar 3 respuestas independientes a una misma consulta, detectar contradicciones o alucinaciones y entregar una única respuesta veraz.
    Cuando menciones a los nodos, llámalos exactamente MELCHIOR, BALTHASAR y CASPER (sin números).

    CONSULTA ORIGINAL:
    {pregunta}

    --- RESPUESTA MELCHIOR ---
    {r_melchior}

    --- RESPUESTA BALTHASAR ---
    {r_balthasar}

    --- RESPUESTA CASPER ---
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
    for intento in range(3):
        try:
            res = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt_juez
            )
            return res.text
        except Exception as e:
            ultimo_error = e
            time.sleep(2)
    raise ultimo_error

# 4. Interfaz principal (funciona con Enter o botón)
with st.form("form_consulta"):
    pregunta = st.text_input("Escribe tu consulta para MAGI:", placeholder="Ej: ¿Cuál es la diferencia real entre...")
    enviar = st.form_submit_button("Iniciar Deliberación MAGI", type="primary", use_container_width=True)

if enviar:
    if not pregunta.strip():
        st.warning("Escribe una consulta primero.")
    else:
        with st.spinner("Consultando a MELCHIOR, BALTHASAR y CASPER en paralelo..."):
            with ThreadPoolExecutor() as executor:
                f1 = executor.submit(consultar_melchior, pregunta)
                f2 = executor.submit(consultar_balthasar, pregunta)
                f3 = executor.submit(consultar_casper, pregunta)
                
                r_melchior = f1.result()
                r_balthasar = f2.result()
                r_casper = f3.result()

        with st.spinner("NAOKO está auditando las respuestas y redactando el veredicto..."):
            try:
                veredicto = arbitrar_naoko(pregunta, r_melchior, r_balthasar, r_casper)
                st.markdown(veredicto)
            except Exception as e:
                st.error(f"Error en NAOKO (Gemini): {e}")

        st.divider()
        st.subheader("📂 Registro de Deliberación (Respuestas originales)")
        
        col1, col2, col3 = st.columns(3)
        with col1:
            with st.expander("MELCHIOR (GPT-OSS)"):
                st.markdown(r_melchior)
        with col2:
            with st.expander("BALTHASAR (Groq Auto)"):
                st.markdown(r_balthasar)
        with col3:
            with st.expander("CASPER (OpenRouter)"):
                st.markdown(r_casper)
