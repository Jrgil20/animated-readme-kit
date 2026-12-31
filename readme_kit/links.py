"""Enlaces del README: lo que un SVG no puede ofrecer y va en Markdown bajo la portada."""

import re

from .brief import plain, without_code

URL = re.compile(r"https://[^\s<>\"')\]]+")


def urls(readme):
    return {found.rstrip(".,;:") for found in URL.findall(readme)}


def anchors(readme):
    """Anclas que GitHub crea para los títulos `#`. Se omiten los emojis con selector de variante, de ancla poco fiable."""
    seen, result = {}, set()
    for heading in re.findall(r"^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$", without_code(readme), re.M):
        text = plain(heading).lower()
        slug = re.sub(r"[^\w\- ]", "", text).replace(" ", "-") if text == plain(heading).strip().lower() else ""
        # `plain` recorta el espacio que deja un emoji inicial, pero GitHub lo convierte en guion.
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        if slug and "\ufe0f" not in heading:
            result.add(f"{slug}-{count}" if count else slug)
    return result
