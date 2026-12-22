# SPDX-License-Identifier: GPL-3.0-or-later
"""acupy_nucleo.py · el núcleo de Acupy: las reglas, sin pantalla, sin teclado, sin ficheros y sin reloj.

Contiene los errores propios y el Evento, la comprobación de los ajustes, la elección del ejercicio, el
procesado de cada tecla y los símbolos débiles. Este fichero importa `ajustes` y nada de lo que habla con el mundo:
no puede importar la terminal ni los ficheros, y no mira el reloj (los instantes llegan dentro de cada Evento).
"""

import hashlib

import ajustes

# fmt: off
# (el formateador no entra aquí: cada constante, en su línea y con su comentario al lado)
SEGUNDOS_POR_MINUTO = 60  # la velocidad es en palabras por minuto y el tiempo activo se guarda en segundos
DECIMALES_DE_LA_VELOCIDAD = 1  # la velocidad y el tiempo activo se guardan con un decimal
DECIMALES_DE_LA_PRECISION = 3  # la precisión, con tres
MILISEGUNDOS_POR_SEGUNDO = 1000  # los ajustes de tiempo están en segundos y los instantes en milisegundos
CIEN_POR_CIEN = 100  # los porcentajes de los ajustes van de 0 a 100
PYTHON_MINIMO = (3, 12)  # la versión con la que se prueba Acupy; con una anterior no se arranca
SIMBOLOS = set("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")  # los 32 caracteres ASCII de puntuación
# fmt: on


# ============================================================ los errores propios


class ErrorDeAcupy(Exception):
    """La base de todos los errores propios: quien captura esta captura todos."""


class PythonAntiguo(ErrorDeAcupy):
    """El Python que ejecuta el programa es anterior al mínimo. Lo lanza comprobar_python; lo captura main (código 2)."""


class SinTerminal(ErrorDeAcupy):
    """No hay una terminal de verdad, o es demasiado estrecha. Lo lanza comprobar_terminal; lo captura main (código 2)."""


class AjustesIncoherentes(ErrorDeAcupy):
    """Dos ajustes se contradicen o uno es disparatado. Lo lanza comprobar_ajustes; lo captura main (código 2)."""


class SinEjercicios(ErrorDeAcupy):
    """No queda ningún ejercicio válido. Lo lanzan cargar_textos y cargar_ejercicios; lo captura main (código 1).
    Lleva en `avisos` lo que no valía y por qué (la lista, vacía si no hubo nada que avisar)."""

    def __init__(self, mensaje, avisos=()):
        super().__init__(mensaje)
        self.avisos = list(avisos)


class EjercicioRechazado(ErrorDeAcupy):
    """Un ejercicio no cumple las reglas de un ejercicio. Lo lanza validar_ejercicio; lo captura cargar_textos (aviso)."""


class FicheroIlegible(ErrorDeAcupy):
    """Un fichero no se puede leer. Lo lanzan leer_texto_del_fichero y leer_historial; los captura cargar_textos y main (aviso)."""


class LineaRota(ErrorDeAcupy):
    """Una línea del historial no se entiende. Lo lanza validar_linea; lo captura leer_historial (se salta y se cuenta)."""


# ============================================================ la frontera de la terminal al núcleo


class Evento:
    """Una pulsación ya ocurrida. `tecla` es el carácter (con «\\n» para Intro) o el nombre de lo que no es un
    carácter («ctrl-n», «ctrl-c», «ctrl-d», «retroceso», «flecha», «tab», «esc», «otra»). `instante` son los
    milisegundos, enteros, del reloj monótono en que llegó el primer byte."""

    def __init__(self, tecla, instante):
        self.tecla = tecla
        self.instante = instante

    def __repr__(self):
        return f"Evento({self.tecla!r}, {self.instante})"


# ============================================================ los ajustes, comprobados al arrancar

