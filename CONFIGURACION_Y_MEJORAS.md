# MAGI — configuración y mejoras aplicadas

## Cuentas y permisos

MAGI mantiene las cuentas definidas en `st.secrets["USUARIOS"]`. El rol administrativo se asigna exclusivamente mediante `ADMINS`; no depende del nombre de usuario. Para la configuración indicada, mantén tres cuentas: una cuenta administradora y las cuentas `camilo` y `mariana`.

Ejemplo de estructura para Streamlit Secrets (usa hashes generados localmente; nunca copies contraseñas reales a este archivo):

```toml
GITHUB_HISTORIAL_TOKEN = "<token_con_acceso_al_repositorio_de_historial>"
GEMINI_API_KEY = "<clave_gemini>"
GROQ_API_KEY = "<clave_groq>"
OPENROUTER_API_KEY = "<clave_openrouter>"
SESSION_SECRET = "<secreto_aleatorio_largo_de_al_menos_32_bytes>"
SESSION_DAYS = 7
ADMINS = "admin"

[USUARIOS]
admin = "pbkdf2_sha256$310000$<salt>$<hash>"
camilo = "pbkdf2_sha256$310000$<salt>$<hash>"
mariana = "pbkdf2_sha256$310000$<salt>$<hash>"
```

Si el nombre de la cuenta administradora no es `admin`, cambia tanto la clave de `[USUARIOS]` como `ADMINS`. Si hay más de un administrador, sepáralos con comas, por ejemplo `ADMINS = "admin,otro_admin"`.

### Generar hashes de contraseña

Ejecuta localmente:

```bash
python tools/generar_hash_password.py
```

El programa solicita la contraseña dos veces y entrega un hash PBKDF2-SHA256. Pega el resultado como valor del usuario correspondiente en Streamlit Secrets. MAGI conserva compatibilidad con contraseñas antiguas en texto plano y `sha256:`, pero se recomienda migrarlas a PBKDF2.

Configura también `SESSION_SECRET` con al menos 32 bytes aleatorios. Como compatibilidad temporal, MAGI puede derivar la clave de sesión desde el token de GitHub si `SESSION_SECRET` no está definido; si ambos faltan, no permitirá crear una sesión firmada. Los administradores se definen explícitamente mediante `ADMINS`; no se concede el rol Admin por el nombre de usuario.

## Qué cambió

- La cuenta administradora conserva acceso al panel de telemetría. El panel muestra cuentas configuradas y métricas agregadas; no descarga ni expone el contenido de los chats. El contador de chats queda como no disponible en Admin para evitar leer historiales personales.
- Se agregó soporte de verificación PBKDF2-SHA256 sin invalidar inmediatamente las contraseñas heredadas.
- Las llamadas OpenAI-compatible usan directamente el timeout HTTP del cliente, sin un `Future` redundante que no podía cancelar una petición ya iniciada. Se mantiene el paralelismo externo de los tres nodos y la búsqueda web.
- Se fijaron límites de timeout para Gemini y un presupuesto global aproximado de 42 segundos para NAOKO. Gemini usa nivel de pensamiento LOW en Directo y MEDIUM en Ampliado; el respaldo Groq usa `reasoning_effort="medium"` para equilibrar auditoría y latencia.
- MELCHIOR, BALTHASAR y CASPER reciben la misma consulta e historial de forma independiente, pero con perspectivas complementarias: analítica, crítica/adversarial y práctica/sistémica. Todos usan una estructura común para hacer comparables sus aportes.
- NAOKO aplica una rúbrica explícita: pertinencia, precisión, validez del razonamiento, completitud, calibración de incertidumbre y respaldo de fuentes. Identifica acuerdos sustantivos y contradicciones, y no confunde coincidencia con verdad.
- Las respuestas fallidas se presentan como nodos no disponibles, no como argumentos. Se limitan los bloques de respuesta, historial y evidencia para controlar el tamaño del contexto.
- La telemetría distingue `3 nodos OK` de consenso semántico. El campo histórico `consenso_3_3` se mantiene por compatibilidad, pero ya no se presenta como prueba de consenso.
- La fusión de historiales combina turnos por identificador estable para reducir pérdidas cuando dos sesiones editan el mismo chat. Las escrituras usan el SHA obtenido en la misma lectura y reintentan conflictos 409 releyendo el remoto. Los borrados explícitos se respetan en la operación que los registra.
- Los fallos de sincronización del historial ahora se muestran en la interfaz en lugar de descartarse silenciosamente.
- Se filtran URLs que no sean HTTP/HTTPS antes de incorporarlas como fuentes. La extracción web valida cada redirección, rechaza destinos privados/no globales, desactiva proxies del entorno y limita el cuerpo descargado. Sigue existiendo un riesgo residual de DNS rebinding porque la resolución validada y la conexión HTTP no comparten un pinning de IP.
- Las dependencias declaran rangos de versiones compatibles para reducir cambios incompatibles inesperados.

