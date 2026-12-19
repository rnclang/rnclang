# AGENTS.md

This repository is the specification of Runcil. The `runcil` command in
[rnclang/runcil](https://github.com/rnclang/runcil) implements it. These are the rules for every
change, for people and for coding agents.

## Where work happens

Work on a branch that starts at `origin/master`, in a linked worktree when
several changes are in progress. Do not touch changes that are not yours.
`master` accepts only squash merges of pull requests.

## Before the change

1. Every pull request closes at least one existing issue. Open an issue before
   a change that alters the language.
2. Make the smallest complete change.

## The language

- The specification decides. An implementation that has to differ proposes a
  change here first.
- The specification does not depend on an implementation language. Rules,
  grammar, diagnostic codes, contracts, and conformance cases are text and data
  that an implementation in any language can use.
- The code and the position of a diagnostic are part of the language. The text
  of the message is not.
- A change of a rule comes with the conformance cases that show it.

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
