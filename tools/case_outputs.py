"""Find what a checker rejects in the sources of cases, with a small model.

A scenario that publishes a list literal without a written type, such as
`output: [conf.error.code, conf.changed]`, gives the list the common type of
its elements (language.md, section 4.11). A string and a `bool?` have none, so
a conforming checker rejects the scenario before it runs. check_cases.py calls
`output_list_errors` for the source of every run and evaluate case.

A value that can be null, such as the `error` of a result or the output of
`fs.stat`, takes no field read and no index before a test narrows it
(language.md, sections 5.7 and 8.7): `conf.error.code` alone is `RCL2304`,
`conf.error.code if conf.failed else ""` is not. `nullable_read_errors`
finds such reads on the names that the model can type. It knows the tests of
section 8.7 on one line, in a conditional or after `and` or `or`, and in the
`when` of an operation, a group or a comprehension around the read.

Such a value is no operand of an operator such as `or`, no condition and no
insertion `$(...)` either: `when: written.changed or removed.changed` is
`RCL2304` twice, because `changed` is a `bool?`. `nullable_operand_errors`
finds these places in the parse of the source, and uses the same tests.

The check types the elements of such a list with a small model of the
checker: literals, operators, the standard functions, parameters, the entries
of `values` blocks on one line, and the results of operations with the fields
of their contracts. An element that this model cannot type is reported too, so
that every untyped output list of the suite is either typed here or written
with its type, as in `output: list[any] = [...]`.
"""

import re

from check_yaml import load
from grammar_review import Chart, ScanError, parts, scan, tree_nodes

# The fields that every result has (operations.md, section 1).
COMMON_FIELDS = {
    "status": "string", "outcome": "string", "succeeded": "bool", "failed": "bool",
    "skipped": "bool", "changed": "bool?", "attempts": "int", "duration": "duration",
    "error": "Error?",
}

# The result types of the standard functions that the cases call
# (contracts/functions.yaml). A value "first" is the type of the first
# argument, "element" its element type, "common" the common type of all
# arguments, and "typearg" the type argument.
FUNCTIONS = {
    "len": "int", "trim": "string", "lower": "string", "upper": "string", "join": "string",
    "replace": "string", "contains": "bool", "startsWith": "bool", "endsWith": "bool",
    "split": "list[string]", "lines": "list[string]", "keys": "list[string]",
    "regex.matches": "bool", "regex.find": "list[string]", "regex.findAll": "list[list[string]]",
    "regex.replace": "string", "regex.split": "list[string]", "regex.escape": "string",
    "json": "string", "yaml": "string", "sha256": "string", "base64.encode": "string",
    "base64.decode": "bytes", "hex.encode": "string", "hex.decode": "bytes",
    "quote.sh": "string", "quote.rcl": "string", "escape.html": "string",
    "escape.xml": "string", "escape.url": "string", "expose": "first",
    "version.lt": "bool", "version.le": "bool", "version.eq": "bool", "version.ge": "bool",
    "version.gt": "bool", "concat": "first", "unique": "first", "reverse": "first",
    "sort": "first", "take": "first", "drop": "first", "flatten": "element",
    "first": "element", "last": "element", "at": "element", "min": "common", "max": "common",
    "floor": "int", "ceil": "int", "round": "int", "parse": "typearg", "convert": "typearg",
    "json.decode": "typearg", "yaml.decode": "typearg",
    "default": "common",
}

TOKEN = re.compile(r"""
    (?P<space>\s+)
  | (?P<duration>(?:\d+(?:\.\d+)?(?:ns|us|ms|h|m|s))+(?![\w.]))
  | (?P<float>\d+\.\d+(?:[eE][+-]?\d+)?|\d+[eE][+-]?\d+)
  | (?P<int>0o[0-7]+|\d+)
  | (?P<string>'(?:''|[^'])*')
  | (?P<name>[A-Za-z_]\w*)
  | (?P<op>\?\?|==|!=|<=|>=|\|>|[-+*/%<>()\[\]{},.:=?])
""", re.VERBOSE)

KEYWORDS = {"and", "or", "not", "in", "is", "has", "if", "else", "for", "when", "null",
            "true", "false"}


class Unknown(Exception):
    """The model cannot type an expression."""


