# SPDX-License-Identifier: GPL-3.0-or-later
"""acupy_terminal.py · la frontera con la terminal.

Lo único que habla con `termios`, con los bytes del teclado, con las señales y con la pantalla. Entrega al núcleo un Evento
(la tecla y su instante) y nada de la terminal: el núcleo no sabe qué es un byte, un descriptor ni una señal. Pinta las
pantallas: los avisos de carga, el ejercicio en curso, el resultado de cada ejercicio y el resumen de la sesión.

Cómo se usa (así lo hace `main`, en acupy.py):

    comprobar_terminal(ajustes.COLUMNAS_MINIMAS)       # lanza SinTerminal si no hay terminal de verdad
    antes = termios.tcgetattr(fd)
    instalar_senales(fd, antes, sesion)                 # antes de entrar en modo crudo
    try:
        entrar_en_modo_crudo(fd)
        evento = leer_tecla(fd)                         # una tecla, al instante, sin Intro y sin eco
        ...
    finally:
        ignorar_senales()                               # nada puede interrumpir la limpieza
        devolver_terminal(fd, antes)                    # la terminal, exactamente como estaba

Solo biblioteca estándar (os, select, signal, sys, time, tty, termios): macOS y Linux.
"""

import os
import select
import signal
import sys
import textwrap
import time

import ajustes
from acupy_nucleo import Evento, SinTerminal

try:
    import termios
    import tty
except ImportError:
    # Razón: termios y tty no existen en Windows; sin ellos no se arranca, pero con un aviso claro y no con una traza.
    termios = None
    tty = None

# fmt: off
# (el formateador no entra aquí: cada constante, en su línea y con su comentario al lado)

# ---- Lo que no son ajustes: hechos del teclado y de la terminal, con nombre. Lo que decide algo, en ajustes.py.
MILISEGUNDOS_POR_SEGUNDO = 1000  # para pasar de segundos a milisegundos
BASE_DE_LOS_CODIGOS_DE_SENAL = 128  # convención de Unix: salir por la señal n vale el código 128 + n
UN_BYTE = 1  # de un byte en un byte: así dos caracteres que llegan a la vez siguen siendo dos eventos
LARGO_MAXIMO_DE_UNA_SECUENCIA = 12  # bytes que se leen, como mucho, de una secuencia «Esc [ …»
PRIMER_BYTE_FINAL_DE_UNA_SECUENCIA = 0x40  # los bytes de 0x40 a 0x7E cierran una secuencia «Esc [ …»
ULTIMO_BYTE_FINAL_DE_UNA_SECUENCIA = 0x7E
LONGITUD_DE_UN_UTF8 = ((0xF0, 4), (0xE0, 3), (0xC0, 2))  # (primer byte desde, bytes que tiene el carácter)
PRIMER_BYTE_DE_UN_UTF8_LARGO = 0xC0  # desde este byte empieza un carácter de varios bytes

ESC = b"\x1b"
PRINCIPIOS_DE_SECUENCIA = (b"\x1b[", b"\x1bO")
LETRAS_DE_LAS_FLECHAS = "ABCD"  # Esc [ A, B, C, D: arriba, abajo, derecha, izquierda
CARACTER_DE_SUSTITUCION = "\ufffd"  # lo que sale al decodificar bytes que no son UTF-8
REINICIO_DE_LA_PANTALLA = "\x1b[0m\x1b[?25h"  # color normal y cursor visible
NOMBRE_DE_CTRL_C = "ctrl-c"  # el nombre que nombre_de_tecla da al byte 0x03
NOMBRE_DE_CTRL_D = "ctrl-d"  # el de 0x04: siempre vale en una pantalla que espera una tecla
CON_COLOR = not os.environ.get("NO_COLOR")  # NO_COLOR quita el color; sin variable, o vacía, hay color
LIMPIAR_LA_PANTALLA = "\x1b[2J\x1b[H"
NORMAL = "\x1b[0m"
NEGRITA = "\x1b[1m"
INVERSO = "\x1b[7m"
VERDE = "\x1b[32m"
ROJO = "\x1b[31m"
AMARILLO = "\x1b[33m"
CIAN = "\x1b[36m"
ESTILOS_DE_COLOR = (VERDE, ROJO, AMARILLO, CIAN)  # lo que NO_COLOR quita: el inverso y la negrita no son color
MARGEN = "    "
SIMBOLO_DE_INTRO = "↵"
SIMBOLO_DE_UN_FALLO = "^"
NOMBRES_PARA_MOSTRAR = {"\n": "Intro", "ctrl-n": "Ctrl-N", "ctrl-c": "Ctrl-C", "ctrl-d": "Ctrl-D"}
SENALES_DE_SALIDA = ("SIGTERM", "SIGHUP", "SIGQUIT")
SENALES_QUE_SE_IGNORAN_AL_LIMPIAR = ("SIGINT", "SIGTERM", "SIGHUP", "SIGQUIT", "SIGTSTP", "SIGTTOU")
NOMBRES_DE_CONTROL = {
    b"\r": "\n", b"\n": "\n", b"\t": "tab", b"\x7f": "retroceso", b"\x08": "retroceso",
    b"\x1b": "esc", b"\x04": "ctrl-d", b"\x03": "ctrl-c", b"\x0e": "ctrl-n",
}
# fmt: on


