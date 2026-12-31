# Dibuja la ilustración animada del repositorio

Devuelve **solo un SVG**. Va en la portada, a la derecha del título (debajo, en el teléfono y en las tarjetas), sobre un fondo casi negro (`#08090c`) o blanco, según el tema de quien mira.

**Piensa antes para qué es la imagen**: `cover.for` en el guion, `repo` si no aparece. Decide cuánto detalle cabe:

- `repo`: portada del README de su propio repositorio. Va sola, a todo el ancho; el dibujo se ve a unos 350 px, y a unos 290 en el teléfono. Admite una escena con dos o tres planos.
- `grid`: tarjeta entre otras de distintos proyectos, como en un perfil. El dibujo se ve a unos 280 px y compite con sus vecinas: una sola idea, pocas piezas y grandes, sin detalles finos.

## Qué dibujar

Una escena que cuente **lo que hace este proyecto en particular**. Si la misma imagen sirviera para otro repositorio, no vale. Piensa primero en la transformación que hace el proyecto (qué entra, qué cambia, qué sale) y muévela.

La vara es la portada de mus3o (`briefs/Jrgil20__mus3o.svg`; mírala si puedes). Funciona por cuatro razones:

1. **Cuenta el proyecto sin leer nada:** una hoja de apuntes, un camino y tres salas de museo.
2. **Usa objetos del producto real**, sacados de sus capturas: salas, pedestales y su guía Aris.
3. **Tiene volumen:** misma perspectiva en todo, tres caras por cuerpo con tres tonos y un orden claro de atrás hacia delante.
4. **Una diagonal guía la vista** desde lo que entra hasta lo que sale.

Copia ese nivel, no su escena: la isometría y las salas son de mus3o.

Evita lo genérico: cerebros, robots con antena, engranajes, cohetes, circuitos y nubes de puntos. Un personaje solo si es del proyecto.

## Cómo dibujarlo

- Trazo y geometría limpios, con profundidad: dos o tres planos, no iconos sueltos.
- Colores: el acento del guion (`blue #4c8dff`, `cyan #22d3ee`, `violet #a78bfa`, `amber #f0a44b`, `green #3ecf8e`), blanco `#f2f5f9`, grises `#98a2b3` y `#475063`, y como mucho un color más.
- Sin rectángulo de fondo: la escena flota sobre la portada. Deja 8 px libres en los bordes.
- Debe leerse sobre los dos fondos: dibuja cuerpos con relleno propio, más claros que `#475063` si son grandes para que no se fundan con el fondo oscuro, y evita líneas blancas sueltas. Si una pieza lo necesita, cambia su color con `@media (prefers-color-scheme:light){.art-…{}}`.
- Movimiento lento y continuo, de 3 a 12 segundos, que se repita sin salto. Un solo gesto principal; el resto acompaña.
- **El estado sin animar debe verse completo y bien compuesto.** Hay visores que no animan.
- Texto: ninguno, o trazos que lo sugieran.

## Reglas técnicas, comprobadas automáticamente

- Raíz: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 270">`.
- Hasta 40 KB. Al menos una animación infinita, siempre con CSS `@keyframes`. Nada de `<animate>`: no se detiene cuando alguien pide menos movimiento.
- Todos los ids, clases y `@keyframes` empiezan por `art-`. Los selectores CSS también.
- Si animas `transform` con CSS, pon el `transform` fijo en un `<g>` exterior y anima el interior.
- Sin scripts, imágenes, `foreignObject`, fuentes, filtros ni enlaces externos. `href` y `url()` solo a ids propios.
