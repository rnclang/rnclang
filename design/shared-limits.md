# One limit for a step of many iterations

This document answers [#633](https://github.com/rnclang/rnclang/issues/633): how a scenario can say that hosts work independently, but only a few of them do one certain step at a time. The owner approved the recommendation on December 31, 2026. The rules stand in [execution.md](../spec/execution.md), section 5.4, and they win over this text. The terms are those of [execution.md](../spec/execution.md), section 5.

## 1. Result

| Question | Recommendation |
|---|---|
| Is something missing? | Yes. No construct of today can express it (section 2) |
| Form | A property of a step, a group or a module invocation: at most `n` executions of it at the same time in the whole run (section 4) |
| Name | `sharedLimit`. Section 5 has two others |
| A declared limit that several steps name | Not now. A group with the property covers the cases that were found |

## 2. What the language can do today

Three hosts prepare an archive, send it to one receiver and verify it. The third host needs longer for the preparation. The traces come from programs that ran.

| Form | Transfers at the same time | A host verified before the slowest had prepared |
|---|---|---|
| A group with `each` and `concurrency: 3` | 2 | Yes |
| The same, and the transfer in an inner group with `concurrency: 1` | 2 | Yes |
| The same, and the transfer on a session `lane: local` that is declared outside of the group | 2 | Yes |
| Two groups, one after the other, the second with `concurrency: 1` | 1 | No |

- `concurrency` belongs to one repeated step. Each iteration of the outer group has an inner group of its own, so its limit counts alone.
- A session does not help. All session types have the capability `concurrentOperations`, so operations on one session do not wait for each other.
- Two groups keep the limit and lose the point: every host waits for the slowest one, and its service stays down for that time.

A program outside can hold a lock, such as `flock`. Then the rule is no longer in the scenario, a dry run cannot show it, and a canceled run can leave a process that waits.

## 3. Where people need it

The fixed sample of 80 public deployments ([runcil#846](https://github.com/rnclang/runcil/issues/846)) has 33 tasks with `throttle` in 8 projects.

| Reason | Tasks | Example |
|---|---|---|
| A directory on the controller that all hosts share | 20 | `p0257`: "avoid races between hosts" |
| One node of a cluster at a time | 9 | `p0302`: `kubeadm upgrade`, `p0517`: restart and wait for the port |
| Another scarce thing | 4 | `p0257`: one Kerberos ticket cache |

Two observations matter for the form.

- **The protected part is often longer than one step.** `p0257` clones a repository, removes it after a failure and clones it again. `p0517` puts `throttle: 1` on a block that restarts a service and waits for its port. Ansible gives the keyword to each task of the block, so a second node can restart while the first one still waits. The author wanted one limit around both.
- **Many of these tasks need no limit in Runcil.** A file that a program brings along needs no directory on the controller, and work that belongs to the controller stands before the group of the hosts and runs once. The nodes of a cluster remain, and so do scarce receivers.

## 4. The recommended form

```text
group "Collect from $(device.name)":
    each: device in devices.hosts
    concurrency: 20

    steps:
        exec ["archive", device.name]

        exec ["fetch", device.name]:
            sharedLimit: 1

        exec ["verify", device.name]
```

```text
group "Restart $(node.name)":
    sharedLimit: 1

    steps:
        node.service.restart "infinispan"
        node.net.check "localhost", port: 11222, policy: {attempts: 30, delay: 2s}
```

**Rule.** At most `sharedLimit` executions of this step run at the same time in the run of the program. The step is the one in the source. It does not matter which iteration, which host or which invocation of a module leads to it.

| Question | Rule | Reason |
|---|---|---|
| Who shares | All executions of the step in one run | A scenario over an inventory is a module that each host invokes. A limit for each invocation would do nothing there |
| Two runs at the same time | Do not know each other | A lock on a machine is another thing ([runtime#63](https://github.com/rnclang/runtime/issues/63)) |
| Value | An `int` of at least 1 (`RCL4005`). It is evaluated in the scope around the step, before the wait | As `concurrency` |
| Different values for one step | An execution starts when the number of running ones is below its own value and below the value of each of them | The limit of a running execution holds until it ends. The smallest value wins |
| When it waits | After the guard. A skipped execution takes no place | A skipped host must not block others |
| What it holds | Everything of the execution: tries, waits between them, and hooks | The same rule as for an iteration ([execution.md](../spec/execution.md), section 5.2). A cleanup belongs to the protected part |
| Order | The execution that waits longest starts first | No host can wait forever |
| Deadline | The timeout of the step starts with its place. The deadline of a group around it goes on | A step must not fail because others were slow. The author can still limit the whole |
| A failure | Frees the place. `maxFailures` works as before, and executions that wait go on, because their iteration runs already | No new rule |
| Cancellation | An execution that waits ends with `RCL5004`, `notStarted` | As a step that has not started |
| Own `each` | `concurrency` limits the iterations of this repetition, `sharedLimit` those of all | Both are allowed |
| Dry run | Holds as well | Reads are performed, and a receiver is scarce for them too |
| Events | `started` comes with the place, and `duration` does not count the wait. The progress shows that the step waits | A reader sees why nothing happens |
| Where | An operation, a module invocation or a group. `RCL2202` elsewhere | As the other limits |

**No deadlock.** A step can hold a place and wait for one inside it. The steps of a program contain each other without a cycle, because modules cannot be recursive. So the holder of an inner place never waits for an outer one, and some execution can always go on. `concurrency` around the step does not change that: a place of an iteration is always taken before the places inside it.

**The engine** needs a queue and the values of the running executions for each such step, beside the scheduler of the repeated steps. The plan gets one optional property. A program without the property does not change.

## 5. Other forms

**`concurrency` without `each`.** It needs no new word. But a group without `each` has a `concurrency` already, for its own steps, so a group could not have a shared limit. For an operation, the meaning would change when somebody adds `each`.

**A limit with a name.**

```text
limits:
    receiver: 1

...
        exec ["fetch", device.name], within: receiver
        exec ["report", device.name], within: receiver
```

It says who shares in the most direct way, and two steps far from each other can use one limit. It costs a declaration, a reference, a way to pass a limit into a module, and rules for the order of two limits, because a cycle is possible here. In the sample, every protected part is one step or a few steps in a row. A group with `sharedLimit` covers these. The form can come later, and `sharedLimit` would stay a short way to write it.

**Names for the property.**

| Name | For it | Against it |
|---|---|---|
| `sharedLimit` | Says what differs from `concurrency`: the iterations share it | A new pair of words |
| `throttle` | Known from Ansible | It suggests a rate, such as requests in a second. [API_DESIGN.md](../API_DESIGN.md) asks not to take over names of other tools |
| `maxParallel` | Known from CI systems | Close to `concurrency`. A reader has to look up which one is shared |

## 6. The six questions

1. Would we add it without Ansible? Yes. Every rollout over many machines has a scarce part.
2. Where does it belong? In the core. The scheduler has to know it, and a module cannot provide it.
3. Can composition express it? No (section 2).
4. Is it clear without Ansible? The name says that the limit is shared. The rule is one sentence.
5. Is it the same on every platform? Yes. It is a rule of the engine and touches no machine.
6. Permissions, side effects, defaults? None. Nothing changes without the property.

## 7. Conformance cases

- An execution with the limit 2 that comes while one with the limit 1 runs, and the other way around.
- Limits 1 and 2 with three fast hosts and one slow one: the peak of the step, the peak of the steps around it, and a host that ends before the slow one has prepared.
- A step in a module that each iteration invokes, and a module that is invoked at two places.
- A group with two steps under one limit, with `on failure` and `always` inside the place.
- A skipped execution, a failure, `maxFailures`, a retry with `delay`, a timeout of the step and of the group around it while it waits, and a cancellation while it waits.
- A step with its own `each`, `concurrency` and `sharedLimit`.
- `RCL4005` for 0, `RCL2202` on a `match` step.
- In the converter: `throttle` on a task becomes the property. On a block it is reported, because Ansible limits each task there and the group would limit all of them.

## 8. What the owner decides

1. Whether the property comes into the language.
2. Its name.
3. Whether the whole run shares the limit. The other choice is the nearest repeated step around it, which fits a reader who looks at one file and fails for a run over an inventory.
