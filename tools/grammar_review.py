#!/usr/bin/env python3
"""Review the grammar for ambiguity.

The script reads spec/grammar.ebnf and parses sources with a chart parser
that keeps every parse. A source with more than one parse is an error: the
script reports the smallest part of it that has two, and both readings.
language.md, appendix A, explains the places where a contextual token class
or a token decides between two readings.
After a unique reading, the script also checks the source-space rules between
an invocation head and its primary argument and inside a symbol of an
annotation.

The scanner makes the tokens of language.md, sections 33.13 and 33.14. The
productions of tokens, from ID to the end of the grammar, are not parsed:
the scanner applies them. An insertion $(...) of a string, and an insertion
of a block literal with f or of a template file, is parsed as an Expr of
its own.

The sources are:

- the sources and canonical texts of the syntax cases without an error;
- the sources and the .rcl and .rclt files of the check, test, doc and lint
  cases, also the files of std/ of a check case;
- the fenced rcl blocks of the Markdown files of spec/, std/ and
  conformance/.

Every rejected syntax case is classified in tools/negative_syntax_stages.json.
The review verifies scanner, grammar, and source-space rejection; the
position of every such rejection, and for the grammar also the code
RCL1101 or RCL1002 that language.md, section 33.14, gives it, or RCL1205 for
a reserved word that starts a statement (section 3.3); and the first
diagnostic of implemented postparse checks. A postparse check that is not
implemented, and a rejection by the grammar whose position the review
cannot compute, carry a deferred reason. A deferred position that the
review computes after all is an error, so that the reason is removed. The
counts of deferred checks and positions are reported separately. A guard
changes the position of one case of each stage, and the code of one case
of the grammar, and requires the review to report it.

A case source that does not parse is an error too, because the case says
that the source is valid. A case that a comment of its file marks as
needing a later part (language.md, "Scope of this part") and a fenced block
need not parse: a fenced block can show a part of a file. They are counted,
and listed with --verbose.

Usage: grammar_review.py [--verbose] [root]
"""

import argparse
import json
import re
import sys
import threading
from pathlib import Path

from check_yaml import load
from ebnf_check import (Parser as EBNFParser, find_nullable_analysis,
                        nullable_repetitions, tokenize as ebnf_tokens,
                        zero_width_cycles)


# ---------------------------------------------------------------------------
# The grammar

class Node:
    """A node of a definition: kind, children and text."""

    def __init__(self, kind, children=(), text=None):
        self.kind = kind
        self.children = list(children)
        self.text = text

    def __str__(self):
        if self.kind == "name":
            return self.text
        if self.kind == "string":
            return f'"{self.text}"'
        if self.kind in ("opt", "star", "plus"):
            inner = self.children[0]
            inner_text = str(inner)
            if inner.kind in ("seq", "alt"):
                inner_text = f"({inner_text})"
            return inner_text + {"opt": "?", "star": "*", "plus": "+"}[self.kind]
        if self.kind == "minus":
            return f"{self.children[0]} - {self.children[1]}"
        if self.kind == "seq":
            return " ".join(str(c) if c.kind != "alt" else f"({c})" for c in self.children)
        if self.kind == "alt":
            return " | ".join(str(c) for c in self.children)
        return self.text or self.kind


class GrammarParser:
    """Build the definitions of grammar.ebnf as trees."""

    def __init__(self, text):
        self.tokens, self.marked = ebnf_tokens(text)
        self.at = 0

    def peek(self, offset=0):
        index = self.at + offset
        return self.tokens[index] if index < len(self.tokens) else ("end", "", 0)

    def is_op(self, value, offset=0):
        return self.peek(offset)[:2] == ("op", value)

    def starts_production(self):
        return self.peek()[0] == "name" and self.is_op("=", 1)

    def productions(self):
        out = {}
        while self.peek()[0] != "end":
            name = self.peek()[1]
            self.at += 2
            out[name] = self.alternatives()
        return out

    def alternatives(self):
        alts = [self.sequence()]
        while self.is_op("|"):
            self.at += 1
            alts.append(self.sequence())
        return alts[0] if len(alts) == 1 else Node("alt", alts)

    def sequence(self):
        terms = []
        while True:
            kind, value, _ = self.peek()
            if kind == "end" or (kind == "op" and value in "|)") or self.starts_production():
                break
            terms.append(self.term())
        return terms[0] if len(terms) == 1 else Node("seq", terms)

    def term(self):
        node = self.factor()
        while self.peek()[:2] in (("op", "?"), ("op", "*"), ("op", "+")):
            node = Node({"?": "opt", "*": "star", "+": "plus"}[self.peek()[1]], [node])
            self.at += 1
        if self.is_op("-"):
            self.at += 1
            node = Node("minus", [node, self.factor()])
        return node

    def factor(self):
        kind, value, _ = self.peek()
        self.at += 1
        if kind == "name":
            return Node("name", text=value)
        if kind == "string":
            if self.peek()[0] == "range":
                self.at += 2
                return Node("range", text=value)
            return Node("string", text=value[1:-1])
        if kind == "code":
            return Node("code", text=value)
        if (kind, value) == ("op", "("):
            node = self.alternatives()
            self.at += 1
            return node
        raise ValueError(f"unexpected {value!r} in the grammar")


IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
TOKEN_KINDS = {"ID", "NUM", "DUR", "STR", "RAW"}


class Grammar:
    """The productions of the tokens, as rules of plain BNF.

    A terminal is a tuple: ("kind", K) for a token of the kind K, ("lit", T)
    for a token with the text T, and ("class", name, words) for an
    identifier that is not one of the words. A nonterminal is a string.
    Each ?, * and + gets a nonterminal of its own, whose name is the EBNF
    text that it stands for.
    """

    def __init__(self, text, roots=("File", "Expr")):
        parser = GrammarParser(text)
        self.definitions = parser.productions()
        self.scanner = set(parser.marked.get("scanner", []))
        source_tokens, _ = ebnf_tokens(text)
        source_expressions = {name: expression for name, _, _, expression
                              in EBNFParser(source_tokens).productions()}
        self.source_nullable, negative_cycles = find_nullable_analysis(source_expressions)
        repetition_errors = [error for name, expression in source_expressions.items()
                             for error in nullable_repetitions(name, expression,
                                                               self.source_nullable,
                                                               source_expressions)]
        cycle_errors = zero_width_cycles(source_expressions, self.source_nullable)
        if negative_cycles or repetition_errors or cycle_errors:
            raise ValueError("unsafe EBNF before expansion: " + "; ".join(
                [f"nullable exclusion cycle in {name}" for name in sorted(negative_cycles)]
                + repetition_errors + cycle_errors))
        self.rules = []
        self.by_lhs = {}
        self.literals = set()
        self.made = {}
        self.queue = []
        for start in roots:
            self.nonterminal(start)
        while self.queue:
            name, node = self.queue.pop()
            for alternative in (node.children if node.kind == "alt" else [node]):
                self.add(name, self.symbols(alternative))
        self.nullable = self.find_nullable()
        for name in self.by_lhs.keys() & source_expressions.keys():
            if (name in self.nullable) != (name in self.source_nullable):
                raise ValueError(f"nullable analysis disagrees for {name}")

    def words(self, node):
        """The words of a node that lists words, such as VarWord."""
        if node.kind == "string":
            return {node.text}
        if node.kind == "alt":
            return set().union(*(self.words(c) for c in node.children))
        if node.kind == "name":
            return self.words(self.definitions[node.text])
        raise ValueError(f"not a list of words: {node}")

    def token_class(self, name):
        """The terminal of a name that is defined as ID minus words, or None."""
        node = self.definitions.get(name)
        if node is not None and node.kind == "minus" and str(node.children[0]) == "ID":
            return ("class", name, frozenset(self.words(node.children[1])))
        return None

    def nonterminal(self, name, node=None):
        if name not in self.made:
            self.made[name] = True
            self.by_lhs[name] = []
            self.queue.append((name, node if node is not None else self.definitions[name]))
        return name

    def add(self, lhs, rhs):
        self.by_lhs[lhs].append(len(self.rules))
        self.rules.append((lhs, tuple(rhs)))

    def symbols(self, node):
        if node.kind == "seq":
            return [self.symbol(c) for c in node.children]
        return [self.symbol(node)]

    def symbol(self, node):
        if node.kind == "name":
            name = node.text
            found = self.token_class(name)
            if found:
                return found
            if name in self.scanner or name in TOKEN_KINDS:
                return ("kind", name)
            if name.isupper():
                raise ValueError(f"{name} is neither a token nor a class of identifiers")
            return self.nonterminal(name)
        if node.kind == "string":
            self.literals.add(node.text)
            return ("lit", node.text)
        if node.kind in ("alt", "seq"):
            return self.nonterminal(f"({node})", node)
        if node.kind in ("opt", "star", "plus"):
            name = str(node)
            if name not in self.made:
                self.made[name] = True
                self.by_lhs[name] = []
                inner = self.symbols(node.children[0])
                if node.kind == "opt":
                    self.add(name, [])
                    self.add(name, inner)
                elif node.kind == "star":
                    self.add(name, [])
                    self.add(name, [name] + inner)
                else:
                    self.add(name, inner)
                    self.add(name, [name] + inner)
            return name
        if node.kind == "minus":
            raise ValueError(f"{node}: only ID minus words can stand among tokens")
        raise ValueError(f"{node}: no token can stand for it")

    def find_nullable(self):
        nullable = set()
        changed = True
        while changed:
            changed = False
            for lhs, rhs in self.rules:
                if lhs not in nullable and all(isinstance(s, str) and s in nullable for s in rhs):
                    nullable.add(lhs)
                    changed = True
        return nullable


def matches(symbol, tokens, index):
    token = tokens[index]
    if symbol == ("kind", "BAREWHEN"):
        # A token of the grammars before "when" was a reserved word, which
        # the studies in design/ pin: a guard with no argument or alias. A
        # call, an index or subtraction continued a primary named when.
        if token.kind != "ID" or token.text != "when":
            return False
        rest = tokens[index + 1:index + 3]
        if rest and rest[0].text == "when":
            rest = rest[1:]
        return not rest or rest[0].text not in ("(", "[", "-")
    kind = symbol[0]
    if kind == "kind":
        return token.kind == symbol[1]
    if kind == "lit":
        return token.text == symbol[1] and token.kind in ("ID", "PUNCT")
    return token.kind == "ID" and token.text not in symbol[2]


