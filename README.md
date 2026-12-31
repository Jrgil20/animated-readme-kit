# Animated README Kit — NodoSapien

Le pasas un repositorio de GitHub y devuelve su README con escenas en SVG animado: portada, flujo, cifras y una demostración. Se adapta al tema claro u oscuro y al teléfono.

**La IA escribe el guion y dibuja una ilustración para cada proyecto.** El código comprueba las citas y las cifras, valida el SVG, compone las escenas y las inserta en el README.

## Ejemplos

### [mus3o](https://github.com/Jrgil20/mus3o)

![Portada animada de mus3o](./examples/mus3o/hero.svg)

![Flujo de mus3o](./examples/mus3o/flow.svg)

![Cifras de mus3o](./examples/mus3o/metrics.svg)

### [edge-clean-copilot](https://github.com/Jrgil20/edge-clean-copilot)

![Portada animada de Edge Clean Copilot](./examples/edge-clean-copilot/hero.svg)

![Flujo de Edge Clean Copilot](./examples/edge-clean-copilot/flow.svg)

![Cifras de Edge Clean Copilot](./examples/edge-clean-copilot/metrics.svg)

![Código antes y después en Edge Clean Copilot](./examples/edge-clean-copilot/code.svg)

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

El kit aplica esta regla solo. Para decidir tú: `--scenes flow,metrics,tour`. Los enlaces (`links`) van en Markdown bajo la portada y no cuentan.

## Cómo funciona

| Paso | Quién | Qué hace |
|---|---|---|
| 1. Leer | Código | Clona el repositorio y reúne README, lenguajes e imágenes. No ejecuta nada de él |
| 2. Guion | IA | Elige escenas y textos. Cada afirmación lleva su archivo y su cita |
| 3. Ilustración | IA | Dibuja una escena animada propia del proyecto |
| 4. Controles | Código | Rechaza citas que no existen, cifras sin fuente y SVG inseguro. Con la IA conectada, le devuelve los errores para que corrija, hasta 4 intentos |
| 5. README | Código | Inserta las escenas entre dos marcas y deja intacto el resto |

## Uso

### Con un agente

Abre este repositorio con tu agente y pídele: «Sigue `SKILL.md` con `dueño/repo`». El agente es la IA; no hace falta clave.

### Por comando

Requiere Python 3.12+, `git` y Pillow.

```bash
pip install -r requirements.txt

# Opción A: cualquier programa que lea el pedido por stdin y responda por stdout
export AI_COMMAND="mi-programa-de-ia"

# Opción B: una API compatible con OpenAI
export AI_BASE_URL="https://servidor/v1" AI_MODEL="modelo" AI_API_KEY="…"

python -m readme_kit dueño/repo                       # deja el resultado en out/
python -m readme_kit dueño/repo --preview             # además, capturas para revisar
python -m readme_kit dueño/repo --into ../mi-clon     # escribe en tu clon, sin commit
```

| Opción | Efecto |
|---|---|
| `--refresh CARPETA` | Redibuja sin IA las escenas de un clon que ya las tiene |
| `--scenes` | Elige las escenas y su orden; `all` las genera todas |
| `--redo` | Pide a la IA otro guion y otra ilustración |
| `--no-ai` | Borrador sin IA, con fondo de plantilla |
| `--out` | Cambia la carpeta de salida |
| `--briefs` | Cambia la carpeta de guiones e ilustraciones |

El guion y la ilustración quedan en `briefs/`. Puedes editarlos y volver a correr el comando sin gastar IA.

## Mantenerlo al día

`--into` guarda el guion y la ilustración en `assets/readme/source/` del proyecto. Con eso, una acción semanal redibuja las escenas sin IA y las deja en tu propio repositorio, sin servicios externos. Copia [`templates/readme-animado.yml`](templates/readme-animado.yml) en `.github/workflows/`.

También sirve de alarma: si tu README deja de decir algo que una escena afirma, la acción falla y te dice qué frase cambió.

Mientras este repositorio sea privado, solo podrán usar la acción los repositorios a los que NodoSapien les dé acceso.

## Límites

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

Varias ideas vienen de proyectos de [awesome-readme](https://github.com/matiassingers/awesome-readme). [`REFERENCIAS.md`](REFERENCIAS.md) dice qué se tomó de cada uno y qué se descartó.

## Licencia

MIT. Las capturas y los nombres de los ejemplos pertenecen a sus proyectos.
