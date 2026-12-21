# SPDX-License-Identifier: GPL-3.0-or-later
"""acupy_ficheros.py · lo que lee y escribe ficheros: la carpeta de datos y los textos de los ejercicios.

Es la frontera con el disco: abre, lee y avisa de lo que no se puede leer; no decide si un ejercicio vale (eso lo hace el
núcleo con `validar_ejercicio`). Si la carpeta del usuario no tiene ejercicios, `cargar_ejercicios` recurre a los textos de
serie que trae el programa y lo dice. También lee y escribe el historial (`leer_historial`, `escribir_linea`) y la sal de
las huellas (`leer_o_crear_sal`). Solo biblioteca estándar (os, json, secrets)."""

import json
import os
import secrets

import ajustes
from acupy_nucleo import (
    SEPARADOR_DE_EJERCICIOS,
    EjercicioRechazado,
    FicheroIlegible,
    LineaRota,
    SinEjercicios,
    separar_ejercicios,
    validar_ejercicio,
    validar_linea,
)

# fmt: off
# (el formateador no entra aquí: cada constante, en su línea y con su comentario al lado)
BYTES_EN_UN_MIB = 1048576  # para decir el tamaño máximo en una unidad que se entienda
EXTENSION_DE_LOS_TEXTOS = ".txt"
CARPETA_DE_LOS_TEXTOS = "textos"
NOMBRE_DEL_HISTORIAL = "historial.jsonl"
NOMBRE_DE_LA_SAL = "sal"
CARPETA_DE_LOS_DATOS = "data"  # dentro de la carpeta del programa e ignorada por git: Acupy no escribe fuera de su carpeta
PERMISOS_DE_LOS_FICHEROS_PERSONALES = 0o600  # el historial y la sal los lee y escribe solo quien practica
DIGITOS_HEXADECIMALES = "0123456789abcdef"
HEXADECIMALES_POR_BYTE = 2  # secrets.token_hex(n) da 2n caracteres
# fmt: on


def carpeta_de_datos(carpeta_del_programa):
    """La carpeta de datos de quien practica: `data/`, dentro de la del programa. No la crea: eso lo hace quien guarda."""
    return os.path.join(os.path.abspath(carpeta_del_programa), CARPETA_DE_LOS_DATOS)


def leer_texto_del_fichero(ruta):
    """El contenido de un fichero de textos, o FicheroIlegible diciendo cuál y por qué."""
    nombre = os.path.basename(ruta)
    try:
        with open(ruta, "rb") as fichero:
            datos = fichero.read(ajustes.TAMANO_MAXIMO_DEL_FICHERO + 1)
    except OSError as error:
        raise FicheroIlegible(
            f"{nombre}: no se puede leer ({error.strerror})."
        ) from error
    if len(datos) > ajustes.TAMANO_MAXIMO_DEL_FICHERO:
        raise FicheroIlegible(
            f"{nombre}: pasa de {ajustes.TAMANO_MAXIMO_DEL_FICHERO / BYTES_EN_UN_MIB:g} MiB."
        )
    try:
        return datos.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise FicheroIlegible(f"{nombre}: no es UTF-8.") from error


