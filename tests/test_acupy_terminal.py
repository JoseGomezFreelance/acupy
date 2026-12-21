# SPDX-License-Identifier: GPL-3.0-or-later
"""test_acupy_terminal.py · pruebas de acupy_terminal.py.

Cuatro clases de pruebas, de lo más sencillo a lo más real:

  · sin terminal y sin pty: los nombres de las teclas, `leer_tecla` sobre una tubería, `comprobar_terminal`
    y lo que se puede decir del código (ningún número suelto, ningún `except` sin nombre);
  · con pty: el programa de juguete (PROGRAMA) hace lo que hará `main` dentro de una pseudo-terminal
    propia, y se comprueba que la terminal vuelve EXACTAMENTE como estaba por cada camino de salida.

IMPORTANTE: ninguna prueba toca la terminal de quien las ejecuta. Todo lo que pone una terminal en modo crudo
ocurre en un proceso hijo, pegado a una pseudo-terminal que se crea para esa prueba y se destruye al acabar,
aunque la prueba falle (addCleanup). Por eso, pase lo que pase, la terminal de quien ejecuta queda sana.

Solo biblioteca estándar. Las pruebas con pty necesitan una terminal de Unix (macOS o Linux). Se ejecutan desde la raíz del repositorio:
    PYTHONPATH=src python3 -m unittest discover -s tests
"""

import fcntl
import io
import os
import pty
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

import acupy_terminal as terminal
import ajustes
from acupy_nucleo import ErrorDeAcupy, Evento, SinTerminal

RAIZ = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"
)  # donde están los módulos del programa
FILAS_DE_LA_VENTANA = 24
COLUMNAS_DE_LA_VENTANA = (
    ajustes.COLUMNAS_MINIMAS + 20
)  # una ventana holgada: la mínima es otra prueba
SOLO_EN_UNIX = unittest.skipUnless(
    sys.platform in ("linux", "darwin"),
    "las pruebas con pty necesitan una terminal de Unix (macOS o Linux)",
)

# El programa de juguete: lo mismo que hace main, con las piezas de acupy_terminal y nada más.
PROGRAMA = """import os, signal, sys, termios, time
sys.path.insert(0, %(raiz)r)
import acupy_terminal as t
import ajustes
from acupy_nucleo import SinTerminal

class SesionDeJuguete:
    repintar = False

def main():
    sesion = SesionDeJuguete()
    try:
        t.comprobar_terminal(ajustes.COLUMNAS_MINIMAS)
    except SinTerminal as error:
        print(error, file=sys.stderr)
        return 2
    fd = sys.stdin.fileno()
    antes = termios.tcgetattr(fd)
    t.instalar_senales(fd, antes, sesion)
    if %(ignorar_sighup)s:
        signal.signal(signal.SIGHUP, signal.SIG_IGN)   # como cuando la señal no llega al programa
    codigo = 0
    teclas = 0
    try:
        t.entrar_en_modo_crudo(fd)
        print("LISTO", flush=True)
        while True:
            evento = t.leer_tecla(fd)
            teclas += 1
            if %(romper_en)d and teclas == %(romper_en)d:
                raise RuntimeError("fallo provocado")
            if sesion.repintar:
                print("REPINTAR", flush=True)
                sesion.repintar = False
            if evento.tecla == "ctrl-d":
                break
            print("TECLA " + repr(evento.tecla) + " " + str(evento.instante), flush=True)
    except KeyboardInterrupt:
        codigo = 130
    except SystemExit as salida:
        codigo = salida.code
    finally:
        t.ignorar_senales()
        time.sleep(%(pausa_al_limpiar)s)
        devuelta = t.devolver_terminal(fd, antes)
    if devuelta:
        print("FIN devuelta=True", flush=True)
    return codigo

sys.exit(main())
"""

# Un «shell» de juguete: Ctrl-Z solo para a un programa cuyo proceso padre está en su misma sesión, así que hace de
# padre: le pasa la terminal, espera a que se pare, lee una línea en modo normal y lo reanuda.
SHELL_DE_JUGUETE = """import os, signal, sys
pid = os.fork()
if pid == 0:
    os.setpgid(0, 0)
    os.execv(sys.executable, [sys.executable, "-c", %r])
try:
    os.setpgid(pid, pid)
except PermissionError:
    pass
signal.signal(signal.SIGTTOU, signal.SIG_IGN)
os.tcsetpgrp(0, pid)
_, estado = os.waitpid(pid, os.WUNTRACED)
os.tcsetpgrp(0, os.getpgrp())
print('SHELL: trabajo parado' if os.WIFSTOPPED(estado) else 'SHELL: trabajo NO parado', flush=True)
linea = sys.stdin.readline()
print('SHELL: leo ' + repr(linea), flush=True)
os.tcsetpgrp(0, pid)
os.kill(-pid, signal.SIGCONT)
_, estado = os.waitpid(pid, 0)
os.tcsetpgrp(0, os.getpgrp())
print('SHELL: el trabajo acabó con código ' + str(os.waitstatus_to_exitcode(estado)), flush=True)
"""