def quoted_end(text, i):
    """The index after the string in double quotes that starts at i. An
    insertion $(...) can hold strings of its own."""
    i += 1
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
        elif c == '"':
            return i + 1
        elif text.startswith("$(", i):
            i += 2
            depth = 1
            while depth and i < len(text):
                if text[i] == '"':
                    i = quoted_end(text, i)
                    continue
                if text[i] == "'":
                    i = text.index("'", i + 1) + 1
                    continue
                depth += {"(": 1, ")": -1}.get(text[i], 0)
                i += 1
        else:
            i += 1
    raise Unknown("a string without its end")


def typed_record_type(text):
    """The type of a typed block or of a typed record literal (language.md,
    section 4.4): the text before the colon that ends the line, or before
    the opening brace. None for another text."""
    if not re.match(r"[A-Za-z_]", text):
        return None
    end = 0
    depth = 0
    while end < len(text):
        char = text[end]
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
        elif depth == 0 and not (char.isalnum() or char in "_.?"):
            break
        end += 1
    rest = text[end:].strip()
    if rest == ":" or rest.startswith("{"):
        return text[:end]
    return None


def tokens(text):
    out = []
    i = 0
    while i < len(text):
        if text[i] == '"':
            j = quoted_end(text, i)
            out.append(("string", text[i:j]))
            i = j
            continue
        m = TOKEN.match(text, i)
        if not m:
            raise Unknown(f"cannot read {text[i:i + 10]!r}")
        i = m.end()
        kind = m.lastgroup
        if kind != "space":
            value = m.group()
            out.append(("kw" if kind == "name" and value in KEYWORDS else kind, value))
    out.append(("end", ""))
    return out