# ============================================================ ¿hay terminal?


def comprobar_terminal(columnas_minimas):
    """No hace nada si hay una terminal de verdad y mide lo que hace falta; si no, lanza SinTerminal."""
    if termios is None:
        raise SinTerminal("Acupy necesita termios (macOS o Linux).")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise SinTerminal(
            "Acupy necesita una terminal de verdad: lánzalo sin redirigir la entrada ni la salida."
        )
    try:
        columnas = os.get_terminal_size(sys.stdout.fileno()).columns
    except OSError as error:
        raise SinTerminal("No se puede saber cuánto mide la terminal.") from error
    if columnas < columnas_minimas:
        faltan = columnas_minimas - columnas
        palabra = "Falta" if faltan == 1 else "Faltan"
        plural = "columna" if faltan == 1 else "columnas"
        raise SinTerminal(
            f"{palabra} {faltan} {plural}: la terminal mide {columnas} y hacen falta {columnas_minimas}."
        )


# ============================================================ la terminal en crudo, y devuelta


def guardar_atributos(fd):
    """Los atributos de la terminal tal como están ahora, para devolverlos al salir."""
    return termios.tcgetattr(fd)


def entrar_en_modo_crudo(fd):
    """Sin esperar al Intro y sin eco; las señales (Ctrl-C…) siguen funcionando."""
    tty.setcbreak(fd)


def devolver_terminal(fd, antes):
    """Deja la terminal como estaba y reinicia el color y el cursor. Devuelve False si ya no hay terminal que devolver."""
    try:
        termios.tcsetattr(fd, termios.TCSAFLUSH, antes)
    except termios.error:
        # Razón: si se ha cerrado la ventana la terminal ya no existe y no hay nada que devolver.
        return False
    try:
        sys.stdout.write(REINICIO_DE_LA_PANTALLA)
        sys.stdout.flush()
    except (OSError, ValueError):
        # Razón: la salida también puede haberse cerrado (OSError) o estar ya cerrada del todo (ValueError).
        return False
    return True


def ignorar_senales():
    """Mientras se limpia no puede interrumpir nada: una segunda interrupción no deja la terminal a medias."""
    for nombre in SENALES_QUE_SE_IGNORAN_AL_LIMPIAR:
        signal.signal(getattr(signal, nombre), signal.SIG_IGN)


