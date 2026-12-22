# SPDX-License-Identifier: GPL-3.0-or-later
"""test_acupy_nucleo.py · pruebas de acupy_nucleo.py: los errores propios, el Evento y que el núcleo no habla con el mundo."""

import os
import re
import unittest

from acupy_nucleo import (
    AjustesIncoherentes,
    EjercicioRechazado,
    ErrorDeAcupy,
    Evento,
    FicheroIlegible,
    LineaRota,
    PythonAntiguo,
    SinEjercicios,
    SinTerminal,
    comprobar_python,
)

RUTA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "src",
    "acupy_nucleo.py",
)
LOS_ERRORES = (
    PythonAntiguo,
    SinTerminal,
    AjustesIncoherentes,
    SinEjercicios,
    EjercicioRechazado,
    FicheroIlegible,
    LineaRota,
)


def codigo_del_nucleo():
    """El texto de acupy_nucleo.py sin docstrings ni comentarios: solo el código."""
    with open(RUTA, encoding="utf-8") as fichero:
        texto = fichero.read()
    texto = re.sub(r'""".*?"""', "", texto, flags=re.DOTALL)
    return re.sub(r"#[^\n]*", "", texto)


class PruebasDeLaVersionDePython(unittest.TestCase):
    def test_con_la_minima_o_una_posterior_no_hace_nada(self):
        for version in ((3, 12, 0), (3, 12, 13), (3, 13, 0), (4, 0, 0)):
            with self.subTest(version):
                self.assertIsNone(comprobar_python(version))

    def test_con_una_anterior_dice_cual_hace_falta_y_cual_es_esta(self):
        for version, escrita in (((3, 11, 9), "3.11.9"), ((3, 9, 6), "3.9.6")):
            with self.subTest(version), self.assertRaises(PythonAntiguo) as contexto:
                comprobar_python(version)
            self.assertEqual(
                str(contexto.exception),
                f"Acupy necesita Python 3.12 o posterior; este es el {escrita}.",
            )


class PruebasDeLosErrores(unittest.TestCase):
    def test_los_siete_errores_cuelgan_de_ErrorDeAcupy(self):
        for error in LOS_ERRORES:
            with self.subTest(error.__name__):
                self.assertTrue(issubclass(error, ErrorDeAcupy))

    def test_capturar_la_base_captura_a_las_hijas(self):
        for error in LOS_ERRORES:
            with self.subTest(error.__name__), self.assertRaises(ErrorDeAcupy):
                raise error("motivo")

    def test_SinEjercicios_lleva_los_avisos_de_la_carga_que_no_valia_y_sin_ellos_una_lista_vacia(
        self,
    ):
        self.assertEqual(SinEjercicios("nada").avisos, [])
        self.assertEqual(
            SinEjercicios("nada", ["a.txt: no vale"]).avisos, ["a.txt: no vale"]
        )
        self.assertEqual(str(SinEjercicios("nada", ["a"])), "nada")

    def test_dos_SinEjercicios_no_comparten_la_lista_de_avisos(self):
        uno, otro = SinEjercicios("x"), SinEjercicios("y")
        uno.avisos.append("a")
        self.assertEqual(otro.avisos, [])

    def test_el_mensaje_llega_tal_cual(self):
        with self.assertRaises(SinTerminal) as contexto:
            raise SinTerminal("Faltan 20 columnas")
        self.assertEqual(str(contexto.exception), "Faltan 20 columnas")

    def test_un_error_ajeno_no_se_captura_como_error_de_acupy(self):
        with self.assertRaises(KeyError):
            try:
                raise KeyError("otro")
            except ErrorDeAcupy:
                self.fail("KeyError no es un error de Acupy")


class PruebasDelEvento(unittest.TestCase):
    def test_guarda_la_tecla_y_el_instante(self):
        evento = Evento("{", 123456)
        self.assertEqual(evento.tecla, "{")
        self.assertEqual(evento.instante, 123456)

    def test_se_ve_en_los_mensajes_de_las_pruebas(self):
        self.assertEqual(repr(Evento("ctrl-n", 7)), "Evento('ctrl-n', 7)")


class PruebasDeLaFrontera(unittest.TestCase):
    """El núcleo no ve la pantalla, ni el teclado, ni los ficheros, ni el reloj."""

    def test_fr1_el_nucleo_no_habla_con_el_mundo(self):
        for prohibido in (
            "termios",
            "tty",
            "print(",
            "input(",
            "open(",
            "time.",
            "sys.",
            "signal",
            "select",
        ):
            with self.subTest(prohibido):
                self.assertNotIn(prohibido, codigo_del_nucleo())

    def test_fr2_el_nucleo_solo_importa_lo_permitido(self):
        permitidos = {"ajustes", "hashlib"}
        for linea in codigo_del_nucleo().split("\n"):
            encontrado = re.match(r"^\s*(?:import|from)\s+(\w+)", linea)
            if encontrado:
                with self.subTest(linea.strip()):
                    self.assertIn(encontrado.group(1), permitidos)

    def test_el_nucleo_no_importa_la_terminal_ni_los_ficheros(self):
        self.assertNotIn("acupy_terminal", codigo_del_nucleo())
        self.assertNotIn("acupy_ficheros", codigo_del_nucleo())


if __name__ == "__main__":
    unittest.main()
