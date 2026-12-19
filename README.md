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
