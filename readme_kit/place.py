"""En qué sección del README va cada escena: la que dice el guion o, si no dice nada, la de sus citas."""

import re

from .brief import plain
from .collect import markdown_lines, without_block
from .evidence import matched

TOP = "hero"  # valor de `places` para dejar una escena junto a la portada
HEADING = re.compile(r"(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")


def sections(readme):
    """(título, fin de su línea, fin de la sección) de cada título `#`. El principal, si abre el README, no cuenta."""
    found, at, comment = [], 0, False
    for line, code in markdown_lines(readme):
        heading = None if code or comment else HEADING.match(line.rstrip("\r\n"))
        if heading:
            found.append((len(heading[1]), plain(heading[2]), at, at + len(line)))
        if not code:
            for mark in re.findall(r"<!--|-->", line):
                comment = mark == "<!--"
        at += len(line)
    stops = [start for _, _, start, _ in found[1:]] + [len(readme)]
    result = [(title, end, stop) for (_, title, _, end), stop in zip(found, stops)]
    return result[1:] if found and found[0][0] == 1 else result


def named(readme, title):
    """Posición de la sección con ese título, o el motivo por el que no sirve."""
    titles = [name.casefold() for name, _, _ in sections(readme)]
    wanted = plain(re.sub(r"^#{1,6}\s+", "", title)).casefold()
    if titles.count(wanted) == 1:
        return titles.index(wanted), None
    return None, "hay varias secciones con ese título" if wanted in titles else "el README no tiene esa sección"


def quotes(value):
    """Las citas de una escena, con su archivo."""
    if isinstance(value, dict):
        if isinstance(value.get("quote"), str):
            yield value.get("file"), value["quote"]
        for child in value.values():
            yield from quotes(child)
    elif isinstance(value, list):
        for child in value:
            yield from quotes(child)


def places(brief, repo, scenes):
    """{escena: posición de su sección}. Las que no aparecen van junto a la portada."""
    readme, chosen, result = without_block(repo.readme), brief.get("places", {}), {}
    parts = sections(readme)
    for scene in scenes:
        if scene == TOP or chosen.get(scene) == TOP:
            continue
        if scene in chosen:
            spot = named(readme, chosen[scene])[0]
        else:
            own = [quote for file, quote in quotes(brief.get(scene)) if file == repo.readme_name]
            votes = [sum(matched(readme[end:stop], quote) is not None for quote in own) for _, end, stop in parts]
            intro = sum(matched(readme[: parts[0][1]] if parts else readme, quote) is not None for quote in own)
            spot = votes.index(max(votes)) if votes and max(votes) >= max(intro, 1) else None
        if spot is not None:
            result[scene] = spot
    return result