AJUSTES_MAYORES_QUE_CERO = (
    "VENTANA_DE_APARICIONES",
    "MINIMO_DE_APARICIONES",
    "MINIMO_DE_SIMBOLOS_PARA_LA_MEDIANA",
    "RECORTE_DE_PAUSA",
    "ESPERA_PARA_DAR_POR_PERDIDO",
    "ESPERA_DE_LA_SECUENCIA",
)
AJUSTES_QUE_SON_PORCENTAJES = ("FALLO_PARA_SER_DEBIL", "FALLO_PARA_DEJAR_DE_SERLO")
PARES_QUE_DEBEN_ESTAR_ORDENADOS = (
    ("FALLO_PARA_DEJAR_DE_SERLO", "FALLO_PARA_SER_DEBIL"),
    ("LENTITUD_PARA_DEJAR_DE_SERLO", "LENTITUD_PARA_SER_DEBIL"),
    ("RECORTE_DE_PAUSA", "TOPE_DE_INTERVALO"),
    ("ESPERA_PARA_DAR_POR_PERDIDO", "TOPE_DE_INTERVALO"),
)
AJUSTES_DE_TECLAS = ("TECLA_PARA_SALTAR", "TECLA_PARA_SEGUIR", "TECLA_PARA_SALIR")
AJUSTES_ENTEROS = (
    "VENTANA_DE_APARICIONES",
    "MINIMO_DE_APARICIONES",
    "MINIMO_DE_SIMBOLOS_PARA_LA_MEDIANA",
    "EJERCICIOS_DE_INSISTENCIA",
    "EJERCICIOS_DE_REPASO",
    "NO_REPETIR_LOS_ULTIMOS",
    "CARACTERES_POR_PALABRA",
    "LINEAS_MAXIMAS",
    "ANCHO_MAXIMO",
    "CARACTERES_MINIMOS",
    "CARACTERES_MAXIMOS",
    "SIMBOLOS_MINIMOS",
    "SANGRIA",
    "MAXIMO_DE_AVISOS",
    "TAMANO_MAXIMO_DEL_FICHERO",
    "COLUMNAS_MINIMAS",
    "VERSION_DEL_FORMATO",
    "LARGO_DE_LA_HUELLA",
    "LARGO_DE_LA_SAL",
)
AJUSTES_NUMERICOS = (
    "FALLO_PARA_SER_DEBIL",
    "FALLO_PARA_DEJAR_DE_SERLO",
    "LENTITUD_PARA_SER_DEBIL",
    "LENTITUD_PARA_DEJAR_DE_SERLO",
    "RECORTE_DE_PAUSA",
    "ESPERA_PARA_DAR_POR_PERDIDO",
    "INTERVALO_IMPOSIBLE",
    "TOPE_DE_INTERVALO",
    "ESPERA_DE_LA_SECUENCIA",
)
AJUSTES_DE_CONJUNTO = ("TECLAS_MUERTAS",)


def es_un_entero(valor):
    """Un entero de verdad: True y False son enteros para Python, pero no para quien edita ajustes.py."""
    return isinstance(valor, int) and not isinstance(valor, bool)


def es_un_numero(valor):
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def es_un_texto_de_tecla(valor):
    return isinstance(valor, str) and valor != ""


def es_un_conjunto_de_simbolos_de_un_caracter(valor):
    return isinstance(valor, (set, frozenset)) and all(
        isinstance(elemento, str) and len(elemento) == 1 for elemento in valor
    )


def comprobar_los_tipos_de_los_ajustes(modulo):
    """Que cada ajuste exista y sea de lo que tiene que ser. Se comprueba antes que los valores: comparar «5» <= 0 daría TypeError."""
    exigencias = (
        [(nombre, es_un_entero, "un número entero") for nombre in AJUSTES_ENTEROS]
        + [(nombre, es_un_numero, "un número") for nombre in AJUSTES_NUMERICOS]
        + [(nombre, es_un_texto_de_tecla, "un texto") for nombre in AJUSTES_DE_TECLAS]
        + [
            (
                nombre,
                es_un_conjunto_de_simbolos_de_un_caracter,
                "un conjunto de símbolos de un carácter",
            )
            for nombre in AJUSTES_DE_CONJUNTO
        ]
    )
    for nombre, es_valido, descripcion in exigencias:
        if not hasattr(modulo, nombre):
            raise AjustesIncoherentes(f"ajustes.py: falta {nombre}.")
        valor = getattr(modulo, nombre)
        if not es_valido(valor):
            raise AjustesIncoherentes(
                f"ajustes.py: {nombre} ({valor!r}) tiene que ser {descripcion}."
            )


def comprobar_python(version):
    """No hace nada si `version` (como `sys.version_info`) llega a la mínima; si no, lanza PythonAntiguo."""
    if version[:2] < PYTHON_MINIMO:
        minima = ".".join(str(numero) for numero in PYTHON_MINIMO)
        esta = ".".join(str(numero) for numero in version[:3])
        raise PythonAntiguo(
            f"Acupy necesita Python {minima} o posterior; este es el {esta}."
        )


def comprobar_ajustes(modulo):
    """No hace nada si los ajustes son coherentes; si no, lanza AjustesIncoherentes diciendo cuál.

    `modulo` es el módulo `ajustes` o cualquier objeto con esos nombres: así se prueba sin tocar el de verdad.
    Vive aquí y no en ajustes.py porque ese fichero solo tiene constantes y comprobar es lógica."""
    comprobar_los_tipos_de_los_ajustes(modulo)
    for nombre in AJUSTES_MAYORES_QUE_CERO:
        valor = getattr(modulo, nombre)
        if valor <= 0:
            raise AjustesIncoherentes(
                f"ajustes.py: {nombre} ({valor}) tiene que ser mayor que 0."
            )
    for nombre in AJUSTES_QUE_SON_PORCENTAJES:
        valor = getattr(modulo, nombre)
        if not 0 <= valor <= CIEN_POR_CIEN:
            raise AjustesIncoherentes(
                f"ajustes.py: {nombre} ({valor}) tiene que estar entre 0 y {CIEN_POR_CIEN}."
            )
    for menor, mayor in PARES_QUE_DEBEN_ESTAR_ORDENADOS:
        if getattr(modulo, menor) >= getattr(modulo, mayor):
            raise AjustesIncoherentes(
                f"ajustes.py: {menor} ({getattr(modulo, menor)}) tiene que ser menor que {mayor} ({getattr(modulo, mayor)})."
            )
    teclas = [getattr(modulo, nombre) for nombre in AJUSTES_DE_TECLAS]
    if len(set(teclas)) < len(teclas):
        raise AjustesIncoherentes(
            "ajustes.py: las teclas de saltar, seguir y salir (TECLA_PARA_SALTAR, TECLA_PARA_SEGUIR, "
            "TECLA_PARA_SALIR) tienen que ser tres distintas."
        )


