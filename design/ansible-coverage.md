# Runcil and the fundamental scenarios of Ansible

The long-term goal of Runcil is a light alternative to Ansible. This document lists what a person does with Ansible every day, and says where each thing lives in Runcil.

Runcil has two ways of use, and neither ranks above the other:

- **The executor.** `runcil run` runs scenario files against hosts, as `ansible-playbook` does. Like `go run`, it builds a program first and keeps it in a cache, so a second run of the same scenario starts at once.
- **The program.** `runcil build` makes one small static program from a scenario. It is copied to a host and run there, or it is part of the installer of a product.

A scenario file is the same for both. This is the reason for the target ([spec-review.md](spec-review.md), section 5.2): a module describes work on one machine and does not say how that machine is reached.

## 1. The places

The prelude and the standard packages together are the standard library of Runcil.

| Place | Meaning |
|---|---|
| Language | Syntax and rules of `language.md`. Nothing to import, nothing to install |
| Prelude | An operation, a function or a type of the standard library that needs no import. The set is closed for a language version |
| Standard package | A package with a name that starts with `std/`. It ships with `runcil` and is imported |
| Extension | A package that someone else publishes ([extensions.md](extensions.md)) |
| Out of scope | Runcil does not do this, with the reason |

A feature of Ansible is not copied because Ansible has it. Each row is judged by the tasks it serves.

The column "When" says whether a row is part of the MVP ([plan.md](plan.md)): **MVP**, or **later**.

## 2. Hosts

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| Inventory file | Prelude types, and the tool | MVP | `--inventory hosts.yaml`; the types `Host` and `Inventory` | An inventory is data, and the language has typed data. A host is a record, and a variable of a host is a field or an entry of `vars` |
| Groups | Prelude types | MVP | `groups` of a `Host`; a filter with `collect` | A group is a label on a host |
| Host and group variables | Prelude types | MVP | `h.vars["key"]`; `vars` of a group in the file are merged under those of the host | Two levels, and a host wins. Nothing more: the many levels of precedence in Ansible are a known source of surprises |
| `--limit`, host patterns | The tool | MVP | `--limit web,db01,!db02` | Names of hosts and of groups, and `!` to exclude. No expressions |
| A play over hosts | The tool, or the language | MVP | Without a parameter of the type `Inventory`, the tool runs the scenario for each host. With one, the scenario loops: `each: h in inventory.hosts` | Both are the same thing. `inventory.md` defines the first as the run of a wrapper scenario |
| `forks` | The tool, or the language | MVP | `--forks 10`; `concurrency: 10` | |
| Dynamic inventory | Out of scope for now | later | A program writes the file: `gen-hosts \| runcil run --inventory - site.rcl`. Or an operation of a package returns hosts | The file format is simple to produce. A plugin interface for sources can wait |
| Connection settings of a host | Language | MVP | The settings of an `ssh` session: `host`, `port`, `user`, `identity`, `password`, `via` | |
| A jump host | Prelude | MVP | `via: bastion` in the `ssh` session | |
| Connections to containers, WinRM | Extension; out of scope | later | A session type of a package that implements `host`. Windows is out of scope | The interface `host` assumes a POSIX machine |

Inventory file:

```yaml
defaults:
  user: deploy

hosts:
  web01: {address: 10.0.0.11, groups: [web]}
  web02: {address: 10.0.0.12, groups: [web]}
  db01:  {address: 10.0.0.21, groups: [db], vars: {role: primary}}

groups:
  web: {vars: {workers: 4}}
```

One scenario for one machine, run for many:

```text
runcil run --inventory hosts.yaml --limit web --become --forks 5 webserver.rcl --domain example.com
```

