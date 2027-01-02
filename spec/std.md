# The standard packages of Runcil

This document is normative. It belongs to [language.md](language.md), language version 1.

It defines the operations of the standard packages: what they do, the calls of the interface `host` that they make, what their results hold and how they fail. The prelude is no package of this document: its operations need no import ([operations.md](operations.md)). An import of `std/prelude` gives its types and its operations an alias, for a file that hides one of their names ([language.md](language.md), section 28.8). Each package is a directory of [std/](../std/README.md) with a manifest and modules, and each of its operations is a module ([language.md](language.md), section 13.16). A scenario imports a package by its name and invokes its operations behind the alias:

```rcl
import "std/apt" as apt

apt.repository "https://download.docker.com/linux/ubuntu":
    name: "docker"
    suite: "noble"
    components: ["stable"]
```

These rules hold for every operation of this document:

- The checker binds the arguments by the parameters of the module. The operation tests their values when it runs, before its first call of `host`, and fails with the code that its section names. Such a failure has the position of the invocation.
- The operations write files with `file` ([operations.md](operations.md), section 4.2), which writes only what differs. `changed` is the aggregate over the operations inside ([language.md](language.md), section 16.3). A dry run compares and writes nothing, and reports the diffs ([dry-run.md](dry-run.md), section 9.1).
- A call of `host` that fails fails the operation with its code. A directory of a path that does not exist is `RCL5201`.
- An operation that changes a part of a file or of a table reads all of it and writes all of it. Two of them must not work on one file at the same time, as in a group with `concurrency` above 1 or in two runs: the later one can undo the change of the other.
- An operation has no output.

---

# 1. std/apt

The package `std/apt` manages repositories, keys, the package index, holds, exact versions and package removal. Use `refresh: true` with `apt.install` or `package` to refresh the index before installation.

The constant `apt.manager` is the string `"apt"`. It selects APT for `package` and `package.upgrade`. The checker checks the spelling of the name before a run. It does not check whether the target has APT.

```rcl
import "std/apt"

package "worker":
    manager: apt.manager
```

## 1.1. apt.repository

`apt.repository` writes the key of a repository and a source file in the deb822 format.

```rcl
import "std/apt" as apt

fs.read "/srv/keys/docker.asc" as dockerKey

apt.repository "https://download.docker.com/linux/ubuntu":
    name: "docker"
    suite: "noble"
    components: ["stable"]
    key: dockerKey.output
    arch: "amd64"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `url` | `string` | Required. The primary argument | The URL of the repository |
| `name` | `string` | The host of the URL | The name of the files |
| `suite` | `string` | Required | The suite, such as the code name of a release |
| `components` | `list[string]` | `["main"]` | The components of the suite |
| `key` | `bytes?`, or a `string` that is written as UTF-8 | No key | The key: an armored key or a binary key (section 1.2) |
| `arch` | `string?` | Every architecture of the machine | The architecture, such as `amd64` |

The host of the URL is the text after `://` up to the first `/`, `:`, `?` or `#`. The name is a file name: a letter or a digit, then letters, digits, `.`, `_` and `-`.

The operation fails with `RCL4005` if:

- `name` is not given and the URL has no host, or the name is not a file name.
- `url`, `suite` or an element of `components` is empty or holds white space, or `arch` holds another character than a lowercase letter, a digit and `-`.

The source file has these lines, each followed by a line feed, in this order:

| Line | When |
|---|---|
| `Types: deb` | Always |
| `URIs: ` and the URL | Always |
| `Suites: ` and the suite | Always |
| `Components: ` and the components, separated by a space | `components` is not empty |
| `Architectures: ` and `arch` | `arch` is given |
| `Signed-By: ` and the path of the key | `key` is given |

The calls of `host`, in this order:

1. With `key`: the calls of `apt.key` for the name and the key (section 1.2).
2. `file` of `/etc/apt/sources.list.d/<name>.sources` with the lines as its content and the mode `0o644`.

The key comes first, so that APT never reads a source without its key.

| The files | Result |
|---|---|
| Have this content and the mode `0o644` | `success`, `changed: false` |
| Do not exist, or one has other content or another mode | `success`, `changed: true` |
| A value is not valid | `RCL4005` |
| `/etc/apt/keyrings` or `/etc/apt/sources.list.d` does not exist | `RCL5201` |

## 1.2. apt.key

`apt.key` writes only the key of a repository, for a source file that is written another way.

```rcl
import "std/apt" as apt

fs.bytes "/srv/keys/vendor.gpg" as vendorKey

apt.key "vendor":
    key: vendorKey.output
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the file of the key |
| `key` | `bytes`, or a `string` that is written as UTF-8 | Required | The key: an armored key or a binary key |

The operation fails with `RCL4005` if the name is not a file name (section 1.1).

A key is armored if it starts with the characters `-----BEGIN PGP`. Every other key is binary. The content decides, not the type of the value: the parameter has the marker `utf8` ([language.md](language.md), section 6.7), so a `string` is its UTF-8 bytes, and a key that `fs.read` gave is the same key as one that `fs.bytes` gave.

The call of `host` is `file` with the key as its content and the mode `0o644`: of `/etc/apt/keyrings/<name>.asc` for an armored key, and of `/etc/apt/keyrings/<name>.gpg` for a binary key. APT reads a file that ends in `.asc` as an armored key and one that ends in `.gpg` as a binary key. The directory `/etc/apt/keyrings` exists on current releases of Debian and Ubuntu; on an older one a `directory` step creates it first.

| The file | Result |
|---|---|
| Has this content and the mode `0o644` | `success`, `changed: false` |
| Does not exist, or has other content or another mode | `success`, `changed: true` |
| A value is not valid | `RCL4005` |

## 1.3. apt.hold and apt.unhold

Use `apt.hold` to keep the current version of an installed Debian package during upgrades. Use `apt.unhold` to let the package manager upgrade it again. Neither operation installs, upgrades or removes a package.

```rcl
import "std/apt" as apt

apt.hold "worker"
apt.unhold "reporter:amd64"
```

Both operations take one required primary argument, `name: string`. The package name can include an architecture and must match `^[a-z0-9][a-z0-9+.-]+(:[a-z0-9][a-z0-9-]*)?$`. An invalid name gives `RCL4005` before the first call.

The operation reads the state with `dpkg-query`, `--show`, `--showformat=${db:Status-Status} ${db:Status-Want}\n`, `--` and the name. The last two characters of the format are a backslash and the letter `n`. The command must return 0 and exactly one line, `installed hold` or `installed install`, with a final line feed. Any other response gives `RCL5006`.

The target word in the dpkg protocol is `hold` for `apt.hold` and `install` for `apt.unhold`. If it matches the second word of the answer, the result has `changed: false`. Otherwise the operation runs `dpkg` with `--set-selections`. The standard input is the name, one tab, the target word and a line feed. Success gives `changed: true`. A dry run performs only the query and plans the change if the words differ.

---

## 1.4. apt.remove

`apt.remove` selects Debian packages on the target and removes them in one transaction. A star can stand for a variable part of a name, such as a build number.

```rcl
import "std/apt" as apt

apt.remove ["example-old", "example-*-dev"]:
    purge: true
    autoremove: true
```

| Argument | Type | Meaning |
|---|---|---|
| `names` | `list[string]` | Required primary argument. One name or a nonempty list of names and patterns |
| `purge` | `bool` | Remove the configuration too. The default is `false` |
| `autoremove` | `bool` | Let APT remove unused dependencies in the same transaction. The default is `false` |

An exact name matches `^[a-z0-9][a-z0-9+.-]+$`. A pattern matches `^[a-z0-9][a-z0-9+.-]*-\*(-[a-z0-9+.-]+)?$`. The star matches zero or more name characters. All other characters are literal. A match covers the whole name. A bad argument gives `RCL4005` before the first call.

The first probe runs `dpkg` with `--print-architecture`. The answer is a single architecture matching `^[a-z0-9][a-z0-9-]*$` followed by a line feed. The second probe runs `dpkg-query` with `--show` and `--showformat=${Package} ${Architecture} ${db:Status-Status}\n`. The last two characters of the format are a backslash and the letter `n`. Each line contains a package name, an architecture and a status matching `^[a-z-]+$`, separated by single spaces and followed by a line feed. A failed probe, an empty reply or a malformed line gives `RCL5006`.

Keep the rows that match at least one selector and whose architecture is native or `all`, in query order. Include installed packages and, with `purge`, packages in state `config-files`. Ignore `not-installed`. Any other state on a matching row gives `RCL5006`.

For each distinct pattern without an installed package or a configuration on the target, query the local APT index. Run `apt-cache` with `pkgnames` and the part of the pattern before the star. At least one complete line must match the pattern. A failed query or an unknown pattern gives `RCL5006` before any removal. A missing exact name needs no lookup.

With no packages to remove the step succeeds with `changed: false`, even with `autoremove`.

Otherwise run `apt-get` with `-q`, `-y`, `-o`, `DPkg::Lock::Timeout=300`, `--no-allow-downgrades`, `--no-allow-change-held-packages` and `--no-allow-remove-essential`. Append `--purge` if `purge` is true and `--no-purge` otherwise. Append `--auto-remove` if `autoremove` is true and `--no-auto-remove` otherwise. These choices are independent and override the defaults of the machine.

Append `remove`, `--` and the selected names, each followed by a colon and its architecture in the same argument. Set `DEBIAN_FRONTEND` to `noninteractive`. APT can remove dependent packages too. A successful call gives `changed: true`. A dry run performs both probes and plans the call without executing it.

---

## 1.5. apt.install

Use `apt.install` to pin one Debian package to an exact version while controlling which changes APT may make. For example, a maintenance window can allow an upgrade of a held package while still forbidding a downgrade.

```rcl
import "std/apt" as apt

apt.install "worker":
    version: "2.1-1"
    allowChangeHeld: true

apt.hold "worker"
```

| Argument | Type | Meaning |
|---|---|---|
| `name` | `string` | Required primary argument. One name as in section 1.3 |
| `version` | `string` | Required exact version matching `^[0-9][a-zA-Z0-9.+~:-]*$` |
| `allowChangeHeld` | `bool` | Let APT change held packages in this transaction. Default `false` |
| `allowDowngrade` | `bool` | Let APT install older versions in this transaction. Default `false` |
| `refresh` | `bool` | Refresh the index before a needed installation. Default `false` |

The permissions are independent. Changing a held package to an older version requires both. They apply to the entire APT transaction, including dependencies. Changing the version can clear a hold. Use `apt.hold` afterward to keep the new version. The generic `package` operation has no such permission switches. Its exact-version request can downgrade a package on APT ([operations.md](operations.md), section 9.3).

An invalid name or version gives `RCL4005` before the first call. The operation reads the installed version with `dpkg-query`, `--show`, `--showformat=${db:Status-Status} ${Version}\n` and the name. The format ends in a backslash and the letter `n`. Exit 0 and exactly `installed ` followed by the version and a line feed give `changed: false` without refreshing the index. Exit 1 or a different answer on exit 0 calls for an installation. Other exits fail the step.

Both calls to `apt-get` set `DEBIAN_FRONTEND` to `noninteractive` and use the lock arguments `-o`, `DPkg::Lock::Timeout=300`. If `refresh` is true, the first call takes `update` and the lock arguments. That call alone reports no change.

APT can treat a name containing a dot or a plus as a pattern. For such a name, before installing, run `apt-cache` with `show`, `--` and `name=version`. Require exit 0, exactly one `Package: ` line with the name without its architecture and exactly one `Version: ` line with the requested version. A mismatch or exit 100 gives `RCL5006`. Other failures propagate.

The installation calls `apt-get` with these arguments in order.

1. `install`, `--yes` and the lock arguments.
2. `-o`, `Dpkg::Options::=--force-confdef`, `-o`, `Dpkg::Options::=--force-confold`.
3. `--allow-downgrades` if `allowDowngrade` is true, otherwise `--no-allow-downgrades`.
4. `--allow-change-held-packages` if `allowChangeHeld` is true, otherwise `--no-allow-change-held-packages`.
5. The single argument `name=version`.

Success gives `changed: true`. A refusal by APT fails the step. The operation never retries with broader permissions. A dry run performs the reads and plans the writes without running `apt-get`. The default deadline is 30 minutes.

---

## 1.6. apt.removeUnused

Remove dependencies APT installed automatically and no longer needs. Use this operation to clean up after earlier package changes. To remove specific packages, use `apt.remove` (section 1.4).

```rcl
import "std/apt"

