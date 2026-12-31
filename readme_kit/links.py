"""Enlaces del README: lo que un SVG no puede ofrecer y va en Markdown bajo la portada."""

import re
from html import unescape

from .brief import plain, without_code

BARE = re.compile(r"https://[^\s<>\"'`\]]+")
# Destino de [texto](destino), con paréntesis equilibrados hasta un nivel, como los admite Markdown.
TARGET = re.compile(r"\]\(\s*(?:<([^<>\n]+)>|((?:[^\s()<>]|\([^\s()]*\))+))")


def urls(readme):
    text = re.sub(r"`[^`\n]*`", "", without_code(readme))
    found = {first or second for first, second in TARGET.findall(text)}
    found |= {unescape(target) for target in re.findall(r"""href=["']([^"']+)["']""", text)}
    rest = TARGET.sub("] ", re.sub(r"<[^>]*(?:href|src)=[^>]*>", "", text))
    for url in BARE.findall(rest):
        url = url.rstrip(".,;:!?*_")
        while url.endswith(")") and url.count(")") > url.count("("):
            url = url[:-1]
        found.add(url)
    return {url for url in found if url.startswith("https://")}


def anchors(readme):
    """Anclas que GitHub crea para los títulos `#`. Se omiten los emojis con selector de variante, de ancla poco fiable."""
    seen, result = {}, set()
    for heading in re.findall(r"^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$", without_code(readme), re.M):
        slug = re.sub(r"[^\w\- ]", "", plain(heading).lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        if slug and "\ufe0f" not in heading:
            result.add(f"{slug}-{count}" if count else slug)
    return result
