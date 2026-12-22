# The standard packages of Runcil

This document is normative. It belongs to [language.md](language.md), language version 1.

It defines the operations of the standard packages: what they do, the calls of the interface `host` that they make, what their results hold and how they fail. Each package is a directory of [std/](../std/README.md) with a manifest and modules, and each of its operations is a module ([language.md](language.md), section 13.16). A scenario imports a package by its name and invokes its operations behind the alias:

```rcl
import "std/apt" as apt

apt.repository "https://download.docker.com/linux/ubuntu":
    name: "docker"
    suite: "noble"
    components: ["stable"]
```

These rules hold for every operation of this document:

- The checker binds the arguments by the parameters of the module. The operation tests their values when it runs, before its first call of `host`, and fails with the code that its section names. Such a failure has the position of the invocation.
- The operations write with `file` ([operations.md](operations.md), section 4.2). `file` writes only what differs, so `changed` is the aggregate of the `changed` of the `file` operations. A dry run compares and writes nothing, and reports the diffs ([dry-run.md](dry-run.md), section 9.1).
- A call of `host` that fails fails the operation with its code. A directory of a path that does not exist is `RCL5201`.
- An operation has no output.

---

# 1. std/apt

The package `std/apt` adds repositories of APT and their keys. It does not refresh the index of the packages: `package` with `refresh: true` does.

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
| `name` | `string?` | The host of the URL | The name of the files |
| `suite` | `string` | Required | The suite, such as the code name of a release |
| `components` | `list[string]` | `["main"]` | The components of the suite |
| `key` | `any` | No key | The key: an armored key as a `string`, or a binary key as `bytes` |
| `arch` | `string?` | Every architecture of the machine | The architecture, such as `amd64` |

The host of the URL is the text after `://` up to the first `/`, `:`, `?` or `#`. The name is a file name: a letter or a digit, then letters, digits, `.`, `_` and `-`.

The operation fails with `RCL4005` if:

- `name` is not given and the URL has no host, or the name is not a file name.
- `url`, `suite` or an element of `components` is empty or holds white space, or `arch` holds another character than a lowercase letter, a digit and `-`.
- `key` is neither a `string` nor `bytes`.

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
| `key` | `any` | Required | The key: an armored key as a `string`, or a binary key as `bytes` |

The operation fails with `RCL4005` if the name is not a file name (section 1.1), or if `key` is neither a `string` nor `bytes`.

The call of `host` is `file` with the mode `0o644`: of `/etc/apt/keyrings/<name>.asc` with a `string`, and of `/etc/apt/keyrings/<name>.gpg` with `bytes`. APT reads a file that ends in `.asc` as an armored key and one that ends in `.gpg` as a binary key. The directory `/etc/apt/keyrings` exists on current releases of Debian and Ubuntu; on an older one a `directory` step creates it first.

| The file | Result |
|---|---|
| Has this content and the mode `0o644` | `success`, `changed: false` |
| Does not exist, or has other content or another mode | `success`, `changed: true` |
| A value is not valid | `RCL4005` |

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
