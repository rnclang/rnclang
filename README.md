# Runcil

Runcil is a declarative language for scenarios that configure and operate
hosts: packages, services, files, users, commands, and the order between them.
A scenario is a `.rcl` file. The `runcil` command runs it against local and
remote hosts, or builds it into one static program that can be copied to a
host and run there.

This repository holds the specification. It is the reference for every
implementation and does not depend on one: the rules, the grammar, the
diagnostic codes, the contracts of the operations, and the conformance cases
are text and data.

Runcil is a new language. It takes ideas and experience from GDX, the language
of [godexer](https://github.com/go-extras/godexer), and is not compatible with
it: a GDX scenario does not run unchanged, and there is no converter.

The design decisions and the plan of work are in [design/](design/README.md).

**Status:** design. The specification is being moved over from GDX and
reviewed. Nothing is stable yet.

Runcil has three repositories:

- [rnclang/rnclang](https://github.com/rnclang/rnclang): the specification of the language.
- [rnclang/runcil](https://github.com/rnclang/runcil): the `runcil` command, which checks, formats,
  lints, runs and builds scenarios.
- [rnclang/runtime](https://github.com/rnclang/runtime): the runtime that every built program
  contains.

## Layout

| Directory | Content | Status |
|---|---|---|
| [spec/](spec/) | The language, its canonical text, the values, the operations, the standard packages, sensitive values, sessions, inventories, network operations and streams, the project and its packages, dry runs, the command line of a scenario, the record of a run, the events of a run, the plan, the diagnostic codes, the contracts and the profiles | Normative |
| [std/](std/README.md) | The composed operations and the standard packages, written in Runcil | Normative for what they do; how they do it is one way to meet their contracts |
| [conformance/](conformance/) | Test cases as data | Tests, not law |
| [examples/](examples/README.md) | Scenarios that show the language | Not normative |
| [design/](design/README.md) | Design decisions and the plan of work | Not normative |
| [tools/](tools/) | Scripts that check this repository | Not normative |

## What is normative

The observable behavior of an implementation is normative. Its structure is
not.

Normative:

- Whether a source file is accepted.
- The code and the position of the first diagnostic.
- The canonical text that the formatter writes ([spec/format.md](spec/format.md)).
- The value of every expression, including its type, its text form and its
  serialized form.
- The meaning of a plan: every engine runs every valid plan with the same
  result.
- The events of a run and its result, for the same answers of the outside
  world.
- The command line of a scenario, the sources of secrets and the exit
  statuses, for a tool and for a built program alike.

Not normative:

- The text of a message, a suggestion, colors and layout.
- The syntax tree and every other internal representation.
- The names of packages, types and functions in an implementation.
- Timing, and the order of events of work that runs concurrently, beyond
  what the language defines.

If two files of the specification disagree:

1. The grammar in `spec/grammar.ebnf` decides over examples and prose about
   syntax.
2. A contract file in `spec/contracts/` decides over a table in a document.
3. `spec/values.md` decides over `spec/language.md` about the details of
   values.
4. A conformance case never decides. A case that contradicts the text is a
   bug in the case.

Nothing in `spec/`, `std/` and `conformance/` names an implementation
language, its compiler or its packages. An implementation in any language
can use the rules, the grammar, the codes, the contracts and the cases as
they are. The documents in `design/` are the only place where the
implementation is discussed.
