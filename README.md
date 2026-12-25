# Acupy

Programa de terminal para practicar la mecanografía de **código Python**: entrena los símbolos
(`{ } [ ] ( ) -> == != : ; _ \ | ~ @ …`) que la mecanografía no enseña lo suficiente, para escribir código
sin mirar al teclado.

## Cómo se usa

Necesita Python 3.12 o posterior y una terminal de macOS o Linux con 80 columnas o más; si algo de esto falta,
lo dice y sale con el código 2.

```
git clone https://github.com/JoseGomezFreelance/acupy.git
cd acupy
python3 src/acupy.py
```

Se teclea el ejercicio que sale en pantalla: cada tecla cuenta al pulsarla, y el fallo se ve en el acto. Al
terminarlo se ven la velocidad, la precisión y los símbolos fallados. Los que más se fallan o más se tardan
en pulsar pesan en la elección de los ejercicios siguientes.

| Tecla | Qué hace |
|---|---|
| Intro | al terminar un ejercicio, pasa al siguiente |
| q | al terminar un ejercicio, sale con el resumen de la sesión |
| Ctrl-N | salta el ejercicio |
| Ctrl-C o Ctrl-D | sale en cualquier momento y guarda lo tecleado como incompleto |

Trae ejercicios de ejemplo. Para practicar solo con los tuyos, pon ficheros `.txt` en `data/textos/`: cada uno es
un tema, con ejercicios de 1 a 6 líneas de Python separados por una línea `---`. Los umbrales y las teclas se
cambian en `src/ajustes.py`.

## Qué guarda

Solo escribe en `data/`, dentro de su carpeta, que git ignora, y no se conecta a la red:

- `historial.jsonl`: de cada ejercicio, la fecha y la hora, la velocidad, la precisión y los aciertos, fallos e
  intervalos de cada símbolo. **Nunca guarda lo que has tecleado**, ni el orden de las teclas.
- `sal`: un valor al azar, para que el historial no delate qué ejercicios has hecho.

El historial es un dato personal: no lo compartas.

## Límites conocidos

- El progreso solo se ve en el resumen de la sesión: no se compara con el de las anteriores.
- No avisa de las teclas muertas (`^`, `` ` `` y `~` en muchos teclados), que no escriben nada hasta que se
  pulsa la siguiente.
- Suspenderlo con Ctrl-Z solo se ha probado a mano, y abrir dos copias a la vez, nunca.
- Si se mata con `kill -9`, la terminal puede quedar rara: se arregla con `reset`.

## Desarrollo

El programa se explica en [docs/esquema.md](docs/esquema.md). Las pruebas no tocan tu `data/`, y se lanzan con
`PYTHONPATH=src python3 -m unittest discover -s tests`.

## Licencia

Copyright (C) 2026 José Gómez Freelance (JGF). GPL-3.0-or-later: el texto completo está en
[LICENSE](LICENSE).
