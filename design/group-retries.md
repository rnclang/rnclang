# Trying a sequence again

This document answers [#634](https://github.com/rnclang/rnclang/issues/634): how a scenario can repeat a few steps together after a failure, and choose which failure is worth it. The owner approved the recommendation on December 31, 2026, without `retryWhen`. The rules stand in [execution.md](../spec/execution.md), section 3.2, and in [language.md](../spec/language.md), section 27.7, and they win over this text. The terms are those of [execution.md](../spec/execution.md), section 3.

## 1. Result

| Question | Recommendation |
|---|---|
| Choosing the failure | Nothing new. `fail` is never tried again, and that is enough (section 2) |
| Repeating the sequence | Allow the policies `attempts` and `delay` on a group and on a module invocation (section 4) |
| Handlers of a failed try | They count as notified in the next try. That rule is missing today, also for operations that have `attempts` already ([#638](https://github.com/rnclang/rnclang/issues/638)) |
| A policy such as `retryWhen` | Not now |

## 2. What the language can do today

An operation that is a module of a package takes `attempts`, and a try runs the whole module. So a sequence can be repeated today, if it is in a package. This module also chooses the failure:

```rcl
exec ["inspect"] as inspect:
    policy.allowFail: true

fail "The inspection failed":
    when: inspect.failed

exec ["create"]
```

`fail` is on the list of failures that are never tried again ([execution.md](../spec/execution.md), section 3.2), and so is an operation that fails with it. With `policy.attempts: 3` on the invocation, the programs ran like this:

| The first failure is in | Steps that ran | End |
|---|---|---|
| `create` | `inspect`, `create`, `inspect`, `create` | Success |
| `inspect` | `inspect` | Failure, with the text of `fail` |

These are the two columns that #634 asks for. Without the `fail`, a failed inspection was repeated as well.

What is missing:

- A group, an operation of the file and an imported module do not take `attempts` (`RCL2105`). The author has to make a package, with a manifest in another directory, for three steps.
- A handler that only the failed try notified does not run. The retry finds the file as it should be, the run ends with success, and the service keeps its old configuration.

## 3. Where people need it

The task files of the 80 public deployments in the sample of [runcil#846](https://github.com/rnclang/runcil/issues/846) use `retries` 1055 times, each time for one task. Two files repeat a sequence: they include themselves. Both wait for a cluster. One of them, `check-cluster-install.yml` of `p0370`, reads the state, repairs hosts that started from the wrong disk, waits and begins again, at most 540 times. It stops at once if the installation was canceled or fell back to an earlier state.

So the need is rare and real. Both kinds of failure are in that file: one that means "not yet" and one that means "never". In Runcil the first is `failedWhen` on the request, and the second is `fail`.

## 4. The recommended form

```text
group "Create the stack":
    policy:
        attempts: 5
        delay: 30s

    steps:
        openstack.waitForCapacity

        openstack.inspect as current:
            policy.allowFail: true

        fail "The state of the stack cannot be read: $(current.error.message)":
            when: current.failed

        openstack.deleteStack:
            when: current.succeeded and current.output.status == "failed"

        openstack.createStack
```

**Rule.** `attempts` and `delay` mean for a group and for a module invocation what they mean for an operation that is a module. A try runs the sequence from its start.

| Question | Rule | Reason |
|---|---|---|
| Which failure leads to another try | The list of [execution.md](../spec/execution.md), section 3.2, for every failure of the try that was not tolerated. One failure of that list is enough to end the tries | One list for all. `fail`, a cancellation and a refused login end it at once, also if the group reports another error |
| The outcome `unknown` | No further try if any operation of the try has it and is not safe to repeat, also if its failure was tolerated | A process that may still run makes the whole sequence unsafe. `allowFail` says that the failure does not matter, and not that the process has ended |
| Steps that changed something before the failure | They run again. By writing `attempts` the author says that this is right | An operation compares first and finds its work done. For `exec` there are `creates` and guards |
| Values, results and names | New in each try. A try cannot read the one before it | As for iterations. What a try has to know it reads from the machine |
| The title, the policies and the arguments | Evaluated once | As for an operation |
| Handlers | Those that a failed try notified count as notified in the next one. They run once, at the end of the try that succeeds | A lost restart is worse than one that was not needed |
| Hooks | After the last try | As for an operation. A cleanup between two tries is the first step of the sequence |
| `timeout` | Covers all tries and waits | As for an operation |
| `allowFail` | Tolerates the failure of the last try | As for an operation |
| `each` | Every iteration has its own tries | As for an operation |
| The result | `attempts` is the number of tries. `changed` covers all of them. The other fields are those of the last try | As for an operation |
| Policies inside | Work as before. The tries multiply | `attempts: 3` inside `attempts: 5` gives at most 15 |
| A dry run | One try | Nothing fails for a reason that a second try removes |
| `changedWhen`, `failedWhen` | Stay errors on a group and a module invocation (`RCL2105`) | Nobody asked for them |

**Two of these rules are stricter than those of today** for an operation that is a module.

- The steps of a group can run at the same time. The group then reports the first failure in the order of the source. In a program that ran, `exec` failed and a `fail` after it ran too: the module reported the `exec`, and `attempts: 3` ran the sequence three times. With `fail` first in the text there was one try.
- The outcome of a module leaves out tolerated failures ([language.md](../spec/language.md), section 13.14). So a module can be tried again while a process of a tolerated step may still run.

An author who writes `fail` to end the tries cannot depend on the order of the text. Both rules should hold for operations of packages as well.

**The engine** performs a module of a package again already. The groups and the invocations need the same path, and the handlers need the new rule. The plan has the policies.

## 5. Other forms

**A condition: `retryWhen: result.error.code == "RCL5101"`.** It is short for a failure with a code of its own. But most failures of commands share one code, and the text of a message is not stable. To name a step, the condition would have to read the results of a try that failed, where every result can be missing.

**A mark on a step: "a failure here is final".** It would replace the two steps `allowFail` and `fail` by one property, and the error of the step would stay as it is. It is the best candidate if the pair turns out to be too long in real scenarios. It can be added later without a change of the rules above.

**A loop over tries.** An iteration cannot read the one before it, and a repetition does not stop at the first success. Both would be larger changes.

**Recursion.** Modules cannot be recursive, and the check depends on that.

## 6. The six questions

1. Would we add it without Ansible? Yes. A resource that is created in several requests needs it. Ansible has no property for it either.
2. Where does it belong? In the core. The two policies exist, and this removes a restriction.
3. Can composition express it? Only through a package with a manifest.
4. Is it clear without Ansible? The words are those that every operation has.
5. Is it the same on every platform? Yes.
6. Permissions, side effects, defaults? Steps can run more than once, but only where the author wrote `attempts`. Programs of today do not change, except for the handlers of [#638](https://github.com/rnclang/rnclang/issues/638) and the two rules at the end of section 4.

## 7. Conformance cases

- Both columns of section 2 for a group, an operation of the file, an imported module and an operation of a package.
- Success in the first try, in the last one, and no success. The number of tries and waits.
- Steps at the same time: a failure that allows a try, before and after a `fail` in the text.
- A tolerated failure with the outcome `unknown`, and a later failure that allows a try.
- A failure with the outcome `unknown`, a cancellation during a step and during the wait, and a timeout of the group.
- Tries inside and outside.
- A handler from a failed try only, from two tries, from a module inside, with `deferHandlers`, and after no success.
- `each`, `allowFail`, hooks, the output of the group and a dry run.

## 8. What the owner decides

1. Whether `attempts` and `delay` are allowed on groups and module invocations.
2. Whether the pair `allowFail` and `fail` is good enough to choose the failure.
3. The rule for the handlers of a failed try. It is worth fixing in any case, because operations of packages have the fault today.
4. Whether the two stricter rules of section 4 hold for operations of packages too.
