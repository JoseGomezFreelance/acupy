# Acupy · esquema

Cuatro vistas del programa:

1. el recorrido de una sesión;
2. lo que entra y lo que sale: textos, historial y ajustes;
3. el camino de una pulsación;
4. las salidas fuera de lo normal.

**Colores:** azul, disparador · morado, proceso · amarillo (rombo), decisión · turquesa,
resultado · naranja, salida por fallo · verde, final · rojo con borde grueso, punto sin vuelta
atrás · gris (cilindro), fichero · elipse, actor que no controlamos.

**Palabras:** «el estado» es lo que el programa lleva de caja en caja (ajustes, ejercicios,
historial, atributos de la terminal) · un ejercicio son unas líneas de Python que se teclean ·
un símbolo es un carácter de puntuación como `{ } [ ] -> ^` · una tecla muerta es la que no da
su signo hasta la pulsación siguiente.

## Vista 1 · El recorrido de una sesión

De que se arranca a que se sale.

```mermaid
flowchart TD
    R1["R1 · Disparador<br/>quien practica lanza el programa"]:::disparador
    R2["R2 · Comprobar el entorno"]:::proceso
    R3["R3 · Comprobar los ajustes"]:::proceso
    R4["R4 · Cargar los textos"]:::proceso
    R5["R5 · Leer el historial"]:::proceso
    R6["R6 · Instalar las señales y poner<br/>la terminal en modo crudo"]:::proceso
    R6b["R6b · Enseñar los avisos de carga"]:::proceso
    R7["R7 · Decidir los símbolos débiles"]:::proceso
    R8["R8 · Elegir el siguiente ejercicio"]:::proceso
    R9["R9 · Mostrar el ejercicio"]:::proceso
    R10["R10 · Recibir las pulsaciones"]:::proceso
    R11{"R11 · ¿Cómo acabó?"}:::decision
    R12["R12 · Enseñar el resultado"]:::proceso
    R13["R13 · Armar la línea del historial"]:::proceso
    R14["R14 · Escribir la línea"]:::sinvuelta
    R15{"R15 · ¿Seguir?"}:::decision
    R17["R17 · Devolver la terminal"]:::proceso
    R16["R16 · Enseñar el resumen de la sesión"]:::proceso
    R18["R18 · Final<br/>la próxima sesión ya sabrá qué practicar"]:::final

    R1 -->|la orden| R2
    R2 -->|el entorno vale| R3
    R3 -->|ajustes| R4
    R4 -->|ejercicios| R5
    R5 -->|historial| R6
    R6 -->|atributos| R6b
    R6b -->|avisos vistos| R7
    R7 -->|débiles| R8
    R8 -->|el ejercicio elegido| R9
    R9 -->|en pantalla| R10
    R10 -->|la tecleada| R11
    R11 -->|terminada| R12
    R11 -->|saltada| R13
    R11 -->|sin teclear| R8
    R12 -->|terminada + resultado| R13
    R13 -->|la línea| R14
    R14 -->|guardada o motivo| R15
    R15 -->|otro ejercicio| R7
    R15 -->|salir| R17
    R17 -->|terminal devuelta| R16
    R16 -->|el resumen| R18

    classDef disparador fill:#a5d8ff,stroke:#4a9eed,color:#1e1e1e
    classDef proceso fill:#d0bfff,stroke:#8b5cf6,color:#1e1e1e
    classDef decision fill:#fff3bf,stroke:#f59e0b,color:#1e1e1e
    classDef sinvuelta fill:#ffc9c9,stroke:#c92a2a,stroke-width:4px,color:#1e1e1e
    classDef final fill:#b2f2bb,stroke:#22c55e,color:#1e1e1e
```

R10 pasa cada tecla al camino de una pulsación (vista 3). Lo interrumpido sale por la vista 4.

