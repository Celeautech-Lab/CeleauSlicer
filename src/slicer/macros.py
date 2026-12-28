"""The macro language of the G-code of PrusaSlicer, OrcaSlicer and Bambu Studio.

Written from its public description (PrusaSlicer documentation, "Macro language"), so that the start,
change and end G-code that a user already has for a printer works here:

    {expression}  [name]  {if a} ... {elsif b} ... {else} ... {endif}  {local x = 1}

A name that is not known stops the slicing with its name: a missing value is never guessed.
"""

from __future__ import annotations

import math
import re

_TOKEN = re.compile(r"""\s*(?:(\d+\.\d*|\.\d+|\d+)|("(?:[^"\\]|\\.)*")|(\$?[A-Za-z_]\w*)|(=~|!~|==|!=|<>|<=|>=|&&|\|\||[-+*/%<>!?:()\[\],=;]))""")
_REGEX = re.compile(r"\s*/((?:[^/\\]|\\.)+)/")
_NAME = re.compile(r"[A-Za-z_]\w*")


class MacroError(ValueError):
    pass


class Unknown(MacroError):
    def __init__(self, name: str):
        super().__init__(f"the value “{name}” is not known")
        self.name = name


def _split(text: str) -> list[tuple[str, str]]:
    """[("text"|"code"|"name", content)]; braces inside strings do not count."""
    out, plain, at = [], [], 0
    while at < len(text):
        c = text[at]
        if c == "{":
            depth, k, quote = 1, at + 1, False
            while k < len(text) and depth:
                if quote:
                    if text[k] == "\\":
                        k += 1
                    elif text[k] == '"':
                        quote = False
                elif text[k] == '"':
                    quote = True
                elif text[k] in "{}":
                    depth += 1 if text[k] == "{" else -1
                k += 1
            if depth:
                raise MacroError(f"a brace is not closed: {text[at:at + 40]!r}")
            out += [("text", "".join(plain)), ("code", text[at + 1:k - 1])]
            plain, at = [], k
            continue
        if c == "[":
            m = re.compile(r"\[([A-Za-z_]\w*(?:\[[^\[\]]*\])?)\]").match(text, at)
            if m:
                out += [("text", "".join(plain)), ("name", m[1])]
                plain, at = [], m.end()
                continue
        plain.append(c)
        at += 1
    return [*out, ("text", "".join(plain))]


