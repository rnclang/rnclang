<p align="center">
  <a name="runcil"></a>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/runcil-reverse.png">
    <img alt="Runcil" width="216" src=".github/assets/runcil.png">
  </picture>
</p>

<h1 align="center">The Runcil language</h1>
<p align="center">A statically typed language for infrastructure automation.</p>

<p align="center">
  <img alt="Runi rests a paw beside three glowing lights on a server." width="320" src=".github/assets/runi-illustration-enamel.png">
</p>

<p align="center">
  <a href="#try-it"><strong>Try&nbsp;it</strong></a>&nbsp;·
  <a href="#the-language-in-short"><strong>Tour</strong></a>&nbsp;·
  <a href="#where-to-read-on"><strong>Spec</strong></a>&nbsp;·
  <a href="conformance/README.md"><strong>Conformance</strong></a>
</p>

<p align="center">
  <a href="tools/demo/README.md"><img alt="Runcil previews two pages, writes them once, and builds a standalone program that repairs just the edited page." width="896" src=".github/assets/site.gif"></a>
</p>

<p align="center">
  <a href="tools/demo/README.md">Run the two-page example or read the transcript</a>
</p>

The Linux server under Runi’s paw hosts a website. Change the site’s
configuration and nginx reloads. Run the same scenario a second time and
nothing changes.

In Runcil, you describe the state you want and the steps to get there.
Here, `notify: reload` calls the handler only when the file changes.

```rcl
## Serves a site with nginx.

## The name of the site.
param domain: string

## The directory that holds its files.
param root: string = "/var/www/site"

handler reload:
    service.reload "nginx"

package "nginx"

directory root

file "/etc/nginx/conf.d/$domain.conf":
    title: "Configure $domain"
    content: f|
        server {
            listen 80;
            server_name $domain;
            root $root;
        }
    notify: reload

service "nginx", state: "running", enabled: true
```

To check this example on macOS, save it as `nginx.rcl` and run
`runcil check --os linux nginx.rcl`. This checks the Linux operations
without installing anything.

- **Repeatable.** An operation changes only what differs. A second run finds
  nothing to do, and nginx reloads only when its configuration has changed.
- **Checked first.** Types, names, missing arguments and leaking secrets are
  errors of the check, not surprises in the middle of a run.
- **Nothing to install on the server.** A remote run needs SSH and a POSIX
  shell with the usual tools there, no agent and no Python.
- **One file to ship.** A built scenario is a native program for Linux or
  macOS. Its parameters are its command line.

## What a run looks like

