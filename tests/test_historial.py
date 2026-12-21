# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas de lo que sale de teclear un ejercicio: el resultado, la huella, la línea del historial y el resumen.

Sin pantalla, sin teclado, sin ficheros y sin reloj: se construye un Intento con eventos que llevan su instante, como llegarían de la terminal."""

import hashlib
import json
import unittest

import ajustes
from acupy_nucleo import (
    Ejercicio,
    Evento,
    Sesion,
    armar_linea,
    calcular_resultado,
    como_acabo,
    decidir_debiles,
    huella_de,
    nuevo_intento,
    observaciones_de,
    procesar_evento,
    resumir_sesion,
    validar_linea,
)

TEXTO = "x = {1: 2}"  # 10 caracteres tecleables
DOS_LINEAS = "x = {1: 2}\ny = [3, 4]"  # 21 con el Intro


def teclear(intento, texto, desde=0, paso=200):
    """Pulsa cada carácter de `texto`, uno cada `paso` ms desde `desde`; devuelve el instante de la pulsación siguiente."""
    instante = desde
    for caracter in texto:
        procesar_evento(intento, Evento(caracter, instante))
        instante += paso
    return instante


class PruebasDeComoAcabo(unittest.TestCase):
    def test_terminado(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        teclear(intento, TEXTO)
        self.assertEqual(como_acabo(intento), "terminado")

    def test_saltado_con_algo_tecleado(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        teclear(intento, "x =")
        procesar_evento(intento, Evento(ajustes.TECLA_PARA_SALTAR, 5000))
        self.assertEqual(como_acabo(intento), "saltado con algo")

    def test_saltado_sin_teclear(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        procesar_evento(intento, Evento(ajustes.TECLA_PARA_SALTAR, 0))
        self.assertEqual(como_acabo(intento), "saltado sin teclear")

    def test_interrumpido_con_algo_tecleado_ni_terminado_ni_saltado(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        teclear(intento, "x =")
        self.assertEqual(como_acabo(intento), "interrumpido con algo")

    def test_interrumpido_sin_teclear(self):
        self.assertEqual(
            como_acabo(nuevo_intento(Ejercicio(TEXTO, "t"))), "interrumpido sin teclear"
        )

    def test_un_fallo_cuenta_como_algo_tecleado(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        teclear(intento, "Z")
        self.assertEqual(como_acabo(intento), "interrumpido con algo")


class PruebasDelResultado(unittest.TestCase):
    def test_velocidad_precision_y_tiempo_activo_de_un_ejercicio_sin_fallos(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        teclear(intento, TEXTO)  # 10 pulsaciones, 9 intervalos de 0,2 s = 1,8 s
        resultado = calcular_resultado(intento)
        self.assertAlmostEqual(resultado["activo"], 1.8)
        self.assertAlmostEqual(
            resultado["ppm"], (10 / ajustes.CARACTERES_POR_PALABRA) / (1.8 / 60)
        )
        self.assertEqual(resultado["precision"], 1.0)

    def test_un_fallo_baja_la_precision_y_suma_su_tiempo_pero_no_acierta_nada_mas(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        instante = teclear(intento, "Z")
        teclear(
            intento, TEXTO, desde=instante
        )  # 11 pulsaciones, 10 intervalos de 0,2 s = 2 s
        resultado = calcular_resultado(intento)
        self.assertAlmostEqual(resultado["activo"], 2.0)
        self.assertAlmostEqual(resultado["ppm"], 60.0)
        self.assertAlmostEqual(resultado["precision"], 0.9)

    def test_varios_fallos_en_la_misma_posicion_son_un_solo_fallo(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        instante = teclear(intento, "ZZZ")
        teclear(intento, TEXTO, desde=instante)
        self.assertAlmostEqual(calcular_resultado(intento)["precision"], 0.9)

    def test_una_pausa_larga_vale_solo_el_recorte(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        instante = teclear(intento, "x = {")  # 4 intervalos de 0,2 s
        teclear(intento, "1: 2}", desde=instante + 600000)  # diez minutos de pausa
        resultado = calcular_resultado(intento)
        self.assertAlmostEqual(resultado["activo"], 0.2 * 8 + ajustes.RECORTE_DE_PAUSA)

    def test_con_tiempo_activo_cero_la_velocidad_es_cero_y_no_divide(self):
        intento = nuevo_intento(Ejercicio("x", "t"))
        teclear(intento, "x")
        resultado = calcular_resultado(intento)
        self.assertEqual(resultado["activo"], 0)
        self.assertEqual(resultado["ppm"], 0.0)

    def test_el_resultado_trae_exactamente_estas_tres_claves(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        teclear(intento, TEXTO)
        self.assertEqual(
            set(calcular_resultado(intento)), {"ppm", "precision", "activo"}
        )

    def test_la_sangria_no_cuenta_como_caracteres_acertados(self):
        intento = nuevo_intento(Ejercicio("def f(a):\n    return a[0]", "t"))
        teclear(intento, "def f(a):\nreturn a[0]")  # la sangría no se teclea
        self.assertTrue(intento.terminado)
        self.assertEqual(calcular_resultado(intento)["precision"], 1.0)


class PruebasDeLaHuella(unittest.TestCase):
    SAL = "0123456789abcdef0123456789abcdef"

    def test_es_el_sha256_de_la_sal_un_salto_de_linea_y_el_texto_recortado(self):
        esperada = hashlib.sha256(
            (self.SAL + "\n" + TEXTO).encode("utf-8")
        ).hexdigest()[: ajustes.LARGO_DE_LA_HUELLA]
        self.assertEqual(huella_de(TEXTO, self.SAL), esperada)

    def test_son_hexadecimales_y_del_largo_de_los_ajustes(self):
        huella = huella_de(TEXTO, self.SAL)
        self.assertEqual(len(huella), ajustes.LARGO_DE_LA_HUELLA)
        self.assertTrue(all(c in "0123456789abcdef" for c in huella))

    def test_la_misma_sal_y_el_mismo_ejercicio_dan_la_misma_huella(self):
        self.assertEqual(huella_de(TEXTO, self.SAL), huella_de(TEXTO, self.SAL))

    def test_otra_sal_da_otra_huella_y_otro_ejercicio_tambien(self):
        self.assertNotEqual(huella_de(TEXTO, self.SAL), huella_de(TEXTO, "f" * 32))
        self.assertNotEqual(huella_de(TEXTO, self.SAL), huella_de(DOS_LINEAS, self.SAL))

    def test_sin_la_sal_la_huella_no_se_puede_comprobar_contra_un_catalogo(self):
        sin_sal = hashlib.sha256(TEXTO.encode("utf-8")).hexdigest()[
            : ajustes.LARGO_DE_LA_HUELLA
        ]
        self.assertNotEqual(huella_de(TEXTO, self.SAL), sin_sal)


class PruebasDeArmarLaLinea(unittest.TestCase):
    FECHA = "2026-01-02T12:00:00Z"
    HUELLA = "09243c1076c4"

    def terminado(self):
        intento = nuevo_intento(Ejercicio(DOS_LINEAS, "t"))
        instante = teclear(intento, "x = ")
        instante = teclear(
            intento, "Z", desde=instante
        )  # un fallo en un símbolo: la «{»
        teclear(intento, "{1: 2}\ny = [3, 4]", desde=instante)
        return intento

    def test_una_linea_completa_lleva_sus_campos_y_la_valida_validar_linea(self):
        linea = armar_linea(self.terminado(), self.HUELLA, self.FECHA)
        self.assertEqual(linea["version"], ajustes.VERSION_DEL_FORMATO)
        self.assertEqual(linea["fecha"], self.FECHA)
        self.assertEqual(linea["huella"], self.HUELLA)
        self.assertEqual(linea["caracteres"], 21)
        self.assertNotIn("incompleto", linea)
        for campo in ("ppm", "precision", "activo"):
            self.assertIn(campo, linea)
        self.assertEqual(linea["precision"], round(20 / 21, 3))
        self.assertIs(validar_linea(linea), linea)

    def test_por_simbolo_aciertos_fallos_e_intervalos_ordenados(self):
        linea = armar_linea(self.terminado(), self.HUELLA, self.FECHA)
        llave = linea["simbolos"]["{"]
        self.assertEqual((llave["aciertos"], llave["fallos"]), (1, 1))
        for datos in linea["simbolos"].values():
            self.assertEqual(datos["intervalos"], sorted(datos["intervalos"]))
        self.assertEqual(set(linea["simbolos"]), {"=", "{", ":", "}", "[", ",", "]"})

    def test_una_linea_incompleta_dice_que_lo_es_y_no_lleva_velocidad_ni_precision_ni_tiempo(
        self,
    ):
        intento = nuevo_intento(Ejercicio(DOS_LINEAS, "t"))
        teclear(intento, "x = {1")
        linea = armar_linea(intento, self.HUELLA, self.FECHA)
        self.assertIs(linea["incompleto"], True)
        for campo in ("ppm", "precision", "activo", "salto"):
            self.assertNotIn(campo, linea)
        self.assertIs(validar_linea(linea), linea)

    def test_un_salto_con_algo_tecleado_lleva_el_dato_salto(self):
        intento = nuevo_intento(Ejercicio(DOS_LINEAS, "t"))
        instante = teclear(intento, "x = ")
        procesar_evento(intento, Evento(ajustes.TECLA_PARA_SALTAR, instante + 5000))
        linea = armar_linea(intento, self.HUELLA, self.FECHA)
        self.assertEqual(
            linea["salto"],
            {"clase": "simbolo", "simbolo": "{", "espera": 5.2, "fallo_previo": False},
        )
        self.assertIs(validar_linea(linea), linea)

    def test_sin_ctrl_n_no_hay_dato_salto(self):
        self.assertNotIn(
            "salto", armar_linea(self.terminado(), self.HUELLA, self.FECHA)
        )

    def test_los_intervalos_salen_ordenados_y_con_el_tope(self):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        teclear(intento, "x = {")
        intento.intervalos["{"] = [300, 100, 70000, 200]
        linea = armar_linea(intento, self.HUELLA, self.FECHA)
        self.assertEqual(
            linea["simbolos"]["{"]["intervalos"],
            [100, 200, 300, ajustes.TOPE_DE_INTERVALO * 1000],
        )

    def test_dos_tecleadas_con_los_mismos_intervalos_en_distinto_orden_dejan_la_misma_linea_byte_a_byte(
        self,
    ):
        a, b = (
            nuevo_intento(Ejercicio(TEXTO, "t")),
            nuevo_intento(Ejercicio(TEXTO, "t")),
        )
        for intento, orden in ((a, [100, 300, 200]), (b, [300, 200, 100])):
            teclear(intento, "x = {")
            intento.intervalos["{"] = orden
        self.assertEqual(
            json.dumps(armar_linea(a, self.HUELLA, self.FECHA)),
            json.dumps(armar_linea(b, self.HUELLA, self.FECHA)),
        )

    def test_nunca_lleva_el_texto_tecleado_ni_letras_ni_digitos_ni_espacios(self):
        linea = armar_linea(self.terminado(), self.HUELLA, self.FECHA)
        texto = json.dumps(linea)
        self.assertNotIn("{1: 2}", texto)
        self.assertNotIn("y = [3", texto)
        for simbolo in linea["simbolos"]:
            self.assertFalse(simbolo.isalnum() or simbolo.isspace(), simbolo)

    def test_un_simbolo_con_fallos_y_sin_ningun_acierto_lleva_la_lista_de_intervalos_vacia(
        self,
    ):
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        teclear(intento, "x = ")
        teclear(intento, "Z", desde=1000)  # falla la «{»
        linea = armar_linea(intento, self.HUELLA, self.FECHA)
        self.assertEqual(
            linea["simbolos"]["{"], {"aciertos": 0, "fallos": 1, "intervalos": []}
        )

    def test_los_campos_van_en_el_orden_de_3_4(self):
        self.assertEqual(
            list(armar_linea(self.terminado(), self.HUELLA, self.FECHA)),
            [
                "version",
                "fecha",
                "huella",
                "caracteres",
                "ppm",
                "precision",
                "activo",
                "simbolos",
            ],
        )

    def test_se_puede_serializar_a_una_sola_linea_de_json_y_volver_igual(self):
        linea = armar_linea(self.terminado(), self.HUELLA, self.FECHA)
        serializada = json.dumps(linea, separators=(",", ":"))
        self.assertNotIn("\n", serializada)
        self.assertEqual(json.loads(serializada), linea)

    def test_los_ajustes_de_hoy_se_reaplican_al_leer_no_al_guardar(self):
        """El tope de 60 s se aplica al guardar; el recorte de 3 s, al leer: la línea guarda el intervalo sin recortar."""
        intento = nuevo_intento(Ejercicio(TEXTO, "t"))
        teclear(intento, "x = ")
        intento.intervalos["{"] = [10000]
        linea = armar_linea(intento, self.HUELLA, self.FECHA)
        self.assertEqual(linea["simbolos"]["{"]["intervalos"], [10000])
        self.assertEqual(
            observaciones_de(linea)["{"]["tiempos"], [ajustes.RECORTE_DE_PAUSA * 1000]
        )


class PruebasDelResumen(unittest.TestCase):
    def sesion(self, ppm=(), precisiones=(), terminados=0, saltados=0):
        sesion = Sesion()
        sesion.ppm, sesion.precisiones = list(ppm), list(precisiones)
        sesion.terminados, sesion.saltados = terminados, saltados
        return sesion

    def test_sin_ningun_ejercicio_terminado_las_medias_son_none_y_no_dividen(self):
        resumen = resumir_sesion(self.sesion(saltados=2), set(), [])
        self.assertEqual((resumen["terminados"], resumen["saltados"]), (0, 2))
        self.assertIsNone(resumen["ppm"])
        self.assertIsNone(resumen["precision"])

    def test_las_medias_son_de_los_terminados(self):
        resumen = resumir_sesion(
            self.sesion([30.0, 50.0], [0.9, 1.0], terminados=2), set(), []
        )
        self.assertEqual(resumen["ppm"], 40.0)
        self.assertAlmostEqual(resumen["precision"], 0.95)

    def test_los_debiles_salen_ordenados(self):
        self.assertEqual(
            resumir_sesion(self.sesion(), {"{", "(", "@"}, [])["debiles"],
            ["(", "@", "{"],
        )

    def test_sin_textos_son_los_debiles_que_ningun_ejercicio_tiene(self):
        ejercicios = [Ejercicio("x = {1: 2}", "t"), Ejercicio("y = [3, 4]", "t")]
        resumen = resumir_sesion(self.sesion(), {"{", "@", "~"}, ejercicios)
        self.assertEqual(resumen["debiles"], ["@", "{", "~"])
        self.assertEqual(resumen["sin_textos"], ["@", "~"])

    def test_sin_debiles_todo_vacio(self):
        resumen = resumir_sesion(self.sesion(), set(), [Ejercicio(TEXTO, "t")])
        self.assertEqual((resumen["debiles"], resumen["sin_textos"]), ([], []))

    def test_las_claves_son_las_de_3_2(self):
        self.assertEqual(
            set(resumir_sesion(self.sesion(), set(), [])),
            {"terminados", "saltados", "ppm", "precision", "debiles", "sin_textos"},
        )


class PruebasDeLaIdaYVueltaDeLaLineaConLosDebiles(unittest.TestCase):
    """Lo que se arma se lee: una línea armada pasa por JSON y por validar_linea y decide los débiles igual que la original."""

    def test_una_linea_armada_alimenta_decidir_debiles_tras_pasar_por_json(self):
        intento = nuevo_intento(Ejercicio("a @ b @ c @ d", "t"))
        instante = 0
        for _ in range(8):  # varios ejercicios iguales: muchos fallos en la «@»
            instante = teclear(intento, "Z", desde=instante)
        intento.fallos["@"] = 20
        intento.aciertos["@"] = 5
        linea = armar_linea(intento, "0" * 12, "2026-01-02T11:00:00Z")
        leida = validar_linea(json.loads(json.dumps(linea, separators=(",", ":"))))
        self.assertEqual(leida, linea)
        _, debiles = decidir_debiles([leida])
        self.assertEqual(debiles, {"@"})


if __name__ == "__main__":
    unittest.main()