def symbol_name(symbol):
    if isinstance(symbol, str):
        return symbol
    if symbol[0] == "lit":
        return f'"{symbol[1]}"'
    return symbol[1]


# ---------------------------------------------------------------------------
# The scanner: language.md, sections 33.13 and 33.14

class Token:
    def __init__(self, kind, text, line, column):
        self.kind = kind
        self.text = text
        self.line = line
        self.column = column
        # The last line of the token: later than line for a block literal.
        self.end_line = line

    def __repr__(self):
        return f"{self.kind}:{self.text!r}@{self.line}:{self.column}"


class ScanError(Exception):
    pass


class Insertion(list):
    """The tokens of an insertion, and the position (line, column) of its
    closing bracket, where an expression that ends too early fails."""

    def __init__(self, tokens, end):
        super().__init__(tokens)
        self.end = end


# A "|" that starts no BLOCK is a token that the grammar does not accept
# (section 33.14, rule 10), so the review reports RCL1101 at the first
# token that cannot continue, and not an error of the scanner.
PUNCTUATION = ["==", "!=", "<=", ">=", "??", "|>", ":", ",", ".", "(", ")", "[", "]", "{", "}",
               "=", "?", "-", "+", "*", "/", "%", "<", ">", "|"]
DURATION = re.compile(r"(?:\d+(?:\.\d+)?(?:ns|us|ms|s|m|h))+")
NUMBER = re.compile(r"0o[0-7]+|(?:0|[1-9]\d*)(?:\.\d+)?")
DIGITS = set("0123456789")
LETTERS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_")
MARKER = re.compile(r"(f?[|>][+-]?)[ \t]*(?:#.*)?$")
# The tokens after which a line break between braces does not end a field
# (section 33.14, rule 5): the operators that need a right operand. A word
# after a dot is the name of a field, as in "x.and", and no operator.
OPERATORS = frozenset({"+", "-", "*", "/", "%", "==", "!=", "<=", ">=", "<", ">", "??", "|>"})
OPERATOR_WORDS = frozenset({"and", "or", "not", "in", "is", "if", "else", "has"})
FIELD_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*|'(?:[^']|'')*'")
FIELD_COLON = re.compile(r"[ ]*:")


class Scanner:
    """Turn a source into tokens. Each insertion becomes a list of tokens
    of its own, in self.insertions."""

    def __init__(self, text, insertions):
        if text.startswith("\ufeff"):
            raise ScanError("1:1: byte order mark")
        if "\x00" in text:
            before = text[:text.index("\x00")]
            raise ScanError(f"{before.count(chr(10)) + 1}:{len(before.rsplit(chr(10), 1)[-1]) + 1}: NUL character")
        self.lines = text.replace("\r\n", "\n").split("\n")
        if self.lines and self.lines[-1] == "":
            self.lines.pop()
        self.insertions = insertions
        self.tokens = []
        self.brackets = []

    def scan(self):
        stack = [0]
        depth = 0
        line_indent = 0
        ended_with_block = False
        number = 0
        while number < len(self.lines):
            text = self.lines[number]
            row = number + 1
            number += 1
            if depth > 0:
                depth, number = self.scan_line(text, 0, row, depth, number, line_indent)
                if depth == 0:
                    self.end_line()
                else:
                    self.end_field()
                continue
            stripped = text.lstrip(" ")
            if stripped == "" or stripped.startswith("#"):
                continue
            indent = len(text) - len(stripped)
            if stripped.startswith("\t"):
                raise ScanError(f"{row}:{indent + 1}: a tab in the indentation")
            if stripped.startswith("|>") and self.tokens and not ended_with_block and indent > line_indent:
                if self.tokens[-1].kind == "NL":
                    self.tokens.pop()
                depth, number = self.scan_line(text, indent, row, 0, number, line_indent)
                if depth == 0:
                    ended_with_block = self.tokens[-1].kind == "BLOCK"
                    if not ended_with_block:
                        self.end_line()
                else:
                    self.end_field()
                continue
            self.indent(stack, indent, row)
            line_indent = indent
            column = indent
            if stripped.startswith("-") and (len(stripped) == 1 or stripped[1] == " "):
                self.tokens.append(Token("DASH", "-", row, indent + 1))
                column = indent + 1
                while column < len(text) and text[column] == " ":
                    column += 1
                rest = text[column:]
                if rest == "" or rest.startswith("#"):
                    self.end_line()
                    ended_with_block = False
                    continue
                if self.field_start(text, column, row):
                    # A block of fields on the line of a DASH is read as if it
                    # started on the next line (rule 12).
                    self.end_line()
                    self.indent(stack, column, row)
                    line_indent = column
                else:
                    line_indent = indent
            depth, number = self.scan_line(text, column, row, 0, number, line_indent)
            ended_with_block = bool(self.tokens) and self.tokens[-1].kind == "BLOCK"
            if depth == 0 and not ended_with_block:
                self.end_line()
            elif depth > 0:
                self.end_field()
        if depth > 0:
            if self.brackets:
                _, row, column = self.brackets[-1]
                raise ScanError(f"{row}:{column}: a bracket is not closed")
            raise ScanError("a bracket is not closed")
        while len(stack) > 1:
            stack.pop()
            self.tokens.append(Token("OUT", "", len(self.lines) + 1, 1))
        self.tokens.append(Token("EOF", "", len(self.lines) + 1, 1))
        return self.tokens

    def field_start(self, text, column, row):
        """Whether a key and its colon start at column. A key in double
        quotes ends where quoted() ends the string, after its insertions,
        which can hold strings of their own. A string that is not valid
        starts no field: scan_line() reports it at its place."""
        if text.startswith('"', column):
            try:
                end = Scanner("", []).quoted(text, column, row)
            except ScanError:
                return False
        else:
            found = FIELD_KEY.match(text, column)
            if not found:
                return False
            end = found.end()
        return FIELD_COLON.match(text, end) is not None

    def end_field(self):
        """A line break between braces ends a field: add the comma that
        separates it from the next one (rule 5). The line break ends no
        field inside parentheses or square brackets, after the opening
        brace, after a comma and after an operator."""
        if not self.brackets or self.brackets[-1][0] != "{":
            return
        last = self.tokens[-1]
        if last.kind == "PUNCT" and (last.text in ("{", ",") or last.text in OPERATORS):
            return
        if (last.kind == "ID" and last.text in OPERATOR_WORDS
                and not (len(self.tokens) > 1 and self.tokens[-2].kind == "PUNCT"
                         and self.tokens[-2].text == ".")):
            return
        self.tokens.append(Token("PUNCT", ",", last.line, last.column + len(last.text)))

    def end_line(self):
        """Add NL after the last token of the line."""
        last = self.tokens[-1]
        self.tokens.append(Token("NL", "", last.line, last.column + len(last.text)))

    def indent(self, stack, indent, row):
        if indent > stack[-1]:
            stack.append(indent)
            self.tokens.append(Token("IN", "", row, indent + 1))
            return
        while indent < stack[-1]:
            stack.pop()
            self.tokens.append(Token("OUT", "", row, indent + 1))
        if indent != stack[-1]:
            raise ScanError(f"{row}:{indent + 1}: a dedent to an unknown column")

    def scan_line(self, text, column, row, depth, number, line_indent):
        """Scan the tokens of one physical line from column. Return the
        depth of brackets at its end, and the number of the next line to
        scan, which is later if a block literal took lines."""
        while column < len(text):
            char = text[column]
            if char == " ":
                column += 1
                continue
            if char == "\t":
                raise ScanError(f"{row}:{column + 1}: a tab outside the indentation")
            if char == "#":
                break
            if depth == 0 and self.tokens and (
                    self.tokens[-1].text in (":", "=") and self.tokens[-1].kind == "PUNCT"
                    or self.tokens[-1].kind == "DASH"):
                marker = MARKER.match(text, column)
                if marker:
                    token = Token("BLOCK", marker.group(1), row, column + 1)
                    self.tokens.append(token)
                    following = self.block(number, line_indent + 4, marker.group(1).startswith("f"))
                    # Empty lines at the end of a block literal are text only
                    # with "+" (language.md, section 10.7).
                    last = following
                    while (last > number and "+" not in marker.group(1)
                           and not self.lines[last - 1].strip()):
                        last -= 1
                    token.end_line = max(row, last)
                    return 0, following
            if char in DIGITS or char in LETTERS:
                if char in DIGITS:
                    found = DURATION.match(text, column)
                    kind = "DUR"
                    if not found:
                        found = NUMBER.match(text, column)
                        kind = "NUM"
                else:
                    found = IDENT.match(text, column)
                    kind = "ID"
                end = found.end()
                if kind != "ID" and end < len(text) and (text[end].isalnum() or text[end] == "_"):
                    raise ScanError(f"{row}:{column + 1}: a number that a letter follows")
                self.tokens.append(Token(kind, found.group(), row, column + 1))
                column = end
                continue
            if char == '"':
                end = self.quoted(text, column, row)
                self.tokens.append(Token("STR", text[column:end], row, column + 1))
                column = end
                continue
            if char == "'":
                end = column + 1
                while True:
                    end = text.find("'", end)
                    if end < 0:
                        raise ScanError(f"{row}:{column + 1}: a string that is not closed")
                    if text.startswith("''", end):
                        end += 2
                        continue
                    break
                self.tokens.append(Token("RAW", text[column:end + 1], row, column + 1))
                column = end + 1
                continue
            if char == "@":
                # An annotation or a prefix property (rule 13): the name or the
                # bracket touches the at sign.
                following = text[column + 1:column + 2]
                if following not in LETTERS and following != "[":
                    raise ScanError(f"{row}:{column + 1}: the character '@' starts no token")
                self.tokens.append(Token("PUNCT", "@", row, column + 1))
                column += 1
                continue
            for punct in PUNCTUATION:
                if text.startswith(punct, column):
                    break
            else:
                raise ScanError(f"{row}:{column + 1}: the character {char!r} starts no token")
            if punct in ("(", "[", "{"):
                depth += 1
                self.brackets.append((punct, row, column + 1))
            elif punct in (")", "]", "}"):
                if self.brackets:
                    opening, _, _ = self.brackets[-1]
                    if {"(": ")", "[": "]", "{": "}"}[opening] != punct:
                        raise ScanError(f"{row}:{column + 1}: a bracket without a partner")
                    self.brackets.pop()
                depth -= 1
                if depth < 0:
                    raise ScanError(f"{row}:{column + 1}: a bracket without a partner")
            self.tokens.append(Token("PUNCT", punct, row, column + 1))
            column += len(punct)
        return depth, number

    def quoted(self, text, column, row):
        """The end of the string in double quotes that starts at column.
        Each insertion $(...) of the string is scanned."""
        at = column + 1
        while at < len(text):
            char = text[at]
            if char == "\\":
                escape = text[at + 1:at + 2]
                if escape in ('\\', '"', 'n', 'r', 't'):
                    at += 2
                elif escape == "u" and len(text[at + 2:at + 6]) == 4 and all(
                        digit in "0123456789abcdefABCDEF" for digit in text[at + 2:at + 6]):
                    code = int(text[at + 2:at + 6], 16)
                    if 0xD800 <= code <= 0xDBFF:
                        next_escape = text[at + 6:at + 12]
                        if (len(next_escape) != 6 or next_escape[:2] != "\\u"
                                or any(digit not in "0123456789abcdefABCDEF"
                                       for digit in next_escape[2:])
                                or not 0xDC00 <= int(next_escape[2:], 16) <= 0xDFFF):
                            raise ScanError(f"{row}:{at + 1}: half of a surrogate pair")
                        at += 12
                    elif 0xDC00 <= code <= 0xDFFF:
                        raise ScanError(f"{row}:{at + 1}: half of a surrogate pair")
                    else:
                        at += 6
                else:
                    raise ScanError(f"{row}:{at + 1}: unknown escape")
            elif char == '"':
                return at + 1
            elif text.startswith("$$", at):
                at += 2
            elif text.startswith("$(", at):
                try:
                    at = self.insertion(text, at + 2, row, ")")
                except ScanError as error:
                    if str(error) == "a string in an insertion is not closed":
                        raise ScanError(f"{row}:{column + 1}: {error}") from error
                    raise
            elif char == "$":
                found = IDENT.match(text, at + 1)
                if not found:
                    raise ScanError(f"{row}:{at + 1}: a dollar sign needs a name")
                at = found.end()
            else:
                at += 1
        raise ScanError(f"{row}:{column + 1}: a string that is not closed")

    def insertion(self, text, start, row, close):
        """Scan the expression of an insertion that starts at start, up to
        its closing bracket. Return the position after the bracket."""
        try:
            end = closing(text, start, close)
        except ScanError as error:
            if str(error) == "an insertion is not closed on its line":
                raise ScanError(f"{row}:{start - 1}: {error}") from error
            raise
        inner = Scanner("", self.insertions)
        # The depth 1 keeps the scanner from reading a block marker.
        inner.scan_line(text[:end], start, row, 1, 0, 0)
        self.insertions.append(Insertion(inner.tokens, (row, end + 1)))
        return end + 1

    def block(self, number, margin, with_insertions):
        """Skip the lines of the text of a block literal. Return the number
        of the first line after it."""
        while number < len(self.lines):
            line = self.lines[number]
            content = line.lstrip(" \t")
            if content and len(line) - len(line.lstrip(" ")) < margin:
                break
            if with_insertions:
                self.template_line(line, number + 1)
            number += 1
        return number

    def template_line(self, line, row):
        """Scan the insertions of a line of an f| text or of a template file."""
        at = 0
        while True:
            at = line.find("$", at)
            if at < 0:
                return
            if line.startswith("$$", at):
                at += 2
            elif line.startswith("$(", at):
                at = self.insertion(line, at + 2, row, ")")
            elif line.startswith("$[", at):
                end = self.insertion(line, at + 2, row, "]")
                if line[:at].strip() or line[end:].strip():
                    error_at = at if line[:at].strip() else end + len(line[end:]) - len(line[end:].lstrip())
                    raise ScanError(f"{row}:{error_at + 1}: a fragment must occupy its line")
                at = end
            else:
                at += 1


