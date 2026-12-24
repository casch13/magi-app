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
