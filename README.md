# Animated README Kit — NodoSapien

<!-- animated-readme:start -->
<picture>
  <source media="(max-width: 600px)" srcset="./assets/readme/hero-mobile.svg" />
  <img src="./assets/readme/hero.svg" width="100%" alt="Animated README Kit: Le pasas un repositorio de GitHub y devuelve su README con escenas en SVG animado." />
</picture>

<p align="center"><a href="#ejemplos">Ejemplos</a> · <a href="#uso">Uso</a> · <a href="#qué-escenas-usar">Qué escenas usar</a> · <a href="#límites">Límites</a></p>
<!-- animated-readme:end -->

Le pasas un repositorio de GitHub y devuelve su README con escenas en SVG animado: portada, flujo, cifras y una demostración. Se adapta al tema claro u oscuro y al teléfono.

**La IA escribe el guion y dibuja una ilustración para cada proyecto.** El código comprueba las citas y las cifras, valida el SVG, compone las escenas y las inserta en el README.

Las escenas de esta página se generaron con el propio kit, con `--into .`. Su [guion](briefs/Jrgil20__animated-readme-kit.json) pasa los mismos controles que cualquier otro. La CI falla si una de sus citas desaparece de este texto o si los archivos no salen iguales del código actual.

## Ejemplos

[**mus3o**](https://github.com/Jrgil20/mus3o), un museo 3D hecho con tus apuntes:

![Portada animada de mus3o](./examples/mus3o/hero.svg)

[**edge-clean-copilot**](https://github.com/Jrgil20/edge-clean-copilot), que corrige código TypeScript:

![Portada animada de Edge Clean Copilot](./examples/edge-clean-copilot/hero.svg)

Hay siete más, con lo que se decidió en cada uno, en [la carpeta de ejemplos](examples/README.md).

## Qué escenas usar

El README lleva **la portada y hasta tres escenas**. Más que eso satura.

| Escena | Cuándo | Ejemplo |
|---|---|---|
| `hero` | Siempre | [mus3o](examples/mus3o/hero.svg) |
| `flow` | Siempre que el proyecto tenga pasos: explica cómo funciona | [mus3o](examples/mus3o/flow.svg) |
| `metrics` | Si hay cifras con fuente: explica qué consigue | [mus3o](examples/mus3o/metrics.svg) |
| **Una demostración:** | | |
| `code` | Transforma código o texto | [edge-clean-copilot](examples/edge-clean-copilot/code.svg) |
| `terminal` | Se usa por consola | [edge-clean-copilot](examples/edge-clean-copilot/terminal.svg) |
| `tour` | Es visual y su README aún no enseña capturas. Si ya están, basta con ellas | [mus3o](examples/mus3o/tour.svg) |
| **Opcionales:** | | |
| `limits` | Usarlo sin conocer sus límites es un riesgo | [edge-clean-copilot](examples/edge-clean-copilot/limits.svg) |
| `history` | Solo si la pides con `--scenes`: para un informe o una retrospectiva. No explica el proyecto | [mus3o](examples/mus3o/history.svg) |

El kit aplica esta regla solo y rechaza un README con más de cuatro escenas o con dos demostraciones. Para elegir tú: `--scenes flow,metrics,tour`. Para ver todas en `out/`, sin modificar tu clon: `--scenes all`. Los enlaces (`links`) van en Markdown bajo la portada y no cuentan.

### En qué sección van

Arriba queda solo la portada. Las demás van bajo el título de la sección que explican: el guion la elige en `places`, con el título tal como está en el README.

```json
"places": {"flow": "Cómo funciona", "terminal": "Por comando"}
```

Si el guion no dice nada, el código usa la sección de donde salen más citas de esa escena; si salen de la introducción, queda junto a la portada. Para moverla, cambia `places`: si la mueves a mano, la próxima actualización la devuelve a su sitio. Si renombras una sección que aparece en `places`, la actualización falla y te dice cuáles hay.

### Para qué es la portada

No es lo mismo la portada de un repositorio que una tarjeta en un perfil. El guion lo dice en `cover.for`, y la IA que escribe y dibuja lo recibe como contexto.

| `for` | Dónde va | Nombre | Descripción | Dibujo |
|---|---|---|---|---|
| `repo`, por defecto | Sola, bajo el título del README | 44 px | 19 px | 110 % |
| `grid` | Junto a otras, como en un perfil | 28 px | 17 px | 100 % |

```bash
python -m readme_kit usuario/repo --for grid --out tarjeta   # `hero-mobile.svg` es la tarjeta
```

Para ajustar un tamaño, añade a `cover` solo lo que cambia: `title` (20 a 56 px; si no cabe, se reduce), `text` (14 a 22 px) o `art` (70 a 115 %).

```json
"cover": {"for": "repo", "title": 50}
```

En un proyecto que ya usa el kit, edita `assets/readme/source/brief.json` y ejecuta `python -m readme_kit --refresh ruta/al/clon`. No gasta IA.

### Dos idiomas

Cada imagen puede llevar los textos en español y en inglés, y el navegador de quien mira elige. Se añaden en `translations`:

```json
"translations": {"en": {"tagline": "What it does", "badge": "Status", "flow": [{"title": "Step", "detail": "What happens"}]}}
```

- Usa `<switch>` y `systemLanguage`, que son parte de SVG: no hay JavaScript ni servidor.
- Quien entiende español lo ve en español. Si no, en inglés. Con otro idioma, o en un navegador que no lo admita, queda el del README.
- Probado en Chrome y Firefox. En Safari no se ha probado. Las versiones de Chrome anteriores a 2026 [no pasan el idioma a las imágenes](https://github.com/chromium/chromium/commit/f8298eed05ce8c4a933fdd5d8deb9c475139ee03) y muestran el del README.
- La traducción debe estar completa y llevar las mismas cifras que el original. El kit no juzga si está bien escrita.
- Solo cambia la imagen: el resto del README y las leyendas de `tour` siguen en su idioma.

## Cómo funciona

<!-- animated-readme:start flow -->
<picture>
  <source media="(max-width: 600px)" srcset="./assets/readme/flow-mobile.svg" />
  <img src="./assets/readme/flow.svg" width="100%" alt="Leer → Guion → Ilustración → Controles → README" />
</picture>
<!-- animated-readme:end flow -->

| Paso | Quién | Qué hace |
|---|---|---|
| 1. Leer | Código | Clona el repositorio, o lee tu copia si usas `--into`, y reúne README, lenguajes y rutas de imágenes. No ejecuta nada de él |
| 2. Guion | IA | Elige escenas y textos. Cada afirmación lleva su archivo y su cita |
| 3. Ilustración | IA | Dibuja una escena animada propia del proyecto |
| 4. Controles | Código | Comprueba citas, cifras y SVG: rechaza citas que no existen, cifras sin fuente y SVG inseguro. Con la IA conectada, le devuelve los errores para que corrija, hasta 4 intentos |
| 5. README | Código | Pone la portada arriba y cada escena en la sección que explica, entre marcas, y deja intacto el resto |

## Uso

### Con un agente

Abre este repositorio con tu agente y pídele: «Sigue `SKILL.md` con `usuario/repo`». El agente es la IA; no hace falta clave.

### Por comando

<!-- animated-readme:start terminal -->
<picture>
  <source media="(max-width: 600px)" srcset="./assets/readme/terminal-mobile.svg" />
  <img src="./assets/readme/terminal.svg" width="100%" alt="Terminal: pip install -r requirements.txt ; export AI_COMMAND=&quot;mi-programa-de-ia&quot; ; python -m readme_kit usuario/repo --preview ; python -m readme_kit usuario/repo --into ../mi-clon" />
</picture>
<!-- animated-readme:end terminal -->

Requiere Python 3.12+, `git` y Pillow. `--preview` necesita además Chrome o Chromium.

```bash
pip install -r requirements.txt

# Opción A: cualquier programa que lea el pedido por stdin y responda por stdout
export AI_COMMAND="mi-programa-de-ia"

# Opción B: una API compatible con OpenAI
export AI_BASE_URL="https://servidor/v1" AI_MODEL="modelo" AI_API_KEY="…"

python -m readme_kit usuario/repo                       # deja el resultado en out/
python -m readme_kit usuario/repo --preview             # además, capturas para revisar
python -m readme_kit usuario/repo --into ../mi-clon     # escribe en tu clon, sin commit
```

| Opción | Efecto |
|---|---|
| `--refresh CARPETA` | Redibuja sin IA las escenas de un clon que ya las tiene |
| `--workflow` | Imprime la acción semanal, fijada a esta versión del kit |
| `--scenes` | Elige las escenas y su orden; `all` las genera todas como muestrario |
| `--redo` | Pide a la IA otro guion y otra ilustración |
| `--for` | Para qué es la portada: `repo` o `grid` |
| `--no-ai` | Borrador sin IA, con fondo de plantilla |
| `--out` | Cambia la carpeta de salida |
| `--briefs` | Cambia la carpeta de guiones e ilustraciones |

El guion y la ilustración quedan en `briefs/`. Puedes editarlos y volver a correr el comando sin gastar IA.

## Mantenerlo al día

`--into` guarda el guion y la ilustración en `assets/readme/source/` del proyecto. Con eso, la GitHub Action [`Jrgil20/animated-readme-kit`](https://github.com/Jrgil20/animated-readme-kit/blob/main/action.yml) redibuja las escenas cada semana, sin IA ni servicios externos, y las deja en tu propio repositorio. Crea el workflow completo desde la carpeta del kit:

```bash
python -m readme_kit --workflow > ../mi-clon/.github/workflows/readme-animado.yml
```

Si ya tienes un workflow, añade este paso después de `actions/checkout` con `fetch-depth: 0`. La acción redibuja, pero no hace commit; para guardar los cambios, copia el último paso de [la plantilla](templates/readme-animado.yml).

```yaml
- uses: Jrgil20/animated-readme-kit@618a6ea46bac60eb760f5a469b3fa07b8b603291
```

En `assets/readme/` el kit solo reemplaza o borra lo que él mismo escribió. Si encuentra una imagen ajena o editada a mano, se detiene sin tocar nada. El guion y el dibujo de `source/` sí son tuyos para editar: `--refresh` los usa.

También sirve de alarma: si tu README deja de decir algo que una escena afirma, la acción falla y te dice qué frase cambió.

## Límites

- Trabaja con README en Markdown, y los textos fijos de las escenas están en español e inglés.
- La acción semanal no se ha probado todavía en un proyecto real, solo en la CI de este repositorio.
- GitHub muestra los SVG como imágenes: no hay clics, enlaces ni JavaScript dentro de ellos. Por eso los enlaces van debajo de la portada.
- El control de citas prueba que la frase existe y que la cifra está en ella. No prueba que el resumen sea fiel ni que el README diga la verdad: revísalo.
- Las escenas usan las fuentes de cada equipo, así que el texto varía un poco entre sistemas.
- Quien tenga activada la reducción de movimiento ve la versión fija.
- Los ejemplos los hizo un agente con `SKILL.md`. Las opciones A y B tienen pruebas automáticas con una IA simulada; falta probarlas con un modelo real.

## Desarrollo

```bash
python -m unittest discover -s tests
```

## Referencias

No es el primer proyecto que une IA y README animado: [Jano](https://github.com/illien-dev/jano) lo hace también. Este se centra en citas literales comprobadas por código y en actualizarse sin IA. Varias ideas vienen de proyectos de [awesome-readme](https://github.com/matiassingers/awesome-readme). [`REFERENCIAS.md`](REFERENCIAS.md) dice qué se tomó de cada uno y qué se descartó.

## Licencia

[Apache 2.0](LICENSE) · © 2026-2027 Jesus Rodolfo Gil Farias (NodoSapien). Puedes usarlo y modificarlo. Si distribuyes una versión tuya, conserva la licencia y el archivo [`NOTICE`](NOTICE), e indica en los archivos qué cambiaste. Las capturas y los nombres de los ejemplos pertenecen a sus proyectos.