class Parser:
    """A parser for the expressions of language.md, chapter 8, as trees."""

    def __init__(self, text):
        self.toks = tokens(text)
        self.i = 0

    def peek(self, offset=0):
        return self.toks[self.i + offset]

    def take(self, value=None):
        tok = self.toks[self.i]
        if value is not None and tok[1] != value:
            raise Unknown(f"expected {value!r}, found {tok[1]!r}")
        self.i += 1
        return tok

    def at(self, *values):
        return self.peek()[1] in values and self.peek()[0] in ("op", "kw")

    def parse(self):
        tree = self.conditional()
        if self.peek()[0] != "end":
            raise Unknown(f"unexpected {self.peek()[1]!r}")
        return tree

    def conditional(self):
        tree = self.fallback()
        if self.at("if"):
            self.take()
            cond = self.fallback()
            self.take("else")
            return ("if", tree, cond, self.conditional())
        return tree

    def fallback(self):
        tree = self.disjunction()
        if self.at("??"):
            self.take()
            return ("??", tree, self.fallback())
        return tree

    def disjunction(self):
        tree = self.conjunction()
        while self.at("or"):
            self.take()
            tree = ("bool", tree, self.conjunction())
        return tree

    def conjunction(self):
        tree = self.negation()
        while self.at("and"):
            self.take()
            tree = ("bool", tree, self.negation())
        return tree

    def negation(self):
        if self.at("not"):
            self.take()
            return ("bool", self.negation())
        return self.comparison()

    def comparison(self):
        tree = self.additive()
        if self.at("==", "!=", "<", "<=", ">", ">=", "in"):
            self.take()
            return ("bool", tree, self.additive())
        if self.at("not") and self.peek(1)[1] == "in":
            self.take()
            self.take()
            return ("bool", tree, self.additive())
        if self.at("is"):
            self.take()
            depth = 0
            while self.peek()[0] != "end":
                if depth == 0 and self.at(",", ")", "]", "and", "or", "if", "else", "for", "when"):
                    break
                depth += {"[": 1, "]": -1}.get(self.take()[1], 0)
            return ("bool", tree)
        if self.at("has"):
            self.take()
            self.take("value")
            return ("bool", tree)
        return tree

    def additive(self):
        tree = self.multiplicative()
        while self.at("+", "-"):
            op = self.take()[1]
            tree = ("arith", op, tree, self.multiplicative())
        return tree

    def multiplicative(self):
        tree = self.unary()
        while self.at("*", "/", "%"):
            op = self.take()[1]
            tree = ("arith", op, tree, self.unary())
        return tree

    def unary(self):
        if self.at("-"):
            self.take()
            return ("neg", self.unary())
        return self.postfix()

    def postfix(self):
        tree = self.primary()
        while True:
            if self.at("."):
                self.take()
                tree = ("field", tree, self.take()[1])
            elif self.at("["):
                self.take()
                index = self.conditional()
                self.take("]")
                tree = ("index", tree, index)
            else:
                return tree

    def type_text(self):
        depth = 0
        parts = []
        while True:
            tok = self.peek()
            if tok[1] == "[":
                depth += 1
            elif tok[1] == "]":
                if depth == 0:
                    break
                depth -= 1
            parts.append(tok[1])
            self.take()
        return "".join(p if p != "," else ", " for p in parts)

    def primary(self):
        kind, value = self.take()
        if kind == "int":
            return ("lit", "int" if value.startswith("0o") else "intlit")
        if kind == "float":
            return ("lit", "float")
        if kind == "duration":
            return ("lit", "duration")
        if kind == "string":
            return ("lit", "string")
        if kind == "kw" and value in ("true", "false"):
            return ("lit", "bool")
        if kind == "kw" and value == "null":
            return ("lit", "null")
        if value == "(":
            tree = self.conditional()
            self.take(")")
            return ("paren", tree)
        if value == "[":
            return self.list_literal()
        if value == "{":
            return self.braces(None)
        if kind == "name":
            typed = self.typed_braces(value)
            if typed is not None:
                return typed
            name = value
            while self.at(".") and self.peek(1)[0] == "name" and (
                    self.peek(2)[1] in ("(", "[") and self.is_call_ahead()):
                self.take()
                name += "." + self.take()[1]
            typearg = None
            if self.at("[") and self.is_call_ahead():
                self.take()
                typearg = self.type_text()
                self.take("]")
            if self.at("("):
                self.take()
                args = []
                while not self.at(")"):
                    if self.peek()[0] == "name" and self.peek(1)[1] == ":":
                        self.take()
                        self.take()
                        self.conditional()
                    else:
                        args.append(self.conditional())
                    if not self.at(")"):
                        self.take(",")
                self.take(")")
                return ("call", name, typearg, args)
            if typearg is not None:
                raise Unknown("a type argument without a call")
            return ("name", name)
        raise Unknown(f"unexpected {value!r}")

    def typed_braces(self, first):
        """After the first name of a type: the braces that follow the type
        (language.md, section 4.4), or None if no brace follows it."""
        j = self.i
        while self.toks[j][1] == "." and self.toks[j + 1][0] == "name":
            j += 2
        if self.toks[j][1] == "[":
            depth = 0
            while j < len(self.toks):
                depth += {"[": 1, "]": -1}.get(self.toks[j][1], 0)
                j += 1
                if depth == 0:
                    break
        if self.toks[j][1] == "?":
            j += 1
        if self.toks[j][1] != "{":
            return None
        parts = [first]
        while self.i < j:
            parts.append(self.take()[1])
        self.take("{")
        return self.braces("".join(p if p != "," else ", " for p in parts))

    def braces(self, typ):
        """The rest of braces after "{". Braces without a type and without
        a field have no type of their own (section 11.2)."""
        entries = 0
        while not self.at("}"):
            if self.peek(1)[1] == ":":
                self.take()
                self.take(":")
            self.conditional()
            entries += 1
            if not self.at("}"):
                self.take(",")
        self.take("}")
        return ("braces", typ, entries)

    def is_call_ahead(self):
        """At "[" or a dotted name: whether a call with "(" follows."""
        depth = 0
        j = self.i
        while j < len(self.toks):
            value = self.toks[j][1]
            if value == "[":
                depth += 1
            elif value == "]":
                depth -= 1
                if depth == 0:
                    return self.toks[j + 1][1] == "("
            elif value == "(" and depth == 0:
                return True
            elif depth == 0 and value != "." and self.toks[j][0] != "name":
                return False
            j += 1
        return False

    def list_literal(self):
        if self.at("]"):
            self.take()
            return ("list", [])
        first = self.conditional()
        if self.at("for"):
            self.take()
            var = self.take()[1]
            self.take("in")
            source = self.conditional()
            cond = None
            if self.at("when"):
                self.take()
                cond = self.conditional()
            self.take("]")
            return ("comp", first, var, source, cond)
        items = [first]
        while self.at(","):
            self.take()
            if self.at("]"):
                break
            items.append(self.conditional())
        self.take("]")
        return ("list", items)


def strip_nullable(t):
    return t[:-1] if t.endswith("?") else t


