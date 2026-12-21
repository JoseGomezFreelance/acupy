# SPDX-License-Identifier: GPL-3.0-or-later
"""test_comprobar_ajustes.py · AJ4 a AJ9 y compañeras: comprobar_ajustes lanza AjustesIncoherentes y dice qué ajuste falla."""

import unittest

import ajustes
from acupy_nucleo import AjustesIncoherentes, ErrorDeAcupy, comprobar_ajustes


NOMBRES_DE_LOS_AJUSTES = [nombre for nombre in dir(ajustes) if nombre.isupper()]
AJUSTES_NUMERICOS = [
    nombre
    for nombre in NOMBRES_DE_LOS_AJUSTES
    if isinstance(getattr(ajustes, nombre), (int, float))
    and not isinstance(getattr(ajustes, nombre), bool)
]


class AjustesDeJuguete:
    """Una copia de ajustes.py a la que se le puede cambiar un valor sin tocar el módulo de verdad."""


def ajustes_con(**cambios):
    copia = AjustesDeJuguete()
    for nombre in dir(ajustes):
        if nombre.isupper():
            setattr(copia, nombre, getattr(ajustes, nombre))
    for nombre, valor in cambios.items():
        setattr(copia, nombre, valor)
    return copia


class PruebasDeComprobarAjustes(unittest.TestCase):
    def no_arranca(self, copia, nombre):
        """Comprueba que lanza AjustesIncoherentes y que el mensaje dice qué ajuste es."""
        with self.assertRaises(AjustesIncoherentes) as contexto:
            comprobar_ajustes(copia)
        self.assertIn(nombre, str(contexto.exception))
        self.assertIn("ajustes.py", str(contexto.exception))

    def test_los_ajustes_de_la_tabla_son_coherentes(self):
        self.assertIsNone(comprobar_ajustes(ajustes))

    def test_aj4_dejar_de_ser_debil_igual_o_mayor_que_serlo_no_arranca(self):
        for valor in (ajustes.FALLO_PARA_SER_DEBIL, ajustes.FALLO_PARA_SER_DEBIL + 1):
            with self.subTest(valor):
                self.no_arranca(
                    ajustes_con(FALLO_PARA_DEJAR_DE_SERLO=valor),
                    "FALLO_PARA_DEJAR_DE_SERLO",
                )

    def test_aj4_lo_mismo_con_la_lentitud(self):
        for valor in (
            ajustes.LENTITUD_PARA_SER_DEBIL,
            ajustes.LENTITUD_PARA_SER_DEBIL + 0.1,
        ):
            with self.subTest(valor):
                self.no_arranca(
                    ajustes_con(LENTITUD_PARA_DEJAR_DE_SERLO=valor),
                    "LENTITUD_PARA_DEJAR_DE_SERLO",
                )

    def test_aj5_una_ventana_de_cero_no_arranca(self):
        for nombre in (
            "VENTANA_DE_APARICIONES",
            "MINIMO_DE_APARICIONES",
            "MINIMO_DE_SIMBOLOS_PARA_LA_MEDIANA",
        ):
            for valor in (0, -3):
                with self.subTest(nombre=nombre, valor=valor):
                    self.no_arranca(ajustes_con(**{nombre: valor}), nombre)

    def test_aj6_una_espera_de_cero_o_menos_no_arranca(self):
        for nombre in (
            "ESPERA_PARA_DAR_POR_PERDIDO",
            "RECORTE_DE_PAUSA",
            "ESPERA_DE_LA_SECUENCIA",
        ):
            for valor in (0, -1):
                with self.subTest(nombre=nombre, valor=valor):
                    self.no_arranca(ajustes_con(**{nombre: valor}), nombre)

    def test_aj7_recorte_de_pausa_del_tope_o_mas_no_arranca(self):
        for valor in (ajustes.TOPE_DE_INTERVALO, ajustes.TOPE_DE_INTERVALO + 1):
            with self.subTest(valor):
                self.no_arranca(ajustes_con(RECORTE_DE_PAUSA=valor), "RECORTE_DE_PAUSA")

    def test_aj8_espera_del_salto_del_tope_o_mas_no_arranca(self):
        for valor in (ajustes.TOPE_DE_INTERVALO, ajustes.TOPE_DE_INTERVALO + 1):
            with self.subTest(valor):
                self.no_arranca(
                    ajustes_con(ESPERA_PARA_DAR_POR_PERDIDO=valor),
                    "ESPERA_PARA_DAR_POR_PERDIDO",
                )

    def test_aj9_dos_teclas_iguales_no_arranca(self):
        for cambio in (
            {"TECLA_PARA_SEGUIR": ajustes.TECLA_PARA_SALIR},
            {"TECLA_PARA_SALTAR": ajustes.TECLA_PARA_SALIR},
            {"TECLA_PARA_SALTAR": ajustes.TECLA_PARA_SEGUIR},
        ):
            with self.subTest(cambio):
                self.no_arranca(ajustes_con(**cambio), "teclas")

    def test_un_porcentaje_fuera_de_0_a_100_no_arranca(self):
        for nombre, valor in (
            ("FALLO_PARA_SER_DEBIL", 101),
            ("FALLO_PARA_DEJAR_DE_SERLO", -1),
        ):
            with self.subTest(nombre=nombre, valor=valor):
                self.no_arranca(ajustes_con(**{nombre: valor}), nombre)

    def test_el_mensaje_dice_los_dos_valores_que_chocan(self):
        with self.assertRaises(AjustesIncoherentes) as contexto:
            comprobar_ajustes(ajustes_con(RECORTE_DE_PAUSA=60))
        self.assertEqual(
            str(contexto.exception),
            "ajustes.py: RECORTE_DE_PAUSA (60) tiene que ser menor que TOPE_DE_INTERVALO (60).",
        )

    def test_es_un_error_de_acupy(self):
        with self.assertRaises(ErrorDeAcupy):
            comprobar_ajustes(ajustes_con(VENTANA_DE_APARICIONES=0))

    def test_aj10_si_falta_un_ajuste_lanza_AjustesIncoherentes_y_dice_cual(self):
        """Borrar una línea de ajustes.py tiene que dar un error que se entienda, no un AttributeError."""
        for nombre in NOMBRES_DE_LOS_AJUSTES:
            with self.subTest(nombre):
                copia = ajustes_con()
                delattr(copia, nombre)
                with self.assertRaises(AjustesIncoherentes) as contexto:
                    comprobar_ajustes(copia)
                self.assertIn(nombre, str(contexto.exception))
                self.assertIn("falta", str(contexto.exception))

    def test_aj11_un_numero_entre_comillas_lanza_AjustesIncoherentes_y_dice_que_tiene_que_ser_un_numero(
        self,
    ):
        for nombre in AJUSTES_NUMERICOS:
            for equivocado in ("5", "", None, True, [3], {3}):
                with self.subTest(nombre=nombre, valor=equivocado):
                    with self.assertRaises(AjustesIncoherentes) as contexto:
                        comprobar_ajustes(ajustes_con(**{nombre: equivocado}))
                    self.assertIn(nombre, str(contexto.exception))
                    self.assertIn("tiene que ser un número", str(contexto.exception))

    def test_aj11_un_ajuste_que_cuenta_cosas_no_puede_tener_decimales(self):
        for nombre in ("VENTANA_DE_APARICIONES", "COLUMNAS_MINIMAS", "LINEAS_MAXIMAS"):
            with self.subTest(nombre):
                with self.assertRaises(AjustesIncoherentes) as contexto:
                    comprobar_ajustes(ajustes_con(**{nombre: 30.5}))
                self.assertIn("un número entero", str(contexto.exception))

    def test_aj11_un_tiempo_o_un_porcentaje_si_puede_tener_decimales(self):
        self.assertIsNone(
            comprobar_ajustes(
                ajustes_con(
                    RECORTE_DE_PAUSA=2.5,
                    FALLO_PARA_SER_DEBIL=12.5,
                    LENTITUD_PARA_SER_DEBIL=2,
                )
            )
        )

    def test_aj11_una_tecla_que_no_es_un_texto_no_arranca(self):
        for nombre in ("TECLA_PARA_SALTAR", "TECLA_PARA_SEGUIR", "TECLA_PARA_SALIR"):
            for equivocado in (5, None, "", ["q"]):
                with self.subTest(nombre=nombre, valor=equivocado):
                    with self.assertRaises(AjustesIncoherentes) as contexto:
                        comprobar_ajustes(ajustes_con(**{nombre: equivocado}))
                    self.assertIn(nombre, str(contexto.exception))
                    self.assertIn("un texto", str(contexto.exception))

    def test_aj11_las_teclas_muertas_tienen_que_ser_un_conjunto_de_simbolos_de_un_caracter(
        self,
    ):
        for equivocado in (["^"], "^`~", {1}, {"ab"}, None, {""}):
            with self.subTest(valor=equivocado):
                with self.assertRaises(AjustesIncoherentes) as contexto:
                    comprobar_ajustes(ajustes_con(TECLAS_MUERTAS=equivocado))
                self.assertIn("TECLAS_MUERTAS", str(contexto.exception))
                self.assertIn("conjunto", str(contexto.exception))

    def test_el_mensaje_de_un_tipo_equivocado_dice_el_valor_y_lo_que_se_esperaba(self):
        with self.assertRaises(AjustesIncoherentes) as contexto:
            comprobar_ajustes(ajustes_con(RECORTE_DE_PAUSA="5"))
        self.assertEqual(
            str(contexto.exception),
            "ajustes.py: RECORTE_DE_PAUSA ('5') tiene que ser un número.",
        )

    def test_el_mensaje_de_un_ajuste_que_falta_lo_dice_claro(self):
        copia = ajustes_con()
        del copia.TOPE_DE_INTERVALO
        with self.assertRaises(AjustesIncoherentes) as contexto:
            comprobar_ajustes(copia)
        self.assertEqual(
            str(contexto.exception), "ajustes.py: falta TOPE_DE_INTERVALO."
        )

    def test_un_error_de_tipo_se_dice_antes_que_uno_de_orden(self):
        """Con un texto, comparar «5» <= 0 daría TypeError: el tipo se comprueba primero."""
        with self.assertRaises(AjustesIncoherentes):
            comprobar_ajustes(ajustes_con(VENTANA_DE_APARICIONES="0"))

    def test_los_limites_que_si_valen_no_dan_error(self):
        self.assertIsNone(
            comprobar_ajustes(
                ajustes_con(FALLO_PARA_DEJAR_DE_SERLO=0, FALLO_PARA_SER_DEBIL=100)
            )
        )
        self.assertIsNone(
            comprobar_ajustes(
                ajustes_con(RECORTE_DE_PAUSA=ajustes.TOPE_DE_INTERVALO - 1)
            )
        )


if __name__ == "__main__":
    unittest.main()
