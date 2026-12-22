# SPDX-License-Identifier: GPL-3.0-or-later
"""acupy.py · el arranque de Acupy: practicar la escritura de código Python con el teclado.

    python3 src/acupy.py

Busca los ejercicios en `<carpeta de datos>/textos/*.txt` (la carpeta de datos es `data/`, en la raíz del programa); si ahí no
hay ninguno válido, usa los `textos/` que trae el programa y lo dice en pantalla. Enseña uno, y se maneja con el teclado:
se teclea el ejercicio (cada tecla cuenta al pulsarla, y el fallo se ve en el acto), Ctrl-N lo salta, y al terminarlo se ven
la velocidad, la precisión y los símbolos fallados; Intro pasa al siguiente y q sale con el resumen de la sesión. Ctrl-C y
Ctrl-D salen en cualquier momento. La terminal vuelve SIEMPRE a como estaba.

Guarda una línea por ejercicio en `<carpeta de datos>/historial.jsonl` (los símbolos débiles que salen de ahí cargan la mano
en el ejercicio siguiente) y la sal de las huellas en `<carpeta de datos>/sal`. Lo tecleado a medias también se guarda, como incompleto.
Este fichero no contiene reglas: llama al núcleo (acupy_nucleo), a los ficheros (acupy_ficheros) y a la terminal (acupy_terminal).
Es el único que mira el reloj (la fecha de cada línea del historial)."""

import datetime
import os
import random
import sys

import acupy_terminal as terminal
import ajustes
from acupy_ficheros import (
    NOMBRE_DEL_HISTORIAL,
    cargar_ejercicios,
    carpeta_de_datos,
    escribir_linea,
    leer_historial,
    leer_o_crear_sal,
    ruta_del_historial,
    se_puede_guardar,
)
from acupy_nucleo import (
    AjustesIncoherentes,
    FicheroIlegible,
    PythonAntiguo,
    Sesion,
    SinEjercicios,
    SinTerminal,
    armar_linea,
    calcular_resultado,
    como_acabo,
    comprobar_ajustes,
    comprobar_python,
    decidir_debiles,
    elegir_ejercicio,
    hay_algo_tecleado,
    huella_de,
    nuevo_intento,
    procesar_evento,
    resumir_sesion,
)

# fmt: off
# (el formateador no entra aquí: cada constante, en su línea y con su comentario al lado)
SALIDA_NORMAL = 0  # los códigos de salida
SIN_EJERCICIOS = 1
NO_ARRANCA = 2
POR_CTRL_C = 130
POR_CERRAR_LA_VENTANA = 129  # SIGHUP: la salida por señal 1 vale 128 + 1; no hay terminal donde imprimir el resumen
CARPETA_DE_SERIE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # la raíz, encima de src/: ahí están `textos/` y `data/`
MENSAJE_DE_INTERRUPCION = "Interrumpido antes de empezar."
FORMATO_DE_LA_FECHA = "%Y-%m-%dT%H:%M:%SZ"  # UTC
# fmt: on


def hora_utc():
    return datetime.datetime.now(datetime.UTC).strftime(FORMATO_DE_LA_FECHA)


def preparar_el_historial(sesion, carpeta, avisos):
    """Dónde se guarda, si se puede, y lo que ya hay guardado. Nunca lanza: lo que no se puede, se avisa y se practica sin guardar.

    Añade a `avisos` lo que haya que decir al arrancar; deja en `sesion.lineas` el historial leído, que es de donde salen
    los símbolos débiles. Es la última llamada del primer `try` de `main`, y por eso su único `except` vive aquí dentro."""
    sesion.carpeta_de_datos = carpeta
    sesion.ruta_del_historial = ruta_del_historial(carpeta)
    sesion.puede_guardar = se_puede_guardar(carpeta)
    if not sesion.puede_guardar:
        sesion.motivo_de_no_guardar = (
            "no hay permiso de escritura en la carpeta de datos"
        )
        avisos.append(
            f"se practica sin guardar: no se puede escribir en {carpeta}"
        )  # lo importante, primero: la ruta larga se recorta
    try:
        lineas, saltadas = leer_historial(sesion.ruta_del_historial)
    except FicheroIlegible as error:  # existe y no se puede leer: se practica sin guardar, para no pisar lo que haya
        avisos.append(str(error))
        if sesion.puede_guardar:  # si ya se había dicho que no se puede escribir, ese motivo es el primero y no se pisa
            avisos.append("se practica sin guardar")
            sesion.puede_guardar = False
            sesion.motivo_de_no_guardar = "el historial no se puede leer"
        return
    sesion.lineas = lineas
    if saltadas:
        avisos.append(
            f"{NOMBRE_DEL_HISTORIAL}: se han saltado {saltadas} líneas que no se entienden"
        )