# ============================================================ los datos de un ejercicio y de una sesión


class Ejercicio:
    """Un texto de práctica. Lo que hay que pulsar (`objetivo`) es el texto sin la sangría, con un Intro entre líneas."""

    def __init__(self, texto, tema):
        self.texto = texto
        self.tema = tema
        self.lineas = texto.split("\n")
        self.sangrias = [len(linea) - len(linea.lstrip(" ")) for linea in self.lineas]
        self.objetivo = "\n".join(linea.lstrip(" ") for linea in self.lineas)
        self.apariciones = {}
        for caracter in self.objetivo:
            if caracter in SIMBOLOS:
                self.apariciones[caracter] = self.apariciones.get(caracter, 0) + 1
        self.simbolos = set(self.apariciones)


class Sesion:
    """Lo que dura mientras el programa está abierto."""

    def __init__(self):
        self.terminados = 0
        self.saltados = 0
        self.ppm = []
        self.precisiones = []
        self.recientes = []  # los textos de los últimos ejercicios elegidos
        self.turno = 0  # cuántos ejercicios se han elegido
        self.pista_dada = False
        self.lineas = []  # las líneas del historial leído y las de esta sesión: de ahí salen los símbolos débiles
        self.carpeta_de_datos = None  # dónde se guarda (lo pone main)
        self.ruta_del_historial = None
        self.sal = None  # se lee o se crea al guardar por primera vez
        self.puede_guardar = True
        self.motivo_de_no_guardar = ""
        self.intento_en_curso = None
        self.guardando = False
        self.repintar = False


# ============================================================ elegir el ejercicio siguiente


def densidad_de(ejercicio, debiles):
    """Las apariciones de símbolos débiles entre todas las del ejercicio."""
    total = sum(ejercicio.apariciones.values())
    if total == 0:
        return 0
    return (
        sum(
            veces
            for simbolo, veces in ejercicio.apariciones.items()
            if simbolo in debiles
        )
        / total
    )


def elegir_ejercicio(ejercicios, debiles, sesion, azar):
    """Elige el ejercicio siguiente. `azar` es cualquier objeto con un método `choice` (en producción, random.Random()).

    De cada tres, dos de insistencia (el de mayor densidad de débiles; empate, el primero en el orden de carga) y uno
    de repaso (uno al azar). No repite los últimos ejercicios hasta donde lo permita el número que haya: se excluyen
    `min(NO_REPETIR_LOS_ULTIMOS, k - 1)` con `k` el número de textos DISTINTOS, y no los 5 sin más, porque con 5 o menos
    no quedaría ningún candidato. Si el banco trae dos ejercicios con el mismo texto, cuentan como uno."""
    distintos = len(
        {ejercicio.texto for ejercicio in ejercicios}
    )  # los recientes se apartan por su texto: dos iguales son uno
    cuantos = min(ajustes.NO_REPETIR_LOS_ULTIMOS, distintos - 1)
    desde = max(
        0, len(sesion.recientes) - cuantos
    )  # sin el max, un índice negativo contaría desde el final
    excluidos = sesion.recientes[desde:] if cuantos > 0 else []
    candidatos = [
        ejercicio for ejercicio in ejercicios if ejercicio.texto not in excluidos
    ]
    tanda = ajustes.EJERCICIOS_DE_INSISTENCIA + ajustes.EJERCICIOS_DE_REPASO
    elegido = None
    if debiles and sesion.turno % tanda < ajustes.EJERCICIOS_DE_INSISTENCIA:
        mejor_densidad = 0
        for ejercicio in candidatos:
            densidad = densidad_de(ejercicio, debiles)
            if densidad > mejor_densidad:
                elegido, mejor_densidad = ejercicio, densidad
    if elegido is None:
        elegido = azar.choice(
            candidatos
        )  # repaso, o insistencia sin ningún candidato con débiles
    sesion.turno += 1
    sesion.recientes.append(elegido.texto)
    if len(sesion.recientes) > ajustes.NO_REPETIR_LOS_ULTIMOS:
        sesion.recientes = sesion.recientes[
            len(sesion.recientes) - ajustes.NO_REPETIR_LOS_ULTIMOS :
        ]
    return elegido


# ============================================================ la tecleada de un ejercicio y cada tecla


