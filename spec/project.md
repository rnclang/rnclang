# The project and its packages

This document is normative. It belongs to [language.md](language.md), language version 1.

It defines the files of a project: `runcil.yaml`, the manifest of the project; `package.yaml`, the manifest of a package; `runcil.lock`, the packages as they were fetched; and the directory `.runcil/packages/`. It defines the digest of a package and what a check, a run and a build read. [tool.md](tool.md#the-project) defines the root of the project. [language.md](language.md), section 13.2, defines `import`, and section 13.16 how an operation is a module.

---

# 1. The files

| Path, from the root of the project | Written by | Content |
|---|---|---|
| `runcil.yaml` | The author | The language version, the versions of the tool, the packages, what the project allows, the sources of secrets, the limits of size and the levels of lint rules (section 2) |
| `runcil.lock` | The tool that fetches packages | Every package from a git repository that the project reaches, with its version, its commit and its digest (section 4) |
| `.runcil/packages/` | The tool that fetches packages | The files of those packages (section 6) |

A package is a directory with the file `package.yaml` (section 3). It provides operations, constants, types and templates under the alias of its import. Its operations are modules ([language.md](language.md), section 13.16).

A project without `runcil.yaml` has the language version 1, no packages, the default limits of size and the default levels of the lint rules. Its `runcil.lock` and `.runcil/packages/` play no part.

The schemas of the three files are JSON Schemas: [project/runcil.schema.json](project/runcil.schema.json), [project/package.schema.json](project/package.schema.json) and [project/lock.schema.json](project/lock.schema.json). Each file is YAML 1.2 with one document, read by [values.md](values.md), section 13, with these rules:

- A key twice in one mapping, a key that the schema does not have, and a value that the schema does not accept are errors.
- A plain scalar that resolves to a `bool`, an `int` or a `float` where a string is expected is an error, and the message says to put the value in quotes: `version: 1.4` is an error, `version: "^1.4"` is a range.

An error in `runcil.yaml` or `runcil.lock` is an error of the project. The tool reports every such error with its place in the file, as `file:line:column`, and with its code where values.md gives one (`RCL6101`, `RCL6102`, `RCL6103`, `RCL6105`). It checks and runs nothing, and ends with the status 2. An error in the `package.yaml` of a package makes that package not available (section 7).

`run`, `test` and a command that builds a program refuse a `runcil.yaml` that somebody else than root and the user of the tool can write, or that is in a directory that such a user can write: its `secrets` name programs that run as the user of the tool. The tool names the file, runs nothing, and ends with the status 2. The owner and the mode decide who can write. An access control list that the mode does not show, as on macOS, is not looked at.

---

# 2. runcil.yaml

```yaml
language: 1

packages:
  acme/login:
    git: https://git.example.com/acme/runcil-login
    version: "^1.2"
  ops/common:
    path: ./packages/common

allow:
  native: []

secrets:
  registryToken:
    env: REGISTRY_TOKEN

limits:
  maxFileSize: 64MiB
  maxProjectSize: 512MiB

lint:
  missing-title: error

ansible:
  accept:
    - roles/redis/tasks/setup-Archlinux.yml
```

| Key | Required | Meaning |
|---|---|---|
| `language` | Yes | The language version of the project: `1`. A tool that does not implement it reports an error of the project. No source file selects a version |
| `tool` | No | The versions of the tool that the project accepts (section 2.6) |
| `packages` | No | The packages that the files of the project import, by name (section 2.1) |
| `allow` | No | `native`: the names of the packages whose code that is not Runcil the project allows (section 2.2) |
| `secrets` | No | The sources of the secrets of the entry scenario, by name. [secrets.md](secrets.md), section 8, defines the entries |
| `limits` | No | `maxFileSize` and `maxProjectSize`: the limits of size of the project (section 2.3) |
| `lint` | No | The level of a lint rule, by the name of the rule (section 2.4) |
| `inventory` | No | When to connect in a run over an inventory (section 2.7) |
| `ansible` | No | `accept`: the files of Ansible whose places that have no form in this language the project accepts (section 2.5) |

## 2.1. Packages

The name of a package has two parts, separated by `/`: who publishes it, and what it is. Each part starts with a lower-case ASCII letter and goes on with lower-case ASCII letters, digits and `-`. `std` is reserved for the standard packages of [std.md](std.md). They are part of the tool, have its version, and need no entry, no lock and no fetch. A key of `packages` that starts with `std/` is an error of the project.

An entry names the source of the package, in one of two forms:

| Keys | Source |
|---|---|
| `git` and `version` | A git repository, and a range of versions. A tool fetches the package into `.runcil/packages/` and pins it in `runcil.lock` |
| `path` | A directory of the project, relative to the root, that starts with `./` or `../`. It must stay inside the root by the rules of [language.md](language.md), section 13.2. The files are read where they are, and the lock file has no entry for them |

A range of versions is `^` followed by one, two or three numbers, or a version of three numbers. A version follows semantic versioning: three numbers, separated by dots, without leading zeros.

- A version of three numbers accepts that version only.
- `^` accepts every version that is not lower than its numbers, a missing number counted as 0, and that has the same numbers up to the first of its numbers that is not 0. If all its numbers are 0, the version must have the same numbers as far as they are given.

| Range | Accepts |
|---|---|
| `^1.4` | From `1.4.0`, below `2.0.0` |
| `^1` | From `1.0.0`, below `2.0.0` |
| `^0.4` | From `0.4.0`, below `0.5.0` |
| `^0.0.3` | `0.0.3` only |
| `^0.0` | From `0.0.0`, below `0.1.0` |
| `1.4.2` | `1.4.2` only |

## 2.2. Code that is not Runcil

A package whose `package.yaml` has the key `native` holds code that is not Runcil. A later part defines that key. Such a package is used only if `allow.native` names it. Otherwise its `import` is the error `RCL2109`, at the path. A package of Runcil modules needs no entry.

`RCL2104` is another case: it means that a system lacks an operation ([profiles/README.md](profiles/README.md)). A caller can tell the two apart.

## 2.3. Limits of size

`maxFileSize` limits the size of one file of the project, and `maxProjectSize` the size of all its files together. A value is an integer above zero, a number of bytes, or a size in the form of [tool.md](tool.md#limits-of-size), such as `64MiB`. The options of the command line come first. The files of packages that a check reads count like every other file of the project.

## 2.4. Levels of lint rules

A key is the name of a lint rule, as [diagnostics.yaml](diagnostics.yaml) registers it and [language.md](language.md), section 40.7, defines it. The value is its level: `off`, `advice` or `error`. A rule that the project does not name has the level `advice`, unless diagnostics.yaml gives it the key `level`. A name that no rule has is an error of the project. A level changes how a linter reports the advice of the rule, and not what an annotation `@nolint` matches (language.md, section 40.6).

## 2.5. Files of Ansible

A tool can take a role of Ansible in an `import` ([tool.md](tool.md#files-of-ansible-in-an-import)). A task of it that has no form in this language is an error, `RCL2110`. Many such tasks stand in files for another system, and the runs of the project never reach them. `ansible.accept` lists files whose tasks of this kind the project accepts: each stays the step `fail`, and a run that reaches it stops there.

- An entry is the path of a file, relative to the root, with `/` between its parts and without `./` in front. It is no pattern.
- An entry without a file is an error of the project. So is an entry for a file that the tool read for the scenario and that has no such place, except the file that is itself the entry of the command: a run reads the variables of its hosts and a check does not, so the two can find other places in it.
- The same holds for a file that is the entry of a command ([tool.md](tool.md#files-of-ansible-as-the-entry)), and for the files of an inventory of Ansible that lie in the project ([inventory.md](inventory.md), section 8.1).
- A tool that takes no files of Ansible reads the key and does nothing with it.

## 2.6. Versions of the tool

The standard packages, the prelude and the part of a program that runs its steps come with the tool. So two versions of the tool can make different programs from the same files. `tool` names the versions that the project accepts, as a range of section 2.1:

```yaml
language: 1
tool: "^0.3"
```

- The version of a tool is that of its release, by semantic versioning, and `version` prints it. A text after the three numbers, such as `-rc.1`, does not count: `0.3.0-rc.1` is `0.3.0` here.
- A tool with another version reports the error `RCL2111` at the value. The message names the range and the version of the tool.
- This error comes before every other error of the project, and the tool reports no other one with it. A key of `runcil.yaml` that the tool does not know can be the reason for the range.
- Every command that reads `runcil.yaml` follows the key. `run` with a program that was built before does not: another tool built that program ([tool.md](tool.md)).
- A version of three numbers, such as `"0.3.1"`, accepts this release and the versions with a text after its numbers. If no machine has one of those, all of them have the same standard packages. The record of a run names the tool that built the program ([tool.md](tool.md), section "The lines").

The version belongs to one tool. Two tools by different makers count their versions on their own, so a project for both has no use for the key. A package names no range: the project chooses its packages and its tool, and only the project can change them.

## 2.7. Connections to inventory hosts

```yaml
language: 1
inventory:
  connect: lazy
```

`inventory` is a mapping with one optional key, `connect`. Its value
is `eager` or `lazy`. Another value is an error of the project
(`RCL6103` at the value). This setting selects the default for runs
through the inventory wrapper in this project. A command line option
can override it ([inventory.md](inventory.md), section 5.6). It has no
effect on a program that takes the inventory as a parameter.

---

# 3. package.yaml

```yaml
package: acme/login
version: 1.2.0
language: 1
description: What a machine shows at a login.
license: Apache-2.0

operations:
  motd:
    module: ./motd.rcl
```

| Key | Required | Meaning |
|---|---|---|
| `package` | Yes | The name of the package (section 2.1) |
| `version` | No | The version, by semantic versioning. A change of a parameter or of an output that breaks a caller is a new major version. A standard package has none: its version is that of the tool |
| `language` | Yes | The language version of the modules: `1` |
| `description`, `license` | No | Text for a person |
| `constants` | No | Named string constants available through the import alias ([language.md](language.md), section 13.2) |
| `operations` | Yes | The operations of the package by name. Each entry has the keys below |
| `types` | No | A module of the package. The types and templates that it exports ([language.md](language.md), section 13.13) stand behind the alias of the package |
| `packages` | No | The packages that the modules of the package import, by name, each with `git` and `version` as in section 2.1. A standard package needs no entry, and a manifest of [std/](../std/README.md) has no `packages` |
| `native` | No | The code of the package that is not Runcil (section 2.2). A later part defines its keys |

| Key of an operation | Required | Meaning |
|---|---|---|
| `module` | Yes | The module that is the operation: a path relative to the manifest that starts with `./` |
| `timeout` | No | The default deadline of an invocation, a duration such as `30m`, never `none`. Without it the default is 10 minutes ([execution.md](execution.md), section 3.5) |
| `manages` | No | The thing on a machine that the operation manages, with the keys of [contracts/README.md](contracts/README.md), section "The thing that an operation manages". `key` names parameters of the module, and a file with another name in it is not valid. A kind of the package stands behind the name of the package, as in `acme/login/motd` |
| `once` | No | `session`: the engine performs the operation once for each session, and every later invocation on that session gets its result. Only for a module without parameters ([language.md](language.md), section 13.16) |

Each key of `constants` is a single name starting with a lowercase ASCII letter and continuing with ASCII letters or digits. An operation cannot have that name as its first component. The value is a YAML string. There is no interpolation or evaluation of the text. Quote text that YAML would read as a number, a Boolean or null. A package that supplies constants alone writes `operations: {}`. A malformed manifest gives `RCL2102` at the import path.

A scenario writes `import "acme/login"` and invokes `login.motd "Authorized use only."`. Without `as`, the alias is the last part of the name ([language.md](language.md), section 39.7).

The modules of a package are files of the project. Their names are their paths from the root, such as `.runcil/packages/acme/login/motd.rcl`, and a diagnostic in one has that file. A path of a module of a package, of a resource or of a template file that leaves the directory of the package is the error `RCL2106`, at the path: a package cannot reach a file of the project or of another package except through an `import` of that package.

### The package boundary

A project registers a package directory with `path` in `runcil.yaml`, or with the storage path of a package from a git repository (section 6). The latter includes packages in `runcil.lock`. Registration sets the boundary even when no file has imported the package yet. It does not require reading an unused manifest or module. A directory with only a `package.yaml` and no registration remains an ordinary project directory.

The innermost registered directory containing a file determines its package. Compare whole path components. For example, `lib` does not contain `library`. Apply this rule both to normalized project paths and to physical paths after following symbolic links.

A local import, an `@embed` or a template source can name a file in the same package as the referring file. A file outside all packages can name another file outside all packages. Any other local reference is `RCL2106` at the path. This holds even when the file is the implementation of an exported operation, or an earlier import has already loaded it.

From outside, import the package by its registered name. Its manifest determines which operations, constants, types and templates are visible. Within the package, a module can import a helper by relative path without listing it in the manifest.

---

# 4. runcil.lock

```yaml
packages:
  acme/login:
    version: 1.2.0
    git: https://git.example.com/acme/runcil-login
    commit: 3f1c0a7d5e3b4c2a8f6e1d0b7a9c5e3f1b2d4a6c
    sha256: 378b29dcfb4a9fd7b42d9602e1700bb3cbb5cadead62e6e5c9281afc98b012d0
```

The lock file stands next to `runcil.yaml`. It has one entry for every package from a git repository that the project reaches: the packages of `runcil.yaml`, and the packages that their manifests name, at any depth. A package is fetched once, with one version, for all who name it.

| Key | Meaning |
|---|---|
| `version` | The version that was fetched. Every range that names the package accepts it |
| `git` | The repository, as every entry that names the package gives it |
| `commit` | The commit of the version, in lower-case hexadecimal |
| `sha256` | The digest of the files of the package (section 5), in lower-case hexadecimal |

In a project with `runcil.yaml`, an entry that no package or project manifest names still marks the boundary of its storage directory (section 3). Removing a dependency from a manifest therefore cannot expose its stored files through a local path. The unused entry authorizes no import and requires no check of the stored files. Without `runcil.yaml` the lock file has no effect (section 1).

---

# 5. The digest of a package

The digest of a package is a SHA-256 over a list of its files. It depends only on the paths and the bytes of the files, never on how they were fetched.

1. Take every regular file below the directory of the package, at any depth, `package.yaml` included. A directory adds nothing by itself, so an empty directory does not count. The mode, the owner and the time of a file do not count.
2. The path of a file is relative to the directory of the package, with `/` between its parts and without `./` at the start: `motd/banner.rclt`.
3. Sort the paths by the bytes of their UTF-8 form. The whole path is compared, so `motd.rcl` comes before `motd/banner.rclt`, because `.` is below `/`.
4. For each path, in that order, write a line: the SHA-256 of the bytes of the file in 64 lower-case hexadecimal digits, two spaces, the path, and a line feed.
5. The digest is the SHA-256 of the bytes of all lines.

A package that holds a symbolic link or another file that is neither a regular file nor a directory has no digest. So has a package with a path that is not valid UTF-8 or that holds a character below U+0020.

The example package of this specification is in [project/example/.runcil/packages/acme/login/](project/example/.runcil/packages/acme/login/package.yaml). Its lines are:

```text
a5fc06b7013d91bd6ac1257792ca89b217d163c9ad06b30187b43876e64e5f71  README.md
fbf39c52b17fa1a4daa292eac0a07cc2527674f1d41232a7b04b365f6881072b  motd.rcl
7babf6efec59ac1db840d805eae4a35f47dd14d9cb8afc8416d4b40ae34a3ae3  motd/banner.rclt
8610a0ee2bddca68200e86ea1f45dcfccdd2ba3f336c7d521ec1bd33f0e9e170  package.yaml
```

and its digest is `378b29dcfb4a9fd7b42d9602e1700bb3cbb5cadead62e6e5c9281afc98b012d0`. [project/example/](project/example/runcil.yaml) is the whole project, with its `runcil.yaml`, `runcil.lock` and `main.rcl`.

---

# 6. The directory .runcil/packages/

A package from a git repository is stored in `.runcil/packages/` at the root of the project, in a directory with the path of its name: `acme/login` is `.runcil/packages/acme/login/`. The directory holds exactly the files of the package, the files whose digest the lock file gives.

A project can commit `.runcil/packages/` with its sources. Then it needs no network to check, run or build.

A directory that a command of [tool.md](tool.md) selects files from never selects a file below a directory named `.runcil`. The modules of a package are checked through the `import` that reaches them, and `fmt` leaves them as they were fetched.

This document defines only `.runcil/packages/` below `.runcil/`.

---

# 7. What a check, a run and a build read

A check, a run and a build never fetch a package. They read `runcil.yaml`, `runcil.lock`, `.runcil/packages/` and the directories that entries with `path` name, and no other place: no network, no repository, and no directory outside the project. A tool fills `.runcil/packages/` and `runcil.lock` with commands of its own, which this document does not define.

The rule is about packages. Whether a tool fetches a part of its own toolchain for a build is a matter of the tool and not of this document. No module of a scenario comes from such a fetch.

An `import` whose path does not start with `./` or `../` names a package. The package is available if all of these hold:

1. A name that starts with `std/` names a standard package of [std.md](std.md), or the prelude, `std/prelude` ([language.md](language.md), section 28.8). There is nothing else to check.
2. Otherwise the name is a key of `packages`: of `runcil.yaml` for an import in a file of the project, of the `package.yaml` of the package for an import in a module of a package.
3. For an entry with `path`, the directory exists inside the root and holds `package.yaml`.
4. For an entry with `git`, `runcil.lock` has an entry for the name, with the same `git` and a version that every range that names the package accepts, and `.runcil/packages/` has the directory of the package, whose files have the digest of that entry.
5. Its `package.yaml` is valid by section 3, and its key `package` is the name.

A package that is not available is the error `RCL2102`, at the path of the import. Its files are not read further. The message says which of the rules failed: the project does not name the package, it was not fetched, or its files do not have the digest of the lock file.

A package that is available and has the key `native` needs a name in `allow.native` of `runcil.yaml` (section 2.2). Otherwise the import is the error `RCL2109`, at the path.

A built program holds the modules of its packages as compiled code. It reads none of the files of this document, and it has no project: it skips the source of secrets of `runcil.yaml` ([secrets.md](secrets.md), section 8). `run` can start a built program and obtain its secrets from a manifest ([tool.md](tool.md), section "A program that was built before").

---

# 8. Diagnostics

| Situation | Code | Position |
|---|---|---|
| A package that the project or the package that imports it does not name, that was not fetched, whose files do not have the digest of the lock file, or whose `package.yaml` is not valid; a name of `std/` that is neither a standard package nor `std/prelude` | `RCL2102` | The path of the import |
| A package with code that is not Runcil that `allow.native` does not name | `RCL2109` | The path of the import |
| A local reference that crosses a package boundary | `RCL2106` | The path |
| An error in `runcil.yaml` or `runcil.lock` | Section 1 | The place in the file; the status is 2 |

[conformance/check/packages.yaml](../conformance/check/packages.yaml) has the cases.