def skip_quoted(text, at):
    """The end of the string in double quotes that starts at at."""
    at += 1
    while at < len(text):
        if text[at] == "\\":
            at += 2
        elif text[at] == '"':
            return at + 1
        elif text.startswith("$$", at):
            at += 2
        elif text.startswith("$(", at):
            at = closing(text, at + 2, ")") + 1
        else:
            at += 1
    raise ScanError("a string in an insertion is not closed")


def closing(text, start, close):
    """The position of the bracket that closes an insertion: language.md,
    section 33.14, rule 7. It is on the same line."""
    depth = 0
    at = start
    while at < len(text):
        char = text[at]
        if char == '"':
            at = skip_quoted(text, at)
            continue
        if char == "'":
            end = text.find("'", at + 1)
            while end >= 0 and text.startswith("''", end):
                end = text.find("'", end + 2)
            if end < 0:
                raise ScanError("a string in an insertion is not closed")
            at = end + 1
            continue
        if char in "([{":
            depth += 1
        elif char in ")]}":
            if depth == 0:
                if char != close:
                    raise ScanError("an insertion is closed by the wrong bracket")
                return at
            depth -= 1
        at += 1
    raise ScanError("an insertion is not closed on its line")


def scan(text):
    """The tokens of a source, and the token lists of its insertions."""
    insertions = []
    tokens = Scanner(text, insertions).scan()
    return tokens, insertions


def scan_template(text):
    """The token lists of the insertions of a template file."""
    insertions = []
    scanner = Scanner("", insertions)
    for number, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        scanner.template_line(line, number)
    return insertions


# ---------------------------------------------------------------------------
# The chart parser

class Chart:
    """An Earley chart of a token list, with the number of parses of every
    part, counted up to count_limit (two by default)."""

    def __init__(self, grammar, tokens, start, count_limit=2):
        self.grammar = grammar
        self.tokens = tokens
        self.start = start
        self.count_limit = count_limit
        self.ends = {}
        self.parse()
        self.memo = {}
        self.seq_memo = {}
        self.busy = set()

    def parse(self):
        g = self.grammar
        n = len(self.tokens)
        sets = [[] for _ in range(n + 1)]
        seen = [set() for _ in range(n + 1)]
        waiting = [{} for _ in range(n + 1)]

        def add(i, item):
            if item not in seen[i]:
                seen[i].add(item)
                sets[i].append(item)

        for r in g.by_lhs[self.start]:
            add(0, (r, 0, 0))
        for i in range(n + 1):
            k = 0
            while k < len(sets[i]):
                r, d, o = sets[i][k]
                k += 1
                lhs, rhs = g.rules[r]
                if d < len(rhs):
                    symbol = rhs[d]
                    if isinstance(symbol, str):
                        waiting[i].setdefault(symbol, []).append((r, d, o))
                        for r2 in g.by_lhs[symbol]:
                            add(i, (r2, 0, i))
                        if symbol in g.nullable:
                            add(i, (r, d + 1, o))
                        if i in self.ends.get((symbol, i), ()):
                            add(i, (r, d + 1, o))
                    elif i < n and matches(symbol, self.tokens, i):
                        add(i + 1, (r, d + 1, o))
                else:
                    self.ends.setdefault((lhs, o), set()).add(i)
                    for r3, d3, o3 in list(waiting[o].get(lhs, ())):
                        add(i, (r3, d3 + 1, o3))
        self.accepted = n in self.ends.get((self.start, 0), ())
        self.furthest = max((i for i in range(n + 1) if sets[i]), default=0)
        self.expected = set()
        for r, d, _ in sets[self.furthest]:
            rhs = g.rules[r][1]
            if d < len(rhs) and not isinstance(rhs[d], str):
                self.expected.add(rhs[d])

    def count(self, name, i, j):
        key = (name, i, j)
        if key in self.memo:
            return self.memo[key]
        if key in self.busy:
            return 2
        self.busy.add(key)
        total = 0
        for r in self.grammar.by_lhs[name]:
            total = min(self.count_limit, total + self.count_seq(r, 0, i, j))
            if total == self.count_limit:
                break
        self.busy.discard(key)
        self.memo[key] = total
        return total

    def count_seq(self, r, k, i, j):
        key = (r, k, i, j)
        if key in self.seq_memo:
            return self.seq_memo[key]
        rhs = self.grammar.rules[r][1]
        if k == len(rhs):
            result = 1 if i == j else 0
        else:
            symbol = rhs[k]
            result = 0
            if not isinstance(symbol, str):
                if i < j and matches(symbol, self.tokens, i):
                    result = self.count_seq(r, k + 1, i + 1, j)
            else:
                for m in sorted(self.ends.get((symbol, i), ())):
                    if m > j:
                        continue
                    rest = self.count_seq(r, k + 1, m, j)
                    if rest:
                        result = min(self.count_limit, result + rest * self.count(symbol, i, m))
                    if result == self.count_limit:
                        break
        self.seq_memo[key] = result
        return result

    def readings(self, r, k, i, j, limit=2):
        """Up to limit splits of the symbols of rule r from k over i..j:
        lists of (symbol, start, end)."""
        rhs = self.grammar.rules[r][1]
        if k == len(rhs):
            return [[]] if i == j else []
        symbol = rhs[k]
        out = []
        if not isinstance(symbol, str):
            if i < j and matches(symbol, self.tokens, i):
                for rest in self.readings(r, k + 1, i + 1, j, limit):
                    out.append([(symbol, i, i + 1)] + rest)
            return out[:limit]
        for m in sorted(self.ends.get((symbol, i), ())):
            if m > j or not self.count(symbol, i, m):
                continue
            for rest in self.readings(r, k + 1, m, j, limit):
                out.append([(symbol, i, m)] + rest)
                if len(out) >= limit:
                    return out
        return out

    def locate(self, name, i, j):
        """The smallest part with two parses inside a part that has them:
        the name, the span, and two readings as (rule, children)."""
        for r in self.grammar.by_lhs[name]:
            if not self.count_seq(r, 0, i, j):
                continue
            for reading in self.readings(r, 0, i, j, limit=8):
                for symbol, a, b in reading:
                    if isinstance(symbol, str) and self.count(symbol, a, b) >= 2:
                        return self.locate(symbol, a, b)
        found = []
        for r in self.grammar.by_lhs[name]:
            for reading in self.readings(r, 0, i, j, limit=2):
                found.append((r, reading))
                if len(found) == 2:
                    return name, i, j, found
        return name, i, j, found


