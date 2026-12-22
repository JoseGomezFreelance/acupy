# SPDX-License-Identifier: GPL-3.0-or-later
"""test_acupy.py · Acupy de verdad: arranca, enseña un ejercicio y devuelve bien la terminal.

Cada prueba lanza `acupy.py` de verdad, en una pseudo-terminal propia, desde una copia del programa en una carpeta temporal:
así su `data/` es de la copia. Ninguna toca la terminal de quien las ejecuta, ni sus ficheros: todo desaparece al acabar,
aunque falle."""

import ast
import contextlib
import fcntl
import io
import json
import os
import pty
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from unittest import mock

import acupy
import acupy_terminal
import ajustes
from acupy_nucleo import huella_de
from test_acupy_terminal import (
    atributos_tras_salir,
    en_crudo,
    esperar,
    leer_hasta,
    limpiar,
    poner_tamano,
)

RAIZ = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)  # la carpeta del programa, encima de tests/
SRC = os.path.join(RAIZ, "src")  # donde están los módulos
MODULOS_DEL_PROGRAMA = (
    "acupy.py",
    "acupy_ficheros.py",
    "acupy_nucleo.py",
    "acupy_terminal.py",
    "ajustes.py",
)
FILAS_DE_LA_VENTANA = 24
COLUMNAS_DE_LA_VENTANA = ajustes.COLUMNAS_MINIMAS + 20
SOLO_EN_UNIX = unittest.skipUnless(
    sys.platform in ("linux", "darwin"),
    "las pruebas con pty necesitan una terminal de Unix (macOS o Linux)",
)
SIN_ESCAPES = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

UNO = "x = {1: 2}\ny = [3, 4]"
OTRO = "def f(a):\n    return a[0] + 1"
REINICIO = "\x1b[0m\x1b[?25h"
VECES_QUE_SE_ARRANCA_PARA_QUE_EL_AZAR_NO_ENGANE = 5

# Un programa de juguete que arranca Acupy de verdad pero hace LENTA una de sus piezas, para poder pulsar Ctrl-C justo en mitad.
EL_PROGRAMA_LENTO = """import sys, time
sys.path.insert(0, %(raiz)r)
import acupy, acupy_ficheros

def lenta(*argumentos, **opciones):
    print("CARGANDO", flush=True)
    time.sleep(20)

%(parche)s
sys.exit(acupy.main([]))
"""
DESPUES_DE_INSTALAR_LAS_SENALES = """instalar_de_verdad = acupy.terminal.instalar_senales

def instalar_y_esperar(*argumentos, **opciones):
    instalar_de_verdad(*argumentos, **opciones)      # las señales YA están instaladas: es el momento del hueco entre los dos try
    print("CARGANDO", flush=True)
    time.sleep(20)

acupy.terminal.instalar_senales = instalar_y_esperar"""
PARCHES = {
    "la comprobación de los ajustes": "acupy.comprobar_ajustes = lenta",
    "la lectura de un fichero de textos": "acupy_ficheros.leer_texto_del_fichero = lenta",
    "la instalación de las señales": "acupy.terminal.instalar_senales = lenta",
    "justo después de instalar las señales": DESPUES_DE_INSTALAR_LAS_SENALES,
    "la entrada en modo crudo": "acupy.terminal.entrar_en_modo_crudo = lenta",
}


def sin_escapes(texto):
    return SIN_ESCAPES.sub("", texto)


def terminal_barra(proporcion):
    return acupy_terminal.dibujar_barra(proporcion)


def salida_de(proceso, maestro, plazo=0.3):
    """Todo lo que escribió el hijo y nadie había mirado todavía: lo que `esperar` fue leyendo y lo que quede en la terminal."""
    return leer_hasta(maestro, "\x00", plazo)[0]


def objetivo_de(texto):
    return "\n".join(linea.lstrip(" ") for linea in texto.split("\n"))


class PruebasDelArranque(unittest.TestCase):
    def test_con_un_python_antiguo_sale_con_2_y_una_linea_antes_de_mirar_la_terminal(
        self,
    ):
        errores = io.StringIO()
        with (
            mock.patch.object(sys, "version_info", (3, 11, 9)),
            mock.patch("acupy_terminal.comprobar_terminal") as mirar_la_terminal,
            contextlib.redirect_stderr(errores),
        ):
            mirar_la_terminal.side_effect = acupy.SinTerminal("no se llega aquí")
            codigo = acupy.main([])
        self.assertEqual(codigo, 2)
        self.assertEqual(
            errores.getvalue(),
            "Acupy necesita Python 3.12 o posterior; este es el 3.11.9.\n",
        )
        mirar_la_terminal.assert_not_called()