def cargar_textos(carpeta):
    """Los ejercicios de `<carpeta>/textos/*.txt` y la lista de avisos de lo que no valía.

    Orden: los ficheros por nombre, ordenados (nunca el que devuelva el sistema) y, dentro de cada uno, el del fichero.
    Los ejercicios idénticos se cargan una vez, el primero por orden de carga, y el repetido da un aviso con su fichero y su
    número («cadenas.txt · ejercicio 1: ya está en bucles.txt»). Lanza SinEjercicios, con los avisos, si no queda ninguno;
    no crea ni escribe nada."""
    textos = os.path.join(carpeta, CARPETA_DE_LOS_TEXTOS)
    try:
        nombres = sorted(os.listdir(textos))
    except OSError:
        nombres = []  # sin carpeta de textos se acaba en SinEjercicios, que dice dónde van
    ejercicios, avisos, vistos = (
        [],
        [],
        {},
    )  # vistos: el texto de cada ejercicio -> el fichero donde se vio primero
    for nombre in nombres:
        ruta = os.path.join(textos, nombre)
        if not nombre.endswith(EXTENSION_DE_LOS_TEXTOS) or not os.path.isfile(ruta):
            continue
        try:
            contenido = leer_texto_del_fichero(ruta)
        except FicheroIlegible as error:
            avisos.append(str(error))
            continue
        crudos = separar_ejercicios(contenido)
        if not crudos:
            avisos.append(f"{nombre}: no tiene ningún ejercicio.")
        tema = nombre[: -len(EXTENSION_DE_LOS_TEXTOS)]
        for numero, crudo in enumerate(crudos, 1):
            try:
                ejercicio = validar_ejercicio(crudo, tema)
            except EjercicioRechazado as error:
                avisos.append(f"{nombre} · ejercicio {numero}: {error}")
                continue
            if ejercicio.texto in vistos:
                avisos.append(
                    f"{nombre} · ejercicio {numero}: ya está en {vistos[ejercicio.texto]}"
                )
                continue
            vistos[ejercicio.texto] = nombre
            ejercicios.append(ejercicio)
    if not ejercicios:
        raise SinEjercicios(
            f"No hay ningún ejercicio válido. Pon ficheros {EXTENSION_DE_LOS_TEXTOS} en {textos} "
            f"(de 1 a {ajustes.LINEAS_MAXIMAS} líneas de Python, separados por {SEPARADOR_DE_EJERCICIOS}).",
            avisos,
        )
    return ejercicios, avisos


def cargar_ejercicios(carpeta, carpeta_de_serie):
    """Los ejercicios de quien practica y, si no hay ni uno válido, los de serie que trae el programa, diciéndolo.

    Se recurre a los de serie si la carpeta de datos no tiene `textos/` o si ninguno de sus ejercicios vale. Entonces el
    primer aviso es «practicando con los ejemplos; tus textos van en <carpeta>/textos», seguido de por qué no valían los
    suyos. Si tampoco valen los de serie lanza SinEjercicios con la carpeta del usuario, que es donde tiene que poner los
    suyos. Si la carpeta de datos fuera la de serie (se compara con las rutas reales, así que `..` y los enlaces
    cuentan), no la vuelve a leer: lanza el mismo error al primer intento. Nunca mezcla los de serie con los del usuario."""
    sin_los_del_usuario = None
    try:
        return cargar_textos(carpeta)
    except SinEjercicios as error:
        sin_los_del_usuario = error  # se sigue abajo: probar con los de serie
    if os.path.realpath(carpeta) == os.path.realpath(carpeta_de_serie):
        raise sin_los_del_usuario  # la misma carpeta: releerla daría lo mismo y leería los ficheros dos veces
    try:
        ejercicios, avisos_de_serie = cargar_textos(carpeta_de_serie)
    except SinEjercicios:
        raise sin_los_del_usuario from None
    nota = f"practicando con los ejemplos; tus textos van en {os.path.join(carpeta, CARPETA_DE_LOS_TEXTOS)}"
    return ejercicios, [nota] + sin_los_del_usuario.avisos + avisos_de_serie


# ============================================================ el historial y la sal


def ruta_del_historial(carpeta):
    return os.path.join(carpeta, NOMBRE_DEL_HISTORIAL)