def describe(chart, found):
    name, i, j, readings = found
    tokens = chart.tokens
    first = tokens[i] if i < len(tokens) else tokens[-1]
    text = " ".join(t.text or t.kind for t in tokens[i:j])
    lines = [f"{first.line}:{first.column}: {name} has two parses of: {text}"]
    for number, (_rule, reading) in enumerate(readings, 1):
        parts = []
        for symbol, a, b in reading:
            words = " ".join(t.text or t.kind for t in tokens[a:b])
            parts.append(f"{symbol_name(symbol)}[{words}]")
        lines.append(f"  reading {number}: {' '.join(parts) or '(empty)'}")
    return lines


# ---------------------------------------------------------------------------
# The sources

LATER = re.compile(r"^  # .*\ba later part\b")
CASE_NAME = re.compile(r"^  - name: (.*)$")
NAMED_LATER = re.compile(r'\bcase "([^"]+)" needs\b')


def later_cases(text):
    """The names of the cases that a comment marks as needing a later part:
    a comment line before the case that names a later part, or a comment of
    the file that says: the case "name" needs ..."""
    comments = " ".join(line.strip().lstrip("#").strip()
                        for line in text.splitlines() if line.lstrip().startswith("#"))
    names = set(NAMED_LATER.findall(comments))
    marked = False
    for line in text.splitlines():
        if LATER.match(line):
            marked = True
            continue
        found = CASE_NAME.match(line)
        if found:
            if marked:
                name = found.group(1)
                if len(name) > 1 and name[0] == name[-1] and name[0] in "\"'":
                    name = name[1:-1]
                names.add(name)
            marked = False
        elif line.strip() and not line.lstrip().startswith("#"):
            marked = False
    return names


# The files of a case that are parsed, by their extension. Other files, such
# as the files of resources, are data.
FILE_KINDS = {".rcl": "file", ".rclt": "template"}


# The stages whose cases the review parses.
REVIEWED = ("syntax", "check", "test", "doc", "lint")


def case_sources(root, stages=REVIEWED):
    """Yield (label, kind, text, required) for the sources of the cases of
    some stages.
    kind is "file" for a scenario and "template" for a template file.
    required is false for a case of a later part, which this grammar need
    not accept."""
    for stage in stages:
        for path in sorted((root / "conformance" / stage).glob("*.yaml")):
            later = later_cases(path.read_text(encoding="utf-8"))
            for case in load(path)[0]["cases"]:
                label = f"{path.relative_to(root)}: {case['name']}"
                required = case["name"] not in later
                if stage == "syntax":
                    if "error" in case:
                        continue
                    yield label, "file", case["source"], required
                    if "formatted" in case:
                        yield label + " (formatted)", "file", case["formatted"], required
                    continue
                error = case.get("error", {})
                if "source" in case and not error.get("code", "").startswith("RCL1"):
                    yield label, "file", case["source"], required
                files = [(file, f"{label} ({file})", source)
                         for file, source in sorted(case.get("files", {}).items())]
                files += [("std/" + name, f"{label} (std: {name})", source)
                          for name, source in sorted(case.get("std", {}).items())]
                for file, where, source in files:
                    if (error.get("code", "").startswith("RCL1")
                            and file == error.get("file", "main.rcl")):
                        continue
                    kind = FILE_KINDS.get(Path(file).suffix)
                    if kind:
                        yield where, kind, source, required


FENCE = re.compile(r"^```rcl[ \t]*$")


def fenced_sources(root):
    """Yield (label, kind, text, required) for the fenced rcl blocks of the
    documents. A block need not be a whole file of this part. The README
    shows whole files, so each of its blocks has to parse."""
    for top in ("README.md", "spec", "std", "conformance"):
        place = root / top
        for path in [place] if place.is_file() else sorted(place.rglob("*.md")):
            lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
            number = 0
            while number < len(lines):
                if FENCE.match(lines[number].rstrip("\n")):
                    start = number + 1
                    end = start
                    while end < len(lines) and not lines[end].startswith("```"):
                        end += 1
                    yield f"{path.relative_to(root)}:{start}", "file", "".join(lines[start:end]), place.is_file()
                    number = end
                number += 1


# ---------------------------------------------------------------------------

# The words that section 3.3 of language.md reserves at the start of a
# statement. ROOT excludes them, so the grammar rejects them where the first
# word of a head can stand, and section 3.3 gives RCL1205 there.
RESERVED = frozenset({"include", "slot", "fill", "trait", "use", "embed"})


def rejection(chart, part, start):
    """The message of a part that does not parse, with the position of its
    diagnostic (language.md, section 33.14): RCL1101 at the first token that
    cannot continue the source; RCL1002 at an IN that the grammar does not
    accept, or at the NL before a place where only an IN can continue;
    RCL1205 at a reserved word that starts a statement (section 3.3)."""
    if chart.furthest >= len(part):
        # Only an insertion ends without EOF: it fails at its bracket.
        if hasattr(part, "end"):
            line, column = part.end
        else:
            line, column = part[-1].line, part[-1].column + len(part[-1].text)
        return f"{line}:{column}: no parse as {start}, at the end"
    at = part[chart.furthest]
    if at.kind == "IN":
        return f"{at.line}:{at.column}: no parse as {start}, an IN where no block can start"
    if (chart.expected == {("kind", "IN")} and chart.furthest > 0
            and part[chart.furthest - 1].kind == "NL"):
        nl = part[chart.furthest - 1]
        return f"{nl.line}:{nl.column}: no parse as {start}, a required IN is missing"
    if at.kind == "ID" and at.text in RESERVED and any(
            symbol[0] == "class" and symbol[1] == "ROOT" for symbol in chart.expected):
        return f"{at.line}:{at.column}: no parse as {start}, a reserved word starts a statement"
    return f"{at.line}:{at.column}: no parse as {start}, at {at.text or at.kind}"


REJECTION = re.compile(r"^(\d+:\d+): no parse as \w+, (.*)$")


def grammar_diagnostic(message):
    """The code and the position of a rejection by the grammar, or None if
    the message has no position."""
    found = REJECTION.match(message)
    if not found:
        return None
    rest = found.group(2)
    if rest.startswith(("an IN where", "a required IN")):
        return "RCL1002", found.group(1)
    if rest.startswith("a reserved word"):
        return "RCL1205", found.group(1)
    return "RCL1101", found.group(1)


def review(grammar, text, kind, stats=None):
    """Return (parses, messages) for a source: the number of parses up to
    two, counted for the file and every insertion; 0 if any part has none."""
    try:
        if kind == "template":
            tokens, insertions = None, scan_template(text)
        else:
            tokens, insertions = scan(text)
    except ScanError as error:
        return 0, [f"scanner: {error}"]
    parts = ([("File", tokens)] if tokens is not None else []) + [("Expr", t) for t in insertions]
    if stats is not None:
        for start, _ in parts:
            stats[start] = stats.get(start, 0) + 1
    worst = 1
    messages = []
    for start, part in parts:
        chart = Chart(grammar, part, start)
        if not chart.accepted:
            if not part and not hasattr(part, "end"):
                return 0, [f"an empty {start}"]
            return 0, [rejection(chart, part, start)]
        if chart.count(start, 0, len(part)) >= 2:
            worst = 2
            messages += describe(chart, chart.locate(start, 0, len(part)))
        elif start == "File":
            exclusions = invocation_spacing(chart)
            if exclusions:
                return 0, exclusions
    return worst, messages


def check_command_line(grammar_text):
    """Count the actual CommandLine rule with lexical words as single items."""
    production = str(GrammarParser(grammar_text).productions()["CommandLine"])

    def readings(rule, source):
        lexical = f'CommandLine = {rule}\nBlank = "b"\nWord = "w"\n'
        grammar = Grammar(lexical, roots=("CommandLine",))
        assert all(letter == "w" or letter in " \t\r\n\f" for letter in source)
        tokens = [Token("PUNCT", "w" if letter == "w" else "b", 1, index + 1)
                  for index, letter in enumerate(source)]
        chart = Chart(grammar, tokens, "CommandLine", count_limit=3)
        return chart.count("CommandLine", 0, len(tokens))

    old = "Blank* (Word (Blank+ Word)*)? Blank*"
    if readings(old, " ") != 2 or readings(old, "  ") != 3:
        return ["CommandLine regression witness no longer reproduces the old ambiguity"]

    valid = ("", " ", "\t", "\n", " \t\r\n\f", "w", " w", "w\t", " \tw\n",
             "w \t w", "  w w  ")
    invalid = ("ww", " ww", "ww ")
    errors = []
    for source in valid:
        count = readings(production, source)
        if count != 1:
            errors.append(f"CommandLine has {count} parses of {source!r}, expected one")
    for source in invalid:
        count = readings(production, source)
        if count != 0:
            errors.append(f"CommandLine has {count} parses of {source!r}, expected none")
    return errors


# The characters that the classes of the scanner leave out (language.md,
# section 33.13).
EXCLUDED_CHARACTERS = {"NonNewline": "\r\n", "StringCharacter": '"\\$\r\n', "RawCharacter": "'\r\n"}