## Despliegue

1. Conserva una copia del repositorio actual y de los datos de `casch13/magi-historial`.
2. Reemplaza los archivos del repositorio de la aplicación con esta versión.
3. No subas `.streamlit/secrets.toml`, claves API, tokens ni contraseñas al repositorio. Configura los secretos directamente en Streamlit Community Cloud.
4. Verifica que `ADMINS` contenga la cuenta administradora y que `USUARIOS` contenga las tres cuentas activas.
5. Reinicia la aplicación y prueba inicio/cierre de sesión de las tres cuentas, creación de chats, sincronización, exportación y panel Admin.
6. Comprueba una consulta normal y otra con búsqueda web. Revisa el registro de los nodos y el comportamiento de respaldo de NAOKO.

## Optimización de deliberación aplicada

- Se conserva una sola ronda de llamadas a los tres nodos y una llamada de arbitraje a NAOKO; no se añaden rondas que multipliquen consumo de cuota o latencia.
- Las perspectivas especializadas buscan diversidad de análisis sin revelar identidades a NAOKO.
- El juez debe entregar respuesta, auditoría comparativa y nivel de acuerdo semántico con confianza cualitativa calibrada.
- La confianza es alta/media/baja, no un porcentaje artificial.

## Validación realizada en este paquete

- `python -m py_compile app.py tema_magi.py tools/generar_hash_password.py`: correcto.
- `python -m unittest discover -s tests -p "test_*.py" -v`: 12 pruebas correctas. Incluyen compilación estática, perspectivas de los nodos, estructura de NAOKO, verificación de contraseñas heredadas y PBKDF2, sanitización de PII sin alterar el historial original, exclusión/restauración de turnos efímeros y fusión de turnos concurrentes.
- No se ejecutó una prueba de extremo a extremo contra Streamlit, Gemini, Groq, OpenRouter ni GitHub: no se incluyeron secretos ni credenciales y las dependencias de la aplicación no están instaladas en este entorno.

## Consideraciones pendientes

- La telemetría y los historiales siguen almacenándose en un repositorio GitHub externo. Para tres usuarios y uso personal puede ser suficiente, pero la API de contenidos de GitHub no es una base de datos transaccional.
- Los timeouts HTTP limitan la duración de las llamadas, pero no pueden matar de forma segura un hilo que ya está ejecutando código nativo o una petición bloqueada fuera del control del cliente. NAOKO tiene un presupuesto total aproximado de 42 segundos; los tiempos reales dependen del SDK y del proveedor.
- La protección SSRF no elimina por completo el riesgo de DNS rebinding; para eliminarlo haría falta fijar la IP validada en la conexión conservando correctamente Host y TLS SNI.
- El modo efímero excluye sus turnos de las escrituras de historial y los conserva en memoria durante la sesión. Una recarga completa del navegador o cierre de sesión puede perderlos.
- El nivel de acuerdo semántico debe seguir siendo evaluado por NAOKO y no inferirse de que los tres nodos hayan respondido.
