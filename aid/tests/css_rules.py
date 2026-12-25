"""Reads style rules in the tests: the rules of a text of CSS by the condition of the @media rule they stand in, the declarations of
one selector, and the bans that every style rule of the review page keeps (check_bans)."""
import re


def blocks(css: str) -> dict[str, list[tuple[str, dict[str, str]]]]:
    """The style rules of css without its comments, by the condition of the @media rule they stand in ("" for none), each as (its
    selector, its declarations by name), in their order."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found: dict[str, list] = {}
    media, last, inside = "", 0, False                # inside: between the braces of one rule
    for at, char in enumerate(css):
        if char == "{":
            head = " ".join(css[last:at].split())
            if head.startswith("@media"):
                media = head[len("@media"):].strip()
            else:
                inside = True
            last = at + 1
        elif char == "}":
            if inside:
                found.setdefault(media, []).append((head, declarations(css[last:at])))
            else:
                media = ""
            inside, last = False, at + 1
    assert not media and not css[last:].strip(), css[last:][:80]
    return found


def declarations(body: str) -> dict[str, str]:
    """The declarations of the body of one rule by name; a semicolon inside brackets (an address of data) ends none."""
    found = {}
    for part in filter(None, (piece.strip() for piece in re.split(r";(?![^()]*\))", body))):
        name, value = (piece.strip() for piece in part.split(":", 1))
        found[name] = value
    return found


def selectors(head: str) -> list[str]:
    """The selectors of a selector list, split at its commas outside brackets (those of :is() and :has() stay in their selector)."""
    parts, depth, last = [], 0, 0
    for at, char in enumerate(head):
        depth += {"(": 1, ")": -1}.get(char, 0)
        if char == "," and not depth:
            parts.append(head[last:at].strip())
            last = at + 1
    return parts + [head[last:].strip()]


def arguments(head: str, name: str) -> list[str]:
    """What stands between the brackets of each `name` (":has(") in a selector, with the brackets inside it."""
    found = []
    for start in (match.end() for match in re.finditer(re.escape(name), head)):
        depth, at = 1, start
        while depth:
            depth += {"(": 1, ")": -1}.get(head[at], 0)
            at += 1
        found.append(head[start:at - 1])
    return found


def rule(css: str, selector: str, media: str = "") -> dict[str, str]:
    """The declarations of the rules whose selector list holds `selector`, in `media`, merged in their order. No such rule fails."""
    merged: dict[str, str] = {}
    for head, body in blocks(css).get(media, []):
        if selector in selectors(head):
            merged |= body
    assert merged, (selector, media)
    return merged


BANNED = ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http:", "https:", "@import", "rgb(", "rgba(", "hsl(")
PAINTED = ("color", "background", "background-color", "border-color", "outline-color", "border", "box-shadow", "outline")


def check_bans(css: str, *, pictures: bool = False) -> None:
    """The bans of the page's style rules: no colour as a value (a look sets the variables --ia-*), nothing fetched, no !important, no
    clip-path, no overflow: hidden, no rule for a dark PC, no :has() inside a :has(), which is no selector, so that the browser
    leaves the whole rule out without a word; and in a rule inside @media no root (the page library keeps only its own
    copy with its prefix there), no comma inside brackets (it splits a selector list at every comma) and no colour, except in forced
    colours (a new look repeats the colours of the top-level rules last, so a colour inside @media would lose in it). With
    pictures=True an address of data may stand in a rule, as the icons of the bar do."""
    plain = re.sub(r'url\("data:image/svg\+xml,[^"]*"\)', "none", css) if pictures else css
    assert "url(" not in plain
    for banned in BANNED:
        assert banned not in plain, banned
    for media, listed in blocks(plain).items():
        for head, body in listed:
            assert not any(":has(" in inner for inner in arguments(head, ":has(")), (media, head)
            for name, value in body.items():
                assert not re.search(r"#[0-9a-fA-F]{3,8}\b", value), (head, name, value)
                if media and "forced-colors" not in media and name in PAINTED:
                    assert value in ("none", "0", "transparent") or name in ("border", "outline") and value == "0", (media, head, name, value)
            if media:
                assert not head.startswith((":root", "html", "body", ".gradio-container")), (media, head)
                assert all("," not in piece for piece in re.findall(r"\(([^()]*)\)", head)), (media, head)
