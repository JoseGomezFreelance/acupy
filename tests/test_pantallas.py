# SPDX-License-Identifier: GPL-3.0-or-later
"""test_pantallas.py · las pantallas: pintar_ejercicio y pintar_avisos, más esperar_tecla.

Las pantallas se pintan sobre un io.StringIO, así que no hace falta terminal. Cada una se pinta ENTERA cada vez."""

import io
import os
import re
import unittest

import acupy_terminal as terminal
import ajustes
from acupy_nucleo import Ejercicio, Evento, Sesion, nuevo_intento, procesar_evento

SIN_ESCAPES = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
COLORES = re.compile(r"\x1b\[3[0-7]m")


def sin_escapes(texto):
    return SIN_ESCAPES.sub("", texto)


def pantalla(funcion, *argumentos, **opciones):
    salida = io.StringIO()
    funcion(*argumentos, salida, **opciones)
    return salida.getvalue()


def teclear(intento, teclas, instante_inicial=0):
    for posicion, tecla in enumerate(teclas):
        procesar_evento(intento, Evento(tecla, instante_inicial + 100 * posicion))


class ConColor(unittest.TestCase):
    """Las pantallas leen terminal.CON_COLOR cada vez que se pintan: se fija a lo que cada prueba necesita."""

    con_color = False

    def setUp(self):
        anterior = terminal.CON_COLOR
        terminal.CON_COLOR = self.con_color
        self.addCleanup(setattr, terminal, "CON_COLOR", anterior)


class SinColor(ConColor):
    con_color = False


class ConColorPuesto(ConColor):
    con_color = True


EJEMPLO = Ejercicio("if x:\n    return {1: 2}", "demo")


def sesion_en_el_turno_uno():
    sesion = Sesion()
    sesion.turno = 1
    return sesion


class PruebasDeTextoDeLasTeclas(unittest.TestCase):
    def test_el_texto_de_la_linea_de_abajo(self):
        self.assertEqual(
            terminal.texto_de_las_teclas([("\n", "siguiente"), ("q", "salir")]),
            "Intro: siguiente · q: salir",
        )
        self.assertEqual(
            terminal.texto_de_las_teclas([("ctrl-n", "saltar"), ("ctrl-c", "salir")]),
            "Ctrl-N: saltar · Ctrl-C: salir",
        )

    def test_una_sola_tecla(self):
        self.assertEqual(
            terminal.texto_de_las_teclas([("\n", "empezar")]), "Intro: empezar"
        )

    def test_fi7_la_pantalla_dice_las_teclas_que_dicen_los_ajustes(self):
        anterior = ajustes.TECLA_PARA_SALIR
        ajustes.TECLA_PARA_SALIR = "x"
        self.addCleanup(setattr, ajustes, "TECLA_PARA_SALIR", anterior)
        self.assertEqual(
            terminal.texto_de_las_teclas(
                [
                    (ajustes.TECLA_PARA_SEGUIR, "siguiente"),
                    (ajustes.TECLA_PARA_SALIR, "salir"),
                ]
            ),
            "Intro: siguiente · x: salir",
        )