def el_programa(romper_en=0, pausa_al_limpiar=0, ignorar_sighup=False):
    """El programa de juguete. `pausa_al_limpiar` alarga la limpieza para poder interrumpirla en mitad;
    `ignorar_sighup` simula que la señal de cierre de ventana no llega, y entonces solo queda el error de lectura."""
    return PROGRAMA % {
        "raiz": RAIZ,
        "romper_en": romper_en,
        "pausa_al_limpiar": pausa_al_limpiar,
        "ignorar_sighup": ignorar_sighup,
    }


def poner_tamano(fd, filas, columnas):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", filas, columnas, 0, 0))


def lanzar(
    programa,
    filas=FILAS_DE_LA_VENTANA,
    columnas=COLUMNAS_DE_LA_VENTANA,
    stdin=None,
    stdout=None,
    stderr=None,
):
    """Lanza python en una pseudo-terminal propia, que es su terminal de control (como una ventana de verdad)."""
    maestro, esclavo = pty.openpty()
    poner_tamano(esclavo, filas, columnas)
    proceso = subprocess.Popen(
        [sys.executable, "-c", programa],
        stdin=esclavo if stdin is None else stdin,
        stdout=esclavo if stdout is None else stdout,
        stderr=esclavo if stderr is None else stderr,
        start_new_session=True,
        # La pseudo-terminal pasa a ser la terminal de control del hijo, como una
        # ventana de verdad. `preexec_fn` solo es peligroso con hilos, y las pruebas
        # no abren ninguno.
        preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0),  # noqa: PLW1509
        close_fds=True,
        cwd=RAIZ,
    )
    proceso.maestro_de_la_prueba = maestro
    return proceso, maestro, esclavo


NO_EN_MACOS_VENTANA_CERRADA = (
    "límite conocido de macOS: con la ventana cerrada a la fuerza (el maestro de la pseudo-terminal cerrado) el programa sale "
    "con el código 120, el de «no pude vaciar la salida», y no con el 129 de SIGHUP"
)

SIN_MIRAR = {}  # extremo maestro -> bytes que `esperar` leyó del hijo y `leer_hasta` todavía no ha devuelto


def leer_hasta(maestro, texto, plazo=3.0):
    """Lee lo que escribe el programa hasta que aparece el texto. Devuelve (todo lo leído, segundos que tardó)."""
    inicio = time.monotonic()
    acumulado = SIN_MIRAR.pop(
        maestro, b""
    )  # lo que `esperar` leyó mientras el hijo acababa y nadie había mirado todavía
    if acumulado and texto.encode() in acumulado:
        return acumulado.decode("utf-8", "replace"), time.monotonic() - inicio
    while time.monotonic() - inicio < plazo:
        if select.select([maestro], [], [], 0.02)[0]:
            try:
                trozo = os.read(maestro, 4096)
            except OSError:
                break
            if trozo == b"":
                break
            acumulado += trozo
            if texto.encode() in acumulado:
                return acumulado.decode("utf-8", "replace"), time.monotonic() - inicio
    return acumulado.decode("utf-8", "replace"), time.monotonic() - inicio


def esperar(proceso, plazo=3.0):
    """Espera a que el hijo acabe y devuelve su código (None si no acaba a tiempo), LEYENDO a la vez lo que escribe.

    En macOS un proceso con salida pendiente en su terminal no acaba de salir mientras nadie la lea: esperar sin leer lo dejaba
    colgado. Lo leído queda guardado y el siguiente `leer_hasta` lo devuelve primero."""
    maestro = getattr(proceso, "maestro_de_la_prueba", None)
    fin = time.monotonic() + plazo
    while True:
        codigo = proceso.poll()
        if codigo is not None:
            return codigo
        if time.monotonic() >= fin:
            return None
        if maestro is None:
            time.sleep(0.02)
            continue
        try:
            if select.select([maestro], [], [], 0.05)[0]:
                SIN_MIRAR[maestro] = SIN_MIRAR.get(maestro, b"") + os.read(
                    maestro, 4096
                )
        except (
            OSError,
            ValueError,
        ):  # Razón: una prueba cierra el maestro a propósito; ya no hay nada que leer
            maestro = None


def restaurar_atributos(fd, original):
    """Devuelve a la terminal los atributos de `original`; False si el sistema ya no deja tocarla (macOS la revoca al salir el hijo)."""
    try:
        termios.tcsetattr(fd, termios.TCSANOW, original)
    except termios.error:
        return False  # Razón: la terminal revocada no contesta; era solo la limpieza de la prueba y no hay nada que restaurar
    return True


def atributos_tras_salir(esclavo, maestro):
    """Los atributos de la terminal cuando el hijo ya ha salido, o None si el sistema no deja mirarlos.

    En macOS, al salir el proceso que tenía la terminal como terminal de control, el sistema la revoca y el extremo esclavo que
    la prueba conservaba deja de contestar (ENOTTY). Se prueba entonces por el maestro; si tampoco, no hay nada que mirar."""
    for fd in (esclavo, maestro):
        try:
            return termios.tcgetattr(fd)
        except termios.error:
            continue
    return None