def instalar_senales(fd, antes, sesion):
    """Las formas de salir que se pueden atrapar pasarán por el `finally` de main.

    Ctrl-C sigue siendo KeyboardInterrupt. Las demás salidas lanzan SystemExit con 128 + la señal. Solo sale la
    primera: las que llegan detrás (una ráfaga de Ctrl-C) no hacen nada, porque si una cayera entre la primera y el
    `ignorar_senales` del `finally`, cortaría la limpieza y la terminal se quedaría en crudo. Ctrl-Z devuelve la
    terminal mientras el programa duerme y la vuelve a poner en crudo al despertar; el cambio de tamaño solo marca
    `sesion.repintar`. `sesion` es cualquier objeto con ese atributo."""
    saliendo = False

    def interrumpir(numero, marco):
        nonlocal saliendo
        if saliendo:
            return
        saliendo = True
        raise KeyboardInterrupt

    def salir(numero, marco):
        nonlocal saliendo
        if saliendo:
            return
        saliendo = True
        raise SystemExit(BASE_DE_LOS_CODIGOS_DE_SENAL + numero)

    def suspender(numero, marco):
        devolver_terminal(fd, antes)  # mientras duerme, la terminal es la de siempre
        signal.signal(signal.SIGTSTP, signal.SIG_DFL)
        os.kill(
            os.getpid(), signal.SIGTSTP
        )  # aquí se para el programa, hasta que llegue un fg
        signal.signal(signal.SIGTSTP, suspender)  # al despertar sigue por aquí
        entrar_en_modo_crudo(fd)
        sesion.repintar = True

    def cambio_de_tamano(numero, marco):
        sesion.repintar = True

    signal.signal(signal.SIGINT, interrumpir)
    for nombre in SENALES_DE_SALIDA:
        signal.signal(getattr(signal, nombre), salir)
    signal.signal(signal.SIGTSTP, suspender)
    signal.signal(signal.SIGWINCH, cambio_de_tamano)


# ============================================================ leer una tecla


def hay_mas(fd, espera):
    """¿Llega algo por la entrada antes de que pasen `espera` segundos?"""
    return len(select.select([fd], [], [], espera)[0]) > 0


def leer_n(fd, cuantos):
    """Lee exactamente cuantos bytes, o menos si se cierra la entrada."""
    datos = b""
    while len(datos) < cuantos:
        trozo = os.read(fd, cuantos - len(datos))
        if trozo == b"":
            return datos
        datos += trozo
    return datos


def bytes_de_un_utf8(primero):
    """Cuántos bytes tiene el carácter UTF-8 que empieza por ese byte."""
    for desde, largo in LONGITUD_DE_UN_UTF8:
        if primero >= desde:
            return largo
    return UN_BYTE


def leer_una_secuencia_de_escape(fd):
    """Lo que viene tras un Esc: nada (era un Esc), una flecha y compañía, o Alt + tecla."""
    if not hay_mas(fd, ajustes.ESPERA_DE_LA_SECUENCIA / MILISEGUNDOS_POR_SEGUNDO):
        return ESC
    segundo = leer_n(fd, UN_BYTE)
    datos = ESC + segundo
    if segundo == b"[":
        while len(datos) < LARGO_MAXIMO_DE_UNA_SECUENCIA:
            siguiente = leer_n(fd, UN_BYTE)
            datos += siguiente
            if (
                siguiente == b""
                or PRIMER_BYTE_FINAL_DE_UNA_SECUENCIA
                <= siguiente[0]
                <= ULTIMO_BYTE_FINAL_DE_UNA_SECUENCIA
            ):
                break
    elif segundo == b"O":
        datos += leer_n(fd, UN_BYTE)
    return datos


def nombre_de_tecla(octetos):
    """El nombre que entiende el núcleo para los bytes de una tecla."""
    if octetos in NOMBRES_DE_CONTROL:
        return NOMBRES_DE_CONTROL[octetos]
    if octetos.startswith(PRINCIPIOS_DE_SECUENCIA):
        if chr(octetos[-1]) in LETRAS_DE_LAS_FLECHAS:
            return "flecha"
        return "otra"
    if octetos.startswith(ESC):
        return "otra"  # Alt/Opción + una tecla
    texto = octetos.decode("utf-8", "replace")
    if len(texto) == 1 and texto.isprintable() and texto != CARACTER_DE_SUSTITUCION:
        return texto
    return "otra"


