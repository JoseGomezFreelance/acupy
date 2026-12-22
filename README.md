# Acupy

Programa de terminal para practicar la mecanografía de **código Python**: entrena los símbolos
(`{ } [ ] ( ) -> == != : ; _ \ | ~ @ …`) que la mecanografía de texto no enseña, para escribir
código sin mirar al teclado.

**Estado:** la versión 1 funciona. Lo que todavía no hace consta abajo, en «Límites conocidos».

## Cómo empezar

```
git clone https://github.com/JoseGomezFreelance/acupy.git
cd acupy
python3 src/acupy.py
```

Trae sus propios ejercicios de ejemplo. Para practicar con los tuyos, ponlos en `data/textos/`
(ver «Dónde guarda las cosas»).

## Cómo se usa

Se teclea el ejercicio que sale en pantalla: cada tecla cuenta al pulsarla, sin Intro, y el fallo se
ve en el acto. Al terminar se ven la velocidad, la precisión y los símbolos en que se falló;
**Intro** pasa al siguiente ejercicio y **q** sale con el resumen de la sesión. **Ctrl-N** salta el
ejercicio; **Ctrl-C** y **Ctrl-D** salen en cualquier momento (lo tecleado a medias se guarda como
incompleto). La terminal vuelve siempre a como estaba.

Cada sesión pesa en la siguiente: los símbolos en que más se falla o más se tarda (los «débiles»)
cargan la mano en la elección de los ejercicios.

## Qué necesita

Python 3.12, **solo la biblioteca estándar**, sin conexión a la red. Una terminal de Unix (macOS o
Linux) de 80 columnas o más. Sin terminal de verdad (entrada redirigida) sale con el código 2 y sin
tocar nada.

## Dónde guarda las cosas

En `data/`, **dentro de la carpeta del programa**: Acupy no escribe fuera de ella. La carpeta se
crea la primera vez que se guarda algo, y git la ignora.

- `textos/*.txt`: los ejercicios (varios por fichero, separados por una línea `---`; de 1 a 6 líneas
  de Python). El nombre del fichero es el tema. Si ahí no hay ninguno válido, el programa usa los
  `textos/` que trae y lo dice en pantalla.
- `historial.jsonl`: una línea por ejercicio. **Nunca guarda lo que se tecleó**, ni el orden de las
  teclas: solo, por símbolo, aciertos, fallos e intervalos ordenados.
- `sal`: un valor al azar para la huella de cada ejercicio, aparte del historial a propósito.

El historial es un dato personal: no se comparte ni se sube a ningún sitio. Los ajustes (umbrales,
teclas) están en `src/ajustes.py`, una constante por línea.

## Pruebas

```
PYTHONPATH=src python3 -m unittest discover -s tests
```

Se lanzan desde la carpeta del programa. Cada prueba que arranca Acupy lo hace sobre una copia en
una carpeta temporal, con su propio `data/`: ninguna toca el `data/` de quien las lanza. Las que
necesitan una terminal de verdad (las de `tests/test_acupy.py` y `tests/test_acupy_terminal.py`
abren una) se saltan si no la hay.

## Piezas

- `src/acupy.py`: el arranque y el bucle de la sesión.
- `src/acupy_nucleo.py`: las reglas, sin pantalla, teclado, ficheros ni reloj.
- `src/acupy_ficheros.py`: lo que lee y escribe en disco.
- `src/acupy_terminal.py`: el teclado y las pantallas.
- `src/ajustes.py`: todos los números que deciden algo.
- `docs/esquema.md`: el esquema del programa en cuatro vistas.
- `tests/`: las pruebas.
- `textos/`: los ejercicios de ejemplo que trae el programa.

## Límites conocidos

- La pista de la tecla muerta y el subrayado de las teclas muertas en el ejercicio, todavía sin hacer.
- El progreso solo se ve en el resumen de la sesión; no se compara con sesiones anteriores.
- Con menos de 80 columnas o con un Python anterior al 3.12, el programa no arranca: sale con el código 2.
- Ctrl-Z y `fg` funcionan, pero solo se probaron a mano.
- Dos copias del programa a la vez sobre el mismo historial: sin comprobar.
- Cerrar la ventana a la fuerza puede salir con el código 120 en vez del 129, según el sistema; no
  afecta a lo guardado.

**Si una terminal se queda rara** (solo puede pasar si se mata el programa con `kill -9`): `reset`.

## Licencia

Copyright (C) 2026 José Gómez Freelance (JGF).

Software libre bajo la GPL-3.0-or-later: se puede usar, estudiar, modificar y repartir, y quien
reparta una versión, modificada o no, tiene que hacerlo con la misma licencia y con su código
fuente. El texto completo está en `LICENSE`.
