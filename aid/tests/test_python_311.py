"""Every Python file of aid/ is read by Python 3.11, the oldest version that the manual names (section 3.1). The suite mostly runs on a newer
Python, which takes more inside the braces of an f-string than 3.11 does: one such line keeps the whole tool from starting there."""
import ast
import io
import sys
import tokenize
from pathlib import Path

import pytest

AID = Path(__file__).parents[1]


def refused(source: str) -> str:
    """What Python 3.11 refuses in a source text, with its line, or an empty text. On Python 3.11 its own reading says so. A newer Python reads
    the text by the grammar of 3.11, which leaves the f-strings out, and then looks inside their braces: 3.11 takes no backslash there, no
    comment, no quote of the kind that the f-string stands in, and no new line unless the f-string stands in three quotes."""
    try:
        ast.parse(source, feature_version=(3, 11))
        compile(source, "source", "exec", dont_inherit=True)
    except SyntaxError as error:
        return f"line {error.lineno}: {error.msg}"
    if sys.version_info < (3, 12):
        return ""
    around, last = [], None                      # the quotes of the f-strings that a token stands in, and the token before it
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.FSTRING_END:
            around.pop()
        elif token.type != tokenize.FSTRING_MIDDLE:
            for quote in around:
                if "\\" in token.string or token.type == tokenize.COMMENT or quote in token.string:
                    return f"line {token.start[0]}: {token.string!r} inside the braces of an f-string"
                if len(quote) == 1 and token.start[0] != last.end[0]:
                    return f"line {token.start[0]}: a new line inside the braces of an f-string"
            if token.type == tokenize.FSTRING_START:
                around.append(token.string.lstrip("rRfFbBuU"))
        last = token
    return ""


@pytest.mark.parametrize("source", [
    'x = f"{a.sub(r"<b>\\g<0></b>", c)}"', "x = f'{a.sub(r\"<b>\\g<0></b>\", c)}'", 'x = f"{"\\n".join(a)}"', 'x = f"{a["b"]}"', "x = f'{a['b']}'",
    'x = f"{f"{a}"}"', 'x = f"""{a  # why\n}"""', 'x = f"{\n    a}"', 'x = f"{a:{"b"}}"', "type X = int", "def f[T](a: T) -> T: ...",
], ids=str)
def test_what_python_311_refuses_is_found(source):
    assert refused(source)


@pytest.mark.parametrize("source", [
    "x = f'{a[\"b\"]}\\n'", 'x = f"\\n{a}\\t{b!r:>{c}}"', 'x = f"""{a["b"]}\n{\n    c}"""', "x = f'{f\"{a}\"}'", 'x = f"{{\\t}}{a:%d-%m}"', 'x = rf"\\d{a}"',
    'x = (f"{a}"  # why\n     f"{b}")', "x = f'{a}' + \"\\n\" + '#'", 'x = f"{a}" "\\n"',
], ids=str)
def test_what_python_311_takes_is_not_named(source):
    assert refused(source) == ""


def test_python_311_reads_every_file():
    files = sorted(AID.rglob("*.py"))
    assert len(files) > 300
    found = {path.relative_to(AID).as_posix(): refused(path.read_text(encoding="utf-8")) for path in files}
    assert {name: what for name, what in found.items() if what} == {}
