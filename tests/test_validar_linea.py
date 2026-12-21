# SPDX-License-Identifier: GPL-3.0-or-later
"""test_validar_linea.py · HI6, HI7 y compañeras: validar_linea. Una línea rota o vieja del historial sale como LineaRota.

Lo que no se entiende se salta y se cuenta: validar_linea lo detecta en el núcleo y leer_historial, en ficheros, lo captura."""

import copy
import unittest

from acupy_nucleo import ErrorDeAcupy, LineaRota, observaciones_de, validar_linea


def simbolo(aciertos=3, fallos=1, intervalos=(124, 239, 284)):
    return {"aciertos": aciertos, "fallos": fallos, "intervalos": list(intervalos)}


def linea_completa(**cambios):
    resultado = {
        "version": 1,
        "fecha": "2026-01-01T12:00:00Z",
        "huella": "09243c1076c4",
        "caracteres": 93,
        "ppm": 41.2,
        "precision": 0.964,
        "activo": 38.5,
        "simbolos": {"(": simbolo(), ",": simbolo(2, 1, (300, 328))},
    }
    resultado.update(cambios)
    return resultado


def linea_incompleta(**cambios):
    resultado = linea_completa(incompleto=True, **cambios)
    for campo in ("ppm", "precision", "activo"):
        resultado.pop(campo, None)
    return resultado


class PruebasDeLasLineasQueValen(unittest.TestCase):
    def test_una_linea_completa_vale_y_se_devuelve_la_misma(self):
        linea = linea_completa()
        self.assertIs(validar_linea(linea), linea)

    def test_una_linea_incompleta_sin_ppm_precision_ni_activo_vale(self):
        self.assertIsNotNone(validar_linea(linea_incompleta()))

    def test_una_linea_con_salto_vale(self):
        salto = {
            "clase": "simbolo",
            "simbolo": "{",
            "espera": 5.2,
            "fallo_previo": False,
        }
        self.assertIsNotNone(validar_linea(linea_incompleta(salto=salto)))

    def test_un_salto_sobre_una_letra_no_lleva_simbolo_y_vale(self):
        self.assertIsNotNone(
            validar_linea(
                linea_incompleta(
                    salto={"clase": "letra", "espera": 1.0, "fallo_previo": False}
                )
            )
        )

    def test_un_salto_sin_espera_vale(self):
        self.assertIsNotNone(
            validar_linea(
                linea_incompleta(salto={"clase": "intro", "fallo_previo": True})
            )
        )

    def test_hi7_un_campo_desconocido_se_ignora_y_la_linea_vale(self):
        linea = linea_completa(campo_de_una_version_futura={"lo": "que sea"})
        self.assertIs(validar_linea(linea), linea)

    def test_un_simbolo_con_intervalos_vacios_vale(self):
        self.assertIsNotNone(
            validar_linea(linea_completa(simbolos={"{": simbolo(0, 1, ())}))
        )

    def test_no_cambia_la_linea(self):
        linea = linea_completa()
        copia = copy.deepcopy(linea)
        validar_linea(linea)
        self.assertEqual(linea, copia)

    def test_una_linea_validada_se_puede_leer_con_observaciones_de(self):
        self.assertIn("(", observaciones_de(validar_linea(linea_completa())))


