# SPDX-License-Identifier: GPL-3.0-or-later
"""test_ajustes.py · pruebas de ajustes.py: que están todos los ajustes, que solo hay constantes y que cada una lleva su comentario."""

import os
import re
import unittest

import ajustes

RUTA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ajustes.py"
)

# Todos los ajustes, con el valor por defecto de cada ajuste.
LA_TABLA = {
    "VENTANA_DE_APARICIONES": 30,
    "MINIMO_DE_APARICIONES": 15,
    "FALLO_PARA_SER_DEBIL": 10,
    "FALLO_PARA_DEJAR_DE_SERLO": 5,
    "LENTITUD_PARA_SER_DEBIL": 1.5,
    "LENTITUD_PARA_DEJAR_DE_SERLO": 1.3,
    "MINIMO_DE_SIMBOLOS_PARA_LA_MEDIANA": 8,
    "EJERCICIOS_DE_INSISTENCIA": 2,
    "EJERCICIOS_DE_REPASO": 1,
    "NO_REPETIR_LOS_ULTIMOS": 5,
    "RECORTE_DE_PAUSA": 3,
    "ESPERA_PARA_DAR_POR_PERDIDO": 3,
    "INTERVALO_IMPOSIBLE": 5,
    "TOPE_DE_INTERVALO": 60,
    "CARACTERES_POR_PALABRA": 5,
    "LINEAS_MAXIMAS": 6,
    "ANCHO_MAXIMO": 72,
    "CARACTERES_MINIMOS": 15,
    "CARACTERES_MAXIMOS": 240,
    "SIMBOLOS_MINIMOS": 2,
    "SANGRIA": 4,
    "MAXIMO_DE_AVISOS": 10,
    "TAMANO_MAXIMO_DEL_FICHERO": 1048576,
    "COLUMNAS_MINIMAS": 80,
    "ESPERA_DE_LA_SECUENCIA": 50,
    "TECLA_PARA_SALTAR": "ctrl-n",
    "TECLA_PARA_SEGUIR": "\n",
    "TECLA_PARA_SALIR": "q",
    "TECLAS_MUERTAS": {"^", "`", "~"},
    "VERSION_DEL_FORMATO": 1,
    "LARGO_DE_LA_HUELLA": 12,
    "LARGO_DE_LA_SAL": 32,
}


def codigo_sin_el_docstring():
    """El texto de ajustes.py sin el docstring del principio."""
    with open(RUTA, encoding="utf-8") as fichero:
        texto = fichero.read()
    return texto.split('"""', 2)[2]


class PruebasDeLosAjustes(unittest.TestCase):
    def test_estan_todos_los_nombres_de_la_tabla_y_no_hay_otros(self):
        presentes = {nombre for nombre in dir(ajustes) if nombre.isupper()}
        self.assertEqual(presentes, set(LA_TABLA))

    def test_cada_ajuste_vale_lo_que_dice_la_tabla(self):
        for nombre, valor in LA_TABLA.items():
            with self.subTest(nombre):
                self.assertEqual(getattr(ajustes, nombre), valor)

    def test_aj1_solo_hay_constantes(self):
        """AJ1: ni funciones, ni clases, ni importaciones: toda línea es vacía, un comentario o «NOMBRE = valor  # comentario»."""
        for numero, linea in enumerate(codigo_sin_el_docstring().split("\n"), 1):
            with self.subTest(linea=numero):
                limpia = linea.strip()
                if limpia == "" or limpia.startswith("#"):
                    continue
                self.assertRegex(limpia, r"^[A-Z_0-9]+ = ")
                self.assertNotRegex(limpia, r"^(def|class|import|from)\b")

    def test_una_constante_por_linea_y_cada_una_con_su_comentario(self):
        for linea in codigo_sin_el_docstring().split("\n"):
            limpia = linea.strip()
            if re.match(r"^[A-Z_0-9]+ = ", limpia):
                with self.subTest(limpia.split()[0]):
                    self.assertNotIn(";", limpia.split("  # ")[0])
                    self.assertRegex(limpia, r"  # \S")

    def test_cada_ajuste_de_tiempo_dice_su_unidad(self):
        comentarios = {}
        for linea in codigo_sin_el_docstring().split("\n"):
            encontrado = re.match(r"^([A-Z_0-9]+) = .*  # (.*)$", linea.strip())
            if encontrado:
                comentarios[encontrado.group(1)] = encontrado.group(2)
        for nombre, unidad in (
            ("RECORTE_DE_PAUSA", "(s)"),
            ("ESPERA_PARA_DAR_POR_PERDIDO", "(s)"),
            ("TOPE_DE_INTERVALO", "(s)"),
            ("INTERVALO_IMPOSIBLE", "(ms)"),
            ("ESPERA_DE_LA_SECUENCIA", "(ms)"),
            ("FALLO_PARA_SER_DEBIL", "(%)"),
            ("FALLO_PARA_DEJAR_DE_SERLO", "(%)"),
        ):
            with self.subTest(nombre):
                self.assertIn(unidad, comentarios[nombre])

    def test_los_valores_por_defecto_son_coherentes(self):
        """Lo que comprobará comprobar_ajustes al arrancar ya se cumple con los valores de la tabla."""
        self.assertLess(ajustes.FALLO_PARA_DEJAR_DE_SERLO, ajustes.FALLO_PARA_SER_DEBIL)
        self.assertLess(
            ajustes.LENTITUD_PARA_DEJAR_DE_SERLO, ajustes.LENTITUD_PARA_SER_DEBIL
        )
        self.assertLess(ajustes.RECORTE_DE_PAUSA, ajustes.TOPE_DE_INTERVALO)
        self.assertLess(ajustes.ESPERA_PARA_DAR_POR_PERDIDO, ajustes.TOPE_DE_INTERVALO)
        self.assertEqual(
            len(
                {
                    ajustes.TECLA_PARA_SALTAR,
                    ajustes.TECLA_PARA_SEGUIR,
                    ajustes.TECLA_PARA_SALIR,
                }
            ),
            3,
        )

    def test_las_teclas_muertas_son_simbolos_de_un_solo_caracter(self):
        for tecla in ajustes.TECLAS_MUERTAS:
            with self.subTest(tecla):
                self.assertEqual(len(tecla), 1)
                self.assertTrue(
                    tecla.isascii()
                    and tecla.isprintable()
                    and not tecla.isalnum()
                    and tecla != " "
                )

    def test_un_ajuste_que_no_existe_no_se_inventa(self):
        with self.assertRaises(AttributeError):
            ajustes.TECLA_PARA_BORRAR


if __name__ == "__main__":
    unittest.main()