## 3. Privileges

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `become: true` for a play | The tool | MVP | `--become`. The target of each host is then a `sudo` session over its `ssh` session | |
| `become` for a block | Language | MVP | `group "…":` with `on: sudo` | Privileges are chosen by the session |
| `become` for a task | Language | MVP | `sudo.exec "…"`, `sudo.package "nginx"` | |
| `become_user` | Prelude | MVP | A declared session: `postgres: sudo user: "postgres"`, then `postgres.exec "…"` | |
| A password for `sudo` | Prelude | MVP | `password:` of the session, from a secret. `--ask-become-password` | It goes to the input of `sudo`, never into an argument |
| `su`, `doas`, other methods | Extension | later | A session type of a package | `sudo` covers the real tasks |

## 4. Facts

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `gather_facts`, `setup` | Prelude | MVP | `facts as machine`, then `machine.os.family`, `machine.os.major`, `machine.arch` | An ordinary operation. It runs when the scenario calls it, so its cost is visible. Nothing is gathered at the start of a run |
| The user, the home directory, "am I root" | Prelude | MVP | `facts.user as me`, then `me.name`, `me.uid`, `me.home` | A separate operation, so that `facts` stays two calls |
| Memory, processors | Prelude | later | `facts.hardware` | |
| Network addresses, devices, mounts | Standard package | later | `std/system` | They need tools that differ between systems |
| Custom facts | Language | MVP | A module with `probe` and an output | A fact is the output of a step |
| `ansible_facts` in a template | Language | MVP | The result is a value like any other. It is passed to a template as an argument | |

```rcl
facts as machine

fail "$(machine.os.id) $(machine.os.version) is not supported":
    when: machine.os.family not in ["debian", "redhat"]

values:
    unit: match machine.os.family
        "debian": "apache2"
        "redhat": "httpd"
```

## 5. Packages and services

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `package`, `apt`, `dnf`, `yum`, `zypper`, `apk`, `pacman` | Prelude | MVP | `package ["nginx", "curl"], refresh: true`; `state: "absent"` | One contract for every system. It finds the tool from `/etc/os-release` |
| A version, the newest version | Prelude | MVP | `package "nginx", version: "1.26.*"`; `state: "latest"` | GDX left versions out. The tasks pin versions |
| Every installed package: `name: "*"` with `state: latest`, `upgrade: dist` | Prelude | MVP | `package.upgrade refresh: true`; `allowRemove: true` for `dist` | An ordinary task of an administrator. The operation asks for the plan of the package manager first, so a dry run knows what changes, and an upgrade removes no package without `allowRemove` |
| Hold a package | Standard package | later | `apt.hold`, `yum.versionlock` | Differs by system |
| `apt_repository`, `apt_key`, `yum_repository`, `rpm_key` | Standard package | MVP for `std/apt` and `std/yum` | `apt.repository url, suite: "stable", key: @embed("./repo.asc")`; `yum.repository "name", baseurl: url, gpgkey: keyUrl` | Repositories and their keys are in the top ten of the real tasks. The package manager decides the shape, so there is one package for each |
| `debconf` | Standard package | later | `apt.preseed` | |
| `service`, `systemd` state and enabled | Prelude | MVP | `service "nginx", state: "started", enabled: true` | |
| Restart, reload | Prelude | MVP | `service.restart "nginx"`, `service.reload "nginx"` | An action, not a state |
| `systemd` unit files, `daemon_reload`, masked units | Standard package | MVP for the unit | `systemd.unit "app.service", content: render(unit)`. It reloads the manager when the file changed | The real tasks write units often |
| `pip`, `npm`, `gem`, container images | Extension | | | Outside the base of a system |