class Intento:
    """La tecleada de un ejercicio, mientras ocurre y cuando acaba (el esquema la llama «la tecleada»)."""

    def __init__(self, ejercicio):
        self.ejercicio = ejercicio
        self.posicion = 0
        self.marcadas = set()  # las posiciones que ya tienen su fallo
        self.aciertos = {}  # símbolo -> veces
        self.fallos = {}  # símbolo -> veces
        self.intervalos = {}  # símbolo -> lista de milisegundos, con el tope
        self.acertados = 0
        self.instante_primera = None
        self.instante_anterior = (
            None  # la última pulsación CONTADA (acertada o fallada), nunca una ignorada
        )
        self.instante_ultimo_acierto = None
        self.activo_ms = 0
        self.salto = None
        self.saltado = False
        self.terminado = False


def nuevo_intento(ejercicio):
    return Intento(ejercicio)


def clase_de(caracter):
    """«simbolo», «letra», «digito», «espacio», «intro» u «otro»."""
    if caracter in SIMBOLOS:
        return "simbolo"
    if caracter == "\n":
        return "intro"
    if caracter == " ":
        return "espacio"
    if "0" <= caracter <= "9":
        return "digito"
    if "a" <= caracter <= "z" or "A" <= caracter <= "Z":
        return "letra"
    return "otro"


def clasificar_evento(evento):
    """«saltar», «caracter» (cualquier carácter imprimible o el Intro) u «otra» (Retroceso, flechas, Tab, Esc…)."""
    if evento.tecla == ajustes.TECLA_PARA_SALTAR:
        return "saltar"
    if len(evento.tecla) == 1:
        return "caracter"
    return "otra"


def hay_algo_tecleado(intento):
    return intento.instante_primera is not None


def juzgar_caracter(intento, evento):
    if evento.tecla == intento.ejercicio.objetivo[intento.posicion]:
        return "acierto"
    return "fallo"


def anotar_intervalo(intento, simbolo, instante):
    """Anota, sin recortar y con el tope, los milisegundos desde la pulsación anterior.

    No ordena (eso lo hace armar_linea) y NO actualiza `instante_anterior`: eso lo hace procesar_evento, al final."""
    if intento.instante_anterior is None:
        return
    milisegundos = max(0, instante - intento.instante_anterior)
    tope = ajustes.TOPE_DE_INTERVALO * MILISEGUNDOS_POR_SEGUNDO
    milisegundos = min(milisegundos, tope)
    intento.intervalos.setdefault(simbolo, []).append(milisegundos)


def contar_acierto(intento, evento):
    esperado = intento.ejercicio.objetivo[intento.posicion]
    if esperado in SIMBOLOS:
        intento.aciertos[esperado] = intento.aciertos.get(esperado, 0) + 1
        anotar_intervalo(intento, esperado, evento.instante)
    intento.acertados += 1
    intento.posicion += 1  # la sangría no se teclea: no está en el objetivo
    intento.instante_ultimo_acierto = evento.instante
    if intento.posicion == len(intento.ejercicio.objetivo):
        intento.terminado = True


def contar_fallo(intento, evento):
    """Un fallo por posición: devuelve True si es nuevo, False si la posición ya estaba marcada."""
    if intento.posicion in intento.marcadas:
        return False
    intento.marcadas.add(intento.posicion)
    esperado = intento.ejercicio.objetivo[intento.posicion]
    if esperado in SIMBOLOS:
        intento.fallos[esperado] = intento.fallos.get(esperado, 0) + 1
    return True


def anotar_salto(intento, instante):
    """El dato `salto` de una línea: lo que ocurrió. No decide si es fallo: eso se decide al leer."""
    caracter = intento.ejercicio.objetivo[intento.posicion]
    dato = {"clase": clase_de(caracter)}
    if dato["clase"] == "simbolo":
        dato["simbolo"] = caracter
    if intento.instante_ultimo_acierto is not None:
        espera = (instante - intento.instante_ultimo_acierto) / MILISEGUNDOS_POR_SEGUNDO
        dato["espera"] = min(espera, float(ajustes.TOPE_DE_INTERVALO))
    dato["fallo_previo"] = intento.posicion in intento.marcadas
    return dato


def procesar_evento(intento, evento):
    """Lo que hace cada tecla. Devuelve «ignorada», «acierto», «fallo», «fallo_repetido», «terminado» o «salto»."""
    if intento.terminado:
        return "ignorada"
    clase = clasificar_evento(evento)
    if clase == "otra":
        return "ignorada"
    if clase == "saltar":
        intento.saltado = True
        if hay_algo_tecleado(intento):
            intento.salto = anotar_salto(intento, evento.instante)
        return "salto"
    if intento.instante_primera is None:
        intento.instante_primera = evento.instante
    if (
        intento.instante_anterior is not None
    ):  # el tiempo activo se recorta a RECORTE_DE_PAUSA; el intervalo anotado, no
        intento.activo_ms += min(
            max(0, evento.instante - intento.instante_anterior),
            ajustes.RECORTE_DE_PAUSA * MILISEGUNDOS_POR_SEGUNDO,
        )
    if juzgar_caracter(intento, evento) == "acierto":
        contar_acierto(
            intento, evento
        )  # anotar_intervalo lee instante_anterior ANTES de que lo cambiemos aquí abajo
        palabra = "terminado" if intento.terminado else "acierto"
    elif contar_fallo(intento, evento):
        palabra = "fallo"
    else:
        palabra = "fallo_repetido"
    intento.instante_anterior = evento.instante
    return palabra


