# SPDX-License-Identifier: GPL-3.0-or-later
"""test_observaciones.py · SA3a a SA3k y RE1 a RE4: lo que sale de LEER una línea del historial con los ajustes vigentes.

SA3k es la que importa: el símbolo del salto casi nunca está en `simbolos` (el cursor estaba delante de él), y
`observaciones[simbolo]["fallos"] += 1` da KeyError justo en el caso que importa."""

import copy
import unittest

import ajustes
from acupy_nucleo import fallo_del_salto, observaciones_de


def simbolo(aciertos=0, fallos=0, intervalos=()):
    return {"aciertos": aciertos, "fallos": fallos, "intervalos": list(intervalos)}


def linea(simbolos=None, salto=None):
    resultado = {"version": 1, "simbolos": {} if simbolos is None else simbolos}
    if salto is not None:
        resultado["salto"] = salto
    return resultado


def salto_de(clase="simbolo", espera=5.0, fallo_previo=False, caracter="{"):
    dato = {"clase": clase, "fallo_previo": fallo_previo}
    if clase == "simbolo":
        dato["simbolo"] = caracter
    if espera is not None:
        dato["espera"] = espera
    return dato


def apariciones(observacion):
    return observacion["aciertos"] + observacion["fallos"]


class CambiaAjustes(unittest.TestCase):
    def cambiar(self, nombre, valor):
        anterior = getattr(ajustes, nombre)
        setattr(ajustes, nombre, valor)
        self.addCleanup(setattr, ajustes, nombre, anterior)


class PruebasDelFalloDelSalto(CambiaAjustes):
    def test_sa3a_un_salto_de_5_s_sobre_un_simbolo_con_el_ajuste_en_3_s_cuenta_un_fallo_y_una_aparicion(
        self,
    ):
        observaciones = observaciones_de(linea(salto=salto_de(espera=5.0)))
        self.assertEqual(observaciones["{"]["fallos"], 1)
        self.assertEqual(apariciones(observaciones["{"]), 1)

    def test_sa3b_un_salto_al_instante_tras_acertar_no_cuenta_fallo(self):
        self.assertNotIn("{", observaciones_de(linea(salto=salto_de(espera=1.0))))

    def test_sa3c_con_un_fallo_previo_sigue_habiendo_uno_solo(self):
        observaciones = observaciones_de(
            linea(
                {"{": simbolo(aciertos=0, fallos=1)},
                salto_de(espera=5.0, fallo_previo=True),
            )
        )
        self.assertEqual(observaciones["{"]["fallos"], 1)
        self.assertEqual(apariciones(observaciones["{"]), 1)

    def test_sa3d_sobre_una_letra_un_digito_un_espacio_o_un_intro_no_hay_fallo(self):
        for clase in ("letra", "digito", "espacio", "intro"):
            with self.subTest(clase):
                self.assertEqual(
                    observaciones_de(linea(salto=salto_de(clase=clase, espera=5.0))), {}
                )

    def test_sa3e_con_una_espera_exactamente_igual_al_ajuste_no_hay_fallo(self):
        self.assertNotIn(
            "{",
            observaciones_de(
                linea(salto=salto_de(espera=float(ajustes.ESPERA_PARA_DAR_POR_PERDIDO)))
            ),
        )

    def test_sa3g_con_el_ajuste_en_5_s_un_salto_de_4_s_ya_no_cuenta(self):
        self.cambiar("ESPERA_PARA_DAR_POR_PERDIDO", 5)
        self.assertNotIn("{", observaciones_de(linea(salto=salto_de(espera=4.0))))

    def test_sa3i_reclasificacion_el_mismo_historial_con_otro_ajuste_da_otro_resultado_y_no_se_toca(
        self,
    ):
        historial = [linea({"a": simbolo(aciertos=3)}, salto_de(espera=4.0))]
        copia = copy.deepcopy(historial)
        self.cambiar("ESPERA_PARA_DAR_POR_PERDIDO", 3)
        con_3 = observaciones_de(historial[0])
        self.cambiar("ESPERA_PARA_DAR_POR_PERDIDO", 5)
        con_5 = observaciones_de(historial[0])
        self.assertEqual(con_3["{"]["fallos"], 1)
        self.assertNotIn("{", con_5)
        self.assertEqual(historial, copia)

    def test_sa3j_el_recorte_de_pausas_no_interviene(self):
        self.cambiar("RECORTE_DE_PAUSA", 5)
        self.assertEqual(
            observaciones_de(linea(salto=salto_de(espera=4.0)))["{"]["fallos"], 1
        )

    def test_sa3k_el_simbolo_del_salto_que_no_esta_en_simbolos_se_crea_sin_KeyError(
        self,
    ):
        observaciones = observaciones_de(
            linea({"(": simbolo(aciertos=2)}, salto_de(caracter="{", espera=5.0))
        )
        self.assertEqual(
            observaciones["{"], {"aciertos": 0, "fallos": 1, "tiempos": []}
        )
        self.assertEqual(observaciones["("]["aciertos"], 2)

    def test_un_salto_sin_espera_no_es_un_error_y_no_cuenta(self):
        self.assertEqual(observaciones_de(linea(salto=salto_de(espera=None))), {})

    def test_un_simbolo_muerto_cuenta_fallo_del_salto_como_cualquier_otro(self):
        self.assertEqual(
            observaciones_de(linea(salto=salto_de(caracter="^", espera=5.0)))["^"][
                "fallos"
            ],
            1,
        )

    def test_fallo_del_salto_devuelve_el_simbolo_o_None(self):
        self.assertEqual(fallo_del_salto(salto_de(caracter="{", espera=5.0)), "{")
        self.assertIsNone(fallo_del_salto(salto_de(caracter="{", espera=2.0)))
        self.assertIsNone(fallo_del_salto(salto_de(clase="letra", espera=9.0)))
        self.assertIsNone(fallo_del_salto(salto_de(espera=9.0, fallo_previo=True)))
        self.assertIsNone(fallo_del_salto(salto_de(espera=None)))