apt.removeUnused:
    purge: true
```

The optional `purge` argument is a `bool`. Its default is `false`. A removal keeps configuration files unless the caller explicitly requests a purge. This operation grants no permission to downgrade, change held packages or remove essential packages.

1. Run `apt-get` with `-q`, `-y`, `-o`, `DPkg::Lock::Timeout=300`, `--no-allow-downgrades`, `--no-allow-change-held-packages`, `--no-allow-remove-essential`, then `--purge` if requested and `--no-purge` otherwise. Append `--simulate` and `autoremove`. Set `LC_ALL` to `C` and `DEBIAN_FRONTEND` to `noninteractive` for both calls.
2. Require exit 0 and exactly one summary of the form `0 upgraded, 0 newly installed, N to remove and M not upgraded.` for decimal numbers `N` and `M`. Require exactly `N` package actions. Each starts a line with `Remv ` for a removal or `Purg ` for a purge, followed by a package name, an optional architecture after a colon, and a space. Reject installation or configuration actions (`Inst ` and `Conf `). A failed or unrecognized simulation gives `RCL5006` before any change.
3. With zero removals the step succeeds with `changed: false`. Otherwise run the same command without `--simulate`. A successful removal gives `changed: true`. A failed command gives `RCL5101`. A dry run performs only the simulation and reports whether a removal is planned.

---

## 1.7. apt.refresh

Refresh the APT package index independently of installation or an upgrade. To let several maintenance jobs share a recent index, specify the longest acceptable age.

```rcl
import "std/apt"

apt.refresh:
    maxAge: 1h
```

The optional `maxAge` is a `duration`. The default, `0s`, always asks for an update. A negative duration gives `RCL4005` before any call on the machine. The operation has no package selection and grants no permission to install, upgrade, downgrade, remove or change a hold.

1. Take a shared lock on the directory `/var/lib/apt` for inspection. Count regular files and symbolic links directly in `/var/lib/apt/lists` whose names end in `_Packages` or `_Sources`, optionally followed by `.bz2`, `.gz`, `.lz4`, `.lzma`, `.xz` or `.zst`. Never follow a list link. A lock file, a partial transfer or a release description alone does not count. Reuse an index only if it has at least one list and all its lists are regular files. An absent or empty index or even one linked list requires an update on every call, regardless of `maxAge`, the success stamp or the record.
2. Use the modification time of `/var/lib/apt/periodic/update-success-stamp` when present, otherwise the time of the lists directory. Require a regular file for the stamp and directories for the APT root and the lists. Refuse symbolic links at those final components. A wrong kind gives `RCL5006`.
3. Read the record of the last attempt at `/var/lib/apt/runcil-refresh`, if present. A pending attempt always requires another update. A successful attempt records the time of a reusable index. If that time still matches, use the modification time of the record to decide the age. This lets several jobs share a successful check even when every mirror returned an unchanged index. For a reusable index with no matching recorded time, use the time from step 2. Release the shared lock.
4. For a positive age and an index that can be reused, read the clock on the same machine with `date`, `-u`, `+%Y-%m-%dT%H:%M:%S.%NZ`. Parse the trimmed output as a `datetime`. Skip the update for an age at most `maxAge`, including a timestamp ahead of the clock.
5. For an update, take an exclusive lock on the same directory through the final record write. Check the index and record again under the lock. If the time now meets the limit from step 4, skip the update. Otherwise write the pending record. Run `apt-get` with `update`, `-o`, `DPkg::Lock::Timeout=300`, `--error-on=any`. Set `LC_ALL` to `C` and `DEBIAN_FRONTEND` to `noninteractive`. APT must recognize this option. An unsupported option or a partial download failure fails the operation. Leave the pending record in place even if APT touched the lists.
6. On success, inspect the index again under the same rules. A `file:` archive can leave a symbolic link. Removing the last source can leave no list. Both are successful refreshes. Record the time of a reusable index or `uncached` otherwise. Replace only the pending record of this attempt. A failed read or write fails the operation.

The record is a regular file with one link, of mode `0o600`, at most 64 bytes. Its single line starts with `runcil:apt.refresh:1 ` and ends with LF. The rest of the line is `pending`, `uncached` or the time of the index in UTC with `Z` ([values.md](values.md), section 6.2). Refuse a link, a different file kind, another mode, a larger file or an unrecognized record, including an invalid calendar date, with `RCL5006`. Each write atomically renames a private temporary file in the same directory. Only the record writer uses a private file creation mask. APT and its hooks inherit the caller's mask. Only the managed machine holds the record.

The operation uses the GNU file and date utilities and `flock` on the managed machine. Each lock waits up to 300 seconds. A lock failure stops the operation. The locks coordinate calls to `apt.refresh`. Other APT clients do not take these locks or keep this record.

A refresh reports a change when a list appears, changes or disappears during the update. Compare the entries before and after the call by kind, device, inode, size and modification time, independent of directory order. For a link, compare the link itself. Changes only to the success stamp, the directory time or the record do not count. Two empty indexes are the same. A dry run performs only the initial reads. It predicts a change when it would run the update. It never writes the record or calls APT.

---

# 2. std/yum

The package `std/yum` adds repositories of YUM and DNF. It does not refresh the metadata of the repositories: `package` with `refresh: true` does.

## 2.1. yum.repository

`yum.repository` writes a file of one repository to `/etc/yum.repos.d`.

```rcl
import "std/yum" as yum

yum.repository "nginx":
    baseurl: "https://nginx.org/packages/rhel/9/x86_64/"
    description: "nginx stable"
    gpgkey: "https://nginx.org/keys/nginx_signing.key"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The ID of the repository, and the name of its file |
| `baseurl` | `string` | Required | The URL of the repository |
| `description` | `string?` | The ID | A name for a person |
| `gpgkey` | `string?` | No line | The URL of the key that signs the packages |
| `gpgcheck` | `bool` | `true` | `true`: the signature of every package is checked |
| `enabled` | `bool` | `true` | `false`: the repository is configured and not used |

The operation fails with `RCL4005` if the name is not a file name (section 1.1), if `baseurl` is empty, or if `baseurl`, `description` or `gpgkey` holds a line feed.

The file has these lines, each followed by a line feed, in this order:

| Line | When |
|---|---|
| `[` and the ID and `]` | Always |
| `name=` and `description`, or the ID | Always |
| `baseurl=` and `baseurl` | Always |
| `enabled=1`, or `enabled=0` for `enabled: false` | Always |
| `gpgcheck=1`, or `gpgcheck=0` for `gpgcheck: false` | Always |
| `gpgkey=` and `gpgkey` | `gpgkey` is given |

The call of `host` is `file` of `/etc/yum.repos.d/<name>.repo` with the lines as its content and the mode `0o644`.

| The file | Result |
|---|---|
| Has this content and the mode `0o644` | `success`, `changed: false` |
| Does not exist, or has other content or another mode | `success`, `changed: true` |
| A value is not valid | `RCL4005` |

---

# 3. std/systemd

The package `std/systemd` keeps unit files, asks systemd to read them,
manages persistent masks and restarts units whose inputs have changed.

## 3.1. systemd.unit

`systemd.unit` keeps a unit file in `/etc/systemd/system`, and makes systemd read the unit files again when the file changed, or when systemd still has an older one. It does not start, stop or enable the unit: `service` does.

```rcl
import "std/systemd" as systemd

systemd.unit "app.service":
    content: |
        [Unit]
        Description=The application

        [Service]
        ExecStart=/opt/app/bin/app
        User=app

        [Install]
        WantedBy=multi-user.target
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the unit file, such as `app.service` |
| `content` | `string` | Required | The content of the unit file |
| `state` | `string` | `"present"` | `"present"`: the unit file has the content. `"absent"`: there is no unit file |

The operation fails with `RCL4005` if `state` is neither `"present"` nor `"absent"`, or if the name is not the name of a unit file: letters, digits, `:`, `_`, `.`, `@` and `-`, then a dot and one of the types `service`, `socket`, `device`, `mount`, `automount`, `swap`, `target`, `path`, `timer`, `slice` and `scope`.

The calls of `host`, in this order:

1. With `"present"`: `file` of `/etc/systemd/system/<name>` with the content and the mode `0o644`. With `"absent"`: `file` of that path with `state: "absent"`.
2. If the `file` changed nothing: `exec` of `sh` with `readOnly: true`, which runs `systemctl show --property=NeedDaemonReload -- <name>`. For a template, such as `app@.service`, the name is the pattern of its instances, `app@*.service`. If `systemctl` fails or does not exist, the answer is empty.
3. If the `file` changed something, or an answer is `NeedDaemonReload=yes`: `exec` of `systemctl daemon-reload`.

The second call repairs a run that ended between the file and the reload, for example because the connection was lost. The unit file is right then, and systemd still has the old one for a unit that runs. The operation has `changed: true` in this case, so it notifies the handler that restarts the unit. systemd compares the time of the file, so it does not see a file that got an older time than before.

| The unit file | Result |
|---|---|
| Has the content and the mode `0o644`; or does not exist, with `"absent"` | `success`, `changed: false`, and no reload |
| The same, and systemd still has an older one | `success`, `changed: true` |
| Does not exist, has other content or another mode; or exists, with `"absent"` | `success`, `changed: true` |
| A value is not valid | `RCL4005` |
| `systemctl` fails | `RCL5101`; the unit file is already written |

A dry run leaves the reload out, as every `exec` without `readOnly` ([dry-run.md](dry-run.md), section 2).

## 3.2. systemd.reload

`systemd.reload` makes systemd read its unit files again. It has no arguments. A handler can use it after a change that `systemd.unit` does not make.

```rcl
import "std/systemd" as systemd

systemd.reload
```

The call of `host` is `exec` of `systemctl daemon-reload`. Its result is that of the `exec` ([operations.md](operations.md), section 3.4): `changed` is null, and an exit code other than 0 is `RCL5101`. A dry run leaves it out.

## 3.3. systemd.mask

`systemd.mask` keeps a unit from starting, even after a reboot. Removing
the mask allows a start again. Neither action starts, stops or enables a
unit.

```rcl
import "std/systemd" as systemd

systemd.mask "queue.service"

systemd.mask "worker.service":
    masked: false
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | One unit name, such as `queue.service` or `queue` |
| `masked` | `bool` | `true` | Keep a persistent mask when true and remove it when false |

A name starts with an ASCII letter, digit or underscore. The rest can
also include `:`, `.`, `@` and `-`. Any other name fails with `RCL4005`
before a call of `host`.