class PruebasDelEjercicioEnCurso(SinColor):
    def test_pa1_dice_el_titulo_el_tema_el_texto_y_las_teclas_leidas_de_los_ajustes(
        self,
    ):
        texto = sin_escapes(
            pantalla(
                terminal.pintar_ejercicio,
                EJEMPLO,
                nuevo_intento(EJEMPLO),
                sesion_en_el_turno_uno(),
            )
        )
        self.assertIn("ACUPY · ejercicio 1", texto)
        self.assertIn("tema: demo", texto)
        self.assertIn("    if x:", texto)
        self.assertIn(
            "        return {1: 2}", texto
        )  # la sangría se ve, con el margen de la pantalla
        self.assertIn("Ctrl-N: saltar · Ctrl-C: salir", texto)
        self.assertIn("0 de 19 caracteres · 0 fallos", texto)

    def test_el_numero_del_ejercicio_es_el_turno_de_la_sesion(self):
        sesion = Sesion()
        sesion.turno = 7
        self.assertIn(
            "ejercicio 7",
            sin_escapes(
                pantalla(
                    terminal.pintar_ejercicio, EJEMPLO, nuevo_intento(EJEMPLO), sesion
                )
            ),
        )

    def test_el_titulo_pone_el_tema_a_la_derecha_en_el_ancho_minimo(self):
        primera = sin_escapes(
            pantalla(
                terminal.pintar_ejercicio,
                EJEMPLO,
                nuevo_intento(EJEMPLO),
                sesion_en_el_turno_uno(),
            )
        ).split("\n")[0]
        self.assertEqual(len(primera), ajustes.COLUMNAS_MINIMAS)
        self.assertTrue(primera.rstrip().endswith("tema: demo"))

    def test_ninguna_linea_pasa_del_ancho_minimo(self):
        largo = Ejercicio(
            "resultado = [a, b, c] + {d: e} + (f, g) + h[0] + i.j(k) + l * m - n / o % p",
            "un-tema-con-nombre-largo",
        )
        for linea in sin_escapes(
            pantalla(
                terminal.pintar_ejercicio,
                largo,
                nuevo_intento(largo),
                sesion_en_el_turno_uno(),
            )
        ).split("\n"):
            self.assertLessEqual(len(linea), ajustes.COLUMNAS_MINIMAS, linea)

    def test_borra_la_pantalla_antes_de_pintar(self):
        self.assertTrue(
            pantalla(
                terminal.pintar_ejercicio,
                EJEMPLO,
                nuevo_intento(EJEMPLO),
                sesion_en_el_turno_uno(),
            ).startswith("\x1b[2J\x1b[H")
        )

    def test_pa7_pintar_dos_veces_la_misma_pantalla_da_lo_mismo(self):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "if")
        sesion = sesion_en_el_turno_uno()
        self.assertEqual(
            pantalla(terminal.pintar_ejercicio, EJEMPLO, intento, sesion),
            pantalla(terminal.pintar_ejercicio, EJEMPLO, intento, sesion),
        )

    def test_los_intros_se_ven_al_final_de_cada_linea_menos_la_ultima(self):
        texto = sin_escapes(
            pantalla(
                terminal.pintar_ejercicio,
                EJEMPLO,
                nuevo_intento(EJEMPLO),
                sesion_en_el_turno_uno(),
            )
        )
        lineas = [
            linea
            for linea in texto.split("\n")
            if "if x:" in linea or "return" in linea
        ]
        self.assertTrue(lineas[0].rstrip().endswith("↵"))
        self.assertFalse(lineas[1].rstrip().endswith("↵"))

    def test_el_siguiente_caracter_va_en_inverso_aunque_no_haya_color(self):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "i")
        self.assertIn(
            "\x1b[7mf\x1b[0m",
            pantalla(
                terminal.pintar_ejercicio, EJEMPLO, intento, sesion_en_el_turno_uno()
            ),
        )

    def test_sin_color_no_sale_ninguna_secuencia_de_color(self):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "ifx")
        self.assertIsNone(
            COLORES.search(
                pantalla(
                    terminal.pintar_ejercicio,
                    EJEMPLO,
                    intento,
                    sesion_en_el_turno_uno(),
                )
            )
        )

    def test_pa4_el_fallo_se_marca_con_un_simbolo_bajo_el_caracter_cuando_no_hay_color(
        self,
    ):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "if")
        teclear(intento, "x", 500)  # tocaba un espacio: fallo
        lineas = sin_escapes(
            pantalla(
                terminal.pintar_ejercicio, EJEMPLO, intento, sesion_en_el_turno_uno()
            )
        ).split("\n")
        fila = next(i for i, linea in enumerate(lineas) if "if x:" in linea)
        columna_del_espacio = lineas[fila].index("if x:") + len("if")
        self.assertEqual(lineas[fila + 1].index("^"), columna_del_espacio)
        self.assertEqual(lineas[fila + 1].count("^"), 1)

    def test_sin_fallos_no_hay_linea_de_marcas(self):
        lineas = sin_escapes(
            pantalla(
                terminal.pintar_ejercicio,
                EJEMPLO,
                nuevo_intento(EJEMPLO),
                sesion_en_el_turno_uno(),
            )
        ).split("\n")
        self.assertFalse(
            any(linea.strip() and set(linea.strip()) == {"^"} for linea in lineas)
        )

    def test_cuenta_los_fallos_en_singular_y_en_plural(self):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "z")
        self.assertIn(
            "1 fallo",
            sin_escapes(
                pantalla(
                    terminal.pintar_ejercicio,
                    EJEMPLO,
                    intento,
                    sesion_en_el_turno_uno(),
                )
            ),
        )
        self.assertNotIn(
            "1 fallos",
            sin_escapes(
                pantalla(
                    terminal.pintar_ejercicio,
                    EJEMPLO,
                    intento,
                    sesion_en_el_turno_uno(),
                )
            ),
        )
        teclear(intento, "i", 500)
        teclear(intento, "z", 600)
        self.assertIn(
            "2 fallos",
            sin_escapes(
                pantalla(
                    terminal.pintar_ejercicio,
                    EJEMPLO,
                    intento,
                    sesion_en_el_turno_uno(),
                )
            ),
        )

    def test_cuenta_los_caracteres_acertados(self):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "if x")
        self.assertIn(
            "4 de 19 caracteres",
            sin_escapes(
                pantalla(
                    terminal.pintar_ejercicio,
                    EJEMPLO,
                    intento,
                    sesion_en_el_turno_uno(),
                )
            ),
        )

    def test_al_terminar_la_linea_de_abajo_dice_las_teclas_de_seguir_y_salir(self):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, EJEMPLO.objetivo)
        self.assertTrue(intento.terminado)
        texto = sin_escapes(
            pantalla(
                terminal.pintar_ejercicio,
                EJEMPLO,
                intento,
                sesion_en_el_turno_uno(),
                terminado=True,
            )
        )
        self.assertIn("Terminado", texto)
        self.assertIn("Intro: siguiente · q: salir", texto)
        self.assertNotIn("Ctrl-N: saltar", texto)

    def test_fi7_cambiar_las_teclas_en_los_ajustes_cambia_lo_que_dice_la_pantalla(self):
        for nombre, valor in (("TECLA_PARA_SALIR", "x"), ("TECLA_PARA_SEGUIR", "s")):
            anterior = getattr(ajustes, nombre)
            setattr(ajustes, nombre, valor)
            self.addCleanup(setattr, ajustes, nombre, anterior)
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, EJEMPLO.objetivo)
        texto = sin_escapes(
            pantalla(
                terminal.pintar_ejercicio,
                EJEMPLO,
                intento,
                sesion_en_el_turno_uno(),
                terminado=True,
            )
        )
        self.assertIn("s: siguiente · x: salir", texto)
        anterior = ajustes.TECLA_PARA_SALTAR
        ajustes.TECLA_PARA_SALTAR = "ctrl-k"
        self.addCleanup(setattr, ajustes, "TECLA_PARA_SALTAR", anterior)
        self.assertIn(
            "ctrl-k: saltar",
            sin_escapes(
                pantalla(
                    terminal.pintar_ejercicio,
                    EJEMPLO,
                    nuevo_intento(EJEMPLO),
                    sesion_en_el_turno_uno(),
                )
            ),
        )

    def test_la_posicion_de_un_fallo_ya_corregido_sigue_marcada(self):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "ix")
        teclear(intento, "f", 500)
        lineas = sin_escapes(
            pantalla(
                terminal.pintar_ejercicio, EJEMPLO, intento, sesion_en_el_turno_uno()
            )
        ).split("\n")
        self.assertTrue(
            any(set(linea.strip()) == {"^"} for linea in lineas if linea.strip())
        )


