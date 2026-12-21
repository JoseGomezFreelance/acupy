# SPDX-License-Identifier: GPL-3.0-or-later
"""test_procesar_evento.py · IN8 y compañeras, PU1 a PU10, el salto (SA) y las teclas muertas (TM): procesar_evento.

IN8 es la que importa: «la pulsación anterior» es la última pulsación CONTADA (acertada o fallada) y nunca una tecla ignorada."""

import unittest

import ajustes
from acupy_nucleo import (
    Ejercicio,
    Evento,
    anotar_intervalo,
    anotar_salto,
    clasificar_evento,
    hay_algo_tecleado,
    juzgar_caracter,
    nuevo_intento,
    procesar_evento,
)


def intento_de(texto):
    return nuevo_intento(Ejercicio(texto, "t"))


def pulsar(intento, tecla, instante):
    return procesar_evento(intento, Evento(tecla, instante))


def pulsar_todas(intento, teclas, instante_inicial=0, paso=100):
    """Pulsa una tras otra, separadas `paso` milisegundos, y devuelve lo que contestó cada una."""
    return [
        pulsar(intento, tecla, instante_inicial + paso * posicion)
        for posicion, tecla in enumerate(teclas)
    ]


class CambiaAjustes(unittest.TestCase):
    def cambiar(self, nombre, valor):
        anterior = getattr(ajustes, nombre)
        setattr(ajustes, nombre, valor)
        self.addCleanup(setattr, ajustes, nombre, anterior)


class PruebasDeLosIntervalos(CambiaAjustes):
    def test_in8_un_fallo_un_retroceso_y_un_acierto_el_intervalo_cuenta_desde_el_fallo(
        self,
    ):
        """Instantes 0 (acierto), 500 (fallo), 700 (Retroceso, ignorado) y 1200 (acierto del `{`).
        Bien: 1200 - 500 = 700. Si se contara desde el Retroceso, 500; si solo desde los aciertos, 1200."""
        intento = intento_de("a{b}")
        respuestas = [
            pulsar(intento, "a", 0),
            pulsar(intento, "x", 500),
            pulsar(intento, "retroceso", 700),
            pulsar(intento, "{", 1200),
        ]
        self.assertEqual(respuestas, ["acierto", "fallo", "ignorada", "acierto"])
        self.assertEqual(intento.intervalos["{"], [700])
        self.assertNotEqual(intento.intervalos["{"], [500])
        self.assertNotEqual(intento.intervalos["{"], [1200])

    def test_in8_tampoco_cuentan_las_flechas_ni_el_tab_ni_el_esc(self):
        intento = intento_de("a{b}")
        pulsar(intento, "a", 0)
        for nombre, instante in (
            ("flecha", 100),
            ("tab", 200),
            ("esc", 300),
            ("otra", 400),
        ):
            self.assertEqual(pulsar(intento, nombre, instante), "ignorada")
        pulsar(intento, "{", 1000)
        self.assertEqual(intento.intervalos["{"], [1000])

    def test_in7_un_simbolo_acertado_justo_despues_de_un_fallo_cuenta_desde_ese_fallo(
        self,
    ):
        intento = intento_de("a{")
        pulsar(intento, "a", 0)
        pulsar(intento, "x", 300)  # fallo en la posición del `{`
        pulsar(intento, "{", 900)
        self.assertEqual(intento.intervalos["{"], [600])

    def test_in1_solo_los_simbolos_llevan_intervalo(self):
        intento = intento_de("x1 = {a: 2}")
        respuestas = pulsar_todas(intento, "x1 = {a: 2}")
        self.assertEqual(set(respuestas), {"acierto", "terminado"})
        self.assertEqual(set(intento.intervalos), {"=", "{", ":", "}"})

    def test_in2_una_pausa_de_90_s_se_anota_con_el_tope(self):
        intento = intento_de("a{")
        pulsar(intento, "a", 0)
        pulsar(intento, "{", 90000)
        self.assertEqual(intento.intervalos["{"], [ajustes.TOPE_DE_INTERVALO * 1000])

    def test_in5_el_primer_caracter_cuenta_pero_no_tiene_intervalo(self):
        intento = intento_de("{a}")
        pulsar(intento, "{", 5000)
        self.assertEqual(intento.aciertos, {"{": 1})
        self.assertEqual(intento.intervalos, {})

    def test_in6_un_fallo_no_anota_ningun_intervalo(self):
        intento = intento_de("a{")
        pulsar(intento, "a", 0)
        pulsar(intento, "x", 500)
        self.assertEqual(intento.intervalos, {})

    def test_un_intervalo_de_cero_ms_se_guarda_tal_cual(self):
        """La tecla muerta y la pulsación siguiente llegan a la vez: se guarda y se descarta al leer."""
        intento = intento_de("^(")
        pulsar(intento, "^", 1000)
        pulsar(intento, "(", 1000)
        self.assertEqual(intento.intervalos["("], [0])

    def test_in9_una_pausa_larga_suma_3_s_al_tiempo_activo_y_se_anota_con_el_tope(self):
        intento = intento_de("a{b")
        pulsar(intento, "a", 0)
        pulsar(intento, "{", 75000)  # una pausa de 75 s
        self.assertEqual(intento.intervalos["{"], [60000])
        self.assertEqual(intento.activo_ms, ajustes.RECORTE_DE_PAUSA * 1000)

    def test_el_tiempo_activo_va_por_separado_del_intervalo(self):
        self.cambiar("RECORTE_DE_PAUSA", 5)
        intento = intento_de("a{b")
        pulsar(intento, "a", 0)
        pulsar(intento, "{", 2000)
        pulsar(intento, "b", 12000)
        self.assertEqual(intento.activo_ms, 2000 + 5000)

    def test_anotar_intervalo_no_ordena_ni_actualiza_la_pulsacion_anterior(self):
        intento = intento_de("a{b")
        intento.instante_anterior = 100
        anotar_intervalo(intento, "{", 400)
        anotar_intervalo(intento, "{", 250)
        self.assertEqual(intento.intervalos["{"], [300, 150])
        self.assertEqual(intento.instante_anterior, 100)

    def test_un_instante_anterior_a_la_pulsacion_anterior_no_da_un_intervalo_negativo(
        self,
    ):
        intento = intento_de("a{")
        intento.instante_anterior = 500
        anotar_intervalo(intento, "{", 400)
        self.assertEqual(intento.intervalos["{"], [0])


