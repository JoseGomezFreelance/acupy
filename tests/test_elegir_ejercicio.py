# SPDX-License-Identifier: GPL-3.0-or-later
"""test_elegir_ejercicio.py · EL1 a EL8, la densidad y los datos de Ejercicio y Sesion.

EL4 y EL5 son las que importan: con pocos ejercicios, excluir siempre los 5 últimos dejaría cero candidatos."""

import itertools
import unittest

import ajustes
from acupy_nucleo import Ejercicio, Sesion, densidad_de, elegir_ejercicio


class AzarQueSeVeSiSeUsa:
    """El azar de las pruebas: apunta cuántas veces se le llama y elige siempre la opción de esa posición."""

    def __init__(self, posicion=0):
        self.llamadas = 0
        self.posicion = posicion

    def choice(self, opciones):
        self.llamadas += 1
        return opciones[self.posicion]


def ejercicios(cuantos):
    """Ejercicios distintos, todos con un `{`, dos `:` y corchetes."""
    return [Ejercicio(f"x{n} = {{{n}: [{n}]}}", "tema") for n in range(cuantos)]


def elegir_veces(lista, debiles, veces, azar=None):
    sesion = Sesion()
    azar = AzarQueSeVeSiSeUsa() if azar is None else azar
    return (
        [elegir_ejercicio(lista, debiles, sesion, azar) for _ in range(veces)],
        sesion,
        azar,
    )


class PruebasDeElegirEjercicio(unittest.TestCase):
    def test_el4_con_tres_ejercicios_no_lanza_error_y_no_repite_ninguno_de_los_dos_ultimos(
        self,
    ):
        elegidos, _, _ = elegir_veces(ejercicios(3), set(), 12)
        for posicion, elegido in enumerate(elegidos):
            with self.subTest(posicion):
                self.assertNotIn(elegido, elegidos[max(0, posicion - 2) : posicion])

    def test_el4_con_dos_ejercicios_alternan(self):
        elegidos, _, _ = elegir_veces(ejercicios(2), set(), 8)
        for anterior, siguiente in itertools.pairwise(elegidos):
            self.assertIsNot(anterior, siguiente)

    def test_el4_con_cinco_o_seis_ejercicios_tampoco_se_queda_sin_candidatos(self):
        for cuantos in (4, 5, 6, 7):
            with self.subTest(cuantos):
                elegidos, _, _ = elegir_veces(ejercicios(cuantos), set(), 30)
                limite = min(ajustes.NO_REPETIR_LOS_ULTIMOS, cuantos - 1)
                for posicion, elegido in enumerate(elegidos):
                    self.assertNotIn(
                        elegido, elegidos[max(0, posicion - limite) : posicion]
                    )

    def test_el5_con_un_solo_ejercicio_lo_repite_sin_error(self):
        lista = ejercicios(1)
        elegidos, _, _ = elegir_veces(lista, set(), 5)
        self.assertEqual(elegidos, lista * 5)

    def test_el5_con_un_solo_ejercicio_y_debiles_tambien(self):
        lista = ejercicios(1)
        elegidos, _, _ = elegir_veces(lista, {"{"}, 4)
        self.assertEqual(elegidos, lista * 4)

    def test_el3_con_diez_ejercicios_ninguno_vuelve_dentro_de_los_5_anteriores(self):
        elegidos, _, _ = elegir_veces(ejercicios(10), {"{"}, 20)
        for posicion, elegido in enumerate(elegidos):
            with self.subTest(posicion):
                self.assertNotIn(
                    elegido,
                    elegidos[
                        max(0, posicion - ajustes.NO_REPETIR_LOS_ULTIMOS) : posicion
                    ],
                )

    def test_el1_dos_de_insistencia_y_uno_de_repaso(self):
        """El azar solo se usa en el repaso: se le llama en los turnos 3.º y 6.º (posiciones 2 y 5)."""
        lista, sesion, azar = ejercicios(10), Sesion(), AzarQueSeVeSiSeUsa()
        llamadas = []
        for _ in range(6):
            elegir_ejercicio(lista, {"{"}, sesion, azar)
            llamadas.append(azar.llamadas)
        self.assertEqual(llamadas, [0, 0, 1, 1, 1, 2])

    def test_el2_sin_debiles_todos_son_de_repaso(self):
        _, _, azar = elegir_veces(ejercicios(10), set(), 6)
        self.assertEqual(azar.llamadas, 6)

    def test_insistencia_sin_ningun_candidato_con_debiles_se_hace_repaso(self):
        """Hay débiles, pero ningún ejercicio tiene ninguno: no se elige «el primero», se hace repaso."""
        _, _, azar = elegir_veces(ejercicios(10), {"@"}, 3)
        self.assertEqual(azar.llamadas, 3)

    def test_el6_insistencia_elige_la_mayor_densidad_y_en_el_empate_el_primero_en_el_orden_de_carga(
        self,
    ):
        poca = Ejercicio("a = {}", "t")  # 1 débil entre 3 símbolos
        mucha = Ejercicio("b = {{x}}", "t")  # 2 débiles entre 5
        empate = Ejercicio("c = {{y}}", "t")  # igual que la anterior
        ninguna = Ejercicio("d = [1]", "t")  # ninguna
        lista = [poca, mucha, empate, ninguna]
        elegidos, _, _ = elegir_veces(lista, {"{"}, 2)
        self.assertIs(
            elegidos[0], mucha
        )  # la de mayor densidad; en el empate, la primera
        self.assertIs(elegidos[1], empate)  # la anterior ya está entre los últimos

    def test_el7_el_repaso_con_el_azar_fijado_elige_siempre_lo_mismo(self):
        lista = ejercicios(5)
        for _ in range(3):
            elegidos, _, _ = elegir_veces(
                lista, set(), 1, AzarQueSeVeSiSeUsa(posicion=1)
            )
            self.assertIs(elegidos[0], lista[1])

    def test_el8_un_ejercicio_saltado_cuenta_entre_los_recientes(self):
        lista = ejercicios(3)
        sesion, azar = Sesion(), AzarQueSeVeSiSeUsa()
        primero = elegir_ejercicio(
            lista, set(), sesion, azar
        )  # y se salta sin teclear nada
        self.assertIn(primero.texto, sesion.recientes)
        self.assertIsNot(elegir_ejercicio(lista, set(), sesion, azar), primero)

    def test_el9_dos_ejercicios_con_el_mismo_texto_no_dejan_a_elegir_sin_candidatos(
        self,
    ):
        """Los recientes se apartan por su texto: dos iguales cuentan como uno, y `k - 1` se mide en textos distintos."""
        for nombre, lista in (
            (
                "dos iguales",
                [Ejercicio("x = {1: 2}", "a"), Ejercicio("x = {1: 2}", "b")],
            ),
            (
                "dos iguales y uno distinto",
                [
                    Ejercicio("x = {1: 2}", "a"),
                    Ejercicio("x = {1: 2}", "b"),
                    Ejercicio("y = [3]", "c"),
                ],
            ),
            ("tres iguales", [Ejercicio("x = {1: 2}", "a")] * 3),
            (
                "tres iguales y dos distintos",
                [Ejercicio("x = {1: 2}", "a")] * 3 + ejercicios(2),
            ),
        ):
            for debiles in (set(), {"{"}):
                with self.subTest(nombre=nombre, debiles=debiles):
                    elegidos, _, _ = elegir_veces(lista, debiles, 12)
                    self.assertEqual(len(elegidos), 12)

    def test_el9_con_dos_textos_iguales_y_uno_distinto_los_dos_distintos_alternan(self):
        lista = [
            Ejercicio("x = {1: 2}", "a"),
            Ejercicio("x = {1: 2}", "b"),
            Ejercicio("y = [3]", "c"),
        ]
        elegidos, _, _ = elegir_veces(lista, set(), 8)
        for anterior, siguiente in itertools.pairwise(elegidos):
            self.assertNotEqual(anterior.texto, siguiente.texto)

    def test_el9_con_todos_los_textos_iguales_se_repite_sin_error(self):
        lista = [Ejercicio("x = {1: 2}", "a")] * 4
        elegidos, _, _ = elegir_veces(lista, set(), 5)
        self.assertEqual(len(elegidos), 5)

    def test_los_recientes_se_recortan_a_los_ultimos_5(self):
        _, sesion, _ = elegir_veces(ejercicios(10), set(), 9)
        self.assertEqual(len(sesion.recientes), ajustes.NO_REPETIR_LOS_ULTIMOS)

    def test_cada_eleccion_sube_el_turno(self):
        _, sesion, _ = elegir_veces(ejercicios(4), set(), 7)
        self.assertEqual(sesion.turno, 7)