def element(t):
    t = strip_nullable(t)
    if t.startswith("list[") and t.endswith("]"):
        return t[5:-1]
    raise Unknown(f"no element type of {t}")


def common(a, b):
    """The common type of a and b (language.md, section 4.11), or None."""
    if a == b:
        return a
    if "any" in (a, b):
        return "any"
    pair = {a, b}
    if pair == {"intlit", "int"}:
        return "int"
    if pair == {"intlit", "float"}:
        return "float"
    if "null" in pair:
        other = (pair - {"null"}).pop()
        return other if other.endswith("?") else other + "?"
    if a.endswith("?") or b.endswith("?"):
        inner = common(strip_nullable(a), strip_nullable(b))
        return None if inner is None else (inner if inner.endswith("?") else inner + "?")
    if a == "list[]":
        return b if b.startswith("list[") else None
    if b == "list[]":
        return a if a.startswith("list[") else None
    if a == "{}":
        return b if b == "{}" or b.startswith("map[") else None
    if b == "{}":
        return a if a.startswith("map[") else None
    if a.startswith("list[") and b.startswith("list["):
        inner = common(a[5:-1], b[5:-1])
        return None if inner is None else f"list[{inner}]"
    return None


class Scope:
    """The names of one scenario and the types the model knows for them."""

    def __init__(self, source, contracts, types):
        self.contracts = contracts
        self.types = dict(types)
        self.names = {}
        self.constants = {}
        self.pending = {}
        lines = source.split("\n")
        self.read_types(lines)
        block = None
        for line in lines:
            imported = re.match(r"""^import\s+(["'])(std/[a-z0-9-]+)\1(?:\s+as\s+(\w+))?""", line)
            if imported:
                path, alias = imported.group(2, 3)
                self.constants[alias or path.split("/")[-1]] = types.get(path, {})
                continue
            m = re.match(r"^(?:primary\s+)?(?:param|secret)\s+(?:(?:single|command|utf8)\s+)?"
                         r"(\w+)\s*(?::\s*([^=]+?))?\s*(?:=\s*(.+))?$", line)
            if m and (m.group(2) or m.group(3)):
                name, typ, default = m.groups()
                if typ:
                    self.names[name] = typ.strip()
                else:
                    self.pending[name] = default.strip()
                block = None
                continue
            if re.match(r"^values:\s*$", line):
                block = "values"
                continue
            if block == "values":
                m = re.match(r"^    (\w+):\s*(.+)$", line)
                if m:
                    self.pending[m.group(1)] = m.group(2).strip()
                    continue
                if line.startswith("     ") or not line.strip():
                    continue
                block = None
            bare = re.sub(r'"(?:\\.|[^"\\])*"' + "|'(?:''|[^'])*'", '""', line)
            m = re.match(r"^\s*(@\[\w+\]:.*?\s)?([a-z][\w.]*)\b.*?\bas\s+(\w+)\b", bare)
            if m and not bare.lstrip().startswith(("import ", "#")):
                self.names[m.group(3)] = "result:" + m.group(2)

    def read_types(self, lines):
        current = None
        for line in lines:
            m = re.match(r"^type\s+(\w+):\s*$", line)
            if m:
                current = m.group(1)
                self.types[current] = {}
                continue
            if current:
                m = re.match(r"^    (\w+)(\??):\s*([^=]+?)\s*(?:=.*)?$", line)
                if m:
                    self.types[current][m.group(1)] = m.group(3)
                    continue
                if line.strip():
                    current = None

    def lookup(self, name, local):
        if name in local:
            return local[name]
        if name in self.names:
            return self.names[name]
        if name in self.pending:
            text = self.pending.pop(name)
            built = typed_record_type(text)
            if built is not None:
                # A typed block or a typed record literal: the type before
                # the colon or the brace.
                self.names[name] = built
            else:
                self.names[name] = self.type_of(Parser(text).parse(), {})
            return self.names[name]
        raise Unknown(f"the name {name}")

    def op_result(self, op):
        op = op.split(".", 1)[1] if op.split(".")[0] in ("local", "remote", "admin") else op
        if op == "exec.read":
            op = "exec"
        contract = self.contracts.get(op)
        if contract is None:
            raise Unknown(f"the operation {op}")
        return contract

    def field(self, owner, name):
        base = strip_nullable(owner)
        if base == "any":
            return "any"
        if base.startswith("list[result:") and name in ("iterations",):
            return base
        if base.startswith("result:"):
            if name == "iterations":
                return f"list[{base}]"
            if name in COMMON_FIELDS:
                return COMMON_FIELDS[name]
            fields = self.op_result(base[7:])
            if name in fields:
                return fields[name]
            if "output" in fields:
                return self.field(fields["output"], name)
            raise Unknown(f"the field {name} of {base}")
        if base.startswith("map["):
            return base[4:-1]
        record = self.types.get(base)
        if isinstance(record, dict) and name in record:
            return record[name]
        raise Unknown(f"the field {name} of {base}")

    def type_of(self, tree, local):
        kind = tree[0]
        if kind == "lit":
            return tree[1]
        if kind == "paren":
            return self.type_of(tree[1], local)
        if kind == "bool":
            for part in tree[1:]:
                self.type_of(part, local)
            return "bool"
        if kind == "name":
            return self.lookup(tree[1], local)
        if kind == "field":
            if tree[1] in (("name", "args"), ("name", "params")):
                return self.lookup(tree[2], local)
            if tree[1][0] == "name" and tree[1][1] not in local:
                members = self.constants.get(tree[1][1], {})
                if tree[2] in members:
                    return members[tree[2]]
            return self.field(self.type_of(tree[1], local), tree[2])
        if kind == "index":
            owner = strip_nullable(self.type_of(tree[1], local))
            if owner == "any":
                return "any"
            if owner.startswith("map["):
                return owner[4:-1]
            return element(owner)
        if kind == "neg":
            t = self.type_of(tree[1], local)
            return t
        if kind == "arith":
            return self.arith(tree[1], self.type_of(tree[2], local), self.type_of(tree[3], local))
        if kind == "??":
            left = self.type_of(tree[1], local)
            right = self.type_of(tree[2], local)
            result = common(strip_nullable(left), right)
            if result is None:
                raise Unknown("no common type in ??")
            return result
        if kind == "if":
            self.type_of(tree[2], local)
            result = common(self.type_of(tree[1], local), self.type_of(tree[3], local))
            if result is None:
                raise Unknown("no common type in if")
            return result
        if kind == "list":
            return list_type([self.type_of(item, local) for item in tree[1]])
        if kind == "braces":
            if tree[1] is not None:
                return tree[1]
            if tree[2] == 0:
                return "{}"
            raise Unknown("braces without a type")
        if kind == "comp":
            source = strip_nullable(self.type_of(tree[3], local))
            inner = dict(local)
            inner[tree[2]] = source[4:-1] if source.startswith("map[") else element(source)
            return list_type([self.type_of(tree[1], inner)])
        if kind == "call":
            if tree[1] == "render":
                return "string"
            return self.call(tree[1], tree[2], [self.type_of(a, local) for a in tree[3]])
        raise Unknown(kind)

    def arith(self, op, a, b):
        a, b = strip_nullable(a), strip_nullable(b)
        pair = (a.replace("intlit", "int"), b.replace("intlit", "int"))
        if "float" in (a, b) and {a, b} <= {"float", "intlit"}:
            return "float"
        if pair == ("int", "int"):
            return "int"
        if op == "+" and pair == ("string", "string"):
            return "string"
        if "duration" in pair:
            if pair == ("duration", "duration"):
                return "int" if op == "/" else "duration"
            if "datetime" in pair:
                return "datetime"
            return "duration"
        if pair == ("datetime", "datetime"):
            return "duration"
        raise Unknown(f"{a} {op} {b}")

    def call(self, name, typearg, args):
        if name == "render":
            return "string"
        rule = FUNCTIONS.get(name)
        if rule is None:
            raise Unknown(f"the function {name}")
        if rule == "typearg":
            if typearg is None:
                return "any"
            return typearg
        if rule == "first":
            return args[0]
        if rule == "element":
            return element(args[0])
        if rule == "common":
            result = args[0]
            for arg in args[1:]:
                result = common(result, arg)
                if result is None:
                    raise Unknown(f"no common type of the arguments of {name}")
            return result
        return rule


