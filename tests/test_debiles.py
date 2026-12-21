# SPDX-License-Identifier: GPL-3.0-or-later
"""test_debiles.py · DE1 a DE10, AJ2, AJ3 y TM1 a TM6: veredicto_de y decidir_debiles.

DE4 y DE10 son las que importan: la histéresis (entre el 5 y el 10 % conserva el estado) obliga a repasar el
historial línea a línea. Quedarse con la ventana final las dejaría pasar casi todas y haría desaparecer la histéresis."""

import unittest

import ajustes
from acupy_nucleo import decidir_debiles, mediana_de, veredicto_de


def linea(**simbolos):
    """Una línea del historial. Cada argumento es simbolo=(aciertos, fallos) o simbolo=(aciertos, fallos, tiempo)."""
    resultado = {"version": 1, "simbolos": {}}
    for nombre, datos in simbolos.items():
        aciertos, fallos = datos[0], datos[1]
        tiempo = datos[2] if len(datos) > 2 else None
        resultado["simbolos"][nombre] = {
            "aciertos": aciertos,
            "fallos": fallos,
            "intervalos": [] if tiempo is None else [tiempo] * aciertos,
        }
    return resultado


def ocho_normales(tiempo=200, aciertos=20):
    """Ocho símbolos con datos de sobra, sin fallos y con el mismo tiempo: la mediana vale `tiempo`."""
    return linea(
        **{
            nombre: (aciertos, 0, tiempo)
            for nombre in ("(", ")", "[", "]", ",", ".", "=", "+")
        }
    )


class CambiaAjustes(unittest.TestCase):
    def cambiar(self, nombre, valor):
        anterior = getattr(ajustes, nombre)
        setattr(ajustes, nombre, valor)
        self.addCleanup(setattr, ajustes, nombre, anterior)


class PruebasDelVeredicto(CambiaAjustes):
    def test_de4_con_un_7_por_ciento_de_fallos_sigue_debil_si_lo_era_y_sigue_normal_si_no(
        self,
    ):
        self.assertEqual(veredicto_de(100, 7, None, None, True), "debil")
        self.assertEqual(veredicto_de(100, 7, None, None, False), "normal")

    def test_de2_con_menos_apariciones_que_el_minimo_no_hay_datos_aunque_todo_sean_fallos(
        self,
    ):
        self.assertEqual(
            veredicto_de(
                ajustes.MINIMO_DE_APARICIONES - 1,
                ajustes.MINIMO_DE_APARICIONES - 1,
                None,
                None,
                False,
            ),
            "sin_datos",
        )

    def test_de3_con_el_10_por_ciento_de_fallos_es_debil_y_con_menos_no(self):
        self.assertEqual(veredicto_de(20, 2, None, None, False), "debil")
        self.assertEqual(veredicto_de(20, 1, None, None, False), "normal")

    def test_aj2_justo_los_fallos_del_umbral_calculados_desde_la_constante(self):
        for umbral in (10, 7, 20):
            with self.subTest(umbral):
                self.cambiar("FALLO_PARA_SER_DEBIL", umbral)
                self.assertEqual(veredicto_de(100, umbral, None, None, False), "debil")
                self.assertEqual(
                    veredicto_de(100, umbral - 1, None, None, False), "normal"
                )

    def test_aj3_bajar_el_umbral_al_5_por_ciento_hace_debil_un_2_en_30(self):
        self.assertEqual(veredicto_de(30, 2, None, None, False), "normal")
        self.cambiar("FALLO_PARA_SER_DEBIL", 5)
        self.cambiar("FALLO_PARA_DEJAR_DE_SERLO", 2)
        self.assertEqual(veredicto_de(30, 2, None, None, False), "debil")

    def test_de5_un_tiempo_de_1_5_veces_la_mediana_es_debil_por_lentitud(self):
        self.assertEqual(veredicto_de(30, 0, 300, 200, False), "debil")
        self.assertEqual(veredicto_de(30, 0, 299, 200, False), "normal")

    def test_de6_sin_mediana_no_se_mira_la_lentitud(self):
        self.assertEqual(veredicto_de(30, 0, 9999, None, False), "normal")

    def test_de7_un_debil_deja_de_serlo_con_los_fallos_bajo_el_5_y_el_tiempo_bajo_1_3_veces_la_mediana(
        self,
    ):
        self.assertEqual(veredicto_de(100, 4, 250, 200, True), "normal")
        self.assertEqual(
            veredicto_de(100, 4, 280, 200, True), "debil"
        )  # 1,4 veces: sigue lento
        self.assertEqual(
            veredicto_de(100, 6, 200, 200, True), "debil"
        )  # 6 %: entre los dos umbrales
        self.assertEqual(
            veredicto_de(100, 5, 200, 200, True), "debil"
        )  # justo el 5 %: no baja de él

    def test_un_simbolo_sin_tiempo_deja_de_ser_debil_solo_por_los_fallos(self):
        self.assertEqual(veredicto_de(100, 2, None, 200, True), "normal")

    def test_la_mediana(self):
        self.assertEqual(mediana_de([3, 1, 2]), 2)
        self.assertEqual(mediana_de([4, 1, 3, 2]), 2.5)
        self.assertEqual(mediana_de([7]), 7)
        self.assertIsNone(mediana_de([]))