def expression_ends(source, at, token_grammar):
    """The ends of an expression of an insertion that starts at at: every
    end before which the text scans as one line and is an Expr, with the
    number of its parses, at most two."""
    ends = {}
    for end in range(at + 1, len(source) + 1):
        try:
            inner = Scanner("", [])
            inner.scan_line(source[at:end], 0, 1, 1, 0, 0)
        except ScanError:
            continue
        if inner.insertions or inner.brackets:
            continue
        chart = Chart(token_grammar, inner.tokens, "Expr")
        if chart.accepted:
            ends[end] = min(2, chart.count("Expr", 0, len(inner.tokens)))
    return ends


def character_root_readings(definitions, root, source, token_grammar):
    """Return up to two derivations of a character-layer grammar root.

    The expression of an insertion is one unit that the token-layer chart
    checks. An ID is the longest identifier, as the scanner makes it. In a
    command line, an insertion is one item and not its characters
    (section 12.10), so a TextCharacter is never the "$" that starts one.
    Other input remains characters, including range ends.
    """
    memo = {}
    active = set()

    def add(out, end, reading):
        bucket = out.setdefault(end, [])
        if len(bucket) < 2:
            bucket.append(reading)

    def evaluate(node, at):
        key = (node, at)
        if key in memo:
            return memo[key]
        if key in active:
            return {}
        active.add(key)
        result = {}
        kind = node.kind
        if kind == "literal":
            if source.startswith(node.value, at):
                add(result, at + len(node.value), repr(node.value))
        elif kind == "code":
            char = chr(int(node.value[2:], 16))
            if source.startswith(char, at):
                add(result, at + len(char), node.value)
        elif kind == "range":
            first, last = node.value.split("\0")
            if at < len(source) and first <= source[at] <= last:
                add(result, at + 1, f"{first!r}…{last!r}")
        elif kind == "name":
            name = node.value
            if name in EXCLUDED_CHARACTERS:
                if at < len(source) and source[at] not in EXCLUDED_CHARACTERS[name]:
                    add(result, at + 1, name)
            elif name == "Expr":
                for end, count in expression_ends(source, at, token_grammar).items():
                    for _ in range(count):
                        add(result, end, "Expr")
            elif name == "TextCharacter" and source.startswith("$", at) and (
                    IDENT.match(source, at + 1) or source.startswith("(", at + 1)):
                pass
            else:
                found = {}
                for end, readings in evaluate(definitions[name], at).items():
                    for reading in readings:
                        add(found, end, f"{name}({reading})")
                if name == "ID" and found:
                    found = {max(found): found[max(found)]}
                for end, readings in found.items():
                    for reading in readings:
                        add(result, end, reading)
        elif kind == "alt":
            for child in node.children:
                for end, readings in evaluate(child, at).items():
                    for reading in readings:
                        add(result, end, reading)
        elif kind == "seq":
            current = {at: [""]}
            for child in node.children:
                following = {}
                for start, prefixes in current.items():
                    for end, suffixes in evaluate(child, start).items():
                        for prefix in prefixes:
                            for suffix in suffixes:
                                add(following, end, (prefix + " " + suffix).strip())
                current = following
            result = current
        elif kind == "opt":
            add(result, at, "empty")
            for end, readings in evaluate(node.children[0], at).items():
                for reading in readings:
                    add(result, end, reading)
        elif kind in ("star", "plus"):
            if kind == "star":
                add(result, at, "empty")
            frontier = {at: [""]}
            while frontier:
                following = {}
                for start, prefixes in frontier.items():
                    for end, suffixes in evaluate(node.children[0], start).items():
                        if end <= start:
                            continue
                        for prefix in prefixes:
                            for suffix in suffixes:
                                reading = (prefix + " " + suffix).strip()
                                if len(result.get(end, ())) < 2:
                                    add(result, end, reading)
                                    add(following, end, reading)
                frontier = following
        elif kind == "minus":
            excluded = evaluate(node.children[1], at)
            for end, readings in evaluate(node.children[0], at).items():
                if end not in excluded:
                    for reading in readings:
                        add(result, end, reading)
        else:
            raise ValueError(f"unsupported character grammar node {kind}")
        active.remove(key)
        memo[key] = result
        return result

    return evaluate(definitions[root], 0).get(len(source), [])


def check_grammar_roots(grammar_text, grammar, root):
    """Exercise every marked root at its declared input layer."""
    source_tokens, marked = ebnf_tokens(grammar_text)
    definitions = {name: expression for name, _, _, expression
                   in EBNFParser(source_tokens).productions()}
    roots = set(marked.get("roots", ()))
    fixtures = json.loads((root / "tools" / "grammar_root_cases.json").read_text(encoding="utf-8"))
    errors = []
    if not roots:
        return ["grammar has no marked roots"], {}
    for missing in sorted(roots - fixtures.keys()):
        errors.append(f"grammar root {missing}: no input-layer fixtures")
    for stale in sorted(fixtures.keys() - roots):
        errors.append(f"grammar root {stale}: not marked in the grammar")
    counts = {}
    for name in sorted(roots & fixtures.keys()):
        entry = fixtures[name]
        layer = entry.get("layer")
        if name == "File":
            if layer != "scanner tokens":
                errors.append("grammar root File: expected scanner tokens")
            counts[name] = {"valid": 0, "invalid": 0, "layer": layer}
            continue
        if layer != "characters":
            errors.append(f"grammar root {name}: expected character input layer")
            continue
        valid = entry.get("valid", [])
        invalid = entry.get("invalid", [])
        if not valid or not invalid:
            errors.append(f"grammar root {name}: valid and invalid fixtures are both required")
        counts[name] = {"valid": len(valid), "invalid": len(invalid), "layer": layer}
        for expected, sources in ((1, valid), (0, invalid)):
            for source in sources:
                readings = character_root_readings(definitions, name, source, grammar)
                if len(readings) != expected:
                    errors.append(f"grammar root {name}: {source!r} has {len(readings)} readings, "
                                  f"expected {expected}: {readings}")
        # The words of a command line: a blank separates them (section 12.10).
        for source, expected in entry.get("words", {}).items():
            readings = character_root_readings(definitions, name, source, grammar)
            words = len(re.findall(r"\bWord\(", readings[0])) if len(readings) == 1 else None
            if words != expected:
                errors.append(f"grammar root {name}: {source!r} has {words} words, expected {expected}: {readings}")
    # Verify every declared range at both inclusive boundaries and just
    # outside them. A recognition-only parser could hide two derivations.
    def ranges(node):
        if node.kind == "range":
            yield node
        for child in node.children:
            yield from ranges(child)

    for name, expression in definitions.items():
        for range_node in ranges(expression):
            first, last = range_node.value.split("\0")
            probe = {"Range": range_node}
            for source, expected in ((first, 1), (last, 1),
                                     (chr(ord(first) - 1), 0), (chr(ord(last) + 1), 0)):
                readings = character_root_readings(probe, "Range", source, grammar)
                if len(readings) != expected:
                    errors.append(f"grammar range in {name}: {source!r} has {readings}, "
                                  f"expected {expected}")
    probe_text = 'Ambiguous = "a" | "a"\n'
    probe_tokens, _ = ebnf_tokens(probe_text)
    probes = {name: expression for name, _, _, expression
              in EBNFParser(probe_tokens).productions()}
    readings = character_root_readings(probes, "Ambiguous", "a", grammar)
    if len(readings) != 2:
        errors.append(f"grammar root Ambiguous probe: 'a' has {readings}, expected two readings")
    return errors, counts


def invocation_spacing(chart):
    """Apply the source-space rules after a unique grammar derivation: the
    space after a head, before an inline property, and none in a symbol."""
    tokens = chart.tokens
    errors = []

    def walk(name, first, last):
        for rule in chart.grammar.by_lhs[name]:
            if not chart.count_seq(rule, 0, first, last):
                continue
            reading = chart.readings(rule, 0, first, last, limit=1)[0]
            if name == "Header":
                head_end = next(end for symbol, _, end in reading if symbol == "Head")
                if head_end < last and tokens[head_end].text not in ("as", "when"):
                    head = tokens[head_end - 1]
                    argument = tokens[head_end]
                    if (argument.line == head.line
                            and argument.column == head.column + len(head.text)):
                        errors.append(f"{argument.line}:{argument.column}: source rule 33.14(6): "
                                      "an invocation argument needs a space after the head")
            if name == "Symbol":
                for before, after in zip(tokens[first:last], tokens[first + 1:last]):
                    if (after.line != before.line
                            or after.column != before.column + len(before.text)):
                        errors.append(f"{after.line}:{after.column}: source rule 33.14(15): "
                                      "the parts of a symbol touch")
                        break
            if name == "LinePart" and first > 0 and tokens[first - 1].text != ",":
                previous = tokens[first - 1]
                part = tokens[first]
                if (previous.line == part.line
                        and part.column == previous.column + len(previous.text)):
                    errors.append(f"{part.line}:{part.column}: source rule 33.14(14): "
                                  "an inline property needs a space without a comma")
            for symbol, start, end in reading:
                if isinstance(symbol, str):
                    walk(symbol, start, end)
            return

    walk(chart.start, 0, len(tokens))
    return errors


def tree_nodes(chart, names):
    """Yield (name, first, last) for the nodes of the unique reading of a
    chart whose names are in names, in the order of the source."""
    out = []

    def walk(name, first, last):
        if name in names:
            out.append((name, first, last))
        for rule in chart.grammar.by_lhs[name]:
            if not chart.count_seq(rule, 0, first, last):
                continue
            for symbol, start, end in chart.readings(rule, 0, first, last, limit=1)[0]:
                if isinstance(symbol, str):
                    walk(symbol, start, end)
            return

    walk(chart.start, 0, len(chart.tokens))
    return out


def parts(chart, name, first, last):
    """Yield (symbol, first, last) for the symbols of a production in the
    reading of a node, those of a group such as ("," ID)? included."""
    for rule in chart.grammar.by_lhs[name]:
        if not chart.count_seq(rule, 0, first, last):
            continue
        for symbol, start, end in chart.readings(rule, 0, first, last, limit=1)[0]:
            if isinstance(symbol, str) and symbol not in chart.grammar.definitions:
                yield from parts(chart, symbol, start, end)
            else:
                yield symbol, start, end
        return