def limpiar(proceso, maestro, esclavo):
    """Cierra los dos extremos de la pseudo-terminal y mata al hijo si sigue vivo: así desaparece aunque la prueba falle.

    Primero se cierra la terminal y después se espera al hijo: en macOS un proceso con salida pendiente en su terminal no
    acaba de salir mientras el extremo maestro siga abierto y sin leer, y esperarlo antes dejaba la prueba colgada para siempre."""
    for fd in (maestro, esclavo):
        try:
            os.close(fd)
        except OSError:
            continue  # Razón: ya estaba cerrado (una prueba cierra el maestro a propósito); no hay nada que limpiar
    if proceso.poll() is None:
        proceso.kill()
        proceso.wait()


def en_crudo(atributos):
    return not (atributos[3] & termios.ICANON) and not (atributos[3] & termios.ECHO)


def sin_comentarios_ni_docstrings(texto):
    texto = re.sub(r'""".*?"""', "", texto, flags=re.DOTALL)
    return re.sub(r"#[^\n]*", "", texto)


def codigo_del_terminal():
    with open(os.path.join(RAIZ, "acupy_terminal.py"), encoding="utf-8") as fichero:
        return sin_comentarios_ni_docstrings(fichero.read())


# ============================================================ sin terminal y sin pty


class PruebasDelNombreDeLasTeclas(unittest.TestCase):
    def test_las_teclas_de_control(self):
        for octetos, nombre in (
            (b"\r", "\n"),
            (b"\n", "\n"),
            (b"\t", "tab"),
            (b"\x7f", "retroceso"),
            (b"\x08", "retroceso"),
            (b"\x1b", "esc"),
            (b"\x04", "ctrl-d"),
            (b"\x03", "ctrl-c"),
            (b"\x0e", "ctrl-n"),
        ):
            with self.subTest(octetos):
                self.assertEqual(terminal.nombre_de_tecla(octetos), nombre)

    def test_los_caracteres_son_ellos_mismos(self):
        for caracter in (
            "a",
            "Z",
            "7",
            " ",
            "{",
            "}",
            "[",
            "]",
            "|",
            "\\",
            "@",
            "#",
            "~",
            "`",
            "^",
            "é",
            "ñ",
            "€",
            "💥",
        ):
            with self.subTest(caracter):
                self.assertEqual(
                    terminal.nombre_de_tecla(caracter.encode("utf-8")), caracter
                )

    def test_las_flechas_se_llaman_flecha_con_o_sin_modificador(self):
        for octetos in (
            b"\x1b[A",
            b"\x1b[B",
            b"\x1b[C",
            b"\x1b[D",
            b"\x1bOA",
            b"\x1b[1;5C",
        ):
            with self.subTest(octetos):
                self.assertEqual(terminal.nombre_de_tecla(octetos), "flecha")

    def test_el_resto_de_secuencias_y_alt_son_otra(self):
        for octetos in (
            b"\x1b[H",
            b"\x1b[3~",
            b"\x1bx",
            b"\x00",
            b"\x01",
            b"\x1a",
            b"\x80",
            b"\xff",
        ):
            with self.subTest(octetos):
                self.assertEqual(terminal.nombre_de_tecla(octetos), "otra")

    def test_bytes_que_no_son_utf8_no_se_cuelan_como_un_caracter(self):
        self.assertEqual(terminal.nombre_de_tecla(b"\xc3"), "otra")