class PruebasConColor(ConColorPuesto):
    def test_lo_acertado_en_verde_y_el_titulo_en_amarillo(self):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "if")
        texto = pantalla(
            terminal.pintar_ejercicio, EJEMPLO, intento, sesion_en_el_turno_uno()
        )
        self.assertIn("\x1b[32mi\x1b[0m", texto)
        self.assertIn("\x1b[33m", texto)

    def test_un_acierto_en_una_posicion_con_fallo_previo_sale_en_amarillo_y_el_fallo_actual_en_inverso_rojo(
        self,
    ):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "z")  # fallo en la posición 0, todavía sin corregir
        texto = pantalla(
            terminal.pintar_ejercicio, EJEMPLO, intento, sesion_en_el_turno_uno()
        )
        self.assertIn("\x1b[7m\x1b[31mi\x1b[0m", texto)
        teclear(intento, "i", 500)
        self.assertIn(
            "\x1b[33mi\x1b[0m",
            pantalla(
                terminal.pintar_ejercicio, EJEMPLO, intento, sesion_en_el_turno_uno()
            ),
        )

    def test_con_color_no_hace_falta_la_linea_de_marcas(self):
        intento = nuevo_intento(EJEMPLO)
        teclear(intento, "z")
        lineas = sin_escapes(
            pantalla(
                terminal.pintar_ejercicio, EJEMPLO, intento, sesion_en_el_turno_uno()
            )
        ).split("\n")
        self.assertFalse(
            any(linea.strip() and set(linea.strip()) == {"^"} for linea in lineas)
        )


