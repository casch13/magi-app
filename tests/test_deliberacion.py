import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "app.py"
TEMA = ROOT / "tema_magi.py"
SOURCE = APP.read_text(encoding="utf-8")


class TestDeliberacion(unittest.TestCase):
    def test_tres_perspectivas_declaradas(self):
        for text in ("Perspectiva analítica", "Perspectiva crítica/adversarial", "Perspectiva práctica/sistémica"):
            self.assertIn(text, SOURCE)

    def test_cada_nodo_usa_su_perspectiva(self):
        for role in ("MELCHIOR", "BALTHASAR", "CASPER"):
            self.assertIn(f'_msgs(hist, q, modo, "{role}")', SOURCE)

    def test_naoko_separa_acuerdo_y_evidencia(self):
        for text in ("acuerdo semántico", "respaldo probatorio", "DATOS NO CONFIABLES", "Nivel de Consenso"):
            self.assertIn(text, SOURCE)

    def test_archivos_python_compilan(self):
        compile(SOURCE, str(APP), "exec")
        compile(TEMA.read_text(encoding="utf-8"), str(TEMA), "exec")

    def test_admin_no_carga_historiales_personales(self):
        inicio = SOURCE.index("def mostrar_panel_admin(")
        fin = SOURCE.find("\n\ndef ", inicio + 1)
        bloque = SOURCE[inicio:fin if fin >= 0 else len(SOURCE)]
        self.assertNotIn("cargar_historial_github", bloque)
        self.assertIn("telemetría agregada", bloque)

    def test_openai_usa_timeout_http_sin_future_redundante(self):
        self.assertNotIn("_ejecutar_con_timeout_real", SOURCE)
        self.assertIn("max_retries=0", SOURCE)
        self.assertIn("timeout=t_lim", SOURCE)

    def test_sin_imports_rotos_en_tema(self):
        tree = ast.parse(TEMA.read_text(encoding="utf-8"))
        imported = [
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        ]
        self.assertIn("streamlit", imported)
        self.assertNotIn("st", imported)


if __name__ == "__main__":
    unittest.main()