class PruebasDeLeerTecla(unittest.TestCase):
    """leer_tecla lee de cualquier descriptor, así que se prueba con una tubería: sin terminal y sin pty."""

    def tuberia(self):
        lectura, escritura = os.pipe()
        self.addCleanup(self.cerrar, lectura)
        self.addCleanup(self.cerrar, escritura)
        return lectura, escritura

    def cerrar(self, fd):
        try:
            os.close(fd)
        except OSError:
            return  # Razón: la prueba ya lo cerró a propósito

    def leer(self, enviado, cuantas=1):
        lectura, escritura = self.tuberia()
        os.write(escritura, enviado)
        return [terminal.leer_tecla(lectura) for _ in range(cuantas)]

    def test_un_caracter(self):
        (evento,) = self.leer(b"a")
        self.assertIsInstance(evento, Evento)
        self.assertEqual(evento.tecla, "a")

    def test_cada_tecla_tiene_su_nombre(self):
        for enviado, nombre in (
            (b"\x0e", "ctrl-n"),
            (b"\x04", "ctrl-d"),
            (b"\x7f", "retroceso"),
            (b"\r", "\n"),
            (b"\t", "tab"),
            (b"\x1b[A", "flecha"),
            (b"\x1bOB", "flecha"),
            (b"\x1bx", "otra"),
            (b"\x1b[3~", "otra"),
        ):
            with self.subTest(enviado):
                (evento,) = self.leer(enviado)
                self.assertEqual(evento.tecla, nombre)

    def test_un_esc_suelto_tarda_lo_que_dice_el_ajuste_y_es_esc(self):
        lectura, escritura = self.tuberia()
        os.write(escritura, b"\x1b")
        inicio = time.monotonic()
        evento = terminal.leer_tecla(lectura)
        tardo = time.monotonic() - inicio
        self.assertEqual(evento.tecla, "esc")
        self.assertGreaterEqual(
            tardo,
            ajustes.ESPERA_DE_LA_SECUENCIA / terminal.MILISEGUNDOS_POR_SEGUNDO * 0.9,
        )

    def test_un_caracter_de_varios_bytes_es_un_solo_evento(self):
        for caracter in ("é", "€", "💥"):
            with self.subTest(caracter):
                eventos = self.leer(caracter.encode("utf-8") + b"a", 2)
                self.assertEqual([e.tecla for e in eventos], [caracter, "a"])

    def test_tm14_dos_caracteres_que_llegan_a_la_vez_son_dos_eventos(self):
        """La tecla muerta entrega `^` y la pulsación siguiente a la vez: si se leyera de golpe serían uno solo."""
        primero, segundo = self.leer(b"^(", 2)
        self.assertEqual((primero.tecla, segundo.tecla), ("^", "("))
        self.assertLessEqual(
            segundo.instante - primero.instante, 1
        )  # el mismo instante, salvo el redondeo a milisegundos
        self.assertGreaterEqual(segundo.instante, primero.instante)

    def test_ctrl_n_justo_detras_de_un_signo_llega_despues_y_en_orden(self):
        primero, segundo = self.leer(b"^\x0e", 2)
        self.assertEqual((primero.tecla, segundo.tecla), ("^", "ctrl-n"))

    def test_el_byte_de_ctrl_c_lanza_KeyboardInterrupt_y_sale_por_el_mismo_camino_que_la_senal(
        self,
    ):
        """Solo llega como byte si ISIG estaba apagado al arrancar; entonces tiene que valer lo mismo que la señal."""
        lectura, escritura = self.tuberia()
        os.write(escritura, b"\x03")
        with self.assertRaises(KeyboardInterrupt):
            terminal.leer_tecla(lectura)

    def test_una_secuencia_cortada_por_el_final_de_la_entrada_se_entrega_y_la_lectura_siguiente_sale_con_129(
        self,
    ):
        for cortada in (b"\x1b[", b"\xe2\x82"):
            with self.subTest(cortada):
                lectura, escritura = self.tuberia()
                os.write(escritura, cortada)
                os.close(escritura)
                evento = terminal.leer_tecla(lectura)
                self.assertEqual(evento.tecla, "otra")
                with self.assertRaises(SystemExit) as contexto:
                    terminal.leer_tecla(lectura)
                self.assertEqual(contexto.exception.code, 128 + signal.SIGHUP)

    def test_el_instante_es_un_entero_en_milisegundos_que_avanza(self):
        lectura, escritura = self.tuberia()
        os.write(escritura, b"a")
        antes = terminal.leer_tecla(lectura)
        time.sleep(0.05)
        os.write(escritura, b"b")
        despues = terminal.leer_tecla(lectura)
        self.assertIsInstance(antes.instante, int)
        self.assertGreaterEqual(despues.instante - antes.instante, 40)
        self.assertLess(despues.instante - antes.instante, 500)

    def test_ex9_con_la_entrada_cerrada_sale_con_el_codigo_de_sighup(self):
        lectura, escritura = self.tuberia()
        os.close(escritura)
        with self.assertRaises(SystemExit) as contexto:
            terminal.leer_tecla(lectura)
        self.assertEqual(contexto.exception.code, 128 + signal.SIGHUP)

    def test_con_un_descriptor_que_ya_no_existe_tambien_sale_con_el_codigo_de_sighup(
        self,
    ):
        lectura, escritura = os.pipe()
        os.close(lectura)
        self.addCleanup(self.cerrar, escritura)
        with self.assertRaises(SystemExit) as contexto:
            terminal.leer_tecla(lectura)
        self.assertEqual(contexto.exception.code, 128 + signal.SIGHUP)


class PruebasDeComprobarTerminal(unittest.TestCase):
    def cambiar(self, objeto, nombre, valor):
        anterior = getattr(objeto, nombre)
        setattr(objeto, nombre, valor)
        self.addCleanup(setattr, objeto, nombre, anterior)

    def test_con_la_entrada_redirigida_lanza_SinTerminal(self):
        self.cambiar(sys, "stdin", io.StringIO(""))
        with self.assertRaises(SinTerminal) as contexto:
            terminal.comprobar_terminal(ajustes.COLUMNAS_MINIMAS)
        self.assertIn("terminal de verdad", str(contexto.exception))

    def test_sin_termios_lanza_SinTerminal_con_un_aviso_claro(self):
        self.cambiar(terminal, "termios", None)
        with self.assertRaises(SinTerminal) as contexto:
            terminal.comprobar_terminal(ajustes.COLUMNAS_MINIMAS)
        self.assertIn("termios", str(contexto.exception))

    def test_SinTerminal_es_un_error_de_acupy(self):
        self.cambiar(sys, "stdin", io.StringIO(""))
        with self.assertRaises(ErrorDeAcupy):
            terminal.comprobar_terminal(ajustes.COLUMNAS_MINIMAS)


