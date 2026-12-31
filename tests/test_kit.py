import contextlib
import copy
import http.server
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from PIL import Image

from readme_kit import generate
from readme_kit.__main__ import main, refresh, usable
from readme_kit.assemble import END, START, insert, write
from readme_kit.brief import SCENES, available, draft, images, shown_images
from readme_kit.collect import inspect, parse_slug, safe_file, without_block
from readme_kit.history import REFRESH, buckets, commit_days
from readme_kit.links import urls
from readme_kit.place import places
from readme_kit.scenes import RENDER, aria, hero, pick, render, typing, width
from readme_kit.verify import Rejected, check_art, check_brief, check_files

ROOT = Path(__file__).resolve().parent.parent
README = "# demo\n\nOrdena facturas en 3 pasos.\n\nLatencia de 1.5 ms y pérdida de -8 puestos. Son 1234567 casos y 0.04 de error.\n\n![Panel con 8 salas](shot.png)\n\nBajó de 10.900 a 1.800 tokens. Una respuesta vacía obtiene 50.\n"
ART = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 270"><style>@keyframes art-a{50%{opacity:.5}}'
    '.art-a{animation:art-a 3s infinite}</style><circle class="art-a" cx="180" cy="135" r="60" fill="#4c8dff"/></svg>'
)


def cite(quote):
    return {"file": "README.md", "quote": quote}


BRIEF = {
    "repo": "acme/demo", "lang": "es", "accent": "blue", "motif": "orbita", "title": "Demo",
    "tagline": {"text": "Ordena facturas en 3 pasos", "evidence": cite("Ordena facturas en 3 pasos.")},
    "tour": [{"image": "shot.png", "caption": "Panel con 8 salas"}],
    "metrics": [{
        "label": "Tokens", "before": {"label": "Antes", "value": 10900}, "after": {"label": "Ahora", "value": 1800},
        "note": "Vacía obtiene 50", "note_evidence": cite("Una respuesta vacía obtiene 50."),
        "evidence": cite("Bajó de 10.900 a 1.800 tokens."),
    }],
}


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "demo"
        self.path.mkdir()
        (self.path / "README.md").write_text(README, encoding="utf-8")
        Image.new("RGB", (64, 36), "navy").save(self.path / "shot.png")
        for args in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", "--date", "2026-01-01T12:00:00"]):
            subprocess.run(["git", "-C", str(self.path), *args], check=True)
        self.repo = inspect("acme/demo", self.path, languages={"Python": 10})
        self.brief = copy.deepcopy(BRIEF)

    def rejects(self, text, call, *args):
        with self.assertRaises(Rejected) as caught:
            call(*args)
        self.assertIn(text, str(caught.exception))


class BriefTest(Case):
    def test_accepts_sourced_brief(self):
        check_brief(self.brief, self.repo)

    def test_rejects_invented_quote(self):
        self.brief["tagline"]["evidence"] = cite("Ordena facturas sola")
        self.rejects("la cita no aparece", check_brief, self.brief, self.repo)

    def test_rejects_number_without_source(self):
        self.brief["tagline"]["text"] = "Ordena facturas en 4 pasos"
        self.rejects("el número 4", check_brief, self.brief, self.repo)
        self.brief = copy.deepcopy(BRIEF)
        self.brief["metrics"][0]["after"]["value"] = 1500
        self.rejects("el número 1500", check_brief, self.brief, self.repo)

    def test_rejects_number_hidden_in_label(self):
        self.brief["metrics"][0]["after"]["label"] = "Ahora, x20"
        self.rejects("el número 20", check_brief, self.brief, self.repo)

    def test_3d_is_not_a_figure(self):
        self.brief["tagline"] = {"text": "Ordena en 3D", "evidence": cite("Ordena facturas")}
        check_brief(self.brief, self.repo)

    def test_files_stay_inside_the_repository(self):
        (self.path / "link.png").symlink_to("/etc/hostname")
        for name in ("../../etc/passwd", "/etc/passwd", "link.png", ".git/config"):
            self.assertIsNone(safe_file(self.path, name), name)

    def test_slug(self):
        self.assertEqual(parse_slug("https://github.com/acme/demo.git"), "acme/demo")
        for bad in ("acme", "acme/..", "--upload-pack=x/y", "https://evil.test/a/b"):
            with self.assertRaises(ValueError):
                parse_slug(bad)


