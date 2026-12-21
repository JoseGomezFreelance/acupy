# SPDX-License-Identifier: GPL-3.0-or-later
"""test_validar_ejercicio.py · separar_ejercicios y validar_ejercicio.

Un ejercicio que no vale se rechaza con un motivo que se entienda (EjercicioRechazado); los demás se cargan."""

import unittest

import ajustes
from acupy_nucleo import (
    Ejercicio,
    EjercicioRechazado,
    ErrorDeAcupy,
    separar_ejercicios,
    validar_ejercicio,
)

BUENO = "def media(valores):\n    return sum(valores) / len(valores)"


class PruebasDeSepararEjercicios(unittest.TestCase):
    def test_tx1_un_fichero_con_tres_ejercicios_separados_por_tres_guiones(self):
        contenido = f"{BUENO}\n---\nx = {{}}\n---\nfor i in range(3):\n    print(i)\n"
        self.assertEqual(
            separar_ejercicios(contenido),
            [BUENO, "x = {}", "for i in range(3):\n    print(i)"],
        )

    def test_los_separadores_seguidos_al_principio_o_al_final_no_dan_ejercicios_vacios(
        self,
    ):
        self.assertEqual(
            separar_ejercicios(f"---\n---\n{BUENO}\n---\n\n---\n"), [BUENO]
        )

    def test_tx14_tres_guiones_dentro_de_una_linea_no_separan(self):
        self.assertEqual(separar_ejercicios("x = '---'\ny = 2"), ["x = '---'\ny = 2"])

    def test_el_separador_admite_espacios_alrededor(self):
        self.assertEqual(
            separar_ejercicios("a = 1\n  ---  \nb = 2"), ["a = 1", "b = 2"]
        )

    def test_tx11_fin_de_linea_de_windows_y_bom(self):
        self.assertEqual(
            separar_ejercicios("\ufeffa = 1\r\n---\r\nb = 2\r\n"), ["a = 1", "b = 2"]
        )

    def test_un_contenido_vacio_no_tiene_ejercicios(self):
        for contenido in ("", "\n\n", "---", "  \n---\n  "):
            with self.subTest(contenido):
                self.assertEqual(separar_ejercicios(contenido), [])


