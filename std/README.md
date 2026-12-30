# The standard modules

This directory holds the composed operations of the prelude and the standard
packages, written in Runcil. Every implementation compiles or interprets them
like any other module.

The contract of an operation and the calls of the interface `host` that the
specification lists for it are normative. A module here is one way to meet
them. An implementation can replace a module with its own code if the calls
and the result stay the same.

[language.md](../spec/language.md), section 13.16, says how an operation is a
module. [std.md](../spec/std.md) specifies the operations of the standard
packages.

## Layout

| Path | Content |
|---|---|
| `prelude/package.yaml` | The manifest of the composed operations of the prelude, which need no import |
| `prelude/*.rcl` | Their modules, and the modules that these import |
| `<name>/package.yaml` | The manifest of the standard package `std/<name>`, which a scenario imports with `import "std/<name>"` |
| `<name>/*.rcl` | The modules of that package |

An import of `std/prelude` gives the names of the prelude an alias: the
record types of its contracts, and its operations, those of the contracts
and those of this manifest ([language.md](../spec/language.md), section
28.8). A module of this directory resolves its names by its own
declarations, whatever the file that invokes its operation declares
(section 13.10 there).

`prelude/package.yaml` lists `file.line` and `file.block`
([operations.md](../spec/operations.md), sections 4.9 and 4.10), `facts` and
`facts.user` (section 8), and the state operations `package`,
`package.upgrade`, `service`, `service.restart`, `service.reload`, `user` and
`user.group` (section 9). It marks `facts` with `once: session`, and gives
`package` the deadline `30m` and `package.upgrade` the deadline `1h`.

## The keys of a manifest

A manifest is a `package.yaml`. [project.md](../spec/project.md), section 3,
defines its keys, and
[package.schema.json](../spec/project/package.schema.json) its form. A
manifest of this directory has no `version`, because a standard package has
the version of the tool, and no `packages` and no `native`.

The optional `constants` mapping supplies public strings under the import
alias. For example, `std/apt/package.yaml` defines `manager` and a caller
writes `apt.manager`. Reading the name loads no operation module.

## The check

The check of this repository validates every manifest against the schema. It
parses every module of `prelude/`, follows its imports and the operations of
the prelude that it invokes, and finds every operation that the module can
reach. A profile lists an operation of the prelude only if it lists all of
these too ([profiles/README.md](../spec/profiles/README.md)).

It also reads every module of this directory for a value that can be null
where one is required, such as `when: written.changed`: `changed` is a `bool?`
([language.md](../spec/language.md), sections 5.7 and 16.1).
