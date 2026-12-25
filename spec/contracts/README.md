# Contracts

A scenario is checked against contracts, never against code. A contract file describes operations, session interfaces, session types, types and functions, with the types of the language only. It names no type, package or symbol of a programming language. How a contract maps to code is the business of each implementation.

| File | Holds |
|---|---|
| [core.yaml](core.yaml) | The core operations. [operations.md](../operations.md) defines what they do |
| [functions.yaml](functions.yaml) | The standard functions. [values.md](../values.md) defines their results |
| [ssh.yaml](ssh.yaml) | The session type `ssh`. [sessions.md](../sessions.md) defines what it does |
| [net.yaml](net.yaml) | The network operations. [network.md](../network.md) defines what they do |
| [schema.json](schema.json) | The form of a contract file, as a JSON Schema |

The contract decides where it and a table of the text differ.

## Keys of a file

| Key | Meaning |
|---|---|
| `contract` | The version of the format of the file: `1` |
| `name` | The name of the contract |
| `version` | The version of the package that the contract belongs to. The core has none |
| `types` | Record types and scalar types, by name |
| `interfaces` | Session interfaces, by name |
| `sessions` | Session types, by name |
| `commands` | Operations that belong to no interface, by name |
| `functions` | Functions, by name. See below |

## Operations

An operation is a command of the file or of an interface. Its name is the key under `commands`, and the head of an invocation writes it so: `message`, `exec`.

| Key | Meaning |
|---|---|
| `receiver` | The interface whose session the operation needs: an interface of the file or of [core.yaml](core.yaml). A command of an interface has none: it belongs to the interface |
| `primary` | The argument that the primary argument of an invocation binds ([language.md](../language.md), section 12.4) |
| `formOf` | `exec` for another form of the same process operation on the same interface. The engine translates its arguments and result by [operations.md](../operations.md), sections 3.7 and 3.8 |
| `changed` | Required. The value after success before policies. `false` means no change, `true` means that every success changes the machine, `null` means the operation cannot tell, and `computed` means it determines the value for each call. A read-only process always has `false` |
| `arguments` | The arguments, by name |
| `result` | The fields of the result that the operation adds to the common fields of operations.md, section 1, in their order |
| `capabilities` | What the operation can do besides its work. See below |
| `manages` | The thing on a machine that the operation manages, such as the file of `file`. See below. An operation that manages none it could name, such as `exec`, has no such key |
| `deprecated` | `true` if a linter advises against the operation ([language.md](../language.md), section 40.7). It changes nothing else |
| `timeout` | The default deadline of the operation: a duration literal such as `30m`, or `none`. Without the key it is 10 minutes. `none` means that the operation has no default deadline, and only `sleep`, `prompt` and `prompt.secret` have it. The policy `timeout` of a step replaces the default ([execution.md](../execution.md), section 3.5) |

## Arguments

| Key | Meaning |
|---|---|
| `type` | The type of the argument |
| `required` | `true` if an invocation must bind the argument |
| `default` | The value of an argument that is not bound, in the notation of [values.md](../values.md), section 16 |
| `enum` | The strings that a `string` argument can have |
| `minimum`, `maximum` | Limits of an `int` or a `duration` argument |
| `minItems` | The smallest length of a list argument |
| `sensitive` | How the argument treats a sensitive value: `accept` keeps it protected, `expose` passes it on where it can be seen, `reject` or no key accepts none |
| `literal` | `command` reads a string literal for a `list[string]` argument as a command line. `script` reads a string literal for a `string` argument as a shell script ([language.md](../language.md), sections 12.10 and 12.11) |
| `utf8` | `true` on a `bytes` argument also accepts a `string` and uses its UTF-8 bytes. No line feed is added |
| `deprecated` | `true` if a linter advises against binding the argument ([language.md](../language.md), section 40.7). It changes nothing else |
| `single` | `true` if the argument also accepts one value of the type `T` and means the list with that element ([language.md](../language.md), section 39.6). It belongs to an argument of the type `list[T]` |
| `std` | `true` if only a module of `std/` can bind the argument ([language.md](../language.md), section 13.16). Elsewhere its name is the error `RCL2202`, as for an argument that the contract does not have |

An operation that is a module has no contract file. A parameter of its module gets `literal: command`, `utf8` or `single` from a marker: the word `command`, `utf8` or `single` before its name ([language.md](../language.md), section 6.7).

A value outside `enum`, `minimum`, `maximum` or `minItems` is the error `RCL4005`, at the value ([language.md](../language.md), section 12.9). For a list or a map, `sensitive` holds for every element. The keys of a map are always public.

## The thing that an operation manages

```yaml
file:
  manages: {kind: file, key: [path]}
```

`manages` says which arguments name the thing. The event `started` of the operation holds their values ([events.md](../events.md), section 3), so a reader of the events can list what a scenario manages. The key changes nothing in a run. An operation of a package has it in `package.yaml` ([project.md](../project.md), section 3).

| Key | Meaning |
|---|---|
| `kind` | The kind of the thing: `file`, `directory`, `package`, `service`, `user` or `group`, or a kind of a package, which stands behind the name of the package: `std/cron/job` |
| `key` | The arguments that name the thing among those of its kind on one machine, in their order. Each has the type `string`, `int` or `bool`, or is nullable or a list of one of them. The list is empty for a thing that a machine has once, such as its host name |
| `part` | `true` if other steps can manage the rest of the thing. A line of a file is a part of the file. Without the key the operation manages the whole thing |

- At most one argument of `key` is a list, such as `names` of `package`. The operation then manages one thing for each element.
- An argument that is `null` stays in the key: the job of `cron.job` without `user` belongs to the user of the session. But if every argument of `key` is `null`, the operation manages nothing: `random.string` without `path` writes no file.
- Two kinds are equal if their names are equal. An operation of a package can manage a thing of a kind of the prelude, as `ini.option` manages a part of a `file`.