[The `runcil` command](https://github.com/rnclang/runcil) checks a scenario,
shows what would change, and runs it locally or over SSH. It can also build a
standalone program.

Try it with `pages.rcl`, a scenario that keeps two pages in a directory.

```rcl
## Keeps a small site in a directory.

param root: string = "site"
param pages: list[string] = ["home", "about"]

handler announce:
    message "The site has changed"

directory root

group "Pages":
    each: page in pages

    steps:
        file "$root/$page.html":
            content: "<h1>$page</h1>\n"
            notify: announce
```

A dry run shows the work without doing it:

```console
$ runcil run --dry-run pages.rcl
...
planned pages.rcl:15:9 file on local (changed: true)
  --- /dev/null
  +++ site/home.html
  @@ -0,0 +1 @@
  +<h1>home</h1>
...
Dry run: 3 operations planned, 0 steps unknown
```

The first run makes the changes, the second one has none to make:

```console
$ runcil run pages.rcl
changed Pages
changed Pages
The site has changed
Success: 1 ok, 5 changed, 0 skipped, 0 failed in 0.0s

$ runcil run pages.rcl
ok      Pages
ok      Pages
Success: 5 ok, 0 changed, 0 skipped, 0 failed in 0.0s
```

The same scenario as a program of its own:

```console
$ runcil build -o site-setup pages.rcl
$ ./site-setup --root public --pages home --pages contact
```

## The language in short

### Steps and their results

A step names an operation and gives it arguments, on one line or in a block.
The first argument often needs no name. `as` keeps the result.

```rcl
package ["git", "curl"]

exec "make install":
    workdir: "/srv/app"
    creates: "/usr/local/bin/app"

probe "app --version" as current

message "The version is $(current.text)", when: current.ok
```

`probe` accepts every exit code, and `creates` leaves a command out when its
result already exists.

### Parameters and values

Parameters are the inputs of a scenario and the options of its command line:
`--release 2.4.1`. A comment with `##` is their help text.

```rcl
## The version to install.
param release: string

param workers: int = 4

values:
    folder: "/opt/app/$release"
    limits: {files: 1024 * workers, processes: 64}

message "$folder with $(limits.files) files"
```

### Conditions, groups and failures

`when` is a guard. A group holds steps that belong together, and its hooks run
after a failure (`on failure`) or in every case (`always`).

```rcl
param release: string = "2.4.1"

probe "app --version" as current

group "Install $release":
    when: not current.ok or current.text != release

    steps:
        service "app", state: "stopped"

        net.download "https://example.com/app-$release":
            to: "/usr/local/bin/app"
            mode: 0o755

        service "app", state: "running"

    on failure:
        service "app", state: "running"

    always:
        message "Finished $release"
```

### Types and loops

A type names the fields of a record. The checker follows it through the whole
scenario, and an argument file can give the values.

```rcl
type Account:
    name: string
    shell: string = "/bin/bash"
    admin: bool = false

param accounts: list[Account] = []

group "Accounts":
    each: account in accounts
    concurrency: 4

    steps:
        user account.name, shell: account.shell

        file "/etc/sudoers.d/$(account.name)":
            when: account.admin
            content: "$(account.name) ALL=(ALL) NOPASSWD:ALL\n"
            mode: 0o440
```

### Modules

Every scenario can be a step of another one. Its parameters are the arguments,
and `output` is what it gives back.

```rcl
## Unpacks a release and makes it the current one.
primary param release: string
param root: string = "/opt/app"

values:
    folder: "$root/releases/$release"

directory folder

exec ["tar", "-xzf", "$release.tar.gz", "-C", folder]:
    creates: "$folder/bin"

link "$root/current", to: folder

output: folder
```

```rcl
import "./deploy.rcl" as deploy

deploy "2.4.1" as deployed:
    root: "/srv/shop"

message "Now at $(deployed.output)"
```

A step that only one file repeats needs no file of its own. `operation`
declares it where it is used. It sees its own parameters, not those of the file.

```rcl
param release: string

operation unpack:
    primary param archive: string
    param folder: string

    directory folder

    exec ["tar", "-xzf", archive, "-C", folder]:
        creates: "$folder/bin"

unpack "app-$release.tar.gz", folder: "/opt/app"
unpack "tools-$release.tar.gz", folder: "/opt/tools"
```

### Secrets

A secret comes from the environment, a file or a question on the terminal. It
has no default and is no option of the command line, where every user of the
machine could read it. The check refuses a scenario that would print it or pass
it as an argument of a process.

```rcl
secret token: string

http.post "https://api.example.com/deploys":
    headers:
        Authorization: "Bearer $token"
    body: json({app: "shop", release: "2.4.1"})
    expect: 201
```

### Other machines

A session is a connection. A step names the session that it runs on, and
`sudo` works through another session.

```rcl
param host: string

sessions:
    web: ssh:
        host: host
        user: "deploy"
        agent: true
    root: sudo via: web

web.exec.read "uname -r" as kernel

root.package "nginx"
root.service "nginx", state: "running"

message "$host runs $(kernel.text)"
```

[inventory.md](spec/inventory.md) describes a run over many hosts: it reaches
every one of them before it changes the first.

## Try it

There is no release yet. [rnclang/runcil](https://github.com/rnclang/runcil)
explains how to build the `runcil` command from source on macOS or Linux.

For a first run on either system, save the
[two-page scenario](#what-a-run-looks-like) as `site.rcl` in an empty
directory. It manages two HTML files under `site/`.

```sh
runcil check site.rcl            # find errors, run nothing
runcil fmt site.rcl              # write the canonical layout
runcil run --dry-run site.rcl    # show what would change
runcil run site.rcl              # do it
runcil build -o setup site.rcl   # one program for this system
```

**Status:** on the way to release 0.1. The language described here works in
`runcil`, and its conformance cases run there on every change. Details can
still change before the release.

## Where to read on

| Reference | What it covers |
|---|---|
| [spec/language.md](spec/language.md) | The language |
| [spec/operations.md](spec/operations.md) | The operations: files, packages, services, processes, users |
| [spec/std.md](spec/std.md) | The standard packages: APT and YUM repositories, systemd units, SSH keys |
| [spec/secrets.md](spec/secrets.md) | Secrets |
| [spec/sessions.md](spec/sessions.md), [spec/inventory.md](spec/inventory.md) | Remote machines and inventories |
| [spec/events.md](spec/events.md), [spec/otlp.md](spec/otlp.md) | The events of a run, as JSON and for OpenTelemetry |
| [spec/tool.md](spec/tool.md) | The `runcil` command |
| [spec/library.md](spec/library.md) | A scenario as a library for C |

## About this repository

This repository holds the specification. It is the reference for every
implementation and does not depend on one: the rules, the grammar, the
diagnostic codes, the contracts of the operations, and the conformance cases
are text and data. The design decisions and the plan of work are in
[design/](design/README.md).

Three repositories make up the core of Runcil.

- [rnclang/rnclang](https://github.com/rnclang/rnclang): the specification of the language.
- [rnclang/runcil](https://github.com/rnclang/runcil): the `runcil` command, which checks, formats,
  lints, runs and builds scenarios.
- [rnclang/runtime](https://github.com/rnclang/runtime): the runtime that every built program
  contains.

### Layout

| Directory | Content | Status |
|---|---|---|
| [spec/](spec/) | The language, its canonical text, the values, the operations, the standard packages, sensitive values, sessions, inventories, network operations and streams, the project and its packages, dry runs, the command line of a scenario, the record of a run, the events of a run, the plan, the diagnostic codes, the contracts and the profiles | Normative |
| [std/](std/README.md) | The composed operations and the standard packages, written in Runcil | Normative for what they do; how they do it is one way to meet their contracts |
| [conformance/](conformance/) | Test cases as data | Tests, not law |
| [examples/](examples/README.md) | Scenarios that show the language | Not normative |
| [design/](design/README.md) | Design decisions and the plan of work | Not normative |
| [tools/](tools/) | Scripts that check this repository | Not normative |

### What is normative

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

Runcil takes ideas and experience from GDX, the language of
[godexer](https://github.com/go-extras/godexer), and is not compatible with it.