| Caja | Hace | Entra | Sale | Falla |
|---|---|---|---|---|
| R1 | pone Acupy en marcha | la orden `python3 src/acupy.py`, escrita en una terminal | la orden recibida | — |
| R2 | mira que el Python sea el 3.12 o posterior y que haya terminal real, soporte de `termios` y 80 columnas | la orden recibida | el entorno vale | sale por E1 |
| R3 | mira que cada ajuste exista, sea del tipo que toca y no se contradiga con otro | el entorno vale | el estado con los ajustes | sale por E2 |
| R4 | lee los textos de quien practica; si ahí no hay ninguno válido, los de serie; avisa de lo que no vale y de lo repetido | el estado con los ajustes | el estado con los ejercicios válidos y los avisos | sale por E3 si no queda ninguno, ni de serie; un fichero ilegible solo da aviso (E4) |
| R5 | lee las líneas guardadas y salta las rotas | el estado con los ejercicios válidos | el estado con las líneas del historial | un historial roto o sin permiso solo da aviso (E5) |
| R6 | antes guarda los atributos de la terminal; aquí instala las señales y pasa a leer las teclas una a una; desde aquí hasta el final, un solo `try` | el estado con las líneas del historial | el estado con los atributos guardados | un Ctrl-C aquí sale por E6 |
| R6b | si la carga dejó avisos, los enseña (hasta 10) y espera Intro; sin avisos, sigue | el estado con los atributos guardados y los avisos de R4 | el estado, con los avisos ya vistos | — |
| R7 | aplica la ventana, los umbrales y las teclas muertas a las líneas del historial | el estado con los avisos ya vistos, de R6b; o «otro ejercicio» y el estado con una línea más, de R15 | el estado con los símbolos débiles | — |
| R8 | dos de cada tres, el más cargado de débiles; uno de repaso; sin repetir los últimos, hasta donde lo permitan los textos distintos | el estado con los símbolos débiles, de R7; o «saltado» y el estado, de R11 | el ejercicio elegido y el estado | — |
| R9 | lo pinta entero: lo acertado en verde, el que toca en inverso, los fallos marcados (con un símbolo debajo si no hay color) | el ejercicio elegido y el estado | el ejercicio en pantalla, con el cursor en el primer carácter | — |
| R10 | pasa cada tecla al camino de una pulsación (vista 3) hasta que el ejercicio acaba, se salta o se interrumpe; la tecla Ctrl-D la trata aquí, antes del camino | el ejercicio en pantalla y las teclas de quien practica | la orden de recibir una tecla, para B1; la tecleada, para R11 | — |
| R11 | separa el ejercicio terminado, el saltado y el interrumpido, y de cada uno si tiene algo tecleado | la tecleada | la tecleada terminada, saltada o interrumpida (con algo tecleado o sin teclear) | — |
| R12 | dice la velocidad, la precisión, los símbolos en que se falló y las teclas; si al guardar se descubre que no se puede, se repinta con «no se guarda» | la tecleada terminada | la tecleada terminada y su resultado en pantalla | — |
| R13 | pone la huella con sal, los intervalos por símbolo y el dato del salto si lo hay | la tecleada terminada y su resultado, de R12; o la tecleada saltada, de R11; y la sal | la línea del historial | — |
| R14 | añade la línea al final del historial y la fuerza a disco. **Punto sin vuelta atrás:** lo escrito ya no se borra | la línea del historial | «guardada», o el motivo de que no | sin permiso: aviso, sigue sin guardar (E5) |
| R15 | tras un ejercicio terminado espera Intro (siguiente) o `q` (salir); otra tecla se ignora; tras uno saltado pasa directo al siguiente | «guardada», o el motivo de que no | «otro ejercicio» y el estado, o «salir» y el estado | — |
| R17 | el `finally`: ignora las señales y restaura los atributos guardados; es lo primero que ocurre al salir, por cualquier camino | «salir» y el estado con los atributos guardados | la terminal como estaba y el estado con el historial | — |
| R16 | con la terminal ya devuelta, cuenta los ejercicios terminados, los saltados y los símbolos débiles de ese momento | la terminal como estaba y el estado con el historial | el resumen en pantalla | — |
| R18 | deja el historial con una línea más por ejercicio | el resumen en pantalla y el estado con el historial | los símbolos débiles de la próxima sesión, listos para recalcular | — |

## Vista 2 · Lo que entra y lo que sale: textos, historial y ajustes

