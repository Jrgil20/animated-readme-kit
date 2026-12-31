# Dibuja la ilustración animada del repositorio

Devuelve **solo un SVG**. Va en la portada, a la derecha del título, sobre un fondo casi negro (`#08090c`).

## Qué dibujar

Una escena que cuente **lo que hace este proyecto en particular**. Si la misma imagen sirviera para otro repositorio, no vale. Piensa primero en la transformación que hace el proyecto (qué entra, qué cambia, qué sale) y muévela.

Evita lo genérico: cerebros, robots con antena, engranajes, cohetes, circuitos y nubes de puntos. Un personaje solo si es del proyecto.

## Cómo dibujarlo

- Trazo y geometría limpios, con profundidad: dos o tres planos, no iconos sueltos.
- Colores: el acento del guion (`blue #4c8dff`, `cyan #22d3ee`, `violet #a78bfa`, `amber #f0a44b`, `green #3ecf8e`), blanco `#f2f5f9`, grises `#98a2b3` y `#475063`, y como mucho un color más.
- Sin rectángulo de fondo: la escena flota sobre la portada. Deja 8 px libres en los bordes.
- Movimiento lento y continuo, de 3 a 12 segundos, que se repita sin salto. Un solo gesto principal; el resto acompaña.
- **El estado sin animar debe verse completo y bien compuesto.** Hay visores que no animan.
- Texto: ninguno, o trazos que lo sugieran.

## Reglas técnicas, comprobadas automáticamente

- Raíz: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 270">`.
- Hasta 40 KB. Al menos una animación infinita, con CSS `@keyframes` o SMIL.
- Todos los ids, clases y `@keyframes` empiezan por `art-`. Los selectores CSS también.
- Si animas `transform` con CSS, pon el `transform` fijo en un `<g>` exterior y anima el interior.
- Sin scripts, imágenes, `foreignObject`, fuentes, filtros ni enlaces externos. `href` y `url()` solo a ids propios.