def leer_tecla(fd):
    """Bloquea hasta que se pulsa una tecla y la devuelve como un Evento, con el instante en milisegundos enteros.

    Se lee de byte en byte: una tecla muerta entrega dos caracteres a la vez y deben salir dos eventos.
    El instante es el de la llegada del primer byte, no el de terminar de armar la secuencia.

    Si la entrada se cierra, o la terminal ya no existe, lanza SystemExit con el código de SIGHUP. Esto vale para
    TODAS las lecturas, no solo para la primera: una ventana puede cerrarse en mitad de una flecha o de una letra
    acentuada, y entonces falla la segunda o la tercera lectura, no la primera. Por eso el `try` envuelve todo el cuerpo.

    Si llega el byte de Ctrl-C (solo ocurre si ISIG estaba apagado cuando se arrancó: con ISIG encendido, Ctrl-C es la
    señal SIGINT y nunca llega como byte), lanza KeyboardInterrupt, para que salga por el mismo camino que la señal."""
    codigo_de_entrada_cerrada = BASE_DE_LOS_CODIGOS_DE_SENAL + signal.SIGHUP
    try:
        primero = os.read(fd, UN_BYTE)
        instante = int(time.monotonic() * MILISEGUNDOS_POR_SEGUNDO)
        if primero == b"":
            raise SystemExit(codigo_de_entrada_cerrada)
        if primero == ESC:
            octetos = leer_una_secuencia_de_escape(fd)
        elif primero[0] >= PRIMER_BYTE_DE_UN_UTF8_LARGO:
            octetos = primero + leer_n(fd, bytes_de_un_utf8(primero[0]) - UN_BYTE)
        else:
            octetos = primero
    except OSError as error:
        raise SystemExit(codigo_de_entrada_cerrada) from error
    nombre = nombre_de_tecla(octetos)
    if nombre == NOMBRE_DE_CTRL_C:
        raise KeyboardInterrupt
    return Evento(nombre, instante)


# ============================================================ esperar una tecla de entre unas pocas


def esperar_tecla(fd, permitidas):
    """Espera hasta que se pulsa una de las `permitidas` (o Ctrl-D, que siempre vale) y devuelve su nombre. Ignora las demás."""
    while True:
        tecla = leer_tecla(fd).tecla
        if tecla in permitidas or tecla == NOMBRE_DE_CTRL_D:
            return tecla


# ============================================================ las pantallas: cada una en su función, enteras cada vez


def pintar(texto, *estilos):
    """El texto con esos estilos; con NO_COLOR se quitan los colores y quedan el inverso y la negrita."""
    if not CON_COLOR:
        estilos = [estilo for estilo in estilos if estilo not in ESTILOS_DE_COLOR]
    if not estilos:
        return texto
    return "".join(estilos) + texto + NORMAL


def recortar(texto, ancho):
    if len(texto) <= ancho:
        return texto
    return texto[: ancho - 1] + "…"


def la_raya():
    return "─" * ajustes.COLUMNAS_MINIMAS


def texto_de_las_teclas(pares):
    """La línea de abajo, leyendo las teclas de los ajustes: «Intro: siguiente · q: salir»."""
    return " · ".join(
        f"{NOMBRES_PARA_MOSTRAR.get(tecla, tecla)}: {lo_que_hace}"
        for tecla, lo_que_hace in pares
    )


def pintar_un_caracter(mostrado, lugar, intento):
    """Lo acertado, en verde; el que toca, en inverso; el fallo de la posición que toca, en rojo, y un acierto con fallo previo, en amarillo."""
    if lugar == intento.posicion:
        if lugar in intento.marcadas:
            return pintar(mostrado, INVERSO, ROJO)
        return pintar(mostrado, INVERSO)
    if lugar < intento.posicion:
        if lugar in intento.marcadas:
            return pintar(mostrado, AMARILLO)
        return pintar(mostrado, VERDE)
    return mostrado


