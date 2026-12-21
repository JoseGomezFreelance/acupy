# SPDX-License-Identifier: GPL-3.0-or-later
"""ajustes.py · todos los números que deciden algo en Acupy, en un solo sitio.

Solo constantes, una por línea y cada una con su comentario: ninguna función, ninguna importación, ninguna
lógica. El resto del programa las importa por su nombre. Para cambiar un umbral se edita su línea y se vuelve
a arrancar; no hay que tocar el historial. La comprobación de que no se contradicen (por ejemplo, que
FALLO_PARA_DEJAR_DE_SERLO sea menor que FALLO_PARA_SER_DEBIL) no está aquí: la hace el núcleo al arrancar.

Unidades: lo que lleva «(s)» son segundos, «(ms)» milisegundos y «(%)» un porcentaje de 0 a 100.
"""

# fmt: off
# (el formateador no entra aquí: cada constante, en su línea y con su comentario al lado)

# ---- Qué es un símbolo débil
VENTANA_DE_APARICIONES = 30  # apariciones recientes de un símbolo que se miran
MINIMO_DE_APARICIONES = 15  # por debajo de este número, el símbolo está «sin datos»
FALLO_PARA_SER_DEBIL = 10  # (%) fallos desde los que un símbolo pasa a débil
FALLO_PARA_DEJAR_DE_SERLO = 5  # (%) fallos bajo los que un símbolo débil deja de serlo
LENTITUD_PARA_SER_DEBIL = 1.5  # veces la mediana desde las que un símbolo pasa a débil
LENTITUD_PARA_DEJAR_DE_SERLO = 1.3  # veces la mediana bajo las que un símbolo débil deja de serlo
MINIMO_DE_SIMBOLOS_PARA_LA_MEDIANA = 8  # símbolos con datos que hacen falta para mirar la lentitud

# ---- Qué ejercicio toca
EJERCICIOS_DE_INSISTENCIA = 2  # de cada tres ejercicios, los que salen de los más densos en débiles
EJERCICIOS_DE_REPASO = 1  # de cada tres ejercicios, los de repaso variado
NO_REPETIR_LOS_ULTIMOS = 5  # un ejercicio no vuelve dentro de los N siguientes, hasta donde se pueda

# ---- Tiempos
RECORTE_DE_PAUSA = 3  # (s) ningún intervalo cuenta más al medir; debe ser menor que TOPE_DE_INTERVALO
ESPERA_PARA_DAR_POR_PERDIDO = 3  # (s) espera que Ctrl-N tiene que superar para contar fallo; menor que TOPE_DE_INTERVALO
INTERVALO_IMPOSIBLE = 5  # (ms) un intervalo igual o menor llegó a la vez que otro y se descarta al leer
TOPE_DE_INTERVALO = 60  # (s) tope de cada intervalo y de la espera del salto al guardarlos; no se toca
CARACTERES_POR_PALABRA = 5  # la palabra estándar de la velocidad; no se toca

# ---- Qué ejercicio vale
LINEAS_MAXIMAS = 6  # líneas de Python de un ejercicio, como máximo
ANCHO_MAXIMO = 72  # caracteres de una línea, como máximo
CARACTERES_MINIMOS = 15  # caracteres tecleables de un ejercicio, como mínimo
CARACTERES_MAXIMOS = 240  # caracteres tecleables de un ejercicio, como máximo
SIMBOLOS_MINIMOS = 2  # símbolos que tiene que tener un ejercicio, como mínimo
SANGRIA = 4  # espacios de un nivel de sangría
MAXIMO_DE_AVISOS = 10  # avisos de carga que se enseñan; el resto se cuenta
TAMANO_MAXIMO_DEL_FICHERO = 1048576  # (bytes) fichero de textos más grande que se acepta (1 MiB)

# ---- La terminal y las teclas
COLUMNAS_MINIMAS = 80  # ancho mínimo de la terminal para arrancar
ESPERA_DE_LA_SECUENCIA = 50  # (ms) lo que se espera tras un Esc para ver si es una flecha
TECLA_PARA_SALTAR = "ctrl-n"  # la tecla que salta el ejercicio
TECLA_PARA_SEGUIR = "\n"  # al acabar un ejercicio, la que pasa al siguiente (Intro)
TECLA_PARA_SALIR = "q"  # al acabar un ejercicio, la que sale con el resumen
TECLAS_MUERTAS = {"^", "`", "~"}  # símbolos que no dan evento al pulsarlos solos

# ---- El historial
VERSION_DEL_FORMATO = 1  # número de versión de cada línea del historial
LARGO_DE_LA_HUELLA = 12  # caracteres hexadecimales de la huella del ejercicio
LARGO_DE_LA_SAL = 32  # caracteres hexadecimales de la sal

# fmt: on