```mermaid
flowchart LR
    ACT1(["Quien practica<br/>prepara los textos y edita los ajustes<br/>con un editor de texto · no lo controlamos"]):::actor
    TEX[("TEXTOS<br/>data/textos/, los de quien practica")]:::fichero
    TEXS[("TEXTOS DE SERIE<br/>textos/, en la raíz")]:::fichero
    AJU[("AJUSTES<br/>ajustes.py")]:::fichero
    HIS[("HISTORIAL<br/>historial.jsonl")]:::fichero
    SAL[("SAL<br/>valor al azar para la huella")]:::fichero
    P1["P1 · Cargador de textos (R4)"]:::proceso
    P2["P2 · Comprobador de ajustes (R3)"]:::proceso
    P3["P3 · Lector del historial (R5)"]:::proceso
    P4["P4 · Armador de la línea (R13)"]:::proceso
    P5["P5 · Escritor del historial (R14)"]:::sinvuelta
    P6["P6 · Calculador de débiles (R7)"]:::proceso

    ACT1 -->|textos| TEX
    ACT1 -->|constantes| AJU
    TEX -->|texto de ficheros| P1
    TEXS -->|si los suyos no valen| P1
    AJU -->|constantes| P2
    P2 -->|ajustes| P6
    HIS -->|líneas JSON| P3
    P3 -->|líneas leídas| P6
    SAL -->|la sal| P4
    P4 -->|la línea| P5
    P5 -->|se añade| HIS

    classDef actor fill:#ffd8a8,stroke:#f59e0b,color:#1e1e1e
    classDef fichero fill:#e9ecef,stroke:#868e96,color:#1e1e1e
    classDef proceso fill:#d0bfff,stroke:#8b5cf6,color:#1e1e1e
    classDef sinvuelta fill:#ffc9c9,stroke:#c92a2a,stroke-width:4px,color:#1e1e1e
```

**Los ficheros**

- **Textos:** ficheros `.txt` en UTF-8, en `data/textos/`. Cada fichero
  lleva varios ejercicios, separados por una línea `---`, de 1 a 6 líneas de Python cada uno.
- **Textos de serie:** los ejemplos que trae el programa, en `textos/`, en la raíz. Solo se
  leen si los de quien practica no valen.
- **Ajustes:** `ajustes.py`, solo constantes con nombre: umbrales, ventanas, `TECLAS_MUERTAS`,
  `TECLA_PARA_SALTAR`. Los comprueba P2 al arrancar y P6 los usa al decidir los débiles. El
  programa no los escribe nunca: se editan a mano.
- **Historial:** `historial.jsonl`, una línea JSON por ejercicio. Solo se añade. Vive en
  `data/`, la carpeta de datos, dentro de la del programa e ignorada por git.
- **Sal:** un valor al azar para la huella del ejercicio, en `data/sal`, aparte del historial.

| Caja | Hace | Entra | Sale |
|---|---|---|---|
| P1 | convierte los ficheros en ejercicios validados; usa los de serie si los suyos no valen; avisa de lo rechazado y de lo repetido | el texto de los ficheros | los ejercicios válidos y los avisos |
| P2 | comprueba que cada constante de `ajustes.py` exista, sea del tipo que toca y no se contradiga | las constantes de `ajustes.py` | los ajustes comprobados |
| P3 | lee las líneas y salta las rotas | las líneas JSON | las líneas leídas y cuántas se saltaron |
| P4 | pone la huella con sal, los intervalos por símbolo ordenados y el dato del salto | la tecleada, de R13; la sal | la línea del historial |
| P5 | añade la línea al final y la fuerza a disco. **Punto sin vuelta atrás:** lo escrito ya no se borra | la línea del historial | «guardada», o el motivo de que no |
| P6 | aplica ventana, umbrales y teclas muertas; al leer reaplica el recorte, los intervalos imposibles y el fallo del salto | los ajustes, de P2; las líneas leídas, de P3 | la lista de símbolos débiles, para R8 |

**Qué lleva una línea:** versión · fecha y hora (UTC) · huella del ejercicio con sal ·
¿incompleto? · por símbolo: aciertos, fallos, intervalos de menor a mayor, con un tope de 60 s ·
si se saltó: clase del carácter, símbolo, espera sin recortar, ¿fallo previo? · si está completo:
palabras por minuto, precisión y tiempo activo ya calculados.

**Nunca se guarda:** el texto tecleado · el orden de las teclas · las letras, los dígitos y los
espacios (solo los símbolos llevan intervalos) · la sal junto al historial. Así, compartir el
fichero no entrega lo que se tecleó.

## Vista 3 · El camino de una pulsación

Desde que llega una tecla hasta que es acierto, fallo o se ignora.