class PruebasDeAciertoYFallo(unittest.TestCase):
    def test_pu1_la_tecla_esperada_es_un_acierto_y_avanza(self):
        intento = intento_de("ab{")
        self.assertEqual(pulsar(intento, "a", 0), "acierto")
        self.assertEqual((intento.posicion, intento.marcadas), (1, set()))

    def test_pu2_una_tecla_equivocada_es_un_fallo_y_no_avanza(self):
        intento = intento_de("{a")
        self.assertEqual(pulsar(intento, "x", 0), "fallo")
        self.assertEqual(intento.posicion, 0)
        self.assertEqual(intento.marcadas, {0})
        self.assertEqual(intento.fallos, {"{": 1})

    def test_el_fallo_de_una_letra_no_entra_en_los_simbolos(self):
        intento = intento_de("a{")
        pulsar(intento, "x", 0)
        self.assertEqual(intento.fallos, {})

    def test_pu3_tres_equivocadas_en_la_misma_posicion_son_un_solo_fallo(self):
        intento = intento_de("{a")
        self.assertEqual(
            pulsar_todas(intento, "xyz"), ["fallo", "fallo_repetido", "fallo_repetido"]
        )
        self.assertEqual(sum(intento.fallos.values()), 1)

    def test_pu10_la_misma_tecla_equivocada_20_veces_es_un_fallo(self):
        intento = intento_de("{a")
        pulsar_todas(intento, "x" * 20)
        self.assertEqual(sum(intento.fallos.values()), 1)

    def test_pu4_las_teclas_que_no_son_caracteres_se_ignoran_sin_tocar_nada(self):
        for nombre in ("retroceso", "flecha", "tab", "esc", "otra"):
            with self.subTest(nombre):
                intento = intento_de("a{")
                pulsar(intento, "a", 100)
                antes = (
                    intento.posicion,
                    set(intento.marcadas),
                    dict(intento.aciertos),
                    dict(intento.fallos),
                    intento.instante_anterior,
                    intento.acertados,
                )
                self.assertEqual(pulsar(intento, nombre, 900), "ignorada")
                self.assertEqual(
                    (
                        intento.posicion,
                        intento.marcadas,
                        intento.aciertos,
                        intento.fallos,
                        intento.instante_anterior,
                        intento.acertados,
                    ),
                    antes,
                )

    def test_pu5_tras_un_intro_el_cursor_queda_en_la_primera_columna_con_texto(self):
        intento = intento_de("if x:\n    return {}")
        pulsar_todas(intento, "if x:\n")
        self.assertEqual(intento.ejercicio.objetivo[intento.posicion], "r")
        self.assertEqual(intento.ejercicio.sangrias, [0, 4])

    def test_pu6_un_caracter_cuando_tocaba_intro_y_un_intro_cuando_tocaba_un_caracter_son_fallos(
        self,
    ):
        intento = intento_de("ab\ncd")
        pulsar_todas(intento, "ab")
        self.assertEqual(pulsar(intento, "x", 500), "fallo")  # tocaba el Intro
        intento = intento_de("ab\ncd")
        self.assertEqual(pulsar(intento, "\n", 0), "fallo")  # tocaba la «a»
        self.assertEqual(intento.marcadas, {0})

    def test_pu7_adelantarse_es_un_fallo_y_no_salta_nada(self):
        intento = intento_de("ab")
        self.assertEqual(pulsar(intento, "b", 0), "fallo")
        self.assertEqual(intento.posicion, 0)

    def test_pu8_la_primera_tecla_equivocada_pone_en_marcha_el_reloj(self):
        intento = intento_de("ab")
        pulsar(intento, "x", 4321)
        self.assertEqual(intento.instante_primera, 4321)
        self.assertTrue(hay_algo_tecleado(intento))

    def test_pu9_acertar_el_ultimo_caracter_termina_el_ejercicio_sin_intro_final(self):
        intento = intento_de("ab")
        self.assertEqual(pulsar_todas(intento, "ab"), ["acierto", "terminado"])
        self.assertTrue(intento.terminado)

    def test_un_acierto_en_una_posicion_ya_marcada_es_un_acierto_normal(self):
        intento = intento_de("ab")
        pulsar(intento, "x", 0)
        self.assertEqual(pulsar(intento, "a", 100), "acierto")
        self.assertEqual(intento.marcadas, {0})
        self.assertEqual(intento.posicion, 1)

    def test_cl4_se_clasifica_saltar_caracter_y_otra(self):
        for tecla, clase in (
            ("ctrl-n", "saltar"),
            ("a", "caracter"),
            ("\n", "caracter"),
            ("retroceso", "otra"),
            ("á", "caracter"),
            ("flecha", "otra"),
            ("esc", "otra"),
        ):
            with self.subTest(tecla):
                self.assertEqual(clasificar_evento(Evento(tecla, 0)), clase)

    def test_juzgar_caracter_compara_con_el_que_toca(self):
        intento = intento_de("ab")
        self.assertEqual(juzgar_caracter(intento, Evento("a", 0)), "acierto")
        self.assertEqual(juzgar_caracter(intento, Evento("b", 0)), "fallo")