class PruebasDeLosAvisos(SinColor):
    def test_pa3_con_14_avisos_se_ven_10_y_una_linea_de_cuantos_mas(self):
        avisos = [f"malos.txt · ejercicio {n}: no vale" for n in range(1, 15)]
        texto = sin_escapes(pantalla(terminal.pintar_avisos, avisos))
        self.assertIn("AVISOS DE CARGA (14)", texto)
        self.assertEqual(texto.count("  ! "), ajustes.MAXIMO_DE_AVISOS)
        self.assertIn("y 4 más", texto)
        self.assertIn("ejercicio 10:", texto)
        self.assertNotIn("ejercicio 11:", texto)

    def test_con_3_avisos_se_ven_los_3_y_ninguna_linea_de_mas(self):
        texto = sin_escapes(pantalla(terminal.pintar_avisos, ["uno", "dos", "tres"]))
        self.assertEqual(texto.count("  ! "), 3)
        self.assertNotIn(" más", texto)

    def test_la_linea_de_abajo_dice_la_tecla_de_empezar(self):
        self.assertIn(
            "Intro: empezar", sin_escapes(pantalla(terminal.pintar_avisos, ["uno"]))
        )

    def test_un_aviso_largo_se_recorta_al_ancho_de_la_pantalla(self):
        texto = sin_escapes(pantalla(terminal.pintar_avisos, ["x" * 300]))
        for linea in texto.split("\n"):
            self.assertLessEqual(len(linea), ajustes.COLUMNAS_MINIMAS)

    def test_borra_la_pantalla_y_se_puede_repintar(self):
        salida = pantalla(terminal.pintar_avisos, ["uno"])
        self.assertTrue(salida.startswith("\x1b[2J\x1b[H"))
        self.assertEqual(salida, pantalla(terminal.pintar_avisos, ["uno"]))


class PruebasDeLasLineasDeAviso(SinColor):
    """Los avisos se ven en dos sitios (la pantalla de avisos y, bajo el mensaje, cuando no hay ejercicios): salen de una sola función."""

    def test_hasta_diez_avisos_y_una_linea_de_cuantos_mas(self):
        avisos = [f"malos.txt · ejercicio {n}: no vale" for n in range(1, 15)]
        lineas = terminal.lineas_de_los_avisos(avisos)
        self.assertEqual(len(lineas), ajustes.MAXIMO_DE_AVISOS + 1)
        self.assertEqual(lineas[0], "  ! malos.txt · ejercicio 1: no vale")
        self.assertEqual(
            lineas[ajustes.MAXIMO_DE_AVISOS - 1],
            "  ! malos.txt · ejercicio 10: no vale",
        )
        self.assertEqual(lineas[-1], "  y 4 más")

    def test_con_justo_diez_no_hay_linea_de_mas(self):
        lineas = terminal.lineas_de_los_avisos(
            [f"a {n}" for n in range(ajustes.MAXIMO_DE_AVISOS)]
        )
        self.assertEqual(len(lineas), ajustes.MAXIMO_DE_AVISOS)
        self.assertFalse(any("más" in linea for linea in lineas))

    def test_con_once_sale_y_1_mas(self):
        self.assertEqual(
            terminal.lineas_de_los_avisos(
                [f"a {n}" for n in range(ajustes.MAXIMO_DE_AVISOS + 1)]
            )[-1],
            "  y 1 más",
        )

    def test_sin_avisos_no_hay_lineas(self):
        self.assertEqual(terminal.lineas_de_los_avisos([]), [])

    def test_un_aviso_largo_se_parte_al_ancho_de_la_pantalla_y_no_pierde_nada(self):
        lineas = terminal.lineas_de_los_avisos(["x" * 300])
        for linea in lineas:
            self.assertLessEqual(len(linea), ajustes.COLUMNAS_MINIMAS)
        self.assertEqual(
            "".join(linea.strip().lstrip("!").strip() for linea in lineas), "x" * 300
        )

    def test_una_ruta_larga_en_un_aviso_sale_entera_en_la_linea_de_abajo(self):
        ruta = "/home/quien-practica/proyectos/programas-de-practica/acupy/data/textos"
        lineas = terminal.lineas_de_los_avisos(
            [f"practicando con los ejemplos; tus textos van en {ruta}"]
        )
        self.assertGreater(len(lineas), 1)
        self.assertIn(ruta, "".join(linea.strip() for linea in lineas).replace("!", ""))
        self.assertTrue(
            all(linea.startswith("    ") for linea in lineas[1:]),
            "la continuación va sangrada",
        )

    def test_la_pantalla_de_avisos_usa_las_mismas_lineas(self):
        avisos = [f"malos.txt · ejercicio {n}: no vale" for n in range(1, 13)]
        pantalla_de_avisos = sin_escapes(pantalla(terminal.pintar_avisos, avisos))
        for linea in terminal.lineas_de_los_avisos(avisos):
            self.assertIn(linea, pantalla_de_avisos)

    def test_sin_color_las_lineas_no_llevan_secuencias_de_escape(self):
        for linea in terminal.lineas_de_los_avisos(["uno", "dos"]):
            self.assertEqual(linea, sin_escapes(linea))