def unique_chart(grammar, source):
    """The chart of a source with exactly one reading, or None."""
    tokens, _ = scan(source)
    chart = Chart(grammar, tokens, "File")
    if not chart.accepted or chart.count("File", 0, len(tokens)) != 1:
        return None
    return chart


def insertion_charts(grammar, source):
    """The charts of the insertions of a source: a value annotation can stand
    in one. The source has a unique chart, and so has each insertion."""
    _, insertions = scan(source)
    return [Chart(grammar, tokens, "Expr") for tokens in insertions]


def prefix_attachment(grammar, source):
    """An annotation or a prefix property and the line after it: language.md,
    section 3.6. The next prefix or the owner stands on the line after the
    last line of code of the prefix."""
    chart = unique_chart(grammar, source)
    if chart is None:
        return []
    tokens = chart.tokens
    errors = []
    spans = sorted({(first, last) for _, first, last
                    in tree_nodes(chart, {"OwnerAnnotation", "Prefix", "GroupPrefix"})})
    for first, last in spans:
        end = max(token.end_line for token in tokens[first:last]
                  if token.kind not in ("NL", "IN", "OUT"))
        if tokens[last].line != end + 1:
            errors.append(("RCL1202", f"{tokens[first].line}:{tokens[first].column}"))
    return errors


# The constructs before which an annotation stands, by the rule that holds the
# annotation, and for a declaration and a step by its first word.
HOLDERS = {"Import": "import", "Decl": None, "OperationDecl": None, "Item": "values",
           "Step": None, "SessionEntry": "entry", "ParamEntry": "param", "Binding": "binding",
           "Elements": "element", "OwnOutput": "output"}
WORDS = {word: word for word in ("param", "params", "secret", "type", "template", "test", "defaults",
                                 "handler", "operation", "session", "sessions", "match", "group")}
WORDS["primary"] = "param"
# The definitions of the annotations: language.md, section 40.2. The owners,
# or the place; the kind and the number of the arguments; whether a selector
# can stand; and the form of the payload.
LINTED = {"import", "param", "secret", "type", "template", "operation", "session", "entry", "binding",
          "invocation", "group", "output", "element"}
SELECTED = {"import", "param", "params", "secret", "type", "template", "test", "defaults", "handler",
            "operation", "binding", "invocation", "group", "match"}
TAGGED = {"invocation", "group", "match"}
DEFINITIONS = {
    "build": (SELECTED, "ID", 0, 1, False, "condition"),
    "unit.build": ({"file"}, "ID", 0, 1, False, "condition"),
    "nolint": (LINTED, "Symbol", 1, None, True, "string"),
    "tags": (TAGGED, "Symbol", 1, None, False, None),
    "unit.tags": ({"file"}, "Symbol", 1, None, False, None),
    "embed": ({"value"}, "string", 1, 1, False, None),
    "embed.bytes": ({"value"}, "string", 1, 1, False, None),
}


def annotation_definitions(grammar, source):
    """An annotation against its definition: language.md, sections 33.15 and
    40.2. Each annotation gives at most one error."""
    chart = unique_chart(grammar, source)
    if chart is None:
        return []
    errors = {error for part in [chart, *insertion_charts(grammar, source)] for error in misfits(part)}
    return sorted(errors, key=lambda error: tuple(int(n) for n in error[1].split(":")))


def misfits(chart):
    """The errors of the annotations of one chart."""
    tokens = chart.tokens
    nodes = list(tree_nodes(chart, {"OwnerAnnotation", "FileAnnotation", "ValueAnnotation", "Prefix",
                                    "GroupPrefix", *HOLDERS}))
    prefixes = {first: last for name, first, last in nodes
                if name in ("OwnerAnnotation", "Prefix", "GroupPrefix")}
    # An Item that is a Step has the tokens of the Step, which holds the annotation.
    holders = sorted((last - first, name == "Item", name, first, last) for name, first, last in nodes if name in HOLDERS)

    def place(first, last):
        name = next(h[2] for h in holders if h[3] <= first and last <= h[4])
        if HOLDERS[name]:
            return HOLDERS[name]
        while last in prefixes:
            last = prefixes[last]
        return WORDS.get(tokens[last].text, "invocation")

    def wrong(node, first, last):
        end = first + 2
        while tokens[end].text == ".":
            end += 2
        name = "".join(token.text for token in tokens[first + 1:end])
        if name not in DEFINITIONS:
            return first + 1
        owners, kind, least, most, selector, payload = DEFINITIONS[name]
        here = {"FileAnnotation": "file", "ValueAnnotation": "value"}.get(node) or place(first, last)
        if here not in owners:
            return first + 1
        count = 0
        if tokens[end].text == "(":
            close = next(i for i in range(end, last) if tokens[i].text == ")")
            start = end + 1
            for i in range(end + 1, close + 1):
                if tokens[i].text not in (",", ")") or i == start:
                    continue
                count += 1
                texts = [token.kind for token in tokens[start:i] if token.kind != "NL"]
                fits = {"ID": len(texts) == 1 and texts[0] == "ID",
                        "Symbol": texts[0] == "ID",
                        "string": texts[0] in ("STR", "RAW")}[kind]
                if not fits or most is not None and count > most:
                    return start
                start = i + 1
            end = close + 1
        # A bracket after a value annotation is an index of the value.
        if node == "OwnerAnnotation" and tokens[end].text == "[":
            if not selector:
                return end
            end = next(i for i in range(end, last) if tokens[i].text == "]") + 1
        has_payload = node != "ValueAnnotation" and tokens[end].text == ":"
        if has_payload:
            held = [token for token in tokens[end + 1:last] if token.kind != "NL"]
            string = len(held) == 1 and held[0].kind in ("STR", "RAW")
            listed = held[0].text == "["
            fits = {None: False, "string": string,
                    "condition": string or listed if count else not listed}[payload]
            if not fits:
                return end + 1
        if count < least or payload and not has_payload:
            return first + 1
        return None

    errors = []
    for node, first, last in nodes:
        if node in ("OwnerAnnotation", "FileAnnotation", "ValueAnnotation"):
            at = wrong(node, first, last)
            if at is not None:
                errors.append(("RCL1206", f"{tokens[at].line}:{tokens[at].column}"))
    return errors


def has_insertion(text):
    """Whether the text of a string token in double quotes has an insertion:
    a "$" that is neither escaped nor doubled (language.md, section 10.4)."""
    at = 1
    while at < len(text) - 1:
        if text[at] == "\\":
            at += 2
        elif text.startswith("$$", at):
            at += 2
        elif text[at] == "$":
            return True
        else:
            at += 1
    return False


ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", '"': '"'}


def is_blank(token):
    """Whether a string literal holds only spaces, tabs and line breaks,
    after the escapes of a string in double quotes (language.md, section
    10.2). A raw string has no escapes."""
    body = token.text[1:-1]
    if token.kind == "STR":
        text, at = [], 0
        while at < len(body):
            if body[at] == "\\" and body[at + 1:at + 2] == "u":
                text.append(chr(int(body[at + 2:at + 6], 16)))
                at += 6
            elif body[at] == "\\":
                text.append(ESCAPES.get(body[at + 1:at + 2], "\\"))
                at += 2
            else:
                text.append(body[at])
                at += 1
        body = "".join(text)
    return not body.strip(" \t\r\n")


def tag_lists(chart):
    """The lists of @tags and @unit.tags: language.md, sections 33.15 and
    40.8. An owner has one @tags and a file one @unit.tags, and a list
    names a tag once."""
    tokens = chart.tokens
    errors = []
    previous_end = None
    tagged = False
    units = 0
    spans = sorted({(first, last) for _, first, last
                    in tree_nodes(chart, {"OwnerAnnotation", "FileAnnotation"})})
    for first, last in spans:
        if first != previous_end:
            tagged = False
        previous_end = last
        unit = tokens[first + 1].text == "unit"
        name = first + 3 if unit else first + 1
        if tokens[name].text != "tags":
            continue
        if unit:
            units += 1
        if (units > 1) if unit else tagged:
            errors.append(("RCL1201", f"{tokens[first].line}:{tokens[first].column}"))
        tagged = tagged or not unit
        close = next(index for index in range(name, last) if tokens[index].text == ")")
        seen = set()
        symbol, start = "", None
        for index in range(name + 2, close + 1):
            text = tokens[index].text
            if text in (",", ")"):
                if symbol:
                    if symbol in seen:
                        errors.append(("RCL1201", f"{tokens[start].line}:{tokens[start].column}"))
                    seen.add(symbol)
                symbol, start = "", None
            elif tokens[index].kind != "NL":
                start = index if start is None else start
                symbol += text
    return errors


def annotation_payloads(grammar, source):
    """The static payloads of annotations: language.md, sections 33.15, 40.4
    and 40.6. A string of a condition and a reason have no insertion, a
    reason is not blank, and no two entries of @nolint before one owner
    have the same rule and the same selector. The lists of @tags and
    @unit.tags name a tag once, and an owner has one such list (section
    40.8)."""
    chart = unique_chart(grammar, source)
    if chart is None:
        return []
    tokens = chart.tokens
    errors = tag_lists(chart)
    for part in [chart, *insertion_charts(grammar, source)]:
        for _, first, last in tree_nodes(part, {"AnnotationPayload", "ValueAnnotation"}):
            for token in part.tokens[first:last]:
                if token.kind == "STR" and has_insertion(token.text):
                    errors.append(("RCL1204", f"{token.line}:{token.column}"))
    seen = set()
    previous_end = None
    spans = sorted({(first, last) for _, first, last in tree_nodes(chart, {"OwnerAnnotation"})})
    for first, last in spans:
        if first != previous_end:
            seen = set()
        previous_end = last
        if tokens[first + 1].text != "nolint":
            continue
        close = next(index for index in range(first, last) if tokens[index].text == ")")
        selector = ""
        if tokens[close + 1].text == "[":
            end = next(index for index in range(close, last) if tokens[index].text == "]")
            selector = "".join(token.text for token in tokens[close + 2:end])
        symbol, start = "", None
        for index in range(first + 3, close + 1):
            text = tokens[index].text
            if text in (",", ")"):
                if symbol:
                    if (symbol, selector) in seen:
                        errors.append(("RCL1201", f"{tokens[start].line}:{tokens[start].column}"))
                    seen.add((symbol, selector))
                symbol, start = "", None
            elif tokens[index].kind != "NL":
                start = index if start is None else start
                symbol += text
        reason = next(token for token in reversed(tokens[first:last]) if token.kind in ("STR", "RAW"))
        if reason.kind == "STR" and has_insertion(reason.text):
            errors.append(("RCL1204", f"{reason.line}:{reason.column}"))
        elif is_blank(reason):
            errors.append(("RCL1202", f"{reason.line}:{reason.column}"))
    return sorted(errors, key=lambda error: tuple(int(n) for n in error[1].split(":")))


