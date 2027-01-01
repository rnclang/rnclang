# AGENTS.md

This repository is the specification of Runcil. The `runcil` command in
[rnclang/runcil](https://github.com/rnclang/runcil) implements it. These are the rules for every
change, for people and for coding agents.

## Where work happens

Work on a branch that starts at `origin/master`, in a linked worktree when
several changes are in progress. Do not touch changes that are not yours.
`master` accepts only squash merges of pull requests.

## Before the change

Read and apply [Runcil design principles](API_DESIGN.md) before planning,
implementing, or reviewing any change. That document is part of these
instructions. Treat violations as blocking review findings.

1. Every pull request closes at least one existing issue. Open an issue before
   a change that alters the language.
2. Make the smallest complete change.

## The language

- The specification decides. An implementation that has to differ proposes a
  change here first.
- The specification does not depend on an implementation language. Rules,
  grammar, diagnostic codes, contracts, and conformance cases are text and data
  that an implementation in any language can use.
- Nothing outside `design/` names an implementation language. Files in
  `spec/`, `std/` and `conformance/` name no language, compiler, linker or
  package manager of an implementation; `tools/check_words.py` searches them
  in CI. The documents in `design/` are the only place where the
  implementation is discussed.
- The code and the position of a diagnostic are part of the language. The text
  of the message is not.
- A change of a rule comes with the conformance cases that show it.

## Checks

CI runs the scripts in `tools/` on every pull request. Run them before you
push:

```sh
python3 -m pip install --requirement tools/requirements.txt
python3 -m pip install --only-binary=:all: --requirement tools/demo/requirements.txt
python3 tools/demo/test_demo.py
python3 tools/check_links.py
python3 tools/check_yaml.py --self-test
python3 tools/check_yaml.py
python3 tools/check_words.py
python3 tools/check_diagnostics.py
python3 tools/ebnf_check.py
python3 tools/ebnf_check.py --self-test
python3 tools/check_examples.py --self-test
python3 tools/grammar_review.py
python3 tools/grammar_corpus.py --self-test
python3 tools/grammar_corpus.py
python3 tools/grammar_exhaustive.py --self-test
python3 tools/grammar_mutation.py --self-test
python3 tools/grammar_conflicts.py --self-test
python3 tools/grammar_conflicts.py
python3 tools/grammar_study.py --self-test
python3 tools/grammar_study.py
python3 tools/grammar_study.py --study design/new-construction
python3 tools/grammar_study.py --study design/typed-records
python3 tools/grammar_study.py --study design/tags
python3 tools/check_cases.py
python3 tools/check_syntax.py --self-test
python3 tools/check_projects.py --self-test
python3 tools/check_reports.py --self-test
python3 tools/check_arguments.py --self-test
python3 tools/check_evaluation.py --self-test
python3 tools/check_contracts.py
python3 tools/check_apt_refresh.py
python3 tools/port.py --godexer ../godexer --check
```

- `check_links.py`: every relative link of a Markdown file names a file that
  exists, and every anchor names a heading of its file.
- `check_yaml.py`: every YAML file parses, and no mapping has a key twice.
  The checker reads the Boolean spellings of YAML 1.2. The words `yes`,
  `no`, `on` and `off` are strings even without quotes.
- `check_words.py`: `spec/`, `std/` and `conformance/` name no
  implementation.
- `check_diagnostics.py`: every code of `spec/diagnostics.yaml` has a name, a
  title and a position, in a range that the file names. Every code that a
  Markdown file of `spec/`, `std/` or `conformance/` names is in the file,
  and every code of the file is named by such a document.
- `ebnf_check.py`: every name that `spec/grammar.ebnf` uses is defined, every
  production is used, every reachable production can derive finite input,
  no repetition has a nullable operand, and recursion consumes input before
  returning to a rule. `--self-test` exercises productivity, nullable bases,
  exclusions, repetitions, and same-span recursion.
- `check_examples.py` reads the blocks for both the grammar and case checks.
  Every `rcl file` block and every Runcil block in the root README must
  parse. Run `python3 tools/check_examples.py --runcil PATH` to check the
  formatting of every Runcil block in `spec/` and `examples/` and the
  meaning of each `rcl file`. Only plain fragments can have an expected
  formatting difference or error. Record the path, reason, SHA-256 of
  the extracted UTF-8 source and expected result in
  `tools/example_formats.json`. Use `reformat` for input before formatting
  or list each diagnostic position and code in order. The self-test
  checks the list against the documents without invoking the CLI.
- `grammar_review.py`: no valid case source or fenced `rcl` block has two
  parses by `spec/grammar.ebnf`, and every valid case source of this part has
  one (`spec/language.md`, appendix A). Every rejected syntax case is listed
  in `tools/negative_syntax_stages.json`; the review checks its rejection
  stage, the position of every rejection by the scanner, the grammar or a
  source-space rule, the code of a rejection by the grammar, and implemented
  postparse diagnostics. A position that the review cannot compute carries a
  deferred reason. The marked grammar roots are exercised at their input
  layers with `tools/grammar_root_cases.json`, which also gives the number
  of words of some command lines; root and insertion counts and
  gaps appear in CI. It reports deferred postparse checks and positions
  separately. `--verbose` lists the sources that need not parse and do not.
- `grammar_corpus.py`: derives short inputs from `spec/grammar.ebnf`,
  for the roots `File` and `Expr`: every lowered rule in its shortest
  context, every rule inside each place of every rule, and every word and
  spelling of a token. The negative inputs leave out one symbol of a rule
  or put an excluded word in place of an identifier. It renders each input
  as text, scans it again, and reviews it with the rules of
  `grammar_review.py`. It fails on a derived input with two readings or
  one that the review rejects, and shows the reduced
  input, both readings and a command that replays it. Text that is no
  valid source for a reason outside the grammar, such as an empty indented
  block, is generator output and does not fail. The order, the limits and
  the result are deterministic. The texts of the inputs and their
  reference results, with the shape of each reading, are committed as
  `conformance/grammar/corpus.json` for the tests of a compiler
  (`conformance/README.md`). After a change of the grammar or of the
  tools, `--write` writes the file again; the run fails when the file is
  not what the grammar gives. `--report` writes the coverage of every
  alternative and the truncated inputs as Markdown, which CI keeps. The
  script documents its profile. It never runs an input. `--self-test`
  checks the repeatability, the order of the committed file, a stale
  file, reference results, an injected ambiguity, a rejection, generator
  output and the limits.
- `grammar_conflicts.py`: an advisory report of the choices that one
  token of lookahead cannot make: FIRST/FIRST and FIRST/FOLLOW overlaps of
  every alternative, option and repetition, and the conflicts of a canonical
  LR(1) automaton, for the roots `File` and `Expr`. Each conflict names the
  productions of `spec/grammar.ebnf` that hold it, its lookahead and an
  example; it is ambiguous only if `grammar_review.py` reads the example
  twice. The script documents its token model and its approximations.
  Conflicts do not fail; an analysis that fails or is incomplete does.
  `--markdown` and `--json` write the report, which CI shows in the summary
  of its job. `--self-test` checks an ambiguous grammar, two unambiguous
  grammars with conflicts, and a grammar without one.
- `grammar_study.py`: the fixtures of a grammar study: of
  `design/grammar-study.md`, with `--study design/new-construction` of
  `design/new-construction.md`, with `--study design/typed-records` of
  `design/typed-records.md`, and with `--study design/tags` of
  `design/tags.md`. Every fact of the file `study.yaml` of the
  study has its stated number of readings by
  `spec/grammar.ebnf`; a fact that changes means that a conclusion of the
  study has to be read again, and the fact is updated with the change.
  While the grammar is the one that the study pinned, every candidate and
  probe of the file applies to it, keeps the structure rules and gives its
  witnesses their stated readings, and `report.md` is what the script
  writes from `results.json`. After a change of the grammar the script
  says that it skips the experiments. `--measure` repeats the
  measurements at the pinned revision; the script documents its options.
  `--self-test` checks the application of a change and the check of the
  study file.
- `check_syntax.py --runcil PATH` sends every source in `conformance/syntax/`
  to the built command with `fmt -`. It checks the first error or the
  canonical text and a second format. It runs no scenario. CI runs
  `--self-test` without a CLI. The release pin belongs to
  [#36](https://github.com/rnclang/rnclang/issues/36).
- `check_projects.py --runcil PATH` checks the status and the first
  diagnostic of each ordinary project in `conformance/check/`. It uses
  a fresh offline project and the target of the case, or Linux amd64
  for a target-independent case. Cases that inject a profile, tool
  version, contract or standard package require the implementation
  harness. The command reports their count separately.
  By default every checked case must match. To compare a particular
  build with its own list, add `--expected-failures FILE` with that
  build's `conformance/expected-failures.txt`. Only the listed package
  cases can return `RCL2104` at the import in `main.rcl` at `1:8`.
  An unexpected pass, a removed case or a different diagnostic fails
  the check.
  The same command checks lint cases with and without `--deny`. It
  compares the exit status, ordered advice and the first source error.
  Cases with synthetic reports or injected contracts need the harness.
  CI runs `--self-test` without a CLI.
- `check_reports.py --runcil PATH` checks the `doc`, `history` and `convert` cases.
  It reads synthetic records and runs each documentation case in two
  temporary projects. It checks the output bytes, the document fields
  and that the project files stayed intact. It compares converter reports
  and import diagnostics and checks the generated files with
  `check --os=linux` and `fmt --check`. It runs no scenario.
  With a full installation, add `--with-tests` to build and run the
  template tests of trusted projects offline. The check compares all
  failures by file, position and name, in any order. It also checks
  the status and the first diagnostic of a source error. CI runs
  `--self-test` without a CLI.
- `check_arguments.py --runcil PATH` runs the `tool` cases from source and
  as compiled programs. Use a trusted full CLI and trusted cases on a
  disposable machine with no network access. The script runs scenarios.
  Offline mode stops downloads of toolchain parts only. The command
  checks argument values, descriptions and diagnostics. It reports a
  required session that prevents a build separately. CI runs only
  `--self-test`.
- `check_evaluation.py --runcil PATH` runs the `evaluate` cases for the
  current host. Use a trusted full CLI and trusted cases on a disposable
  machine without a network. The script runs scenarios. A temporary
  caller imports the original file to read its typed output from the
  event stream. It passes bytes, datetimes and durations to arguments
  of type `any` and to lists and maps of those values. Only the original
  module applies defaults. The checker compares the types at the call,
  accepts both integer encodings and checks the output. It runs cases
  without output and ordinary error cases directly.
  It checks the exit status, error code and source position. Other
  targets get a separate count. CI runs only `--self-test`.
- `check_cases.py`: every case of `conformance/` has the keys of its stage,
  a unique name, and errors with a known code and a position. In every stage
  but `syntax`, a token or an insertion starts at the position of an expected
  error and of its `frames`. Three kinds of positions are exceptions: that
  of `RCL2501` and `RCL2502` is a character of a command line, that in a file
  that is no source, such as an inventory, is a character that is no space,
  and that of a syntax error (`RCL1xxx`) is not checked.
  A list that a
  scenario of a run or evaluate case publishes without a written type has
  elements with a common type (`spec/language.md`, section 4.11).
  `case_outputs.py` types the elements; an element that it cannot type needs
  a written type too, such as `output: list[any] = [...]`.
  In these cases and in the check cases that are accepted, a field read or
  an index on a value that can be null, such as `conf.error.code`, has a
  test before it (`spec/language.md`, sections 5.7 and 8.7), such as
  `conf.error.code if conf.failed else ""`. Such a value alone is no operand
  of `or` and no guard either: `when: conf.changed == true`, not
  `when: conf.changed`. The modules of `std/` follow both rules.
  Values use the markers of `spec/values.md`, section 16, and bytes are
  `{$bytes: ...}` with canonical base64, never a YAML binary value or a
  string where the type is `bytes` (`conformance/README.md`, section
  "Files"). An argument whose type is a map is `{$map: ...}`, never a
  record: the script reads the types of parameters in the sources, and those
  of operations and records in the contracts.
  No `rcl` example of `spec/` or `design/` and no case declares a parameter
  whose option is an option of a program (`spec/tool.md`), such as `limit`
  or `version`, but a case that expects `RCL2210`.
  Every source of a case that has no error of the syntax has a parse by
  `spec/grammar.ebnf`. No such source, no `rcl` example of a document and no
  module of `std/` declares a name that is a word of `VarWord` or a reserved
  word, such as `exec "true" as present` (`RCL1205`, `spec/language.md`,
  section 33.15).
- `check_contracts.py`: every contract file and every profile validates
  against its JSON Schema, and names only arguments, interfaces, session
  types and operations that exist. A session type names the profile of its
  sessions with an argument that it has and profiles of `spec/profiles/`.
  The default of a field and of an argument is in the notation of
  `spec/values.md`, section 16: an empty map is `{$map: {}}`, not `{}`.
  The example project of `project.md` and the example record of `tool.md`
  validate against their schemas.
- `check_apt_refresh.py` runs the index transaction on Linux in a temporary
  directory. A stand-in client checks the lock, index files, record validation,
  retry and reuse. Where `apt-get` is available, the test also updates a local
  `file:` archive and removes the last source. It uses private APT configuration,
  lists and state without network access.
- `port.py --check`: the files that were moved from the GDX specification are
  what the script writes. `spec/diagnostics.yaml` keeps only the codes that
  the documents name, so a document that names a code for the first time
  needs a new run of the script. It needs a checkout of
  [godexer](https://github.com/go-extras/godexer); CI takes the commit that
  `port.py --commit` prints.

### Checks by label

Some checks of the grammar take too long for every pull request. They run
every night on `master` and on a pull request that has their label. Adding
the label starts them, a new commit or a reopen starts them again while the
label is on, and removing the label stops the runs that would follow.

- `ci-grammar-exhaustive`: `grammar_exhaustive.py` reviews every input of a
  bounded domain in the way of `grammar_corpus.py`: `File` with at most 9
  tokens and `Expr` with at most 6, about two million inputs in eight
  shards. The script documents the domain, its alphabet and its order. A
  shard that reaches its time limit or is canceled, and a shard without a
  result, make the search incomplete. Run it locally with
  `python3 tools/grammar_exhaustive.py`, or one shard with `--shard 0/8`;
  `--replay N` reviews the input with the index `N` again, and
  `--self-test` checks small grammars with known counts and an ambiguity
  that the fast corpus does not find.
- `ci-grammar-mutation`: `grammar_mutation.py` changes the grammar in
  memory, one mutation at a time, and runs the structure check, the corpus
  of the unchanged grammar and the review of `grammar_review.py` against
  each mutant: about two thousand mutants of optionality, repetition,
  alternatives, punctuation, word exclusions and the old command line, in
  eight shards. A mutant is detected, surviving, invalid (it fails the
  structure check or crashes a check, which is no detection), timed out,
  or equivalent (listed in the script with its reason). The score is
  detected / (detected + surviving). A missed control mutant fails the
  run; a shard that is incomplete makes the run incomplete. The report
  lists every surviving mutant with its diff and a replay command. Run it
  locally with `python3 tools/grammar_mutation.py`, one shard with
  `--shard 0/8`, or some mutants with `--only ID...`; `--list` prints the
  ids.

## Moved files

Some files are moved from the GDX specification by `tools/port.py`. Their
first line says so. Change such a file through the script: a replacement in
the function of the file, or a rename for all of them. Then run the script
and commit its output with the script.

## Text

Use plain American English in code, comments, documentation, issues, and pull
requests: short sentences, concrete nouns, active voice. Update the
documentation in the same change when behavior changes.

## Pull request descriptions

Use [the template](.github/pull_request_template.md), keep its headings, and
start with `Summary`. Describe the complete difference to `master`. Say which
checks passed, failed, or did not run.

### Before and after diagram

Every pull request has a simple fenced Mermaid diagram in `Expected outcome`
with the parts `Before` and `After (with this PR)`, showing the same scenario.
For internal changes, show what changes for a contributor.
