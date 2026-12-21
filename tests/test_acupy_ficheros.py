# SPDX-License-Identifier: GPL-3.0-or-later
"""test_acupy_ficheros.py · cargar_textos y carpeta_de_datos: lo que toca ficheros.

Cada prueba trabaja en una carpeta temporal que desaparece al acabar: no toca ningún fichero de quien las ejecuta."""

import json
import os
import stat
import tempfile
import unittest
from unittest import mock

import acupy_ficheros
import ajustes
from acupy_ficheros import (
    cargar_ejercicios,
    cargar_textos,
    carpeta_de_datos,
    escribir_linea,
    leer_historial,
    leer_o_crear_sal,
    leer_texto_del_fichero,
    ruta_del_historial,
    se_puede_guardar,
)
from acupy_nucleo import (
    Ejercicio,
    ErrorDeAcupy,
    Evento,
    FicheroIlegible,
    SinEjercicios,
    armar_linea,
    decidir_debiles,
    huella_de,
    nuevo_intento,
    procesar_evento,
    validar_linea,
)

BUENO_A = "def media(valores):\n    return sum(valores) / len(valores)"
BUENO_B = "cuentas = {}\ncuentas[clave] = cuentas.get(clave, 0) + 1"
BUENO_C = "for i in range(3):\n    print(i, [i])"


