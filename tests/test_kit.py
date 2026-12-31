import contextlib
import copy
import http.server
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from readme_kit import generate
from readme_kit.__main__ import refresh
from readme_kit.assemble import END, START, insert
from readme_kit.collect import inspect, parse_slug, safe_file
from readme_kit.history import REFRESH, buckets, commit_days
from readme_kit.scenes import pick, render
from readme_kit.verify import Rejected, check_art, check_brief, check_files

ROOT = Path(__file__).resolve().parent.parent
README = "# demo\n\nOrdena facturas en 3 pasos.\n\n![Panel con 8 salas](shot.png)\n\nBajó de 10.900 a 1.800 tokens. Una respuesta vacía obtiene 50.\n"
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
        for args in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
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


class PickTest(Case):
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
        from datetime import date, timedelta

        unit, bars = buckets([date(2025, 1, 1) + timedelta(days=i) for i in range(365)])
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
        # El texto sigue en el bloque del kit, pero el proyecto ya no lo afirma.
        readme.write_text(readme.read_text(encoding="utf-8").replace("Ordena facturas en 3 pasos.\n", "Ordena recibos.\n"), encoding="utf-8")
        with self.assertRaises(Rejected):
            refresh(self.path)

    def test_generated_files_are_not_evidence(self):
        self.brief["tagline"]["evidence"] = {"file": "assets/readme/source/brief.json", "quote": "Ordena facturas en 3 pasos"}
        self.rejects("no sirve como fuente", check_brief, self.brief, self.repo)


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
