"""A small Markdown to HTML converter: only what the pages of this repository use."""
import html
import re

REPOSITORY = "https://github.com/vMarc64/local-coding-bench"
BLOB = REPOSITORY + "/blob/main/"
NAMES = {"HOW_TO_READ.md": "How to read", "ANALYSIS.md": "What I conclude", "RESULTS.md": "the results"}


def esc(text):
    return html.escape(str(text))


class Markdown:
    """`pages` maps each anchor of RESULTS.md to its address on the site; `missing` keeps the unknown ones."""

    def __init__(self, pages):
        self.pages = pages
        self.missing = set()
        self.here = "RESULTS.md"  # the file being converted: where a bare #anchor leads

    def url(self, target):
        page, _, anchor = target.partition("#")
        page = page or self.here
        if page == "RESULTS.md":
            if anchor and anchor not in self.pages:
                self.missing.add(anchor)
            return self.pages.get(anchor, "index.html")
        for name, own in (("HOW_TO_READ.md", "how-to-read.html"), ("ANALYSIS.md", "conclusions.html")):
            if page == name:
                return own + ("#" + anchor if anchor else "")
        return target if "://" in target else BLOB + target

    def _link(self, m):
        url = self.url(html.unescape(m[2]))
        return f'<a href="{html.escape(url)}">{m[1] if "://" in url else NAMES.get(m[1], m[1])}</a>'

    def inline(self, text):
        codes = []

        def keep(m):
            codes.append(m[1])
            return f"\0{len(codes) - 1}\0"

        text = re.sub(r"`([^`]+)`", keep, text).replace("\\|", "|")
        text = html.escape(text).replace("&lt;br&gt;", "<br>")
        text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", self._link, text)
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        return re.sub("\0(\\d+)\0", lambda m: f"<code>{html.escape(codes[int(m[1])])}</code>", text)

    def table(self, lines):
        head, _, *body = [[c.strip() for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])] for line in lines]
        top = "".join(f"<th>{self.inline(c)}</th>" for c in head)
        rows = "".join("<tr>" + "".join(
            f'<td{" class=none" if c.startswith(("not ", "does not")) else ""}>{self.inline(c)}</td>' for c in row)
            + "</tr>" for row in body)
        return (f'<div class="scroll"><table>{f"<thead><tr>{top}</tr></thead>" if any(head) else ""}'
                f"<tbody>{rows}</tbody></table></div>")

    def _quote(self, lines):
        paragraphs = " ".join(line.lstrip("> ") or "\1" for line in lines).split("\1")
        return "<blockquote>" + "".join(f"<p>{self.inline(p)}</p>" for p in paragraphs if p.strip()) + "</blockquote>"

    def _list(self, block):
        tag = "ul" if block[0] == "-" else "ol"
        items = [re.sub(r"\s*\n\s*", " ", re.sub(r"^(- |\d+\. )", "", item))
                 for item in re.split(r"\n(?=- |\d+\. )", block)]
        return f"<{tag}>" + "".join(f"<li>{self.inline(item)}</li>" for item in items) + f"</{tag}>"

    def file(self, name, text):
        self.here = name
        try:
            return self.convert(text)
        finally:
            self.here = "RESULTS.md"

    def convert(self, text):
        """An `<a id>` line followed by a title opens a section with this id, up to the next one."""
        out, anchor, is_open = [], None, False
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        for block in re.split(r"\n\s*\n", text.strip()):
            block = block.strip("\n")
            lines = block.split("\n")
            found = re.fullmatch(r'<a id="([^"]+)"></a>', block.strip())
            if found:
                anchor = found[1]
                continue
            title = re.match(r"(#+) (.+)", block)
            if title:
                level = min(6, len(title[1]))
                if is_open and (anchor or level <= 2):
                    out.append("</section>")
                    is_open = False
                if anchor:
                    out.append(f'<section class="entry" id="{anchor}">')
                    anchor, is_open = None, True
                words, _, day = title[2].partition(" · ")
                out.append(f"<h{level}>{self.inline(words)}{f' <small>{day}</small>' if day else ''}</h{level}>")
                if len(lines) > 1:
                    out.append(self.convert("\n".join(lines[1:])))
            elif block.startswith("|"):
                out.append(self.table(lines))
            elif re.match(r"</?details>|<summary>", block):
                out.append(block)
            elif block.startswith(">"):
                out.append(self._quote(lines))
            elif re.match(r"(- |\d+\. )", block):
                out.append(self._list(block))
            else:
                out.append(f"<p>{self.inline(' '.join(line.strip() for line in lines))}</p>")
        if is_open:
            out.append("</section>")
        return "\n".join(out)
