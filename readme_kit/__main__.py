"""python -m readme_kit usuario/repositorio"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import generate
from .assemble import write
from .brief import MOST_SCENES, SCENES, USES, available, draft
from .collect import FOLDER, collect, from_checkout, parse_slug, without_block
from .history import buckets, commit_days
from .place import places, sections
from .scenes import pick, render
from .verify import check_art, check_brief, check_files

ROOT = Path(__file__).resolve().parent.parent


# Un dibujo mínimo para ensayar el guion con el espacio real de la portada.
BLANK = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 270"></svg>'


def dump(brief):
    return json.dumps(brief, ensure_ascii=False, indent=2) + "\n"


def build(repo, brief, art, out, gallery=False, source=None):
    """`source` es el guion y el dibujo que se guardan junto a las escenas: con ellos se actualiza sin IA."""
    check_brief(brief, repo, gallery)
    if art:
        check_art(art)
    files = render(brief, repo, art)
    check_files(files)
    spots, titles = places(brief, repo, pick(brief, repo)), sections(without_block(repo.readme))
    write(out, repo.readme_name, repo.raw, files, brief.get("links", []), source, spots)
    for scene in pick(brief, repo)[1:]:
        print(f"    {scene} → {titles[spots[scene]][0] if scene in spots else 'junto a la portada'}")
    return files


def usable(brief, repo):
    """El borrador se deduce con reglas simples: lo que no pase los controles se quita, no detiene el resto."""
    base = {key: value for key, value in brief.items() if key not in SCENES}
    kept = dict(base)
    for name in available(brief)[1:]:
        try:
            candidate = {**base, name: brief[name], "scenes": ["hero", name]}
            check_brief(candidate, repo)
            render(candidate, repo)
            kept[name] = brief[name]
        except ValueError as error:
            print(f"    {name} queda fuera del borrador: {str(error).splitlines()[0]}")
    return kept


def main(argv=None):
    parser = argparse.ArgumentParser(prog="readme_kit", description="README animado a partir de un repositorio de GitHub")
    parser.add_argument("repo", nargs="?", help="usuario/repositorio o su URL")
    parser.add_argument("--out", help="carpeta de salida (por defecto, out/<repositorio>)")
    parser.add_argument("--into", help="clon local donde escribir el README y las imágenes")
    parser.add_argument("--briefs", type=Path, help="carpeta de guiones e ilustraciones (por defecto, briefs/ del kit)")
    parser.add_argument("--redo", action="store_true", help="pide a la IA un guion y una ilustración nuevos")
    parser.add_argument("--no-ai", action="store_true", help="borrador sin IA: guion deducido y fondo de plantilla")
    parser.add_argument("--scenes", help=f"escenas y orden, separadas por comas, o `all`: {', '.join(SCENES)}")
    parser.add_argument("--for", dest="use", choices=list(USES), help="para qué es la portada: `repo`, la de su README (por defecto); `grid`, una tarjeta entre otras, como en un perfil")
    parser.add_argument("--refresh", metavar="CARPETA", help="regenera sin IA las escenas de un clon que ya las tiene")
    parser.add_argument("--workflow", action="store_true", help="imprime la acción semanal, fijada a esta versión del kit")
    parser.add_argument("--preview", action="store_true", help="captura las escenas con Chrome o Chromium")
    args = parser.parse_args(argv)
    if bool(args.repo) + bool(args.refresh) + args.workflow != 1:
        parser.error("indica usuario/repositorio, --refresh CARPETA o --workflow")
    if not args.repo and (args.out or args.into or args.redo or args.no_ai or args.scenes or args.use or args.briefs or (args.workflow and args.preview)):
        parser.error("--refresh solo admite --preview, y --workflow va solo")
    if args.into and args.out:
        parser.error("elige --into o --out")
    if args.into and args.use == "grid":
        parser.error("`--for grid` es para otra página: usa --out y copia de ahí la portada")
    args.scenes = [name.strip() for name in (args.scenes or "").split(",") if name.strip()]
    if "all" in args.scenes and len(args.scenes) > 1:
        parser.error("`all` va solo")
    if args.into and args.scenes == ["all"]:
        parser.error(f"`all` es para el muestrario; un README lleva hasta {MOST_SCENES} escenas")
    try:
        if args.workflow:
            workflow()
        elif args.refresh:
            refresh(args.refresh, args.preview)
        else:
            run(args)
    except (ValueError, RuntimeError, OSError) as error:
        sys.exit(f"Error: {error}")


def run(args):
    print("1/5 Leyendo el repositorio")
    # Con --into se comprueba lo mismo que se va a publicar: la carpeta local, no la copia de GitHub.
    repo = from_checkout(args.into, parse_slug(args.repo)) if args.into else collect(args.repo, ROOT / ".cache")
    key, folder = parse_slug(args.repo).replace("/", "__"), args.briefs or ROOT / "briefs"
    script, drawing = folder / f"{key}.json", folder / f"{key}.svg"
    folder.mkdir(parents=True, exist_ok=True)

    print("2/5 Guion")
    if args.no_ai:
        brief, art = usable(draft(repo), repo), None
        generate.assign(brief, args.use or "repo")
    else:
        if script.exists() and not args.redo:
            brief = json.loads(script.read_text(encoding="utf-8"))
            if args.use:
                generate.assign(brief, args.use)
        else:
            need_ai()
            brief = generate.write_brief(repo, lambda candidate: render(candidate, repo, BLANK), args.use or "repo")
            # Si ya hay un dibujo, el guion nuevo espera al suyo: un fallo no debe dejar una pareja descolocada.
            if not drawing.exists():
                script.write_text(dump(brief), encoding="utf-8")
        original = dump(brief)
        print("3/5 Ilustración")
        if drawing.exists() and not args.redo:
            art = drawing.read_text(encoding="utf-8")
        else:
            need_ai()
            art = generate.draw_art(brief, repo)
            drawing.write_text(art + "\n", encoding="utf-8")
        if not script.exists() or args.redo:
            script.write_text(original, encoding="utf-8")

    print("4/5 Escenas y controles")
    gallery = False
    if args.scenes:
        asked = args.scenes
        gallery = asked == ["all"]
        if gallery:
            try:
                buckets(commit_days(repo.path))
                brief.setdefault("history", {})
            except ValueError as error:
                print(f"    history queda fuera: {error}")
        elif "history" in asked:
            brief.setdefault("history", {})
        brief["scenes"] = available(brief) if gallery else ["hero", *(name for name in asked if name != "hero")]
    out = Path(args.into or args.out or ROOT / "out" / key)
    source = {"brief.json": dump(brief), **({"art.svg": art.strip() + "\n"} if art else {})} if args.into else None
    files = build(repo, brief, art, out, gallery, source)
    print(f"5/5 README listo en {out / repo.readme_name}")
    for name, svg in files.items():
        print(f"    {name:<22} {len(svg.encode()) / 1024:>7.1f} KB")
    left = [name for name in available(brief) if name not in pick(brief, repo)]
    if left:
        print(f"    Disponibles y no usadas: {', '.join(left)} (--scenes para cambiarlas)")
    print(f"    Fuente: {repo.slug}@{repo.commit[:7]}")
    if args.preview:
        look(files, out if not args.into else ROOT / "out" / key)


def look(files, out):
    from .preview import preview

    for path in preview(files, out / "preview"):
        print(f"    {path}")


def refresh(folder, show=False):
    """Sin IA: vuelve a comprobar las citas contra el README de hoy y redibuja. Si algo ya no es cierto, falla."""
    folder = Path(folder)
    source = folder / FOLDER / "source"
    if not (source / "brief.json").exists():
        raise ValueError(f"{source} no tiene guion; genera antes el README con --into")
    repo = from_checkout(folder)
    # Se leen tal cual: aquí son la entrada, y se pueden editar a mano.
    kept = {name: (source / name).read_text(encoding="utf-8") for name in ("brief.json", "art.svg") if (source / name).exists()}
    files = build(repo, json.loads(kept["brief.json"]), kept.get("art.svg"), folder, source=kept)
    print(f"Escenas al día: {repo.slug}@{repo.commit[:7]}")
    if show:
        look(files, ROOT / "out" / repo.slug.replace("/", "__"))


def workflow():
    """La plantilla no trae versión: fijarla aquí evita depender de lo que cambie después en el kit."""
    done = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError("el kit no es un clon de git; pon a mano en la plantilla el commit que uses")
    print((ROOT / "templates/readme-animado.yml").read_text(encoding="utf-8").replace("COMMIT_DEL_KIT", done.stdout.strip()), end="")


def need_ai():
    if not generate.available():
        raise RuntimeError("falta la IA. Define AI_COMMAND, o AI_BASE_URL y AI_MODEL. Si trabajas con un agente, pídele que siga SKILL.md. Para un borrador sin IA: --no-ai")


if __name__ == "__main__":
    main()
