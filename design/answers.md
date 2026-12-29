# Can a scenario answer a program on a terminal?

[Issue #526](https://github.com/rnclang/rnclang/issues/526) proposes an
`answers` argument for `exec` and `sh`. **Owner direction, December 27, 2026.** Continue studying
a full mode, including SSH and secret answers. Leave the language unchanged
during the study.

A terminal shows what a program wrote. It gives no indication of which
question will consume the next line of input. A reply sent to the wrong
question can authorize a different change. The experiments below separate
three questions. Can the engine recognize the prompt? Can it tell what
happened after a disconnect? Which outputs can remain public?

Use the program's unattended mode when it has one. A program that accepts
a complete document can take it on `stdin`. For a decision that belongs to
a person, ask with `prompt` or `prompt.secret` before starting the process.
Neither operation can answer a child that opens its own terminal.

## 1. The proposed behavior

Suppose an installer prints `Continue? ` and waits for a line. The proposal
would give it a private terminal and write `y` followed by a line feed when
that question appears. With a different question the step should say what
went wrong and stop. An answer must never appear in a public record if it
holds a secret.

Today [operations.md](../spec/operations.md), sections 3.2 and 3.3, gives the
process a finite input and two separate output streams. A read past the data
gets end of file. A process with a terminal can wait for more input even if
the scenario has no more answers. Opening a terminal changes the behavior
of existing programs, including those that choose their output format by
testing for one. It would have to be an explicit choice.

## 2. What other tools promise

| Tool | What triggers a reply | Consequence for a scenario |
|---|---|---|
| [Ansible expect](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/expect_module.html) | Each key is a regular expression. A string repeats on each match. A list gives successive replies. | A retry prompt can receive the same answer again. A literal key and a single reply would change the meaning of a playbook. |
| [Expect](https://manpages.debian.org/bookworm/expect/expect.1.en.html) | A script can match globs, literal strings or regular expressions. It can branch on end of file and timeout. | The script author controls the state of the conversation. Even an exact string can match part of the output. Continuing can restart the timer. |
| [Fabric](https://docs.fabfile.org/en/stable/getting-started.html) and [Invoke](https://docs.pyinvoke.org/en/stable/api/watchers.html) | A responder watches output for a pattern. A failing responder also watches for a rejection. | The author needs to recognize the failure message too. It can change with the locale. |
| [Terraform provisioners](https://developer.hashicorp.com/terraform/language/block/resource) | The author supplies a command or scripts. The provisioner has no table of questions. | Any conversation belongs to the invoked program. |

Ansible turns echo off by default. [Pexpect describes a race](https://pexpect.readthedocs.io/en/stable/commonissues.html)
when the program prints a question before disabling echo. A delay can narrow
the window. No delay establishes which read will consume the answer.

## 3. Observations

Run `python3 design/answers/probe.py` from the repository root. The
[probe](answers/probe.py) uses a private pseudoterminal and the public word
`blue`. It controls both ends so the order of writes and reads is repeatable.
It needs no privileges, account, network or installer. The following results
come from macOS on arm64.

| Trial | Observation |
|---|---|
| Write `Continue? ` in two pieces, splitting at every internal byte boundary | All 9 splits gave the same question when the reader accumulated the pieces. |
| Write the same bytes, pause for 50 ms, then finish the progress line and ask `Color? ` | The reply sent during the pause was still queued. The read for `Color? ` got it. |
| Start with echo off and let the program enable it before the question | The reply appeared on the output side even though the program never printed it. |
| Enable newline expansion and set DEL as the erase character in canonical mode | The program wrote LF and the observer read CRLF. The observer sent `ab`, DEL, `c` and LF. The program read `ac` and LF. |

The two conversations share the entire visible prefix, including the pause.

```text
time       installer A                  installer B
0          Continue?                    Continue?
50 ms      waiting for input            still computing
           reply goes to A              reply waits in the input queue
later      reads the reply              Checking files.
                                        Color?     reads the queued reply
```

A longer pause in B defeats a longer timer. Waiting for a line end misses A.
Waiting for the process to exit also misses A. A program can print an ordinary
progress line without a newline and then work for minutes. Silence alone
cannot justify an error about a missing answer.

An earlier [Linux experiment](https://github.com/rnclang/runcil/actions/runs/52138986316)
also looked at how programs wait. In the Ubuntu 24.04 observations a shell
blocked in a read, a parent of a pipeline waited for a child, and a client
relaying a remote terminal waited in a poll. Inspecting one process would
miss some of these cases. The shell that printed a question and then
disabled echo echoed 30 of 30 immediate replies and 0 of 30 replies delayed
by 50 ms. Those counts describe that run. They give no timing guarantee.

## 4. What a full mode must decide

Consider an installer with no unattended mode. Its author would need to
know how the following choices affect a run.

- **Matching.** A literal on the current unfinished line is easier to audit
  than a regular expression. Match a complete candidate across reads, with
  a bounded buffer and a defined treatment of carriage returns. Reject
  ambiguous keys. Waiting for the longest key in a map still fails when a
  longer question arrives in a later write. Even one exact key has the
  problem in section 3.
- **Order.** An ordered list of expected questions could put an upper bound
  on replies. A map gives no order. A repeated question can mean rejection
  or a second item with the same prompt. Stop on an unexpected repeat.
  A translation, color sequence or changed prompt should never trigger a
  guessed answer. An unmatched prompt may only become apparent at the
  operation deadline. An unused reply at exit proves nothing about success.
- **Terminal.** A proposed line mode would have to fix the window size,
  `TERM`, initial echo and newline processing. For example, 80 columns by
  24 rows and `TERM=dumb` still allow the program to wrap text or change its
  terminal settings. A full-screen interface needs a different model.
  Attaching both outputs and the controlling terminal to one device loses
  their origin. Putting the transcript in `stdout`, leaving `stderr` empty
  and deriving `text` from the transcript would also change conditions
  such as `changedWhen`. Removing carriage returns could change real data.
- **Visibility.** Even an initial ban on echo cannot protect a reply.
  [secrets.md](../spec/secrets.md), sections 3 and 7, permits an author
  to release process output with `sensitive: false`. A mode promising
  private replies would have to reject that override and protect the
  entire transcript from the start, including live output, diagnostics,
  events, history and telemetry. A failure could identify the step and
  question number but could not quote a private prompt. This still leaves
  the risk of sending the answer to the wrong reader.

## 5. Constraints on execution

The following are constraints on a future proposal. No rule changes here.

| Area | Constraint |
|---|---|
| Contracts and plan | An explicit argument would exclude `stdin`. Define it in the [core contracts](../spec/contracts/core.yaml) for both forms and lower `sh` to the same `exec` plan. A runtime without the capability must reject it before running anything. The [plan of work](plan.md) has no new dependency. |
| Planning and retries | A reply can approve a change. Exclude `readOnly`, `exec.read` and `probe`. Keep the path checks of `creates` and `removes` in a dry run and send nothing. A reply must never be replayed automatically after an uncertain result, even if a path guard would normally allow another try. This would require an explicit exception in [execution.md](../spec/execution.md), section 3.2. |
| Deadline and cancellation | Bound the whole conversation. Output and matches cannot reset the deadline. End the process and close the terminal on timeout or cancellation. Keep the failure and unknown outcome of operations.md, section 3.5, even if the program then exits successfully. |
| Sessions | Keep SSH login and the `sudo` session's own input separate from the child. A server may refuse a terminal. Falling back to a pipe could change the command's behavior. |
| Connection loss | The output offset of a kept process cannot tell whether it consumed a reply. Exclude these processes from [sessions.md](../spec/sessions.md), section 5.4, as for `stdin`. Loss after dispatch can give `RCL5304` with an unknown outcome. Never send a queued reply on a fresh channel. |
| Conversion | Keep reporting `ansible.builtin.expect` for manual review. Translating its patterns to literals, dropping repeated answers or substituting a single input stream could change what the program does. |

## 6. Where a terminal can live

The most tempting SSH change is to request a terminal on the existing
command channel. That would put the terminal in front of the wrong program.

In [the runtime at 9710d2e](https://github.com/rnclang/runtime/tree/9710d2e3772e8ad49ff08b80e3c05af1493a5547/crates/rcl-rt/src),
`host/ssh/channel.rs` opens a session channel, requests execution, waits
for the reply and feeds input until EOF. The command starts a shell.
`host/posix/mod.rs` sends a marker, the script and the program input through
that same input stream. The shell reads the first two parts and leaves the
rest for the program. `host/posix/call.rs` recognizes control messages on
the output streams. A session through `sudo` also needs its own setup.

A terminal around that shell could echo the script, edit its input and mix
control messages with program output. Section 3 demonstrates both byte
changes on a real terminal. The
[terminal settings](https://man7.org/linux/man-pages/man3/termios.3.html)
belong to the device and can change during the call. A fixed delay, an
initial request to disable echo and a special marker cannot protect
arbitrary script bytes from line processing.

| Placement | What it preserves | What it costs |
|---|---|---|
| A local terminal around the child | The parent can set terminal properties, own the child group, and keep the original input and event streams outside it. | It still cannot identify the intended reader by prompt text. A terminal local to the engine cannot supply a controlling terminal to a remote process. |
| A dedicated SSH terminal for the command | A remote program can open its terminal. The server can decline the request, for example through [PermitTTY](https://man.openbsd.org/sshd_config#PermitTTY). | It needs a separate way to pass arguments, environment and setup without exposing them to the terminal or changing the command line. The existing transport does not provide that split. |
| A supervisor next to the child | The control stream stays outside the terminal. The supervisor can allocate a terminal after setup and distinguish a reply it accepted from one it never received. | A supervisor needs support on the target. [sessions.md](../spec/sessions.md), section 5.3, cannot assume an extra executable. A receipt still cannot prove which read consumed the line. |

For a further experiment, put the terminal **inside** the target session,
after the login, elevation and setup have succeeded. Keep the controller
and the conversation on separate streams. Start matching only after an
explicit child-start signal on the control stream. Discard login banners
and setup output for matching. No rule for a child may answer a question
from SSH or `sudo`. Fail before starting if the target cannot make that
separation. The open question is how to provide it on a machine with just
the programs of section 5.3.

## 7. A channel can close without a result

[ssh.rs](answers/ssh.rs) runs a client and a test server over an in-memory
byte stream using the runtime's locked `russh` 0.67.1. The client pins the
test server's ephemeral public key. Both ends run in one process. The server
checks the terminal request and simulates a command by sending messages.
It opens no network socket and starts no real command or terminal.

The client requests a reply to each of `pty-req` and `exec` in sequence.
The test requests `dumb`, 80 by 24, echo and newline expansion off. The
server verifies those settings reached it. In answer trials it sends
`Col` and `or? ` separately. The reply is the public word `blue` and a line
feed. The server counts complete replies. The client publishes the outcome
only. These are measurements of the test protocol and proposed decisions
by the client.

| Trial | Exec requests received | Replies received | Client decision |
|---|---:|---:|---|
| Terminal refused | 0 | 0 | Not started |
| Command refused | 1 | 0 | Not started |
| Channel closes before command confirmation | 1 | 0 | Unknown |
| Channel closes after the reply, no status | 1 | 1 | Unknown |
| Server disconnects after the reply, no status | 1 | 1 | Unknown |
| Same question again | 1 | 1 | Stop on repeat |
| Program prints the reply in two pieces, EOF then status 0 | 1 | 1 | Exited with 0 |
| No question, EOF then status 0 | 1 | 0 | Exited with 0 |

An accepted terminal request says nothing about whether a command started.
An accepted command request says nothing about what the command read.
[RFC 4254](https://www.rfc-editor.org/rfc/rfc4254.html#section-6.10)
recommends sending the exit status. A peer can close without sending it.
EOF can precede status. The receiver should stop writing at EOF and
continue collecting the result. A transport write, window adjustment or
output offset gives no receipt for the application's read.

To repeat the experiment, set `spec` to the absolute path of this checkout
and use a disposable checkout of rnclang/runtime at
`9710d2e3772e8ad49ff08b80e3c05af1493a5547`. From its root run

```sh
cp "$spec/design/answers/ssh.rs" crates/rcl-rt/tests/answers.rs
cargo test --locked -p rcl-rt --test answers -- --nocapture
```

The test uses the runtime's existing dependencies. Its five-second limit
per trial bounds the experiment. This is separate from the proposed
operation deadline.

## 8. Which outputs must be private?

[visibility.py](answers/visibility.py) exercises the actual `runcil run`
command on macOS arm64 with a native kit and pack. It uses today's `stdin`
as a control. The child reads one synthetic word and prints it on both
output streams. The script runs both success and failure with verbose text
and JSON events, first with a public parameter and then with a secret.
Run `python3 design/answers/visibility.py /path/to/runcil` with
`RUNCIL_TOOLCHAIN` set to the unpacked packs and kits.

All eight combinations passed. The public control showed the word. Its
JSON output events reproduced the complete line on each stream when
joined in order. In the private runs the
JSON hid `stdin`, `stdout`, `stderr` and `text`, emitted no output event and
kept the exit code, including 3 on failure. The marker and the encoded
input were absent from the reports and history.

### A local terminal and a telemetry receiver

[The second test](answers/telemetry.py) for
[#535](https://github.com/rnclang/rnclang/issues/535) uses the same
standard input path. The child opens its own terminal, disables echo,
enables it again and writes the input line to that terminal. It verifies
both the echo and the line read by the other end. It then copies the echo
to standard output and standard error in two writes per stream.

Run `python3 design/answers/telemetry.py /path/to/runcil` with the native
kit and pack as above. The test starts an HTTP receiver on loopback for
each run. It collects JSON traces and logs from `--otlp` while recording
verbose JSON events and history. It sends a separate public message in
every run. Its log record must belong to the same trace as the command.
An empty receiver would fail this check.

All eight runs passed on macOS arm64 with Python 3.15.2. Each row covers
one direct call and one call through an imported module. The caller
passes the synthetic secret to the module through `using`.

| Input | Child exit | Output events per run | Output log records per run | Status of the command and its enclosing module |
|---|---:|---:|---:|---|
| Public | 0 | 4 | 4 | success |
| Public | 3 | 4 | 4 | failed |
| Private | 0 | 0 | 0 | success |
| Private | 3 | 0 | 0 | failed |

The counts describe this run. Reads can combine writes or split them
again. The test joins the pieces of each public stream in order and
checks the whole line in both events and logs. It also checks that the
output logs belong to the command's span. History must retain the depth
and status of each step. The trace must place a nested command under its
module, including on failure.

In the private cases the events hid the same four fields as in the first
test. Neither piece of the word nor the encoded input appeared in the
reports, history or HTTP request bodies. These checks cover the present
local process path. They do not cover a remote transcript, storage on the
target, or arbitrary transformations of the word.

For a conversation with a private reply, give **all** terminal data the
private level before the first byte arrives. The matching buffer, response
queue and result must follow that decision even if the private question
never comes. Never pass an answer as an argument or part of the bootstrap.
Reject an override that would publish the transcript. A diagnostic can
name the step and the expected question number. Even a short excerpt can
contain part of a previous reply. Filtering literal matches after the fact
would miss an echo divided across reads or changed by the program.

This uses the existing rule for a hidden process stream in
[events.md](../spec/events.md) and [otlp.md](../spec/otlp.md). It adds
a constraint on the override and on retention. The engine cannot prevent
a program from writing its own logs. The operator must trust the program
and the machine with the answer.

## 9. A real OpenSSH server on Linux

[Issue #534](https://github.com/rnclang/rnclang/issues/534) tests whether
a separate child terminal can keep setup intact. It can on the tested
system. A reply still reached the child in four trials where the client
never received confirmation.

Run `sh design/answers/linux.sh CONTEXT` with the name of a Docker context
that can pull Debian 12 and install its packages. [The script](answers/linux.sh)
creates one disposable container. It publishes no ports and mounts no host
directory. Docker may keep the base image. [The test](answers/linux.py)
creates a temporary account, keys and a rule for a single helper inside
that container. Both ends of the connection run there. The server listens
only on the loopback interface. The client pins the generated host key.

The observations below used Debian 12.15 on x86-64, OpenSSH 9.2p1,
Python 3.11.2 and sudo 1.9.13p3. Package versions can change between runs.

**Two checks of server policy.** With a terminal request, `tty` reported a
device on the first port. On the second port the server refused the request
and the client exited with 255 and no command output. The conversation
trials used only the first port.

**Separate setup and child input.** An SSH command without a terminal
started a helper, directly or through noninteractive `sudo` as a different
unprivileged user. The helper verified the exact setup bytes before
starting its child. They included the prompt text, a zero byte, Ctrl-C,
DEL, CR and LF. The child opened its controlling terminal and verified
that it belonged to the foreground process group. It set canonical input
and turned echo off. In half the trials it then turned echo back on.

The helper checked the prompt before asking the controller for the
synthetic reply. It checked the echo locally when enabled. The controller
checked each control frame and the remaining output, including standard
error for the reply. A separate log inside the container counted child
starts and complete lines read. It contained no terminal text. The test
driver could see this log even after stopping the SSH client.

| When the client stopped | Trials | Children started | Complete replies read | Confirmations received | Successful exits reported to the client |
|---|---:|---:|---:|---:|---:|
| Before sending setup to the helper | 4 | 0 | 0 | 0 | 0 |
| After the prompt, before a reply | 4 | 4 | 0 | 0 | 0 |
| After the first two bytes reached the terminal | 4 | 4 | 0 | 0 | 0 |
| After the child read the line, before confirmation | 4 | 4 | 4 | 0 | 0 |
| After confirmation, before completion | 4 | 4 | 4 | 4 | 0 |
| After normal completion | 4 | 4 | 4 | 4 | 4 |

Each row crosses both ways to start the helper with both echo settings.
The test waited for a known event before terminating the client. In the
fourth row the helper held back its confirmation until a separate control
byte arrived. The test driver waited for the child log to record the read,
then cut the connection without sending that byte. All 20 children were
reaped. The private word stayed on the target side of the output path,
including when the terminal echoed it.

**Limits.** This helper needs software on the target. It knows the child's
protocol and can distinguish its completion message from echo. An arbitrary
program offers no such guarantee. The trial switched users without a
password prompt. Killing a client on loopback exercises a closed connection.
It gives no bound on a stalled network, a detached descendant or a repeated
invocation. The fixture never reconnects or retries. It does not route
terminal data through the Runcil engine, history or telemetry.

## 10. Visibility through a Runcil SSH session

[The remote test](answers/ssh_visibility.py) for
[#537](https://github.com/rnclang/rnclang/issues/537) combines the
receiver of section 8 with an actual Runcil SSH session. An OpenSSH
server in a disposable Debian 12 container refuses terminal requests.
The child checks its effective user and verifies that its standard
input is a pipe or another stream without a terminal. It then opens
its own terminal and repeats the echo test.

Run `python3 design/answers/ssh_visibility.py /path/to/runcil CONTEXT`
with a native kit and pack. The script starts a listener on the local
loopback interface. Docker carries each connection to the server on
loopback inside the container. The script pins the server key, generates
a temporary login for this test and publishes no container port. It
stops the container after the test. Docker may keep the Debian image.

The controller ran on macOS arm64. The target used OpenSSH 9.2p1,
Python 3.11.2 and sudo 1.9.13p3. Eight calls used the SSH user. The
other eight used `sudo` through that session to run as a second
unprivileged user. The test disabled the sudo password cache and verified
that a command without a password could not run as that user. The existing
session handled this challenge before the child read its input.

All 16 runs passed. Each set of eight covered direct and imported calls,
exits 0 and 3, and public and private input.

- Every public run reproduced the whole line on each stream in events
  and logs. Every private run emitted zero output events and zero output
  log records. The public control message arrived in every trace.
- The session event, the command event, history and the command span
  agreed on the machine. The checks of section 8 still held on failure.
- The test found no entries in `/tmp`, `/var/tmp` or `/dev/shm` before
  the trials or after each run. These snapshots cannot rule out a file
  created and removed during the run, or data saved elsewhere.

The command has finite standard input. It cannot receive a later reply.
The child needs Python for the experiment. This test establishes no
requirement for Python on a general target.

## 11. When does the program get a second copy?

[The interruption test](answers/interrupted.py) for
[#539](https://github.com/rnclang/rnclang/issues/539) uses the SSH server
of section 10. Run `python3 design/answers/interrupted.py /path/to/runcil CONTEXT`.
It measures **today's finite input**. The first process checks a complete
synthetic line and records one byte in a counter on the target. It then
waits without reporting success. The test observes the counter through
Docker and closes the local end of its first connection. If another
process reads the same line, it adds a byte and exits successfully.

Each case used the same secret input and the default reconnection policy.
The number of start events and the final `attempts` field agreed with
the independent count.

| What the author wrote | Guard path at the cut | Complete reads | Final outcome |
|---|---|---:|---|
| Plain `exec` | None | 1 | `RCL5304`, unknown |
| `readOnly: true` | None | 2 | Success |
| `creates` | Absent | 2 | Success |
| `creates` | Already created | 1 | `RCL5304`, unknown |
| `removes` | Present | 2 | Success |
| `removes` | Already removed | 1 | `RCL5304`, unknown |

This follows [execution.md](../spec/execution.md), section 3.2 and
[sessions.md](../spec/sessions.md), sections 5.4 and 6.2. A process with
standard input is outside the mechanism that resumes a running process.
The author can still declare the operation safe to repeat. A path guard
can prevent another try once the path changes. It says nothing about a
reply consumed before the change. The counter in this experiment serves
only as an observer. The engine never reads it.

For a future conversation, stop after uncertain delivery even when the
operation allows another try. To continue, the program would have to
identify the same conversation and tell the engine which reply it
consumed. A successful second execution cannot establish that the first
one did nothing. These trials say nothing about how long an interrupted
child can survive or what happens when the connection stalls.

## 12. Two different files, one installer question

An installer can ask exactly the same question about two different
files. A repeated question can also mean the previous reply was invalid.
[This test](answers/installer.py) for
[#541](https://github.com/rnclang/rnclang/issues/541) observes both in
one upgrade with `dpkg`.

Run `sh design/answers/installer.sh CONTEXT`. [The script](answers/installer.sh)
uses disposable Debian 12 and 13 containers with no host mounts. It needs
package downloads, a German locale and permission for `strace` to trace
its own child. Each trial installs a test package in a fresh temporary
root with its own package database. The package has no scripts. Its two
configuration files are `/etc/first/study.conf` and `/etc/second/study.conf`.
The test edits both files and then installs a second version that changes
both. It checks the contents of both files after the upgrade.

Debian 12.15 with `dpkg` 1.21.23 and Debian 13.8 with `dpkg` 1.22.22
gave the same pair of final lines. Each ended in a space.

| Locale | Last line of both questions |
|---|---|
| `C` | `*** study.conf (Y/I/N/O/D/Z) [default=N] ? ` |
| `de_DE.UTF-8` | `*** study.conf (Y/I/N/O/D/Z) [Vorgabe=N] ? ` |

All three trials passed on each version in each locale, 12 upgrades in
all. Earlier lines named the full path. The last line gave only the base
name. The test recorded one successful input flush on file descriptor
zero per question, including a repeated question.

| Trial | What happened | First file | Second file |
|---|---|---|---|
| Invalid reply | `!` made the installer ask again. The same line appeared three times. The next replies were `i` and an empty line. | New | Local |
| Queued reply | The test queued `i` before starting the installer. It then sent an empty line and `i` at the two real questions. | Local | New |
| Unattended | [`--force-confold`](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html) with no terminal and empty input kept both local edits. | Local | Local |

Only the fixture printed the progress message. It began with the entire
last line from the first trial. The test answered that prefix, checked
that a line was ready for reading on the terminal, then finished the
message and started the installer. The queued reply did not decide the
first file. In section 3 the next reader consumed such a reply. The
controller cannot assume either behavior for an unfamiliar program.

When one policy applies to both files, the unattended option avoids
matching text. An author choosing different policies needs the file
identity and the state of the conversation. Neither the last line nor
the number of times it appeared provides both.

## 13. When the child stops reading

How much of a reply did the child see when the writer stopped? Run
`python3 -I design/answers/pressure.py` from the repository root on
macOS or Linux. [The test](answers/pressure.py) uses a fresh pair of
terminal descriptors for each attempt. The child reads standard input
in raw mode and confirms the bytes over a separate pipe. It has no
controlling terminal.

The writer offers 256 KiB of a repeated public word. Each write is
nonblocking. The writer waits for room or cancellation with the time
left until the deadline. After a short write it offers only the rest.
The early stops are already in effect when the writer starts. The
other stops use a timer for cancellation at 50 ms or a deadline at
150 ms. The test allows two seconds for the control run to finish.

Each row ran five times per system with Python 3.13. All counts are
in bytes. The ranges describe these runs only.

| Stop | Child read and checked | Terminal accepted on macOS | Terminal accepted on Linux |
|---|---:|---:|---:|
| Complete | 262144 | 262144 | 262144 |
| Canceled before writing | 0 | 0 | 0 |
| Canceled during writing | 0 | 1022 | 11776 |
| Canceled during writing | 64 | 1086 | 11776 |
| Deadline already passed | 0 | 0 | 0 |
| Deadline during writing | 0 | 1022 | 11776–15360 |
| Deadline during writing | 64 | 1086 | 11776–15360 |

On Linux the same write count was possible with either reader. A
writer that knows only that count cannot tell whether the child saw
the first 64 bytes. Resending them could repeat part of an answer.

The writer stopped after one attempt and closed its end. In all 70
trials the child then acknowledged a new signal on a separate pipe.
The parent waited for it to exit. Closing the terminal alone left
this child alive. The test covers one local child and says nothing
about its descendants or the state of a command after SSH disconnects.

## 14. A stalled terminal behind an SSH connection

The [second part](answers/stalled.py) of the command in section 9 sends
one public frame of 262,144 bytes over SSH. The helper receives the
whole frame before it starts a terminal. Only the write to that terminal
can stall in this test. The reader checks a chosen prefix in raw mode
and then stops reading. The terminal belongs to its foreground group,
which also has a descendant waiting for a signal.

The helper writes without blocking and watches the SSH input for
cancellation or end of file. Once the queue fills, the helper reports
the stall. The controller either sends a stop byte, waits for the
helper's half-second deadline or terminates its own SSH client. The
writer makes no second attempt after a stop. A control consumes the
whole frame. The helper closes the terminal after each trial.

Two fresh Debian 12 containers each ran seven cases directly and seven
through noninteractive `sudo`. All 28 trials passed. The quantities below
are observations. Queue sizes can differ between runs.

| Bytes checked by the reader | Trials | Bytes accepted by the terminal |
|---:|---:|---:|
| 0 | 12 | 11,776 or 15,360 |
| 4,096 | 12 | 19,456 |
| 262,144 | 4 | 262,144 |

In the 24 stalled cases, the controller observed cleanup within 0.52 s
of the stall report, including the half-second deadline where used.
The test allows three seconds. The helper waited for the reader and
verified that it ended on hangup. The reader and its descendant each
signaled readiness and kept a separate pipe open until exit. The helper
observed end of file on that pipe in every case. Section 13 used a
terminal that did not control the child's session. There, closing it
left the child alive.

The controller can read the helper's result file because both machines
in the test share one container. A disconnected client in a real run
has no such confirmation. These results cover a foreground group with
the default hangup behavior. They give no guarantee for a process that
ignores hangup, leaves the group or starts another session. They also
leave open a stall during transfer of the frame to the helper.

## 15. What is on disk while the reader is waiting?

Run the [SSH test](answers/ssh_visibility.py) of section 10 with
`--live` after the Docker context. For
[#559](https://github.com/rnclang/rnclang/issues/559), the
[helper](answers/live_child.py) forks a reader with its own controlling
terminal. The reader disables echo, asks a fixed first question, consumes
the public answer and enables echo for the second question. The helper
waits for that question before writing the synthetic line. It checks the
echo, waits for confirmation from the reader and forwards the echo in
two pieces on each output stream. The reader stays alive until the
helper acknowledges the last check.

At each question, after the reader consumes the line and after the
helper writes the output, the helper lists `/tmp`, `/var/tmp` and
`/dev/shm`. Before starting the conversation it creates a temporary
control file in each directory in turn, checks that the file is visible
and closes it. A private directory outside the three holds the helper's
log. The controller checks the complete log against the four expected
stage names after each run and removes it. The reader and the helper
have separate time limits.

On a disposable Debian 12 arm64 target, all 16 cases of section 10
passed with the live reader. The 48 temporary control files were
visible. All three directories were empty at each of the 64 stops.
All 16 logs held only the stage names. The eight public runs returned
the complete line in both streams and the eight private runs had no
output events or output log records, including on failure inside a
module. The history, result and trace checks of section 10 passed too.

These are snapshots. They cannot exclude a file that disappeared
between checks, an unlinked file still open, other directories or logs
outside the test helper. The helper already has the line on standard
input when it starts the reader. The exchange on the child terminal
does not exercise a second network delivery.

## 16. Can the child read a line after the connection closes?

Yes, if its terminal stays open. Seeing a complete echo still tells the
helper nothing about whether the child has read the line. In two trials
the helper saw the same echo and the same disconnect. One reader left
the line in the queue. The other read it after the disconnect.

Run `python3 -I design/answers/late.py` with Paramiko installed. The
[experiment](answers/late.py) uses a new pair of connected local sockets
and an SSH session for each trial. The client checks the test host key.
The server accepts one fixed command and never starts a shell. There is
no network listener. Both endpoints and the test controller run in one
process. A separate child owns a controlling terminal.

Setup includes the second question, a zero byte, Ctrl-C, DEL, CR and LF.
The helper checks the bytes before it starts the child. The child turns
echo off, asks a first question, reads a public line and turns echo back
on. Only after the helper observes the second prompt and signals readiness
does the client send the synthetic answer over SSH. The helper waits for
the complete line before writing any of it to the terminal.

The test holds the child at a pipe just before its second read. It can
release the child before or after the helper sees end of input on the
SSH channel. It can also end the trial without releasing the read. The
child reports whether a line was waiting in that case. A separate pipe
carries the report to the observer. Neither pipe belongs to SSH.

| Stop or control | Complete echo at the helper | Child report | Exit status at the client |
|---|---|---|---|
| Disconnect after two bytes | No | Empty | None |
| End the channel input after two bytes | No | Empty | None |
| Leave the channel open after two bytes until the deadline | No | Empty | None |
| Disconnect after echo and leave the line unread | Yes | Queued | None |
| Disconnect after echo and release the read after the disconnect | Yes | Read | None |
| Disconnect after the read | Yes | Read | None |
| Finish normally | Yes | Read | 0 |

On macOS 27.3 arm64 with Python 3.15.2 and Paramiko 5.1.0, three runs
each passed all seven rows with public and private output. All 42 children
exited and the parent waited for each. The deadline for a missing suffix
was 250 ms. The public completion control forwarded the echo in two parts
on each output stream. The private control forwarded no echo. The client
verified both streams and the absence of an exit status on every cut.

The three rows with a complete echo and no status look the same to the
client. Repeating the answer on a new connection could give a program
a second copy even if it had read nothing at the time of the cut.
This fixture keeps the terminal open on purpose. It cannot say whether
a particular SSH server would keep the child alive. It tests a sender
that stops partway through a frame, not a congested network. It does
not exercise Runcil retries, elevation, telemetry or temporary storage.

## 17. Does closing the terminal end the other processes?

On the tested Mac, two workers still answered after the session leader
received a hangup. Sending a hangup to the foreground group instead
ended the foreground worker. The worker in a separate group still
answered. Neither action alone confirmed that all work had stopped.

Run `python3 -I design/answers/hangup.py` with Python 3.11 or later.
The [local experiment](answers/hangup.py) starts a new session with a
controlling terminal. Its leader starts two workers in that session.
One shares the foreground process group with the leader. The other
has its own group. Each checks its group, restores the default action
for `SIGHUP`, unblocks the signal and announces readiness.

The leader catches the hangup so it can observe and wait for both
workers. In the two hangup trials it releases a gate only after its
signal handler has run. A worker that answers over a separate pipe
after release was still alive at that point. The control with the
terminal open checks that both can answer. The explicit group signal
checks that the foreground worker can die from a hangup.

| Action | Foreground worker | Other worker |
|---|---|---|
| Keep the terminal open | Answered | Answered |
| Send `SIGHUP` to the foreground group | Died on hangup | Answered |
| Close the terminal from the controller | Answered | Answered |

All ten repetitions on macOS 27.3 arm64 with Python 3.15.2 gave these
results. The leader waited for both workers and the controller waited
for the leader in all 30 trials. Each trial allowed four seconds for
the leader to finish after readiness. The workers exit after answering.
The test leaves no work running.

Section 14 used a different operating system and a leader with the
default hangup behavior. This test keeps the leader alive on purpose.
It cannot establish what happens when the leader exits, when a worker
reads the terminal or when an SSH server also signals a process.

## 18. Next experiment and decision criteria

**Recommendation.** Keep the current process contract while testing a
separate terminal for the child. Do not send private replies based on
prompt text alone. Track the full SSH and visibility trials in
[#530](https://github.com/rnclang/rnclang/issues/530). This study changes
no syntax or behavior.

1. Repeat the installer study with a program that has no unattended mode.
   A general guarantee needs a separate signal from the program. If none
   exists, document exactly what an author would have to trust.
2. Repeat the Linux controls on a disposable macOS target. Exercise the
   actual session bootstrap, including a separate elevation prompt, and
   establish which target tools can supply a child terminal. Distinguish
   server acceptance of terminal settings from actual child behavior.
3. Use the cut points of section 9 and the retry cases of section 11
   together. Check for a single child and at most one answer, including
   on reconnection. Repeat the partial transfer of section 16 on a
   separate target. Repeat section 17 through SSH with a leader that
   exits on hangup. Report which descendants may remain.
4. Combine the delayed delivery in section 16 with the Runcil visibility
   checks in section 15. Repeat the public and private controls and
   observe file creation and removal between the four snapshots.

The first two trials separate two decisions. One is whether prompt text
alone is acceptable for a particular program. The other is whether a
target can support the mode without new software. The SSH experiment
establishes neither guarantee.
