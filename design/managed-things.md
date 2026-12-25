# What an operation manages

This document answers [#477](https://github.com/rnclang/rnclang/issues/477): whether the language should know which thing on a machine an operation manages, such as the path of `file` or the name of `package`. It is a decision with its measurements. The rules come into `spec/` with the issue of section 1.

## 1. Result

- **An operation says what it manages.** The contract of an operation, or its entry in `package.yaml`, names a kind and the arguments that are the key. The event `started` carries the kind and the key. This is [#501](https://github.com/rnclang/rnclang/issues/501).
- **The list of a machine comes from a dry run**, not from the check: two thirds of the keys are known only when the arguments, the facts and the loops have values.
- **No lint rule for two steps that manage one thing.** It would find almost nothing. A reader of the events finds such steps.
- **Nothing removes a thing that a scenario no longer names.** A reader compares two lists and tells a person.
- **No argument of `directory` that removes what no step manages.** Section 5.

## 2. What was measured

The sample is that of [jinja2.md](jinja2.md), section 2: 19 public projects. They have 677 directories with tasks and 16 667 tasks. 5803 tasks use one of the common modules for files, packages, services, accounts, databases, cron jobs, mounts and kernel parameters.

| What the key consists of | Tasks | Share |
|---|---|---|
| Parameters and facts, as in `{{ nginx_conf_dir }}/nginx.conf` | 2243 | 39 % |
| A constant | 1869 | 32 % |
| The element of a loop | 1459 | 25 % |
| The result of an earlier step | 144 | 2 % |
| No key in the task | 88 | 2 % |

1642 more tasks run a command or a script. What they manage is in no argument.

### Two steps for one file

A pair is two tasks of one role with the same text as the path.

| Pair | Files |
|---|---|
| Two tasks write the whole content, each with a condition | 42 |
| Two tasks write the whole content, at least one without a condition | 9 |
| One task writes the whole content, and another one changes a part of it | 21 |
| Several tasks change parts | 41 |
| One task writes the file, and another one removes it | 151 |

In 11 pairs with a whole content no task has a condition of its own. Ten of them are right in another way: a condition where the task file is included, task files that never run together, `force: no`, or the same template in both tasks. In one pair both tasks clearly run every time: the role `cri-o` of kubespray copies `crio.service` and then replaces a path in it. This changes the file in every run if `bin_dir` is not the default.

So two steps for one file are usual, and nearly always right. What tells the wrong pairs from the others are conditions, which only a run knows.

## 3. Answers to the questions of the issue

1. **Which operations manage a thing?** The table of section 4. `exec`, `sh`, `probe`, the `http` operations, `reboot` and `package.upgrade` manage none that they could name. `file.line` and `file.block` manage a part of a file.
2. **Is the key known before the run?** For a third of the steps. A dry run knows the parameters, the facts and the elements of most loops. It does not know a key that comes from a step which the dry run left out.
3. **Does the key hold the machine?** No. The event has the field `machine` already, and the two together name the thing. Two names of one machine, such as a host name and an address, stay two machines.
4. **What can a lint rule report?** Two steps with equal constants as keys and no condition on either. The sample has a handful of such pairs, and the one that is certain would change the file only with a parameter that differs from its default. A rule that is silent about the rest suggests a safety that it does not give.
5. **Can a directory remove what no step manages?** Not now. Section 5.

## 4. The form

[contracts/README.md](../spec/contracts/README.md) and [events.md](../spec/events.md) define it now. A kind of a package has the name of the package before it, so two packages can both have a kind `rule`.

```yaml
# spec/contracts/core.yaml
file:
  manages: {kind: file, key: [path]}

# std/cron/package.yaml
operations:
  job:
    module: ./job.rcl
    manages: {kind: std/cron/job, key: [user, marker, name]}
```

```json
{"version":1,"event":"started","at":"web.rcl:4:1","operation":"file","machine":"web1","args":{"path":"/etc/app.conf"},"manages":[{"kind":"file","key":["/etc/app.conf"]}]}
```

| Operation | Kind | Key |
|---|---|---|
| `file`, `link`, `random.string` with `path`, `net.download` (`to`) | `file` | The path |
| `directory` | `directory` | The path |
| `file.line`, `file.block`, `ini.option`, `ini.section` | `file`, as a part | The path |
| `package` | `package` | Each name. The operation manages several things |
| `service` | `service` | The name |
| `user`, `user.group` | `user`, `group` | The name |
| `cron.job` | `std/cron/job` | The user, the marker and the name: the last two are the comment line by which the job is found |
| `sysctl.value`, `mount.point` | Their own | The name, the path |
| `systemd.unit`, `apt.key`, `apt.repository`, `yum.repository` | Their own | The name. The default of the name of an APT repository is the host of its URL, so the event always has one |
| `archive.extract`, `git.checkout` | `directory`, as a part and as a whole | `to`, which is not the primary argument |
| `openssh.authorizedKey` | Its own | The user and the key |
| `postgres.*`, `mysql.*` | Their own | The server and the name |
| `system.hostName`, `system.timeZone` | Their own | None: a machine has one of them |
| `iptables.rules` | Its own, as a part: a scenario manages only the chains that it declares | Whether it is IPv6 |

- **The primary argument is not enough.** It is the key of most operations, but not of `git.checkout`, `archive.extract`, `net.download`, `system.hostName` and `system.timeZone`, and several keys have two parts. So the contract names the key.
- **The event carries the result**, although a reader has the arguments. The contract of a package is not at hand where the events are read, and a program can be older than the tool that reads them.
- **`part`** says that other steps can manage the rest of the same thing. A reader needs it to tell a usual pair from a suspicious one.
- **A key that is not public** is redacted, as in the arguments. The thing then counts, and has no name.
- **A key is the text of its arguments.** `/etc/app.conf` and `/etc//app.conf` are two keys, and so are a link and its target.
- `state: "absent"` is no part of the key. The arguments of the event have it, and a list of what exists leaves these steps out.

## 5. The three tasks

| Task | Who does it |
|---|---|
| What a scenario manages on a machine | A reader of `--dry-run --events json`: every `started` with `manages` |
| Two steps that manage one thing | The same reader: two steps, one machine, one key, at least one without `part`, and both with a change in one run |
| Things that a scenario no longer names | A reader that keeps the list of the last version and compares |

A list has limits, and a reader has to say them:

- A step whose guard is false has no `started`, so its thing is not in the list. It was skipped, and the scenario still names it. A comparison has to look at the positions of the skipped steps before it reports a thing as gone.
- A loop over a shorter list names fewer things. This is the case that a comparison of two sources cannot see, and the most useful one: a user who was removed from a list of parameters keeps the account.
- Commands and scripts manage things that no list has. In the sample they are more than a fifth of these tasks.

**Removing.** A thing that is not in the list can be there on purpose: a person, a package or another scenario made it. An argument of `directory` that removes what no step manages would need the complete list before its own step, with all later steps, all other scenarios of the machine and all skipped steps. The scenario has a safe way for its own things: `state: "absent"` in a loop over the names that it retired. For directories that one tool owns, such as `conf.d`, `fs.list` and a `when` give the files that no parameter names, and the scenario shows what it removes.

The record of a run stays as it is. It has lines only for steps that failed or changed something, so it holds no list.