@SOLO_EN_UNIX
class PruebasDeLoQueNecesitaUnaTerminal(unittest.TestCase):
    """Lo que sin terminal de verdad no se puede ni intentar: aquí se comprueba que falla como debe y por qué hace falta pty."""

    def test_entrar_en_modo_crudo_sobre_una_tuberia_falla_porque_termios_solo_habla_con_terminales(
        self,
    ):
        lectura, escritura = os.pipe()
        self.addCleanup(os.close, lectura)
        self.addCleanup(os.close, escritura)
        with self.assertRaises(termios.error):
            terminal.entrar_en_modo_crudo(lectura)

    def test_devolver_terminal_sin_terminal_que_devolver_devuelve_False_y_no_lanza(
        self,
    ):
        maestro, esclavo = pty.openpty()
        self.addCleanup(os.close, maestro)
        self.addCleanup(os.close, esclavo)
        atributos = termios.tcgetattr(esclavo)
        lectura, escritura = os.pipe()
        self.addCleanup(os.close, lectura)
        self.addCleanup(os.close, escritura)
        self.assertFalse(terminal.devolver_terminal(lectura, atributos))


# ============================================================ con pty


@SOLO_EN_UNIX
class PruebasConPty(unittest.TestCase):
    def arrancar(self, programa=None, **opciones):
        """Lanza el programa de juguete en su propia pseudo-terminal, y deja programada su limpieza para que ocurra
        aunque la prueba falle: nadie más tiene que devolver nada."""
        proceso, maestro, esclavo = lanzar(
            el_programa() if programa is None else programa, **opciones
        )
        self.addCleanup(limpiar, proceso, maestro, esclavo)
        return proceso, maestro, esclavo

    def comprobar_tras_salir(self, esclavo, maestro, original, mensaje=None):
        actuales = atributos_tras_salir(esclavo, maestro)
        if actuales is not None:
            self.assertEqual(actuales, original, mensaje)

    def listo(self, maestro):
        texto, _ = leer_hasta(maestro, "LISTO")
        self.assertIn(
            "LISTO", texto, "el programa no llegó a ponerse en marcha: " + texto
        )

    def test_en_modo_crudo_y_cada_tecla_al_instante_sin_intro_y_sin_eco(self):
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.listo(maestro)
        self.assertTrue(
            en_crudo(termios.tcgetattr(esclavo)),
            "durante la ejecución la terminal tiene que estar en modo crudo",
        )
        teclas = [
            (b"a", "a"),
            (b"{", "{"),
            (b">", ">"),
            (b"-", "-"),
            (b"[", "["),
            (b"]", "]"),
            (b"\xc3\xa9", "é"),
            (b"\xe2\x82\xac", "€"),
            (b"\xf0\x9f\x92\xa5", "💥"),
            (b"\x1b[A", "flecha"),
            (b"\x1b", "esc"),
            (b"\r", "\n"),
            (b"\t", "tab"),
            (b"\x7f", "retroceso"),
            (b"\x1bx", "otra"),
            (b"\x0e", "ctrl-n"),
        ]
        for enviado, nombre in teclas:
            with self.subTest(enviado):
                os.write(maestro, enviado)
                esperado = "TECLA " + repr(nombre)
                texto, tardo = leer_hasta(maestro, esperado)
                self.assertIn(esperado, texto)
                self.assertLess(
                    tardo,
                    0.5,
                    "la tecla tarda en llegar: tiene que contarse al instante",
                )
        os.write(
            maestro, b"\xc3"
        )  # el acento llega en dos trozos y sigue siendo una sola tecla
        time.sleep(0.05)
        os.write(maestro, b"\xb1")
        texto, _ = leer_hasta(maestro, "TECLA 'ñ'")
        self.assertIn("TECLA 'ñ'", texto)
        os.write(maestro, b"\x04")
        texto, _ = leer_hasta(maestro, "FIN devuelta=True")
        self.assertEqual(esperar(proceso), 0)
        self.assertIn("FIN devuelta=True", texto)
        self.comprobar_tras_salir(
            esclavo,
            maestro,
            original,
            "al salir la terminal tiene que ser EXACTAMENTE la del principio",
        )
        self.assertIn(
            "\x1b[0m\x1b[?25h",
            texto,
            "al devolver la terminal se reinicia el color y se vuelve a ver el cursor",
        )

    def test_cada_salida_ordenada_deja_la_terminal_exactamente_como_estaba(self):
        salidas = [
            ("Ctrl-C", lambda p, m: os.write(m, b"\x03"), 130),
            (
                "Ctrl-\\ (SIGQUIT)",
                lambda p, m: os.write(m, b"\x1c"),
                128 + signal.SIGQUIT,
            ),
            (
                "kill (SIGTERM) desde otra ventana",
                lambda p, m: os.kill(p.pid, signal.SIGTERM),
                128 + signal.SIGTERM,
            ),
            ("SIGHUP", lambda p, m: os.kill(p.pid, signal.SIGHUP), 128 + signal.SIGHUP),
            ("Ctrl-D", lambda p, m: os.write(m, b"\x04"), 0),
        ]
        for nombre, enviar, codigo_esperado in salidas:
            with self.subTest(nombre):
                proceso, maestro, esclavo = self.arrancar()
                original = termios.tcgetattr(esclavo)
                self.listo(maestro)
                time.sleep(0.1)
                enviar(proceso, maestro)
                self.assertEqual(esperar(proceso), codigo_esperado)
                self.comprobar_tras_salir(esclavo, maestro, original)
                texto, _ = leer_hasta(maestro, "FIN devuelta=True", plazo=0.5)
                self.assertIn("FIN devuelta=True", texto)

    def test_una_segunda_interrupcion_durante_la_limpieza_no_la_corta(self):
        """ignorar_senales: mientras se limpia, un kill que llega no puede dejar la terminal a medias."""
        proceso, maestro, esclavo = self.arrancar(el_programa(pausa_al_limpiar=0.6))
        original = termios.tcgetattr(esclavo)
        self.listo(maestro)
        os.write(
            maestro, b"\x03"
        )  # Ctrl-C: empieza la limpieza, que ahora dura más de medio segundo
        time.sleep(0.2)
        os.kill(
            proceso.pid, signal.SIGTERM
        )  # una segunda interrupción en mitad de la limpieza
        self.assertEqual(
            esperar(proceso),
            130,
            "la limpieza no se interrumpe: el código sigue siendo el del Ctrl-C",
        )
        self.comprobar_tras_salir(esclavo, maestro, original)

    def test_ctrl_z_devuelve_la_terminal_mientras_duerme_y_fg_la_pone_en_crudo(self):
        _proceso, maestro, esclavo = self.arrancar(SHELL_DE_JUGUETE % el_programa())
        original = termios.tcgetattr(esclavo)
        self.listo(maestro)
        os.write(maestro, b"\x1a")
        texto, _ = leer_hasta(maestro, "SHELL: trabajo")
        self.assertIn(
            "trabajo parado", texto, "Ctrl-Z tiene que dejar el programa parado"
        )
        self.assertEqual(
            termios.tcgetattr(esclavo),
            original,
            "mientras está parado la terminal es la de siempre",
        )
        os.write(maestro, b"fg\r")
        texto, _ = leer_hasta(maestro, "SHELL: leo")
        self.assertIn(
            "SHELL: leo 'fg\\n'",
            texto,
            "el shell, en modo normal, recibe la línea completa",
        )
        time.sleep(0.3)
        self.assertTrue(
            en_crudo(termios.tcgetattr(esclavo)),
            "al reanudarse el programa vuelve al modo crudo",
        )
        os.write(maestro, b"x")
        texto, _ = leer_hasta(maestro, "TECLA 'x'")
        self.assertIn("REPINTAR", texto, "tras un fg hay que volver a pintar")
        self.assertIn("TECLA 'x'", texto)
        os.write(maestro, b"\x04")
        texto, _ = leer_hasta(maestro, "SHELL: el trabajo acabó")
        self.assertIn("con código 0", texto)
        time.sleep(0.2)
        self.comprobar_tras_salir(esclavo, maestro, original)

    def test_un_fallo_interno_enseña_la_traza_con_la_terminal_ya_devuelta(self):
        proceso, maestro, esclavo = self.arrancar(el_programa(romper_en=3))
        original = termios.tcgetattr(esclavo)
        self.listo(maestro)
        os.write(maestro, b"a")
        os.write(maestro, b"b")
        os.write(maestro, b"c")
        texto, _ = leer_hasta(maestro, "RuntimeError: fallo provocado", plazo=2.0)
        self.assertIn(
            "RuntimeError: fallo provocado",
            texto,
            "un fallo no se traga: sale la traza",
        )
        self.assertEqual(esperar(proceso), 1)
        self.comprobar_tras_salir(esclavo, maestro, original)

    def test_kill_9_es_el_limite_conocido_la_terminal_se_queda_en_crudo(self):
        proceso, maestro, esclavo = self.arrancar()
        original = termios.tcgetattr(esclavo)
        self.listo(maestro)
        os.kill(proceso.pid, signal.SIGKILL)
        esperar(proceso)
        actuales = atributos_tras_salir(esclavo, maestro)
        if (
            actuales is not None
        ):  # en macOS la terminal revocada no deja mirar: no hay nada que comprobar
            self.assertTrue(
                en_crudo(actuales),
                "con kill -9 ningún programa puede limpiar: se arregla con «reset»",
            )
        restaurar_atributos(esclavo, original)

    @unittest.skipIf(sys.platform == "darwin", NO_EN_MACOS_VENTANA_CERRADA)
    def test_cerrar_la_ventana_no_cuelga_al_programa_y_sale_con_el_codigo_de_sighup(
        self,
    ):
        proceso, maestro, _esclavo = self.arrancar()
        self.listo(maestro)
        time.sleep(0.1)
        os.close(maestro)  # es lo que pasa cuando se cierra la ventana del terminal
        self.assertEqual(esperar(proceso), 128 + signal.SIGHUP)

    def salida_con_la_ventana_cerrada_en_mitad_de(self, enviado):
        """Cierra la ventana cuando solo ha llegado una parte de la tecla y SIGHUP no llega al programa: lo único que
        puede avisarle es el error de la segunda o la tercera lectura. Devuelve (código, lo que salió por stderr)."""
        with tempfile.TemporaryFile() as errores:
            proceso, maestro, _esclavo = self.arrancar(
                el_programa(ignorar_sighup=True), stderr=errores
            )
            self.listo(maestro)
            os.write(maestro, enviado)
            time.sleep(0.2)  # que la lectura ya esté esperando el resto
            os.close(maestro)
            codigo = esperar(proceso)
            errores.seek(0)
            return codigo, errores.read().decode("utf-8", "replace")

    @unittest.skipIf(sys.platform == "darwin", NO_EN_MACOS_VENTANA_CERRADA)
    def test_ex9c_ventana_cerrada_en_mitad_de_una_flecha_sale_con_129_y_sin_traza(self):
        for enviado in (b"\x1b[", b"\x1b", b"\x1b[1;5"):
            with self.subTest(enviado):
                codigo, errores = self.salida_con_la_ventana_cerrada_en_mitad_de(
                    enviado
                )
                self.assertEqual(codigo, 128 + signal.SIGHUP)
                self.assertNotIn("Traceback", errores)

    @unittest.skipIf(sys.platform == "darwin", NO_EN_MACOS_VENTANA_CERRADA)
    def test_ex9d_ventana_cerrada_en_mitad_de_una_letra_acentuada_sale_con_129_y_sin_traza(
        self,
    ):
        for enviado in (b"\xc3", b"\xe2\x82", b"\xf0\x9f\x92"):
            with self.subTest(enviado):
                codigo, errores = self.salida_con_la_ventana_cerrada_en_mitad_de(
                    enviado
                )
                self.assertEqual(codigo, 128 + signal.SIGHUP)
                self.assertNotIn("Traceback", errores)

    def test_con_isig_apagado_ctrl_c_llega_como_byte_y_sale_igual_que_con_la_senal(
        self,
    ):
        """La tabla de teclas promete que Ctrl-C interrumpe en todas las terminales, también en las que arrancan con ISIG apagado."""
        proceso, maestro, esclavo = self.arrancar()
        atributos = termios.tcgetattr(esclavo)
        atributos[
            3
        ] &= (
            ~termios.ISIG
        )  # como `stty -isig`, antes de que el programa guarde su «antes»
        termios.tcsetattr(esclavo, termios.TCSANOW, atributos)
        original = termios.tcgetattr(esclavo)
        self.listo(maestro)
        os.write(maestro, b"\x03")
        self.assertEqual(esperar(proceso), 130)
        self.comprobar_tras_salir(esclavo, maestro, original)
        texto, _ = leer_hasta(maestro, "FIN devuelta=True", plazo=0.5)
        self.assertIn("FIN devuelta=True", texto)

    def test_una_rafaga_de_ctrl_c_no_deja_la_terminal_a_medias(self):
        mal = 0
        for _ in range(20):
            proceso, maestro, esclavo = lanzar(el_programa())
            try:
                original = termios.tcgetattr(esclavo)
                leer_hasta(maestro, "LISTO")
                os.write(maestro, b"\x03" * 6)
                esperar(proceso)
                actuales = atributos_tras_salir(esclavo, maestro)
                if actuales is not None and actuales != original:
                    mal += 1
            finally:
                limpiar(proceso, maestro, esclavo)
        self.assertEqual(mal, 0, "la terminal tiene que quedar siempre como estaba")

    def test_cambiar_el_tamano_de_la_ventana_marca_repintar(self):
        _proceso, maestro, _esclavo = self.arrancar()
        self.listo(maestro)
        poner_tamano(
            maestro, FILAS_DE_LA_VENTANA, COLUMNAS_DE_LA_VENTANA + 10
        )  # el sistema avisa con SIGWINCH
        time.sleep(0.2)
        os.write(maestro, b"a")
        texto, _ = leer_hasta(maestro, "TECLA 'a'")
        self.assertIn("REPINTAR", texto)
        self.assertLess(texto.index("REPINTAR"), texto.index("TECLA 'a'"))

    def test_sin_terminal_avisa_sale_con_2_y_no_cae_con_una_traza(self):
        sin_entrada = subprocess.run(
            [sys.executable, "-c", el_programa()],
            input=b"",
            capture_output=True,
            cwd=RAIZ,
            check=False,
        )
        self.assertEqual(sin_entrada.returncode, 2)
        self.assertIn(b"terminal de verdad", sin_entrada.stderr)
        self.assertNotIn(b"Traceback", sin_entrada.stderr)
        maestro, esclavo = pty.openpty()
        self.addCleanup(os.close, maestro)
        self.addCleanup(os.close, esclavo)
        sin_salida = subprocess.run(
            [sys.executable, "-c", el_programa()],
            stdin=esclavo,
            capture_output=True,
            cwd=RAIZ,
            check=False,
        )
        self.assertEqual(sin_salida.returncode, 2)
        self.assertIn(b"terminal de verdad", sin_salida.stderr)
        self.assertNotIn(b"Traceback", sin_salida.stderr)

    def test_sin_termios_avisa_sale_con_2_y_no_cae_con_una_traza(self):
        programa = (
            f"import sys\nsys.modules['termios'] = None\nsys.path.insert(0, {RAIZ!r})\n"
            "import acupy_terminal as t\nfrom acupy_nucleo import SinTerminal\n"
            "try:\n    t.comprobar_terminal(80)\nexcept SinTerminal as error:\n    print(error, file=sys.stderr)\n    sys.exit(2)\n"
        )
        proceso = subprocess.run(
            [sys.executable, "-c", programa], capture_output=True, check=False
        )
        self.assertEqual(proceso.returncode, 2)
        self.assertIn(b"termios", proceso.stderr)
        self.assertNotIn(b"Traceback", proceso.stderr)

    def test_una_terminal_estrecha_no_arranca_y_dice_cuanto_falta(self):
        estrecha = ajustes.COLUMNAS_MINIMAS - 20
        proceso, maestro, _esclavo = self.arrancar(columnas=estrecha)
        texto, _ = leer_hasta(maestro, "hacen falta")
        self.assertEqual(esperar(proceso), 2)
        self.assertIn(
            f"Faltan 20 columnas: la terminal mide {estrecha} y hacen falta {ajustes.COLUMNAS_MINIMAS}.",
            texto,
        )

    def test_con_justo_las_columnas_minimas_si_arranca(self):
        proceso, maestro, _esclavo = self.arrancar(columnas=ajustes.COLUMNAS_MINIMAS)
        self.listo(maestro)
        os.write(maestro, b"\x04")
        self.assertEqual(esperar(proceso), 0)

    def test_la_terminal_de_quien_ejecuta_las_pruebas_no_cambia(self):
        """Si las pruebas se ejecutan en una terminal de verdad, sus atributos son los mismos antes y después."""
        if not sys.stdin.isatty():
            self.skipTest("las pruebas no se están ejecutando en una terminal")
        antes = termios.tcgetattr(sys.stdin.fileno())
        proceso, maestro, _esclavo = self.arrancar()
        self.listo(maestro)
        os.write(maestro, b"\x03")
        esperar(proceso)
        self.assertEqual(termios.tcgetattr(sys.stdin.fileno()), antes)