def list_type(items):
    if not items:
        return "list[]"
    result = items[0]
    for item in items[1:]:
        result = common(result, item)
        if result is None:
            raise MixedList(items)
    return f"list[{result}]"


class MixedList(Exception):
    """A list whose elements have no common type."""


def load_contracts(root):
    """The result fields of the operations of the contracts, by operation."""
    results = {}
    types = {}
    for path in sorted((root / "spec" / "contracts").glob("*.yaml")):
        doc = load(path)[0]
        if path.name == "functions.yaml" or not isinstance(doc, dict):
            continue
        for name, record in (doc.get("types") or {}).items():
            types[name] = {f: spec.get("type") for f, spec in (record.get("fields") or {}).items()}
        tables = [doc.get("commands") or {}]
        tables += [i.get("commands") or {} for i in (doc.get("interfaces") or {}).values()]
        for table in tables:
            for name, op in table.items():
                fields = {f: (spec or {}).get("type") for f, spec in (op.get("result") or {}).items()}
                results[name] = fields
        for table in tables:
            for name, op in table.items():
                if op.get("formOf"):
                    results[name] = dict(results.get(op["formOf"], {}))
    # Package paths cannot collide with type names. Only the qualified
    # member has a type. The import alias is not a value.
    for path in sorted((root / "std").glob("*/package.yaml")):
        manifest = load(path)[0]
        if isinstance(manifest, dict) and isinstance(manifest.get("constants"), dict):
            types[f"std/{path.parent.name}"] = {name: "string" for name in manifest["constants"]}
    # probe adds ok to the fields of exec (operations.md, section 3.8).
    if "probe" in results:
        results["probe"]["ok"] = "bool"
    return results, types


