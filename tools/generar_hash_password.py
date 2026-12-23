"""Genera un hash PBKDF2 para guardar en Streamlit Secrets. Solo usa la biblioteca estándar."""
import getpass
import secrets
import hashlib
import base64

password = getpass.getpass("Nueva contraseña: ")
confirmacion = getpass.getpass("Repetir contraseña: ")
if not password or password != confirmacion:
    raise SystemExit("Las contraseñas están vacías o no coinciden.")
iteraciones = 310_000
salt = base64.urlsafe_b64encode(secrets.token_bytes(18)).decode("ascii").rstrip("=")
digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iteraciones).hex()
print(f"pbkdf2_sha256${iteraciones}${salt}${digest}")