# ============================================================ lo que sale de leer una línea con los ajustes vigentes


def fallo_del_salto(salto):
    """El símbolo al que se le cuenta el fallo de un salto, o None. Con el ajuste vigente.

    Hacen falta las tres condiciones: es un símbolo, la espera es MÁS que ESPERA_PARA_DAR_POR_PERDIDO y la posición
    no tenía ya un fallo. Si no se había acertado ninguna tecla, no hay espera y no hay fallo."""
    if salto["clase"] != "simbolo":
        return None
    if "espera" not in salto:
        return None
    if salto["espera"] <= ajustes.ESPERA_PARA_DAR_POR_PERDIDO:
        return None
    if salto["fallo_previo"]:
        return None
    return salto["simbolo"]


def observaciones_de(linea):
    """Por símbolo, `aciertos`, `fallos` y `tiempos`, con los ajustes de ahora. No toca la línea.

    De los intervalos se descartan los de INTERVALO_IMPOSIBLE ms o menos y los demás se recortan a RECORTE_DE_PAUSA
    (aquí, y solo aquí, se pasa de segundos a milisegundos). El fallo de un salto suma un fallo, y con él una
    aparición. El símbolo del salto casi nunca está en `simbolos` (el cursor estaba delante de él): se crea."""
    recorte = ajustes.RECORTE_DE_PAUSA * MILISEGUNDOS_POR_SEGUNDO
    observaciones = {}
    for simbolo, datos in linea["simbolos"].items():
        tiempos = [
            min(milisegundos, recorte)
            for milisegundos in datos["intervalos"]
            if milisegundos > ajustes.INTERVALO_IMPOSIBLE
        ]
        observaciones[simbolo] = {
            "aciertos": datos["aciertos"],
            "fallos": datos["fallos"],
            "tiempos": tiempos,
        }
    if "salto" in linea:
        simbolo = fallo_del_salto(linea["salto"])
        if simbolo is not None:
            if simbolo not in observaciones:
                observaciones[simbolo] = {"aciertos": 0, "fallos": 0, "tiempos": []}
            observaciones[simbolo]["fallos"] += 1
    return observaciones


# ============================================================ el resultado, la línea del historial y el resumen


def como_acabo(intento):
    """«terminado», «saltado con algo», «saltado sin teclear», «interrumpido con algo» o «interrumpido sin teclear».

    «Interrumpido» es lo que no se terminó ni se saltó: Ctrl-D, Ctrl-C, `kill` o cerrar la ventana a mitad de ejercicio."""
    if intento.terminado:
        return "terminado"
    como = "saltado" if intento.saltado else "interrumpido"
    return f"{como} con algo" if hay_algo_tecleado(intento) else f"{como} sin teclear"


def calcular_resultado(intento):
    """Lo que se enseña al acabar un ejercicio terminado: `ppm`, `precision` (de 0 a 1) y `activo` (segundos).

    ppm = (caracteres acertados ÷ CARACTERES_POR_PALABRA) ÷ minutos activos; con tiempo activo 0 vale 0. Precisión =
    posiciones acertadas a la primera ÷ posiciones del ejercicio (una por posición)."""
    activo = intento.activo_ms / MILISEGUNDOS_POR_SEGUNDO
    palabras = intento.acertados / ajustes.CARACTERES_POR_PALABRA
    ppm = palabras / (activo / SEGUNDOS_POR_MINUTO) if activo > 0 else 0.0
    posiciones = len(intento.ejercicio.objetivo)
    precision = (posiciones - len(intento.marcadas)) / posiciones
    return {"ppm": ppm, "precision": precision, "activo": activo}


def huella_de(texto, sal):
    """Los primeros LARGO_DE_LA_HUELLA caracteres hexadecimales de sha256(sal + «\\n» + texto)."""
    resumen = hashlib.sha256((sal + "\n" + texto).encode("utf-8")).hexdigest()
    return resumen[: ajustes.LARGO_DE_LA_HUELLA]


