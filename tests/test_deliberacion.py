"""Pruebas estáticas de la configuración deliberativa de MAGI."""
import pathlib
import unittest
APP = pathlib.Path(__file__).resolve().parents[1] / "app.py"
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
    def test_archivo_python_compila(self):
        compile(SOURCE, str(APP), "exec")
if __name__ == "__main__":
    unittest.main()