1. A `probe` calls `systemctl is-enabled -- <name>` with `LC_ALL=C`.
   The operation reads the standard output without surrounding white space.
   The table gives the answers it accepts. Any other answer fails with
   `RCL5006`.
2. Only `masked` means that the persistent mask exists. When the result
   agrees with the argument, there is no more work and `changed` is false.
3. Otherwise an `exec` calls `systemctl mask -- <name>` or
   `systemctl unmask -- <name>`. Success gives `changed: true`. A nonzero
   exit code fails with `RCL5101`. A dry run performs the probe and plans
   the change without running the second command.

| Exit code | Answer |
|---|---|
| 0 | `enabled`, `enabled-runtime`, `alias`, `static`, `indirect`, `generated`, `transient` |
| 1 | `linked`, `linked-runtime`, `disabled`, `masked`, `masked-runtime` |
| 4 | `not-found` |

A temporary mask alone stays in place when `masked` is false. When
`masked` is true the operation asks for a persistent mask even if the
unit has only a temporary mask or has no file yet.

## 3.4. systemd.restart

A handler can restart a service when a step changes its configuration.

```rcl
handler apply:
    service.restart "app"

file "/etc/app.conf":
    content: "port=443\n"
    notify: apply
```

If a later step fails before the handler runs, the next run can find the
file already correct. It sends no notification. The same task can instead
use the state of the machine to decide whether to restart.

```rcl
import "std/systemd" as systemd

file "/etc/app.conf":
    content: "port=443\n"

systemd.restart "app":
    ifNewer: ["/etc/app.conf"]
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` (primary) | `string` | Required | One systemd unit. A service can omit `.service` |
| `ifNewer` | `list[string]` | Required | The paths whose modification times decide the restart |

The name must match `^[A-Za-z0-9_][A-Za-z0-9:_.@-]*$`. The list needs
at least one path and no empty path. A violation fails with `RCL4005`
before the first probe. For a name made of digits only, both commands
append `.service` so that `systemctl show` reads a unit instead of a job.

The target needs a `systemctl` whose `show` command honors
`--timestamp=us+utc` (systemd 251 or later, or a backport). Some older
releases accept the option but report local time to whole seconds. A
change in the activation second would then be ambiguous. Check the
answer itself so that a backport works without a version check.

1. Probe `systemctl --timestamp=us+utc show -p LoadState -p ActiveState -p ActiveEnterTimestamp -- <name>`
   with `LC_ALL=C`. Each property must occur once, `LoadState` must be
   `loaded` and `ActiveState` must be `active`, `inactive` or `failed`.
   An active unit needs its last activation time in UTC with six digits
   after the decimal point. A failed query, a missing or ambiguous
   answer, a transition or an unrecognized time format fails with `RCL5006`.
   A nonzero exit code or an active unit's imprecise timestamp must produce
   a diagnostic that names the `systemctl show` requirement.
2. Read each path with `fs.stat`, even after finding a newer one. A missing
   path fails with `RCL5201` before starting or restarting anything. A
   directory counts with its own time. Adding an entry can change it,
   editing a file inside it does not. A final symbolic link counts with
   the time of the link itself.
3. Compare the times to the microsecond. A machine can give whole seconds
   for `fs.stat`. When the two times are less than one second apart, read
   the modification time again with GNU `stat --format=%y -- <path>`
   (`./-` for `-`), `LC_ALL=C` and `TZ=UTC0`. Discard digits beyond
   microseconds. If that probe fails or the answer lacks the expected
   UTC time with nanoseconds, fail with `RCL5006`.
4. For an inactive or failed unit, run `systemctl start -- <name>`. For an
   active unit, run `systemctl restart -- <name>` once if any input is
   strictly newer than the activation. Otherwise leave the unit alone
   with `changed: false`. A successful command gives `changed: true`.
   A nonzero exit code fails with `RCL5101`.

A dry run reads the state on disk and plans the same action without
running it. A file that an earlier step only plans to create is still
missing. A timestamp in the future can cause another restart on every
run until the machine clock catches up. The operation neither enables
the unit nor asks systemd to read unit files again.

---

# 4. std/openssh

The package `std/openssh` keeps the keys that the SSH server of OpenSSH accepts.

## 4.1. openssh.authorizedKey

`openssh.authorizedKey` keeps one public key in `~/.ssh/authorized_keys` of a user. The other lines of the file stay.

```rcl
import "std/openssh" as openssh

openssh.authorizedKey "deploy":
    key: "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl ci@build"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `user` | `string` | Required. The primary argument | The name of the user |
| `key` | `string` | Required | One public key line: options if any, the type, the data in base64 and a comment if any |
| `state` | `string` | `"present"` | `"present"`: the file has the key. `"absent"`: the file has no line with the key |

A line of the file is the key if it has the type and the data of `key`, separated by white space, whatever its options and its comment. The type starts with `ssh-`, `ecdsa-` or `sk-`.

The operation fails with `RCL4005` if `state` is neither `"present"` nor `"absent"`, or if `key` holds a line feed or no type with data. These tests come before the first call of `host`.

The calls of `host`, in this order:

1. `probe` of `getent passwd <user>`. An exit code other than 0, or an entry without seven fields or without a home directory, fails the operation with `RCL5006`: the user does not exist.
2. With `"present"`: `directory` of `<home>/.ssh` with the user as the owner, the primary group of the user as the group, and the mode `0o700`. The group is the number of the entry.
3. The calls of `file.line` for `<home>/.ssh/authorized_keys` ([operations.md](operations.md), section 4.9), with `line` the key, `pattern` the type and the data of the key, `state`, `create: true`, the owner and the group of step 2, and the mode `0o600`.

So with `"present"` a file that does not exist is created with the one line, a line with the key and another comment or other options is replaced, and another key is added after the last line. Two lines with the key are `RCL5006`, by the rule of `file.line`. With `"absent"` every line with the key is removed, and a file that does not exist stays so.

| The file | Result |
|---|---|
| Has the line, with the owner, the group and the modes | `success`, `changed: false` |
| Does not exist, has no line with the key, or has it with other options or another comment | `success`, `changed: true` |
| Has two lines with the key, with `"present"` | `RCL5006` |
| The user does not exist | `RCL5006` |
| A value is not valid | `RCL4005` |

---

# 5. std/cron

The package `std/cron` keeps jobs in the tables of cron.

## 5.1. cron.job

`cron.job` keeps one job in the table of a user. The other lines of the table stay.

```rcl
import "std/cron" as cron

cron.job "backup":
    schedule: "0 3 * * *"
    command: "/opt/app/backup"
    user: "app"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the job |
| `schedule` | `string?` | `RCL4005` with `"present"` | When the job runs: five fields, or a word such as `@daily` |
| `command` | `string?` | `RCL4005` with `"present"` | The command of the entry |
| `user` | `string?` | The user of the session | The user whose table has the job. With `user`, `crontab` works only for root |
| `state` | `string` | `"present"` | `"present"`: the table has the job. `"absent"`: it has no such job |
| `marker` | `string` | `"# Runcil: "` | The start of the comment line above the entry |

A job is two lines of the table: the comment line, which is `marker` and then `name`, and the entry, which is `schedule`, a space and `command`. The operation finds the job by the comment line, and the line after it is the entry, also if a person has put a `#` before it. If the line after it is no job, such as a variable or another comment, the operation fails and writes nothing. With `marker: "#Ansible: "` it finds the jobs that the module `cron` of Ansible has made.

`command` is written as it is. cron ends a command at the first `%` that has no `\` before it, and gives the rest to the command as its input.

The operation fails with `RCL4005` if:

- `state` is neither `"present"` nor `"absent"`.
- `name` is empty, `name` or `marker` holds a line feed, or `marker` does not start with `#`.
- With `"present"`, `schedule` is neither a word of `@` and lowercase letters nor five fields with spaces between them, where a field has letters, digits, `*`, `/`, `,`, `~` and `-`; or `command` is empty or holds a line feed. `crontab` tests the values of the fields. The one of BusyBox does not: it takes `0 99 * * *`, and the job never runs.

The calls of `host`, in this order. `crontab` stands for `crontab -u <user>` if `user` is given:

1. `probe` of `crontab -l`, with the `env` entry `LC_ALL` with the value `C`. The code 0 gives the table. The code 1 with a message that has `no crontab for` or `No such file or directory` says that the user has none. Everything else fails the operation with `RCL5006`: a user who may not use `crontab` and a table that cannot be read end with the code 1 too.
2. If the table with the job, or without it for `"absent"`, differs from the old one: `exec` of `crontab -` with the new table as its input. A new job goes after the last line. If `crontab` ends with the code 0 and says on the standard error that it `can't create` the table or has a `write error`, as the one of BusyBox does, the operation fails with `RCL5006`.

| The table | Result |
|---|---|
| Has the job with the entry; or has no such job, with `"absent"` | `success`, `changed: false`, and one call of `crontab` |
| Has no such job, or has it with another entry; or has it, with `"absent"` | `success`, `changed: true` |
| Has two jobs with the name | `RCL5006` |
| Has the comment line, and a line below it that is no job | `RCL5006` |
| Has bytes that are not UTF-8 | `RCL5006`: the new table would not have them |
| `crontab` refuses the new table | `RCL5101`; the old table stays |
| `crontab` ends with the code 0 and cannot write the table | `RCL5006` |
| A value is not valid | `RCL4005` |

A dry run reads the table and leaves the second call out ([dry-run.md](dry-run.md), section 2).

---

# 6. std/ini

The package `std/ini` changes single options and sections of ini files, and leaves the other lines as they are.

These rules hold for both operations:

- A line is a line of `file.line` ([operations.md](operations.md), section 4.9). The new content is the lines, each followed by a line feed. If the lines stay as they were, the content stays as it was, also without a line feed at its end.
- A section starts with a line whose first character is `[`, and goes on to the next such line or to the end of the file. Its name is the text between the brackets without the white space around it, and what follows the `]` does not matter. Names of sections and options are compared with their case.
- The two operations take `create`, `owner`, `group`, `mode` and `validate` as `file.line` does.
- The file must exist (`RCL5201`), unless `create` is true or `state` is `"absent"`. With `"present"`, a file that does not exist counts as empty, and `file` creates it. With `"absent"` there is nothing to do. `fs.stat` does not follow a symbolic link, so a link to nothing is a path that exists, and `fs.read` fails with `RCL5201`.
- A section that the file has more than once fails the operation with `RCL5006`, and nothing is written. The message names the numbers of the lines, counted from 1. Some programs take all of such sections together and others the last one, so the operation does not choose one.

The calls of `host`, in this order:

1. With `create: true` or `state: "absent"`: `fs.stat` of the path.
2. `fs.read` of the path, unless the first call found nothing.
3. `file` of the path with the new content, and with `owner`, `group`, `mode` and `validate` where they are given. There is no such call if the file does not exist and `state` is `"absent"`.

## 6.1. ini.option

`ini.option` keeps one option of a section.

