# Design

These documents record the design decisions of Runcil and the plan of work for
its three repositories. They are not normative: the specification in `spec/`
decides. A design document names Rust and LLVM where the implementation needs
them; the specification never does.

| Document | Subject |
|---|---|
| [spec-review.md](spec-review.md) | Review of GDX Draft 3, and what changes for Runcil |
| [sugar.md](sugar.md) | Short forms that make scenarios less verbose |
| [architecture.md](architecture.md) | The `runcil` command: `run`, `build`, targets, the LLVM toolchain, the formatter and the linter |
| [runtime.md](runtime.md) | The runtime: machines, processes, files, SSH, network, progress |
| [backends.md](backends.md) | Other target languages (phase 2) |
| [ansible-coverage.md](ansible-coverage.md) | The fundamental use cases of Ansible in Runcil |
| [ansible.md](ansible.md) | Migration from Ansible: modules of collections as operations, and `runcil convert` |
| [ansible-direct.md](ansible-direct.md) | Playbooks and roles without conversion: how the compiler reads them at build time (#411) |
| [jinja2.md](jinja2.md) | The Jinja2 of playbooks and roles: translated at build time, with the measurements of 2112 public templates (#446) |
| [template-values.md](template-values.md) | Values in text templates: escaping, line feeds, JSON and YAML (#445) |
| [managed-things.md](managed-things.md) | What an operation manages on a machine: kind and key in the contract and in the events (#477) |
| [static-resources.md](static-resources.md) | Files of the project in a program: an audit of the block `resources`, and the decision for `@embed` (#468) |
| [declared-annotations.md](declared-annotations.md) | Annotations that a scenario declares: what was measured, other languages, and a recommendation for each level (#513) |
| [handlers-of-a-module.md](handlers-of-a-module.md) | Handlers of a module that run at the end of its caller: the property `deferHandlers`, its rules and other forms (#518) |
| [handler-order.md](handler-order.md) | When handlers run over groups and modules, and in which order: what a run does today, other forms, and a recommendation (#525) |
| [shared-limits.md](shared-limits.md) | One limit for a step of many iterations: what a run does today, the forms, and a recommendation (#633) |
| [group-retries.md](group-retries.md) | Trying a group or a module again after selected failures: what works today, the missing part, and the handlers of a failed try (#634) |
| [answers.md](answers.md) | Terminal prompts, SSH disconnects and the visibility of secret replies (#526) |
| [library.md](library.md) | A scenario as a library with a C interface: the decisions and a trial (#450) |
| [extensions.md](extensions.md) | Packages and extensions beyond the core |
| [grammar-study.md](grammar-study.md) | Which rules of the grammar can become simpler, with the experiments in [grammar-study/](grammar-study/study.yaml) |
| [new-construction.md](new-construction.md) | Typed construction with the word `new` (#262), with the experiments in [new-construction/](new-construction/study.yaml). [typed-records.md](typed-records.md) replaced the form |
| [typed-records.md](typed-records.md) | Typed records without a word, braces over several lines, the reserved words and lint directives before an element (#282), with the experiments in [typed-records/](typed-records/study.yaml) |
| [plan.md](plan.md) | Milestones and the issues of the three repositories |
| [issues.yaml](issues.yaml) | The same issues as data |