def componer_ejercicio(ejercicio, intento, sesion, terminado=False):
    """El texto de la pantalla del ejercicio en curso, sin escribirlo en ningún sitio."""
    ancho = ajustes.COLUMNAS_MINIMAS
    izquierda = f" ACUPY · ejercicio {sesion.turno}"
    derecha = recortar(f"tema: {ejercicio.tema} ", ancho - len(izquierda) - 1)
    titulo = izquierda + " " * max(1, ancho - len(izquierda) - len(derecha)) + derecha
    pantalla = [pintar(titulo, NEGRITA, AMARILLO), la_raya(), ""]
    lugar = 0
    for numero, texto in enumerate(ejercicio.lineas):
        sangria = ejercicio.sangrias[numero]
        fila = MARGEN + " " * sangria
        marcas = MARGEN + " " * sangria
        for caracter in texto[sangria:]:
            fila += pintar_un_caracter(caracter, lugar, intento)
            marcas += SIMBOLO_DE_UN_FALLO if lugar in intento.marcadas else " "
            lugar += 1
        if (
            numero < len(ejercicio.lineas) - 1
        ):  # el Intro que cierra la línea también se teclea
            fila += pintar_un_caracter(SIMBOLO_DE_INTRO, lugar, intento)
            marcas += SIMBOLO_DE_UN_FALLO if lugar in intento.marcadas else " "
            lugar += 1
        pantalla.append(fila)
        if (
            not CON_COLOR and SIMBOLO_DE_UN_FALLO in marcas
        ):  # sin color, el fallo se marca con un símbolo debajo
            pantalla.append(marcas.rstrip())
    fallos = len(intento.marcadas)
    estado = f" {intento.acertados} de {len(ejercicio.objetivo)} caracteres · {fallos} {'fallo' if fallos == 1 else 'fallos'}"
    if terminado:
        teclas = "Terminado · " + texto_de_las_teclas(
            [
                (ajustes.TECLA_PARA_SEGUIR, "siguiente"),
                (ajustes.TECLA_PARA_SALIR, "salir"),
            ]
        )
    else:
        teclas = texto_de_las_teclas(
            [(ajustes.TECLA_PARA_SALTAR, "saltar"), (NOMBRE_DE_CTRL_C, "salir")]
        )
    relleno = " " * max(1, ancho - len(estado) - len(teclas) - 1)
    pantalla += ["", la_raya(), estado + relleno + pintar(teclas, CIAN)]
    return "\n".join(pantalla) + "\n"


def pintar_ejercicio(ejercicio, intento, sesion, salida, terminado=False):
    """Pinta la pantalla del ejercicio en curso, entera. `salida` es sys.stdout o, en las pruebas, un io.StringIO."""
    salida.write(
        LIMPIAR_LA_PANTALLA + componer_ejercicio(ejercicio, intento, sesion, terminado)
    )
    salida.flush()


PREFIJO_DE_UN_AVISO = "  ! "
SANGRIA_DE_LA_CONTINUACION = "    "  # un aviso largo (con la ruta de una carpeta) sigue en la línea de abajo, sin recortarse: la ruta es lo que hay que leer


def lineas_de_los_avisos(avisos):
    """Las líneas de texto de unos avisos: hasta MAXIMO_DE_AVISOS y, si hay más, «y N más». Sin color ni escapes.

    La usan la pantalla de avisos de carga y, bajo el mensaje, la salida con código 1 por falta de ejercicios válidos:
    así en los dos sitios se ven los mismos avisos, y se ve por qué no valía cada ejercicio. Un aviso más largo que la
    pantalla se parte en varias líneas (no se recorta: lleva rutas, y una ruta recortada no sirve)."""
    lineas = []
    for aviso in avisos[: ajustes.MAXIMO_DE_AVISOS]:
        lineas += textwrap.wrap(
            aviso,
            width=ajustes.COLUMNAS_MINIMAS,
            initial_indent=PREFIJO_DE_UN_AVISO,
            subsequent_indent=SANGRIA_DE_LA_CONTINUACION,
            break_long_words=True,
            break_on_hyphens=False,
        ) or [PREFIJO_DE_UN_AVISO.rstrip()]
    if len(avisos) > ajustes.MAXIMO_DE_AVISOS:
        lineas.append(f"  y {len(avisos) - ajustes.MAXIMO_DE_AVISOS} más")
    return lineas


FRAGMENTOS_DE_LA_BARRA = 10  # la barra de precisión tiene diez fragmentos
TANTO_POR_CIENTO = 100  # de una proporción de 0 a 1 al porcentaje que se enseña
FRAGMENTO_LLENO = "█"
FRAGMENTO_VACIO = "░"
SEPARADOR_DE_SIMBOLOS = "  "
SIN_NINGUN_EJERCICIO = "ningún ejercicio terminado"