# ============================================================ lo que se puede decir del código


class PruebasDelCodigo(unittest.TestCase):
    def test_nu1_ningun_numero_suelto_en_acupy_terminal(self):
        """Los números que deciden algo salen de ajustes; los hechos de la terminal tienen su constante con nombre, arriba del todo.
        Solo se admiten sueltos el 0 y el 1 (un índice, una comparación con cero)."""
        for numero, linea in enumerate(codigo_del_terminal().split("\n"), 1):
            sin_textos = re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', '""', linea)
            if re.match(r"^[A-Z_0-9]+ = ", sin_textos):
                continue  # una constante con nombre: ahí sí van los números
            for suelto in re.findall(r"(?<![\w.])\d[\w.]*", sin_textos):
                with self.subTest(linea=numero, numero=suelto):
                    self.assertIn(
                        suelto, ("0", "1"), "número suelto en: " + linea.strip()
                    )

    def test_los_ajustes_que_usa_los_toma_de_ajustes(self):
        self.assertIn("ajustes.ESPERA_DE_LA_SECUENCIA", codigo_del_terminal())

    def test_ex7_ningun_except_sin_nombre_ni_pass_que_se_trague_el_error(self):
        codigo = codigo_del_terminal()
        self.assertIsNone(re.search(r"except\s*:", codigo))
        self.assertNotIn("except Exception", codigo)
        self.assertIsNone(re.search(r"\bpass\b", codigo))

    def test_la_terminal_no_decide_nada_de_las_reglas(self):
        """No sabe qué es un acierto: no importa el núcleo más que para el Evento y los errores."""
        importaciones = re.findall(
            r"from acupy_nucleo import ([^\n]+)", codigo_del_terminal()
        )
        self.assertEqual(importaciones, ["Evento, SinTerminal"])


if __name__ == "__main__":
    unittest.main()