def load_arguments(root):
    """The types of the arguments of the operations of the contracts, by
    operation."""
    found = {}
    for path in sorted((root / "spec" / "contracts").glob("*.yaml")):
        doc = load(path)[0]
        for table in [doc, *(doc.get("interfaces") or {}).values()]:
            for name, op in (table.get("commands") or {}).items():
                found[name] = {a: spec["type"] for a, spec in (op.get("arguments") or {}).items()}
    return found


def output_lists(source):
    """The untyped list literals of the scenario output of a source: the
    line of output and the text of each element."""
    lines = source.split("\n")
    found = []
    for number, line in enumerate(lines, 1):
        m = re.match(r"^output:\s*(\[.*\])\s*$", line)
        if m:
            found.append((number, m.group(1)))
            continue
        if re.match(r"^output:\s*$", line):
            items = []
            for follow in lines[number:]:
                m = re.match(r"^    - (.+)$", follow)
                if not m:
                    break
                items.append(m.group(1))
            if items:
                found.append((number, "[" + ", ".join(items) + "]"))
    return found


def output_list_errors(source, contracts, types):
    """Return the errors of the untyped output lists of one source."""
    errors = []
    for number, text in output_lists(source):
        try:
            tree = Parser(text).parse()
            scope = Scope(source, contracts, types)
            scope.type_of(tree, {})
        except MixedList as error:
            errors.append(f"the output list of line {number} has no common type of its elements "
                          f"({', '.join(t.replace('intlit', 'int') for t in error.args[0])}); "
                          "write its type, such as list[any], "
                          "or use outputs")
        except Unknown as error:
            errors.append(f"the output list of line {number}: cannot type {error}; write its type")
    return errors


# A reference followed by a field read or an index, such as conf.error.code
# or r.iterations[0].error (language.md, section 8.7).
CHAIN = re.compile(r"(?<![\w.$\]\)])[A-Za-z_]\w*(?:\.[A-Za-z_]\w*|\[[^\[\]]*\])+(?![\w(\[])")
SEGMENT = re.compile(r"\.[A-Za-z_]\w*|\[[^\[\]]*\]")
OPEN, CLOSE = "([{", ")]}"


def code_only(text):
    """The text with its strings and its comment replaced by spaces, except
    the insertions $(...), which are expressions. Columns stay the same."""
    out = []
    i = 0
    while i < len(text):
        c = text[i]
        if c == "#":
            break
        if c == "'":
            j = i + 1
            while j < len(text) and not (text[j] == "'" and text[j + 1:j + 2] != "'"):
                j += 2 if text[j:j + 2] == "''" else 1
            j = min(j + 1, len(text))
            out.append(" " * (j - i))
            i = j
            continue
        if c != '"':
            out.append(c)
            i += 1
            continue
        try:
            end = quoted_end(text, i)
        except Unknown:
            end = len(text)
        out.append(" ")
        i += 1
        while i < end:
            if text[i] == "\\":
                out.append(" " * len(text[i:i + 2]))
                i += 2
            elif text.startswith("$(", i):
                j = i + 2
                depth = 1
                while j < end and depth:
                    if text[j] == '"':
                        j = quoted_end(text, j)
                        continue
                    depth += {"(": 1, ")": -1}.get(text[j], 0)
                    j += 1
                out.append("  " + code_only(text[i + 2:j - 1]) + " ")
                i = j
            else:
                out.append(" ")
                i += 1
    return "".join(out).ljust(len(text))


