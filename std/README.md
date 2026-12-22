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
| [schema.json](schema.json) | The form of a manifest |

`prelude/package.yaml` lists `file.line` and `file.block`
([operations.md](../spec/operations.md), sections 4.9 and 4.10). The
operations that later parts of the specification add as modules are listed
there too.

## The keys of a manifest

| Key | Meaning |
|---|---|
| `package` | The name, in two parts: who publishes the package, and what it is. `std` is reserved for the packages of this directory |
| `version` | Optional. The version, by semantic versioning |
| `language` | The language version of the modules: `1` |
| `description`, `license` | Optional. Text for a person |
| `operations` | The operations by name. Each entry has the keys below |
| `types` | Optional. A module whose record types the package exports |

| Key of an operation | Meaning |
|---|---|
| `module` | The module that is the operation: a path relative to the manifest that starts with `./` |
| `timeout` | Optional. The default deadline of an invocation, a duration such as `30m`, never `none`. Without it the default is 10 minutes |
| `once` | Optional. `session`: the engine performs the operation once for each session, and every later invocation on that session gets its result. Only for a module without parameters |

## The check

The check of this repository validates every manifest against the schema. It
parses every module of `prelude/`, follows its imports and the operations of
the prelude that it invokes, and finds every operation that the module can
reach. A profile lists an operation of the prelude only if it lists all of
these too ([profiles/README.md](../spec/profiles/README.md)).
