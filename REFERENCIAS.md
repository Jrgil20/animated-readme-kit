# Referencias

Las mejoras de tema, código, límites y enlaces salen de estudiar la lista [awesome-readme](https://github.com/matiassingers/awesome-readme/tree/49fcdc2e30d9224fca37a03dc30f00c2fa1c3a0c), de Matias Singers y colaboradores (CC0). Se leyeron los README de los 121 proyectos de sus secciones de ejemplos, herramientas y creación de GIF que enlazan a un repositorio de GitHub.

De estos proyectos se tomaron **ideas, no código ni imágenes**. Cada enlace apunta a la versión estudiada.

| En el kit | Idea tomada de | Qué se ve allí | Qué cambia aquí |
|---|---|---|---|
| Tema claro y oscuro en un solo SVG | [teles/array-mixer](https://github.com/teles/array-mixer/blob/987f25954d6362c8502cc01b75672dc9ad86196a/.readme/images/mixing.svg) (MIT), [aregtech/areg-sdk](https://github.com/aregtech/areg-sdk/blob/544a9c0730ed9069475af9989bd57b0c054ab07f/docs/img/areg-nebula.svg) (Apache-2.0) | `prefers-color-scheme` dentro del SVG | Los colores oscuros quedan como respaldo y la pareja clara se genera sola |
| `code`: antes y después | [teles/array-mixer](https://github.com/teles/array-mixer/blob/987f25954d6362c8502cc01b75672dc9ad86196a/README.md) (MIT), [kopach/karma-sabarivka-reporter](https://github.com/kopach/karma-sabarivka-reporter/blob/6fb805a9f27e3a15027e01a4fa56a80542d55ee2/README.md) (MIT) | Animaciones hechas con la salida real de la biblioteca; capturas de antes y después | Los dos fragmentos deben existir tal cual en el repositorio |
| `limits`: lo que conviene saber antes | [gofiber/fiber](https://github.com/gofiber/fiber/blob/b47a26f521d91166c80b31171cedcceb0b73e484/README.md) (MIT), [ryanoasis/nerd-fonts](https://github.com/ryanoasis/nerd-fonts/blob/adbd16ab7ca911eaca7ce3b0f2b7994207c7ecae/readme.md) | Secciones «Limitations» e «Important Notices» | Cada límite lleva su cita |
| `links`: enlaces bajo la portada | [hmpl-language/hmpl](https://github.com/hmpl-language/hmpl/blob/6d384c9f6d3b2aea570455a9fd71fc5efd66ab36/README.md) (MIT), [zenml-io/zenml](https://github.com/zenml-io/zenml/blob/f5c887998de2b426c875f6d47d70e18a084c76b4/README.md) (Apache-2.0) | Fila corta de enlaces en la cabecera | Se rechazan los destinos que no estén en el README |
| Portada que abre la web | [amplication/amplication](https://github.com/amplication/amplication/blob/7656495d27f0dceff89657590c3f14149e45c7a6/README.md), [Abblix/Oidc.Server](https://github.com/Abblix/Oidc.Server/blob/8655f0ab64d127f138a614ede456fc5e4b249dfc/README.md) | Logotipo o banner enlazado al sitio | Solo si el primer enlace es una web |

## Lo que se descartó

- **Muros de insignias.** [standard-readme](https://github.com/RichardLitt/standard-readme/tree/5d18ad4) también lo desaconseja.
- **Imágenes servidas por terceros.** Si el servicio cae, la portada desaparece. Aquí todo queda en el repositorio.
- **Grabaciones de terminal.** La de [release-it](https://github.com/release-it/release-it) pesa 37 KB y la de [amazing-github-template](https://github.com/dec0dOS/amazing-github-template), 164 KB. La terminal del kit ronda los 5 KB y se lee aunque no se anime.
- **Índice propio.** GitHub ya ofrece uno en cada README.

## Perfiles de GitHub

También se revisaron siete proyectos pensados para perfiles. De tres salió una idea que sirve a un proyecto; otra vez, idea y no código.

| En el kit | Idea tomada de | Qué se ve allí | Qué cambia aquí |
|---|---|---|---|
| `history`: commits como torres | [lowlighter/metrics](https://github.com/lowlighter/metrics/blob/366f8b9dfe3a59656c67d5dcad9950f59c9bc96d/source/plugins/isocalendar/README.md) (MIT) | Calendario isométrico de los commits de una persona | Cuenta la historia de un proyecto: solo periodos con actividad, a escala y con el pico señalado |
| La bola que recorre las torres | [Platane/snk](https://github.com/Platane/snk/tree/a041d6c27ba561a39f5be9c26a784812765e434b) (sin licencia visible) | Una serpiente que se mueve por las contribuciones reales | Avanza en orden cronológico y construye cada torre al llegar |
| Actualización semanal guardada en el repositorio | [lowlighter/metrics](https://github.com/lowlighter/metrics/tree/366f8b9dfe3a59656c67d5dcad9950f59c9bc96d) (MIT), [anuraghazra/github-readme-stats](https://github.com/anuraghazra/github-readme-stats/blob/d650a91e4535387e8d9c67a90e8dbaa557d29ed4/readme.md) (MIT) y [DenverCoder1/github-readme-streak-stats](https://github.com/DenverCoder1/github-readme-streak-stats/blob/646e839390647438131ee92754e182d1a026a339/README.md) (MIT) | GitHub Actions genera el SVG y lo deja en el repositorio | Además vuelve a comprobar las citas y falla si el README ya no las dice |

[awesome-github-profile-readme](https://github.com/abhisheknaiidu/awesome-github-profile-readme/tree/a2f2de46099a6d503d9240d8f90b4f504755b27f) (CC0), [Awesome-Profile-README-templates](https://github.com/kautukkundan/Awesome-Profile-README-templates/tree/72a8f8ed3dca4829ec77c0eb0afa04d70b5e441f) y [awesome-readme-tools](https://github.com/dhyeythumar/awesome-readme-tools/tree/60b426cf472d2752b1d309a1a4c15f6f09c7d6ea) (CC0) son listas y plantillas de perfiles: no se tomó nada de ellas.

Se descartó la racha de días seguidos: premia la constancia de una persona y no dice nada de un proyecto.

## De la misma casa

La paleta oscura, los acentos y los tres fondos `orbita`, `senal` y `blueprint` vienen de [NodoSapien/linkedin-banner-kit](https://github.com/NodoSapien/linkedin-banner-kit/tree/c35ca495a263dfcb5f220e25102041f87ae076a7), del mismo dueño.

## Proyectos parecidos

Se buscaron después de escribir el kit y no se tomó nada de ellos. Conviene conocerlos:

- [illien-dev/jano](https://github.com/illien-dev/jano/tree/eda29900eb1571ce21920ccf3cfe6e164dfcc3cf) (MIT): el más cercano. Un agente escribe el README y dibuja SVG animados en claro y oscuro.
- [flyl1u/Readme-Banner](https://github.com/flyl1u/Readme-Banner/tree/116fd8d3d2320f1251d61365afec245a98feea25) (MIT): portada SVG fija, con título a la izquierda y diagrama a la derecha.
- [BeatAPI/readme-refiner](https://github.com/BeatAPI/readme-refiner/tree/65e8b2b14b2d05d9e539a6a7e2ceb752fc45ae5a) (MIT): rehace el README y contrasta sus afirmaciones con los archivos. Portada fija.