def dibujar_barra(proporcion):
    """La barra de diez fragmentos y el tanto por ciento: «[█████████░] 96%». `proporcion` va de 0 a 1."""
    llenos = int(proporcion * FRAGMENTOS_DE_LA_BARRA)
    barra = FRAGMENTO_LLENO * llenos + FRAGMENTO_VACIO * (
        FRAGMENTOS_DE_LA_BARRA - llenos
    )
    return f"[{barra}] {round(proporcion * TANTO_POR_CIENTO)}%"


def componer_resultado(resultado, intento, sesion):
    """El texto de la pantalla del final de un ejercicio: velocidad, precisión y símbolos fallados."""
    fallados = (
        SEPARADOR_DE_SIMBOLOS.join(
            sorted(simbolo for simbolo, veces in intento.fallos.items() if veces > 0)
        )
        or "ninguno"
    )
    pantalla = [
        pintar(" EJERCICIO TERMINADO", NEGRITA, VERDE),
        la_raya(),
        f"  velocidad   {round(resultado['ppm'])} ppm",
        f"  precisión   {dibujar_barra(resultado['precision'])}",
        f"  símbolos en que se falló:  {fallados}",
    ]
    if not sesion.puede_guardar:
        pantalla.append(
            pintar(f"  no se guarda: {sesion.motivo_de_no_guardar}", AMARILLO)
        )
    pantalla += [
        la_raya(),
        "  "
        + pintar(
            texto_de_las_teclas(
                [
                    (ajustes.TECLA_PARA_SEGUIR, "siguiente"),
                    (ajustes.TECLA_PARA_SALIR, "salir"),
                ]
            ),
            CIAN,
        ),
    ]
    return "\n".join(pantalla) + "\n"


def pintar_resultado(resultado, intento, sesion, salida):
    """Pinta la pantalla del final de un ejercicio terminado. `salida` es sys.stdout o, en las pruebas, un io.StringIO."""
    salida.write(LIMPIAR_LA_PANTALLA + componer_resultado(resultado, intento, sesion))
    salida.flush()


def componer_resumen(resumen):
    """El texto de la pantalla del resumen de salida. No lee ninguna tecla: se imprime y se sale."""
    if resumen["ppm"] is None:
        velocidad = precision = SIN_NINGUN_EJERCICIO
    else:
        velocidad = f"{round(resumen['ppm'])} ppm"
        precision = dibujar_barra(resumen["precision"])
    debiles = SEPARADOR_DE_SIMBOLOS.join(resumen["debiles"]) or "ninguno"
    pantalla = [
        pintar(" RESUMEN DE LA SESIÓN", NEGRITA, AMARILLO),
        la_raya(),
        f"  ejercicios terminados   {resumen['terminados']}",
        f"  ejercicios saltados     {resumen['saltados']}",
        f"  velocidad media         {velocidad}",
        f"  precisión media         {precision}",
        f"  símbolos débiles ahora  {debiles}",
    ]
    if resumen["sin_textos"]:
        pantalla.append(
            f"  no hay textos con  {SEPARADOR_DE_SIMBOLOS.join(resumen['sin_textos'])} : genera más"
        )
    return "\n".join(pantalla) + "\n"


def pintar_resumen(resumen, salida):
    """Imprime el resumen SIN limpiar la pantalla: se escribe con la terminal ya devuelta y queda en el historial de la ventana."""
    salida.write(componer_resumen(resumen))
    salida.flush()


def componer_avisos(avisos):
    """El texto de la pantalla de avisos de carga: hasta MAXIMO_DE_AVISOS y cuántos más hay."""
    pantalla = [
        pintar(f" AVISOS DE CARGA ({len(avisos)})", NEGRITA, AMARILLO),
        la_raya(),
    ]
    for linea in lineas_de_los_avisos(avisos):
        pantalla.append(
            pintar(linea, AMARILLO) if linea.startswith(PREFIJO_DE_UN_AVISO) else linea
        )
    pantalla += [
        la_raya(),
        " "
        + pintar(texto_de_las_teclas([(ajustes.TECLA_PARA_SEGUIR, "empezar")]), CIAN),
    ]
    return "\n".join(pantalla) + "\n"


def pintar_avisos(avisos, salida):
    """Pinta la pantalla de avisos de carga, entera."""
    salida.write(LIMPIAR_LA_PANTALLA + componer_avisos(avisos))
    salida.flush()