def leer_historial(ruta):
    """Las líneas válidas del historial y cuántas se saltaron. Si el fichero no existe: `([], 0)`, porque no existir no es
    un error (primera vez). Si existe y no se puede leer: lanza FicheroIlegible, y `main` practica sin guardar.

    Una línea que no se entiende (JSON cortado, falta un campo, un tipo que no es, una versión que este programa no lee, o
    que no es UTF-8) se salta y se CUENTA: no se traga, no se intenta arreglar, y el fichero queda intacto."""
    try:
        with open(ruta, "rb") as fichero:
            contenido = fichero.read()
    except FileNotFoundError:
        return [], 0  # sin historial todavía: no es un error
    except OSError as error:
        raise FicheroIlegible(
            f"{NOMBRE_DEL_HISTORIAL}: {error.strerror or error}."
        ) from error
    lineas, saltadas = [], 0
    for cruda in contenido.split(b"\n"):
        if not cruda.strip():
            continue  # una línea en blanco no es una línea rota
        try:
            lineas.append(validar_linea(json.loads(cruda.decode("utf-8"))))
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, LineaRota):
            saltadas += 1  # RecursionError: un JSON anidado hasta el absurdo tampoco es una línea
    return lineas, saltadas


def se_puede_guardar(carpeta):
    """¿Se puede escribir en la carpeta de datos, o en la más cercana que exista de las que la contienen?."""
    ruta = os.path.abspath(carpeta)
    while not os.path.exists(ruta):
        padre = os.path.dirname(ruta)
        if padre == ruta:
            return False
        ruta = padre
    return os.path.isdir(ruta) and os.access(ruta, os.W_OK | os.X_OK)


def leer_o_crear_sal(carpeta):
    """La sal de las huellas, o None si no se puede leer ni crear (entonces no se guarda).

    Se crea la primera vez que se guarda, con permisos 0600, y vive en un fichero aparte del historial: si se comparte el
    historial, la sal no va con él."""
    ruta = os.path.join(carpeta, NOMBRE_DE_LA_SAL)
    try:
        with open(ruta, encoding="utf-8") as fichero:
            sal = fichero.read().strip()
    except FileNotFoundError:
        return crear_la_sal(carpeta, ruta)
    except (OSError, UnicodeDecodeError):
        return None  # ilegible: sin sal no se guarda
    if len(sal) == ajustes.LARGO_DE_LA_SAL and all(
        caracter in DIGITOS_HEXADECIMALES for caracter in sal
    ):
        return sal
    return None  # una sal que no es una sal: no se pisa, no se usa


def crear_la_sal(carpeta, ruta):
    try:
        os.makedirs(carpeta, exist_ok=True)
        sal = secrets.token_hex(ajustes.LARGO_DE_LA_SAL // HEXADECIMALES_POR_BYTE)
        descriptor = os.open(
            ruta,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            PERMISOS_DE_LOS_FICHEROS_PERSONALES,
        )
        try:
            os.write(descriptor, (sal + "\n").encode("ascii"))
        finally:
            os.close(descriptor)
    except OSError:
        return None  # sin carpeta, sin permiso o ya creada por otro a la vez
    return sal


def escribir_linea(ruta, linea):
    """Añade una línea al historial y la fuerza a disco: `(True, "")` o `(False, motivo)`. No lanza.

    UNA sola llamada de escritura, con la línea y su salto ya armados: una interrupción cae antes o después, nunca en medio.
    Si el fichero no acababa en salto de línea (una escritura cortada por un disco lleno o un corte de luz), escribe un
    salto delante para no pegar la línea nueva a la cortada."""
    datos = (
        json.dumps(linea, separators=(",", ":")).encode("ascii") + b"\n"
    )  # ensure_ascii: solo ASCII, la línea no depende de la codificación
    try:
        os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
        descriptor = os.open(
            ruta,
            os.O_RDWR | os.O_APPEND | os.O_CREAT,
            PERMISOS_DE_LOS_FICHEROS_PERSONALES,
        )
    except OSError as error:
        return False, error.strerror or str(error)
    try:
        tamano = os.fstat(descriptor).st_size
        if tamano > 0 and os.pread(descriptor, 1, tamano - 1) != b"\n":
            datos = b"\n" + datos
        escritos = os.write(descriptor, datos)
        if escritos != len(datos):
            return False, "se escribió solo una parte de la línea"
        os.fsync(descriptor)
    except OSError as error:
        return False, error.strerror or str(error)
    finally:
        os.close(descriptor)
    return True, ""