@SOLO_EN_UNIX
class PruebasDelPrograma(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.programa = os.path.join(
            self.temporal.name, "acupy"
        )  # una copia del programa, con sus textos de serie
        self.src = os.path.join(
            self.programa, "src"
        )  # la copia tiene la misma forma: src/, textos/, data/
        os.makedirs(self.src)
        for nombre in MODULOS_DEL_PROGRAMA:
            shutil.copy(os.path.join(SRC, nombre), self.src)
        shutil.copytree(
            os.path.join(RAIZ, "textos"), os.path.join(self.programa, "textos")
        )
        self.datos = os.path.join(
            self.programa, "data"
        )  # la carpeta de datos de la copia; todavía no existe
        self.pendiente = ""  # lo que `teclear` ha ido leyendo de la pantalla y `ver` todavía no ha mirado

    def banco(self, *ejercicios, nombre="banco.txt"):
        os.makedirs(os.path.join(self.datos, "textos"), exist_ok=True)
        with open(
            os.path.join(self.datos, "textos", nombre), "w", encoding="utf-8"
        ) as fichero:
            fichero.write("\n---\n".join(ejercicios) + "\n")

    def arrancar(self, columnas=COLUMNAS_DE_LA_VENTANA, entorno=None, orden=None):
        """Lanza la copia de acupy.py en su propia pseudo-terminal y deja programada su limpieza aunque la prueba falle.
        `orden` sustituye a todo el comando."""
        maestro, esclavo = pty.openpty()
        poner_tamano(esclavo, FILAS_DE_LA_VENTANA, columnas)
        variables = dict(os.environ)
        variables.pop("NO_COLOR", None)
        variables.update(entorno or {})
        orden = orden or [sys.executable, os.path.join(self.src, "acupy.py")]
        proceso = subprocess.Popen(
            orden,
            stdin=esclavo,
            stdout=esclavo,
            stderr=esclavo,
            start_new_session=True,
            # La pseudo-terminal pasa a ser la terminal de control del hijo, como una
            # ventana de verdad. `preexec_fn` solo es peligroso con hilos, y las pruebas
            # no abren ninguno.
            preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0),  # noqa: PLW1509
            close_fds=True,
            cwd=RAIZ,
            env=variables,
        )
        proceso.maestro_de_la_prueba = maestro
        self.addCleanup(limpiar, proceso, maestro, esclavo)
        return proceso, maestro, esclavo

    def ver(self, maestro, texto, plazo=3.0):
        """Lee hasta que aparece el texto (sin las secuencias de escape). Devuelve todo lo leído, incluido lo que `teclear` fue leyendo."""
        acumulado, self.pendiente = self.pendiente, ""
        inicio = time.monotonic()
        while time.monotonic() - inicio < plazo and texto not in sin_escapes(acumulado):
            leido, _ = leer_hasta(maestro, "\x00", plazo=0.1)
            acumulado += leido
            if texto in sin_escapes(acumulado):
                break
        return acumulado

    def comprobar_la_terminal_tras_salir(
        self, esclavo, maestro, original, mensaje=None
    ):
        actuales = atributos_tras_salir(esclavo, maestro)
        if actuales is not None:
            self.assertEqual(actuales, original, mensaje)

    def comprobar_que_no_queda_en_crudo(self, esclavo, maestro):
        actuales = atributos_tras_salir(esclavo, maestro)
        if actuales is not None:
            self.assertFalse(en_crudo(actuales))

    def quitar_los_ejemplos(self):
        """Quita a la copia del programa sus `textos/`: así no hay textos de serie a los que recurrir."""
        shutil.rmtree(os.path.join(self.programa, "textos"))

    def avisos_que_da_la_carga(self):
        """Los avisos que da cargar_textos sobre el banco de la prueba, calculados aparte: lo que tiene que verse en pantalla."""
        from acupy_ficheros import cargar_textos
        from acupy_nucleo import SinEjercicios

        try:
            cargar_textos(self.datos)
        except SinEjercicios as error:
            return error.avisos
        self.fail("el banco de la prueba tenía que quedarse sin ejercicios válidos")

    def teclear(self, maestro, texto):
        """Teclea el ejercicio leyendo la pantalla según se pinta: el programa escribe unos 600 bytes por tecla y el búfer de una
        pseudo-terminal de macOS es de 1 KB, así que sin leer, el programa y la prueba se bloquean uno a otro. Lo leído se guarda
        para el `ver` siguiente."""
        for caracter in objetivo_de(texto):
            os.write(maestro, b"\r" if caracter == "\n" else caracter.encode())
            self.pendiente += leer_hasta(maestro, "\x00", plazo=0.01)[0]

    # ------------------------------------------------------------ lo esencial

    def test_arranca_enseña_un_ejercicio_del_banco_y_con_la_tecla_de_salir_la_terminal_queda_como_estaba(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        visto = self.ver(maestro, "y = [3, 4]")
        pantalla = sin_escapes(visto)
        self.assertIn("ACUPY · ejercicio 1", pantalla)
        self.assertIn("x = {1: 2}", pantalla)
        self.assertIn("y = [3, 4]", pantalla)
        self.assertIn("tema: banco", pantalla)
        self.assertTrue(
            en_crudo(termios.tcgetattr(esclavo)),
            "mientras se practica la terminal está en modo crudo",
        )
        self.teclear(maestro, UNO)
        final = sin_escapes(self.ver(maestro, "q: salir"))
        self.assertIn("EJERCICIO TERMINADO", final)
        self.assertIn("Intro: siguiente · q: salir", final)
        os.write(maestro, ajustes.TECLA_PARA_SALIR.encode())
        self.assertEqual(esperar(proceso), 0)
        self.comprobar_la_terminal_tras_salir(
            esclavo,
            maestro,
            original,
            "al salir la terminal tiene que ser EXACTAMENTE la del principio",
        )
        self.assertIn(REINICIO, salida_de(proceso, maestro, 0.5))

    def test_con_ctrl_c_en_pleno_ejercicio_sale_con_130_y_la_terminal_queda_como_estaba(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.ver(maestro, "y = [3, 4]")
        os.write(maestro, b"x")
        time.sleep(0.1)
        os.write(maestro, b"\x03")
        self.assertEqual(esperar(proceso), 130)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)

    def test_con_ctrl_c_ya_terminado_el_ejercicio_tambien(self):
        self.banco(UNO)
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, UNO)
        self.ver(maestro, "q: salir")
        os.write(maestro, b"\x03")
        self.assertEqual(esperar(proceso), 130)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)

    def test_con_ctrl_d_sale_con_0_y_la_terminal_queda_como_estaba(self):
        self.banco(UNO)
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.ver(maestro, "y = [3, 4]")
        os.write(maestro, b"x\x04")
        self.assertEqual(esperar(proceso), 0)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)

    def test_con_kill_sale_con_143_y_la_terminal_queda_como_estaba(self):
        self.banco(UNO)
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.ver(maestro, "y = [3, 4]")
        os.kill(proceso.pid, signal.SIGTERM)
        self.assertEqual(esperar(proceso), 128 + signal.SIGTERM)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)

    # ------------------------------------------------------------ cómo se maneja

    def test_dentro_del_ejercicio_la_q_es_una_tecla_mas_y_no_sale(self):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        os.write(maestro, b"q")
        pantalla = sin_escapes(self.ver(maestro, "1 fallo"))
        self.assertIn("1 fallo", pantalla)
        self.assertIsNone(
            proceso.poll(), "la q no sale mientras se teclea un ejercicio"
        )
        os.write(maestro, b"\x04")
        self.assertEqual(esperar(proceso), 0)

    def test_ctrl_n_salta_al_siguiente_ejercicio_sin_pantalla_de_resultado(self):
        self.banco(UNO, OTRO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "ejercicio 1")
        os.write(maestro, b"\x0e")
        segundo = sin_escapes(self.ver(maestro, "ejercicio 2"))
        self.assertIn("ejercicio 2", segundo)
        self.assertNotIn("Terminado", segundo)
        os.write(maestro, b"\x04")
        self.assertEqual(esperar(proceso), 0)

    def test_intro_tras_terminar_pasa_al_siguiente_ejercicio(self):
        """Con un solo ejercicio en el banco el siguiente es el mismo (se repite sin error): ejercicio 2."""
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "ejercicio 1")
        self.teclear(maestro, UNO)
        self.ver(maestro, "q: salir")
        os.write(maestro, b"\r")
        pantalla = sin_escapes(self.ver(maestro, "ejercicio 2"))
        self.assertIn("ejercicio 2", pantalla)
        self.assertNotIn("Terminado", pantalla.split("ejercicio 2")[-1])
        os.write(maestro, b"\x04")
        self.assertEqual(esperar(proceso), 0)

    def test_al_terminar_otras_teclas_no_hacen_nada(self):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, UNO)
        self.ver(maestro, "q: salir")
        os.write(maestro, b"zx\x0e\x1b[A\x7f")
        time.sleep(0.3)
        self.assertIsNone(proceso.poll())
        os.write(maestro, b"q")
        self.assertEqual(esperar(proceso), 0)

    def test_un_cambio_de_tamano_repinta_la_pantalla_con_la_tecla_siguiente(self):
        self.banco(UNO)
        _proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        poner_tamano(maestro, FILAS_DE_LA_VENTANA, COLUMNAS_DE_LA_VENTANA + 10)
        time.sleep(0.2)
        os.write(
            maestro, b"z"
        )  # un fallo: así se ve que se ha vuelto a pintar con la tecla
        pantalla = sin_escapes(self.ver(maestro, "1 fallo"))
        self.assertGreaterEqual(pantalla.count("ACUPY · ejercicio 1"), 1)
        self.assertIn("1 fallo", pantalla)

    # ------------------------------------------------------------ los avisos de carga

    def test_con_avisos_se_enseñan_y_se_espera_intro_antes_de_empezar(self):
        self.banco(UNO, "esto no tiene simbolos")
        proceso, maestro, _esclavo = self.arrancar()
        pantalla = sin_escapes(self.ver(maestro, "Intro: empezar"))
        self.assertIn("AVISOS DE CARGA (1)", pantalla)
        self.assertIn("banco.txt · ejercicio 2:", pantalla)
        self.assertNotIn("ACUPY · ejercicio", pantalla)
        os.write(maestro, b"qz\x0e")
        time.sleep(0.3)
        self.assertNotIn(
            "ACUPY · ejercicio",
            sin_escapes(leer_hasta(maestro, "\x00", plazo=0.2)[0]),
            "otras teclas se ignoran durante la espera",
        )
        os.write(maestro, b"\r")
        self.assertIn(
            "ACUPY · ejercicio 1", sin_escapes(self.ver(maestro, "ACUPY · ejercicio 1"))
        )
        os.write(maestro, b"\x04")
        self.assertEqual(esperar(proceso), 0)

    def test_ctrl_c_durante_los_avisos_sale_con_130_y_la_terminal_queda_como_estaba(
        self,
    ):
        self.banco(UNO, "esto no tiene simbolos")
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.ver(maestro, "Intro: empezar")
        os.write(maestro, b"\x03")
        self.assertEqual(esperar(proceso), 130)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)

    def test_sin_avisos_empieza_directamente(self):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        pantalla = sin_escapes(self.ver(maestro, "ACUPY · ejercicio 1"))
        self.assertNotIn("AVISOS", pantalla)
        os.write(maestro, b"\x04")
        esperar(proceso)

    # ------------------------------------------------------------ Ctrl-C antes de tiempo

    def test_ctrl_c_mientras_se_carga_sale_con_130_una_linea_sin_traza_y_la_terminal_intacta(
        self,
    ):
        """Antes, una traza con KeyboardInterrupt y el código -2 donde se promete 130. Se prueba en tres momentos
        de antes del ejercicio: con Ctrl-C de verdad, que llega por la terminal como SIGINT."""
        for momento, parche in PARCHES.items():
            with self.subTest(momento):
                self.banco(UNO)
                programa = EL_PROGRAMA_LENTO % {"raiz": self.src, "parche": parche}
                proceso, maestro, esclavo = self.arrancar(
                    orden=[sys.executable, "-c", programa]
                )
                original = termios.tcgetattr(esclavo)
                self.ver(maestro, "CARGANDO")
                os.write(maestro, b"\x03")
                codigo = esperar(proceso, plazo=5.0)
                texto = salida_de(proceso, maestro).replace("\r", "")
                self.assertEqual(codigo, 130)
                self.assertNotIn("Traceback", texto)
                self.assertNotIn("KeyboardInterrupt", texto)
                self.comprobar_la_terminal_tras_salir(
                    esclavo,
                    maestro,
                    original,
                    "la terminal no se había tocado y tiene que seguir igual",
                )
                lineas = [
                    linea
                    for linea in sin_escapes(texto).replace("^C", "").split("\n")
                    if linea.strip() and linea.strip() != "CARGANDO"
                ]
                self.assertEqual(lineas, ["Interrumpido antes de empezar."])

    def test_un_solo_try_desde_que_se_instalan_las_senales_hasta_el_final_por_construccion(
        self,
    ):
        """El hueco entre los dos try no puede existir: el segundo empieza JUSTO donde acaba el primero y su primera
        instrucción es instalar las señales; no hay ninguna sentencia entre los dos. Se comprueba leyendo el código."""
        with open(os.path.join(SRC, "acupy.py"), encoding="utf-8") as fichero:
            arbol = ast.parse(fichero.read())
        principal = next(
            nodo
            for nodo in arbol.body
            if isinstance(nodo, ast.FunctionDef) and nodo.name == "main"
        )
        intentos = [
            i
            for i, sentencia in enumerate(principal.body)
            if isinstance(sentencia, ast.Try)
        ]
        self.assertEqual(
            len(intentos),
            2,
            "main tiene que tener dos try: el de antes de empezar y el que va de las señales al final",
        )
        primero, segundo = intentos
        self.assertEqual(
            segundo, primero + 1, "entre los dos try no puede haber ninguna sentencia"
        )
        cuerpo = principal.body[segundo]
        self.assertTrue(
            cuerpo.finalbody, "el segundo try lleva el finally que devuelve la terminal"
        )
        primera = cuerpo.body[0]
        self.assertIsInstance(primera, ast.Expr)
        self.assertEqual(ast.unparse(primera.value.func), "terminal.instalar_senales")
        for sentencia in principal.body[segundo + 1 :]:
            self.assertNotIsInstance(sentencia, ast.Try)

    def test_ctrl_c_en_pleno_ejercicio_sale_con_130_sin_decir_que_no_habia_empezado_y_con_la_terminal_devuelta(
        self,
    ):
        """«Interrumpido antes de empezar.» es solo para antes del modo crudo: con el ejercicio en pantalla no se dice."""
        self.banco(UNO)
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.ver(maestro, "tema: banco")
        os.write(maestro, b"\x03")
        codigo = esperar(proceso, plazo=5.0)
        texto = sin_escapes(salida_de(proceso, maestro))
        self.assertEqual(codigo, 130)
        self.assertNotIn("Interrumpido antes de empezar", texto)
        self.assertNotIn("Traceback", texto)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)

    def test_el_codigo_de_salida_es_el_130_de_verdad_y_no_el_de_morir_por_la_senal(
        self,
    ):
        """Python sale con -2 cuando muere por SIGINT; un 130 es salir por su cuenta, que es lo que se promete."""
        self.banco(UNO)
        programa = EL_PROGRAMA_LENTO % {
            "raiz": self.src,
            "parche": PARCHES["la lectura de un fichero de textos"],
        }
        proceso, maestro, _esclavo = self.arrancar(
            orden=[sys.executable, "-c", programa]
        )
        self.ver(maestro, "CARGANDO")
        os.write(maestro, b"\x03")
        self.assertEqual(esperar(proceso, plazo=5.0), 130)
        self.assertGreaterEqual(proceso.returncode, 0)

    # ------------------------------------------------------------ los textos de serie

    def test_sin_textos_del_usuario_usa_los_de_serie_y_lo_dice_en_pantalla_con_la_carpeta_donde_poner_los_suyos(
        self,
    ):
        proceso, maestro, _esclavo = (
            self.arrancar()
        )  # la carpeta de datos no tiene textos/
        pantalla = sin_escapes(self.ver(maestro, "Intro: empezar"))
        self.assertIn("AVISOS DE CARGA (1)", pantalla)
        sin_blancos = "".join(
            pantalla.split()
        )  # la ruta entera sale, aunque el aviso se parta en dos líneas
        self.assertIn(
            "".join(
                f"practicando con los ejemplos; tus textos van en {os.path.join(self.datos, 'textos')}".split()
            ),
            sin_blancos,
        )
        os.write(maestro, b"\r")
        ejercicio = sin_escapes(self.ver(maestro, "tema: ejemplos"))
        self.assertIn("ACUPY · ejercicio 1", ejercicio)
        self.assertIn("tema: ejemplos", ejercicio)
        os.write(maestro, b"\x04")
        self.assertEqual(esperar(proceso), 0)

    def test_con_carpeta_de_textos_pero_sin_ejercicios_validos_tambien_usa_los_de_serie_y_dice_por_que_no_valen_los_suyos(
        self,
    ):
        self.banco("esto no tiene simbolos")
        proceso, maestro, _esclavo = self.arrancar()
        pantalla = sin_escapes(self.ver(maestro, "Intro: empezar"))
        self.assertIn("practicando con los ejemplos; tus textos van en", pantalla)
        self.assertIn("banco.txt · ejercicio 1:", pantalla)
        os.write(maestro, b"\r")
        self.assertIn(
            "tema: ejemplos", sin_escapes(self.ver(maestro, "tema: ejemplos"))
        )
        os.write(maestro, b"\x04")
        self.assertEqual(esperar(proceso), 0)

    def test_con_textos_validos_del_usuario_no_se_usan_los_de_serie_ni_se_dice_nada(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        pantalla = sin_escapes(self.ver(maestro, "tema: banco"))
        self.assertNotIn("practicando con los ejemplos", pantalla)
        self.assertNotIn("AVISOS", pantalla)
        os.write(maestro, b"\x04")
        esperar(proceso)

    # ------------------------------------------------------------ el historial, el resultado y el resumen

    def ruta_del_historial(self):
        return os.path.join(self.datos, "historial.jsonl")

    def lineas_del_historial(self):
        with open(self.ruta_del_historial(), encoding="ascii") as fichero:
            return [json.loads(linea) for linea in fichero.read().split("\n") if linea]

    def teclear_con_un_fallo_antes_de(self, maestro, texto, simbolo):
        """Teclea el ejercicio, pero antes de cada `simbolo` pulsa una tecla equivocada: un fallo por cada uno."""
        for caracter in objetivo_de(texto):
            if caracter == simbolo:
                os.write(maestro, b"Z")
                self.pendiente += leer_hasta(maestro, "\x00", plazo=0.01)[0]
            os.write(maestro, b"\r" if caracter == "\n" else caracter.encode())
            self.pendiente += leer_hasta(maestro, "\x00", plazo=0.01)[0]

    def dejar_un_solo_ejemplo(self, texto=UNO):
        """Cambia los textos de serie de la copia del programa por un solo ejercicio, el de la prueba."""
        self.quitar_los_ejemplos()
        os.makedirs(os.path.join(self.programa, "textos"))
        with open(
            os.path.join(self.programa, "textos", "serie.txt"), "w", encoding="utf-8"
        ) as fichero:
            fichero.write(texto + "\n")

    def acabar_y_leer_el_resumen(self, maestro, proceso, plazo=3.0):
        texto = sin_escapes(self.ver(maestro, "símbolos débiles ahora", plazo))
        return esperar(proceso), texto

    def test_primera_vez_un_ejercicio_con_un_fallo_se_guarda_una_linea_completa_y_el_resumen_sale_con_la_terminal_ya_devuelta(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, "x = ")
        os.write(maestro, b"Z")  # un fallo a propósito, justo donde va la «{»
        time.sleep(0.02)
        self.teclear(maestro, "{1: 2}\ny = [3, 4]")
        resultado = sin_escapes(self.ver(maestro, "q: salir"))
        self.assertIn("EJERCICIO TERMINADO", resultado)
        self.assertRegex(resultado, r"velocidad +\d+ ppm")
        self.assertIn(f"precisión   {terminal_barra(20 / 21)}", resultado)
        self.assertIn("símbolos en que se falló:  {", resultado)
        os.write(maestro, ajustes.TECLA_PARA_SALIR.encode())
        codigo, resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
        self.assertEqual(codigo, 0)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)
        for esperado in (
            "RESUMEN DE LA SESIÓN",
            "ejercicios terminados   1",
            "ejercicios saltados     0",
            "símbolos débiles ahora  ninguno",
        ):
            self.assertIn(esperado, resumen)
        lineas = self.lineas_del_historial()
        self.assertEqual(len(lineas), 1)
        linea = lineas[0]
        self.assertEqual((linea["version"], linea["caracteres"]), (1, 21))
        self.assertNotIn("incompleto", linea)
        self.assertGreater(linea["ppm"], 0)
        self.assertEqual(linea["precision"], round(20 / 21, 3))
        self.assertEqual(linea["simbolos"]["{"]["fallos"], 1)
        self.assertEqual(linea["simbolos"]["{"]["aciertos"], 1)
        with open(os.path.join(self.datos, "sal"), encoding="ascii") as fichero:
            sal = fichero.read().strip()
        self.assertEqual(linea["huella"], huella_de(UNO, sal))
        for nombre in ("historial.jsonl", "sal"):
            self.assertEqual(
                stat.S_IMODE(os.stat(os.path.join(self.datos, nombre)).st_mode), 0o600
            )
        with open(self.ruta_del_historial(), encoding="ascii") as fichero:
            self.assertNotIn(
                "{1: 2}", fichero.read(), "el historial nunca guarda lo que se tecleó"
            )

    def test_el_resumen_queda_escrito_despues_de_devolver_la_terminal_y_se_puede_escribir_algo_despues(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, UNO)
        self.ver(maestro, "q: salir")
        os.write(maestro, b"q")
        salida = self.ver(maestro, "símbolos débiles ahora")
        self.assertEqual(esperar(proceso), 0)
        self.assertLess(
            salida.index(REINICIO),
            salida.index("RESUMEN DE LA SESIÓN"),
            "primero se devuelve la terminal y después se imprime el resumen",
        )
        self.comprobar_que_no_queda_en_crudo(esclavo, maestro)

    def test_la_segunda_vez_lee_el_historial_de_la_primera_y_el_ejercicio_que_elige_carga_la_mano_en_lo_que_fallo(
        self,
    ):
        corchetes = "v = a[b[c[d[e[f[g[h[i[j[k[l[m[n[o[p[q[r]]"
        # --- primera vez: un solo ejercicio, y se falla a propósito en CADA «[» (17 aciertos y 17 fallos: más de 15 apariciones y un 50 % de fallos)
        self.banco(corchetes)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "v = a[b[")
        self.teclear_con_un_fallo_antes_de(maestro, corchetes, "[")
        self.ver(maestro, "q: salir")
        os.write(maestro, b"q")
        codigo, resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
        self.assertEqual(codigo, 0)
        self.assertIn("símbolos débiles ahora  [", resumen)
        primera = self.lineas_del_historial()[0]
        self.assertEqual(
            (primera["simbolos"]["["]["aciertos"], primera["simbolos"]["["]["fallos"]),
            (17, 17),
        )
        # --- segunda vez, con la misma carpeta: dos ejercicios y el primero que se elige TIENE que ser el de los corchetes.
        # Se arranca varias veces: con un solo arranque, el azar acertaría la mitad de las veces sin que nada cargara la mano en nada.
        self.banco(corchetes, OTRO)
        for _ in range(VECES_QUE_SE_ARRANCA_PARA_QUE_EL_AZAR_NO_ENGANE):
            proceso, maestro, _esclavo = self.arrancar()
            pantalla = sin_escapes(self.ver(maestro, "tema: banco"))
            self.assertIn(
                "v = a[b[c[d[",
                pantalla,
                "la elección carga la mano en el símbolo débil",
            )
            self.assertNotIn("return a[0]", pantalla)
            os.write(maestro, b"\x04")
            codigo, resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
            self.assertEqual(codigo, 0)
            self.assertIn(
                "símbolos débiles ahora  [",
                resumen,
                "el historial de la primera vez sigue pesando",
            )
            self.assertIn("ningún ejercicio terminado", resumen)
        self.assertEqual(
            len(self.lineas_del_historial()),
            1,
            "salir sin teclear nada no deja líneas nuevas",
        )

    def test_un_historial_con_lineas_rotas_avisa_de_cuantas_se_saltan_y_no_se_toca(
        self,
    ):
        self.banco(UNO)
        contenido = (
            json.dumps(
                {
                    "version": 1,
                    "fecha": "2026-01-01T12:00:00Z",
                    "huella": "09243c1076c4",
                    "caracteres": 93,
                    "ppm": 41.2,
                    "precision": 0.964,
                    "activo": 38.5,
                    "simbolos": {},
                }
            )
            + "\nbasura\n{cortada\n"
        ).encode()
        with open(self.ruta_del_historial(), "wb") as fichero:
            fichero.write(contenido)
        proceso, maestro, _esclavo = self.arrancar()
        pantalla = sin_escapes(self.ver(maestro, "Intro: empezar"))
        self.assertIn(
            "historial.jsonl: se han saltado 2 líneas que no se entienden", pantalla
        )
        os.write(maestro, b"\r")
        self.ver(maestro, "y = [3, 4]")
        os.write(maestro, b"\x04")
        self.assertEqual(esperar(proceso), 0)
        with open(self.ruta_del_historial(), "rb") as fichero:
            self.assertEqual(
                fichero.read(), contenido, "el programa nunca reescribe el historial"
            )

    def test_ctrl_c_a_mitad_de_ejercicio_guarda_lo_tecleado_como_incompleto_y_enseña_el_resumen(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, "x = {")
        self.ver(maestro, "5 de 21")
        os.write(maestro, b"\x03")
        codigo, resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
        self.assertEqual(codigo, 130)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)
        self.assertIn("ningún ejercicio terminado", resumen)
        ultima = self.lineas_del_historial()[-1]
        self.assertIs(ultima["incompleto"], True)
        for campo in ("ppm", "precision", "activo", "salto"):
            self.assertNotIn(campo, ultima)
        self.assertEqual(ultima["simbolos"]["{"]["aciertos"], 1)

    def test_ctrl_d_a_mitad_de_ejercicio_sale_con_0_y_guarda_lo_tecleado_como_incompleto(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, "x = {")
        self.ver(maestro, "5 de 21")
        os.write(maestro, b"\x04")
        codigo, _resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
        self.assertEqual(codigo, 0)
        self.assertEqual(len(self.lineas_del_historial()), 1)
        self.assertIs(self.lineas_del_historial()[0]["incompleto"], True)

    def test_ctrl_n_con_algo_tecleado_guarda_una_linea_con_el_dato_del_salto_y_sin_teclear_no_deja_rastro(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        os.write(
            maestro, ajustes.TECLA_PARA_SALTAR == "ctrl-n" and b"\x0e"
        )  # sin teclear nada: salta sin rastro
        self.ver(maestro, "ejercicio 2")
        self.assertFalse(
            os.path.exists(self.ruta_del_historial()),
            "saltar sin teclear no deja rastro",
        )
        self.assertFalse(os.path.exists(os.path.join(self.datos, "sal")))
        self.teclear(maestro, "x = ")
        self.ver(maestro, "4 de 21")
        os.write(maestro, b"\x0e")  # ahora, con algo tecleado
        self.ver(maestro, "ejercicio 3")
        os.write(maestro, b"\x04")
        codigo, resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
        self.assertEqual(codigo, 0)
        lineas = self.lineas_del_historial()
        self.assertEqual(len(lineas), 1, "solo la del salto con algo tecleado")
        self.assertIs(lineas[0]["incompleto"], True)
        self.assertEqual(
            (
                lineas[0]["salto"]["clase"],
                lineas[0]["salto"]["simbolo"],
                lineas[0]["salto"]["fallo_previo"],
            ),
            ("simbolo", "{", False),
        )
        self.assertIn("ejercicios saltados     2", resumen)

    def test_kill_a_mitad_de_ejercicio_sale_con_143_guarda_lo_tecleado_y_enseña_el_resumen(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, "x = {")
        self.ver(maestro, "5 de 21")
        os.kill(proceso.pid, signal.SIGTERM)
        codigo, _resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
        self.assertEqual(codigo, 143)
        self.assertIs(self.lineas_del_historial()[-1]["incompleto"], True)

    def test_cerrar_la_ventana_sale_con_129_guarda_lo_tecleado_y_no_imprime_el_resumen(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, "x = {")
        self.ver(maestro, "5 de 21")
        os.kill(proceso.pid, signal.SIGHUP)
        self.assertEqual(esperar(proceso), 129)
        self.assertNotIn(
            "RESUMEN DE LA SESIÓN", sin_escapes(salida_de(proceso, maestro))
        )
        self.assertIs(self.lineas_del_historial()[-1]["incompleto"], True)

    def test_salir_sin_teclear_nada_no_deja_ni_historial_ni_sal(self):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        os.write(maestro, b"\x03")
        self.assertEqual(esperar(proceso), 130)
        self.assertEqual(sorted(os.listdir(self.datos)), ["textos"])

    def test_sin_permiso_de_escritura_avisa_al_arrancar_dice_que_no_se_guarda_y_se_practica_igual(
        self,
    ):
        with open(
            self.datos, "w", encoding="utf-8"
        ) as abierto:  # `data` es un fichero: ahí no se puede crear nada
            abierto.write("x")
        self.dejar_un_solo_ejemplo()
        proceso, maestro, _esclavo = self.arrancar()
        avisos = sin_escapes(self.ver(maestro, "Intro: empezar"))
        self.assertIn("no se puede escribir en", avisos)
        self.assertIn("se practica sin guardar", avisos)
        os.write(maestro, b"\r")
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, UNO)
        resultado = sin_escapes(
            self.ver(maestro, "no se guarda: no hay permiso de escritura")
        )
        self.assertIn(
            "no se guarda: no hay permiso de escritura en la carpeta de datos",
            resultado,
        )
        os.write(maestro, b"q")
        codigo, _resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
        self.assertEqual(codigo, 0)
        self.assertTrue(os.path.isfile(self.datos), "no se ha creado nada")
        with open(self.datos, encoding="utf-8") as abierto:
            self.assertEqual(abierto.read(), "x")

    def test_un_historial_que_existe_y_no_se_puede_leer_avisa_y_se_practica_sin_guardar_sin_pisarlo(
        self,
    ):
        self.banco(UNO)
        os.mkdir(
            self.ruta_del_historial()
        )  # un directorio con el nombre del historial: no se puede leer como fichero
        proceso, maestro, _esclavo = self.arrancar()
        avisos = sin_escapes(self.ver(maestro, "Intro: empezar"))
        self.assertIn("historial.jsonl", avisos)
        self.assertIn("se practica sin guardar", avisos)
        os.write(maestro, b"\r")
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, UNO)
        self.assertIn(
            "no se guarda: el historial no se puede leer",
            sin_escapes(self.ver(maestro, "no se guarda")),
        )
        os.write(maestro, b"q")
        self.assertEqual(self.acabar_y_leer_el_resumen(maestro, proceso)[0], 0)
        self.assertTrue(os.path.isdir(self.ruta_del_historial()))

    def test_si_al_guardar_se_descubre_que_no_se_puede_la_misma_pantalla_del_resultado_lo_dice(
        self,
    ):
        """Se podía escribir al arrancar, pero la sal no vale (no se pisa): se descubre al guardar y se repinta con el aviso."""
        self.banco(UNO)
        ruta_de_la_sal = os.path.join(self.datos, "sal")
        with open(ruta_de_la_sal, "w", encoding="utf-8") as fichero:
            fichero.write("esto no es una sal\n")
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, UNO)
        resultado = sin_escapes(
            self.ver(maestro, "no se guarda: no se puede leer ni crear la sal")
        )
        self.assertIn(
            "no se guarda: no se puede leer ni crear la sal en la carpeta de datos",
            resultado,
        )
        os.write(maestro, b"q")
        self.assertEqual(self.acabar_y_leer_el_resumen(maestro, proceso)[0], 0)
        self.assertFalse(os.path.exists(self.ruta_del_historial()))
        with open(ruta_de_la_sal, encoding="utf-8") as fichero:
            self.assertEqual(fichero.read(), "esto no es una sal\n", "no se pisa")

    def test_las_lineas_nuevas_se_añaden_detras_de_las_que_ya_habia(self):
        self.banco(UNO)
        for vuelta in (1, 2):
            proceso, maestro, _esclavo = self.arrancar()
            self.ver(maestro, "y = [3, 4]")
            self.teclear(maestro, UNO)
            self.ver(maestro, "q: salir")
            os.write(maestro, b"q")
            self.assertEqual(self.acabar_y_leer_el_resumen(maestro, proceso)[0], 0)
            self.assertEqual(len(self.lineas_del_historial()), vuelta)

    def test_ctrl_c_en_la_pantalla_del_resultado_sale_con_130_y_no_guarda_otra_vez_lo_ya_guardado(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, UNO)
        self.ver(maestro, "q: salir")
        os.write(maestro, b"\x03")
        codigo, resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
        self.assertEqual(codigo, 130)
        self.assertEqual(len(self.lineas_del_historial()), 1, "ninguna línea repetida")
        self.assertIn("ejercicios terminados   1", resumen)

    def test_cada_sesion_enseña_solo_lo_suyo_en_el_resumen(self):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "y = [3, 4]")
        self.teclear(maestro, UNO)
        self.ver(maestro, "q: salir")
        os.write(maestro, b"\r")  # Intro: otro ejercicio
        self.ver(maestro, "ejercicio 2")
        self.teclear(maestro, UNO)
        self.ver(maestro, "q: salir")
        os.write(maestro, b"q")
        _codigo, resumen = self.acabar_y_leer_el_resumen(maestro, proceso)
        self.assertIn("ejercicios terminados   2", resumen)
        self.assertEqual(len(self.lineas_del_historial()), 2)

    # ------------------------------------------------------------ cuando no puede arrancar

    def test_sin_textos_ni_ejemplos_sale_con_1_dice_donde_van_y_no_toca_la_terminal(
        self,
    ):
        self.quitar_los_ejemplos()
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        texto = sin_escapes(self.ver(maestro, "---"))
        self.assertEqual(esperar(proceso), 1)
        self.assertIn("No hay ningún ejercicio válido", texto)
        self.assertIn(os.path.join(self.datos, "textos"), texto)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)
        self.assertNotIn("Traceback", texto)

    def test_sin_ejercicios_validos_enseña_debajo_del_mensaje_por_que_no_valia_cada_uno_de_los_suyos(
        self,
    ):
        malos = [
            "esto no tiene simbolos",
            "\n".join(f"x{n} = [{n}]" for n in range(7)),
            "x = \u201chola\u201d",
        ]
        self.banco(*malos)
        self.quitar_los_ejemplos()
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        texto = sin_escapes(self.ver(maestro, "ejercicio 3:"))
        self.assertEqual(esperar(proceso), 1)
        esperados = self.avisos_que_da_la_carga()
        self.assertEqual(len(esperados), 3)
        for aviso in esperados:
            self.assertIn(aviso, texto, "cada aviso tiene que verse en pantalla")
        self.assertLess(
            texto.index("No hay ningún ejercicio válido"),
            texto.index(esperados[0]),
            "los avisos van debajo del mensaje",
        )
        self.assertNotIn("más", texto.split(esperados[-1])[-1])
        self.assertNotIn("Traceback", texto)
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)

    def test_con_mas_de_diez_avisos_se_ven_diez_y_cuantos_mas_hay(self):
        self.banco(*[f"sin simbolos {n}" for n in range(12)])
        self.quitar_los_ejemplos()
        proceso, maestro, _esclavo = self.arrancar()
        texto = sin_escapes(self.ver(maestro, "y 2 más"))
        self.assertEqual(esperar(proceso), 1)
        esperados = self.avisos_que_da_la_carga()
        self.assertEqual(len(esperados), 12)
        for aviso in esperados[: ajustes.MAXIMO_DE_AVISOS]:
            self.assertIn(aviso, texto)
        for aviso in esperados[ajustes.MAXIMO_DE_AVISOS :]:
            self.assertNotIn(aviso, texto)
        self.assertIn("y 2 más", texto)

    def test_un_fichero_ilegible_tambien_se_ve_entre_los_avisos_de_la_salida_con_1(
        self,
    ):
        os.makedirs(os.path.join(self.datos, "textos"))
        with open(os.path.join(self.datos, "textos", "latin1.txt"), "wb") as fichero:
            fichero.write("x = 'caf\xe9'".encode("latin-1"))
        self.quitar_los_ejemplos()
        proceso, maestro, _esclavo = self.arrancar()
        texto = sin_escapes(self.ver(maestro, "latin1.txt: no es UTF-8."))
        self.assertEqual(esperar(proceso), 1)
        self.assertIn("latin1.txt: no es UTF-8.", texto)

    def test_sin_avisos_que_dar_solo_sale_el_mensaje(self):
        self.quitar_los_ejemplos()
        proceso, maestro, _esclavo = self.arrancar()
        texto = sin_escapes(self.ver(maestro, "---"))
        self.assertEqual(esperar(proceso), 1)
        self.assertNotIn("  ! ", texto)

    def test_con_una_carpeta_de_datos_que_no_existe_tambien_sale_con_1_y_no_la_crea(
        self,
    ):
        self.quitar_los_ejemplos()  # y la copia no tiene `data/`
        proceso, maestro, _esclavo = self.arrancar()
        self.ver(maestro, "---")
        self.assertEqual(esperar(proceso), 1)
        self.assertFalse(os.path.exists(self.datos))

    def test_con_una_terminal_estrecha_sale_con_2_y_dice_cuanto_falta(self):
        self.banco(UNO)
        estrecha = ajustes.COLUMNAS_MINIMAS - 20
        proceso, maestro, esclavo = self.arrancar(columnas=estrecha)
        original = termios.tcgetattr(esclavo)
        texto = sin_escapes(self.ver(maestro, "hacen falta"))
        self.assertEqual(esperar(proceso), 2)
        self.assertIn(
            f"Faltan 20 columnas: la terminal mide {estrecha} y hacen falta {ajustes.COLUMNAS_MINIMAS}.",
            texto,
        )
        self.comprobar_la_terminal_tras_salir(esclavo, maestro, original)

    def test_sin_terminal_sale_con_2_y_sin_traza(self):
        self.banco(UNO)
        proceso = subprocess.run(
            [sys.executable, os.path.join(self.src, "acupy.py")],
            input=b"",
            capture_output=True,
            cwd=RAIZ,
            check=False,
        )
        self.assertEqual(proceso.returncode, 2)
        self.assertIn(b"terminal de verdad", proceso.stderr)
        self.assertNotIn(b"Traceback", proceso.stderr)

    # ------------------------------------------------------------ el color

    def test_con_no_color_no_sale_ninguna_secuencia_de_color_y_el_fallo_se_marca_con_un_simbolo(
        self,
    ):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar(entorno={"NO_COLOR": "1"})
        self.ver(maestro, "y = [3, 4]")
        os.write(maestro, b"z")
        crudo = self.ver(maestro, "^")
        self.assertIsNone(re.search(r"\x1b\[3[0-7]m", crudo))
        self.assertIn("^", sin_escapes(crudo))
        os.write(maestro, b"\x04")
        esperar(proceso)

    def test_con_color_el_titulo_sale_en_amarillo(self):
        self.banco(UNO)
        proceso, maestro, _esclavo = self.arrancar()
        crudo = self.ver(maestro, "ACUPY")
        self.assertIn("\x1b[33m", crudo)
        os.write(maestro, b"\x04")
        esperar(proceso)


if __name__ == "__main__":
    unittest.main()
