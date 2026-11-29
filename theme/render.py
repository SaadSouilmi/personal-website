#!/usr/bin/env python3
"""Render a Markdown post with the CRandom blog layout."""
import argparse
from html import escape, unescape
from pathlib import Path
import re
import shutil
import subprocess


STARTER = Path(__file__).resolve().parent / "starter"
CODE_STYLE = {
    "kw": "keyword", "cf": "keyword", "im": "keyword", "pp": "keyword",
    "dt": "type", "bu": "builtin-type", "fu": "function", "op": "operator",
    "dv": "number", "bn": "number", "fl": "number", "cn": "constant",
    "st": "string", "vs": "string", "ss": "string", "ch": "character",
    "co": "comment", "cv": "comment", "do": "comment", "an": "comment",
}


def style_code(block):
    code = re.sub(
        r'^<span id="cb\d+-\d+"><a href="#cb\d+-\d+"[^>]*></a>(.*)</span>$',
        r'\1', block["code"], flags=re.M,
    )
    code = re.sub(
        r'class="([a-z]+)"',
        lambda token: f'class="cpp-{CODE_STYLE.get(token[1], "punctuation")}"',
        code,
    )
    return (f'<pre tabindex="0"><code class="language-{block["language"]}">'
            f'{code}</code></pre>')


def style_article(body):
    body = re.sub(
        r'<div class="sourceCode" id="cb\d+"><pre class="sourceCode[^"]*">'
        r'<code class="sourceCode (?P<language>[^"]+)">(?P<code>.*?)</code></pre></div>',
        style_code, body, flags=re.S,
    )
    body = re.sub(r'<pre(?=[ >])(?![^>]*\btabindex=)', '<pre tabindex="0"', body)
    body = re.sub(
        r'<p>(<math display="block"[^>]*>(?:(?!</math>).)*</math>)</p>',
        r'<div class="equation">\n  \1\n</div>', body, flags=re.S,
    )
    body = re.sub(
        r'^<p>(<img\b[^>]*>)</p>$',
        r'<figure class="post-figure">\n  \1\n</figure>', body, flags=re.M,
    )
    return re.sub(
        r'(^<table(?: [^>]*)?>.*?^</table>$)',
        r'<div class="table-wrap">\n\1\n</div>', body, flags=re.M | re.S,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markdown", type=Path, help="Markdown source with a leading H1")
    parser.add_argument("--output-dir", type=Path, help="Defaults to the draft's directory")
    parser.add_argument("--title", help="Use this title instead of the draft's leading H1")
    parser.add_argument("--subtitle", default="")
    parser.add_argument("--description", default="")
    args = parser.parse_args()
    if args.markdown.suffix.lower() not in {".md", ".markdown"}:
        parser.error("Pass a Markdown source file.")
    if shutil.which("pandoc") is None:
        parser.error("Pandoc is required to render the Markdown.")

    body = subprocess.run(
        ["pandoc", "-f", "gfm+tex_math_dollars", "-t", "html5", "--mathml",
         "--preserve-tabs", "--wrap=none", str(args.markdown)],
        check=True, stdout=subprocess.PIPE, text=True, encoding="utf-8",
    ).stdout
    leading = re.match(r'\s*<h1(?: id="([^"]+)")?>(.*?)</h1>\s*', body, re.S)
    if leading is None and not args.title:
        parser.error("Add a leading H1 to the draft, or pass --title.")

    heading = leading[2] if leading else ""
    title_text = re.sub(r'<annotation\b[^>]*>.*?</annotation>', '', heading, flags=re.S)
    title = args.title or unescape(re.sub(r'<[^>]*>', '', title_text)).strip()
    if leading:
        body = body[leading.end():]

    values = {
        "TITLE": escape(title),
        "TITLE_ID": (leading[1] if leading else None) or "post-title",
        "HEADING": escape(args.title) if args.title else heading,
        "DESCRIPTION": escape(args.description),
        "SUBTITLE": (f'        <p class="subtitle">{escape(args.subtitle)}</p>\n'
                     if args.subtitle else ""),
        "BODY": style_article(body).rstrip(),
    }
    shell = (STARTER / "index.html").read_text(encoding="utf-8")
    page = re.sub(r"@@([A-Z_]+)@@", lambda marker: values[marker[1]], shell)
    destination = args.output_dir or args.markdown.parent
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copytree(STARTER / "assets", destination / "assets", dirs_exist_ok=True)
    shutil.copy2(STARTER / ".nojekyll", destination / ".nojekyll")
    output = destination / "index.html"
    output.write_text(page, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