## 6. Files

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `copy` with `content` | Prelude | MVP | `file "/etc/app.conf", content: text, owner: "app", mode: 0o640` | One operation for the content, the owner and the mode |
| `copy` of a local file | Prelude | MVP | `content: @embed("./motd.txt")`, and `@embed.bytes` for a binary file | The file is part of a built program |
| `copy` of a large file that should not be held in memory | Prelude | later | `local.fs.stream "./dist/app.tar.gz" as source`, then `file path, content: source.output` | Streams are milestone 8 |
| `template` | Language and prelude | MVP | `content: f\|` with insertions, or `content: render(conf, port: port)` | Templates are typed, checked before the run, and can be tested |
| `file` with `state: directory` | Prelude | MVP | `directory "/var/lib/app", owner: "app", mode: 0o750` | |
| `file` with `state: absent` | Prelude | MVP | `file "/tmp/x", state: "absent"`; `directory "/opt/old", state: "absent"` | |
| `file` with `state: link` | Prelude | MVP | `link "/usr/local/bin/app", to: "/opt/app/bin/app"` | |
| `file` to set owner and mode only | Prelude | MVP | `file "/etc/app.key", owner: "app", mode: 0o600` | |
| `lineinfile` | Prelude | MVP | `file.line "/etc/ssh/sshd_config", pattern: '^#?PermitRootLogin', line: "PermitRootLogin no"` | About 9% of the real commands are `echo >>` and `sed -i`. Two rules that `lineinfile` lacks: `pattern` must find `line`, so a second run cannot append it again; and a pattern that matches several lines is a failure, not a choice of one |
| `validate` of `copy` and `template` | Prelude | MVP | `file "/etc/sudoers.d/app", content: text, validate: "visudo -cf"` | The command gets the path of the new file as its last argument. If it fails, the old file stays |
| `blockinfile` | Prelude | MVP | `file.block "/etc/hosts", content: entries` | |
| `ini_file` | Standard package | later | `ini.option "/etc/php.ini", section: "Session", name: "session.gc_maxlifetime", value: "3600"` | `ini.section` removes a whole section. An option that has the value stays as it is, whatever the spaces around its `=`. Ansible also puts the new line in the place of one that is commented out |
| `stat` | Prelude | MVP | `fs.stat "/etc/app.conf" as info`, then `info.output != null` | |
| `find` | Prelude | MVP | `fs.list "/opt/releases" as entries, kind: "directory"`, then a filter with `collect` | One directory. A search below it is `exec "find …"` |
| `slurp`, `fetch` | Prelude | MVP | `fs.read path as conf` for text, `fs.bytes path as raw` for bytes; to the controller: `local.file "./copy", content: raw.output` | The file is held in memory, up to the limit of `fs.bytes` |
| `fetch` of a large file | Prelude | later | `fs.stream path as remote`, then `local.file "./copy", content: remote.output` | Streams are milestone 8 |
| `get_url` | Prelude | after the MVP | `net.download url, to: "/opt/app.tar.gz", sha256: digest` | Network operations are milestone 8. The client is in the program, so the host needs no `curl` |
| `unarchive` | Standard package | later | `archive.extract "/opt/app.tar.gz", to: "/opt/app", creates: "/opt/app/bin"` | It runs `tar` or `unzip` on the machine. The archive is there already: `net.download` or `file` brings it. The owners in the archive do not count, and `strip` takes the place of an option of `tar` |
| `synchronize` | Extension | | A package around `rsync` | |
| `backup: true` | Prelude | MVP | `backup: "/etc/app.conf.bak"` on `file` | |

## 7. Users and jobs

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `user` | Prelude | MVP | `user "app", system: true, shell: "/usr/sbin/nologin", groups: "docker"` | |
| `group` | Prelude | MVP | `user.group "app", gid: 990` | `group` is the word for a group of steps |
| `authorized_key` | Standard package | MVP | `openssh.authorizedKey "deploy", key: @embed("./deploy.pub")` | Adding keys is the most common file edit of the real tasks |
| Settings of the SSH server | Standard package | later | `openssh.serverOption "PermitRootLogin", value: "no"` | `file.line` does it until then |
| `cron` | Standard package | later | `cron.job "backup", schedule: "0 3 * * *", command: "/opt/app/backup", user: "app"` | It keeps the entry in the table of the user, as Ansible does. With `marker: "#Ansible: "` it finds the entries that Ansible has made |