```rcl
import "std/ini" as ini

ini.option "/etc/php.ini":
    section: "Session"
    name: "session.gc_maxlifetime"
    value: "3600"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | The path of the file |
| `name` | `string` | Required | The name of the option |
| `value` | `string?` | The line is the name alone | The value |
| `section` | `string?` | The lines before the first section | The section of the option |
| `state` | `string` | `"present"` | `"present"`: the section has the option with this value. `"absent"`: the section has no such option, whatever its value |
| `separator` | `string` | `" = "` | What stands between the name and the value in a line that the operation writes: `=`, with spaces and tabs around it |
| `create` | `bool` | `false` | `true`: a file that does not exist counts as empty |
| `owner`, `group`, `mode`, `validate` | As for `file.line` | Not passed on | Passed on to `file`, as for `file.line` |

White space is that of [values.md](values.md), section 2.3, so a carriage return at the end of a line is no part of a value. A line that the operation writes ends with a line feed alone.

A line of the option is the name, with white space or nothing before it, and then the end of the line or a `=`. White space can stand around the `=`. The value is the text after the first `=`, without the white space around it. A line that starts with `#` or `;` is a comment, also if it holds an option.

With `state: "present"` the first rule that fits decides:

1. The section has two lines of the option: `RCL5006`, and nothing is written. The message names their numbers.
2. The section has one, and its value equals `value`: the lines stay as they are, whatever the white space of this line. A line without `=` has no value, which is not the same as the empty one.
3. The section has one with another value: the line of the option replaces it.
4. The section has none: the line goes after the last line of the section that is neither empty nor a comment.
5. The file has no such section: the line of the section and the line of the option go after the last line.

With `state: "absent"` every line of the option in the section is removed, and the section stays.

The operation fails with `RCL4005` if:

- `state` is neither `"present"` nor `"absent"`.
- `name` is empty, holds `=` or a line end, starts with `[`, `#` or `;`, or has white space around it.
- `section` is empty, holds `]` or a line end, or has white space around it.
- `value` holds a line end, or has white space around it.
- `separator` is not one `=` with spaces and tabs around it.

| The file | Result |
|---|---|
| Has the option with the value; or has no such option, with `"absent"` | `success`, `changed: false`, unless the owner, the group or the mode differ |
| Has another value, no such option or no such section; or has the option, with `"absent"` | `success`, `changed: true` |
| Has the section twice; or has the option twice in it, with `"present"` | `RCL5006` |
| Does not exist, with `"absent"` | `success`, `changed: false` |
| Does not exist, with `"present"` and `create` | `success`, `changed: true` |
| Does not exist, with `"present"` and without `create` | `RCL5201` |

The operation knows no values of several lines. If it replaces the first line of one, the others stay.

## 6.2. ini.section

`ini.section` adds an empty section, or removes one with its options.

```rcl
import "std/ini" as ini

ini.section "/etc/yum.repos.d/docker-ce.repo":
    name: "docker-ce-nightly"
    state: "absent"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | The path of the file |
| `name` | `string` | Required | The name of the section |
| `state` | `string` | `"present"` | `"present"`: the file has the section. `"absent"`: it has neither the section nor its lines |
| `create` | `bool` | `false` | `true`: a file that does not exist counts as empty |
| `owner`, `group`, `mode`, `validate` | As for `file.line` | Not passed on | Passed on to `file`, as for `file.line` |

A new section is one line after the last line of the file. With `"absent"` all lines from the one of the section up to the next section are removed. A comment above the next section is one of them.

The operation fails with `RCL4005` if `state` is neither `"present"` nor `"absent"`, or if `name` is no name of a section by the rule of section 6.1.

| The file | Result |
|---|---|
| Has the section; or has none, with `"absent"` | `success`, `changed: false`, unless the owner, the group or the mode differ |
| Has no such section; or has it, with `"absent"` | `success`, `changed: true` |
| Has the section twice | `RCL5006` |
| Does not exist | As for `ini.option` |

---

# 7. std/git

The package `std/git` gets files from git repositories. It runs the program `git` of the machine and does not install it.

## 7.1. git.checkout

`git.checkout` keeps the files of one commit in a directory.

```rcl
import "std/git" as git

git.checkout "https://github.com/certbot/certbot.git":
    to: "/opt/certbot"
    ref: "v2.11.0"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `url` | `string` | Required. The primary argument | The URL of the repository, in a form that `git clone` takes |
| `to` | `string` | Required | The directory for the files, as a whole path |
| `ref` | `string` | `"HEAD"` | A branch, a tag, or the whole ID of a commit in lowercase. `"HEAD"` is the default branch of the repository |
| `update` | `bool` | `true` | `false`: a directory that has a repository stays as it is |
| `force` | `bool` | `false` | `true`: changes in files of the repository are thrown away |
| `depth` | `int` | `0` | The number of commits to get. 0: all of them |
| `submodules` | `bool` | `true` | `true`: the submodules of the commit are kept too, at every level |
| `identityFile` | `string?` | The keys that SSH finds | A file with the private key for SSH, on the machine of the session |
| `acceptNewHostKey` | `bool` | `false` | `true`: SSH accepts the key of a host that it does not know, and keeps it. A key that differs from a known one is still refused |

A branch and a tag name the commit that they have in the repository when the operation runs. An annotated tag names the commit behind it. After the operation `HEAD` of the directory is this commit. An update leaves `HEAD` detached, so it moves no branch, and commits that somebody made on a branch of the directory stay there.

The operation fails with `RCL4005` if:

- `url` is empty, starts with `-` or holds a line end.
- `to` does not start with `/`.
- `ref` is empty, starts with `-`, `.` or `/`, starts with `refs/`, or holds `..`, white space or one of `~ ^ : ? * [ \`.
- `depth` is below 0.

The calls of `host`, in this order. `git` stands for `git -c core.sshCommand=<command>` if `identityFile` or `acceptNewHostKey: true` is given, where the command is `ssh -o BatchMode=yes`, then `-o StrictHostKeyChecking=accept-new` for a new host, then `-i <file> -o IdentitiesOnly=yes` with the file quoted for `sh`. `in` stands for `git -C <to>`. Every call of `git` has the `env` entries `LC_ALL` with the value `C` and `GIT_TERMINAL_PROMPT` with the value `0`, so it asks no question.

1. `fs.stat` of `<to>/.git`. If it finds something, the directory has a repository. With `update: false` the operation ends here for such a directory.
2. Unless `ref` is an ID: `probe` of `git ls-remote -- <url>` with `HEAD`, or with `refs/heads/<ref>`, `refs/tags/<ref>` and `refs/tags/<ref>^{}`.
3. In a directory with a repository, `probe` of each of these: `in status --porcelain --untracked-files=no --ignore-submodules=all`, `in rev-parse --verify --quiet HEAD^{commit}`, `in config --get remote.origin.url`, and with `submodules` `in submodule status --recursive`.
4. Without a repository: `exec` of `git clone`, with `--depth <depth>` if it is not 0, with `--branch <ref>` for a branch or a tag, and with `-- <url> <to>`.
5. In a repository whose URL of `origin` is not `url`: `exec` of `in config remote.origin.url <url>`.
6. If `HEAD` is another commit, or after a clone for an ID with `depth`: `exec` of `in fetch --force`, with `--depth <depth>` if it is not 0, and with what the table below names.
7. If `HEAD` is another commit, if files have changes, or after a clone for an ID: `exec` of `in checkout --quiet`, with `--force` for `force: true`, and with `--detach <commit>`.
8. With `submodules`, after step 4 or 6, or if a line of `in submodule status` does not start with a space: `exec` of `in submodule sync --recursive`, and of `in submodule update --init --recursive`, with `--force` for `force: true` and with `--depth <depth>` if it is not 0.

| `ref` | The end of the command `fetch` |
|---|---|
| `"HEAD"` | `origin HEAD` |
| A branch | `origin +refs/heads/<ref>:refs/remotes/origin/<ref>` |
| A tag | `origin +refs/tags/<ref>:refs/tags/<ref>` |
| An ID, with `depth` | `origin <ref>`. The server has to give a commit by its ID |
| An ID, without `depth` | `--tags origin +refs/heads/*:refs/remotes/origin/*` |

| The directory | Result |
|---|---|
| Has the commit, with `url` as its `origin` and with its submodules | `success`, `changed: false` |
| Has a repository, with `update: false` | `success`, `changed: false`, and no call of `git` |
| Does not exist, is empty, or has another commit, another `origin` or a missing submodule | `success`, `changed: true` |
| Has changes in files of the repository, with `force: true` | `success`, `changed: true` |
| Has changes in files of the repository, without `force` | `RCL5006`, and nothing is written |
| Has files and no repository | `RCL5101`: `git clone` refuses it |

The operation also fails with `RCL5006` if git cannot read the repository or the directory, if the repository has neither a branch nor a tag `ref`, and if it has both. A command that changes something and fails is `RCL5101`.

- Files that git does not know stay, also with `force: true`. A changed file inside of a submodule is not looked for.
- git refuses a directory that belongs to another user. The operation runs as the user who owns the files.
- A password in `url` stands in the arguments of a process and in the events. A key, or a credential helper of git, keeps it out of them.
- The operation is not one step for a program that reads the files: during a checkout the directory has files of both commits.

A dry run makes the calls of the steps 1 to 3 and leaves the others out ([dry-run.md](dry-run.md), section 2). So it says whether the operation changes something.

---

# 8. std/sysctl

The package `std/sysctl` keeps parameters of the Linux kernel. It needs the program `sysctl` on the machine.

## 8.1. sysctl.value

`sysctl.value` keeps one parameter, in the running kernel and in a file that sets it when the machine starts.

```rcl
import "std/sysctl" as sysctl

sysctl.value "net.ipv4.ip_forward":
    value: "1"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the parameter |
| `value` | `string?` | `RCL4005` with `"present"` | The value |
| `state` | `string` | `"present"` | `"present"`: the file sets the parameter to this value, and the running kernel has it. `"absent"`: the file does not set the parameter. The running kernel keeps its value, because nothing says which one it had before |
| `apply` | `bool` | `true` | `false`: the running kernel is neither read nor changed. For an image, a container, or a module of the kernel that is not loaded |
| `path` | `string` | `"/etc/sysctl.d/99-runcil.conf"` | The file |

- A name has dots between its parts, or slashes. If the first separator is a dot, a slash stands for a dot in a part, as in `net.ipv4.conf.eth0/100.forwarding`. If it is a slash, the name is the path below `/proc/sys`. Two names of one path are equal.
- Values are compared with one space in the place of each run of white space, because the kernel puts tabs between the parts of a value.
- A line of the file sets the parameter if it is the name, a `=` and a value. White space around them and a `-` right before the name do not matter. A line that starts with `#` or `;` is a comment. A name with a pattern, such as `net.ipv4.conf.*.rp_filter`, is another name.
- `sysctl` takes the last line of a parameter. So with `"present"` the last one counts: it stays if it has the value, and the line `<name> = <value>` replaces it otherwise. The ones before it stay. A parameter that the file does not have goes after the last line. With `"absent"` every line of the parameter is removed.
- Only `path` is read. Another file that the machine reads later can set another value when it starts.

The operation fails with `RCL4005` if:

- `state` is neither `"present"` nor `"absent"`.
- `name` is empty, holds white space, `=`, `*`, `?` or `[`, or starts with `#`, `;`, `.`, `/` or `-`.
- With `"present"`, `value` is empty, holds a line end, or has white space around it.

The calls of `host`, in this order:

1. With `"present"` and `apply`: `probe` of `sysctl -n <name>`, with the `env` entry `LC_ALL` with the value `C`. A code other than 0 fails the operation with `RCL5006`: the kernel has no such parameter, or the user may not read it.
2. `fs.stat` of `path`, and `fs.read` if it exists.
3. If the running kernel has another value: `exec` of `sysctl -w <name>=<value>`, with the same `env` entry. If the kernel refuses the value, the file stays as it was. `sysctl` of many systems, such as Debian 11 and Rocky Linux 9, ends with the code 0 then. So the operation fails with `RCL5006` if the standard error says that the key cannot be set, or that it is deprecated and was not set.
4. `file` of `path` with the new content. There is no such call if the file does not exist and `state` is `"absent"`.

| The machine | Result |
|---|---|
| Has the value in the kernel and in the file; or the file does not set the parameter, with `"absent"` | `success`, `changed: false` |
| Has another value in one of the two; or the file sets the parameter, with `"absent"` | `success`, `changed: true` |
| Has no such parameter | `RCL5006`, and nothing is written |
| Refuses the value | `RCL5101`, or `RCL5006` if `sysctl` ends with the code 0; the file stays |
| A value is not valid | `RCL4005` |

A dry run makes the first two calls, leaves the third out, and compares the file.

---

# 9. std/mount

The package `std/mount` keeps the file systems of a Linux machine mounted. It needs the programs `mount` and `umount` on the machine.

## 9.1. mount.point

`mount.point` keeps one directory mounted, now and in the table that the machine reads when it starts.

```rcl
import "std/mount" as mount

mount.point "/srv/data":
    source: "/dev/sdb1"
    type: "ext4"
    options: ["noatime", "nofail"]
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | The directory |
| `source` | `string?` | `RCL4005` with `"present"` | What is mounted: a device, `UUID=<id>` or `LABEL=<name>`, a share of another machine, or the directory of a bind mount |
| `type` | `string?` | `RCL4005` with `"present"` | The type of the file system. `none` for a bind mount |
| `options` | `list[string]` | `["defaults"]` | The options. A bind mount needs `bind` |
| `dump` | `int` | `0` | The fifth field of the line: 1 for a file system that `dump` saves |
| `pass` | `int` | `0` | The sixth field of the line: the order of the checks when the machine starts. 0: no check |
| `state` | `string` | `"present"` | `"present"`: the table has the line, and the file system is mounted. `"absent"`: the table has no line for `path`, and nothing is mounted there. The directory stays |
| `apply` | `bool` | `true` | `false`: only the table is read and changed. For an image, a container, or a file system that is mounted at the first use |
| `table` | `string` | `"/etc/fstab"` | The table |

- A line of the table belongs to `path` if its second field is `path`. A line that starts with `#` is a comment. Fields have white space between them, and the last two are 0 if they are missing. In a field `\040` stands for a space, `\011` for a tab and `\134` for a backslash. The operation writes them so.
- A line with the same six fields stays as it is, whatever the white space. Another line of `path` is replaced where it stands, and a new one goes after the last line.
- The mounted file systems are those of `/proc/self/mounts`. If several are mounted at `path`, the last one counts, because it hides the others.
- The operation takes a mounted file system for the wanted one if the line has the same source and type, or if the machine names this source and this type for it. The machine names a device and not its UUID. So a file system that somebody mounted by hand and that has no line needs the device as its `source`.
- The operation compares the options with those of the line and not with those of the mounted file system, because the kernel adds options and leaves others out. A new list is applied with `remount`. The kernel can keep an option that the new list no longer names, until the file system is mounted anew.
- `systemd` reads the table when the machine starts or after `systemctl daemon-reload`, which the operation does not run.
- Swap space has no directory, so it is not for this operation.

The operation fails with `RCL4005` if:

- `state` is neither `"present"` nor `"absent"`.
- `path` does not start with `/`, has a `/` at its end or two in a row, or holds a line end. `/` alone is valid.
- With `"present"`, `source` or `type` is empty, starts with `#`, or has white space around it, `source` holds a line end, or `type` holds white space.
- `options` is empty, or an option is empty or holds white space or a comma.
- `dump` or `pass` is negative.

The calls of `host`, in this order. `<options>` stands for the options with a comma between them.

1. `fs.stat` of `table`, and `fs.read` if it exists. Two lines for `path` fail the operation with `RCL5006`.
2. With `apply`: `exec.read` of `cat /proc/self/mounts`. With `"present"` another file system at `path` fails the operation with `RCL5006`.
3. With `"present"`, if nothing is mounted: `fs.stat` of `path`, `directory` of `path` if nothing has this path, and `exec` of `mount -t <type> -o <options> <source> <path>`.
4. With `"present"`, if it is mounted and the line differs or is missing: `exec` of `mount -t <type> -o remount,<options> <source> <path>`.
5. With `"absent"`: `exec` of `umount <path>`, once for each file system that is mounted there.
6. `file` of `table` with the new content. There is no such call if the table does not exist and `state` is `"absent"`.

The table is written last. So a file system that cannot be mounted leaves no line that could stop the next start of the machine, and one that is in use keeps its line.

| The machine | Result |
|---|---|
| Has the line and the mount; or has neither, with `"absent"` | `success`, `changed: false` |
| Lacks one of them or has another line; or has one of them, with `"absent"` | `success`, `changed: true` |
| Has another file system at `path`, or two lines for it | `RCL5006`, and nothing is changed |
| Cannot mount or unmount | `RCL5101`; the table stays |
| A value is not valid | `RCL4005` |

A dry run makes the calls of steps 1 and 2 and the `fs.stat` of step 3, leaves the commands out, and compares the directory and the table.

---

# 10. std/archive

The package `std/archive` keeps the files of an archive on the machine. It runs `tar` or `unzip` of the machine and does not install them.

## 10.1. archive.extract

`archive.extract` keeps the files of one archive in a directory.

```rcl
import "std/archive" as archive

archive.extract "/var/cache/app-1.4.0.tar.gz":
    to: "/opt/app-1.4.0"
    creates: "/opt/app-1.4.0/bin/app"
    strip: 1
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | The archive, on the machine of the session |
| `to` | `string` | Required | The directory for the files. It is made if it does not exist |
| `creates` | `string?` | The files are compared | A path below `to` that the archive brings. If it exists, there is nothing to do |
| `strip` | `int` | `0` | The number of leading directories that are left out of the names in the archive. An entry that is not that deep is left out |
| `format` | `string?` | The name of the archive decides | `"tar"` or `"zip"` |
| `owner` | `string?` | The user of the process | The owner of the files |
| `group` | `string?` | The group of the process | The group of the files |

- Without `format`, a name that ends with `.zip` is a zip. A name that ends with `.tar`, `.tgz`, `.tbz`, `.tbz2`, `.txz` or `.tzst`, or with `.tar.` and a word such as `gz`, is a tar. Uppercase letters count as lowercase ones. The program `tar` finds out how the archive is compressed, and the machine needs the program for it, such as `xz`.
- With `creates` nothing is compared, so another archive with the same path does nothing. A path with the version in it, as in the example, is unpacked once for each version.
- Without `creates` the archive is unpacked in every run, to compare the files. An entry differs if the type, the mode, the size, the content or the target of a link does. With `owner` or `group` the owner and the group count too. The time of a file does not count. Of a directory only its existence counts, and one that exists keeps its mode and its owner.
- The owners that the archive names do not count. Its modes do, as far as the program keeps them: `tar` takes the umask away from them unless the user is root.
- Files that the archive does not have stay. Files that it has are replaced.
- The files are unpacked into a directory of their own in `to`, whose name starts with `.runcil-archive-`, and moved to their places after that. It is removed at the end, also if something fails. So a program never sees a half of a file, and an archive that is broken changes nothing.
- `creates` is moved last. An operation that broke off is therefore done again in the next run.
- A directory of the archive that is a link to a directory in `to` stays a link, and the files go to the directory behind it.
- What stops an archive from writing outside of its directory, with a name such as `../x`, is the program of the machine. An archive from a source that is not trusted needs a check before this operation.
- An archive with a password is not supported. The operation fails and asks no question.

The operation fails with `RCL4005` if:

- `path`, `to` or `creates` does not start with `/`, has a `/` at its end or two in a row, or holds a line end. `/` alone is valid for `to`.
- `to` or `creates` has a part `.` or `..`, or `creates` is not below `to`.
- `strip` is below 0.
- `format` is neither `"tar"` nor `"zip"`, or it is not given and the name does not decide.
- `owner` or `group` is empty, starts with `-`, or holds white space or a colon.

The calls of `host`, in this order:

1. With `creates`: `fs.stat` of `creates`. If it finds something, the operation ends here.
2. `exec` of `sh -c <script> sh <path> <to> <program> <strip> <creates> <owner>`, with the `env` entry `LC_ALL` with the value `C`. The script is that of the module [std/archive/extract.rcl](../std/archive/extract.rcl). `<program>` is `tar` or `unzip`. `<creates>` is empty if it is not given. `<owner>` is `owner`, then `:` and `group` if a group is given, and empty without both. The script writes the line `changed` to its standard output if it changed something.

| The directory | Result |
|---|---|
| Has `creates` | `success`, `changed: false`, and no `exec` |
| Lacks `creates` | `success`, `changed: true` |
| Has every entry of the archive as it is there, without `creates` | `success`, `changed: false` |
| Lacks an entry or has another one, without `creates` | `success`, `changed: true` |
| Has a file where the archive has a directory, or the reverse | `RCL5101`, and no file of `to` is changed |

The operation also fails with `RCL5101`, and changes no file of `to`, if the machine lacks the program, if the program cannot read the archive, if nothing is left of it after `strip`, and if it does not bring `creates`. The directory `to` can exist after such a failure.

A dry run makes the call of step 1 and leaves the script out. If `creates` is missing, the operation is planned with `changed: true`. Without `creates` a dry run does not know whether something changes ([dry-run.md](dry-run.md), section 2).

---

# 11. std/postgres

The package `std/postgres` keeps roles, databases and connection rights on a PostgreSQL server. It needs the program `psql` on the machine of the session and installs nothing. The server has the version 13 or later.

```rcl
import "std/postgres" as postgres

secret appPassword: string

sessions:
    admin: sudo:
        user: "postgres"

group "The database of the application":
    on: admin

    steps:
        postgres.role "app"

        postgres.password "app":
            using:
                password: appPassword

        postgres.database "app":
            owner: "app"
            encoding: "UTF8"
```

A package of a distribution lets the user `postgres` of the machine in without a password, as the superuser `postgres`. So the usual way is a session of the type `sudo` with this user.

These arguments say how each operation connects. `psql` reads what is not given from its environment, such as `PGHOST`, and has its own defaults.

| Argument | Type | Meaning |
|---|---|---|
| `host` | `string?` | The address of the server, or the directory of its socket |
| `port` | `int?` | The port |
| `user` | `string?` | The role that makes the changes |
| `adminDatabase` | `string` | The database for the administrative session. The default is `"postgres"` |

- Both the check and the change connect to `adminDatabase`. The name must have 1 through 63 UTF-8 bytes and no NUL. Otherwise the operation fails with `RCL4005` before it calls `psql`. If the connection fails, the operation does not try another database. The configuration files of `psql` are not read.
- The session database is independent of the object being managed. For example, to create or drop a database, connect to a different database that already exists. The session database is outside the identity of the managed object.
- `psql` never asks for a password. If the server wants one, it comes from the password file of the user, `~/.pgpass`, or from `PGPASSWORD` in the environment of the session.
- Every connection sets `search_path` to `pg_catalog` first. So no function that a user of the server made in another schema can run with the rights of the operation.
- A name goes to the server as it is written, also with uppercase letters, spaces and quotes. A name that is empty, holds a NUL, or has more than 63 bytes is `RCL4005`. The server would cut a longer one.

Each operation calls `exec` of `host` once to ask, with `readOnly: true`, and once more if something has to change. The command is `psql -XAtqw -v ON_ERROR_STOP=1 -d <adminDatabase>`, then `-h <host>`, `-p <port>` and `-U <user>` as far as they are given. The value of `-d` is one argument. A name of ASCII letters, digits and underscores goes in directly. For any other name, the argument is `dbname='<name>'`, with a backslash before each single quote and backslash in the name. This keeps a literal database name, even one containing `=`, from supplying connection options. Its `env` has the entry `LC_ALL` with the value `C`, and its `stdin` has the statements, which are those of the module. If the machine has no `psql`, if the server refuses the connection, or if it refuses a statement, the failure is that of `exec` ([operations.md](operations.md), section 3.4), and the message of `psql` is in the event of the failure ([events.md](events.md), section 3).

A dry run asks and leaves the change out. If an earlier step was left out, such as the installation of the server or the role that owns a database, a question that fails is no failure of the dry run ([dry-run.md](dry-run.md), section 6).

## 11.1. postgres.role

`postgres.role` keeps one role with its attributes.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the role |
| `state` | `string` | `"present"` | `"present"` or `"absent"` |
| `login` | `bool` | `true` | Whether the role can log in |
| `superuser` | `bool?` | It stays | The attribute `SUPERUSER` |
| `createDatabase` | `bool?` | It stays | The attribute `CREATEDB` |
| `createRole` | `bool?` | It stays | The attribute `CREATEROLE` |
| `replication` | `bool?` | It stays | The attribute `REPLICATION` |
| `bypassRowSecurity` | `bool?` | It stays | The attribute `BYPASSRLS` |
| `inherit` | `bool?` | It stays | The attribute `INHERIT` |
| `connectionLimit` | `int?` | It stays | How many connections the role can have at the same time. `-1` is any number |

- In a new role, an attribute whose row says "It stays" has the default of the server if it is not given. `login` has a default of its own, unlike `CREATE ROLE`: a role that cannot log in needs `login: false`.
- The operation neither sets nor reads a password. `postgres.password` does.
- With `"absent"` the other arguments do not matter. The server refuses to remove a role that owns something or has rights, and says what depends on it. The operation does not give these things to another role.
- Memberships and rights are not a part of this operation.

A `state` other than these two, and a `connectionLimit` below -1, are `RCL4005`.

| The server | Result |
|---|---|
| Has the role with these attributes; or does not have it, with `"absent"` | `success`, `changed: false` |
| Has no such role, or it has another attribute; or has it, with `"absent"` | `success`, `changed: true` |

## 11.2. postgres.password

`postgres.password` keeps the password of one role. It is an operation of its own because a secret of a module is always bound, and many roles have no password.

| Name | Type | Meaning |
|---|---|---|
| `name` | `string` | The name of the role. The primary argument |
| `password` | Secret, `string` | The password |

- The role has to exist. The connection needs a superuser: another role can neither read what the server keeps nor keep the statement out of the log. The server refuses one, and nothing is changed.
- The server compares the password with what it keeps, SCRAM-SHA-256 or MD5, and nothing changes if it is the same. The method of an equal password does not matter: one with MD5 stays although `password_encryption` says SCRAM.
- The secret can also be what the server itself would keep, such as a text that starts with `SCRAM-SHA-256$`. It is compared as a text.
- The server stores a password of SCRAM after the normalization SASLprep. The comparison takes it as it is. So a password that the normalization changes, for example one with a no-break space, is set in every run.
- The statements of the connection do not get into the log of the server, into `pg_stat_statements` or into `pg_stat_activity`. Only the statement `ALTER ROLE` has the password. Before it, the password goes to a temporary table of the connection, as data and not as a statement. A server that sends its statements to another place, with an extension, can show it there. `pgaudit` hides the password of an `ALTER ROLE` itself.

A password that is empty or holds a NUL is `RCL4005`.

| The server | Result |
|---|---|
| Keeps this password for the role | `success`, `changed: false` |
| Keeps another one, or none | `success`, `changed: true` |
| Has no such role | `RCL5101` |

## 11.3. postgres.database

`postgres.database` keeps one database and its owner.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the database |
| `state` | `string` | `"present"` | `"present"` or `"absent"` |
| `owner` | `string?` | The role of the connection owns a new one, and another one stays as it is | The role that owns the database |
| `encoding` | `string?` | That of the template | The encoding, such as `UTF8`. The server knows several names of one encoding, and they are equal |
| `collate` | `string?` | That of the template | The locale for the order of texts, such as `de_DE.UTF-8` or `C` |
| `ctype` | `string?` | That of the template | The locale for the classes of letters |
| `template` | `string?` | `template0` if the encoding or a locale is given, and the default of the server otherwise | The database that a new one is a copy of. It does not matter later |

- The encoding and the locales of a database cannot change. If the server has the database with others, the operation fails with `RCL5006` and changes nothing.
- Two locales are equal if they differ only in uppercase letters and in how they write `UTF-8`: `en_US.UTF-8` and `en_US.utf8` are one.
- With `"absent"` the database and all of its data are removed. The other arguments do not matter. The server refuses while somebody is connected to it.
- Schemas, extensions and rights are not a part of this operation.

A `state` other than these two is `RCL4005`.

| The server | Result |
|---|---|
| Has the database with this owner; or does not have it, with `"absent"` | `success`, `changed: false` |
| Has no such database, or another role owns it; or has it, with `"absent"` | `success`, `changed: true` |
| Has it with another encoding or locale | `RCL5006`, `changed: false` |

## 11.4. postgres.connect

`postgres.connect` gives one existing role the right to connect to one existing database.

```rcl
import "std/postgres" as postgres

postgres.connect "reports":
    grantee: "reader"
    adminDatabase: "maintenance"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the database |
| `grantee` | `string` | Required | The name of the role that gets `CONNECT` |

- A grant to `PUBLIC` or to another role the grantee belongs to does not count. The operation reads the database access list for the role itself. An existing grant with the grant option counts and keeps that option.
- Give a single database and role. A comma in either name or a role of `PUBLIC`, `CURRENT_ROLE`, `CURRENT_USER` and `SESSION_USER`, in any letter case, is `RCL4005`.
- The operation never revokes rights. When a grant is missing, the second call runs `GRANT CONNECT` and checks the access list again. A dry run only reads the list.

| Machine before the operation | Result |
|---|---|
| The role has a direct grant | `success`, `changed: false` |
| The role needs a grant and gets it | `success`, `changed: true` |
| The database or the role is missing, or the first reply is unclear | `RCL5006` |
| The second call fails or does not confirm the grant | `RCL5005` |

---

# 12. std/mysql

The package `std/mysql` keeps accounts and databases of a MySQL or MariaDB server. It needs the client program of the server on the machine of the session, `mariadb` or `mysql`, and `sh`, and installs nothing. The server is MySQL 8.0 or later, or MariaDB 10.6 or later.

```rcl
import "std/mysql" as mysql

secret appPassword: string

group "The database of the application":
    on: sudo

    steps:
        mysql.database "app":
            characterSet: "utf8mb4"

        mysql.user "app":
            grants:
                "app.*": ["ALL"]

        mysql.password "app":
            using:
                password: appPassword
```

A package of a distribution usually lets the user `root` of the machine in without a password, as the account `root`. So the usual way is a session of the type `sudo`.

These arguments say how each operation connects. The client reads what is not given from its option files, such as `~/.my.cnf`, and has its own defaults.

| Argument | Type | Meaning |
|---|---|---|
| `server` | `string?` | The address of the server. `localhost` is its socket on the machine of the session, and `127.0.0.1` is TCP |
| `port` | `int?` | The port |
| `login` | `string?` | The account that makes the changes |
| `optionFile` | `string?` | A path on the machine of the session: one more option file for the client. A password for `login` belongs there |

- The connection goes to the database `mysql`, which holds the accounts. The account of the connection needs the right to read it and to make the changes, as `root` has it.
- A name goes to the server as it is written, also with uppercase letters, spaces and quotes. A name or a host that is empty or holds a control character is `RCL4005`, with one exception in section 12.1.
- An account of the server is a name together with the host that it logs in from. `app` from `localhost` and `app` from `%` are two accounts, with their own rights and passwords.

Each operation calls `exec` of `host` once to ask, with `readOnly: true`, and once more if something has to change. The command is `sh -c <script> sh` with the options of the client. The script starts `mariadb`, or `mysql` if the machine has no `mariadb`. The options are `--defaults-extra-file=<optionFile>` as far as it is given, then `--batch`, `--raw`, `--skip-column-names`, `--skip-reconnect`, `--skip-html`, `--skip-xml`, `--skip-table`, `--skip-vertical`, `--skip-auto-vertical-output`, `--skip-force`, `--skip-safe-updates`, `--default-character-set=utf8mb4` and `--database=mysql`, then `--host=<server>`, `--port=<port>` and `--user=<login>` as far as they are given. `stdin` has the statements, which are those of the module. The script of `mysql.password` passes on nothing of the output but the one word of the answer, because a client with `verbose` in an option file repeats the statements. If the machine has no client, if the server refuses the connection, or if it refuses a statement, the failure is that of `exec` ([operations.md](operations.md), section 3.4), and the message of the client is in the event of the failure ([events.md](events.md), section 3).

The statements of one change are no transaction: the server keeps those that ran before one that it refuses. The next run finds what is missing.

A dry run asks and leaves the change out. If an earlier step was left out, such as the installation of the server or the account that gets a password, a question that fails is no failure of the dry run ([dry-run.md](dry-run.md), section 6).

## 12.1. mysql.user

`mysql.user` keeps one account and its rights.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the account |
| `host` | `string` | `"localhost"` | The host that the account logs in from, as the server writes it: a name, an address, or a pattern such as `%`. Uppercase letters do not matter |
| `state` | `string` | `"present"` | `"present"` or `"absent"` |
| `grants` | `map[list[string]]` | `{}` | The rights on each object |

A key of `grants` is one of these objects:

| Key | Object |
|---|---|
| `*.*` | The whole server |
| `database.*` | A database with everything in it. `_` and `%` in its name stand for themselves. The operation writes them with a backslash, as the server wants it |
| `database.table` | One table. The name of the database ends at the first dot |

- The account has exactly the listed rights on an object with a key. The operation gives what is missing and takes away the rest, so an empty list takes away every right on the object.
- An object without a key stays as it is. So do rights on columns, on procedures and functions, and roles.
- A right has the name that `SHOW GRANTS` gives it, in letters of any case. `ALL` and `ALL PRIVILEGES` are one, and so are `REPLICATION CLIENT` and `BINLOG MONITOR`, its name in MariaDB. The server knows more names for a few rights. With another one than that of `SHOW GRANTS`, the operation gives the right in every run.
- `ALL` is every right on the object except `GRANT OPTION`, which lets the account pass its rights on and which the list names by itself. An account with every single right has `ALL`, and the server says so. A list that names each of them instead of `ALL` makes a change in every run.
- MySQL keeps a part of its rights on the whole server in another way: those with `_` in their names, such as `BACKUP_ADMIN`. It does not always take one of them away when it is told to. If the account has such a right and something on `*.*` has to go, the operation takes every right on `*.*` away and gives the listed ones again. Rights on databases and tables stay.
- The operation neither sets nor reads a password. `mysql.password` does. Nobody can log in to a new account before that.
- With `"absent"` the account is removed with its rights. `grants` does not matter then. The name can be empty here: that is the anonymous account, which lets everybody in from its host. Older servers were installed with it.

A `state` other than these two, a key that is no object, and a right with other characters than letters, `_` and single spaces are `RCL4005`.

| The server | Result |
|---|---|
| Has the account with these rights; or does not have it, with `"absent"` | `success`, `changed: false` |
| Has no such account, or it has other rights on an object with a key; or has it, with `"absent"` | `success`, `changed: true` |
| Does not know a right, or has no such table | `RCL5101` |

The result field `stdout` of the first call is sensitive: MariaDB shows the hash of a password together with the rights.

## 12.2. mysql.password

`mysql.password` keeps the password of one account. It is an operation of its own because a secret of a module is always bound, and an account can log in without a password.

| Name | Type | Meaning |
|---|---|---|
| `name` | `string` | The name of the account. The primary argument |
| `host` | `string` | The host of the account, as for `mysql.user`. `"localhost"` if it is not given |
| `password` | Secret, `string` | The password |

- The account has to exist.
- The server compares the password with what it keeps, and nothing changes if it is the same. It can compare `caching_sha2_password` and `mysql_native_password`.
- A change keeps the method of the account in MySQL if it is one of these two. MariaDB gets `mysql_native_password`. An account that logs in another way, such as through the socket, logs in with the password after that, and no longer that way.
- An account that keeps a password with `ed25519`, `parsec` or `sha256_password` is `RCL5006`, and nothing changes. The server cannot compare it, and another method can be weaker. In MariaDB an account can have several methods. If one of them is such a method, a password that `mysql_native_password` does not have already is `RCL5006` too.
- The password gets neither into the general log, the slow log and the binary log of the server nor into its `performance_schema`. For that, the account of the connection needs the right to set `sql_log_off`, and `SELECT` and `UPDATE` on `performance_schema.threads`. To compare the password it needs `SELECT` on `mysql.user`, and on `mysql.global_priv` of MariaDB. `root` has all of these. Without one of them the server refuses the statement, and nothing changes. A plugin for an audit can show the statement.
- MariaDB gets the hash of the password and not the password itself. So a plugin that tests how good a password is refuses it, unless `strict_password_validation` is off.

A password that is empty or holds a NUL is `RCL4005`.

| The server | Result |
|---|---|
| Keeps this password for the account | `success`, `changed: false` |
| Keeps another one, or none | `success`, `changed: true` |
| Keeps one that it cannot compare | `RCL5006`, `changed: false` |
| Has no such account | `RCL5101` |

## 12.3. mysql.database

`mysql.database` keeps one database.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the database |
| `state` | `string` | `"present"` | `"present"` or `"absent"` |
| `characterSet` | `string?` | That of the server for a new one, and another one stays as it is | The character set of new tables, such as `utf8mb4` |
| `collation` | `string?` | That of the character set if it changes, and it stays otherwise | The collation of new tables, such as `utf8mb4_unicode_ci`, with its full name |

- A table keeps the character set and the collation that it was made with. A change holds for the tables that come later.
- A database that exists keeps its character set if only `collation` is given. The two have to fit together.
- `utf8` is `utf8mb3` on one server and `utf8mb4` on another. So it is `RCL4005`, and so is a collation whose name starts with `utf8_`. A server that shows `utf8` means `utf8mb3`.
- With `"absent"` the database and all of its data are removed. The other arguments do not matter.
- Rights on a database belong to an account, and `mysql.user` keeps them. They stay when the database is removed.

A `state` other than these two, and a character set or a collation with other characters than ASCII letters, digits and `_`, are `RCL4005`.

| The server | Result |
|---|---|
| Has the database with these settings; or does not have it, with `"absent"` | `success`, `changed: false` |
| Has no such database, or it has another setting; or has it, with `"absent"` | `success`, `changed: true` |
| Does not know the character set or the collation, or the two do not fit together | `RCL5101` |

---

# 13. std/system

The package `std/system` keeps the host name and the time zone of a Linux machine. It needs `sh`, `uname` and `readlink`, and no running systemd.

```rcl
import "std/system" as system

group "The machine":
    on: sudo

    steps:
        system.hostName "web01"

        system.timeZone "Europe/Berlin"
```

## 13.1. system.hostName

`system.hostName` keeps the host name, for the running system and for the next start.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name, such as `web01` or `web01.example.com` |

It works in this order:

1. `exec` of `["uname", "-n"]` with `readOnly: true` gives the name of the running system.
2. `file` writes `/etc/hostname`: the name and a line feed.
3. If the running system has another name, `exec` of `["sh", "-c", <script>, "sh", <name>]` writes the name to `/proc/sys/kernel/hostname`.

- A name has parts with dots between them. A part has ASCII letters, digits and `-`, and does not start or end with `-`. The whole name has at most 64 characters, the limit of the kernel. Another name is `RCL4005`.
- The name belongs to the running kernel. In a `chroot` for a system that is being installed, the operation would name the machine that installs it. `file` writes `/etc/hostname` there.
- The operation does not change `/etc/hosts`. `file.line` does ([operations.md](operations.md), section 4.9).
- A program that is running can keep the old name until it starts again.
- In a container the name usually belongs to the program that starts the container, and `/etc/hostname` cannot be replaced there. The failure is that of `file`.

| The machine | Result |
|---|---|
| Has the name in both places | `success`, `changed: false` |
| Has another name in one of them | `success`, `changed: true` |

## 13.2. system.timeZone

`system.timeZone` keeps the time zone.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the zone, such as `Europe/Berlin` or `UTC`: a path below `/usr/share/zoneinfo` |

It works in this order:

1. `exec` of `["sh", "-c", <script>, "sh", <name>]` with `readOnly: true` fails if `/usr/share/zoneinfo` has no file for the zone, and prints where the link `/etc/localtime` points.
2. `fs.stat` looks at `/etc/localtime` and at `/etc/timezone`.
3. If `/etc/localtime` is a file, `file` removes it. Amazon Linux 2 has a copy of the zone there.
4. If the link does not point to the zone, `link` makes it point to `../usr/share/zoneinfo/<name>`.
5. If the machine has `/etc/timezone`, `file` writes the name and a line feed. Debian has this file up to version 12.

- A link to `/usr/share/zoneinfo/<name>` is as good as the relative one, and stays.
- Two names of one zone, such as `UTC` and `Etc/UTC`, are different.
- The zones are a package of the system, usually `tzdata`. If an earlier step installs it, the first call fails in a dry run, and that is no failure of the dry run ([dry-run.md](dry-run.md), section 6).
- A program that is running keeps the old zone until it starts again, such as `cron` and the system log. `changed` can notify a handler for it.

A name that is empty, or that has other characters than ASCII letters, digits, `_`, `+`, `-` and single slashes between them, is `RCL4005`.

| The machine | Result |
|---|---|
| Has the zone | `success`, `changed: false` |
| Has another one, or none | `success`, `changed: true` |
| Does not know the zone | `RCL5101` |

# 14. std/iptables

The package `std/iptables` keeps the rules of the firewall of a Linux machine. It needs `iptables`, `iptables-restore`, `sh` and `unshare` on the machine, or `ip6tables` and `ip6tables-restore` for IPv6. Both variants of `iptables` work: the one for nf_tables and the older one.

```rcl
import "std/iptables" as iptables

group "The firewall":
    on: sudo

    steps:
        iptables.rules:
            path: "/etc/iptables/rules.v4"

            rules: |
                *filter
                :INPUT DROP
                -A INPUT -i lo -j ACCEPT
                -A INPUT -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT
                -A INPUT -p tcp --dport 22 -j ACCEPT
                COMMIT
```

## 14.1. iptables.rules

`iptables.rules` gives chains exactly the rules of a text.

**Check access before applying rules.** A valid replacement of `INPUT`
can cut off the current connection and prevent a new login. Keep an
independent way to reach the machine. For example, check the candidate
IPv4 file on the target without committing it.

```sh
iptables-restore --test --noflush < rules.v4
```

[This check](https://man.archlinux.org/man/iptables-restore.8.en) can
reject an invalid rule. It cannot tell whether a new connection will
reach the server after the operation replaces the declared chains.
Review the policy and the rules for both established connections and
new connections from the management network. A lost SSH connection
can leave the command running ([sessions.md](sessions.md), section 6).

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `rules` | `string` | Required. The primary argument | The chains and their rules, in the format of `iptables-save` |
| `ipv6` | `bool` | `false` | `true`: the rules are for IPv6, and `ip6tables` keeps them |
| `path` | `string?` | No file is written | The file that the system loads when it starts, such as `/etc/iptables/rules.v4` in Debian and `/etc/sysconfig/iptables` in Fedora. It gets the text |

A line of `rules` is one of these. Spaces at its start and at its end do not matter:

- `*<table>`, such as `*filter`. The lines up to `COMMIT` belong to the table.
- `:<chain> <policy>`, such as `:INPUT DROP`: the text declares the chain. The policy of a chain that the system does not have itself is `-`. Counters such as `[0:0]` can follow.
- `-A <chain> <rule>`: a rule, as `iptables` takes it.
- `COMMIT`, an empty line, or a comment that starts with `#`.

It works in this order:

1. `exec` of `["unshare", "-n", "sh", "-c", <script>, "iptables", <table>, <chain>, …]` with `readOnly: true` and the text as `stdin`. The script loads the rules in a new network namespace, which ends with the process, and prints each declared chain with `iptables -S`.
2. `exec` of `["sh", "-c", <script>, "iptables", <table>, <chain>, …]` with `readOnly: true` prints the same chains of the machine. An empty line stands for a chain that does not exist.
3. If the two outputs differ, `exec` of `["iptables-restore", "--noflush", "-w", "5"]` changes the machine. `stdin` is the text with a line `-F <chain>` behind the line of each declared chain.
4. With `path`, `file` writes the text.

- The declared chains have the rules of the text after that, in its order, and no others. A chain that the text does not declare stays as it is, such as those of Docker and fail2ban. That also holds for a chain that an earlier text declared.
- A rule can be written in any form that `iptables` takes. `--dport ssh` and `-m tcp --dport 22` are the same rule.
- All changes of one table happen at once. Connections that exist go on only if a rule accepts them.
- A wrong rule fails in the first call, also in a dry run, and nothing changes. The message has the number of the line.
- The new namespace has neither a name server nor the sets of `ipset`. So a rule with a host name or with a set fails.
- It also has only the chains of the text. So a rule that jumps to a chain of another program, such as `-j DOCKER`, fails. Docker and fail2ban put such jumps into `FORWARD` and `INPUT` themselves, and a text that declares one of these chains removes them until that program starts again. For Docker, declare `DOCKER-USER` and not `FORWARD`.
- The process needs the capabilities `CAP_NET_ADMIN` and `CAP_SYS_ADMIN`, as `root` has them. A container often has only the first one, and `unshare` fails there.
- Rules that cut off the connection of the run take effect, and the run fails ([sessions.md](sessions.md)). The file is written after the rules, so it still has the old ones then, and so does the machine after its next start.
- The operation does not install the service that loads the file, such as `netfilter-persistent` in Debian and `iptables` in Fedora.

Another line, a rule for a chain that the text does not declare in the same table, and a text that declares no chain are `RCL4005`.

| The machine | Result |
|---|---|
| Has these rules, and the file has the text if `path` is given | `success`, `changed: false` |
| Has other rules, or the file has another text | `success`, `changed: true` |
| Does not take a rule, or has no `iptables` or no `unshare` | `RCL5101` |

---

# 15. std/tls

This package keeps three files for one host on Linux. It uses OpenSSL 3, `sh`, GNU core utilities, `awk`, `grep`, and the account databases of the machine through `id` and `getent`. The user of the session must be able to read the inputs, change the permissions and write in the destination directory. Use directories that trusted users alone can change. Run one writer at a time for the three paths.

## 15.1. The files

All three operations take these arguments.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | Absolute path of the file |
| `mode` | `int` | `0o600` for the key, `0o644` otherwise | Permissions, either `0o600` or `0o640`. A request or certificate can also have `0o644` |
| `owner` | `string?` | Keep the owner | Name of the account |
| `group` | `string?` | Keep the group | Name of the group |

A new file has the owner and group of a file made by the session in the directory, unless the operation gives them. The names begin with a letter or underscore and contain letters, digits, underscores, dots or hyphens, all in ASCII. Paths are distinct, absolute, and have no empty component, dot step, parent step, NUL or line break. The directory exists. A path crosses no symbolic link and an existing file is a regular file with one link. The file holds one PEM object.

- `tls.privateKey` makes a 4096-bit RSA key with public exponent 65537, without a passphrase. It checks an existing key and keeps it. It never replaces one, even when another run creates the file first. The key stays on the machine. Only paths and public settings may occur in arguments, reports and diagnostics.
- `tls.request` takes `key` (the path of the key, `string`) and `commonName` (one DNS name, `string`). Both are required. The name has at most 64 bytes. Its dot-separated labels have 1 to 63 ASCII letters, digits or hyphens and begin and end with a letter or digit. The name is both the common name of the subject and the only alternative name. The request has the public key of `key` and a signature that verifies with it.
- `tls.selfSigned` takes `key`, `request` (paths, `string`) and `days` (`int`, 1 to 36500), all required. The request must match the key. The certificate has the same subject, public key and alternative name, a subject key identifier and a valid self-signature. A new certificate is valid for `days` days. The operation keeps a valid certificate for the same name and key even as time passes or `days` changes. It fails on an expired certificate. It does not renew it.

A new request or certificate uses SHA-256. A change of name or a change to another matching input key replaces a well-formed request or certificate. A change of permissions alone leaves the contents in place.

## 15.2. Inspection and change

The operation calls `exec` with `readOnly: true`, `okCodes: [0, 1]`, `LC_ALL=C`, the comparison as standard input and these words in order.

1. `sh`, `-s`, `--`, `inspect`, and the operation name without `tls.`.
2. The path, the mode in decimal, the owner and the group. An omitted name is the empty string.
3. The key path, the request path, the common name and the number of days in decimal. A string that the operation does not take is empty, and days are zero when the operation does not take them.

The comparison exits with zero and answers `same` or `change` followed by a line break. It returns one for an inspection error. A missing key lets an inspection plan a new request. To inspect a certificate, both the key and request must already exist and match. A dry run makes only the inspection. It cannot issue a certificate from a planned request.

On `change`, a run calls `exec` with the same arguments and input except for `apply` in place of `inspect` and without `readOnly`. The command checks again, makes any new file in a private directory beside the destination, sets its attributes, installs it and checks the result. It answers `same` followed by a line break on success.

| The machine or input | Result |
|---|---|
| The contents and attributes agree | `success`, `changed: false` |
| A file or its attributes have to change | `success`, `changed: true` |
| Invalid path text, names, permissions or days | `RCL4005` |
| Inspection fails, finds an incompatible key or cannot give a definite answer | `RCL5006` |
| The change returns one or its result does not agree | `RCL5005` |
| A process returns another nonzero code | `RCL5101` |

---

# 16. std/compose

The package `std/compose` keeps projects of Docker Compose. It runs `docker compose` on the machine of the session, as the user of the session, and installs nothing. It needs Compose 2.29 or later, the first version whose progress is JSON. An older one refuses the option `--progress json` before it does anything, which is `RCL5101`.

Both operations take these arguments.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `directory` | `string` | Required. The primary argument | The absolute path of the project directory. Compose runs there, finds its file and the `.env` there, and reads the relative paths in the files from there |
| `files` | `list[string]` | The file of the directory with a usual name, or those in `COMPOSE_FILE` | The Compose files, as paths from the directory. A later one adds to an earlier one |
| `name` | `string?` | `COMPOSE_PROJECT_NAME`, then the name in the files, then that of the directory | The name of the project. Containers, networks and volumes belong to a project by this name |
| `profiles` | `list[string]` | `[]` | The profiles whose services belong to the project. Those in `COMPOSE_PROFILES` count too |
| `services` | `list[string]` | `[]`: all | The services to work on |
| `context` | `string?` | The current context of the user, and `DOCKER_HOST` | The Docker context, which names the engine |

A directory that is not an absolute path, and an empty text or one that starts with `-` in another argument, is `RCL4005`. So is a file that is an address, because Compose would fetch it from another machine: a text with `://`, one with `@` before a `:` in its first part, and one that starts with `github.com/`.

The operations read the Compose files on the machine and write none. A `file` before them keeps the files. The files decide what the engine may do, such as a mount of a directory of the host, so whoever can write them controls the engine.

The directory is always the project directory. If the first file is in a subdirectory, the `.env` beside that file does not count, and the name of the project is not that of the subdirectory. A project that somebody started there by hand needs its `name` to be found again.

Without `files`, both operations first call `fs.list` of `directory`. One entry must have the name `compose.yaml`, `compose.yml`, `docker-compose.yml` or `docker-compose.yaml`. Otherwise the operation fails with `RCL5201`. Compose alone would take the file of a directory above, which is another project. It still does so if the entry is a link to nothing. A project whose files have other names needs `files`, also if `COMPOSE_FILE` names them. A dry run does not fail for this, because a step before it can have left the file out. `compose.project` is planned then, and its `changed` is unknown.

`compose` stands for the words `docker`, then `--context <context>` if it is given, `compose --ansi never --progress json --project-directory <directory>`, `--file <file>` for each file and `--profile <profile>` for each profile. Every `exec` has the `workdir` `directory`, and this `env`:

| Variable | Value | Reason |
|---|---|---|
| `COMPOSE_STATUS_STDOUT` | `"0"` | With `"1"`, version 2 writes its progress to the standard output |
| `COMPOSE_PROJECT_NAME` | `name`, if it is given | With the option `--project-name`, `down` does not read the files and also removes what they do not describe |

Compose writes its progress to the standard error output, one JSON object in a line. The operations read the lines that start with `{`. An object is an event of the project if its `id` starts with `Container`, `Network`, `Volume`, `Secret` or `Config` and a space. The word of an event is its `status`; if this is `Working`, `Done` or `Warning`, it is its `text`. These words say that nothing changes: `Running`, `Healthy`, `Waiting`, `Exited`, `Error`, `Removing`, `Resource is still in use`, and those that start with `Skipped` or `No resource found to remove`. A removal ends with another word. Every other word is a change, also one that this document does not know. The progress of an image is no change: the container that gets a new image is. A service with a `provider` gives no such event.

## 16.1. compose.project

`compose.project` brings the containers of a project to the state that its files describe.

```rcl
import "std/compose" as compose

file "/srv/monitoring/compose.yaml":
    content: @embed("./compose.yaml")

compose.project "/srv/monitoring":
    removeOrphans: true
```

It has these arguments too.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `state` | `string` | `"present"` | `"present"`: the services run as the files describe them. `"absent"`: the services of the files have no containers, and the project has no networks |
| `pull` | `string?` | The files decide | `"always"`, `"missing"` or `"never"`: when Compose pulls the image of a service |
| `removeOrphans` | `bool` | `false` | `true`: containers of the project whose service the files no longer describe are removed. So are those of `docker compose run`, with `"present"` only the ended ones. `false`: they stay, whatever `COMPOSE_REMOVE_ORPHANS` says |

The operation creates and starts what is missing, starts what has stopped, and replaces a container whose description or image has changed. A replaced container loses the data that is not in a volume. Compose builds the image of a service with `build` if the engine does not have it. The operation removes no volume and no image, also with `"absent"`, and it does not change a volume whose description has changed. Compose does not compare the content of configs and secrets, so a container keeps the old one: `"absent"` and then `"present"` applies the new one. With `services` it works on these and on those that they depend on.

`"absent"` covers the services of every profile, so `profiles` has no effect with it. A container that stays, as an orphan does without `removeOrphans`, keeps its network. So does a container of another project in that network.

Another `state` or `pull` is `RCL4005`. So are `services` or `pull` with `"absent"`.

The calls of `host`, in this order, after `fs.list`:

1. With `"absent"`: `exec` of `compose --dry-run down` with `readOnly: true` and an empty `COMPOSE_PROJECT_NAME`. If Compose cannot read the files, the operation fails here with `RCL5101`. With a name, `down` would go on and remove everything that has the name.
2. In a dry run: `exec` of `compose --dry-run` with the action, with `readOnly: true` and a `timeout` of one minute.
3. In a run: `exec` of `compose` with the action. In a dry run the operation asks for this call if the preview announces a change or is not certain, and the dry run leaves it out.

The action is `up --detach`, then `--pull <pull>` if it is given, `--remove-orphans=<removeOrphans>`, `--` and the services. With `"absent"` it is `down --remove-orphans=<removeOrphans>`, and `compose` has `--profile *` in the place of the profiles. The default deadline is 30 minutes, because a first start can pull large images.

| The project | Result |
|---|---|
| Runs as the files describe it, apart from its volumes and the content of configs and secrets; or has nothing left to remove, with `"absent"` | `success`, `changed: false` |
| Something is created, started, replaced, stopped or removed | `success`, `changed: true` |
| Compose ends with an exit code other than 0, also after a part of the changes | `RCL5101`. The next run goes on from there |

A service that ends by itself, such as a migration, is started again by every run, so `changed` is `true` each time. The same holds for one that fails again and again. Keep a migration in a profile of its own to run it on request.

A dry run contacts the engine, and with a pull also the registry. It changes nothing. It reads the files as they are now: a change to a Compose file that a step before it left out is not in the preview.

| The preview | The operation in the dry run |
|---|---|
| Announces nothing | Performed, `changed: false` |
| Announces a change | Planned, `changed: true` |
| Announces a pull or a build | Planned, `changed` is unknown: the preview does not know whether the image is newer, and Compose announces a replacement then that a run often does not make |
| Has not ended after a minute | Planned, `changed` is unknown. Before version 5.6, the preview never ends for a service that waits for `service_completed_successfully` |
| Fails and announced a change | Planned, `changed: true`: a service that waits for a stopped one to become healthy makes the preview fail |
| Fails otherwise | `RCL5101`. After a step that the dry run left out, the operation is planned and `changed` is unknown ([dry-run.md](dry-run.md), section 6) |

The preview of Compose does not notice that an image or an external volume is missing.

A failure shows the standard error output of Compose. It names the containers and holds the message of the engine, and an error in a file can show the value of a variable from `.env`. With `sensitive: true` nothing of it is shown.

## 16.2. compose.restart

`compose.restart` restarts the containers of a project, or those of `services`. It does not read a changed Compose file: `compose.project` replaces a container for it. A handler can use it for a service that reads its configuration only at its start.

```rcl
import "std/compose" as compose

handler reload:
    compose.restart "/srv/monitoring":
        services: ["prometheus"]

file "/srv/monitoring/prometheus.yml":
    content: @embed("./prometheus.yml")
    notify: reload
```

After `fs.list`, the call of `host` is `exec` of `compose restart --` and the services. It also starts a container that has stopped or ended. `changed` is `false` if it restarts nothing, and otherwise `true`. An exit code other than 0 is `RCL5101`. A dry run leaves the call out, with `changed: true`.