# The structural properties that an owner has at most once (language.md,
# sections 12.5, 15.1 and 33.15), with the key of a hook as its words.
ONCE = {"when", "title", "each", "concurrency", "maxFailures", "policy", "notify", "deferHandlers",
        "onfailure", "always", "output", "outputs", "steps", "args", "sensitive",
        "using"}
# The properties that a group has at most once, and that are arguments
# of an invocation.
GROUP_ONCE = {"on"}


def owner_properties(grammar, source):
    """Repeated, exclusive, separated and missing properties of one owner:
    its prefix properties, its header guard, and the properties of its line
    or block (language.md, sections 15.1, 33.15 and 39.12). The header guard
    counts as a when, and the title in the head of a group as the first
    title; neither separates dotted keys. A group needs a title and steps."""
    chart = unique_chart(grammar, source)
    if chart is None:
        return []
    tokens = chart.tokens
    errors = []

    def entry_key(first, last):
        """The words of a key and the index of its first token."""
        start = first + 2 if tokens[first].text == "@" else first
        parts = []
        depth = 0
        for index in range(start, last):
            text = tokens[index].text
            if tokens[first].text == "@" and text == "]" and depth == 0:
                break
            if text in ("(", "[", "{"):
                depth += 1
            elif text in (")", "]", "}"):
                depth -= 1
            elif text == ":" and depth == 0:
                break
            parts.append(text)
        return "".join(parts), start

    def check(entries):
        seen = {}
        exclusive = None
        plain = set()
        dotted = set()
        previous = None
        group = None
        for key, index, header in entries:
            if key == "group":
                group = (index, header)
                continue
            token = tokens[index]
            at = f"{token.line}:{token.column}"
            first_part = key.split(".")[0]
            if key in ONCE or (key in GROUP_ONCE and group is not None):
                if key in seen:
                    errors.append(("RCL1201", at))
                seen[key] = at
            if first_part in ("output", "outputs"):
                if exclusive is not None and exclusive != first_part:
                    errors.append(("RCL1203", at))
                exclusive = exclusive or first_part
            if header:
                continue
            if "." in key:
                if first_part in plain or (first_part in dotted and previous != first_part):
                    errors.append(("RCL1201", at))
                dotted.add(first_part)
            else:
                if key in dotted:
                    errors.append(("RCL1201", at))
                plain.add(key)
            previous = first_part
        if group is not None:
            word, head = group
            if "title" not in seen:
                errors.append(("RCL1202", f"{tokens[word].line}:{tokens[word].column}"))
            if "steps" not in seen:
                token = tokens[head if head is not None else word]
                errors.append(("RCL1202", f"{token.line}:{token.column}"))

    def walk(name, first, last, entries):
        if name in ("Step", "Case"):
            entries = []
            descend(name, first, last, entries)
            check(entries)
            return
        if entries is not None:
            if name in ("Prefix", "GroupPrefix", "Part", "LinePart", "GroupPart"):
                if name != "GroupPart" or tokens[first].text not in ("values", "defaults", "handler", "sessions"):
                    key, index = entry_key(first, last)
                    entries.append((key, index, False))
                    descend(name, first, last, None)
                    return
            if name == "HeaderGuard":
                entries.append(("when", first, True))
            if name == "Group":
                head = first + 1 if tokens[first + 1].text not in ("as", ":") else None
                entries.append(("group", first, head))
                if head is not None:
                    entries.insert(0, ("title", head, True))
        descend(name, first, last, entries)

    def descend(name, first, last, entries):
        for rule in chart.grammar.by_lhs[name]:
            if not chart.count_seq(rule, 0, first, last):
                continue
            for symbol, start, end in chart.readings(rule, 0, first, last, limit=1)[0]:
                if isinstance(symbol, str):
                    walk(symbol, start, end, entries)
            return

    walk("File", 0, len(tokens), None)
    return sorted(errors, key=lambda error: tuple(int(n) for n in error[1].split(":")))


def defaults_entries(grammar, source):
    """The value of the entry policy and of the entry args of defaults:
    language.md, sections 33.15 and 39.5. It is a block of fields, or
    braces without a type that are the whole value; a dotted key gives one
    field of it. Another value is RCL1202, at its first token."""
    chart = unique_chart(grammar, source)
    if chart is None:
        return []
    tokens = chart.tokens
    nodes = tree_nodes(chart, {"EntryKey", "Fields", "Expr", "RecordLiteral"})
    fields = {first for name, first, _ in nodes if name == "Fields"}
    # The longest expression that starts at a token is the whole value.
    ends = {}
    for name, first, last in nodes:
        if name == "Expr":
            ends[first] = max(last, ends.get(first, last))
    fields |= {first for name, first, last in nodes
               if name == "RecordLiteral" and ends.get(first) == last}
    errors = []
    for name, first, last in nodes:
        if (name != "EntryKey" or last != first + 1 or tokens[first].text not in ("policy", "args")
                or tokens[last].text != ":" or last + 1 in fields):
            continue
        value = next((token for token in tokens[last + 1:]
                      if token.kind not in ("NL", "IN", "OUT")), None)
        if value is not None:
            errors.append(("RCL1202", f"{value.line}:{value.column}"))
    return sorted(errors, key=lambda error: tuple(int(n) for n in error[1].split(":")))


# The postparse checks that the review implements, by their names in
# tools/negative_syntax_stages.json.
POSTPARSE_CHECKS = {
    "owner_properties": owner_properties,
    "prefix_attachment": prefix_attachment,
    "annotation_payloads": annotation_payloads,
    "annotation_definitions": annotation_definitions,
    "defaults_entries": defaults_entries,
}


def negative_stage(parses, messages):
    """Classify the stage at which a negative syntax source is rejected."""
    if parses == 1:
        return "postparse"
    if parses != 0 or not messages:
        return "ambiguous"
    message = messages[0]
    if message.startswith("scanner:"):
        return "scanner"
    if "source rule" in message:
        return "source-space"
    if "no parse as" in message or message.startswith("an empty "):
        return "grammar"
    return "unknown"


# The codes that the review gives a rejection by the grammar: those of
# section 33.14 of language.md, and RCL1205 of section 3.3 for a reserved
# word that starts a statement. A case with another code names a rule of
# its own; the review compares only its position.
GRAMMAR_CODES = {"RCL1101", "RCL1002", "RCL1205"}


def negative_manifest(root):
    path = root / "tools" / "negative_syntax_stages.json"
    return json.loads(path.read_text(encoding="utf-8"))


def negative_cases(root):
    """The syntax cases with an error, by "file:name"."""
    cases = {}
    for path in sorted((root / "conformance" / "syntax").glob("*.yaml")):
        for case in load(path)[0]["cases"]:
            if "error" in case:
                cases[f"{path.name}:{case['name']}"] = case
    return cases


def deferred_reason(entry):
    reason = entry.get("deferred")
    return isinstance(reason, str) and reason.strip() != ""


def check_negative_syntax(grammar, root, review_source=review, cases=None):
    """Check every rejected syntax fixture or name its deferred stage.
    Return the errors, the count of each stage, the number of deferred
    postparse checks, and the number of deferred positions."""
    manifest = negative_manifest(root)
    if cases is None:
        cases = negative_cases(root)
    errors = []
    for missing in sorted(cases.keys() - manifest.keys()):
        errors.append(f"negative syntax {missing}: no stage classification")
    for stale in sorted(manifest.keys() - cases.keys()):
        errors.append(f"negative syntax {stale}: stale stage classification")
    counts = {stage: 0 for stage in ("scanner", "grammar", "source-space", "postparse")}
    deferred = 0
    deferred_positions = 0
    for label in sorted(cases.keys() & manifest.keys()):
        case, entry = cases[label], manifest[label]
        expected = entry.get("stage")
        if expected not in counts:
            errors.append(f"negative syntax {label}: invalid stage {expected!r}")
            continue
        counts[expected] += 1
        parses, messages = review_source(grammar, case["source"], "file")
        actual = negative_stage(parses, messages)
        if actual != expected:
            errors.append(f"negative syntax {label}: expected {expected}, got {actual}: {messages}")
            continue
        if expected == "scanner":
            position = re.search(r"^scanner: (\d+:\d+):", messages[0])
            if not position:
                errors.append(f"negative syntax {label}: scanner omitted the source position: {messages[0]}")
            elif position.group(1) != case["error"]["at"]:
                errors.append(f"negative syntax {label}: expected {case['error']['at']}, "
                              f"got {position.group(1)}: {messages[0]}")
        elif expected == "source-space":
            position = re.match(r"(\d+:\d+): source rule", messages[0])
            if not position:
                errors.append(f"negative syntax {label}: source-space check omitted the source position")
            elif position.group(1) != case["error"]["at"]:
                errors.append(f"negative syntax {label}: expected {case['error']['at']}, "
                              f"got {position.group(1)}: {messages[0]}")
        elif expected == "grammar":
            if entry.get("check"):
                errors.append(f"negative syntax {label}: rejection has unused postparse metadata")
                continue
            diagnostic = grammar_diagnostic(messages[0])
            wanted = (case["error"]["code"], case["error"]["at"])
            matched = diagnostic is not None and (
                diagnostic == wanted
                or (wanted[0] not in GRAMMAR_CODES and diagnostic[1] == wanted[1]))
            if deferred_reason(entry):
                if matched:
                    errors.append(f"negative syntax {label}: the review now computes {diagnostic}; "
                                  f"remove the deferred reason")
                else:
                    deferred_positions += 1
            elif entry.get("deferred") is not None:
                errors.append(f"negative syntax {label}: an empty deferred reason")
            elif not matched:
                errors.append(f"negative syntax {label}: expected {wanted}, got {diagnostic}: {messages[0]}")
        elif expected == "postparse":
            if entry.get("check") in POSTPARSE_CHECKS:
                diagnostics = POSTPARSE_CHECKS[entry["check"]](grammar, case["source"])
                wanted = (case["error"]["code"], case["error"]["at"])
                if not diagnostics or diagnostics[0] != wanted:
                    errors.append(f"negative syntax {label}: expected {wanted}, got {diagnostics}")
            elif isinstance(entry.get("deferred"), str) and entry["deferred"].strip():
                deferred += 1
            else:
                errors.append(f"negative syntax {label}: accepted without a check or deferred reason")
        elif entry.get("check") or entry.get("deferred"):
            errors.append(f"negative syntax {label}: rejection has unused postparse metadata")
    return errors, counts, deferred, deferred_positions