```mermaid
flowchart TD
    B1["B1 · Disparador<br/>llega una tecla"]:::disparador
    B2["B2 · Leer la tecla"]:::proceso
    B3{"B3 · ¿Es Ctrl-N?"}:::decision
    B4{"B4 · ¿Hay algo tecleado?"}:::decision
    B5{"B5 · ¿Es un carácter de verdad?"}:::decision
    B6["B6 · Anotar el dato del salto"]:::proceso
    B7{"B7 · ¿Es la tecla esperada?"}:::decision
    B8{"B8 · ¿Es un símbolo?"}:::decision
    B9{"B9 · ¿La pausa pasa de 60 s?"}:::decision
    B10a["B10a · Anotar el tope"]:::proceso
    B10b["B10b · Anotar el intervalo"]:::proceso
    B11["B11 · Contar el acierto"]:::proceso
    B12{"B12 · ¿Ya había un fallo<br/>en esta posición?"}:::decision
    B13{"B13 · ¿Era el último carácter?"}:::decision
    B14["B14 · Contar el fallo"]:::proceso
    NADA["Nada que guardar<br/>el salto sin teclear · a R11"]:::resultado
    SALTADA["Saltada<br/>el salto con algo tecleado · a R11"]:::resultado
    IGNORA["Se ignora<br/>Retroceso, flechas, Tab · a B1"]:::resultado
    TERMINADA["Terminada<br/>el ejercicio acabó · a R11"]:::resultado
    SIGUE["Siguiente tecla<br/>el ejercicio sigue · a B1"]:::resultado
    NOSUMA["No se suma otro<br/>un fallo por posición · a B1"]:::resultado
    ESPERA["Fallo contado<br/>el cursor espera · a B1"]:::resultado

    B1 -->|bytes| B2
    B2 -->|evento| B3
    B3 -->|Ctrl-N| B4
    B3 -->|otra tecla| B5
    B4 -->|sí| B6
    B4 -->|no| NADA
    B6 -->|dato| SALTADA
    B5 -->|carácter| B7
    B5 -->|otra cosa| IGNORA
    B7 -->|acierto| B8
    B7 -->|fallo| B12
    B8 -->|símbolo| B9
    B8 -->|no es símbolo| B11
    B9 -->|no pasa| B10b
    B9 -->|pasa| B10a
    B10b -->|intervalo| B11
    B10a -->|tope| B11
    B11 -->|avanzado| B13
    B13 -->|último| TERMINADA
    B13 -->|quedan| SIGUE
    B12 -->|ya lo tenía| NOSUMA
    B12 -->|no lo tenía| B14
    B14 -->|marcada| ESPERA

    classDef disparador fill:#a5d8ff,stroke:#4a9eed,color:#1e1e1e
    classDef proceso fill:#d0bfff,stroke:#8b5cf6,color:#1e1e1e
    classDef decision fill:#fff3bf,stroke:#f59e0b,color:#1e1e1e
    classDef resultado fill:#c3fae8,stroke:#06b6d4,color:#1e1e1e
```

| Caja | Hace | Entra | Sale |
|---|---|---|---|
| B1 | recibe de la terminal los bytes de una pulsación | la orden de recibir teclas, de R10; la pulsación de quien practica | los bytes de una tecla |
| B2 | arma el carácter (UTF-8, flechas, Esc) y anota el instante; el byte de Ctrl-C o la entrada cerrada salen como la señal (130, 129) | los bytes de una tecla | el evento: la tecla y su instante |
| B3 | separa la orden de saltar de las demás teclas | el evento | «Ctrl-N» u «otra tecla», con el evento |
| B4 | mira si en este ejercicio se ha pulsado alguna tecla | «Ctrl-N» y el evento | «sí» o «no» |
| B5 | separa letras, símbolos e Intro de las demás teclas | «otra tecla» y el evento | «carácter» u «otra cosa» |
| B6 | apunta la clase del carácter bajo el cursor, la espera sin recortar y si ya tenía fallo | «sí», el cursor y el instante del último acierto | el dato del salto (el fallo se decide al leer) |
| B7 | compara el carácter con el que toca bajo el cursor | «carácter» y el evento | «acierto» o «fallo» |
| B8 | separa los símbolos de las letras, los dígitos, los espacios y el Intro | «acierto» | «símbolo» o «no es símbolo» |
| B9 | compara lo que tardó con el tope de 60 s | «símbolo», el instante de esta pulsación y el de la anterior | «pasa del tope» o «no pasa» |
| B10a | apunta 60 s: no guarda cuánto duró la pausa | «pasa del tope» | el tope anotado |
| B10b | apunta el intervalo tal cual, sin recortar | «no pasa» | el intervalo anotado |
| B11 | suma el acierto, avanza el cursor y salta la sangría sola | el intervalo anotado, de B10b; el tope anotado, de B10a; o «no es símbolo», de B8 | el cursor avanzado |
| B12 | mira si la posición ya tiene su fallo | «fallo» | «ya lo tenía» o «no lo tenía» |
| B13 | mira si el ejercicio ha acabado | el cursor avanzado | «último» o «quedan» |
| B14 | suma un fallo al símbolo esperado y pinta la posición en rojo; el cursor no avanza | «no lo tenía» | la posición marcada |