class PruebasDelSalto(CambiaAjustes):
    def test_sa1_saltar_sin_haber_tecleado_nada_no_guarda_dato_de_salto(self):
        intento = intento_de("a{")
        self.assertEqual(pulsar(intento, "ctrl-n", 0), "salto")
        self.assertTrue(intento.saltado)
        self.assertIsNone(intento.salto)
        self.assertFalse(hay_algo_tecleado(intento))

    def test_sa2_saltar_tras_teclear_guarda_el_dato_y_no_suma_ningun_fallo(self):
        intento = intento_de("ab{cd")
        pulsar_todas(intento, "ab", 0, 1000)
        pulsar(intento, "ctrl-n", 5000)
        self.assertEqual(
            intento.salto,
            {"clase": "simbolo", "simbolo": "{", "espera": 4.0, "fallo_previo": False},
        )
        self.assertEqual(intento.fallos, {})
        self.assertEqual(intento.aciertos, {})

    def test_sa3h_la_espera_se_guarda_sea_cual_sea_el_ajuste(self):
        for ajuste in (3, 5):
            with self.subTest(ajuste):
                self.cambiar("ESPERA_PARA_DAR_POR_PERDIDO", ajuste)
                intento = intento_de("a{")
                pulsar(intento, "a", 0)
                pulsar(intento, "ctrl-n", 4000)
                self.assertEqual(intento.salto["espera"], 4.0)
                self.assertEqual(intento.fallos, {})

    def test_sa3f_la_espera_se_mide_desde_el_intro(self):
        intento = intento_de("a\n{")
        pulsar(intento, "a", 0)
        pulsar(intento, "\n", 1000)
        pulsar(intento, "ctrl-n", 6000)
        self.assertEqual(intento.salto["espera"], 5.0)

    def test_sa4_saltar_con_el_cursor_sobre_una_letra_guarda_la_clase_y_no_un_simbolo(
        self,
    ):
        for texto, clase in (
            ("ab", "letra"),
            ("a1", "digito"),
            ("a b", "espacio"),
            ("a\nb", "intro"),
        ):
            with self.subTest(clase):
                intento = intento_de(texto)
                posicion_del_salto = texto.replace("\n", "\n").index(
                    {"letra": "b", "digito": "1", "espacio": " ", "intro": "\n"}[clase]
                )
                pulsar_todas(intento, texto[:posicion_del_salto], 0, 1000)
                pulsar(intento, "ctrl-n", 9000)
                self.assertEqual(intento.salto["clase"], clase)
                self.assertNotIn("simbolo", intento.salto)

    def test_la_espera_lleva_el_tope_de_60_s(self):
        intento = intento_de("a{")
        pulsar(intento, "a", 0)
        pulsar(intento, "ctrl-n", 600000)
        self.assertEqual(intento.salto["espera"], float(ajustes.TOPE_DE_INTERVALO))

    def test_si_todavia_no_se_ha_acertado_ninguna_tecla_no_hay_espera(self):
        intento = intento_de("a{")
        pulsar(intento, "x", 0)  # se tecleó algo, pero ningún acierto
        pulsar(intento, "ctrl-n", 5000)
        self.assertNotIn("espera", intento.salto)
        self.assertTrue(intento.salto["fallo_previo"])

    def test_el_fallo_previo_dice_si_la_posicion_ya_tenia_fallo(self):
        intento = intento_de("a{")
        pulsar(intento, "a", 0)
        pulsar(intento, "x", 100)
        pulsar(intento, "ctrl-n", 9000)
        self.assertTrue(intento.salto["fallo_previo"])
        self.assertEqual(
            intento.fallos, {"{": 1}
        )  # el fallo que ya estaba; el salto no suma otro

    def test_sa7_cambiar_la_tecla_para_saltar_salta_con_la_nueva_y_la_anterior_se_ignora(
        self,
    ):
        self.cambiar("TECLA_PARA_SALTAR", "ctrl-k")
        intento = intento_de("a{")
        self.assertEqual(pulsar(intento, "ctrl-n", 0), "ignorada")
        self.assertFalse(intento.saltado)
        self.assertEqual(pulsar(intento, "ctrl-k", 100), "salto")
        self.assertTrue(intento.saltado)

    def test_anotar_salto_no_decide_si_es_fallo(self):
        intento = intento_de("a{")
        pulsar(intento, "a", 0)
        dato = anotar_salto(intento, 9000)
        self.assertEqual(dato["espera"], 9.0)
        self.assertEqual(intento.fallos, {})


