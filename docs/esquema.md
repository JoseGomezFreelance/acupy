# Acupy · esquema

**Palabras:**

- **La tecleada:** todo lo que se pulsa en un ejercicio.
- **Un símbolo:** un carácter de puntuación, como `{`, `]` o `^`.
- **Los débiles:** los símbolos en que más se falla o más se tarda.

**Colores:** azul, disparador; morado, proceso; amarillo en rombo, decisión; turquesa, resultado; naranja,
salida por fallo; verde, final; rojo de borde grueso, punto sin vuelta atrás. Un cilindro gris es un fichero;
una elipse, un actor que no controlamos.

## Vista 1 · El recorrido de una sesión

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

Las teclas que recibe R10 siguen la vista 3. Lo que se interrumpe o falla sale por la vista 4.

| Caja | Lo que el dibujo no dice |
|---|---|
| R4 | Si no vale ninguno de los textos de quien practica, usa los de serie. Nunca los mezcla. |
| R6 | Antes guarda los atributos de la terminal, para poder devolverla como estaba. |
| R6b | Enseña hasta 10 avisos y espera un Intro. Si no hay ninguno, sigue. |
| R7 | Los umbrales están en `src/ajustes.py`. |
| R8 | De cada tres ejercicios, dos son de los más cargados de débiles y uno es de repaso. No repite los últimos mientras haya otros. |
| R14 | Añade la línea al final y la fuerza a disco: lo escrito ya no se borra. |
| R15 | Solo pregunta tras un ejercicio terminado: Intro sigue y `q` sale. Tras uno saltado, pasa al siguiente. |
| R17 | Es lo primero que ocurre al salir, por cualquier camino, y mientras tanto ignora las señales. |

## Vista 2 · Lo que entra y lo que sale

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

- **Los ajustes** se editan a mano: el programa nunca los escribe.
- **La huella** es un resumen del ejercicio calculado con la sal, que vive en otro fichero: sin ella no se puede
  comprobar de qué ejercicio es.
- **Nunca se guarda** el texto tecleado ni el orden de las teclas. De las letras, los dígitos y los espacios no
  queda ningún intervalo.

**Cada línea del historial** lleva la versión del formato, la fecha y la hora en UTC, la huella y el largo del
ejercicio. Además:

- de cada símbolo, los aciertos, los fallos y los intervalos, de menor a mayor y con un tope de 60 segundos;
- si el ejercicio se terminó, la velocidad, la precisión y el tiempo activo; si no, que está incompleto;
- si se saltó, qué tocaba, cuánto se esperó, con el mismo tope, y si ya tenía un fallo. De una letra o un dígito
  solo se guarda que lo era.

## Vista 3 · El camino de una pulsación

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

| Caja | Lo que el dibujo no dice |
|---|---|
| B2 | Anota el instante de la pulsación. Ctrl-C y la entrada cerrada salen por la vista 4. |
| B5 | Lo es cualquier carácter imprimible, y también el Intro. |
| B10a | Apunta 60 segundos, y no cuánto duró la pausa. |
| B11 | Suma el acierto, avanza el cursor y salta sola la sangría. |
| B14 | Solo suma si se esperaba un símbolo. El cursor no avanza. |

**Las teclas muertas** (`` ^ ` ~ ´ ¨ `` en muchos teclados) no mandan nada solas: su signo llega con la
pulsación siguiente, justo antes que ella. El espacio que lo completa no se entrega, así que hay que pulsar otro
si el ejercicio lo pide.

**Un salto con Ctrl-N** guarda los datos, no el veredicto. Al leer el historial cuenta como fallo si se cumplen
tres condiciones: tocaba un símbolo, la espera pasó de `ESPERA_PARA_DAR_POR_PERDIDO` y la posición no tenía ya un
fallo.

**Los intervalos** se corrigen al leer el historial: `RECORTE_DE_PAUSA` los recorta para medir los tiempos, e
`INTERVALO_IMPOSIBLE` descarta los tan cortos que solo pueden venir de una tecla muerta.

## Vista 4 · Las salidas fuera de lo normal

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

| Caja | Lo que el dibujo no dice |
|---|---|
| Y8 | Según el sistema, el código puede ser el 120. Lo guardado no cambia. |
| Y9 | No se guarda nada, y la terminal se queda en modo crudo: se arregla escribiendo `reset`. |
| Y10 | Devuelve la terminal antes de dormirse. Con `fg`, el ejercicio sigue donde estaba. |
| E1 | También sale por aquí si la terminal tiene menos de 80 columnas o no admite `termios`. |
| E2 | Dice qué ajuste falla y qué se esperaba de él. |
| E3 | Tampoco valen los de serie. Explica cómo prepararlos y por qué no valía cada uno. |
| E4 | Avisa del fichero, el ejercicio y el motivo, también si está repetido. |
| E5 | Salta las líneas rotas. Sin permiso para escribir, deja practicar sin guardar. |
| E6 | Escribe «Interrumpido antes de empezar.» |

E1, E2, E3 y E6 salen sin haber tocado la terminal.