def armar_linea(intento, huella, fecha):
    """La línea del historial de un ejercicio terminado o interrumpido con algo tecleado.

    Los intervalos de cada símbolo salen ORDENADOS de menor a mayor y con el tope de TOPE_DE_INTERVALO: es el único sitio
    donde eso ocurre, y por eso dos tecleadas con los mismos intervalos en distinto orden dejan la misma línea.
    Nunca lleva el texto tecleado ni el orden de las teclas. `fecha` llega ya escrita (este módulo no mira el reloj)."""
    tope = ajustes.TOPE_DE_INTERVALO * MILISEGUNDOS_POR_SEGUNDO
    linea = {
        "version": ajustes.VERSION_DEL_FORMATO,
        "fecha": fecha,
        "huella": huella,
        "caracteres": len(intento.ejercicio.objetivo),
    }
    if intento.terminado:
        resultado = calcular_resultado(intento)
        linea["ppm"] = round(resultado["ppm"], DECIMALES_DE_LA_VELOCIDAD)
        linea["precision"] = round(resultado["precision"], DECIMALES_DE_LA_PRECISION)
        linea["activo"] = round(resultado["activo"], DECIMALES_DE_LA_VELOCIDAD)
    else:
        linea["incompleto"] = True
    linea["simbolos"] = {}
    for simbolo in sorted(
        set(intento.aciertos) | set(intento.fallos) | set(intento.intervalos)
    ):
        intervalos = sorted(
            min(milisegundos, tope)
            for milisegundos in intento.intervalos.get(simbolo, [])
        )
        linea["simbolos"][simbolo] = {
            "aciertos": intento.aciertos.get(simbolo, 0),
            "fallos": intento.fallos.get(simbolo, 0),
            "intervalos": intervalos,
        }
    if intento.salto is not None:
        linea["salto"] = dict(intento.salto)
    return linea


def resumir_sesion(sesion, debiles, ejercicios):
    """El diccionario `resumen`: terminados, saltados, las medias (o None si no hubo ninguno terminado), los
    símbolos débiles de ese momento y los débiles que ningún ejercicio tiene."""
    media_de_ppm = sum(sesion.ppm) / len(sesion.ppm) if sesion.ppm else None
    media_de_precision = (
        sum(sesion.precisiones) / len(sesion.precisiones)
        if sesion.precisiones
        else None
    )
    en_algun_ejercicio = set()
    for ejercicio in ejercicios:
        en_algun_ejercicio |= ejercicio.simbolos
    return {
        "terminados": sesion.terminados,
        "saltados": sesion.saltados,
        "ppm": media_de_ppm,
        "precision": media_de_precision,
        "debiles": sorted(debiles),
        "sin_textos": sorted(
            simbolo for simbolo in debiles if simbolo not in en_algun_ejercicio
        ),
    }


# ============================================================ los textos: separar y validar los ejercicios

SEPARADOR_DE_EJERCICIOS = "---"
PRIMER_CARACTER_IMPRIMIBLE = " "  # ASCII imprimible: del espacio a la tilde
ULTIMO_CARACTER_IMPRIMIBLE = "~"


def separar_ejercicios(contenido):
    """Parte el contenido de un fichero de textos por las líneas que solo son `---`. Los ejercicios vacíos no cuentan.

    Quita el BOM y unifica el fin de línea. Un `---` dentro de una línea (`x = '---'`) no separa."""
    contenido = contenido.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    grupos = [[]]
    for linea in contenido.split("\n"):
        if linea.strip() == SEPARADOR_DE_EJERCICIOS:
            grupos.append([])
        else:
            grupos[-1].append(linea)
    textos = ["\n".join(grupo).strip("\n") for grupo in grupos]
    return [texto for texto in textos if texto.strip() != ""]


def validar_ejercicio(crudo, tema):
    """Un Ejercicio si el texto vale; si no, lanza EjercicioRechazado con el motivo.

    Se normaliza antes de mirar nada: los tabuladores pasan a SANGRIA espacios, se quitan los espacios del final de cada
    línea y las líneas en blanco. Vale con de 1 a LINEAS_MAXIMAS líneas de hasta ANCHO_MAXIMO caracteres, solo ASCII
    imprimible, sangrías en múltiplos de SANGRIA, de CARACTERES_MINIMOS a CARACTERES_MAXIMOS tecleables (la sangría no se
    teclea) y al menos SIMBOLOS_MINIMOS símbolos (se cuentan los caracteres de puntuación, no los distintos)."""
    lineas = [
        linea.replace("\t", " " * ajustes.SANGRIA).rstrip(" ")
        for linea in crudo.replace("\r\n", "\n").split("\n")
    ]
    lineas = [linea for linea in lineas if linea.strip(" ") != ""]
    if not lineas:
        raise EjercicioRechazado("el ejercicio está vacío")
    if len(lineas) > ajustes.LINEAS_MAXIMAS:
        raise EjercicioRechazado(
            f"tiene {len(lineas)} líneas (el máximo es {ajustes.LINEAS_MAXIMAS})"
        )
    for linea in lineas:
        if len(linea) > ajustes.ANCHO_MAXIMO:
            raise EjercicioRechazado(
                f"una línea mide {len(linea)} caracteres (el máximo es {ajustes.ANCHO_MAXIMO})"
            )
    for linea in lineas:
        for caracter in linea:
            if (
                caracter < PRIMER_CARACTER_IMPRIMIBLE
                or caracter > ULTIMO_CARACTER_IMPRIMIBLE
            ):
                raise EjercicioRechazado(
                    f"tiene un carácter que no es ASCII imprimible: {caracter!r}"
                )
    for linea in lineas:
        sangria = len(linea) - len(linea.lstrip(" "))
        if sangria % ajustes.SANGRIA != 0:
            raise EjercicioRechazado(
                f"la sangría de una línea ({sangria} espacios) no es múltiplo de {ajustes.SANGRIA}"
            )
    ejercicio = Ejercicio("\n".join(lineas), tema)
    tecleables = len(ejercicio.objetivo)
    if tecleables < ajustes.CARACTERES_MINIMOS:
        raise EjercicioRechazado(
            f"tiene {tecleables} caracteres tecleables (el mínimo es {ajustes.CARACTERES_MINIMOS})"
        )
    if tecleables > ajustes.CARACTERES_MAXIMOS:
        raise EjercicioRechazado(
            f"tiene {tecleables} caracteres tecleables (el máximo es {ajustes.CARACTERES_MAXIMOS})"
        )
    simbolos = sum(ejercicio.apariciones.values())
    if simbolos < ajustes.SIMBOLOS_MINIMOS:
        palabra = "símbolo" if simbolos == 1 else "símbolos"
        raise EjercicioRechazado(
            f"tiene solo {simbolos} {palabra} (el mínimo es {ajustes.SIMBOLOS_MINIMOS})"
        )
    return ejercicio