class PruebasDeLaDensidad(unittest.TestCase):
    def test_un_debil_entre_tres_simbolos(self):
        self.assertAlmostEqual(densidad_de(Ejercicio("a = {}", "t"), {"{"}), 1 / 3)

    def test_sin_debiles_o_con_un_debil_que_no_esta_en_el_ejercicio_es_cero(self):
        ejercicio = Ejercicio("a = {}", "t")
        self.assertEqual(densidad_de(ejercicio, set()), 0)
        self.assertEqual(densidad_de(ejercicio, {"@"}), 0)

    def test_si_todos_los_simbolos_son_debiles_es_uno(self):
        self.assertEqual(densidad_de(Ejercicio("a = {}", "t"), {"=", "{", "}"}), 1)

    def test_un_ejercicio_sin_simbolos_no_divide_por_cero(self):
        self.assertEqual(densidad_de(Ejercicio("abc", "t"), {"{"}), 0)


class PruebasDeLosDatos(unittest.TestCase):
    def test_ejercicio_la_sangria_no_se_teclea(self):
        ejercicio = Ejercicio("if x:\n    return {}", "t")
        self.assertEqual(ejercicio.objetivo, "if x:\nreturn {}")
        self.assertEqual(ejercicio.sangrias, [0, 4])
        self.assertEqual(ejercicio.lineas, ["if x:", "    return {}"])

    def test_ejercicio_cuenta_los_simbolos_y_solo_los_simbolos(self):
        ejercicio = Ejercicio("x = {1: 2, 3: 4}", "t")
        self.assertEqual(
            ejercicio.apariciones, {"=": 1, "{": 1, ":": 2, ",": 1, "}": 1}
        )
        self.assertEqual(ejercicio.simbolos, {"=", "{", ":", ",", "}"})

    def test_sesion_empieza_vacia(self):
        sesion = Sesion()
        self.assertEqual(
            (sesion.turno, sesion.terminados, sesion.saltados, sesion.recientes),
            (0, 0, 0, []),
        )
        self.assertTrue(sesion.puede_guardar)
        self.assertEqual(
            (
                sesion.pista_dada,
                sesion.guardando,
                sesion.repintar,
                sesion.intento_en_curso,
            ),
            (False, False, False, None),
        )

    def test_dos_sesiones_no_comparten_la_lista_de_recientes(self):
        una, otra = Sesion(), Sesion()
        una.recientes.append("x")
        self.assertEqual(otra.recientes, [])


if __name__ == "__main__":
    unittest.main()