class PruebasDeLasLineasQueNoValen(unittest.TestCase):
    def rota(self, linea, *palabras):
        with self.assertRaises(LineaRota) as contexto:
            validar_linea(linea)
        for palabra in palabras:
            self.assertIn(palabra, str(contexto.exception))

    def test_hi6_sin_simbolos(self):
        linea = linea_completa()
        del linea["simbolos"]
        self.rota(linea, "falta el campo `simbolos`")

    def test_falta_cada_campo_obligatorio(self):
        for campo in ("version", "fecha", "huella", "caracteres", "simbolos"):
            with self.subTest(campo):
                linea = linea_completa()
                del linea[campo]
                self.rota(linea, f"falta el campo `{campo}`")

    def test_una_linea_completa_sin_ppm_precision_o_activo_no_vale(self):
        for campo in ("ppm", "precision", "activo"):
            with self.subTest(campo):
                linea = linea_completa()
                del linea[campo]
                self.rota(linea, f"falta el campo `{campo}`")

    def test_una_linea_vieja_o_de_otra_version_no_vale(self):
        for version in (0, 2, 99, "1", None, 1.0, True):
            with self.subTest(version):
                self.rota(linea_completa(version=version), "versión")

    def test_lo_que_no_es_un_diccionario_no_vale(self):
        for dato in ([1, 2, 3], "texto", 5, None, [{"version": 1}]):
            with self.subTest(dato):
                self.rota(dato, "no es una línea")

    def test_los_simbolos_tienen_que_ser_un_diccionario(self):
        for dato in ([1, 2], "x", None, 5):
            with self.subTest(dato):
                self.rota(linea_completa(simbolos=dato), "simbolos")

    def test_a_un_simbolo_le_falta_un_campo(self):
        for campo in ("aciertos", "fallos", "intervalos"):
            with self.subTest(campo):
                datos = simbolo()
                del datos[campo]
                self.rota(
                    linea_completa(simbolos={"{": datos}), f"falta `{campo}`", "{"
                )

    def test_aciertos_y_fallos_tienen_que_ser_enteros_no_negativos(self):
        for campo in ("aciertos", "fallos"):
            for equivocado in (-1, 1.5, "3", None, True):
                with self.subTest(campo=campo, valor=equivocado):
                    datos = simbolo()
                    datos[campo] = equivocado
                    self.rota(linea_completa(simbolos={"{": datos}), campo)

    def test_los_intervalos_tienen_que_ser_una_lista_de_enteros_no_negativos(self):
        for equivocado in ("124", None, 5, [1, "a"], [-3], [1.5], [True], {1: 2}):
            with self.subTest(equivocado):
                datos = simbolo()
                datos["intervalos"] = equivocado
                self.rota(linea_completa(simbolos={"{": datos}), "intervalos")

    def test_la_clave_de_un_simbolo_tiene_que_ser_un_simbolo(self):
        """Las letras, los dígitos y los espacios no se guardan nunca: una línea que los trae no es de este programa."""
        for clave in ("a", "7", " ", "ab", "", "\n"):
            with self.subTest(clave):
                self.rota(linea_completa(simbolos={clave: simbolo()}), "símbolo")

    def test_los_campos_basicos_tienen_su_tipo(self):
        for campo, equivocado in (
            ("fecha", 5),
            ("huella", None),
            ("caracteres", "93"),
            ("caracteres", -4),
            ("caracteres", True),
            ("ppm", "41"),
            ("precision", 1.5),
            ("precision", -0.1),
            ("activo", None),
            ("incompleto", "si"),
        ):
            with self.subTest(campo=campo, valor=equivocado):
                self.rota(linea_completa(**{campo: equivocado}), campo)

    def test_un_salto_mal_formado_no_vale(self):
        for salto in (
            [],
            "x",
            {"espera": 5, "fallo_previo": False},
            {"clase": "raro", "fallo_previo": False},
            {"clase": "simbolo", "fallo_previo": False},
            {"clase": "simbolo", "simbolo": "a", "fallo_previo": False},
            {"clase": "letra"},
            {"clase": "letra", "fallo_previo": "no"},
            {"clase": "letra", "fallo_previo": False, "espera": "5"},
            {"clase": "letra", "fallo_previo": False, "espera": -1},
        ):
            with self.subTest(salto):
                self.rota(linea_incompleta(salto=salto), "salto")

    def test_el_error_es_un_error_de_acupy(self):
        with self.assertRaises(ErrorDeAcupy):
            validar_linea({})


if __name__ == "__main__":
    unittest.main()