class PruebasDeDecidirDebiles(CambiaAjustes):
    def test_de8_un_historial_vacio_no_tiene_veredictos_ni_debiles(self):
        self.assertEqual(decidir_debiles([]), ({}, set()))

    def test_de10_un_historial_que_sube_al_12_por_ciento_y_baja_al_7_sigue_debil(self):
        historial = [linea(**{"{": (88, 12)}), linea(**{"{": (93, 7)})]
        veredictos, debiles = decidir_debiles(historial)
        self.assertEqual(veredictos["{"], "debil")
        self.assertEqual(debiles, {"{"})

    def test_de10_el_mismo_7_por_ciento_sin_haber_pasado_por_el_12_es_normal(self):
        veredictos, debiles = decidir_debiles([linea(**{"{": (93, 7)})])
        self.assertEqual(veredictos["{"], "normal")
        self.assertEqual(debiles, set())

    def test_de10_y_si_luego_baja_del_5_por_ciento_deja_de_serlo(self):
        historial = [
            linea(**{"{": (88, 12)}),
            linea(**{"{": (93, 7)}),
            linea(**{"{": (98, 2)}),
        ]
        self.assertEqual(decidir_debiles(historial)[0]["{"], "normal")

    def test_de10_el_orden_de_las_lineas_importa(self):
        sube_y_baja = [linea(**{"{": (88, 12)}), linea(**{"{": (93, 7)})]
        baja_y_sube = [linea(**{"{": (93, 7)}), linea(**{"{": (88, 12)})]
        self.assertEqual(decidir_debiles(sube_y_baja)[0]["{"], "debil")
        self.assertEqual(
            decidir_debiles(baja_y_sube)[0]["{"], "debil"
        )  # termina en el 12 %
        self.assertEqual(
            decidir_debiles([linea(**{"{": (93, 7)}), linea(**{"{": (93, 7)})])[0]["{"],
            "normal",
        )

    def test_de1_solo_cuenta_la_ventana_y_los_fallos_antiguos_se_olvidan(self):
        historial = [linea(**{"{": (0, 30)}), linea(**{"{": (40, 0)})]
        veredictos, _ = decidir_debiles(historial)
        self.assertEqual(veredictos["{"], "normal")

    def test_de9_la_ventana_no_parte_una_linea_y_puede_pasar_de_30(self):
        historial = [
            linea(**{"{": (0, 12)}),
            linea(**{"{": (19, 1)}),
        ]  # 12 + 20 = 32 apariciones
        veredictos, _ = decidir_debiles(historial)
        self.assertEqual(
            veredictos["{"], "debil"
        )  # 13 fallos entre 32: se usaron las dos enteras

    def test_la_ventana_suelta_la_linea_mas_antigua_solo_si_lo_que_queda_llega_a_30(
        self,
    ):
        historial = [
            linea(**{"{": (0, 12)}),
            linea(**{"{": (30, 0)}),
        ]  # sin la antigua quedan 30: se suelta
        self.assertEqual(decidir_debiles(historial)[0]["{"], "normal")
        historial = [
            linea(**{"{": (0, 12)}),
            linea(**{"{": (29, 0)}),
        ]  # sin la antigua quedan 29: se conserva
        self.assertEqual(decidir_debiles(historial)[0]["{"], "debil")

    def test_las_lineas_se_suman_entre_si(self):
        """Ninguna línea tiene por sí sola las 15 apariciones del mínimo: solo sumadas hay datos."""
        tres = [
            linea(**{"{": (6, 1)}),
            linea(**{"{": (6, 1)}),
            linea(**{"{": (6, 1)}),
        ]  # 7 + 7 + 7 = 21 apariciones, 3 fallos (14 %)
        self.assertEqual(
            decidir_debiles(tres[:2])[0]["{"], "sin_datos"
        )  # 14 apariciones: todavía no
        self.assertEqual(decidir_debiles(tres)[0]["{"], "debil")

    def test_de5_la_lentitud_se_mira_con_ocho_simbolos_con_datos(self):
        historial = [
            linea(
                **{
                    "(": (20, 0, 200),
                    ")": (20, 0, 200),
                    "[": (20, 0, 200),
                    "]": (20, 0, 200),
                    ",": (20, 0, 200),
                    ".": (20, 0, 200),
                    "=": (20, 0, 200),
                    "{": (20, 0, 300),
                }
            )
        ]
        veredictos, debiles = decidir_debiles(historial)
        self.assertEqual(veredictos["{"], "debil")
        self.assertEqual(debiles, {"{"})

    def test_de6_con_siete_simbolos_con_datos_no_se_mira_la_lentitud(self):
        historial = [
            linea(
                **{
                    "(": (20, 0, 200),
                    ")": (20, 0, 200),
                    "[": (20, 0, 200),
                    "]": (20, 0, 200),
                    ",": (20, 0, 200),
                    ".": (20, 0, 200),
                    "{": (20, 0, 900),
                }
            )
        ]
        self.assertEqual(decidir_debiles(historial)[0]["{"], "normal")

    def test_los_simbolos_sin_datos_suficientes_no_cuentan_para_la_mediana(self):
        historial = [
            linea(
                **{
                    "(": (20, 0, 200),
                    ")": (20, 0, 200),
                    "[": (20, 0, 200),
                    "]": (20, 0, 200),
                    ",": (20, 0, 200),
                    ".": (20, 0, 200),
                    "=": (20, 0, 200),
                    "@": (3, 0, 9000),
                }
            )
        ]  # el 8.º tiene solo 3 apariciones
        veredictos, _ = decidir_debiles(historial)
        self.assertEqual(veredictos["@"], "sin_datos")
        self.assertEqual(veredictos["="], "normal")  # sin mediana, nadie es lento

    def test_tm1_un_muerto_con_tiempos_enormes_y_sin_fallos_no_es_debil(self):
        historial = [
            linea(
                **{
                    "^": (20, 0, 9000),
                    "(": (20, 0, 200),
                    ")": (20, 0, 200),
                    "[": (20, 0, 200),
                    "]": (20, 0, 200),
                    ",": (20, 0, 200),
                    ".": (20, 0, 200),
                    "=": (20, 0, 200),
                    "+": (20, 0, 200),
                }
            )
        ]
        veredictos, debiles = decidir_debiles(historial)
        self.assertEqual(veredictos["^"], "normal")
        self.assertEqual(debiles, set())

    def test_tm2_el_mismo_muerto_con_3_fallos_en_20_apariciones_es_debil_por_fallos(
        self,
    ):
        historial = [linea(**{"^": (17, 3, 9000)}), ocho_normales()]
        self.assertEqual(decidir_debiles(historial)[0]["^"], "debil")

    def test_tm3_un_muerto_debil_que_baja_del_5_por_ciento_deja_de_serlo_aunque_su_tiempo_siga_alto(
        self,
    ):
        historial = [
            linea(**{"^": (17, 3, 9000)}),
            linea(**{"^": (200, 0, 9000)}),
            ocho_normales(),
        ]
        veredictos, _ = decidir_debiles(historial)
        self.assertEqual(veredictos["^"], "normal")

    def test_tm5_con_la_lista_de_muertas_vacia_un_muerto_lento_es_debil_como_cualquier_otro(
        self,
    ):
        historial = [linea(**{"^": (20, 0, 9000)}), ocho_normales()]
        self.assertEqual(decidir_debiles(historial)[0]["^"], "normal")
        self.cambiar("TECLAS_MUERTAS", set())
        self.assertEqual(decidir_debiles(historial)[0]["^"], "debil")

    def test_tm6_anadir_tiempos_enormes_de_muertos_no_cambia_la_mediana_ni_los_veredictos_de_los_demas(
        self,
    ):
        """Ocho símbolos con mediana 120: el `{`, a 190, es lento (1,58 veces). Si los tres muertos entraran en la
        mediana, esta subiría a 140 y el `{` ya no lo sería: el veredicto de un símbolo cambiaría por culpa de otros."""
        base = [
            linea(
                **{
                    "(": (20, 0, 100),
                    ")": (20, 0, 100),
                    "[": (20, 0, 100),
                    "]": (20, 0, 100),
                    ",": (20, 0, 140),
                    ".": (20, 0, 140),
                    "=": (20, 0, 140),
                    "{": (20, 0, 190),
                }
            )
        ]
        con_muertos = [
            linea(**{"^": (20, 0, 90000), "`": (20, 0, 90000), "~": (20, 0, 90000)}),
            base[0],
        ]
        veredictos_base, _ = decidir_debiles(base)
        self.assertEqual(veredictos_base["{"], "debil")
        veredictos_con, _ = decidir_debiles(con_muertos)
        for simbolo in veredictos_base:
            with self.subTest(simbolo):
                self.assertEqual(veredictos_con[simbolo], veredictos_base[simbolo])

    def test_una_linea_incompleta_cuenta_igual(self):
        historial = [
            {
                "version": 1,
                "incompleto": True,
                "simbolos": {"{": {"aciertos": 17, "fallos": 3, "intervalos": []}},
            }
        ]
        self.assertEqual(decidir_debiles(historial)[0]["{"], "debil")

    def test_el_fallo_de_un_salto_leido_suma_una_aparicion(self):
        salto = {
            "clase": "simbolo",
            "simbolo": "{",
            "espera": 5.0,
            "fallo_previo": False,
        }
        historial = [
            {
                "version": 1,
                "simbolos": {"{": {"aciertos": 17, "fallos": 1, "intervalos": []}},
                "salto": salto,
            }
        ]
        # 17 aciertos + 1 fallo + el del salto = 19 apariciones y 2 fallos: 10,5 % -> débil
        self.assertEqual(decidir_debiles(historial)[0]["{"], "debil")


if __name__ == "__main__":
    unittest.main()