def check_invocation_spacing(grammar, root):
    """Exercise the existing negative fixture and paired positive sources."""
    cases = load(root / "conformance" / "syntax" / "slice1.yaml")[0]["cases"]
    fixture = next(case for case in cases if case["name"] == "argument without a space")
    negative = [(fixture["source"], fixture["error"]["at"])]
    negative += [(source + "\n", f"1:{source.index(mark) + 1}") for source, mark in (
        ("module.retention(dir)", "("),
        ("retention[value]", "["),
        ('retention"arg"', '"'),
        ("retention-1", "-"),
    )]
    positive = (
        "retention (dir)\n", "module.retention (dir)\n", "retention [value]\n",
        'retention "arg"\n', "retention -1\n", "output: retention(dir)\n",
        "output: source[0]\n", "output: module.retention(dir)\n",
    )
    errors = []
    for source, position in negative:
        parses, messages = review(grammar, source, "file")
        if parses != 0 or not any(message.startswith(position + ": source rule") for message in messages):
            errors.append(f"invocation-space negative {source.strip()!r}: {parses}, {messages}")
    for source in positive:
        parses, messages = review(grammar, source, "file")
        if parses != 1:
            errors.append(f"invocation-space positive {source.strip()!r}: {parses}, {messages}")
    return errors


def check_optional_comma_fixtures(grammar, root):
    """Keep the parsed words and canonical separator placement in fixtures."""
    path = root / "conformance" / "syntax" / "optional-inline-commas.yaml"
    errors = []

    def structure(source):
        tokens, _ = scan(source)
        chart = Chart(grammar, tokens, "File")
        if not chart.accepted or chart.count("File", 0, len(tokens)) != 1:
            return None
        spans = []

        def walk(name, first, last):
            if name in ("Invoke", "Header", "Head", "LinePart"):
                spans.append((name, first, last))
            for rule in chart.grammar.by_lhs[name]:
                if not chart.count_seq(rule, 0, first, last):
                    continue
                for symbol, start, end in chart.readings(rule, 0, first, last, limit=1)[0]:
                    if isinstance(symbol, str):
                        walk(symbol, start, end)
                return

        walk("File", 0, len(tokens))
        parts = [first for name, first, _ in spans if name == "LinePart"]
        skip = {first - 1 for first in parts if first and tokens[first - 1].text == ","}
        normalized = [(token.kind, token.text) for index, token in enumerate(tokens)
                      if index not in skip]
        return tokens, spans, parts, normalized

    for case in load(path)[0]["cases"]:
        if "formatted" not in case:
            continue
        original = structure(case["source"])
        canonical = structure(case["formatted"])
        if original is None or canonical is None:
            errors.append(f"optional commas {case['name']}: source or formatted text has no unique parse")
            continue
        if original[3] != canonical[3]:
            errors.append(f"optional commas {case['name']}: formatting changes parsed tokens")
        tokens, spans, parts, _ = canonical
        headers = [span for span in spans if span[0] == "Header"]
        if len(headers) != 1:
            errors.append(f"optional commas {case['name']}: expected one invocation header")
            continue
        head_end = next(last for name, _, last in spans if name == "Head")
        header_end = next(last for name, _, last in spans if name == "Header")
        for index, first in enumerate(parts):
            comma = first > 0 and tokens[first - 1].text == ","
            expected = index > 0 or head_end != header_end
            if comma != expected:
                errors.append(f"optional commas {case['name']}: noncanonical separator "
                              f"at {tokens[first].line}:{tokens[first].column}")
    return errors


def check_nullable_preflight():
    """Keep nullable repetitions out of the expanded chart grammar."""
    source = 'File = A\nExpr = "x"\nA = ("x"?)*\n'
    try:
        Grammar(source)
    except ValueError as error:
        if "A repeats a nullable term with *" in str(error):
            return []
        return [f"nullable preflight reported the wrong error: {error}"]
    return ["nullable preflight accepted a repetition with an empty operand"]


def check_recursion_preflight():
    """Keep zero-width recursion out of the expanded chart grammar."""
    source = 'File = A\nExpr = "x"\nA = B | "x"\nB = A\n'
    try:
        Grammar(source)
    except ValueError as error:
        if "recursion can consume no input" in str(error):
            return []
        return [f"recursion preflight reported the wrong error: {error}"]
    return ["recursion preflight accepted a zero-width cycle"]


def check_negative_guard(grammar, root):
    """A fixture accepted by a broken reviewer must fail the negative gate."""
    def accepts_everything(_grammar, _source, _kind):
        return 1, []

    errors, _, _, _ = check_negative_syntax(grammar, root, accepts_everything)
    witness = "slice1.yaml:argument without a space"
    if any(witness in error and "got postparse" in error for error in errors):
        return []
    return ["negative syntax guard did not reject an accepted invalid source"]


def check_position_guard(grammar, root):
    """A case with a wrong position must fail the negative gate for every
    stage whose position the review computes, and a case with the wrong
    code must fail it for the grammar."""
    manifest = negative_manifest(root)
    cases = negative_cases(root)
    errors = []
    for stage, field in (("scanner", "at"), ("source-space", "at"), ("grammar", "at"), ("grammar", "code")):
        label = next(name for name in sorted(cases)
                     if manifest.get(name, {}).get("stage") == stage
                     and "deferred" not in manifest[name]
                     and (stage != "grammar" or cases[name]["error"]["code"] in GRAMMAR_CODES))
        if field == "at":
            wrong = "999:1"
        else:
            wrong = sorted(GRAMMAR_CODES - {cases[label]["error"]["code"]})[0]
        case = dict(cases[label], error=dict(cases[label]["error"], **{field: wrong}))
        found, _, _, _ = check_negative_syntax(grammar, root, cases={label: case})
        if not any(error.startswith(f"negative syntax {label}: expected") and wrong in error
                   for error in found):
            errors.append(f"negative syntax position guard: the {field} {wrong} of {label} "
                          f"was not reported")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verbose", action="store_true",
                        help="also list the sources without a parse that are no error")
    parser.add_argument("root", nargs="?", default=".")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    preflight_errors = check_nullable_preflight() + check_recursion_preflight()
    for error in preflight_errors:
        print(error)
    grammar_text = (root / "spec" / "grammar.ebnf").read_text(encoding="utf-8")
    grammar = Grammar(grammar_text)

    command_line_errors = check_command_line(grammar_text)
    for error in command_line_errors:
        print(error)

    root_errors, root_counts = check_grammar_roots(grammar_text, grammar, root)
    for error in root_errors:
        print(error)

    spacing_errors = check_invocation_spacing(grammar, root)
    for error in spacing_errors:
        print(error)

    comma_errors = check_optional_comma_fixtures(grammar, root)
    for error in comma_errors:
        print(error)

    negative_errors, negative_counts, negative_deferred, positions_deferred = (
        check_negative_syntax(grammar, root))
    for error in negative_errors:
        print(error)
    guard_errors = check_negative_guard(grammar, root) + check_position_guard(grammar, root)
    for error in guard_errors:
        print(error)

    reviewed = 0
    unparsed = 0
    errors = (len(preflight_errors) + len(command_line_errors) + len(root_errors)
              + len(spacing_errors) + len(comma_errors)
              + len(negative_errors) + len(guard_errors))
    source_counts = {}
    for label, kind, text, required in [*case_sources(root), *fenced_sources(root)]:
        reviewed += 1
        parses, messages = review(grammar, text, kind, source_counts)
        if parses == 1:
            continue
        if parses == 0 and not required:
            unparsed += 1
            if not args.verbose:
                continue
            print(f"{label}: no parse, which is no error here")
        else:
            errors += 1
            print(f"{label}: {'two parses' if parses == 2 else 'no parse'}")
        for message in messages:
            print(f"  {message}")
    print(f"{reviewed} sources reviewed, {unparsed} of them a part of a file or of a later part, "
          f"{errors} errors", file=sys.stderr)
    print(f"{sum(negative_counts.values())} rejected syntax cases classified: "
          + ", ".join(f"{stage} {count}" for stage, count in negative_counts.items())
          + f"; {negative_deferred} postparse checks deferred, "
          + f"{positions_deferred} positions of the grammar deferred", file=sys.stderr)
    if "File" in root_counts:
        root_counts["File"]["valid"] = source_counts.get("File", 0)
        root_counts["File"]["invalid"] = sum(negative_counts.values())
    print("grammar roots: " + ", ".join(
        (f"File {counts['valid']} corpus sources/{counts['invalid']} negative cases "
         f"({counts['layer']})" if name == "File" else
         f"{name} {counts['valid']} valid/{counts['invalid']} invalid ({counts['layer']})")
        for name, counts in sorted(root_counts.items()))
        + f"; Expr {source_counts.get('Expr', 0)} insertion checks"
        + ("; gaps: " + ", ".join(root_errors) if root_errors else "; gaps: none"),
        file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.setrecursionlimit(100000)
    threading.stack_size(256 * 1024 * 1024)
    result = []
    worker = threading.Thread(target=lambda: result.append(main()))
    worker.start()
    worker.join()
    sys.exit(result[0] if result else 2)