class PruebasDeLaBarra(unittest.TestCase):
    def test_diez_fragmentos_y_el_tanto_por_ciento(self):
        self.assertEqual(terminal.dibujar_barra(0.96), "[█████████░] 96%")
        self.assertEqual(terminal.dibujar_barra(1), "[██████████] 100%")
        self.assertEqual(terminal.dibujar_barra(0), "[░░░░░░░░░░] 0%")
        self.assertEqual(terminal.dibujar_barra(0.5), "[█████░░░░░] 50%")

    def test_la_barra_siempre_tiene_diez_fragmentos(self):
        for proporcion in (0, 0.01, 0.099, 0.1, 0.55, 0.95, 0.999, 1):
            barra = terminal.dibujar_barra(proporcion)
            self.assertEqual(
                barra.count("█") + barra.count("░"),
                terminal.FRAGMENTOS_DE_LA_BARRA,
                proporcion,
            )


class PruebasDelResultado(SinColor):
    """La pantalla del final de un ejercicio: velocidad, precisión, símbolos fallados y las teclas."""

    def resultado(self, ppm=41.2, precision=0.964, activo=38.5):
        return {"ppm": ppm, "precision": precision, "activo": activo}

    def intento_con_fallos(self, *simbolos):
        intento = nuevo_intento(Ejercicio("x = {1: 2}", "t"))
        for simbolo in simbolos:
            intento.fallos[simbolo] = 1
        return intento

    def pintar(self, intento=None, sesion=None, **resultado):
        return sin_escapes(
            pantalla(
                terminal.pintar_resultado,
                self.resultado(**resultado),
                intento or self.intento_con_fallos(),
                sesion or Sesion(),
            )
        )

    def test_dice_la_velocidad_la_precision_con_su_barra_y_las_teclas(self):
        texto = self.pintar()
        self.assertIn("EJERCICIO TERMINADO", texto)
        self.assertIn("velocidad   41 ppm", texto)
        self.assertIn("precisión   [█████████░] 96%", texto)
        self.assertIn("Intro: siguiente · q: salir", texto)

    def test_los_simbolos_en_que_se_fallo_salen_ordenados_y_separados(self):
        self.assertIn(
            "símbolos en que se falló:  (  {",
            self.pintar(self.intento_con_fallos("{", "(")),
        )

    def test_sin_fallos_dice_ninguno(self):
        self.assertIn("símbolos en que se falló:  ninguno", self.pintar())

    def test_un_simbolo_con_cero_fallos_no_cuenta(self):
        intento = self.intento_con_fallos()
        intento.fallos["{"] = 0
        self.assertIn("ninguno", self.pintar(intento))

    def test_la_linea_de_no_se_guarda_solo_sale_si_no_se_puede_guardar(self):
        self.assertNotIn("no se guarda", self.pintar())
        sesion = Sesion()
        sesion.puede_guardar, sesion.motivo_de_no_guardar = (
            False,
            "no hay permiso de escritura en la carpeta de datos",
        )
        self.assertIn(
            "no se guarda: no hay permiso de escritura en la carpeta de datos",
            self.pintar(sesion=sesion),
        )

    def test_las_teclas_se_leen_de_los_ajustes_en_ese_momento(self):
        anterior = (ajustes.TECLA_PARA_SEGUIR, ajustes.TECLA_PARA_SALIR)
        ajustes.TECLA_PARA_SEGUIR, ajustes.TECLA_PARA_SALIR = "s", "x"
        self.addCleanup(
            lambda: (
                setattr(ajustes, "TECLA_PARA_SEGUIR", anterior[0]),
                setattr(ajustes, "TECLA_PARA_SALIR", anterior[1]),
            )
        )
        self.assertIn("s: siguiente · x: salir", self.pintar())

    def test_se_pinta_entera_limpiando_la_pantalla(self):
        self.assertTrue(
            pantalla(
                terminal.pintar_resultado,
                self.resultado(),
                self.intento_con_fallos(),
                Sesion(),
            ).startswith(terminal.LIMPIAR_LA_PANTALLA)
        )

    def test_no_cabe_mas_ancho_que_la_terminal_minima(self):
        for linea in self.pintar().split("\n"):
            self.assertLessEqual(len(linea), ajustes.COLUMNAS_MINIMAS)

    def test_una_velocidad_cero_se_enseña_sin_dividir_ni_romper(self):
        self.assertIn(
            "velocidad   0 ppm", self.pintar(ppm=0.0, precision=0.0, activo=0)
        )


