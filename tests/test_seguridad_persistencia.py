import ast
import hashlib
import hmac
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app.py").read_text(encoding="utf-8")


def load_app_functions(*names):
    tree = ast.parse(SOURCE)
    selected = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    namespace = {"re": re, "hashlib": hashlib, "hmac": hmac}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(ROOT / "app.py"), "exec"), namespace)
    return namespace


class TestPrivacidad(unittest.TestCase):
    def test_pii_se_enmascara_sin_capturar_fecha(self):
        ns = load_app_functions("_sanitizar_pii")
        sanitize = ns["_sanitizar_pii"]
        raw = "mail camilo@example.com, RUT 12.345.678-5, móvil 912345678, IP 8.8.8.8, tarjeta 4111 1111 1111 1111; fecha 2026-12-30"
        clean, count = sanitize(raw)
        for tag in ("[EMAIL]", "[RUT]", "[TEL]", "[IP]", "[TARJETA]"):
            self.assertIn(tag, clean)
        self.assertIn("2026-12-30", clean)
        intl, n_intl = sanitize("Teléfono +1 (415) 555-2671")
        self.assertIn("[TEL]", intl)
        self.assertEqual(n_intl, 1)
        self.assertEqual(count, 5)

    def test_historial_sanitizado_no_muta_original(self):
        ns = load_app_functions("_sanitizar_pii", "_sanitizar_historial")
        original = [{"pregunta": "contacto x@y.cl", "veredicto": "llamar al 912345678"}]
        safe, count = ns["_sanitizar_historial"](original, True)
        self.assertIn("[EMAIL]", safe[0]["pregunta"])
        self.assertIn("[TEL]", safe[0]["veredicto"])
        self.assertEqual(count, 2)
        self.assertEqual(original[0]["pregunta"], "contacto x@y.cl")




class TestAutenticacion(unittest.TestCase):
    def test_password_plain_sha256_y_pbkdf2(self):
        ns = load_app_functions("verificar_password")
        verify = ns["verificar_password"]
        self.assertTrue(verify("secreto", "secreto"))
        sha = hashlib.sha256(b"secreto").hexdigest()
        self.assertTrue(verify("secreto", "sha256:" + sha))
        salt = "sal-de-prueba"
        digest = hashlib.pbkdf2_hmac("sha256", b"secreto", salt.encode(), 310_000).hex()
        stored = f"pbkdf2_sha256$310000${salt}${digest}"
        self.assertTrue(verify("secreto", stored))
        self.assertFalse(verify("incorrecta", stored))



class TestPersistencia(unittest.TestCase):
    def test_turnos_efimeros_se_excluyen_y_se_reincorporan_solo_en_memoria(self):
        ns = load_app_functions("_clave_turno", "_chats_sin_efimeros", "_reincorporar_efimeros")
        chats = {"c1": {"titulo": "T", "mensajes": [
            {"id": "a", "pregunta": "normal"},
            {"id": "b", "pregunta": "privada", "efimero": True},
            {"fecha": "30/12/2026", "pregunta": "legado privado", "efimero": True},
        ]}}
        persisted = ns["_chats_sin_efimeros"](chats)
        self.assertEqual([m["id"] for m in persisted["c1"]["mensajes"]], ["a"])
        restored = ns["_reincorporar_efimeros"](persisted, chats)
        self.assertEqual([m.get("id") for m in restored["c1"]["mensajes"]], ["a", "b", None])
        restored_again = ns["_reincorporar_efimeros"](persisted, restored)
        self.assertEqual(len(restored_again["c1"]["mensajes"]), 3)
        self.assertNotIn("efimero", persisted["c1"]["mensajes"][0])

    def test_fusion_conserva_mensajes_concurrentes_y_borrado(self):
        ns = load_app_functions("_clave_turno", "fusionar_chats")
        remote = {"c1": {"actualizado_ts": 10, "mensajes": [{"id": "a", "pregunta": "A"}]}}
        local = {"c1": {"actualizado_ts": 11, "mensajes": [{"id": "b", "pregunta": "B"}]}}
        merged = ns["fusionar_chats"](remote, local)
        self.assertEqual({m["id"] for m in merged["c1"]["mensajes"]}, {"a", "b"})
        self.assertNotIn("c1", ns["fusionar_chats"](remote, local, id_del="c1"))


if __name__ == "__main__":
    unittest.main()