class _Parser:
    """Builds a function of the values: what is not needed is not evaluated."""

    def __init__(self, code: str):
        self.code, self.at, self.now = code, 0, None
        self._read()

    def _read(self) -> None:
        if not self.code[self.at:].strip():
            self.now, self.kind = None, "end"
            return
        m = _TOKEN.match(self.code, self.at)
        if not m:
            raise MacroError(f"not understood: {self.code[self.at:self.at + 40]!r}")
        self.at = m.end()
        self.kind = ("number", "string", "name", "sign")[m.lastindex - 1]
        self.now = m[m.lastindex]

    def take(self, *texts: str) -> str | None:
        if self.kind in ("sign", "name") and self.now in texts:
            got = self.now
            self._read()
            return got
        return None

    def need(self, text: str) -> None:
        if not self.take(text):
            raise MacroError(f"“{text}” is missing in {self.code.strip()[:60]!r}")

    def expression(self):
        test = self._or()
        if self.take("?"):
            yes = self.expression()
            self.need(":")
            no = self.expression()
            return lambda v: yes(v) if _true(test(v)) else no(v)
        return test

    def _or(self):
        a = self._and()
        while self.take("or", "||"):
            a = (lambda x, y: lambda v: _true(x(v)) or _true(y(v)))(a, self._and())
        return a

    def _and(self):
        a = self._equal()
        while self.take("and", "&&"):
            a = (lambda x, y: lambda v: _true(x(v)) and _true(y(v)))(a, self._equal())
        return a

    def _equal(self):
        a = self._sum()
        while self.kind == "sign" and self.now in ("==", "!=", "<>", "<", ">", "<=", ">=", "=~", "!~"):
            sign = self.now
            if sign in ("=~", "!~"):
                m = _REGEX.match(self.code, self.at)
                if not m:
                    raise MacroError("a pattern between two / is missing")
                self.at = m.end()
                self._read()
                a = (lambda x, p, no: lambda v: (re.fullmatch(p, str(_one(x(v), v))) is None) == no)(a, m[1], sign == "!~")
                continue
            self._read()
            a = (lambda x, y, s: lambda v: _compare(_one(x(v), v), _one(y(v), v), s))(a, self._sum(), sign)
        return a

    def _sum(self):
        a = self._product()
        while sign := self.take("+", "-"):
            a = (lambda x, y, s: lambda v: _count(_one(x(v), v), _one(y(v), v), s))(a, self._product(), sign)
        return a

    def _product(self):
        a = self._single()
        while sign := self.take("*", "/", "%"):
            a = (lambda x, y, s: lambda v: _count(_one(x(v), v), _one(y(v), v), s))(a, self._single(), sign)
        return a

    def _single(self):
        if self.take("-"):
            x = self._single()
            return lambda v: -_number(_one(x(v), v))
        if self.take("+"):
            return self._single()
        if self.take("not", "!"):
            x = self._single()
            return lambda v: not _true(_one(x(v), v))
        if self.take("("):
            x = self.expression()
            self.need(")")
            return x
        kind, now = self.kind, self.now
        if kind == "number":
            self._read()
            value = float(now) if "." in now else int(now)
            return lambda _v: value
        if kind == "string":
            self._read()
            value = re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m[1], m[1]), now[1:-1])
            return lambda _v: value
        if kind != "name":
            raise MacroError(f"not understood: {self.code.strip()[:60]!r}")
        self._read()
        if now in ("true", "false"):
            return lambda _v: now == "true"
        if now in _FUNCTIONS and self.kind == "sign" and self.now == "(":
            self._read()
            args = [self.expression()]
            while self.take(","):
                args.append(self.expression())
            self.need(")")
            work, low, high = _FUNCTIONS[now]
            if not low <= len(args) <= high:
                raise MacroError(f"{now}: wrong number of values")
            if now in ("size", "empty"):
                return lambda v: work(args[0](v))
            return lambda v: work(*(_one(a(v), v) for a in args))

        def name(v):
            if now not in v:
                raise Unknown(now)
            return v[now]
        if self.take("["):
            index = self.expression()
            self.need("]")

            def item(v):
                found = name(v)
                k = int(_number(_one(index(v), v)))
                return found if not isinstance(found, (list, tuple)) else found[k] if 0 <= k < len(found) else found[0] if found else ""
            return item
        return name


def _one(value, v):
    """A list used as a single value: the one of the filament in use."""
    if isinstance(value, (list, tuple)):
        k = int(v.get("current_extruder", 0))
        return value[k] if k < len(value) else value[0] if value else ""
    return value


def _true(value) -> bool:
    if isinstance(value, (list, tuple)):
        value = value[0] if value else False
    return value not in ("0", "false", "") if isinstance(value, str) else bool(value)