class PruebasDeLasTeclasMuertas(unittest.TestCase):
    def test_tm4_llega_a_donde_se_esperaba_el_signo_es_un_fallo_y_no_avanza(self):
        intento = intento_de("a^b")
        pulsar(intento, "a", 0)
        self.assertEqual(pulsar(intento, "â", 100), "fallo")
        self.assertEqual(intento.posicion, 1)
        self.assertEqual(intento.fallos, {"^": 1})

    def test_tm11_con_los_dos_espacios_todo_son_aciertos(self):
        intento = intento_de("a ^ b")
        respuestas = pulsar_todas(intento, ["a", " ", "^", " ", "b"])
        self.assertEqual(
            respuestas, ["acierto", "acierto", "acierto", "acierto", "terminado"]
        )
        self.assertEqual(intento.fallos, {})

    def test_tm12_y_tm13_con_un_solo_espacio_el_fallo_es_de_la_posicion_del_espacio_y_no_del_signo(
        self,
    ):
        intento = intento_de("a ^ b")
        respuestas = pulsar_todas(intento, ["a", " ", "^", "b"])
        self.assertEqual(respuestas, ["acierto", "acierto", "acierto", "fallo"])
        self.assertEqual(
            intento.marcadas, {3}
        )  # la posición del espacio, no la del `^`
        self.assertEqual(intento.posicion, 3)
        self.assertEqual(
            intento.fallos, {}
        )  # el espacio no es un símbolo, y el `^` no falló
        self.assertEqual(intento.aciertos, {"^": 1})
        self.assertEqual(
            pulsar_todas(intento, [" ", "b"], 1000), ["acierto", "terminado"]
        )

    def test_tm10_la_misma_tecla_muerta_dos_veces_el_segundo_es_un_fallo_en_la_posicion_siguiente(
        self,
    ):
        intento = intento_de("a^b")
        pulsar(intento, "a", 0)
        self.assertEqual(pulsar(intento, "^", 100), "acierto")
        self.assertEqual(pulsar(intento, "^", 100), "fallo")
        self.assertEqual(intento.marcadas, {2})

    def test_tm8_el_signo_se_juzga_y_el_retroceso_que_llega_a_la_vez_se_ignora(self):
        intento = intento_de("a^b")
        pulsar(intento, "a", 0)
        self.assertEqual(pulsar(intento, "^", 500), "acierto")
        self.assertEqual(pulsar(intento, "retroceso", 500), "ignorada")
        self.assertEqual(intento.posicion, 2)

    def test_tm9_un_signo_muerto_justo_antes_del_intro_es_un_acierto_y_el_intro_se_procesa_despues(
        self,
    ):
        intento = intento_de("a^\nb")
        pulsar(intento, "a", 0)
        self.assertEqual(pulsar(intento, "^", 500), "acierto")
        self.assertEqual(pulsar(intento, "\n", 500), "acierto")
        self.assertEqual(intento.posicion, 3)


if __name__ == "__main__":
    unittest.main()