def guardar_tecleada(intento, sesion):
    """Arma la línea del historial de este intento y la escribe. Devuelve True si se guardó.

    Si no se puede (sin permiso, sin sal), apaga `sesion.puede_guardar`, deja el motivo y se sigue practicando sin guardar.
    `sesion.guardando` se enciende antes de escribir y se apaga solo cuando la escritura acaba, SIN `finally`: si una
    interrupción sale de en medio, se queda encendida y `cerrar_sesion` no vuelve a guardar ese ejercicio."""
    if not sesion.puede_guardar:
        return False
    if sesion.sal is None:
        sesion.sal = leer_o_crear_sal(sesion.carpeta_de_datos)
        if sesion.sal is None:
            sesion.puede_guardar = False
            sesion.motivo_de_no_guardar = (
                "no se puede leer ni crear la sal en la carpeta de datos"
            )
            return False
    linea = armar_linea(
        intento, huella_de(intento.ejercicio.texto, sesion.sal), hora_utc()
    )
    sesion.guardando = True
    guardada, motivo = escribir_linea(sesion.ruta_del_historial, linea)
    sesion.guardando = False
    sesion.lineas.append(
        linea
    )  # cuenta para los símbolos débiles de esta sesión, se haya podido guardar o no
    if not guardada:
        sesion.puede_guardar = False
        sesion.motivo_de_no_guardar = f"no se pudo escribir en el historial ({motivo})"
    return guardada


def jugar_ejercicio(ejercicio, sesion, fd, salida):
    """Enseña un ejercicio y procesa cada tecla hasta que se termina, se salta o se interrumpe con Ctrl-D.

    Devuelve el Intento y cómo acabó: «terminado», «saltado» o «interrumpido». Mientras dura, el Intento está en
    `sesion.intento_en_curso`: es lo que se guardará si se sale a mitad. Quien lo guarda lo vacía DESPUÉS de guardar."""
    intento = nuevo_intento(ejercicio)
    sesion.intento_en_curso = intento
    terminal.pintar_ejercicio(ejercicio, intento, sesion, salida)
    while True:
        evento = terminal.leer_tecla(fd)
        if evento.tecla == terminal.NOMBRE_DE_CTRL_D:
            return intento, "interrumpido"
        palabra = procesar_evento(intento, evento)
        if palabra == "salto":
            sesion.saltados += 1
            return intento, "saltado"
        if palabra != "ignorada" or sesion.repintar:
            sesion.repintar = False
            terminal.pintar_ejercicio(ejercicio, intento, sesion, salida)
        if palabra == "terminado":
            return intento, "terminado"


def jugar_sesion(ejercicios, avisos, sesion, fd, salida):
    """Los avisos de carga, si los hay, y luego un ejercicio tras otro hasta que se pida salir. Devuelve el código de salida.

    Cada vuelta decide los símbolos débiles con el historial y lo de esta sesión, elige, deja teclear, mira cómo
    acabó, enseña el resultado, guarda y pregunta si seguir."""
    if avisos:
        terminal.pintar_avisos(avisos, salida)
        if (
            terminal.esperar_tecla(fd, [ajustes.TECLA_PARA_SEGUIR])
            == terminal.NOMBRE_DE_CTRL_D
        ):
            return SALIDA_NORMAL
    azar = random.Random()
    while True:
        _, debiles = decidir_debiles(sesion.lineas)
        ejercicio = elegir_ejercicio(ejercicios, debiles, sesion, azar)
        intento, _ = jugar_ejercicio(ejercicio, sesion, fd, salida)
        desenlace = como_acabo(intento)
        if desenlace == "terminado":
            sesion.terminados += 1
            resultado = calcular_resultado(intento)
            sesion.ppm.append(resultado["ppm"])
            sesion.precisiones.append(resultado["precision"])
            terminal.pintar_resultado(resultado, intento, sesion, salida)
            habia_permiso = sesion.puede_guardar
            guardar_tecleada(intento, sesion)
            sesion.intento_en_curso = None
            if (
                habia_permiso and not sesion.puede_guardar
            ):  # acaba de descubrirse que no se puede guardar: se dice en la misma pantalla
                terminal.pintar_resultado(resultado, intento, sesion, salida)
            tecla = terminal.esperar_tecla(
                fd, [ajustes.TECLA_PARA_SEGUIR, ajustes.TECLA_PARA_SALIR]
            )
            if tecla != ajustes.TECLA_PARA_SEGUIR:
                return SALIDA_NORMAL
        elif desenlace == "saltado con algo":
            guardar_tecleada(intento, sesion)
            sesion.intento_en_curso = None
        elif desenlace == "saltado sin teclear":
            sesion.intento_en_curso = None  # sin rastro
        else:  # Ctrl-D a mitad de ejercicio
            if hay_algo_tecleado(intento):
                guardar_tecleada(intento, sesion)
            sesion.intento_en_curso = None
            return SALIDA_NORMAL


