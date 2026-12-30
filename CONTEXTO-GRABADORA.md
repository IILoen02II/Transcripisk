# Transcriptor "Grabadora de cinta": contexto para Claude Code

## Qué es
Una app de escritorio en Python que transcribe en vivo mis reuniones de Zoom y Google Meet. Yo soy Jeremy. El proyecto ya existe en esta carpeta. Lo que falta es ponerle esta interfaz y mostrar quién habla.

## Archivos de referencia
- `grabadora-referencia.html`: el diseño exacto y funcionando con texto de ejemplo. Es la fuente de verdad para medidas, colores, dibujo del casete y animaciones. Es HTML solo como guía.
- `grabadora-captura.png`: cómo se ve grabando.

## Antes de programar
1. Lee el proyecto y dime qué motor de transcripción, qué captura de audio y qué librería de interfaz usa.
2. No reescribas ni cambies el motor de transcripción si ya funciona. Conecta la interfaz a lo que hay.
3. Si no hay interfaz, o la que hay no permite este diseño, propón PySide6 (Qt) y espera mi visto bueno.
4. Muéstrame un plan corto antes de tocar archivos.

## Interfaz
Ventana de 960 x 680 con un solo aparato: casete a la izquierda, pantalla de texto a la derecha y tres teclas abajo. No agregues más botones, menús ni paneles en la ventana.

### Estados

| Estado | Luz | Tecla 1 | Carretes y cinta | Cabezal | Tecla hundida |
|---|---|---|---|---|---|
| Listo | apagada | Grabar | quietos | abajo | ninguna |
| Grabando | `#ff5a2a` | Pausar | girando | arriba | ninguna |
| En pausa | `#ffc477` | Seguir | quietos | abajo | tecla 1 |
| Detenido | apagada | Grabar | quietos | abajo | Detener |

- La app abre en "Listo", con el texto "Pulsa Grabar para empezar a transcribir."
- Detener está desactivada en Listo y Detenido. Guardar está desactivada en Listo.
- Al guardar, la tecla dice "Guardado" durante 2 segundos.
- El contador muestra el tiempo grabado (mm:ss) y no avanza en pausa.
- Si pulso Grabar o cierro la ventana con una transcripción sin guardar, pregúntame antes de borrarla.

### Animación de la cinta
- Los carretes giran solo en "Grabando": una vuelta cada 3 segundos, en 16 pasos, sentido antihorario.
- Al pausar se quedan en el ángulo en que estaban y al seguir continúan desde ahí.
- La cinta pasa del carrete izquierdo al derecho según el tiempo grabado: el radio izquierdo baja de 31 a 16 y el derecho sube de 16 a 31. En la referencia tarda 150 segundos. En la app usa 60 minutos y deja ese valor como constante.
- La animación no debe trabar la transcripción ni al revés: audio y transcripción van fuera del hilo de la interfaz.

### Colores
| Uso | Color |
|---|---|
| Fondo | `#16282b` |
| Cuerpo, borde claro, borde oscuro | `#3b6a6a`, `#649990`, `#264a4c` |
| Pantalla y su texto | `#b7c79b`, `#1c2a17` |
| Tecla principal: cara, brillo, sombra | `#e2703a`, `#f3a57c`, `#a94a1d` |
| Teclas claras: cara, brillo, sombra | `#d9dcc8`, `#f7f8ee`, `#9ca189` |

Fuentes: Silkscreen (estado, contador, teclas) y Share Tech Mono (transcripción), ambas de Google Fonts. Inclúyelas como archivos dentro del proyecto para que funcione sin internet. Bordes rectos, sin esquinas redondeadas ni degradados.

## Quién habla
Cada intervención lleva encima el nombre y la hora:
- **Yo:** siempre "Jeremy", etiqueta oscura (`#1c2a17` con texto `#d3dfbb`).
- **Los demás:** su nombre completo, por ejemplo "Ana Torres Rojas", etiqueta clara (`#d3dfbb` con texto `#1c2a17`).
- Si la misma persona sigue hablando, continúa su bloque en vez de repetir el nombre.

### Cómo separarlos
1. Captura dos fuentes por separado: el micrófono es Jeremy y el audio del sistema (lo que suena de Zoom o Meet) son los demás. En Windows eso es WASAPI loopback. No las mezcles antes de transcribir.
2. El audio del sistema llega con todas las voces juntas y sin nombres. Sepáralas por voz (diarización) y llámalas "Participante 1", "Participante 2", etc.
3. Al hacer clic en el nombre de un participante puedo escribir su nombre completo, y cambia en todas sus intervenciones, anteriores y nuevas.
4. Obtener el nombre automáticamente desde Zoom o Meet es una segunda etapa. Investiga primero qué opciones reales hay y cuéntamelas con sus límites. Nunca inventes ni adivines un nombre: ante la duda, deja "Participante N".
5. Si uso parlantes, mi micrófono puede captar a los demás y salir como "Jeremy". Evita esos duplicados o avísame de que use audífonos.

## Guardar
Un archivo de texto UTF-8 con fecha y hora en el nombre. Una intervención por bloque:

```
[00:12] Ana Torres Rojas: Sí, te escucho. Terminé la pantalla de inicio.
[00:21] Jeremy: Perfecto. ¿Cuándo crees que puedas mandarla?
```

Si el proyecto ya guarda en otro formato, mantenlo y agrega nombre y hora.

## Orden de trabajo
1. Interfaz con texto de ejemplo, igual a la referencia y con los cuatro estados.
2. Conectar la transcripción real a la interfaz.
3. Separar Jeremy (micrófono) de los demás (audio del sistema).
4. Separar a los participantes entre sí y poder renombrarlos.
5. Investigar los nombres automáticos.

Al terminar cada paso, ejecuta la app, comprueba que funciona y espera a que yo la pruebe.

## Está listo cuando
- Al lado de la referencia, la ventana se ve igual.
- La cinta gira solo mientras graba.
- En una llamada de prueba de Zoom y otra de Meet, lo que digo sale como "Jeremy" y lo que dicen los demás nunca sale con mi nombre.
- Una grabación de una hora no se congela ni pierde texto.
