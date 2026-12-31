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
