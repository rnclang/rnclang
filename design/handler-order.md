# When handlers run, and in which order

This document answers [#525](https://github.com/rnclang/rnclang/issues/525). It looks at handlers over nested groups and modules: which scope runs them, when, and which order a reader can rely on. It builds on [handlers-of-a-module.md](handlers-of-a-module.md) (#518). Every trace in it comes from a program that ran, unless it says otherwise.

**The decision of the owner (2026-12-27).** Three things decide about a handler, and each decides one question:

- `notify` decides what runs.
- The order of the declarations decides in which order.
- The scope decides when.

There is no new syntax. `deferHandlers` stays. A handler never runs twice for one execution of its scope. The timing words `self.end`, `parent.end` and `root.end` are not added now. They can come back if scenarios appear that are hard to write with groups. Section 6.3 has a candidate.

The owner asked to look at four more things: a topological order in place of the ban on notifying backward, whether the ban holds through nested groups and hooks, a warning for a misleading list after `notify`, and one `daemon-reload` for several services. Section 6 has the results.

## 1. What happens today

"Today" in this document is the time before the rule of section 2.

A handler runs in the order of its first notification ([language.md](../spec/language.md), section 27.2). Handlers that a scope got from a module or a group stand where that step gave them.

| Example | Today |
|---|---|
| `Deploy` of #525, without the property on the outer group | `reload backend`, `reload nginx`, `after deploy`, `verify` |
| The same with `deferHandlers: true` on `Deploy` | `after deploy`, `verify`, `reload backend`, `reload nginx` |
| One scope: `notify: [reloadBackend, verify]`, then `notify: [reloadNginx, verify]` | `reload backend`, `verify`, `reload nginx` |

Both cases of the issue are real. The most natural way to write a deployment has the same fault:

```rcl
import "./service.rcl" as service

group "Deploy":
    handler verify:
        message "verify the site"

    steps:
        service "backend":
            deferHandlers: true
            notify: verify

        service "nginx":
            deferHandlers: true
            notify: verify
```

| Services that changed | Today |
|---|---|
| Both | `verify the site`, `reload backend`, `reload nginx` |
| One | `verify the site`, `reload backend` |

The site is checked before a service is reloaded. A step notifies first and gives the handlers of its module after that, so the check is always first. Ansible runs both reloads and then the check.

Three more things speak against the order of notification:

- **It depends on the machine.** Which step changes something differs from run to run, and so does the order. A person who reads the scenario cannot tell it.
- **It depends on speed.** For steps at the same time it is the order in which they end.
- **It loses a restart.** A step notifies `[restart, rebuild]`, and the handler `rebuild` notifies `restart` again. `restart` has run by then, and a handler runs once. So the service keeps what was there before `rebuild`, and nothing says so. Ansible runs `restart` twice.
- **A repair has another order.** `--run-handlers` runs the handlers that a failed run left in the order of their declarations (section 27.7), so not in the order in which they would have run.

## 2. The rule

> The handlers of a scope run in the order of the text. First come those that the scope got from its steps, in the order of these steps. Then come its own, in the order of their declarations.

A handler notifies only handlers that are declared after it, or handlers of a scope around it.

- **The order is fixed before the run.** The run decides only which of the handlers run. Steps at the same time change nothing.
- **What is inside comes first.** A scope that got handlers from its modules runs them before its own. So a check that stands on the outer scope sees the work of the inner ones done.
- **Inside a scope that gave its handlers away** the same order holds, so the handlers of one module stay together.
- **A handler never comes too late.** Without the second sentence, `rebuild` could notify a `restart` that is declared above it and has already run, and the restart would be lost. With it, every handler that can notify another one stands before it. The rule also replaces the check for a cycle of handlers: a cycle needs a step back in the text.
- **`--run-handlers`** gets the same order as the run that failed.

The list after `notify` says which handlers run and no longer in which order.

With this rule the programs give these traces, from a prototype of the runtime:

| Example | Trace |
|---|---|
| `Deploy` of #525, without the property on the outer group | `reload backend`, `reload nginx`, `after deploy`, `verify` |
| The same with `deferHandlers: true` on `Deploy` | `after deploy`, `reload backend`, `reload nginx`, `verify` |
| One scope with two lists | `reload backend`, `reload nginx`, `verify` |
| The deployment of section 1, both services changed | `reload backend`, `reload nginx`, `verify the site` |
| The same, one changed | `reload backend`, `verify the site` |
| The same, nothing changed | No handler |
| The same, the configuration of `nginx` is wrong | Both reloads and the check are pending. The run fails |

## 3. The use cases of the issue

**Validate at once, reload later.** The issue asks for a timing at each handler, so that a module can check its configuration at its own end while the caller postpones the reload. A group in the module does that today, because a scope is a timing:

```rcl
primary param name: string
param valid: bool = true

handler reload:
    message "reload $name"

group "Configuration of $name":
    handler validate:
        message "validate $name"
        fail "$name: the configuration is wrong":
            when: not valid

    steps:
        file "$name.conf":
            content: "v1"
            notify: [validate, reload]
```

`validate` belongs to the group and runs at its end, whatever the caller says. `reload` belongs to the module, so the caller can postpone it with `deferHandlers: true`. Two callers can choose differently.

| Run | Trace, with two deferred services and a step after them |
|---|---|
| Nothing changed | `both services are configured` |
| One changed | `validate nginx`, `both services are configured`, `reload nginx` |
| Both changed | `validate backend`, `validate nginx`, `both services are configured`, `reload backend`, `reload nginx` |
| The configuration of `nginx` is wrong | `validate backend`, `validate nginx`, and both reloads are pending. The run fails |
| The same, with `allowFail` on `nginx` | `validate backend`, `validate nginx`, `both services are configured`, `reload backend`. The reload of `nginx` is pending |

**A reload never runs against a rejected configuration.** The failure of `validate` is one of the module, and a scope that fails keeps its own handlers pending. That holds with `allowFail` too. If a module declares both handlers side by side, without a group, the caller postpones both. `validate` stands first in the text, so it still runs before `reload`.

**Check the site after the reloads.** With the new rule, the example of section 1 does it as written.

**Report at the end of the run.** A handler of the entry scenario that the calls notify is the last one. A module cannot do this itself, and should not: see section 4.

## 4. The alternatives on the same examples

| | Both cases of #525 | The check after two deferred services | Validate at once | New syntax |
|---|---|---|---|---|
| Today | Wrong | Wrong | Yes, with a group | None |
| `at self.end`, `at parent.end`, `at root.end` and `runHandlers` | Still wrong: two handlers with one destination need an order | Still wrong | Yes | A clause, a property and three words |
| The order of the last notification | Still wrong with `deferHandlers` on `Deploy`. Right in one scope | Wrong | Yes, with a group | None |
| `after: [reloadBackend, reloadNginx]` | Right, where the names can be seen. Two private `reload` of two modules cannot be named | Not possible | Yes, with a group | A list, and a check for cycles |
| A plain step after the group, `when: deployment.changed == true` | Right | Right | Yes, with a group | None. If the run fails before the step, nothing says that the check is still to do |
| **The order of the text** | Right | Right | Yes, with a group | None |

**Timing words do not solve the order.** That is the main point. They say where a handler goes, and the wrong orders above are between handlers that go to the same place. So they need the rule of section 2 as well, and with it little is left for them to do.

**`self.end` and `parent.end` say again what a scope says.** A handler in a group runs at the end of the group. One in the module runs at the end of the module, or later if the caller asks for it. A second way to say it raises the question which one wins. In the sketch of the issue an explicit `at parent.end` wins over the caller, so a caller that needs the service restarted at once cannot get that any more. This is a promise that a module makes today ([handlers-of-a-module.md](handlers-of-a-module.md), section 4).

**`root.end` reaches past the caller.** A module could leave work for the end of a run that it knows nothing about:

- A caller could not finish the module inside a group. A failure of the handler would fail the entry scenario, long after the group reported success.
- Its values, results and sessions would have to live until the end of the run. A connection to each machine would stay open for that.
- The same file would behave differently as an entry scenario, as a module, and as a module of a module.

**A destination that is chosen once** is weaker than the property. If a role depends on another one, the handlers of both have to reach the play. With `deferHandlers` on both calls they do. With `parent.end` those of the inner role would stop at the outer one.

## 5. The questions of the issue

**Scope and visibility.** A handler runs at the end of the nearest scope around it that does not have `deferHandlers: true`. The scope around a step is the group, the file, the hook or the handler that holds it, and a case of a `match` counts as part of the scope around the `match`. A file behaves the same as an entry scenario and as a module: it is a scope. Names stay as they are, and two groups can both declare `reload`. A caller cannot see the handlers of a module today, not even in `runcil doc`. That should change, as work of its own: the reference of a module lists its handlers.

**Failure and lifetime.** Nothing changes against section 27.8: the scope that runs a handler owns its failure, its changes, its deadline and its hooks. The values, the target and the sessions of a scope live until the scope that runs its handlers ends. Handlers of iterations stand in the order of the collection.

**Grammar and tooling.** No change of the grammar. A new error, at the name in `notify`: a handler notifies one that stands before it, or itself. It is `RCL2013`. It takes the place of the cycle of handlers, which was `RCL2008`.

**Ansible.** It runs handlers in the order of their definition, those of the roles first. So the new rule brings both closer. `convert` can drop the report "Ansible runs the handler X before Y", which 20 public roles of 8 projects have. In the files of handlers of 20 public projects, 56 of 57 notifications between handlers go forward. For one that goes back, `convert` writes the handlers in another order. One difference stays: the handlers of a role that a task includes run after those of the play in Ansible, and before them here.

## 6. Four more questions

### 6.1. A topological order in place of the ban

A handler that another one notifies has to run after it. The ban makes the author write them in this order. The other way is that the compiler sorts them. A cycle is an error already, so an order always exists.

**Both are correct.** A model of nested scopes ([model.py](handler-order/model.py)) ran random programs with groups, hooks and handlers inside handlers. It counts the programs in which a notification comes after the handler has run, so that work is lost:

| Rule | Programs with a lost notification |
|---|---|
| Today | 885 of 8423 |
| The order of the text without the ban | 725 of 8423 |
| The order of the text with the ban | 0 of 20,000 |
| A topological order | 0 of 8423 |

**The sorted order cannot be read from the text.** Take these handlers in this order: `restart`, `verify`, `rebuild`, where `rebuild` notifies `restart`. There are two natural ways to sort them:

- The first handler that nothing holds back comes next: `verify`, `rebuild`, `restart`. The check runs before the restart, although it stands behind it.
- Each handler pulls up the ones that notify it: `rebuild`, `restart`, `verify`.

The specification would have to choose one and explain it. Every reader would have to do the sorting in their head, and one more `notify` in a handler could move others that have nothing to do with it. That breaks the second line of the decision: the order of the declarations would no longer decide.

**The ban takes nothing away.** Handlers read nothing from one another, so their declarations can stand in any order, and every set without a cycle can be written forward. The error names the handler to move. It is rare too: in 266 files of handlers of public projects, 1 of 57 notifications goes backward.

**Recommendation: the ban.** `convert` sorts the handlers of Ansible in the second way, because it writes the text that a person reads later.

### 6.2. The ban through groups, hooks and `match`

**The rule in full.** Let a `notify` stand anywhere in the body of a handler `X`: in a step, in a nested group, in a handler of such a group, in a hook, or in a case of a `match`. If it names a handler `Y` of the scope that declares `X`, then `Y` stands after `X`. If several handlers are around the `notify`, this holds for each of them that shares a scope with `Y`. A name of a scope further out needs no check for `X`.

**Why no notification comes too late.** `Y` runs in the phase in which its scope, or the scope that got its handlers, runs handlers. A `notify` that names `Y` stands in one of two places:

- *In the steps of the scope of `Y`.* These run before that phase. That includes nested groups, their hooks and the handlers that they run themselves. A nested group that gives its handlers away makes no exception: what a scope got runs before its own handlers.
- *In the body of a handler `X` of the same scope.* `X` runs before `Y`, because it stands before it. A handler is a scope itself, so everything inside has ended when it ends.

**Hooks need no rule of their own:**

| The hook | When it runs | What it can notify |
|---|---|---|
| Of a step | With the step, before any handler of the scope | The handlers of the scope and of those around it |
| Of a step in a handler `X` | Inside `X` | As `X` itself: those after it, and those of scopes around |
| Of a group | After the handlers of the group, if the group runs them | Not those of the group: the hook does not see them (`RCL2001`). Those around the group run later |

The compiler already follows notifications through all of these places to find a cycle: a step in a group, the handler of a group, a hook of a step, a hook of a group, and a case of a `match`. Each was tried and is found. So the ban needs the same walk and one comparison. The runtime can refuse a table that breaks the rule, as it does for the other rules of the tables.

### 6.3. One daemon-reload for several services

Independent modules each write a unit file and restart their service. `systemctl daemon-reload` has to run before the restarts. This is the case that the new rule makes harder, and it deserves care: a restart without it ends with the status 0 and starts the old unit.

The ways to write it, with the new rule, for two modules that give their restarts to the caller:

| | Both changed | A later step fails, then `--run-handlers all` | Reloads |
|---|---|---|---|
| A. A handler of the caller that both calls notify | **Wrong:** both restarts, then the reload | **Wrong** in the same way | 1 |
| B. A step of the caller behind the calls, `when: a.changed == true or b.changed == true` | Right | **Wrong:** the restarts run without the reload, because nothing changes in the second run | 1 |
| C. The same step without `when` | Right | Right | 1, in every run |
| D. The module reloads at once, as `systemd.unit` does | Right | Right, if the reload itself did not fail | One for each module that changed |
| E. The reload is the first step of the handler `restart` of each module | Right | Right | One for each module that changed |

**A works today by accident,** because the call notifies before it gives its handlers. That is the same accident that runs the check of section 1 too early. One rule cannot put one handler of the caller before those of the modules and another one behind them.

**Recommendation: E.** What a restart needs stands in the handler that restarts:

```rcl
import "std/systemd" as systemd

primary param name: string
param settings: string

handler restart:
    systemd.reload
    service.restart name

file "/etc/systemd/system/$name.service.d/settings.conf":
    content: settings
    notify: restart
```

The two cannot be separated by a failure, a repair or another caller, and no module has to know about the others. The price is a reload for each service that changed. It takes 0.13 to 0.2 s on machines with about 400 unit files. Where that is too much, C does it once.

**systemd cannot be asked.** An operation could reload only if `systemctl show --property=NeedDaemonReload` says so. That would be one reload for all, whatever the order. But systemd 249 and 255 answer `no` for the first drop-in of a unit, whose directory is new, and for a file with an older time than before. After the first one, a restart started the old unit, with the status 0.

**What stays open.** "Once, only if something changed, and also in a repair" cannot be written. It needs a handler of the caller that runs before those that it got. Two ways could give it one day: a timing word as in #525, or a handler that is declared behind the steps, so that those before the steps run first. Both are new rules for one scenario that C and E solve today. If more such scenarios appear, this is the first one to look at.

### 6.4. A warning for a misleading list

`notify: [verify, reload]` reads as if `verify` ran first. The compiler knows the real order without a run: handlers of an inner scope before those of an outer one, and in one scope the order of the declarations. So a rule of the linter can compare the two:

```text
app.rcl:12:22: advice RCL7023: reload runs before verify, whatever the list says: the order of the text decides, and an inner scope comes first
```

- **It is exact.** Both orders are static, also with `deferHandlers`: a scope runs what it got before its own.
- **It is quiet.** Of 30 lists in public roles whose handlers can be found, 29 stand in the order of the declarations.
- **It is advice and no error.** The list is valid, and a person can have a reason to group names. `@nolint(notify-order)[notify]` turns it off for a step.
- **It says nothing about scenarios of section 6.3.** A list with one name gives no order, and the case A has one.

**Recommendation:** a rule `notify-order`, on by default as the other advice is. The formatter does not sort the list: it changes no order of names anywhere else.

## 7. What it costs

- **A handler of the caller cannot run before those of its modules in the same scope.** Section 6.3 shows the ways around it.
- **The order in a list after `notify` means nothing.** The warning of section 6.4 helps a person who expects that it does.
- **Runs change their order** where the first notification and the text differ. Before release 0.1 no scenario depends on it.

## 8. The work

| Where | What |
|---|---|
| Specification | Sections 27.2, 27.7 and 27.8 of `language.md`, `dry-run.md`, section 7, and the codes `RCL2013` and `RCL7023` |
| Cases | The three examples of section 1, each with nothing, one and both changed. The module of section 3 with a configuration that is wrong, with and without `allowFail`. Handlers of iterations and of steps at the same time. A handler that notifies one of its scope, one of a scope around it, one above it (`RCL2013`) and itself. `--run-handlers` after a failure |
| Runtime | The list of a scope is ordered by the text, and a table that notifies backward is refused. A prototype exists |
| Compiler | The check of `notify` in a handler |
| Linter | The rule `notify-order` |
| `convert` | Handlers in an order in which each notifies only later ones. The report about the order goes away |
| Later | `runcil doc` lists the handlers of a module |