# ============================================================ una línea del historial: ¿se entiende?

CLASES_DEL_SALTO = ("simbolo", "letra", "digito", "espacio", "intro")
CAMPOS_DE_UN_SIMBOLO = ("aciertos", "fallos", "intervalos")


def es_un_simbolo(valor):
    return isinstance(valor, str) and len(valor) == 1 and valor in SIMBOLOS


def validar_linea(dato):
    """Devuelve la misma línea si se entiende; si no, lanza LineaRota diciendo qué falla.

     Lo que se entiende: una línea de la versión que lee este programa, con sus campos del tipo que toca. Los campos que
     no conoce se ignoran (una versión futura puede añadir). Las letras, los dígitos y los espacios no se guardan nunca
    : una clave de `simbolos` que no es un símbolo no es de este programa. Quien la captura es leer_historial."""
    if not isinstance(dato, dict):
        raise LineaRota(
            "no es una línea del historial: tiene que ser un objeto de JSON."
        )
    for campo in ("version", "fecha", "huella", "caracteres", "simbolos"):
        if campo not in dato:
            raise LineaRota(f"falta el campo `{campo}`.")
    if (
        not es_un_entero(dato["version"])
        or dato["version"] != ajustes.VERSION_DEL_FORMATO
    ):
        raise LineaRota(
            f"la versión {dato['version']!r} no es la que lee este programa ({ajustes.VERSION_DEL_FORMATO})."
        )
    for campo in ("fecha", "huella"):
        if not isinstance(dato[campo], str):
            raise LineaRota(f"el campo `{campo}` tiene que ser un texto.")
    if not es_un_entero(dato["caracteres"]) or dato["caracteres"] < 0:
        raise LineaRota("el campo `caracteres` tiene que ser un entero no negativo.")
    if "incompleto" in dato and not isinstance(dato["incompleto"], bool):
        raise LineaRota("el campo `incompleto` tiene que ser verdadero o falso.")
    if not dato.get("incompleto", False):
        for campo in ("ppm", "precision", "activo"):
            if campo not in dato:
                raise LineaRota(f"falta el campo `{campo}`.")
            if not es_un_numero(dato[campo]) or dato[campo] < 0:
                raise LineaRota(
                    f"el campo `{campo}` tiene que ser un número no negativo."
                )
        if dato["precision"] > 1:
            raise LineaRota("el campo `precision` tiene que estar entre 0 y 1.")
    if not isinstance(dato["simbolos"], dict):
        raise LineaRota("el campo `simbolos` tiene que ser un diccionario.")
    for clave, datos in dato["simbolos"].items():
        if not es_un_simbolo(clave):
            raise LineaRota(f"`simbolos` trae {clave!r}, que no es un símbolo.")
        if not isinstance(datos, dict):
            raise LineaRota(
                f"los datos del símbolo {clave!r} tienen que ser un diccionario."
            )
        for campo in CAMPOS_DE_UN_SIMBOLO:
            if campo not in datos:
                raise LineaRota(f"falta `{campo}` en el símbolo {clave!r}.")
        for campo in ("aciertos", "fallos"):
            if not es_un_entero(datos[campo]) or datos[campo] < 0:
                raise LineaRota(
                    f"`{campo}` del símbolo {clave!r} tiene que ser un entero no negativo."
                )
        intervalos = datos["intervalos"]
        if not isinstance(intervalos, list) or not all(
            es_un_entero(ms) and ms >= 0 for ms in intervalos
        ):
            raise LineaRota(
                f"`intervalos` del símbolo {clave!r} tiene que ser una lista de milisegundos enteros no negativos."
            )
    if "salto" in dato:
        validar_el_salto(dato["salto"])
    return dato