class PruebasDeReaplicarAlLeer(CambiaAjustes):
    def tiempos(self, intervalos):
        return observaciones_de(
            linea({"{": simbolo(aciertos=len(intervalos), intervalos=intervalos)})
        )["{"]["tiempos"]

    def test_re1_el_recorte_de_pausa_se_reaplica_al_leer(self):
        self.cambiar("RECORTE_DE_PAUSA", 3)
        self.assertEqual(self.tiempos([8000]), [3000])
        self.cambiar("RECORTE_DE_PAUSA", 5)
        self.assertEqual(self.tiempos([8000]), [5000])

    def test_re1_un_intervalo_menor_que_el_recorte_no_se_toca(self):
        self.assertEqual(self.tiempos([120, 250, 2999]), [120, 250, 2999])

    def test_re2_el_intervalo_imposible_se_reaplica_al_leer(self):
        self.cambiar("INTERVALO_IMPOSIBLE", 5)
        self.assertEqual(self.tiempos([4]), [])
        self.cambiar("INTERVALO_IMPOSIBLE", 3)
        self.assertEqual(self.tiempos([4]), [4])

    def test_re2_el_intervalo_justo_igual_al_imposible_se_descarta(self):
        self.assertEqual(self.tiempos([ajustes.INTERVALO_IMPOSIBLE]), [])

    def test_re3_un_intervalo_guardado_con_el_tope_se_recorta_al_leer(self):
        self.assertEqual(
            self.tiempos([ajustes.TOPE_DE_INTERVALO * 1000]),
            [ajustes.RECORTE_DE_PAUSA * 1000],
        )

    def test_re4_un_simbolo_con_todos_los_intervalos_descartados_sigue_en_las_observaciones_sin_tiempos(
        self,
    ):
        observaciones = observaciones_de(
            linea({"{": simbolo(aciertos=2, intervalos=[0, 1])})
        )
        self.assertEqual(
            observaciones["{"], {"aciertos": 2, "fallos": 0, "tiempos": []}
        )

    def test_los_aciertos_y_los_fallos_pasan_tal_cual(self):
        observaciones = observaciones_de(
            linea({"{": simbolo(aciertos=7, fallos=2, intervalos=[200])})
        )
        self.assertEqual(
            (observaciones["{"]["aciertos"], observaciones["{"]["fallos"]), (7, 2)
        )

    def test_leer_no_cambia_la_linea(self):
        original = linea(
            {"{": simbolo(aciertos=2, intervalos=[9000, 3])}, salto_de(espera=5.0)
        )
        copia = copy.deepcopy(original)
        observaciones_de(original)
        self.assertEqual(original, copia)


if __name__ == "__main__":
    unittest.main()