def narrows(condition, ref):
    """Whether condition, when it is true, tells that ref is not null
    (language.md, section 8.7). A condition with "or" tells nothing here."""
    if re.search(r"\bor\b", condition):
        return False
    r = r"(?<![\w.])" + re.escape(ref)
    tests = [r + r"\s*!=\s*null\b", r + r"\s+has\s+value\b",
             r + r"\s+is\s+(?!null\b|missing\b|present\b|not\b)\w"]
    if ref.endswith(".error"):
        tests.append(r"(?<![\w.])" + re.escape(ref[:-len(".error")]) + r"\.failed\b")
    for test in tests:
        for m in re.finditer(test, condition):
            if not re.search(r"\bnot\s*\(?\s*$", condition[:m.start()]):
                return True
    return False


def keyword_at(code, i, *words):
    """The keyword of words that starts at index i of code, or None."""
    if code[i - 1:i].isalnum() or code[i - 1:i] in "_.":
        return None
    m = re.match(r"(\w+)\b", code[i:])
    return m.group(1) if m and m.group(1) in words else None


def narrowed_inline(code, start, end, ref):
    """Whether the expression on one line narrows ref where it is read, from
    start to end: in the first branch of a conditional whose condition
    narrows it, in the second branch of one whose condition is "ref == null",
    after "and" whose left operand narrows it, or after "or" whose left
    operand is "ref == null". The other elements of a list or of the
    arguments of a call are skipped."""
    null = r"\(?\s*" + re.escape(ref) + r"\s*(?:==\s*null|is\s+null)\s*\)?"
    depth = 0
    sibling = False
    for i in range(end, len(code)):
        c = code[i]
        if c in OPEN:
            depth += 1
        elif c in CLOSE:
            if depth == 0:
                sibling = False
            depth = max(depth - 1, 0)
        elif depth == 0 and c == ",":
            sibling = True
        elif depth == 0 and not sibling and keyword_at(code, i, "if"):
            m = re.match(r"if\b(.*?)\belse\b", code[i:])
            if m and narrows(m.group(1), ref):
                return True
            break
    depth = 0
    sibling = False
    disjunct = False
    for i in range(start - 1, -1, -1):
        c = code[i]
        if c in CLOSE:
            depth += 1
        elif c in OPEN:
            if depth == 0:
                sibling = disjunct = False
            depth = max(depth - 1, 0)
        elif depth == 0 and c == ",":
            sibling = True
        elif depth > 0 or sibling:
            continue
        elif keyword_at(code, i, "and"):
            left = re.split(r"[,:(\[]|\b(?:or|if|else)\b", code[:i])[-1]
            if not disjunct and narrows(left, ref):
                return True
        elif keyword_at(code, i, "else"):
            m = re.search(r"\bif\s+(.*?)\s+else$", code[:i + 4])
            return bool(m and re.fullmatch(null, m.group(1).strip()))
        elif keyword_at(code, i, "or"):
            left = re.split(r"[,:(\[]|\b(?:or|if|else)\b", code[:i])[-1]
            if re.fullmatch(null, left.strip()):
                return True
            disjunct = True
        elif keyword_at(code, i, "if"):
            break
    return False


def narrowed_by_block(lines, number, ref):
    """Whether a "when" of the operation, group or comprehension around line
    number narrows ref (language.md, section 8.7)."""
    def indent(line):
        return len(line) - len(line.lstrip(" "))

    owners = [number]
    lowest = indent(lines[number])
    for j in range(number - 1, -1, -1):
        if lines[j].strip() and indent(lines[j]) < lowest:
            owners.append(j)
            lowest = indent(lines[j])
    for owner in owners:
        m = re.search(r"\bwhen:?\s+(.+)$", lines[owner])
        if m and narrows(m.group(1), ref):
            return True
        for line in lines[owner + 1:]:
            if line.strip() and indent(line) <= indent(lines[owner]):
                break
            m = re.match(r"\s*when:\s*(.+)$", line)
            if m and indent(line) == indent(lines[owner]) + 4 and narrows(m.group(1), ref):
                return True
    return False