class ConCarpeta(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.datos = self.temporal.name
        self.textos = os.path.join(self.datos, "textos")
        os.makedirs(self.textos)

    def escribir(self, nombre, contenido, binario=False):
        with open(
            os.path.join(self.textos, nombre),
            "wb" if binario else "w",
            **({} if binario else {"encoding": "utf-8", "newline": ""}),
        ) as fichero:
            fichero.write(contenido)


class PruebasDeCargarTextos(ConCarpeta):
    def test_tx1_un_fichero_con_tres_ejercicios_da_tres_ejercicios_con_el_tema_del_fichero(
        self,
    ):
        self.escribir("basicos.txt", f"{BUENO_A}\n---\n{BUENO_B}\n---\n{BUENO_C}\n")
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual([e.texto for e in ejercicios], [BUENO_A, BUENO_B, BUENO_C])
        self.assertEqual({e.tema for e in ejercicios}, {"basicos"})
        self.assertEqual(avisos, [])

    def test_tx2_un_ejercicio_que_no_vale_da_un_aviso_con_fichero_numero_y_motivo_y_los_demas_se_cargan(
        self,
    ):
        malo = "\n".join(f"x{n} = [{n}]" for n in range(ajustes.LINEAS_MAXIMAS + 1))
        self.escribir("mezcla.txt", f"{BUENO_A}\n---\n{malo}\n---\n{BUENO_B}\n")
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual([e.texto for e in ejercicios], [BUENO_A, BUENO_B])
        self.assertEqual(len(avisos), 1)
        self.assertTrue(avisos[0].startswith("mezcla.txt · ejercicio 2: "))
        self.assertIn("líneas", avisos[0])

    def test_tx10_dos_ejercicios_identicos_se_cargan_una_vez_y_el_repetido_da_un_aviso_con_su_fichero_y_numero(
        self,
    ):
        self.escribir("a.txt", f"{BUENO_A}\n---\n{BUENO_A}\n")
        self.escribir("b.txt", f"{BUENO_A}\n---\n{BUENO_B}\n")
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual([e.texto for e in ejercicios], [BUENO_A, BUENO_B])
        self.assertEqual(
            avisos,
            [
                "a.txt · ejercicio 2: ya está en a.txt",
                "b.txt · ejercicio 1: ya está en a.txt",
            ],
        )

    def test_el_mismo_ejercicio_en_dos_ficheros_gana_el_primero_por_nombre_con_su_tema_y_avisa_del_otro(
        self,
    ):
        """Un ejercicio repetido: está en bucles.txt y en cadenas.txt. Se crea primero el segundo, para que no cuente el orden de creación."""
        self.escribir("cadenas.txt", BUENO_A)
        self.escribir("bucles.txt", BUENO_A)
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual([(e.texto, e.tema) for e in ejercicios], [(BUENO_A, "bucles")])
        self.assertEqual(avisos, ["cadenas.txt · ejercicio 1: ya está en bucles.txt"])

    def test_el_aviso_de_repetido_lleva_el_numero_del_ejercicio_descartado_dentro_de_su_fichero(
        self,
    ):
        self.escribir("a.txt", BUENO_A)
        self.escribir("b.txt", f"{BUENO_B}\n---\n{BUENO_C}\n---\n{BUENO_A}\n")
        _, avisos = cargar_textos(self.datos)
        self.assertEqual(avisos, ["b.txt · ejercicio 3: ya está en a.txt"])

    def test_un_ejercicio_repetido_no_impide_cargar_los_demas_ni_se_confunde_con_uno_que_no_vale(
        self,
    ):
        malo = "sin simbolos aqui"
        self.escribir("a.txt", f"{BUENO_A}\n---\n{malo}\n---\n{BUENO_A}\n")
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual(len(ejercicios), 1)
        self.assertEqual(len(avisos), 2)
        self.assertIn("ejercicio 2:", avisos[0])
        self.assertEqual(avisos[1], "a.txt · ejercicio 3: ya está en a.txt")

    def test_dos_ejercicios_distintos_no_dan_aviso(self):
        self.escribir("a.txt", f"{BUENO_A}\n---\n{BUENO_B}\n")
        self.assertEqual(cargar_textos(self.datos)[1], [])

    def test_tx11_un_fichero_con_bom_y_fin_de_linea_de_windows_se_carga_igual(self):
        self.escribir("windows.txt", "\ufeff" + f"{BUENO_A}\r\n---\r\n{BUENO_B}\r\n")
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual([e.texto for e in ejercicios], [BUENO_A, BUENO_B])
        self.assertEqual(avisos, [])

    def test_tx12_un_fichero_vacio_da_aviso_y_el_programa_sigue(self):
        self.escribir("vacio.txt", "")
        self.escribir("bueno.txt", BUENO_A)
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual(len(ejercicios), 1)
        self.assertEqual(avisos, ["vacio.txt: no tiene ningún ejercicio."])

    def test_tx12_un_fichero_que_no_es_utf8_da_aviso_y_el_programa_sigue(self):
        self.escribir("latin1.txt", "x = 'caf\xe9'\n".encode("latin-1"), binario=True)
        self.escribir("bueno.txt", BUENO_A)
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual(len(ejercicios), 1)
        self.assertEqual(avisos, ["latin1.txt: no es UTF-8."])

    def test_tx12_un_fichero_de_mas_de_1_MiB_da_aviso_y_no_se_lee_entero(self):
        self.escribir(
            "enorme.txt", b"x" * (ajustes.TAMANO_MAXIMO_DEL_FICHERO + 1), binario=True
        )
        self.escribir("bueno.txt", BUENO_A)
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual(len(ejercicios), 1)
        self.assertEqual(len(avisos), 1)
        self.assertIn("enorme.txt", avisos[0])
        self.assertIn("1 MiB", avisos[0])

    def test_tx13_ningun_ejercicio_valido_lanza_SinEjercicios_y_dice_donde_van_los_textos(
        self,
    ):
        self.escribir("malo.txt", "esto no es python valido y no tiene simbolos")
        with self.assertRaises(SinEjercicios) as contexto:
            cargar_textos(self.datos)
        mensaje = str(contexto.exception)
        self.assertIn("No hay ningún ejercicio válido", mensaje)
        self.assertIn(os.path.join(self.datos, "textos"), mensaje)
        self.assertIn("---", mensaje)

    def test_sin_carpeta_de_textos_tambien_lanza_SinEjercicios_y_no_crea_nada(self):
        vacia = os.path.join(self.datos, "otra")
        os.makedirs(vacia)
        with self.assertRaises(SinEjercicios):
            cargar_textos(vacia)
        self.assertEqual(os.listdir(vacia), [])

    def test_sin_ni_siquiera_la_carpeta_de_datos_lanza_SinEjercicios(self):
        with self.assertRaises(SinEjercicios):
            cargar_textos(os.path.join(self.datos, "no-existe"))

    def test_una_carpeta_con_solo_ficheros_que_no_son_txt_lanza_SinEjercicios(self):
        self.escribir("notas.md", BUENO_A)
        self.escribir("copia.txt~", BUENO_A)
        with self.assertRaises(SinEjercicios):
            cargar_textos(self.datos)

    def test_tx16_los_ejercicios_salen_en_el_orden_de_los_nombres_de_fichero_y_no_en_el_de_creacion(
        self,
    ):
        for nombre, texto in (
            ("b.txt", BUENO_B),
            ("c.txt", BUENO_C),
            ("a.txt", BUENO_A),
        ):
            self.escribir(nombre, texto)
        ejercicios, _ = cargar_textos(self.datos)
        self.assertEqual([e.tema for e in ejercicios], ["a", "b", "c"])

    def test_tx16_el_orden_no_depende_de_lo_que_devuelva_el_sistema(self):
        """os.listdir devuelve los nombres en el orden que quiera: aquí se le obliga a devolverlos del revés."""
        for nombre, texto in (
            ("a.txt", BUENO_A),
            ("b.txt", BUENO_B),
            ("c.txt", BUENO_C),
        ):
            self.escribir(nombre, texto)
        verdadero = os.listdir
        os.listdir = lambda ruta: sorted(verdadero(ruta), reverse=True)
        self.addCleanup(setattr, os, "listdir", verdadero)
        ejercicios, _ = cargar_textos(self.datos)
        self.assertEqual([e.tema for e in ejercicios], ["a", "b", "c"])

    def test_dentro_de_un_fichero_el_orden_es_el_del_fichero(self):
        self.escribir("uno.txt", f"{BUENO_C}\n---\n{BUENO_A}\n---\n{BUENO_B}")
        ejercicios, _ = cargar_textos(self.datos)
        self.assertEqual([e.texto for e in ejercicios], [BUENO_C, BUENO_A, BUENO_B])

    def test_una_subcarpeta_que_se_llama_como_un_txt_no_es_un_fichero_y_se_salta(self):
        os.makedirs(os.path.join(self.textos, "carpeta.txt"))
        self.escribir("bueno.txt", BUENO_A)
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual(len(ejercicios), 1)
        self.assertEqual(avisos, [])

    def test_los_avisos_son_todos_los_que_haya_y_la_pantalla_ya_recortara(self):
        malos = "\n---\n".join(f"sin simbolos {n}" for n in range(14))
        self.escribir("malos.txt", malos + "\n---\n" + BUENO_A)
        ejercicios, avisos = cargar_textos(self.datos)
        self.assertEqual(len(ejercicios), 1)
        self.assertEqual(len(avisos), 14)

    def test_no_escribe_nada_en_la_carpeta_de_textos(self):
        self.escribir("bueno.txt", BUENO_A)
        antes = sorted(os.listdir(self.textos))
        cargar_textos(self.datos)
        self.assertEqual(sorted(os.listdir(self.textos)), antes)


class PruebasDelRespaldoAlosTextosDeSerie(unittest.TestCase):
    """Si la carpeta de datos no tiene `textos/`, o ninguno de sus ejercicios vale, se usan los que trae el programa, y se dice."""

    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.usuario = os.path.join(self.temporal.name, "usuario")
        self.serie = os.path.join(self.temporal.name, "programa")
        os.makedirs(self.usuario)
        os.makedirs(os.path.join(self.serie, "textos"))
        self.escribir(self.serie, "ejemplos.txt", f"{BUENO_A}\n---\n{BUENO_B}\n")
        self.nota = f"practicando con los ejemplos; tus textos van en {os.path.join(self.usuario, 'textos')}"

    def escribir(self, carpeta, nombre, contenido):
        os.makedirs(os.path.join(carpeta, "textos"), exist_ok=True)
        with open(
            os.path.join(carpeta, "textos", nombre), "w", encoding="utf-8"
        ) as fichero:
            fichero.write(contenido)

    def test_sin_carpeta_de_textos_usa_los_de_serie_y_lo_dice_con_la_carpeta_donde_poner_los_suyos(
        self,
    ):
        ejercicios, avisos = cargar_ejercicios(self.usuario, self.serie)
        self.assertEqual([e.texto for e in ejercicios], [BUENO_A, BUENO_B])
        self.assertEqual({e.tema for e in ejercicios}, {"ejemplos"})
        self.assertEqual(avisos, [self.nota])

    def test_con_la_carpeta_de_textos_pero_vacia_tambien(self):
        os.makedirs(os.path.join(self.usuario, "textos"))
        ejercicios, avisos = cargar_ejercicios(self.usuario, self.serie)
        self.assertEqual(len(ejercicios), 2)
        self.assertEqual(avisos, [self.nota])

    def test_con_carpeta_pero_sin_un_solo_ejercicio_valido_usa_los_de_serie_y_dice_por_que_no_valen_los_suyos(
        self,
    ):
        self.escribir(
            self.usuario,
            "mios.txt",
            "esto no tiene simbolos\n---\n"
            + "\n".join(f"x{n} = [{n}]" for n in range(7)),
        )
        ejercicios, avisos = cargar_ejercicios(self.usuario, self.serie)
        self.assertEqual([e.tema for e in ejercicios], ["ejemplos", "ejemplos"])
        self.assertEqual(avisos[0], self.nota)
        self.assertTrue(avisos[1].startswith("mios.txt · ejercicio 1: "))
        self.assertTrue(avisos[2].startswith("mios.txt · ejercicio 2: "))
        self.assertEqual(len(avisos), 3)

    def test_con_un_fichero_ilegible_y_ninguno_valido_tambien_se_dice(self):
        self.escribir(self.usuario, "latin1.txt", "")
        with open(os.path.join(self.usuario, "textos", "latin1.txt"), "wb") as fichero:
            fichero.write("x = 'caf\xe9'".encode("latin-1"))
        ejercicios, avisos = cargar_ejercicios(self.usuario, self.serie)
        self.assertEqual(len(ejercicios), 2)
        self.assertEqual(avisos, [self.nota, "latin1.txt: no es UTF-8."])

    def test_con_ejercicios_validos_del_usuario_no_se_toca_lo_de_serie_ni_se_dice_nada(
        self,
    ):
        self.escribir(self.usuario, "mios.txt", BUENO_C)
        ejercicios, avisos = cargar_ejercicios(self.usuario, self.serie)
        self.assertEqual([e.texto for e in ejercicios], [BUENO_C])
        self.assertEqual({e.tema for e in ejercicios}, {"mios"})
        self.assertEqual(avisos, [])

    def test_un_solo_ejercicio_valido_del_usuario_basta_aunque_los_demas_no_valgan(
        self,
    ):
        self.escribir(self.usuario, "mios.txt", f"sin simbolos aqui\n---\n{BUENO_C}\n")
        ejercicios, avisos = cargar_ejercicios(self.usuario, self.serie)
        self.assertEqual([e.texto for e in ejercicios], [BUENO_C])
        self.assertEqual(len(avisos), 1)
        self.assertNotIn("practicando con los ejemplos", avisos[0])

    def test_los_de_serie_y_los_del_usuario_no_se_mezclan_nunca(self):
        self.escribir(self.usuario, "mios.txt", BUENO_C)
        ejercicios, _ = cargar_ejercicios(self.usuario, self.serie)
        self.assertNotIn(BUENO_A, [e.texto for e in ejercicios])

    def test_si_los_de_serie_tampoco_valen_lanza_SinEjercicios_con_la_carpeta_del_usuario_y_sus_avisos(
        self,
    ):
        self.escribir(self.usuario, "mios.txt", "sin simbolos aqui")
        os.remove(os.path.join(self.serie, "textos", "ejemplos.txt"))
        with self.assertRaises(SinEjercicios) as contexto:
            cargar_ejercicios(self.usuario, self.serie)
        self.assertIn(os.path.join(self.usuario, "textos"), str(contexto.exception))
        self.assertEqual(len(contexto.exception.avisos), 1)

    def test_si_no_hay_carpeta_de_serie_lanza_SinEjercicios_diciendo_donde_van_los_del_usuario(
        self,
    ):
        with self.assertRaises(SinEjercicios) as contexto:
            cargar_ejercicios(
                self.usuario, os.path.join(self.temporal.name, "no-existe")
            )
        self.assertIn(os.path.join(self.usuario, "textos"), str(contexto.exception))

    def contar_lecturas(self):
        """Cuenta cuántas veces se lee un fichero de textos: es lo que distingue leer una vez de leer dos."""
        lecturas = []
        verdadera = acupy_ficheros.leer_texto_del_fichero

        def contando(ruta):
            lecturas.append(os.path.basename(ruta))
            return verdadera(ruta)

        acupy_ficheros.leer_texto_del_fichero = contando
        self.addCleanup(setattr, acupy_ficheros, "leer_texto_del_fichero", verdadera)
        return lecturas

    def test_si_la_carpeta_de_datos_es_la_de_serie_y_no_vale_se_lee_una_sola_vez_cada_fichero(
        self,
    ):
        """Si la carpeta de datos fuera el propio proyecto, reintentar con lo mismo sería leer los ficheros dos veces."""
        self.escribir(self.serie, "malo.txt", "sin simbolos aqui")
        os.remove(os.path.join(self.serie, "textos", "ejemplos.txt"))
        lecturas = self.contar_lecturas()
        with self.assertRaises(SinEjercicios) as contexto:
            cargar_ejercicios(self.serie, self.serie)
        self.assertEqual(lecturas, ["malo.txt"])
        self.assertEqual(len(contexto.exception.avisos), 1)

    def test_la_misma_carpeta_escrita_de_otra_manera_tambien_es_la_misma(self):
        self.escribir(self.serie, "malo.txt", "sin simbolos aqui")
        os.remove(os.path.join(self.serie, "textos", "ejemplos.txt"))
        enlace = os.path.join(self.temporal.name, "enlace")
        os.symlink(self.serie, enlace)
        for nombre, otra in (
            ("con .. dentro", os.path.join(self.serie, "textos", "..")),
            ("un enlace simbólico", enlace),
            ("con una barra al final", self.serie + os.sep),
        ):
            with self.subTest(nombre):
                lecturas = self.contar_lecturas()
                with self.assertRaises(SinEjercicios):
                    cargar_ejercicios(self.serie, otra)
                self.assertEqual(lecturas, ["malo.txt"])

    def test_dos_carpetas_distintas_con_los_mismos_ficheros_si_se_leen_las_dos(self):
        """Solo se evita la lectura repetida cuando es LA MISMA carpeta; una copia es otra carpeta y se lee."""
        copia = os.path.join(self.temporal.name, "copia")
        self.escribir(self.usuario, "malo.txt", "sin simbolos aqui")
        self.escribir(copia, "malo.txt", "sin simbolos aqui")
        lecturas = self.contar_lecturas()
        with self.assertRaises(SinEjercicios):
            cargar_ejercicios(self.usuario, copia)
        self.assertEqual(lecturas, ["malo.txt", "malo.txt"])

    def test_con_carpetas_distintas_el_usuario_se_lee_una_vez_y_la_de_serie_otra(self):
        lecturas = self.contar_lecturas()
        cargar_ejercicios(self.usuario, self.serie)
        self.assertEqual(lecturas, ["ejemplos.txt"])

    def test_si_la_carpeta_de_datos_es_la_de_serie_y_vale_no_se_dice_nada(self):
        ejercicios, avisos = cargar_ejercicios(self.serie, self.serie)
        self.assertEqual(len(ejercicios), 2)
        self.assertEqual(avisos, [])

    def test_la_nota_dice_la_carpeta_exacta_que_se_le_paso(self):
        otra = os.path.join(self.temporal.name, "otra")
        os.makedirs(otra)
        _, avisos = cargar_ejercicios(otra, self.serie)
        self.assertEqual(
            avisos,
            [
                f"practicando con los ejemplos; tus textos van en {os.path.join(otra, 'textos')}"
            ],
        )

    def test_no_escribe_nada_ni_en_la_carpeta_del_usuario_ni_en_la_de_serie(self):
        antes = (
            sorted(os.listdir(self.usuario)),
            sorted(os.listdir(os.path.join(self.serie, "textos"))),
        )
        cargar_ejercicios(self.usuario, self.serie)
        self.assertEqual(
            (
                sorted(os.listdir(self.usuario)),
                sorted(os.listdir(os.path.join(self.serie, "textos"))),
            ),
            antes,
        )


class PruebasDeLeerTextoDelFichero(ConCarpeta):
    def test_lee_un_fichero_utf8(self):
        self.escribir("a.txt", "x = [1]\n")
        self.assertEqual(
            leer_texto_del_fichero(os.path.join(self.textos, "a.txt")), "x = [1]\n"
        )

    def test_un_bom_al_principio_no_llega_al_texto(self):
        self.escribir("bom.txt", "\ufeffx = [1]\n")
        self.assertEqual(
            leer_texto_del_fichero(os.path.join(self.textos, "bom.txt")), "x = [1]\n"
        )

    def test_un_fichero_que_no_existe_lanza_FicheroIlegible_con_su_nombre(self):
        with self.assertRaises(FicheroIlegible) as contexto:
            leer_texto_del_fichero(os.path.join(self.textos, "fantasma.txt"))
        self.assertIn("fantasma.txt", str(contexto.exception))

    def test_el_error_es_un_error_de_acupy(self):
        with self.assertRaises(ErrorDeAcupy):
            leer_texto_del_fichero(os.path.join(self.textos, "fantasma.txt"))

    def test_el_limite_de_tamano_vale_exactamente(self):
        self.escribir(
            "justo.txt", b"x" * ajustes.TAMANO_MAXIMO_DEL_FICHERO, binario=True
        )
        self.assertEqual(
            len(leer_texto_del_fichero(os.path.join(self.textos, "justo.txt"))),
            ajustes.TAMANO_MAXIMO_DEL_FICHERO,
        )


class PruebasDeLaCarpetaDeDatos(unittest.TestCase):
    def test_es_data_dentro_de_la_carpeta_del_programa(self):
        self.assertEqual(
            carpeta_de_datos("/programa"), os.path.join("/programa", "data")
        )

    def test_siempre_es_una_ruta_absoluta(self):
        self.assertTrue(os.path.isabs(carpeta_de_datos(".")))

    def test_no_sale_de_la_carpeta_del_programa(self):
        with tempfile.TemporaryDirectory() as temporal:
            self.assertEqual(
                os.path.dirname(carpeta_de_datos(temporal)), os.path.abspath(temporal)
            )

    def test_no_crea_la_carpeta(self):
        with tempfile.TemporaryDirectory() as temporal:
            carpeta_de_datos(temporal)
            self.assertFalse(os.path.exists(os.path.join(temporal, "data")))


# ============================================================ el historial y la sal


def una_linea(**cambios):
    """Una línea de historial válida, con los cambios que se pidan."""
    linea = {
        "version": 1,
        "fecha": "2026-01-01T12:00:00Z",
        "huella": "09243c1076c4",
        "caracteres": 93,
        "ppm": 41.2,
        "precision": 0.964,
        "activo": 38.5,
        "simbolos": {"(": {"aciertos": 3, "fallos": 1, "intervalos": [124, 239, 284]}},
    }
    linea.update(cambios)
    return linea


def tecleada(texto, tecleado=None):
    """Un Intento de `texto` con lo tecleado (por defecto, todo): cada tecla 200 ms después de la anterior."""
    intento = nuevo_intento(Ejercicio(texto, "t"))
    instante = 0
    for caracter in texto.replace("\n    ", "\n") if tecleado is None else tecleado:
        procesar_evento(intento, Evento(caracter, instante))
        instante += 200
    return intento


class EnUnaCarpeta(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = temporal.name
        self.ruta = ruta_del_historial(self.carpeta)

    def escribir_bytes(self, contenido, ruta=None):
        with open(ruta or self.ruta, "wb") as fichero:
            fichero.write(contenido)

    def leer_bytes(self, ruta=None):
        with open(ruta or self.ruta, "rb") as fichero:
            return fichero.read()


class PruebasDeLeerElHistorial(EnUnaCarpeta):
    def test_sin_historial_no_es_un_error_es_la_primera_vez(self):
        self.assertEqual(leer_historial(self.ruta), ([], 0))
        self.assertFalse(os.path.exists(self.ruta), "leer no crea nada")

    def test_una_linea_valida_se_lee(self):
        self.escribir_bytes((json.dumps(una_linea()) + "\n").encode())
        self.assertEqual(leer_historial(self.ruta), ([una_linea()], 0))

    def test_varias_lineas_se_leen_en_orden(self):
        lineas = [una_linea(huella=f"{n:012d}") for n in range(4)]
        self.escribir_bytes(("\n".join(json.dumps(l) for l in lineas) + "\n").encode())
        self.assertEqual(leer_historial(self.ruta), (lineas, 0))

    def test_una_linea_que_no_se_entiende_se_salta_y_se_cuenta_y_las_buenas_se_leen(
        self,
    ):
        contenido = (
            json.dumps(una_linea(huella="a" * 12))
            + "\nesto no es json\n"
            + json.dumps(una_linea(huella="b" * 12))
            + "\n"
        )
        self.escribir_bytes(contenido.encode())
        lineas, saltadas = leer_historial(self.ruta)
        self.assertEqual([l["huella"] for l in lineas], ["a" * 12, "b" * 12])
        self.assertEqual(saltadas, 1)

    def test_cada_motivo_de_linea_rota_se_salta_sin_abortar(self):
        rotas = [
            '{"version":1,"fecha":"2026',
            "[]",
            "3",
            '{"version":2,"fecha":"x","huella":"h","caracteres":1,"simbolos":{}}',
            json.dumps({k: v for k, v in una_linea().items() if k != "huella"}),
            json.dumps(una_linea(precision=3)),
            json.dumps(
                una_linea(
                    simbolos={"a": {"aciertos": 1, "fallos": 0, "intervalos": []}}
                )
            ),
            "[" * 100000,
        ]
        self.escribir_bytes(
            ("\n".join(rotas) + "\n" + json.dumps(una_linea()) + "\n").encode()
        )
        lineas, saltadas = leer_historial(self.ruta)
        self.assertEqual(len(lineas), 1)
        self.assertEqual(saltadas, len(rotas))

    def test_una_linea_que_no_es_utf8_se_salta(self):
        self.escribir_bytes(
            b'{"version":1,"fecha":"\xff\xfe"}\n'
            + json.dumps(una_linea()).encode()
            + b"\n"
        )
        self.assertEqual(leer_historial(self.ruta)[1], 1)

    def test_una_linea_cortada_al_final_se_salta_y_se_cuenta(self):
        self.escribir_bytes(
            json.dumps(una_linea()).encode() + b"\n" + b'{"version":1,"fecha":"2026-01'
        )
        lineas, saltadas = leer_historial(self.ruta)
        self.assertEqual((len(lineas), saltadas), (1, 1))

    def test_las_lineas_en_blanco_no_son_lineas_rotas(self):
        self.escribir_bytes(b"\n\n" + json.dumps(una_linea()).encode() + b"\n\n   \n")
        self.assertEqual(leer_historial(self.ruta), ([una_linea()], 0))

    def test_los_campos_que_no_conoce_se_ignoran(self):
        self.escribir_bytes((json.dumps(una_linea(color="verde")) + "\n").encode())
        self.assertEqual(leer_historial(self.ruta)[1], 0)

    def test_leer_nunca_reescribe_el_fichero_ni_siquiera_con_lineas_rotas(self):
        contenido = b"basura\n" + json.dumps(una_linea()).encode() + b"\n{corta"
        self.escribir_bytes(contenido)
        leer_historial(self.ruta)
        self.assertEqual(self.leer_bytes(), contenido)

    def test_si_existe_y_no_se_puede_leer_lanza_FicheroIlegible(self):
        os.mkdir(self.ruta)  # un directorio con ese nombre: abrirlo para leer falla
        with self.assertRaises(FicheroIlegible) as contexto:
            leer_historial(self.ruta)
        self.assertIn("historial.jsonl", str(contexto.exception))


class PruebasDeEscribirUnaLinea(EnUnaCarpeta):
    def test_crea_el_fichero_con_la_linea_y_un_salto_de_linea_y_devuelve_true(self):
        self.assertEqual(escribir_linea(self.ruta, una_linea()), (True, ""))
        contenido = self.leer_bytes()
        self.assertTrue(contenido.endswith(b"\n"))
        self.assertEqual(contenido.count(b"\n"), 1)
        self.assertEqual(json.loads(contenido), una_linea())

    def test_la_linea_va_sin_espacios_sobrantes_y_solo_en_ascii(self):
        escribir_linea(self.ruta, una_linea())
        contenido = self.leer_bytes().decode("ascii")
        self.assertNotIn(", ", contenido)
        self.assertNotIn(": ", contenido)

    def test_el_fichero_se_crea_solo_para_quien_practica(self):
        escribir_linea(self.ruta, una_linea())
        self.assertEqual(stat.S_IMODE(os.stat(self.ruta).st_mode), 0o600)

    def test_solo_se_añade_nunca_se_reescribe(self):
        escribir_linea(self.ruta, una_linea(huella="a" * 12))
        antes = self.leer_bytes()
        escribir_linea(self.ruta, una_linea(huella="b" * 12))
        despues = self.leer_bytes()
        self.assertTrue(despues.startswith(antes))
        self.assertEqual(despues.count(b"\n"), 2)

    def test_crea_la_carpeta_de_datos_si_no_existe(self):
        ruta = ruta_del_historial(os.path.join(self.carpeta, "nueva", "acupy"))
        self.assertEqual(escribir_linea(ruta, una_linea()), (True, ""))
        self.assertTrue(os.path.exists(ruta))

    def test_si_el_fichero_acababa_a_media_linea_el_salto_va_delante_y_la_cortada_se_salta(
        self,
    ):
        self.escribir_bytes(
            json.dumps(una_linea(huella="a" * 12)).encode()
            + b"\n"
            + b'{"version":1,"fec'
        )
        escribir_linea(self.ruta, una_linea(huella="b" * 12))
        lineas, saltadas = leer_historial(self.ruta)
        self.assertEqual([l["huella"] for l in lineas], ["a" * 12, "b" * 12])
        self.assertEqual(saltadas, 1)

    def test_con_el_fichero_ya_terminado_en_salto_no_se_añade_una_linea_en_blanco(self):
        escribir_linea(self.ruta, una_linea())
        escribir_linea(self.ruta, una_linea())
        self.assertNotIn(b"\n\n", self.leer_bytes())

    def test_si_no_se_puede_escribir_devuelve_false_y_el_motivo_y_no_lanza(self):
        fichero = os.path.join(self.carpeta, "soy-un-fichero")
        self.escribir_bytes(b"x", fichero)
        hecho, motivo = escribir_linea(
            os.path.join(fichero, "acupy", "historial.jsonl"), una_linea()
        )
        self.assertFalse(hecho)
        self.assertTrue(motivo)

    def test_si_escribe_solo_una_parte_devuelve_false(self):
        verdadera = os.write
        with mock.patch(
            "os.write", side_effect=lambda fd, datos: verdadera(fd, datos[:5])
        ):
            hecho, motivo = escribir_linea(self.ruta, una_linea())
        self.assertFalse(hecho)
        self.assertIn("una parte", motivo)

    def test_ec1_un_ctrl_c_justo_antes_de_escribir_deja_el_fichero_como_estaba_y_sigue_subiendo(
        self,
    ):
        escribir_linea(self.ruta, una_linea(huella="a" * 12))
        antes = self.leer_bytes()
        with (
            mock.patch("os.write", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            escribir_linea(self.ruta, una_linea(huella="b" * 12))
        self.assertEqual(self.leer_bytes(), antes)

    def test_ec2_un_ctrl_c_justo_despues_de_escribir_deja_la_linea_entera(self):
        with (
            mock.patch("os.fsync", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            escribir_linea(self.ruta, una_linea())
        self.assertEqual(leer_historial(self.ruta), ([una_linea()], 0))

    def test_cierra_el_fichero_aunque_llegue_una_interrupcion(self):
        abiertos = []
        cerrados = []
        verdadero_open, verdadero_close = os.open, os.close
        with (
            mock.patch(
                "os.open",
                side_effect=lambda *a, **k: (
                    abiertos.append(verdadero_open(*a, **k)) or abiertos[-1]
                ),
            ),
            mock.patch(
                "os.close",
                side_effect=lambda fd: cerrados.append(fd) or verdadero_close(fd),
            ),
            mock.patch("os.write", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            escribir_linea(self.ruta, una_linea())
        self.assertEqual(abiertos, cerrados)


class PruebasDeLaSal(EnUnaCarpeta):
    def test_la_primera_vez_se_crea_de_32_hexadecimales_con_permisos_solo_para_quien_practica(
        self,
    ):
        sal = leer_o_crear_sal(self.carpeta)
        self.assertEqual(len(sal), ajustes.LARGO_DE_LA_SAL)
        self.assertTrue(all(c in "0123456789abcdef" for c in sal))
        self.assertEqual(
            stat.S_IMODE(os.stat(os.path.join(self.carpeta, "sal")).st_mode), 0o600
        )

    def test_despues_se_reutiliza(self):
        self.assertEqual(leer_o_crear_sal(self.carpeta), leer_o_crear_sal(self.carpeta))

    def test_dos_carpetas_dan_dos_sales_distintas(self):
        otra = tempfile.TemporaryDirectory()
        self.addCleanup(otra.cleanup)
        self.assertNotEqual(leer_o_crear_sal(self.carpeta), leer_o_crear_sal(otra.name))

    def test_vive_aparte_del_historial_la_carpeta_solo_tiene_la_sal(self):
        leer_o_crear_sal(self.carpeta)
        self.assertEqual(os.listdir(self.carpeta), ["sal"])

    def test_si_la_carpeta_no_existe_la_crea(self):
        carpeta = os.path.join(self.carpeta, "nueva")
        self.assertIsNotNone(leer_o_crear_sal(carpeta))

    def test_si_no_se_puede_crear_devuelve_none_sin_lanzar(self):
        fichero = os.path.join(self.carpeta, "soy-un-fichero")
        self.escribir_bytes(b"x", fichero)
        self.assertIsNone(leer_o_crear_sal(os.path.join(fichero, "acupy")))

    def test_una_sal_que_no_es_una_sal_no_se_usa_ni_se_pisa(self):
        ruta = os.path.join(self.carpeta, "sal")
        self.escribir_bytes(b"hola\n", ruta)
        self.assertIsNone(leer_o_crear_sal(self.carpeta))
        self.assertEqual(self.leer_bytes(ruta), b"hola\n")

    def test_una_sal_ilegible_no_se_usa(self):
        self.escribir_bytes(b"\xff\xfe\x00", os.path.join(self.carpeta, "sal"))
        self.assertIsNone(leer_o_crear_sal(self.carpeta))


class PruebasDeSePuedeGuardar(EnUnaCarpeta):
    def test_una_carpeta_que_existe_y_se_puede_escribir(self):
        self.assertTrue(se_puede_guardar(self.carpeta))

    def test_una_que_no_existe_pero_cuya_carpeta_madre_se_puede_escribir(self):
        self.assertTrue(
            se_puede_guardar(os.path.join(self.carpeta, "no", "existe", "todavia"))
        )

    def test_una_carpeta_que_cuelga_de_un_fichero_no_se_puede(self):
        fichero = os.path.join(self.carpeta, "fichero")
        self.escribir_bytes(b"x", fichero)
        self.assertFalse(se_puede_guardar(os.path.join(fichero, "acupy")))
        self.assertFalse(se_puede_guardar(fichero))

    def test_una_sin_permiso_de_escritura_no_se_puede(self):
        with mock.patch("os.access", return_value=False):
            self.assertFalse(se_puede_guardar(self.carpeta))

    def test_no_crea_nada(self):
        se_puede_guardar(os.path.join(self.carpeta, "nueva"))
        self.assertEqual(os.listdir(self.carpeta), [])


class PruebasDeLaIdaYVueltaDelHistorial(EnUnaCarpeta):
    """Lo que se guarda es lo que se lee: armar → escribir → leer → validar → decidir los débiles."""

    def test_hi1_una_linea_completa_ida_y_vuelta(self):
        intento = tecleada("x = {1: 2}\ny = [3, 4]")
        linea = armar_linea(
            intento,
            huella_de("x = {1: 2}\ny = [3, 4]", "ab" * 16),
            "2026-01-02T12:00:00Z",
        )
        self.assertEqual(escribir_linea(self.ruta, linea), (True, ""))
        lineas, saltadas = leer_historial(self.ruta)
        self.assertEqual(lineas, [linea])
        self.assertEqual(saltadas, 0)
        self.assertIs(validar_linea(lineas[0]), lineas[0])

    def test_hi2_una_linea_incompleta_con_salto_ida_y_vuelta(self):
        intento = tecleada("x = {1: 2}\ny = [3, 4]", "x = ")
        procesar_evento(intento, Evento(ajustes.TECLA_PARA_SALTAR, 5000))
        linea = armar_linea(intento, "0" * 12, "2026-01-02T12:00:00Z")
        escribir_linea(self.ruta, linea)
        lineas, _ = leer_historial(self.ruta)
        self.assertEqual(lineas, [linea])
        self.assertTrue(lineas[0]["incompleto"])
        self.assertEqual(lineas[0]["salto"]["simbolo"], "{")

    def test_hi3_varias_sesiones_seguidas_se_leen_en_el_orden_en_que_se_guardaron(self):
        huellas = []
        for n in range(5):
            linea = armar_linea(
                tecleada("x = {1: 2}\ny = [3, 4]"),
                f"{n:012d}",
                f"2026-01-02T12:3{n}:00Z",
            )
            huellas.append(linea["huella"])
            escribir_linea(self.ruta, linea)
        self.assertEqual([l["huella"] for l in leer_historial(self.ruta)[0]], huellas)

    def test_hi4_lo_leido_decide_los_debiles_con_los_mismos_ajustes_que_lo_guardado(
        self,
    ):
        for _ in range(3):
            intento = tecleada("a @ b @ c @ d")
            intento.aciertos["@"], intento.fallos["@"] = (
                2,
                6,
            )  # 3 líneas x 8 apariciones = 24 ≥ MINIMO_DE_APARICIONES, 75 % de fallos
            escribir_linea(
                self.ruta, armar_linea(intento, "0" * 12, "2026-01-02T11:30:00Z")
            )
        lineas, _ = leer_historial(self.ruta)
        _, debiles = decidir_debiles(lineas)
        self.assertEqual(debiles, {"@"})

    def test_hi5_el_fichero_no_guarda_lo_tecleado(self):
        intento = tecleada("x = {1: 2}\ny = [3, 4]")
        escribir_linea(
            self.ruta, armar_linea(intento, "0" * 12, "2026-01-02T11:30:00Z")
        )
        contenido = self.leer_bytes().decode()
        self.assertNotIn("{1: 2}", contenido)
        self.assertNotIn("y = [3", contenido)


if __name__ == "__main__":
    unittest.main()