## 8. Commands

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `command` | Prelude | MVP | `exec "systemctl daemon-reload"`, or a list | No shell reads the line. A value is one argument, whatever it holds |
| `shell` | Prelude | MVP | `sh "pg_dump $db \| gzip > $file"` | A value reaches the script as a variable, never as text of the script |
| `creates`, `removes` | Prelude | MVP | `exec "tar -xzf $a -C /opt/app", creates: "/opt/app/bin/app"` | |
| `script` | Prelude | MVP | `exec "sh -s", stdin: @embed("./setup.sh")` | |
| `raw` | Out of scope | | | Every session type already needs only `sh` |
| `environment` | Prelude | MVP | `env: DEBIAN_FRONTEND: "noninteractive"`; `defaults for exec, sh:` for a block | A bare key is literal; an interpolated string computes a key |
| `chdir` | Prelude | MVP | `workdir: "/opt/app"` | |
| A command that only reads | Prelude | MVP | `probe "rpm -q agent" as found`, then `found.ok` | It runs in a dry run, and its exit code is not a failure |
| `expect`, interactive programs | Out of scope | | | A process has no terminal. Input goes to `stdin` |

## 9. Control

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `when` | Language | MVP | `when: machine.os.family == "debian"` | A condition is a `bool`. There is no truthiness |
| `register` | Language | MVP | `as name`. The result is typed: `name.text`, `name.exitCode`, `name.changed` | |
| `set_fact`, `vars` | Language | MVP | `values:` | Values are immutable |
| `loop`, `with_items` | Language | MVP | `each: p in paths` on any step | |
| `loop` with `dict2items` | Language | MVP | `each: key, value in labels` | |
| `until`, `retries`, `delay` | Language | MVP | `policy: attempts: 30, delay: 2s` with `failedWhen` | Three words. The engine decides what is safe to try again |
| `timeout` of a task | Language | MVP | `policy.timeout: 2h` | Every operation that works on a machine has a deadline without it: 10 minutes, 30 for `package` and for transfers. A run that hangs without a word is among the most discussed problems of Ansible (ansible/ansible#30411) |
| `ignore_errors` | Language | MVP | `policy.allowFail: true` | |
| `changed_when`, `failed_when` | Language | MVP | `policy.changedWhen`, `policy.failedWhen` | |
| `block` | Language | MVP | `group "name":` | |
| `rescue`, `always` | Language | MVP | `on failure:` and `always:` of a group or a step. `policy.allowFail: true` on the group lets the run go on | |
| `handlers`, `notify` | Language | MVP | `handler restart:` and `notify: restart` | A handler runs once, at the end of its scope, after a definite change |
| `force_handlers` | The tool | MVP | A failed run lists the handlers that were notified and did not run. `--run-handlers` in the next run performs every handler | A handler does not run after a failure: a restart in the middle of a change that failed can take a service down. But it must not be lost without a word |
| `meta: flush_handlers` | Language | MVP | Put the steps and their handler into a group. Handlers run when the group ends | No statement for it |
| `include_tasks`, `import_tasks` | Language | MVP | `import "./tasks/install.rcl"`, then `install version: v` | A file is a module with typed parameters and an output |
| An include with a computed name | Language | MVP | `match` with one case for each file | Every file is checked, whichever a run takes |
| `assert`, `fail` | Prelude | MVP | `fail "text", when: condition` | |
| `debug` | Prelude | MVP | `message "text"` | |
| `pause` for input | Prelude | MVP | `prompt "Continue?"`; `prompt.secret "Password"` | |
| `pause` for time, `wait_for` with a timeout | Prelude | MVP | `sleep 5s` | |
| `async`, `poll` | Out of scope | | Steps that run at the same time are a group with `concurrency` | A background job that outlives its step makes the result of a run hard to state |
| Jinja filters and tests | Language | MVP | Functions and pipelines: `text \|> trim \|> lines`. `json.decode[T]`, `regex.find`, `version.lt` | One expression language, with types |
| `lookup` | Language and prelude | MVP | A file: `@embed`. The environment: a secret with the source `env`. A command: `probe` | Expressions are pure. Whatever reads the world is an operation |

Rescue, and go on:

```rcl
param previous: string

group "Upgrade":
    policy.allowFail: true

    steps:
        package "app", state: "latest"
        service.restart "app"

    on failure:
        package "app", version: previous
        service.restart "app"
```

## 10. Check mode and diffs

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `--check` | Language and the tool | MVP | `--dry-run`. A built program has the option too | The probes run. Every operation that describes a state compares and says what it would change |
| `--diff` with `--check` | The tool | MVP | The report of a dry run shows the diff of every file | Never for sensitive content |
| `--diff` during a run | The tool | later | `--diff` | |
| `check_mode: false` on a task | Language | MVP | `readOnly: true` on a process; `probe` | The author says that a command only reads |
| A value that is not known before the run | Language | MVP | It is unknown. A step that depends on it is reported as unknown, not guessed | Ansible skips or fails such a task |
| Exit status for "would change" | The tool | MVP | `--dry-run --exit-code` ends with 4 when work is left | |

## 11. Many hosts in order

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `serial` | Language | MVP | `each: batch in chunk(hosts, 2)`, with a group over the batch inside | No keyword. A check between two batches is a step after the inner group |
| `max_fail_percentage`, `any_errors_fatal` | Language and the tool | MVP | `maxFailures: n`; with an inventory, `--max-failures n` | The default is 1: after the first host that failed, no new host starts. A percentage is an expression: `len(hosts) / 10` |
| `strategy: free` | Language | MVP | `concurrency` on the group over the hosts | Each host goes through its steps at its own speed |
| `delegate_to` | Language | MVP | The session before the step: `balancer.exec "…"` | |
| `local_action`, `delegate_to: localhost` | Language | MVP | `local.exec "…"` | |
| `run_once` | Language | MVP | The step stands outside the loop over the hosts | |
| Unreachable hosts | The tool | MVP | Before the first step, a run over an inventory opens the session of every selected host, with `sudo`. A host that cannot be reached, or that refuses the login or `sudo`, is found then, before any host changes | |
| Retry files, `--start-at-task` | Out of scope | | Run the scenario again. A run over an inventory prints the value for `--limit` that covers the hosts that failed or did not start | Operations describe a state, so a second run skips what is done. One thing it does not do again is a handler that was notified before the failure: the failed run lists it as pending, and `--run-handlers` performs it |
| `wait_for_connection` | Out of scope | later | The converter reports the task | Waiting for a machine to accept a connection must leave it running. There is no separate operation for that wait in the MVP |
| `reboot` | Prelude | MVP | `reboot` | It reads the boot id, starts the reboot, expects the loss of the connection, and comes back when the machine has a new boot id. Reboots written by hand are a known source of failures (ansible/ansible#10616) |

A rolling update:

```rcl
import "./update.rcl"

param inventory: Inventory
secret deployKey: string

values:
    web: collect
        each: h in inventory.hosts
        when: "web" in h.groups
        item: h

group "Rolling update":
    each: batch in chunk(web, 2)

    steps:
        group "Batch":
            each: h in batch
            concurrency: 2

            sessions:
                remote: ssh:
                    host: h.address ?? h.name
                    user: "deploy"
                    identity: deployKey
                root: sudo via: remote

            on: root

            steps:
                update version: "2.4.1"

        @[title]: "Checking the first host of the batch"
        local.http.check "https://$(batch[0].name)/health":
            policy: attempts: 30, delay: 2s
```

## 12. Secrets

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| Vault variables | Language and the tool | MVP | `secret name: string`. `runcil run` takes the value from a source in `runcil.yaml`: `env`, `file`, `command` or `vault`. A built program reads no manifest: see below | A scenario never holds a secret, not even encrypted |
| An encrypted file | The tool | MVP | With `runcil run`: `command: ["sops", "--decrypt", "--extract", "[\"db\"]", "secrets.yaml"]` in `runcil.yaml`, or `age`, or `pass`. With a built program: whoever starts it decrypts, and passes the value in a variable or a file | Existing tools do the encryption. Runcil has no format of its own and no key management |
| `--ask-vault-pass` | The tool | MVP | A secret without a source is asked for on the terminal, by `runcil run` and by a built program | |
| `lookup('password', path)` | Prelude | MVP | `random.string 32 as pw, path: "/etc/app/db.password"` | The value is made once and kept in a file of the machine, so every run reads the same one |
| `no_log` | Language | MVP | `sensitive: true`, or the names of result fields | The checker also knows where a secret flows, and rejects a public place before the run |
| A secret in a command line | Language | MVP | An error, unless the author writes `expose(secret)` | Other users of the machine can read arguments |

The sources of a secret differ between the two ways of use:

| Source, in this order | `runcil run` | A built program |
|---|---|---|
| `--secret-env name=VARIABLE`, `--secret-file name=path` | Yes | Yes |
| The entry in `runcil.yaml`: `env`, `file`, `command` | Yes | No. A built program has no project and reads no manifest |
| The variable `RUNCIL_SECRET_name` | Yes | Yes |
| A prompt on the terminal | Yes | Yes |

A program that is built for an installer gets its secrets from the installer, in the environment or in a file that only its user can read:

```text
RUNCIL_SECRET_dbPassword="$(sops --decrypt --extract '["db"]' secrets.yaml)" ./install-app
```

## 13. Reuse

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| Roles | Language | MVP | A directory of modules. Parameters with defaults are the role defaults. Templates and `@embed` read its files | A file is the unit of reuse |
| Role dependencies | Language | MVP | `import` | |
| Collections, Galaxy | Packages | after the MVP | `import "acme/postgres"`, with the package named in `runcil.yaml` and pinned in `runcil.lock` | Fetching is a command of its own. A check or a run never reads the network |
| The modules of an Ansible collection | Out of scope | | | They are Python, and Runcil runs no Python, on no machine. The most common ones have an operation of Runcil ([ansible.md](ansible.md), section 2) |
| A new operation that needs code | Extension | later | A package of Runcil modules around the programs of the machine today. Later an LLVM extension, linked into the program ([extensions.md](extensions.md), section 4) | No interpreter on the target, and no second program |
| Plugins: callback, filter, lookup | Out of scope | | The event stream serves a callback. Functions are those of the standard library and of packages | |
| Tags | Language and the tool | MVP | `@tags(patch, security)` before a step, a group or a module invocation, `--tags`, `--skip-tags` and `--list-tags` ([tags.md](tags.md)) | A selected step that reads a step that is left out is an error before the run, not a skipped result. `always` and `never` are special tags, and a list with `never` is a gate that an inherited tag does not open |
| `ansible-pull` | The tool | MVP | A built program on the host | The second way of use |

## 14. The network and the system

| Ansible | Place | When | Runcil | Reason |
|---|---|---|---|---|
| `uri` | Prelude | after the MVP | `http.get url as reply`, then `json.decode[Status](reply.body)` | A client inside the program. The request starts from the host, also through `ssh` |
| `wait_for` on a URL | Prelude | after the MVP | `http.check url, policy.attempts: 30, policy.delay: 2s` | |
| `wait_for` on a port | Prelude | after the MVP | `net.check "db01", port: 5432` with a policy | |
| `iptables`, `iptables_state` | Standard package | later | `iptables.rules`, with a text in the format of `iptables-save` | A list of all rules of a chain, and not one rule for each step: the order of the rules matters, and a rule that the scenario no longer has goes away |
| `firewalld`, `ufw` | Standard packages | later | `firewalld.rule`, `ufw.rule` | One package for each tool: their models differ too much for one contract |
| `mount` | Standard package | later | `mount.point "/data", source: dev, type: "ext4"` | |
| `sysctl` | Standard package | later | `sysctl.value "vm.swappiness", value: "10"` | |
| `git` | Standard package | later | `git.checkout url, to: "/opt/app", ref: tag` | The operation compares the commit that the name has in the repository with the one of the directory, so a dry run can say whether it changes something. Changed files fail it, unless `force: true` |
| `postgresql_user`, `postgresql_db` | Standard package | later | `postgres.role "app"`, `postgres.database "app", owner: "app"` | `postgres.password` is an operation of its own, with the password as a secret. Only `psql` is needed, no Python package. Rights (`postgresql_privs`) are `exec` of `psql` |
| `mysql_user`, `mysql_db` | Standard package | later | `mysql.user "app", grants: {"app.*": ["ALL"]}`, `mysql.database "app"` | `mysql.password` is an operation of its own, with the password as a secret. Only the client program is needed, no Python package. A dump that `mysql_db` loads or writes is `exec` |
| `hostname`, `timezone` | Standard package | later | `system.hostName "web01"`, `system.timeZone "Europe/Berlin"` | They write the files and the kernel, and need no systemd |
| `locale_gen` | Standard package | later | | The systems do it in different ways: `/etc/locale.gen` and `locale-gen` of Debian, packages of Fedora |
| `selinux`, `seboolean`, AppArmor | Standard package | later | `std/selinux`, `std/apparmor` | |
| Cloud, containers, other databases, Kubernetes | Extension | | A package of Runcil modules around the client programs (`mongosh`, `docker`, `kubectl`), and later LLVM extensions | Outside the base of a system. A database client with a password in the environment is `exec` with `env` today |
| Windows, network devices | Out of scope | | | |

## 15. What Runcil has that a playbook has not

These come with the language and cost nothing to use.

- **A check before the run.** Names, types, arguments of every operation, missing values, files that an import names, and the flow of secrets are checked for every branch. The old scenarios had misspelled keys, steps on the wrong machine and references to files that did not exist; each of these is an error of the check.
- **Typed results.** A step that was skipped has no output, and the checker makes the author say what happens then.
- **A program.** A scenario with its modules, templates and files becomes one static file of about a megabyte, with the command line that its parameters declare.
- **Data out.** The output of a scenario is typed JSON on standard output. A program that calls a scenario reads versions and states from there.

## 16. Summary by milestone

| | In the MVP | After it |
|---|---|---|
| Language | Everything of sections 8 to 13 that is marked "Language" | |
| Prelude | Processes, files, lines and blocks, directories, links, packages, services, users, facts, prompts | Network operations, streams (`fs.stream`), `facts.hardware` |
| Standard packages | `std/apt`, `std/yum`, `std/systemd`, `std/openssh` | Archives, scheduled jobs, firewalls, mounts, kernel settings, version control, the system |
| The tool | Inventory, `--limit`, `--become`, `--forks`, dry run with diffs, secret sources | The record of every run, `--diff` during a run, packages from other people, `runcil convert` for playbooks |

## 17. Coming from Ansible

Ansible is a way into Runcil, not a second language of it. [ansible.md](ansible.md) has the design.

- Runcil runs no Python and no part of Ansible, on no machine. This is the owner's decision.
- The most common scenarios of Ansible have operations of Runcil itself. [ansible.md](ansible.md), section 2, lists this basic subset. It was chosen by how common a task is, not to be complete.
- `runcil convert` reads playbooks and roles of that subset and writes `.rcl` files. What is outside the subset is reported with its place, and never run. It comes after the MVP.
- Later a scenario can import a role as it is, and `runcil run` can take a playbook. The compiler translates them with the converter at build time, so the program is the same as after `runcil convert`. [ansible-direct.md](ansible-direct.md) has the design.
- What the core does not cover is a package: Runcil modules today, and an LLVM extension later.