def validar_el_salto(salto):
    if not isinstance(salto, dict):
        raise LineaRota("el campo `salto` tiene que ser un diccionario.")
    if salto.get("clase") not in CLASES_DEL_SALTO:
        raise LineaRota(
            f"`salto` trae una `clase` que no vale: {salto.get('clase')!r}."
        )
    if not isinstance(salto.get("fallo_previo"), bool):
        raise LineaRota("`salto` necesita `fallo_previo`, verdadero o falso.")
    if salto["clase"] == "simbolo" and not es_un_simbolo(salto.get("simbolo")):
        raise LineaRota("`salto` sobre un símbolo necesita el `simbolo`.")
    if "espera" in salto and (not es_un_numero(salto["espera"]) or salto["espera"] < 0):
        raise LineaRota("la `espera` de `salto` tiene que ser un número no negativo.")


# ============================================================ los símbolos débiles


def mediana_de(valores):
    """La mediana de una lista de números, o None si está vacía."""
    if not valores:
        return None
    ordenados = sorted(valores)
    mitad = len(ordenados) // 2
    if len(ordenados) % 2 == 1:
        return ordenados[mitad]
    return (ordenados[mitad - 1] + ordenados[mitad]) / 2


def veredicto_de(apariciones, fallos, tiempo_medio, mediana, era_debil):
    """«sin_datos», «debil» o «normal». Una aparición es un acierto o un fallo.

    Los porcentajes se comparan sin dividir: fallos * 100 >= umbral * apariciones. Entre los dos umbrales, la histéresis:
    un símbolo débil sigue siéndolo hasta que baje de FALLO_PARA_DEJAR_DE_SERLO y de LENTITUD_PARA_DEJAR_DE_SERLO."""
    if apariciones < ajustes.MINIMO_DE_APARICIONES:
        return "sin_datos"
    hay_lentitud = (
        tiempo_medio is not None and mediana is not None
    )  # un símbolo muerto no tiene tiempo: solo cuentan los fallos
    if fallos * CIEN_POR_CIEN >= ajustes.FALLO_PARA_SER_DEBIL * apariciones:
        return "debil"
    if hay_lentitud and tiempo_medio >= ajustes.LENTITUD_PARA_SER_DEBIL * mediana:
        return "debil"
    if era_debil:
        pocos_fallos = (
            fallos * CIEN_POR_CIEN < ajustes.FALLO_PARA_DEJAR_DE_SERLO * apariciones
        )
        poco_lento = (
            not hay_lentitud
        ) or tiempo_medio < ajustes.LENTITUD_PARA_DEJAR_DE_SERLO * mediana
        if not (pocos_fallos and poco_lento):
            return "debil"
    return "normal"


def decidir_debiles(lineas):
    """Los veredictos de todos los símbolos y el conjunto de los débiles, repasando el historial línea a línea.

    La histéresis obliga a repasarlo entero y en orden: el estado de cada símbolo depende del que tenía tras la línea
    anterior, y no se guarda. Quedarse solo con la ventana final haría desaparecer la histéresis. La ventana de
    cada símbolo se forma con líneas enteras, hasta llegar a VENTANA_DE_APARICIONES o más: una línea no se parte."""
    estados = {}
    ventanas = {}  # símbolo -> lista de aportaciones (apariciones, fallos, suma de tiempos, cuántos tiempos)
    totales = {}  # símbolo -> [apariciones, fallos, suma de tiempos, cuántos tiempos], sumados
    for linea in lineas:
        for simbolo, datos in observaciones_de(linea).items():
            aportacion = (
                datos["aciertos"] + datos["fallos"],
                datos["fallos"],
                sum(datos["tiempos"]),
                len(datos["tiempos"]),
            )
            ventana = ventanas.setdefault(simbolo, [])
            total = totales.setdefault(simbolo, [0, 0, 0, 0])
            ventana.append(aportacion)
            for lugar in range(len(total)):
                total[lugar] += aportacion[lugar]
            while (
                len(ventana) > 1
                and total[0] - ventana[0][0] >= ajustes.VENTANA_DE_APARICIONES
            ):
                mas_antigua = ventana.pop(0)
                for lugar in range(len(total)):
                    total[lugar] -= mas_antigua[lugar]
        medias = {}
        for simbolo, total in totales.items():
            if (
                simbolo in ajustes.TECLAS_MUERTAS
                or total[3] == 0
                or total[0] < ajustes.MINIMO_DE_APARICIONES
            ):
                continue  # los muertos no entran en la mediana; sin datos, tampoco
            medias[simbolo] = total[2] / total[3]
        mediana = None
        if len(medias) >= ajustes.MINIMO_DE_SIMBOLOS_PARA_LA_MEDIANA:
            mediana = mediana_de(list(medias.values()))
        for simbolo, total in totales.items():
            media = None
            if simbolo not in ajustes.TECLAS_MUERTAS and total[3] > 0:
                media = total[2] / total[3]
            estados[simbolo] = veredicto_de(
                total[0], total[1], media, mediana, estados.get(simbolo) == "debil"
            )
    debiles = {simbolo for simbolo, estado in estados.items() if estado == "debil"}
    return estados, debiles