Los siete resultados (turquesa) no cambian nada más que lo que dice su nombre.

**Tecla muerta** (`` ^ ` ~ ´ ¨ ``; afecta a B2, B7, B9 y B11). Sola no manda nada: el signo
llega con la pulsación siguiente (Intro, Retroceso, otra tecla, Ctrl-N), antes que ella, a 0 o
1 ms. El espacio que la completa no se entrega: hay que pulsar otro si el ejercicio pide un
espacio.

**Ctrl-N** (afecta a B3, B4 y B6). Si hay un signo muerto pendiente, llega antes que el
Ctrl-N y se procesa antes. B6 guarda el dato, no el veredicto: el fallo se decide al **leer** el
historial, con tres condiciones a la vez: es un símbolo, la espera pasa de
`ESPERA_PARA_DAR_POR_PERDIDO` y la posición no tenía ya un fallo.

**Pausa larga** (afecta a B9, B10a y B10b). Al guardar, el intervalo tiene un tope de 60 s.
Al leer el historial, `RECORTE_DE_PAUSA` (3 s) lo recorta para medir los tiempos por símbolo, e
`INTERVALO_IMPOSIBLE` (5 ms) descarta todo intervalo tan corto, que llegó a la vez que un signo
muerto.

## Vista 4 · Las salidas fuera de lo normal

Por dónde sale cada una y cómo queda la terminal.

```mermaid
flowchart LR
    Y0(["Sistema operativo<br/>quien cierra la ventana<br/>envían señales · no los controlamos"]):::actor
    Y1["Y1 · Disparador<br/>llega una señal, o Ctrl-D,<br/>en pleno ejercicio"]:::disparador
    Y2{"Y2 · ¿Hay algo tecleado?"}:::decision
    Y3["Y3 · Guardar lo tecleado<br/>como incompleto"]:::sinvuelta
    Y4["Y4 · Devolver la terminal"]:::proceso
    Y5{"Y5 · ¿Sigue la terminal ahí?"}:::decision
    Y6["Y6 · Enseñar el resumen"]:::proceso
    Y7["Y7 · Salir con su código<br/>130 por Ctrl-C, 143 por kill"]:::fallo
    Y8["Y8 · Salir en silencio<br/>código 129"]:::fallo

    Y0 -->|señal| Y1
    Y1 -->|salir| Y2
    Y2 -->|sí| Y3
    Y2 -->|no| Y4
    Y3 -->|guardada| Y4
    Y4 -->|resultado| Y5
    Y5 -->|sigue| Y6
    Y5 -->|se cerró| Y8
    Y6 -->|resumen| Y7

    classDef actor fill:#ffd8a8,stroke:#f59e0b,color:#1e1e1e
    classDef disparador fill:#a5d8ff,stroke:#4a9eed,color:#1e1e1e
    classDef proceso fill:#d0bfff,stroke:#8b5cf6,color:#1e1e1e
    classDef decision fill:#fff3bf,stroke:#f59e0b,color:#1e1e1e
    classDef sinvuelta fill:#ffc9c9,stroke:#c92a2a,stroke-width:4px,color:#1e1e1e
    classDef fallo fill:#ffe8cc,stroke:#f76707,color:#1e1e1e
```

```mermaid
flowchart LR
    R2["R2"]:::proceso -.-> E1["E1 · Python antiguo o sin terminal real<br/>código 2"]:::fallo
    R3["R3"]:::proceso -.-> E2["E2 · Ajustes que no valen<br/>código 2"]:::fallo
    R4["R4"]:::proceso -.-> E3["E3 · Ningún ejercicio válido<br/>código 1"]:::fallo
    R4 -.-> E4["E4 · Fichero de textos que no se entiende<br/>sigue con los demás"]:::fallo
    R5["R5"]:::proceso -.-> E5["E5 · Historial que no se lee<br/>o no se escribe · sigue"]:::fallo
    R14["R14"]:::sinvuelta -.-> E5
    R2a["R2 a R6"]:::proceso -.-> E6["E6 · Ctrl-C antes de empezar<br/>código 130"]:::fallo
    Y9["Y9 · kill -9<br/>la única salida que no se puede atrapar"]:::fallo
    Y10["Y10 · Ctrl-Z<br/>suspender no es salir"]:::fallo

    classDef proceso fill:#d0bfff,stroke:#8b5cf6,color:#1e1e1e
    classDef sinvuelta fill:#ffc9c9,stroke:#c92a2a,stroke-width:4px,color:#1e1e1e
    classDef fallo fill:#ffe8cc,stroke:#f76707,color:#1e1e1e
```

| Caja | Hace | Entra | Sale | Destino |
|---|---|---|---|---|
| Y1 | convierte la señal o la tecla en una salida ordenada | la señal (Ctrl-C, `kill`, ventana cerrada) o la tecla Ctrl-D, que no es una señal | la orden de salir con su código | — |
| Y2 | mira si el ejercicio en curso tiene alguna tecla pulsada | la orden de salir con su código | «sí» o «no» | — |
| Y3 | añade la línea incompleta, sin fallo de «no salía». **Punto sin vuelta atrás:** lo escrito ya no se borra | «sí» y lo tecleado | la línea guardada | — |
| Y4 | restaura los atributos guardados, ignorando las señales mientras limpia (es R17) | «no», de Y2; o la línea guardada, de Y3; y los atributos guardados | «devuelta», o «no hay terminal que devolver» | — |
| Y5 | mira si se pudo devolver la terminal | «devuelta», o «no hay terminal que devolver» | «sigue» o «se cerró» | — |
| Y6 | cuenta los ejercicios terminados y los saltados | «sigue» | el resumen en pantalla | — |
| Y7 | termina el programa | el resumen en pantalla | el código: 130 por Ctrl-C, 143 por `kill` | la terminal queda exactamente como estaba |
| Y8 | termina sin imprimir nada | «se cerró» | el código 129 | no hay terminal que devolver |
| Y9 | nada: el sistema mata el programa | la orden `kill -9` | ningún aviso | nada se guarda; la terminal queda en modo crudo y se arregla escribiendo `reset` (límite declarado) |
| Y10 | devuelve la terminal antes de dormirse | la tecla Ctrl-Z | la terminal normal mientras duerme | `fg` reanuda: vuelve al modo crudo y sigue el ejercicio; nada se guarda |
| E1 | avisa en una línea de qué hacer | la orden recibida, con un Python anterior al 3.12, sin terminal real, sin `termios` o con menos de 80 columnas; viene de R2 | el aviso impreso | termina con el código 2; no toca ni el historial ni la terminal |
| E2 | avisa de qué ajuste falla y qué se esperaba | un ajuste que falta, del tipo equivocado o incoherente: un «dejar de serlo» no menor que el «ser», un tope de 60 s o más, una ventana de 0; viene de R3 | el aviso impreso | termina con el código 2; la terminal sin tocar |
| E3 | explica dónde van los textos y cómo prepararlos, y debajo enseña por qué no valía cada ejercicio (hasta 10 y «y N más») | cero ejercicios válidos en la carpeta de textos y tampoco en los de serie; viene de R4 | la explicación impresa y los avisos | termina con el código 1; la terminal sin tocar |
| E4 | avisa de fichero, ejercicio y motivo; salta lo que no vale; un repetido avisa «ya está en `<fichero>`» | un fichero vacío, ilegible, con ejercicios que no cumplen o repetidos; viene de R4 | los avisos (hasta 10, en la pantalla de R6b) y los ejercicios que sí valían | el programa sigue con los demás; la terminal sin tocar |
| E5 | avisa; salta las líneas rotas; practica sin guardar si no hay permiso | líneas rotas, o una carpeta sin permiso de escritura; viene de R5 y R14 | el aviso impreso | el programa sigue; lo que no se pudo guardar se pierde |
| E6 | imprime una línea, «Interrumpido antes de empezar.»; la terminal no se había tocado | Ctrl-C mientras se comprueba, se cargan los textos o se instalan las señales; viene de R2 a R6 | la línea impresa | termina con el código 130, sin traza |