class NewScenesTest(Case):
    def setUp(self):
        super().setUp()
        self.repo.readme = "# demo\n\n## 🚀 Inicio rápido\n\n## Uso\n\n## Uso\n\n```\n# comentario\n```\n\n[Web](https://demo.test/app)\n"
        (self.path / "run.jsonl").write_text(json.dumps({"out": "let a = 1;\n  let b = 2;"}) + "\n", encoding="utf-8")
        (self.path / "old.js").write_text("var a = 1\nvar b = 2\n", encoding="utf-8")
        self.brief["code"] = {
            "title": "De var a let", "evidence": cite("Ordena facturas"),
            "before": {"label": "Antes", "file": "old.js", "code": "var a = 1\nvar b = 2", "mark": [1]},
            "after": {"label": "Después", "file": "run.jsonl", "code": "let a = 1;\n  let b = 2;", "mark": [2]},
        }
        self.brief["limits"] = [{"title": "Respuesta vacía", "detail": "Obtiene 50", "evidence": cite("Una respuesta vacía obtiene 50.")}]
        self.brief["links"] = [{"text": "Web", "url": "https://demo.test/app"}, {"text": "Inicio", "url": "#-inicio-rápido"}, {"text": "Uso", "url": "#uso-1"}]

    def test_accepts_and_renders(self):
        check_brief(self.brief, self.repo)
        files = render(self.brief, self.repo, ART)
        check_files(files)
        self.assertIn("code.svg", files)
        self.assertNotIn("limits.svg", files)
        files = render({**self.brief, "scenes": ["hero", "limits"]}, self.repo, ART)
        self.assertIn("limits-mobile.svg", files)

    def test_rejects_edited_code(self):
        self.brief["code"]["after"]["code"] = "let a = 1;\nlet b = 2;"
        self.rejects("no está tal cual", check_brief, self.brief, self.repo)

    def test_rejects_links_outside_the_readme(self):
        for url in ("https://evil.test", "http://demo.test/app", "javascript:alert(1)", "#comentario", "#nada"):
            self.brief["links"] = [{"text": "x", "url": url}]
            with self.subTest(url), self.assertRaises(Rejected):
                check_brief(self.brief, self.repo)

    def test_rejects_limit_without_source(self):
        self.brief["limits"][0]["detail"] = "Obtiene 40"
        self.rejects("el número 40", check_brief, self.brief, self.repo)

    def test_mobile_covers_share_height_and_text_size(self):
        """Con una línea de descripción o con tres, varias portadas juntas miden lo mismo."""
        found = set()
        for text in ("Corta.", "Una descripción bastante más larga que ocupa tres líneas dentro de la portada del teléfono, sin pasarse de ahí."):
            svg = hero({**self.brief, "cover": {"for": "grid"}, "tagline": {**self.brief["tagline"], "text": text}}, self.repo, True, ART)
            found.add((re.search(r'viewBox="([^"]+)"', svg)[1], 'font-size="28"' in svg, 'font-size="17"' in svg))
        self.assertEqual(len(found), 1, found)
        self.assertEqual(found.pop()[1:], (True, True))

    def test_two_languages_share_one_file(self):
        self.brief["badge"] = {"text": "Hack 3 · beta", "evidence": cite("Ordena facturas en 3 pasos.")}
        del self.brief["code"], self.brief["limits"]
        self.brief["scenes"] = ["hero", "metrics"]
        alone = render(self.brief, self.repo, ART)
        self.brief["translations"] = {"en": {
            "tagline": "Sorts invoices in 3 steps, a much longer line that needs more rows than the original one does here",
            "badge": "Hack 3 · beta stage", "metrics": [{"label": "Tokens used", "before": "Before", "after": "Now", "note": "Empty gets 50"}],
        }}
        check_brief(self.brief, self.repo)
        files = render(self.brief, self.repo, ART)
        check_files(files)
        for name, svg in files.items():
            root = ET.fromstring(svg)
            ns = "{http://www.w3.org/2000/svg}"
            options = list(root.find(f".//{ns}switch"))
            self.assertEqual([one.get("systemLanguage") for one in options], ["es", "en", None], name)
            said = [" ".join("".join(node.itertext()) for node in one.iter(f"{ns}text")) for one in options]
            self.assertEqual(said[0], said[2])
            self.assertNotEqual(said[0], said[1])
            # Cada clase con animación de cada idioma existe, y ninguna animación se define dos veces.
            frames = re.findall(r"@keyframes ([\w-]+)", svg.split("@media (prefers-color-scheme")[0])
            self.assertEqual(len(frames), len(set(frames)))
            self.assertEqual(svg.count('class="art-a"'), 1 if name.startswith("hero") else 0)
            self.assertIn('.ui [fill="#08090c"]{fill:#ffffff}', svg)
        self.assertIn("10,900", files["metrics.svg"])
        self.assertIn("10.900", files["metrics.svg"])
        del self.brief["translations"]
        self.assertEqual(render(self.brief, self.repo, ART), alone)

    def test_an_english_readme_falls_back_to_english(self):
        self.brief.update(lang="en", translations={"es": {"tagline": "Ordena en 3 pasos", "metrics": [{"label": "Tokens", "before": "Antes", "after": "Ahora", "note": "Vacía: 50"}]}})
        svg = render(self.brief, self.repo, ART)["hero.svg"]
        self.assertEqual(re.findall(r"<g systemLanguage=\"(\w+)", svg), ["es"])
        self.assertLess(svg.index("Ordena en 3"), svg.index("Ordena facturas en 3", svg.index("<switch>")))

    def test_translations_are_complete_and_keep_the_figures(self):
        good = {"tagline": "Sorts invoices in 3 steps", "metrics": [{"label": "Tokens", "before": "Before", "after": "Now", "note": "Empty gets 50"}]}
        for change, text in (
            ({"tagline": "Sorts invoices in 4 steps"}, "el número 4 no está"), ({"tagline": "Sorts invoices"}, "falta el número 3"),
            ({"tagline": None}, "falta la traducción"), ({"metrics": []}, "debe tener 1 elementos"), ({"badge": "New"}, "sobra `badge`"),
            ({"metrics": [{"label": "Tokens", "before": "Before", "after": "Now"}]}, "note: falta la traducción"),
        ):
            self.brief["translations"] = {"en": {**good, **change}}
            self.rejects(text, check_brief, self.brief, self.repo)
        for lang in ("es", "fr"):
            self.brief["translations"] = {lang: good}
            self.rejects("distinto de `lang`", check_brief, self.brief, self.repo)

    def test_the_badge_is_typed_in_a_loop(self):
        def shown(text, second):
            css = typing(text, 8)
            total = float(re.search(r"\.pen\{animation:pen ([\d.]+)s", css)[1])
            out = ""
            for i, ch in enumerate(text):
                frames = re.search(rf"@keyframes k{i}\{{(.*?)\}}\}}", css)
                if frames:
                    states = [(float(at) * total / 100, on) for at, on in re.findall(r"([\d.]+)%\{opacity:(\d)", frames[1] + "}")]
                    ch = ch if [on for at, on in states if at <= second][-1] == "1" else ""
                out += ch
            return out.strip(), total

        text = "1.er lugar · Hack 26"
        total = shown(text, 0)[1]
        seen = [shown(text, t / 10)[0] for t in range(int(total * 10))]
        self.assertEqual((seen[0], seen[60]), ("", text))
        self.assertGreater(seen.count(text) / len(seen), 0.7)
        # Entre dos lecturas completas solo se borra el final; al acabar, todo.
        full = [i for i, now in enumerate(seen) if now == text]
        middle = [now for now in seen[full[0] : full[-1]] if now != text]
        self.assertTrue(middle and all(now.startswith("1.er lugar ·") for now in middle))
        self.assertEqual(shown(text, total - 0.1)[0].replace(" ", ""), "")
        for odd in ("Beta", "Una palabra", "x"):
            self.assertIn("infinite", typing(odd, 8))

    def test_cover_sizes_come_from_the_brief(self):
        usual = hero(self.brief, self.repo, False, ART)
        for same in ({"for": "repo"}, {"title": 44, "text": 19, "art": 110}):
            self.brief["cover"] = same
            self.assertEqual(hero(self.brief, self.repo, False, ART), usual)
        self.brief["cover"] = {"for": "grid"}
        self.assertIn('font-size="28"', hero(self.brief, self.repo, False, ART))
        self.brief["cover"] = {"title": 40}
        check_brief(self.brief, self.repo)
        for narrow in (False, True):
            svg = hero(self.brief, self.repo, narrow, ART)
            self.assertIn('font-size="40"', svg)
            self.assertIn('font-size="19"', svg)

    def test_the_ai_is_told_what_the_image_is_for(self):
        for wanted, clue in (("repo", "justo debajo del título del README"), ("grid", "Es una tarjeta entre otras")):
            asked = []
            answers = [json.dumps({**self.brief, "cover": {"for": "repo"}}), ART]
            with mock.patch.object(generate, "ask", lambda prompt: asked.append(prompt) or answers[len(asked) - 1]):
                brief = generate.write_brief(self.repo, lambda _: None, wanted)
                generate.draw_art(brief, self.repo)
            self.assertEqual(brief.get("cover", {}).get("for", "repo"), wanted)
            for prompt in asked:
                self.assertIn(f"# Para qué es la imagen\n\n`{wanted}`: ", prompt)
                self.assertIn(clue, prompt)

    def test_a_card_is_for_another_page(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as said:
            main(["acme/demo", "--for", "grid", "--into", str(self.path)])
        self.assertIn("--for grid", said.getvalue())

    def test_cover_rejects_what_it_cannot_draw(self):
        for sizes, text in (({"title": 90}, "entre 20 y 56"), ({"text": "19"}, "entre 14 y 22"), ({"art": True}, "entre 70 y 115"), ({"for": "poster"}, "cover.for"), ({"for": ["repo"]}, "cover.for"), ({"letra": 20}, "desconocido `letra`"), ([], "debe ser un objeto")):
            self.brief["cover"] = sizes
            self.rejects(text, check_brief, self.brief, self.repo)

    def test_cover_text_never_reaches_the_drawing(self):
        self.brief["cover"] = {"title": 56, "text": 22, "art": 115}
        self.brief["tagline"]["text"] = "Ordena facturas de varios proveedores y avisa " * 2
        for art in (70, 100, 115):
            self.brief["cover"]["art"] = art
            svg = hero(self.brief, self.repo, False, ART)
            left = float(re.search(r'<svg x="([\d.]+)"', svg)[1])
            rows = re.findall(r'<text x="44" y="[\d.]+" font-size="22"[^>]*>([^<]+)', svg)
            self.assertTrue(rows)
            self.assertLess(44 + max(width(row, 22) for row in rows), left)

    def test_links_are_escaped_and_wrap_the_hero(self):
        out = insert(README, render(self.brief, self.repo, ART), [{"text": "<b>", "url": "https://demo.test/?a=1&b=2"}])
        self.assertIn('<a href="https://demo.test/?a=1&amp;b=2">\n<picture>', out)
        self.assertIn("&lt;b&gt;", out)

    def test_light_theme_keeps_dark_fallback(self):
        files = render(self.brief, self.repo, ART)
        for name, svg in files.items():
            with self.subTest(name):
                self.assertIn('fill="#08090c"', svg)
                self.assertIn("(prefers-color-scheme:light)", svg)


class FiguresTest(Case):
    def claim(self, text, quote):
        self.brief["tagline"] = {"text": text, "evidence": cite(quote)}
        check_brief(self.brief, self.repo)

    def test_exact_values_pass(self):
        for text, quote in (("1.5 ms", "Latencia de 1.5 ms"), ("1,5 ms", "Latencia de 1.5 ms"), ("-8 puestos", "pérdida de -8 puestos"), ("1.234.567 casos", "Son 1234567 casos"), ("10900 tokens", "Bajó de 10.900 a 1.800")):
            with self.subTest(text):
                self.claim(text, quote)

    def test_other_magnitudes_and_signs_fail(self):
        for text, quote in (("15 ms", "Latencia de 1.5 ms"), ("8 puestos", "pérdida de -8 puestos"), ("+8 puestos", "pérdida de -8 puestos"), ("4 de error", "0.04 de error")):
            with self.subTest(text), self.assertRaises(Rejected):
                self.claim(text, quote)

    def test_markdown_cannot_smuggle_figures(self):
        for quote in ("![999 pedidos](panel.png)", "[Ordena facturas](https://demo.test/999)", "<!-- 999 -->"):
            with self.subTest(quote), self.assertRaises(Rejected):
                self.claim("999 pedidos", quote)

    def test_quotes_cannot_cut_a_figure_or_a_word(self):
        self.repo.description = "Total 123 casos"
        text = README + "\nTotal 123 casos. Pagas 12,5 al mes. Desordena todo.\n\n![Panel con 8 casos](a.png)\n"
        (self.path / "README.md").write_text(text, encoding="utf-8")
        self.repo.readme = text
        self.claim("Total 123", "Total 123")
        for quote in ("Total 12", "Pagas 12", "ordena todo", "Panel con 8 casos"):
            with self.subTest(quote), self.assertRaises(Rejected):
                self.claim(quote, quote)
        self.brief["tagline"] = {"text": "Total 12", "evidence": {"source": "github"}}
        self.rejects("solo sirve en `tagline`", check_brief, self.brief, self.repo)
        self.brief["tagline"] = {"text": "Total 123 casos", "evidence": cite("Total 123 casos")}
        self.brief["title"] = "Total 12"
        self.rejects("lleva una cifra", check_brief, self.brief, self.repo)

    def test_alt_text_only_backs_its_caption(self):
        text = '# demo\n\n<img src="shot.png" alt="Panel con 8 casos">\n\nOrdena facturas en 3 pasos. Bajó de 10.900 a 1.800 tokens.\n'
        (self.path / "README.md").write_text(text, encoding="utf-8")
        self.repo.readme = text
        brief = {**self.brief, "metrics": [], "tour": [{"image": "shot.png", "caption": "Panel con 8 casos"}]}
        check_brief(brief, self.repo)
        brief["tour"].append({"image": "otra.png", "caption": "Panel con 8 casos"})
        (self.path / "otra.png").write_bytes((self.path / "shot.png").read_bytes())
        self.rejects("tour[1]", check_brief, brief, self.repo)

    def test_hidden_markdown_and_ranges_are_not_evidence(self):
        text = README + "\nRango 12-30 días.\n\n![Panel con 9 casos][s]\n\n[s]: a.png\n[t]: https://x.test/777-dias\n"
        (self.path / "README.md").write_text(text, encoding="utf-8")
        self.repo.readme = text
        self.claim("30 días", "30 días")
        self.claim("12-30 días", "Rango 12-30 días.")
        for quote in ("-30 días", "Panel con 9 casos", "777-dias"):
            with self.subTest(quote), self.assertRaises(Rejected):
                self.claim(quote, quote)

    def test_each_side_needs_its_value(self):
        self.brief["metrics"][0]["before"]["value"] = None
        self.rejects("falta `value`", check_brief, self.brief, self.repo)

    def test_the_kit_block_is_not_a_source(self):
        text = README + f"\n{START}\n[Gratis para siempre](#demo)\n{END}\n"
        (self.path / "README.md").write_text(text, encoding="utf-8")
        self.repo.readme = text
        with self.assertRaises(Rejected):
            self.claim("Gratis", "Gratis para siempre")

    def test_github_source_only_repeats_the_description(self):
        self.repo.description = "Ordena facturas de 2 tiendas"
        self.brief["tagline"] = {"text": "Ordena facturas de 2 tiendas", "evidence": {"source": "github"}}
        check_brief(self.brief, self.repo)
        self.brief["metrics"] = [{"value": 999, "label": "clientes", "evidence": {"source": "github"}}]
        self.rejects("solo sirve en `tagline`", check_brief, self.brief, self.repo)

    def test_metric_has_a_single_variant(self):
        self.brief["metrics"][0]["value"] = 1800
        self.rejects("no ambos", check_brief, self.brief, self.repo)

    def test_figures_are_shown_without_rounding(self):
        self.brief["metrics"] = [{"label": "error", "value": 0.04, "unit": "%", "note": "Solo una muestra", "evidence": cite("0.04 de error")}, {"label": "casos", "value": 1234567, "evidence": cite("Son 1234567 casos")}]
        check_brief(self.brief, self.repo)
        svg = render(self.brief, self.repo)["metrics.svg"]
        for text in (">0,04 %<", ">1.234.567<", ">Solo una muestra<"):
            self.assertIn(text, svg)

    def test_names_with_figures_must_be_in_the_readme(self):
        self.brief["title"] = "99 premios"
        self.rejects("lleva una cifra", check_brief, self.brief, self.repo)

    def test_null_and_wrong_types_are_reported(self):
        self.brief["metrics"][0]["note"] = None
        check_brief(self.brief, self.repo)
        for change in ({"value": []}, {"note": 3}, {"max": True}, {"extra": 1}):
            with self.subTest(change), self.assertRaises(Rejected):
                check_brief({**self.brief, "metrics": [{**self.brief["metrics"][0], **change}]}, self.repo)


class PickTest(Case):
    def test_mentioning_a_file_is_not_showing_it(self):
        self.repo.readme = "# demo\n\nEl archivo shot.png no está insertado.\n"
        self.assertIn("tour", pick(self.brief, self.repo))

    def test_limits_apply_to_saved_briefs_too(self):
        self.brief["terminal"] = [{"text": "Ordena facturas", "evidence": cite("Ordena facturas")}]
        self.brief["scenes"] = ["hero", "tour", "terminal"]
        self.rejects("una sola demostración", check_brief, self.brief, self.repo)
        check_brief(self.brief, self.repo, gallery=True)
        self.brief["limits"] = [{"title": "Ordena facturas", "evidence": cite("Ordena facturas")}]
        self.brief["flow"] = self.brief["limits"] * 3
        self.brief["scenes"] = ["hero", "flow", "metrics", "limits", "tour"]
        self.rejects("admite hasta 4", check_brief, self.brief, self.repo)

    def test_tour_only_when_readme_has_no_screenshots(self):
        self.assertEqual(pick(self.brief, self.repo), ["hero", "metrics"])
        self.repo.readme = "# demo\n"
        self.assertEqual(pick(self.brief, self.repo), ["hero", "metrics", "tour"])

    def test_only_one_demo(self):
        full = {**self.brief, "flow": [1], "terminal": [1], "code": {"x": 1}, "limits": [1], "history": {}}
        self.repo.readme = "# demo\n"
        self.assertEqual(pick(full, self.repo), ["hero", "flow", "metrics", "code"])

    def test_scenes_must_exist(self):
        self.brief["scenes"] = ["hero", "terminal"]
        self.rejects("pide terminal", check_brief, self.brief, self.repo)

    def test_readme_follows_the_chosen_order(self):
        self.brief["scenes"] = ["hero", "metrics", "tour"]
        out = insert(README, render(self.brief, self.repo, ART))
        self.assertLess(out.index("metrics.svg"), out.index("tour.svg"))


LONG = README + "\n## 🚀 Uso\n\nInstala y corre.\n\n```md\n## Uso falso\n```\n\n### Resultados\nTardaba 900 y ahora tarda 300.\n\n<!--\n## Oculta\n-->\n\n## Fin\n"


class PlaceTest(Case):
    def setUp(self):
        super().setUp()
        self.repo.readme = LONG
        (self.path / "README.md").write_text(LONG, encoding="utf-8")
        self.brief["metrics"] = [{"label": "Tiempo", "before": {"label": "Antes", "value": 900}, "after": {"label": "Ahora", "value": 300}, "evidence": cite("Tardaba 900 y ahora tarda 300.")}]
        self.brief["scenes"] = ["hero", "metrics", "tour"]

    def put(self, readme=LONG):
        check_brief(self.brief, self.repo)
        return insert(readme, render(self.brief, self.repo, ART), (), places(self.brief, self.repo, self.brief["scenes"]))

    def order(self, text, *marks):
        spots = [text.index(mark) for mark in marks]
        self.assertEqual(spots, sorted(spots))

    def test_scene_goes_to_the_section_it_quotes(self):
        out = self.put()
        self.order(out, "hero.svg", "tour.svg", "## 🚀 Uso", "### Resultados", "metrics.svg", "Tardaba 900", "## Fin")
        self.assertEqual(self.put(out), out)
        self.assertEqual(without_block(out).split(), LONG.split())

    def test_brief_decides_the_section(self):
        self.brief["places"] = {"metrics": "🚀 Uso", "tour": "🚀 Uso"}
        out = self.put(self.put())
        self.order(out, "hero.svg", "## 🚀 Uso", "metrics.svg", "tour.svg", "Instala y corre", "### Resultados")
        self.assertEqual(out.count("metrics.svg"), 1)
        self.brief["places"] = {"metrics": "hero"}
        self.order(self.put(out), "hero.svg", "metrics.svg", "tour.svg", "## 🚀 Uso")

    def test_old_single_block_is_spread(self):
        old = insert(LONG, render(self.brief, self.repo, ART))
        self.assertEqual(self.put(old), self.put())

    def test_windows_endings_and_last_section(self):
        self.brief["places"] = {"metrics": "Fin"}
        out = self.put(LONG.replace("\n", "\r\n"))
        self.assertEqual(out.count("\n"), out.count("\r\n"))
        self.assertEqual(self.put(out), out)
        self.assertEqual(out.replace("\r\n", "\n"), self.put())

    def test_section_must_exist_once(self):
        for title in ("Uso falso", "Oculta", "demo", "No está"):
            self.brief["places"] = {"metrics": title}
            with self.subTest(title):
                self.rejects("no tiene esa sección", check_brief, self.brief, self.repo)
        self.brief["places"] = {"metrics": "Fin"}
        self.repo.readme += "\n## Fin\n"
        self.rejects("varias secciones", check_brief, self.brief, self.repo)
        self.brief["places"] = {"hero": "Fin"}
        self.rejects("sin `hero`", check_brief, self.brief, self.repo)


class HistoryTest(Case):
    def commit(self, day, message="x"):
        stamp = f"{day}T12:00:00"
        env = {**os.environ, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}
        subprocess.run(["git", "-C", str(self.path), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", message], check=True, env=env)

    def test_counts_come_from_git(self):
        for day in ("2026-01-02", "2026-01-02", "2026-01-05"):
            self.commit(day)
        self.commit("2026-01-09", REFRESH)
        self.assertEqual(len(commit_days(self.path)), 4)
        self.brief["history"] = {}
        self.assertNotIn("history.svg", render(self.brief, self.repo, ART))
        self.brief["scenes"] = ["hero", "history"]
        check_brief(self.brief, self.repo)
        files = render(self.brief, self.repo, ART)
        check_files(files)
        self.assertIn("4 commits · 3 días con actividad", files["history.svg"])

    def test_long_histories_are_grouped(self):
        unit, _, bars = buckets([date(2025, 1, 1) + timedelta(days=i) for i in range(365)])
        self.assertEqual((unit, len(bars), sum(n for _, n in bars)), ("month", 12, 365))

    def test_ai_cannot_write_the_figures(self):
        self.brief["history"] = {"title": "9000 commits"}
        self.rejects("no lleva cifras", check_brief, self.brief, self.repo)


class RefreshTest(Case):
    def setUp(self):
        super().setUp()
        source = self.path / "assets/readme/source"
        source.mkdir(parents=True)
        (source / "brief.json").write_text(json.dumps(BRIEF), encoding="utf-8")
        (source / "art.svg").write_text(ART, encoding="utf-8")
        for patch in (mock.patch("readme_kit.collect.api", side_effect=lambda path: {"Python": 1} if path.endswith("languages") else {}), mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "acme/demo"}), contextlib.redirect_stdout(io.StringIO())):
            patch.__enter__()
            self.addCleanup(patch.__exit__, None, None, None)

    def test_refresh_is_stable(self):
        refresh(self.path)
        first = (self.path / "README.md").read_text(encoding="utf-8")
        refresh(self.path)
        self.assertEqual(first, (self.path / "README.md").read_text(encoding="utf-8"))
        self.assertIn(START, first)

    def test_refresh_fails_when_the_readme_no_longer_says_it(self):
        refresh(self.path)
        readme = self.path / "README.md"
        # El lema queda, idéntico a su cita, en el texto alternativo que puso el kit. No cuenta.
        brief = json.loads((self.path / "assets/readme/source/brief.json").read_text(encoding="utf-8"))
        brief["tagline"]["evidence"]["quote"] = brief["tagline"]["text"]
        (self.path / "assets/readme/source/brief.json").write_text(json.dumps(brief), encoding="utf-8")
        refresh(self.path)
        readme.write_text(readme.read_text(encoding="utf-8").replace("Ordena facturas en 3 pasos.\n", "Ordena recibos.\n"), encoding="utf-8")
        self.assertIn(brief["tagline"]["text"], readme.read_text(encoding="utf-8"))
        with self.assertRaises(Rejected) as caught:
            refresh(self.path)
        self.assertIn("tagline: la cita no aparece", str(caught.exception))

    def test_generated_files_are_not_evidence(self):
        self.brief["tagline"]["evidence"] = {"file": "assets/readme/source/brief.json", "quote": "Ordena facturas en 3 pasos"}
        self.rejects("no sirve como fuente", check_brief, self.brief, self.repo)


class WriteTest(Case):
    def setUp(self):
        super().setUp()
        self.files = render(self.brief, self.repo, ART)

    def write(self, **extra):
        write(self.path, "README.md", (self.path / "README.md").read_text(encoding="utf-8"), extra.pop("files", self.files), **extra)

    def test_foreign_files_stop_everything(self):
        mine = self.path / "assets/readme/hero.svg"
        mine.parent.mkdir(parents=True)
        mine.write_text("mío", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.write()
        self.assertEqual(mine.read_text(encoding="utf-8"), "mío")
        self.assertEqual((self.path / "README.md").read_text(encoding="utf-8"), README)

    def test_only_untouched_leftovers_are_removed(self):
        self.write()
        few = {name: svg for name, svg in self.files.items() if name.startswith("hero")}
        old = self.path / "assets/readme/metrics.svg"
        original = old.read_text(encoding="utf-8")
        old.write_text("editado", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.write(files=few)
        old.write_text(original, encoding="utf-8")
        self.write(files=few)
        self.assertFalse(old.exists())

    def test_crlf_checkout_is_not_an_edit(self):
        self.write()
        for path in (self.path / "assets/readme").rglob("*"):
            if path.is_file():
                path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.brief["title"] = "Otro"
        self.write(files=render(self.brief, self.repo, ART))
        self.assertIn("Otro", (self.path / "assets/readme/hero.svg").read_text(encoding="utf-8"))

    def test_a_failure_halfway_restores_everything(self):
        self.write()
        before = {p: p.read_bytes() for p in self.path.rglob("*") if p.is_file() and ".git" not in p.parts}
        real, calls = os.replace, []

        def fail_third(a, b):
            calls.append(b)
            if len(calls) == 3:
                raise OSError("disco lleno")
            real(a, b)

        self.brief["title"] = "Otro"
        with mock.patch("readme_kit.assemble.os.replace", fail_third), self.assertRaises(OSError):
            self.write(files=render(self.brief, self.repo, ART))
        self.assertEqual({p: p.read_bytes() for p in self.path.rglob("*") if p.is_file() and ".git" not in p.parts}, before)

    def test_indented_example_and_line_endings_survive(self):
        example = f"    {START}\n    ejemplo\n    {END}\n"
        self.assertIn(example, insert(f"# demo\n\n{example}", self.files))
        fenced = f"- Ejemplo\n~~~md\n{START}\nhttps://ejemplo.test ![x](a.png)\n{END}\n\n~~~\n"
        inside = f"{START}\n  https://ejemplo.test ![x](a.png)\n  {END}\n"
        for text in (
            fenced,
            f"- Ejemplo:\n\n      {START}\n      https://ejemplo.test ![x](a.png)\n      {END}\n",
            f"- ~~~md\n  {inside}  ~~~\n",
            f"~~~\n    ~~~\n{START}\nhttps://ejemplo.test ![x](a.png)\n{END}\n~~~\n",
            f"1. Uno\n   - Dos\n\n     ```md\n     {START}\n     https://ejemplo.test ![x](a.png)\n     {END}\n     ```\n",
        ):
            with self.subTest(text):
                self.assertIn(text, insert(f"# demo\n\n{text}", self.files))
                self.assertEqual((urls(text), shown_images(text)), (set(), set()))
        listed = "- Uno\n\n    [web](https://si.test)\n\nTexto\n    [seguido](https://tambien.test)\n"
        self.assertEqual(urls(listed), {"https://si.test", "https://tambien.test"})
        self.assertTrue(insert("\ufeffSin título\r\n", self.files).startswith("\ufeff" + START))
        marked = insert("\ufeffSin título\r\n", self.files)
        self.assertEqual(insert(marked, self.files), marked)
        self.assertEqual(without_block(marked).strip("\ufeff\r\n"), "Sin título")
        final = insert("# demo\r\n\r\nUno.\r\nDos.\r\n", self.files)
        self.assertTrue(final.endswith("Uno.\r\nDos.\r\n"))
        self.assertEqual(final.count("\n"), final.count("\r\n"))
        self.assertEqual(insert(final, self.files), final)
        (self.path / "README.md").write_bytes(b"# demo\n\nA\xf1o\n")
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            inspect("acme/demo", self.path)

    def test_never_writes_through_symlinks(self):
        outside = self.path.parent / "fuera"
        outside.mkdir()
        (self.path / "assets").mkdir()
        (self.path / "assets/readme").symlink_to(outside)
        with self.assertRaises(ValueError):
            self.write()
        self.assertEqual(list(outside.iterdir()), [])
        (self.path / "assets/readme").unlink()
        victim = self.path.parent / "victima.txt"
        victim.write_text("intacta", encoding="utf-8")
        (self.path / "README.md").unlink()
        (self.path / "README.md").symlink_to(victim)
        with self.assertRaises(ValueError):
            self.write()
        self.assertEqual(victim.read_text(encoding="utf-8"), "intacta")

    def test_broken_marks_are_an_error(self):
        for bad in (f"{END}\n{START}\n", f"{START}\nx\n", f"{START}\n{END}\n" * 2):
            with self.subTest(bad), self.assertRaises(ValueError):
                insert(f"# demo\n{bad}", self.files)
        example = f"# demo\n\n```\n{START}\n```\n"
        self.assertIn(f"```\n{START}\n```", insert(example, self.files))

    def test_readme_variants(self):
        self.assertTrue(insert("# Solo", self.files).startswith("# Solo\n\n" + START))
        loose = self.path.parent / "suelto"
        loose.mkdir()
        subprocess.run(["git", "init", "-q", str(loose)], check=True)
        with self.assertRaisesRegex(ValueError, "no tiene commits"):
            inspect("a/b", loose)
        (self.path / "README.md").rename(self.path / "README.rst")
        with self.assertRaisesRegex(ValueError, "solo trabaja con Markdown"):
            inspect("acme/demo", self.path)
        (self.path / "readme.md").write_text("# sin añadir a git\n", encoding="utf-8")
        self.assertEqual(inspect("acme/demo", self.path).readme, "# sin añadir a git\n")


class SceneTest(Case):
    def test_every_scene_shows_its_text(self):
        self.repo.readme = "# demo\n"
        quoted = {"evidence": cite("Ordena facturas")}
        self.brief.update(
            terminal=[{"text": "Ordena", **quoted}], limits=[{"title": "Nada más", **quoted}], history={},
            flow=[{"title": title, "detail": "algo", **quoted} for title in ("Uno", "Dos", "Tres")],
            code={"title": "Cambio", **quoted, "before": {"label": "A", "file": "README.md", "code": "viejo()"}, "after": {"label": "B", "file": "README.md", "code": "nuevo()"}},
        )
        self.brief["scenes"] = available(self.brief)
        with mock.patch("readme_kit.scenes.commit_days", return_value=[date(2026, 1, day) for day in (1, 2, 3)]):
            files = render(self.brief, self.repo, ART)
        check_files(files)
        expected = {"hero": "Demo", "tour": "Panel con 8 salas", "code": "nuevo()", "terminal": "Ordena", "flow": "Tres", "metrics": "10.900", "history": "1 commit", "limits": "Nada más"}
        self.assertEqual(set(expected), set(SCENES))
        self.assertEqual(set(RENDER), set(SCENES))
        for name, text in expected.items():
            for suffix in ("", "-mobile"):
                with self.subTest(name + suffix):
                    root = ET.fromstring(files[f"{name}{suffix}.svg"])
                    drawn = ["".join(node.itertext()) for node in root.iter("{http://www.w3.org/2000/svg}text")]
                    self.assertTrue(any(text in row for row in drawn), drawn)
                    self.assertIn("@media (prefers-reduced-motion:reduce){*{animation:none!important}}", files[f"{name}{suffix}.svg"])

    def test_long_labels_leave_room_for_the_value(self):
        self.brief["metrics"][0]["before"]["label"] = "Resultados de la evaluación sobre el lote completo"
        self.brief["metrics"][0]["unit"] = "segundos"
        svg = render(self.brief, self.repo)["metrics-mobile.svg"]
        self.assertNotIn(">Resultados de la evaluación sobre el lote completo<", svg)

    def test_history_grouping(self):
        for total, unit in ((24, "day"), (25, "week"), (200, "month"), (365 * 40, "year")):
            got, step, bars = buckets([date(1990, 1, 1) + timedelta(days=i) for i in range(total)])
            with self.subTest(total):
                self.assertEqual((got, sum(n for _, n in bars)), (unit, total))
                self.assertLessEqual(len(bars), 24)

    def test_sparse_history_and_real_week_dates(self):
        def spoken(days):
            with mock.patch("readme_kit.scenes.commit_days", return_value=days):
                return aria(render({**self.brief, "history": {}, "scenes": ["hero", "history"]}, self.repo)["history.svg"])

        self.assertIn("3 días con actividad", spoken([date(2000, 1, 1), date(2025, 1, 1), date(2026, 1, 1)]))
        self.assertIn("1 ene 2025 – 25 ene 2025", spoken([date(2025, 1, day) for day in range(1, 26)]))

    def test_long_names_wrap_without_losing_letters(self):
        for title in ("awesome-github-profile-readme", "github-readme-streak-stats", "x" * 40, "W" * 40):
            self.brief["title"] = title
            for name in ("hero.svg", "hero-mobile.svg"):
                root = ET.fromstring(render(self.brief, self.repo, ART)[name])
                drawn = "".join("".join(node.itertext()) for node in root.iter("{http://www.w3.org/2000/svg}text"))
                with self.subTest(title + name):
                    self.assertIn(title, drawn)

    def test_draft_drops_what_fails_and_keeps_going(self):
        self.repo.readme = "# demo\n\n![Una captura](falta.png)\n\n```bash\nls\npwd\n```\n"
        (self.path / "README.md").write_text(self.repo.readme, encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            brief = usable(draft(self.repo), self.repo)
        check_brief(brief, self.repo)
        self.assertNotIn("tour", brief)
        self.assertIn("terminal", brief)
        self.repo.readme, self.repo.slug = "# Demo\n", "acme/" + "x" * 41
        render(usable(draft(self.repo), self.repo), self.repo)


class CommandTest(Case):
    def test_a_draft_over_a_readme_with_signature_can_be_refreshed(self):
        readme = self.path / "README.md"
        readme.write_bytes("\ufeffOrganiza documentos de toda la familia en carpetas.\r\n".encode())
        with mock.patch("readme_kit.collect.api", return_value={}), mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "acme/demo"}), contextlib.redirect_stdout(io.StringIO()):
            main(["acme/demo", "--into", str(self.path), "--no-ai", "--briefs", str(self.path.parent / "guiones")])
            first = readme.read_bytes()
            refresh(self.path)
            refresh(self.path)
        self.assertEqual(readme.read_bytes(), first)
        self.assertTrue(first.startswith("\ufeff".encode()))

    def test_redo_keeps_the_old_pair_if_the_drawing_fails(self):
        folder = self.path.parent / "guiones"
        folder.mkdir()
        (folder / "acme__demo.json").write_text("{}", encoding="utf-8")
        (folder / "acme__demo.svg").write_text(ART, encoding="utf-8")
        with mock.patch.multiple("readme_kit.__main__", collect=lambda *_: self.repo), mock.patch.multiple(
            generate, available=lambda: True, write_brief=lambda *_: self.brief, draw_art=mock.Mock(side_effect=RuntimeError("sin arte"))
        ), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            main(["acme/demo", "--redo", "--briefs", str(folder)])
        self.assertEqual((folder / "acme__demo.json").read_text(encoding="utf-8"), "{}")

    def test_options_that_would_be_ignored_are_errors(self):
        for args in (["--refresh", ".", "--briefs", "x"], ["a/b", "--into", ".", "--scenes", "all,"], ["a/b", "--scenes", "all,hero"]):
            with self.subTest(args), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                main(args)
            self.assertEqual(caught.exception.code, 2)


class LinksTest(unittest.TestCase):
    def test_code_and_reference_images(self):
        self.assertEqual(images('<img src="a.png" alt="Uno" data-src="b.png" data-alt="Dos">'), [("Uno", "a.png")])
        self.assertEqual(images("![Uno][s]\n\n[s]: a.png\n[s]: b.png\n"), [("Uno", "a.png")])
        self.assertEqual(urls("Texto\n\n    https://sangrado.test\n\n~~~~\nhttps://valla.test\n~~~\n~~~~\n"), set())
        self.assertEqual(shown_images("![Panel][s] y ![otra]\n\n[s]: ./app.png\n[otra]: b.png\n"), {"app.png", "b.png"})

    def test_reads_destinations_like_github(self):
        text = "[A](https://e.test/T_(A)) y `https://codigo.test` y https://suelto.test/x).\n<a href=\"https://h.test/?a=1&amp;b=2\">h</a>\n```\nhttps://cerca.test\n```\n"
        self.assertEqual(urls(text), {"https://e.test/T_(A)", "https://suelto.test/x", "https://h.test/?a=1&b=2"})


class ArtTest(Case):
    def test_accepts_clean_art(self):
        check_art(ART)

    def test_rejects_unsafe_art(self):
        circle = "<circle "
        for bad in (
            ART.replace("</svg>", "<script>alert(1)</script></svg>"),
            ART.replace("</svg>", "<foreignObject/></svg>"),
            ART.replace("</svg>", '<image href="https://evil.test/x.png"/></svg>'),
            ART.replace("</svg>", '<use href="https://evil.test/x.svg#a"/></svg>'),
            ART.replace(circle, '<circle onload="alert(1)" '),
            ART.replace("fill=\"#4c8dff\"", 'fill="url(https://evil.test/x)"'),
            ART.replace("<style>", "<style>@import 'https://evil.test/x.css';"),
            ART.replace("art-a", "hero"),
            ART.replace("<style>", "<style>*{opacity:0}"),
            ART.replace("infinite", ""),
            ART.replace("</svg>", '<circle r="4"><animate attributeName="r" values="1;4" dur="3s" repeatCount="indefinite"/></circle></svg>'),
            '<!DOCTYPE svg [<!ENTITY a "b">]>' + ART,
            ART.replace("</svg>", ""),
            ART.replace("infinite}", "infinite;background:image-set('https://evil.test/x' 1x)}"),
            ART.replace("infinite}", "infinite;fill:url/**/(https://evil.test/x)}"),
            ART.replace("infinite}", "infinite;position:fixed}"),
            ART.replace("</style>", ".art-a~*{opacity:0}</style>"),
        ):
            with self.subTest(bad[-90:]), self.assertRaises(Rejected):
                check_art(bad)


class RenderTest(Case):
    def test_scenes_are_valid_and_have_mobile_version(self):
        files = render(self.brief, self.repo, ART)
        check_files(files)
        self.assertEqual(set(files), {f"{n}{s}.svg" for n in ("hero", "metrics") for s in ("", "-mobile")})
        self.assertIn("10.900", files["metrics.svg"].split("<title>")[0])
        # Una regla `text{}` anularía la letra monoespaciada puesta como atributo.
        self.assertNotIn("text{font-family", files["hero.svg"])

    def test_insert_is_idempotent_and_keeps_the_rest(self):
        files = render(self.brief, self.repo, ART)
        once = insert(README, files)
        self.assertEqual(once, insert(once, files))
        self.assertTrue(once.startswith("# demo\n"))
        self.assertIn(README.split("\n\n", 1)[1], once)
        self.assertEqual((once.count(START), once.count(END)), (1, 1))

    def test_versioned_briefs_have_valid_art(self):
        for path in sorted((ROOT / "briefs").glob("*.svg")):
            with self.subTest(path.name):
                check_art(path.read_text(encoding="utf-8"))


class GenerateTest(Case):
    def test_command_receives_errors_and_repairs(self):
        bad = copy.deepcopy(BRIEF)
        bad["tagline"]["text"] = "Ordena 99 facturas"
        script = self.path.parent / "ai.py"
        script.write_text(
            "import sys\nasked = sys.stdin.read()\n"
            f"print({json.dumps(json.dumps(BRIEF))} if 'el número 99' in asked else {json.dumps(json.dumps(bad))})\n",
            encoding="utf-8",
        )
        with mock.patch.dict(os.environ, {"AI_COMMAND": f"{sys.executable} {script}"}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(generate.write_brief(self.repo, lambda b: render(b, self.repo)), BRIEF)

    def test_gives_up_after_limit(self):
        with mock.patch.object(generate, "ask", return_value="no sé") as ask, contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError):
                generate.draw_art(BRIEF, self.repo)
        self.assertEqual(ask.call_count, generate.ATTEMPTS)

    def test_ai_cannot_ask_for_five_scenes_or_history(self):
        for extra in ({"history": {}}, {"scenes": ["hero", "metrics", "tour", "code", "limits"]}):
            with self.subTest(extra), mock.patch.object(generate, "ask", return_value=json.dumps({**BRIEF, **extra})), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(RuntimeError):
                    generate.write_brief(self.repo, lambda brief: None)

    def test_key_is_not_sent_to_another_server(self):
        seen = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.headers["Authorization"])
                self.send_response(200)
                self.end_headers()

            def do_POST(self):
                self.send_response(302)
                self.send_header("Location", f"http://localhost:{other.server_port}/")
                self.end_headers()

            def log_message(self, *_):
                pass

        first, other = (http.server.HTTPServer(("127.0.0.1", 0), Handler) for _ in range(2))
        for server in (first, other):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
        with mock.patch.dict(os.environ, {"AI_COMMAND": "", "AI_BASE_URL": f"http://127.0.0.1:{first.server_port}", "AI_MODEL": "m", "AI_API_KEY": "k"}):
            with self.assertRaisesRegex(RuntimeError, "otro servidor"):
                generate.ask("hola")
        self.assertEqual(seen, [])

    def test_openai_compatible_api(self):
        seen = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                seen.update(path=self.path, auth=self.headers["Authorization"], body=json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                answer = json.dumps({"choices": [{"message": {"content": f"Aquí va:\n```svg\n{ART}\n```"}}]}).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(answer)

            def log_message(self, *_):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        env = {"AI_COMMAND": "", "AI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1", "AI_MODEL": "m", "AI_API_KEY": "k"}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(generate.draw_art(BRIEF, self.repo), ART)
        self.assertEqual((seen["path"], seen["auth"], seen["body"]["model"]), ("/v1/chat/completions", "Bearer k", "m"))


if __name__ == "__main__":
    unittest.main()