class PruebasDeValidarEjercicio(unittest.TestCase):
    def rechazado(self, crudo, *palabras):
        with self.assertRaises(EjercicioRechazado) as contexto:
            validar_ejercicio(crudo, "tema")
        for palabra in palabras:
            self.assertIn(palabra, str(contexto.exception))

    def test_un_ejercicio_que_vale(self):
        ejercicio = validar_ejercicio(BUENO, "medias")
        self.assertIsInstance(ejercicio, Ejercicio)
        self.assertEqual((ejercicio.texto, ejercicio.tema), (BUENO, "medias"))
        self.assertEqual(
            ejercicio.objetivo,
            "def media(valores):\nreturn sum(valores) / len(valores)",
        )

    def test_tx2_un_ejercicio_de_siete_lineas_se_rechaza_y_dice_el_maximo(self):
        crudo = "\n".join(f"x{n} = [{n}]" for n in range(ajustes.LINEAS_MAXIMAS + 1))
        self.rechazado(
            crudo,
            f"{ajustes.LINEAS_MAXIMAS + 1} líneas",
            f"el máximo es {ajustes.LINEAS_MAXIMAS}",
        )

    def test_el_maximo_de_lineas_si_vale(self):
        crudo = "\n".join(f"x{n} = [{n}]" for n in range(ajustes.LINEAS_MAXIMAS))
        self.assertEqual(
            len(validar_ejercicio(crudo, "t").lineas), ajustes.LINEAS_MAXIMAS
        )

    def test_tx3_una_linea_de_73_caracteres_se_rechaza(self):
        linea = "x = [" + "1, " * 22 + "2]"
        self.assertEqual(len(linea), ajustes.ANCHO_MAXIMO + 1)
        self.rechazado(linea, "73 caracteres", f"el máximo es {ajustes.ANCHO_MAXIMO}")

    def test_una_linea_de_72_si_vale(self):
        linea = "x = [" + "1, " * 21 + "999]"
        self.assertEqual(len(linea), ajustes.ANCHO_MAXIMO)
        self.assertIsNotNone(validar_ejercicio(linea, "t"))

    def test_tx4_un_tabulador_se_convierte_en_cuatro_espacios(self):
        ejercicio = validar_ejercicio("if x:\n\treturn {}", "t")
        self.assertEqual(ejercicio.lineas, ["if x:", "    return {}"])
        self.assertEqual(ejercicio.sangrias, [0, ajustes.SANGRIA])

    def test_un_tabulador_que_hace_pasar_una_linea_de_72_se_rechaza(self):
        self.rechazado("\t" + "x" * (ajustes.ANCHO_MAXIMO - 3) + " = [1]", "caracteres")

    def test_tx5_una_sangria_de_tres_espacios_se_rechaza(self):
        self.rechazado("if x:\n   return {}", "sangría", "3")

    def test_una_sangria_de_ocho_espacios_si_vale(self):
        self.assertEqual(
            validar_ejercicio("if x:\n    if y:\n        return {}", "t").sangrias,
            [0, 4, 8],
        )

    def test_tx6_comillas_curvas_o_una_e_con_tilde_se_rechazan_y_dicen_cual(self):
        for crudo, caracter in (
            ("x = “hola”", "“"),
            ("café = [1]", "é"),
            ("x = 'ñ'", "ñ"),
        ):
            with self.subTest(caracter):
                self.rechazado(crudo, "ASCII", caracter)

    def test_un_caracter_de_control_se_rechaza(self):
        self.rechazado("x = [1]\x0c", "ASCII")

    def test_tx7_14_caracteres_tecleables_se_rechazan(self):
        crudo = "x = {1: 2, 33}"
        self.assertEqual(len(crudo), ajustes.CARACTERES_MINIMOS - 1)
        self.rechazado(
            crudo, "caracteres tecleables", f"el mínimo es {ajustes.CARACTERES_MINIMOS}"
        )

    def test_los_15_caracteres_si_valen(self):
        crudo = "x = {1: 2, 333}"
        self.assertEqual(len(crudo), ajustes.CARACTERES_MINIMOS)
        self.assertIsNotNone(validar_ejercicio(crudo, "t"))

    def test_tx8_241_caracteres_tecleables_se_rechazan(self):
        lineas = [
            "x = [" + "1, " * 20 + "1]"
        ] * 4  # 4 líneas de 66 + 3 Intro = 267 > 240
        crudo = "\n".join(lineas)
        self.assertGreater(len(crudo), ajustes.CARACTERES_MAXIMOS)
        self.rechazado(
            crudo, "caracteres tecleables", f"el máximo es {ajustes.CARACTERES_MAXIMOS}"
        )

    def test_la_sangria_no_cuenta_como_tecleable(self):
        """Las sangrías no se teclean: el límite de 240 se mide sobre el objetivo, no sobre el texto."""
        crudo = (
            "if a:\n"
            + "    " * 1
            + "if b:\n"
            + "        "
            + "x = [1, 2, 3, 4, 5, 6, 7, 8, 9]"
        )
        self.assertLess(len(validar_ejercicio(crudo, "t").objetivo), len(crudo))

    def test_tx9_un_solo_simbolo_se_rechaza_y_el_minimo_es_dos(self):
        self.rechazado(
            "print abcdefghij", "símbolo", f"el mínimo es {ajustes.SIMBOLOS_MINIMOS}"
        )
        self.rechazado("print abcdefghij.", "1 símbolo")

    def test_dos_simbolos_si_valen(self):
        self.assertIsNotNone(validar_ejercicio("x = abcdefghij.", "t"))

    def test_un_ejercicio_vacio_se_rechaza(self):
        self.rechazado("\n  \n", "vacío")

    def test_se_normalizan_los_espacios_finales_y_las_lineas_en_blanco(self):
        ejercicio = validar_ejercicio("def f(a):   \n\n    return {a: 1}  \n\n", "t")
        self.assertEqual(ejercicio.lineas, ["def f(a):", "    return {a: 1}"])

    def test_el_error_es_un_error_de_acupy(self):
        with self.assertRaises(ErrorDeAcupy):
            validar_ejercicio("", "t")


if __name__ == "__main__":
    unittest.main()