def cerrar_sesion(sesion, ejercicios, imprimir, devuelta, salida):
    """Lo que se hace DESPUÉS de devolver la terminal, para todas las salidas: guardar lo que estuviera a medias y
    enseñar el resumen. Ya con las señales ignoradas: nada puede cortar esto a la mitad."""
    intento = sesion.intento_en_curso
    if intento is not None and not sesion.guardando and hay_algo_tecleado(intento):
        guardar_tecleada(
            intento, sesion
        )  # incompleto, y sin dato de salto: no hubo Ctrl-N
    sesion.intento_en_curso = None
    if imprimir and devuelta:
        _, debiles = decidir_debiles(sesion.lineas)
        terminal.pintar_resumen(resumir_sesion(sesion, debiles, ejercicios), salida)


def main(argumentos):
    codigo = SALIDA_NORMAL
    empezado = (
        False  # ¿ya se entró en modo crudo? Si no, un Ctrl-C solo merece una línea
    )
    imprimir = True  # ¿hay dónde enseñar el resumen? No si se cerró la ventana
    devuelta = False  # ¿se pudo devolver la terminal?
    try:
        comprobar_python(sys.version_info)
        terminal.comprobar_terminal(ajustes.COLUMNAS_MINIMAS)
        comprobar_ajustes(ajustes)
        carpeta = carpeta_de_datos(CARPETA_DE_SERIE)
        ejercicios, avisos = cargar_ejercicios(carpeta, CARPETA_DE_SERIE)
        sesion = Sesion()
        fd = sys.stdin.fileno()
        antes = terminal.guardar_atributos(fd)
        preparar_el_historial(sesion, carpeta, avisos)
    except KeyboardInterrupt:
        print(
            MENSAJE_DE_INTERRUPCION, file=sys.stderr
        )  # Ctrl-C antes de tocar la terminal: una línea y el 130 de verdad
        return POR_CTRL_C
    except PythonAntiguo as error:
        print(error, file=sys.stderr)
        return NO_ARRANCA
    except SinTerminal as error:
        print(error, file=sys.stderr)
        return NO_ARRANCA
    except AjustesIncoherentes as error:
        print(error, file=sys.stderr)
        return NO_ARRANCA
    except SinEjercicios as error:
        print(error, file=sys.stderr)
        for linea in terminal.lineas_de_los_avisos(
            error.avisos
        ):  # por qué no valía cada uno de los suyos
            print(linea, file=sys.stderr)
        return SIN_EJERCICIOS
    try:  # UN SOLO try desde las señales hasta el final: empieza justo donde acaba el anterior
        terminal.instalar_senales(fd, antes, sesion)
        terminal.entrar_en_modo_crudo(fd)
        empezado = True
        codigo = jugar_sesion(ejercicios, avisos, sesion, fd, sys.stdout)
    except KeyboardInterrupt:
        if not empezado:
            print(MENSAJE_DE_INTERRUPCION, file=sys.stderr)
            imprimir = False  # solo esa línea: todavía no había nada que resumir
        codigo = POR_CTRL_C
    except SystemExit as salida:
        codigo = salida.code
        if codigo == POR_CERRAR_LA_VENTANA:
            imprimir = False  # no hay dónde imprimir
    finally:
        terminal.ignorar_senales()
        devuelta = terminal.devolver_terminal(fd, antes)
    cerrar_sesion(sesion, ejercicios, imprimir, devuelta, sys.stdout)
    return codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