class PruebasDelResumen(SinColor):
    """La pantalla del resumen de salida: se imprime y no lee ninguna tecla."""

    def resumen(self, **cambios):
        datos = {
            "terminados": 5,
            "saltados": 2,
            "ppm": 38.4,
            "precision": 0.94,
            "debiles": ["{", "[", "@"],
            "sin_textos": ["@"],
        }
        datos.update(cambios)
        return datos

    def pintar(self, **cambios):
        return sin_escapes(pantalla(terminal.pintar_resumen, self.resumen(**cambios)))

    def test_trae_lo_de_5_2(self):
        texto = self.pintar()
        for esperado in (
            "RESUMEN DE LA SESIÓN",
            "ejercicios terminados   5",
            "ejercicios saltados     2",
            "velocidad media         38 ppm",
            "precisión media         [█████████░] 94%",
            "símbolos débiles ahora  {  [  @",
            "no hay textos con  @ : genera más",
        ):
            self.assertIn(esperado, texto)

    def test_sin_ningun_terminado_las_dos_medias_lo_dicen_sin_dividir_por_cero(self):
        texto = self.pintar(terminados=0, ppm=None, precision=None)
        self.assertEqual(texto.count("ningún ejercicio terminado"), 2)
        self.assertNotIn("ppm", texto)

    def test_sin_debiles_dice_ninguno_y_no_saca_la_linea_de_sin_textos(self):
        texto = self.pintar(debiles=[], sin_textos=[])
        self.assertIn("símbolos débiles ahora  ninguno", texto)
        self.assertNotIn("no hay textos con", texto)

    def test_la_linea_de_no_hay_textos_solo_sale_si_algun_debil_no_esta_en_ningun_ejercicio(
        self,
    ):
        self.assertNotIn("no hay textos con", self.pintar(sin_textos=[]))

    def test_no_limpia_la_pantalla_se_imprime_para_que_quede_en_el_historial_de_la_ventana(
        self,
    ):
        salida = pantalla(terminal.pintar_resumen, self.resumen())
        self.assertNotIn(terminal.LIMPIAR_LA_PANTALLA, salida)
        self.assertTrue(salida.endswith("\n"))

    def test_no_lee_ninguna_tecla(self):
        import inspect

        self.assertNotIn(
            "leer_tecla",
            inspect.getsource(terminal.pintar_resumen)
            + inspect.getsource(terminal.componer_resumen),
        )


class PruebasDeEsperarTecla(unittest.TestCase):
    def tuberia(self, enviado):
        lectura, escritura = os.pipe()
        self.addCleanup(os.close, lectura)
        self.addCleanup(os.close, escritura)
        os.write(escritura, enviado)
        return lectura

    def test_ignora_las_que_no_valen_y_devuelve_la_primera_que_si(self):
        lectura = self.tuberia(b"zq\x7f\x1b[A\n")
        self.assertEqual(terminal.esperar_tecla(lectura, ["\n"]), "\n")

    def test_la_tecla_de_salir_tambien_vale_si_se_pide(self):
        lectura = self.tuberia(b"\nq")
        self.assertEqual(terminal.esperar_tecla(lectura, ["\n", "q"]), "\n")
        self.assertEqual(terminal.esperar_tecla(lectura, ["\n", "q"]), "q")

    def test_ctrl_d_siempre_vale(self):
        lectura = self.tuberia(b"abc\x04")
        self.assertEqual(terminal.esperar_tecla(lectura, ["\n"]), "ctrl-d")

    def test_ctrl_n_no_vale_en_una_pantalla_que_no_lo_pide(self):
        lectura = self.tuberia(b"\x0e\n")
        self.assertEqual(terminal.esperar_tecla(lectura, ["\n"]), "\n")


if __name__ == "__main__":
    unittest.main()