def _number(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    try:
        return int(value) if re.fullmatch(r"\s*-?\d+\s*", str(value)) else float(value)
    except ValueError:
        raise MacroError(f"{value!r} is not a number") from None


def _count(a, b, sign: str):
    if sign == "+" and (isinstance(a, str) or isinstance(b, str)):
        return show(a) + show(b)
    a, b = _number(a), _number(b)
    if sign in "/%" and b == 0:
        raise MacroError("division by zero")
    whole = isinstance(a, int) and isinstance(b, int)
    return a + b if sign == "+" else a - b if sign == "-" else a * b if sign == "*" else (
        (int(a / b) if whole else a / b) if sign == "/" else (int(math.fmod(a, b)) if whole else math.fmod(a, b)))


def _compare(a, b, sign: str) -> bool:
    if isinstance(a, str) != isinstance(b, str) or isinstance(a, bool) or isinstance(b, bool):
        try:
            a, b = _number(a), _number(b)
        except MacroError:
            a, b = show(a), show(b)
    if sign in ("==", "!=", "<>"):
        same = abs(a - b) < 1e-9 if isinstance(a, (int, float)) else a == b
        return same == (sign == "==")
    return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[sign]


def _digits(value, n, decimals=0, fill=" "):
    return f"{_number(value):{fill}>{int(n)}.{int(decimals)}f}"


_FUNCTIONS = {
    "min": (lambda *a: min(map(_number, a)), 1, 99), "max": (lambda *a: max(map(_number, a)), 1, 99),
    "int": (lambda a: int(_number(a)), 1, 1), "round": (lambda a: math.floor(_number(a) + 0.5), 1, 1), "floor": (lambda a: math.floor(_number(a)), 1, 1),
    "ceil": (lambda a: math.ceil(_number(a)), 1, 1), "abs": (lambda a: abs(_number(a)), 1, 1), "is_nil": (lambda a: a in ("nil", None, ""), 1, 1),
    "digits": (_digits, 2, 3), "zdigits": (lambda a, n, d=0: _digits(a, n, d, "0"), 2, 3),
    "size": (lambda a: len(a) if isinstance(a, (list, tuple)) else 1, 1, 1), "empty": (lambda a: not a, 1, 1),
    "one_of": (lambda a, *b: any(show(a) == show(x) for x in b), 2, 99)}


def show(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.5f}".rstrip("0").rstrip(".") if value % 1 else str(int(value))
    return str(value)


def _word(code: str) -> tuple[str, str]:
    m = re.match(r"\s*(if|elsif|else|endif|local|global)\b(.*)", code, re.S)
    return (m[1], m[2]) if m else ("", code)


def _statements(code: str, v: dict) -> str:
    """Expressions and assignments of one pair of braces, separated by semicolons."""
    out = []
    parser = _Parser(code)
    while parser.kind != "end":
        parser.take("local", "global")
        ahead = re.match(r"\s*=(?![=~])", parser.code[parser.at:]) if parser.kind == "name" else None
        if ahead:
            name = parser.now
            parser._read()
            parser.need("=")
            v[name] = parser.expression()(v)
        else:
            out.append(show(_one(parser.expression()(v), v)))
        if parser.kind != "end":
            parser.need(";")
    return "".join(out)


def evaluate(text: str, values: dict) -> str:
    """The G-code with its values. Raises MacroError, or Unknown with the name that is missing."""
    v, pieces = dict(values), _split(text)
    out: list[str] = []
    stack: list[list] = []               # [branch active, one branch was already taken, parent active]
    for kind, content in pieces:
        on = all(s[0] for s in stack)
        if kind == "text":
            if on:
                out.append(content)
            continue
        word, rest = _word(content) if kind == "code" else ("", content)
        if word == "if":
            yes = on and _true(_one(_test(rest)(v), v))
            stack.append([yes, yes, on])
        elif word in ("elsif", "else", "endif"):
            if not stack:
                raise MacroError(f"{{{word}}} without {{if}}")
            s = stack[-1]
            if word == "endif":
                stack.pop()
            else:
                s[0] = s[2] and not s[1] and (word == "else" or _true(_one(_test(rest)(v), v)))
                s[1] = s[1] or s[0]
        elif on:
            if kind == "name" and content not in v and (m := re.fullmatch(r"(\w+)_(\d+)", content)) and m[1] in v:
                content = f"{m[1]}[{m[2]}]"             # [temperature_0]: old way to choose a filament
            out.append(_statements(content, v))
    if stack:
        raise MacroError("{endif} is missing")
    return re.sub(r"\n[ \t]*(?:\n[ \t]*)+", "\n", "".join(out))


def _test(code: str):
    parser = _Parser(code)
    test = parser.expression()
    if parser.kind != "end":
        raise MacroError(f"not understood: {code.strip()[:60]!r}")
    return test


def names(text: str) -> set[str]:
    """Every name used, in the branches that are not taken too."""
    found: set[str] = set()
    for kind, content in _split(text):
        if kind == "name":
            found.update(_NAME.findall(content))
        elif kind == "code":
            code = re.sub(r"[=!]~\s*/(?:[^/\\]|\\.)+/", "", re.sub(r'"(?:[^"\\]|\\.)*"', "", _word(content)[1]))
            found.update(_NAME.findall(code))
    return found - set(_FUNCTIONS) - {"and", "or", "not", "true", "false", "local", "global"}