## Result fields

| Key | Meaning |
|---|---|
| `type` | The type of the field |
| `optional` | `true` if the field can be missing: it is present only if the operation ran to its end. [language.md](../language.md), section 16.9, says where the checker treats it as present |
| `sensitive` | `true` if the field is always sensitive, or the name of an argument: the field is sensitive if the value of that argument is |

## Interfaces and session types

| Key | Meaning |
|---|---|
| `interfaces.<name>.commands` | The operations of the interface. They have the form of an operation without `receiver` |
| `interfaces.<name>.default` | The session type of the target when nothing else sets it. It needs no arguments |
| `sessions.<name>.implements` | The interfaces that the session type implements. It provides their operations |
| `sessions.<name>.profile` | Required. Where a session of this type gets its profile. See below |
| `sessions.<name>.arguments` | The arguments of a session of this type, with the keys of the arguments of an operation |
| `sessions.<name>.capabilities` | What a session of this type can do. See below |

### The profile of a session type

Every session has a profile, which says what the system of its machine provides ([sessions.md](../sessions.md), section 1.3; [profiles/README.md](../profiles/README.md)). A session type says with `profile` where the profile of its sessions comes from. The key has one of three forms:

| `profile` | A session of the type has | Of the prelude |
|---|---|---|
| `build` | The profile of the program: that of its build target. The session works on the machine of the program | `local` |
| `{session: a}` | The profile of the session that its argument `a` holds. `a` is an argument of the session type whose type is a session. The session works through that session, on its machine. Without the argument it works through the target, and has its profile | `sudo`, with `via` |
| `{argument: a}` | The profile that its argument `a` names. `a` is a `string` argument of the session type with a `default` and an `enum`, and each value of the `enum` is the `name` of a profile. A scenario gives it as a constant expression. The session reaches a machine of its own | `ssh`, with `os` |

A session type of the third form supplies two things. Its contract names the profiles that it can reach, so that the check knows the profile of every session before the run. And each time it opens a session, it reports the name of the kernel of its machine, which the engine compares with the key `kernel` of the profile (sessions.md, section 4.2). A session type of a later part or of a package brings a machine of another kind in this way: it implements `host`, or an interface of its own, and names its profiles.

## Types

A record type has `fields`. A field has `type`, and optionally `optional` or `default`, and the limits of an argument. `default` is the value of a field that a record does not give, in the notation of [values.md](../values.md), section 16, as for an argument. An empty map is `{$map: {}}`, because `{}` is a record without fields. A value outside the limits of a field does not fit where data is decoded or bound ([values.md](../values.md), section 12.3). A type with `scalar: string` in the place of `fields` is a scalar type: its values are text, and it is assignable only to itself.

## Capabilities

The set of capabilities is closed.

| Capability | Of | Values | Meaning |
|---|---|---|---|
| `planning` | Operation | `true`, `false`, `conditional` | How a dry run treats the operation: `true` performs it, `conditional` performs it if its argument `readOnly` is `true`, and `false` or no key leaves it out |
| `application` | Operation | `true`, `false` | With `planning: true`, a dry run reads and compares, and leaves the change out |
| `reconciliation` | Operation | `true`, `false` | The operation can be performed again after an outcome that is unknown |
| `cancellation` | Operation | `true`, `false` | The operation can be stopped while it runs |
| `diff` | Operation | `true`, `false` | The operation can describe its change |
| `concurrentOperations` | Session type | `true`, `false` | A session can perform several operations at the same time |
| `reconnect` | Session type | `true`, `false` | A session can connect again after it lost its machine |

[execution.md](../execution.md), section 3.2, says when `reconciliation` lets the engine try an operation again. [dry-run.md](../dry-run.md) defines the effect of `planning`, `application` and `diff`, and [sessions.md](../sessions.md) that of `concurrentOperations` and `reconnect`.

## Functions

A function computes a value from its arguments and has no effect ([language.md](../language.md), section 8.6). Its name is the key under `functions`, and a call writes it so: `trim`, `json.decode`. A function has one signature, several signatures in `overloads`, or only a `rule`.

| Key | Meaning |
|---|---|
| `typeParameters` | The type parameters in their order, each with `name` and an optional `constraint` ([language.md](../language.md), section 4.8). The explicit ones come first |
| `typeParameters[].explicit` | `true` if a call writes the type argument in brackets: `parse[int]` |
| `arguments` | The arguments in their order, each with `name` and `type` |
| `arguments[].default` | The value of an argument that a call omits, in the notation of [values.md](../values.md), section 16. An argument without a default is required |
| `arguments[].named` | `true` if a call binds the argument by its name only |
| `arguments[].variadic` | `true` for the last argument if it takes zero or more further positional values |
| `arguments[].lazy` | `true` if the argument is evaluated only when the function needs it |
| `arguments[].missing` | `true` if the argument accepts a possibly missing value ([language.md](../language.md), section 5.7) |
| `arguments[].minimum`, `maximum` | Limits of an `int` argument |
| `arguments[].format` | The form of a `string` argument: `regex`, `json-pointer` or `version` |
| `returns` | The type of the result |
| `returnsMissing` | `true` if the result can be missing |
| `overloads` | Several signatures, each with the keys above except `rule`. A call takes the first one that fits ([language.md](../language.md), section 8.6) |
| `rule` | A rule that the signature cannot express: `convert`, `bind`, `render`, `sortBy` or `expose`. The comment at the start of functions.yaml describes each |
| `errors` | The errors of the evaluation, each with `code` and `when` |

The name of a type parameter stands for a type. Every function is pure: its result depends on its arguments only.
