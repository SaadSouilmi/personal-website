#!/usr/bin/env python3
"""Build or preview the Markdown homepage."""

from argparse import ArgumentParser
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "index.md"
RENDERER = ROOT / "theme" / "render.py"

LIVE_RELOAD = """  <script>
    (() => {
      const revision = "@@REVISION@@";
      async function checkForUpdate() {
        try {
          const response = await fetch("/__preview/revision", { cache: "no-store" });
          if (response.ok && await response.text() !== revision) {
            location.reload();
            return;
          }
        } catch {
          // Retry when the preview server becomes available again.
        }
        setTimeout(checkForUpdate, 1000);
      }
      setTimeout(checkForUpdate, 1000);
    })();
  </script>
"""


def render(source, output):
    subprocess.run(
        [sys.executable, str(RENDERER), str(source), "--output-dir", str(output)],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def build():
    output = ROOT / "dist"
    render(SOURCE, output)
    if (ROOT / "media").is_dir():
        shutil.copytree(ROOT / "media", output / "media", dirs_exist_ok=True)
    print(output / "index.html")


def preview(port):
    with TemporaryDirectory(prefix="personal-website-") as directory:
        workdir = Path(directory)
        draft = workdir / "index.md"
        output = workdir / "site"
        lock = Lock()

        def render_preview(source):
            draft.write_bytes(source)
            render(draft, output)
            revision = sha256(source).hexdigest()
            html = (output / "index.html").read_text(encoding="utf-8")
            script = LIVE_RELOAD.replace("@@REVISION@@", revision)
            body, closing_tag, tail = html.rpartition("</body>")
            page = body + script + closing_tag + tail
            return revision, page.encode("utf-8")

        last_source = SOURCE.read_bytes()
        current = render_preview(last_source)

        class PreviewHandler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=output, **kwargs)

            def translate_path(self, path):
                file = Path(super().translate_path(path))
                relative = file.relative_to(output)
                return str(ROOT / relative if relative.parts[:1] == ("media",) else file)

            def log_request(self, code="-", size="-"):
                if urlsplit(self.path).path != "/__preview/revision":
                    super().log_request(code, size)

            def do_GET(self):
                nonlocal current, last_source
                path = urlsplit(self.path).path
                if path not in {"/", "/index.html", "/__preview/revision"}:
                    super().do_GET()
                    return

                with lock:
                    try:
                        source = SOURCE.read_bytes()
                        if source != last_source:
                            last_source = source
                            current = render_preview(source)
                    except (OSError, subprocess.CalledProcessError) as error:
                        print(f"Preview kept the last successful render. {error}", file=sys.stderr)
                    revision, page = current

                if path == "/__preview/revision":
                    content_type, body = "text/plain", revision.encode("ascii")
                else:
                    content_type, body = "text/html; charset=utf-8", page
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

        with ThreadingHTTPServer(("127.0.0.1", port), PreviewHandler) as server:
            print(f"Preview at http://127.0.0.1:{server.server_port}/", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="Generate dist/index.html")
    preview_command = commands.add_parser("preview", help="Start a live local preview")
    preview_command.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    try:
        if args.command == "build":
            build()
        else:
            preview(args.port)
    except subprocess.CalledProcessError as error:
        return error.returncode
    except OSError as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
