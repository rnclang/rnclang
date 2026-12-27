# Handlers of a module that run in its caller

This document answers [#518](https://github.com/rnclang/rnclang/issues/518). The owner decided on 2026-12-27 that the language gets a way for a module to give its handlers to its caller. This is the form, the rules and the reasons. The text of `spec/` follows it.

## 1. The problem

```rcl
import "./nginx.rcl" as nginx
import "./certs.rcl" as certs

nginx

certs
```

`nginx` writes its configuration and notifies a restart. The restart runs at the end of the module, before `certs` has written the certificate that the configuration names. A caller cannot move it: a module does not see the handlers of its caller, and the caller does not see those of the module ([language.md](../spec/language.md), section 27.1). Ansible runs the handlers of all roles after the tasks of the play.

## 2. The form

`deferHandlers: true` is a structural property of the invocation of a module and of a group:

```rcl
nginx:
    port: 443
    deferHandlers: true

certs:
    deferHandlers: true
```

The value is the word `true` or `false`. Which scope runs a handler has to be known without a run, as the handler of a `notify` is.

Other forms that were looked at:

| Form | Why not |
|---|---|
| `forward handlers` | An invocation takes one `forward`, and `forward params` often needs it. The word behind `forward` is the name of a record, so a parameter `handlers` would have two readings |
| An annotation `@deferHandlers` | Annotations select steps and mark them for tools. None of them changes what a run does in which order |
| A mark at the handler, in the module | The author of the module decides, and the caller does not see that a service is not restarted yet. The same module could not run both ways |

The property is reversible: another word changes no rule below.

## 3. The rules

**Who runs them.** The handlers of a scope with `deferHandlers: true` that were notified do not run at its end. The scope around it runs them. The scope around an invocation or a group is the group, the file, the hook or the handler whose steps hold it. A case of a `match` step is no such scope: the scope around the `match` step counts.

**Groups pass them on.** A group with the property gives its own handlers and those that it got to the scope around it. A group without it runs both. So a group can hold the restarts of two modules together, and a chain of modules can pass them to the entry scenario.

**When they are given.** At the moment when the scope ends. If it fails, the handlers that it declares are pending, as today, also when the failure is tolerated: a handler can read the results of the steps of its scope, and after a failure some of them are missing. Those that it got from a scope that succeeded have all that they read, so it gives them on. If nothing tolerates the failure, the scope around it fails too, and they are pending there. If something does, they run. Ansible does the same: a role in a block with `rescue` notifies a handler, a later task of the block fails, and the handler runs at the end of the play.

**Order.** The scope that runs them has one list in the order of the text: first the handlers that it got, in the order of the steps that gave them, and then its own, in the order of their declarations ([handler-order.md](handler-order.md)). The first version of this design had the order of the first notification.

**How often.** A handler runs once for each execution of the scope that declares it. An invocation with `each` gives the handlers of every iteration, each with its own values, in the order of the collection, so that the order does not depend on how fast an iteration was. Two invocations of one module are two scopes.

**What a handler sees.** What it sees today: the names and results of its scope after its last step, its parameters, its target and its sessions. A session that a scope declares or opens stays open until the handlers of the scope have run, or until they are pending.

**The result of the module.** It is published when its steps have ended. Its output is evaluated then. It could not read a handler before either. `changed` counts the steps. The changes of the handler count for the scope that runs it. So `notify` on the invocation, and a step that reads the result, do not wait for the handler.

**Hooks, policies and deadlines.** `on failure` and `always` of the invocation run when its steps have ended. A deadline of the invocation ends with them. The handler runs under the deadlines of the scope that runs it, and its failure is a failure of that scope, with the hooks of that scope. The error names the handler and the invocation that gave it.

**Pending handlers.** If the scope that has to run them fails, or the run is canceled, every handler in its list is pending. The event has the position and the name of the handler in its module and the machine of the target of its own scope. `--run-handlers` names it as today: it counts as notified when its own scope starts, and runs where it would have run.

**A dry run** goes through the handlers where a run would run them.

**Operations.** An operation of the library does not take the property, also one that is a module (section 13.16). It is one step of the run, and the steps inside it have no events. A handler of it that runs later would do its work without a trace.

**Tags** change nothing. A module that the run does not enter gives no handler.

**Secrets.** `sensitive` and the levels of the arguments hold for the handler as for the steps of its module.

## 4. Without the property

Nothing changes. A module runs its handlers at its end. This stays the default, because a caller can rely on a service that a module has restarted, and a step after the module can ask it something.

## 5. What it needs

- **Specification:** the property in `language.md` (sections 12.5, 13.15, 15.1, 27.1, 27.2, 27.7 and 33.15), the groups and the result in `execution.md`, the target and the end of a session in `sessions.md`, `events.md`, `dry-run.md` and `tool.md`. The grammar gets the word in its list of properties, and the forms in a block, on a line and before the owner. Cases in `check/`, `run/` and `lint/`.
- **Runtime:** the frame of a module and its sessions live until the scope that got its handlers ends. The list of a scope holds a handler with the frame that it reads. The table of an invocation and of a group gets a field, so the version of the interface changes.
- **Compiler:** the property in the checker and in the plan, and the field in the tables.
- **`convert`:** every role of a play and every file of tasks gets the property, and a group that `flush_handlers` makes does not. The order and the known difference in "Order" of its documentation go away. Two differences stay: Ansible runs a handler once if two entries run the same role, and it orders handlers by their definition.

## 6. How the runtime does it

A frame lives on the stack of the call that runs its sequence, and a frame of a group points to the one around it. So the frame of an ended module cannot stay as it is.

- When a sequence with the property ends, the engine keeps what its handlers need: a copy of the values of its frame, its sessions, its target and its path. Values are counted references, so the copy is cheap. The frame of a module has no frame around it. The kept values of a group are placed on the frame of the scope that runs the handler, which is still there.
- The list of a scope has two kinds of entries: a handler of its own, and a handler of a kept scope. The entries of a step are added when the step ends, together with its changes, before the handlers of the scope itself.
- To run an entry of a kept scope, the engine makes the frame and the scope again from what it kept. A handler can notify another one of its scope. That one goes to the list of the running scope, next to the others of its own scope and in their order, unless it waits there.
- The sessions of a kept scope are closed at the end of the scope that runs its entries. That holds for every scope that an entry passed: a group can lend its session to a module as the target.
- The table of a step gets a property, `deferHandlers`.