def nullable_read_errors(source, contracts, types):
    """Return the field reads and indexes on a value that can be null and
    that no test narrows (language.md, sections 4.10 and 8.7: RCL2304).
    Only the names that the model can type are checked."""
    scope = Scope(source, contracts, types)
    lines = [code_only(line) for line in source.split("\n")]
    errors = []
    for number, code in enumerate(lines):
        for chain in CHAIN.finditer(code):
            segments = SEGMENT.findall(chain.group())
            prefix = chain.group()[:len(chain.group()) - len("".join(segments))]
            for segment in segments:
                try:
                    nullable = scope.type_of(Parser(prefix).parse(), {}).endswith("?")
                except (Unknown, MixedList, IndexError):
                    break
                if nullable and not narrowed_inline(code, chain.start(), chain.start() + len(prefix), prefix) \
                        and not narrowed_by_block(lines, number, prefix):
                    errors.append(f"line {number + 1}: {prefix} can be null, so {prefix}{segment} "
                                  "is RCL2304; test it first, such as with "
                                  f"\"{prefix}{segment} if {prefix} != null else ...\"")
                    break
                prefix += segment
    return errors


# A reference: a name, or a chain of field reads and indexes.
REFERENCE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*|\[[^\[\]]*\])*")
# The productions of spec/grammar.ebnf whose operators take no null on either
# side, and those that can hold "when" and a condition as their last part.
OPERATORS = {"Or", "And", "Not", "Sum", "Product", "Unary"}
GUARDS = {"Guard", "HeaderGuard", "LinePart", "GroupPrefix", "Comprehension"}


def present_operands(chart):
    """Yield (first, last) for the expressions of a chart that must not be
    null (language.md, section 5.7): the operands of the operators but "??",
    "==", "!=", "is" and "has value", and the conditions."""
    for name, first, last in tree_nodes(chart, OPERATORS | GUARDS | {"Test", "Conditional"}):
        symbols = list(parts(chart, name, first, last))
        inner = [(start, end) for symbol, start, end in symbols if isinstance(symbol, str)]
        if len(symbols) == 1:
            continue
        if name in OPERATORS:
            yield from inner
        elif name == "Test":
            if symbols[1][0] == "Compare" and chart.tokens[symbols[1][1]].text not in ("==", "!="):
                yield inner[0]
                yield inner[2]
        elif name == "Conditional":
            yield inner[1]
        elif any(symbol == ("lit", "when") for symbol, _, _ in symbols):
            yield inner[-1]


def nullable_operand_errors(grammar, source, contracts, types):
    """Return the references that can be null, that no test narrows, and that
    stand where a value is required: an operand, a condition or an insertion
    (language.md, sections 5.7 and 8.7: RCL2304). Only the names that the
    model can type are checked."""
    try:
        tokens, insertions = scan(source)
    except ScanError:
        return []
    scope = Scope(source, contracts, types)
    lines = source.split("\n")
    codes = [code_only(line) for line in lines]
    errors = set()
    for start, part in [("File", tokens), *(("Expr", insertion) for insertion in insertions)]:
        chart = Chart(grammar, part, start)
        if not chart.accepted:
            continue
        spans = list(present_operands(chart))
        if start == "Expr":
            spans.append((0, len(part)))
        for first, last in spans:
            head, tail = part[first], part[last - 1]
            row, column, end = head.line - 1, head.column - 1, tail.column - 1 + len(tail.text)
            ref = lines[row][column:end]
            if tail.line != head.line or not REFERENCE.fullmatch(ref):
                continue
            try:
                nullable = scope.type_of(Parser(ref).parse(), {}).endswith("?")
            except (Unknown, MixedList, IndexError):
                continue
            if nullable and not narrowed_inline(codes[row], column, end, ref) \
                    and not narrowed_by_block(codes, row, ref):
                errors.add((row + 1, column + 1, ref))
    return [f"line {row}: {ref} can be null and is RCL2304 at column {column}; "
            "test it first, or compare it, such as with \"== true\"" for row, column, ref in sorted(errors)]
