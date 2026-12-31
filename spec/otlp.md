# Sending a run to OpenTelemetry

This document is normative for an implementation that sends the events of a run to a collector of OpenTelemetry. It belongs to [language.md](language.md), language version 1. The events are those of [events.md](events.md). The words "span", "log record", "resource" and "attribute" have the meaning of the OpenTelemetry specification.

`--otlp` is an option of a program and of `run` ([tool.md](tool.md), section "Options of a program"). It takes no value, and it can be given once.

```sh
OTEL_EXPORTER_OTLP_ENDPOINT=https://collector.example.com:4318 runcil run --otlp site.rcl
```

- Without the option a run sends nothing, also if the variables below are set. A run speaks to another machine only if its command line says so.
- The option changes nothing in the report on standard error, in the output of the scenario and in the record of the run.
- It works in a dry run too. With `--help`, `--version`, `--list-tags` and an error of the command line nothing is sent.

---

# 1. The connection

The protocol is OTLP over HTTP, with a `POST` for each batch of spans and for each batch of log records. The program reads these variables of its environment:

| Variable | Meaning | Default |
|---|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | The base URL, without a query. Spans go to `v1/traces` below it, and log records to `v1/logs` | `http://localhost:4318` |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | `http/protobuf` or `http/json` | `http/protobuf` |
| `OTEL_EXPORTER_OTLP_HEADERS` | Headers of every request, as `name=value` pairs with commas between them. A value is percent-encoded | None |
| `OTEL_EXPORTER_OTLP_CERTIFICATE` | A PEM file with the certificates that the program trusts, in the place of those of the machine | Those of the machine |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | The time for a batch with all of its tries, in milliseconds | `10000` |
| `OTEL_TRACES_EXPORTER`, `OTEL_LOGS_EXPORTER` | `otlp`, or `none` to turn the signal off | `otlp` |
| `OTEL_SERVICE_NAME` | The attribute `service.name` of the resource | `runcil` |
| `OTEL_RESOURCE_ATTRIBUTES` | More attributes of the resource, in the form of the headers | None |
| `TRACEPARENT`, `TRACESTATE` | The span around the run (section 2) | None |

- Each of the first five also has a form for one signal, such as `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, which comes before the general one. The endpoint of one signal is the whole URL: nothing is added to it.
- A variable that is empty counts as one that is not set.
- A value that the program cannot use is an error of the command line (status 2), and names the variable: a URL that is not `http` or `https`, a URL with a user name (a header is the place for it), another protocol such as `grpc`, a time that is no positive number, a file that cannot be read or that has no certificate, an entry of the headers or of the resource that is not `name=value`. The same holds for a variable that the program does not support and that changes how it has to connect: `OTEL_EXPORTER_OTLP_CLIENT_KEY` and `OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE`, with their forms for one signal. Other variables of OpenTelemetry are not read.
- The proxy comes from the environment of the program, with the rules of [network.md](network.md), section 3.2. A redirection is not followed.
- The headers often hold a token. The variables `OTEL_EXPORTER_OTLP_HEADERS`, `OTEL_EXPORTER_OTLP_TRACES_HEADERS` and `OTEL_EXPORTER_OTLP_LOGS_HEADERS` are not passed on to the processes of the scenario if the option is given ([operations.md](operations.md), section 3.2). No message shows their value.

---

# 2. Spans

A run is one trace. With a valid `TRACEPARENT` ([W3C Trace Context](https://www.w3.org/TR/trace-context/)) the run belongs to that trace, and its root span is a child of the span that the variable names. `TRACESTATE` goes along. So a run in a pipeline is a part of the trace of the pipeline. Otherwise the id of the trace is the id of the run ([language.md](language.md), section 6.4) without its hyphens, so the trace of a record can be found. If that is not a valid id, 32 hexadecimal digits that are not all zero, the program chooses a random one, and the attribute `runcil.run.id` of the root leads from the trace to the record. A `TRACEPARENT` that is not valid counts as one that is not set.

`--otlp` is a decision to send this run. So the program sends it also if `TRACEPARENT` says that the span around it is not sampled.

| Span | From | Name |
|---|---|---|
| The root | The start of the run to its end | The file name of the entry scenario |
| A step | Its first event `started` to its `finished` | The title of the step. Without a title, `operation` |

- A step is a step of events.md, section 3: an operation, a module invocation, a group, or an iteration of a repeated step. A step that was skipped has no span.
- A step can end without an event `started`: one that failed before its first try, and one that a dry run does not carry out. Its span starts and ends at its `finished`.
- The parent of a span is the span of the innermost step around it, from the `path` of its events. A hook has no span: the parent of a step in a hook is the span of the step that the hook belongs to. If that span has ended, or if that step failed before its first try and has no span yet, the parent is the span of the innermost step around it that has one.
- In a run over an inventory, the steps of the wrapper have spans like all others. So the steps of each host are below the span of its iteration, which has the name of the host in `runcil.host`.
- The kind of every span is `INTERNAL`.
- A step that failed has the status `Error` with the message of its failure. The root has it if the run failed. No other span sets a status.

A span has these attributes. One that does not apply is absent.

| Attribute | Span | Value |
|---|---|---|
| `runcil.run.id` | Root | The id of the run |
| `runcil.dry_run` | Root | `true` in a dry run |
| `runcil.tags`, `runcil.skip_tags` | Root | The tags of the selection, as in the event `end` |
| `runcil.label.` and the key | Root | The value of the label with this key ([tool.md](tool.md), section "Labels") |
| `runcil.operation` | Step | `operation` of its events |
| `runcil.module` | Step | `module` of its events |
| `runcil.host` | Step | The name of the host, in an iteration of the wrapper over the hosts |
| `runcil.machine` | Step | `machine` of its events |
| `runcil.index`, `runcil.key` | Step | `index` as an integer, and `key` in the notation of data files, of an iteration |
| `runcil.status` | Step | The field `status` of its result |
| `runcil.changed` | Step | The field `changed` of its result |
| `runcil.attempts` | Step | The number of tries, if it is more than one |
| `runcil.state` | Step | `"planned"` or `"unknown"`, in a dry run |
| `error.type` | A span with the status `Error` | The code of the failure, such as `RCL5101` |
| `code.file.path`, `code.line.number`, `code.column.number` | Step | The three parts of `at` |

A span has these events, with the time of the event of the run:

| Name | Event of the run | Attributes |
|---|---|---|
| `runcil.attempt` | `started` of a try after the first | `runcil.attempt`: its number |
| `runcil.waiting` | `waiting` | `runcil.wait`: the time, as a duration literal; `runcil.session` |
| `runcil.queued` | `queued` | `runcil.limit`: the value of `sharedLimit` |
| `runcil.opening` | `opening` | `runcil.session`, `runcil.machine` |

`runcil.waiting` is on the span of its step. A session is opened before the step that needs it starts. So `runcil.opening`, `runcil.queued`, and `runcil.waiting` of a step that has not started, are on the span of the innermost step around that step.

---

# 3. Log records

| Event of the run | Severity | Body | Span |
|---|---|---|---|
| `started` of `message` | `INFO` (9) | The text | That of the step |
| `output`, if the command line has `--verbose` | `INFO` (9) | The piece, with the attribute `log.iostream`: `stdout` or `stderr` | That of the step |
| `warning` | `WARN` (13) | `message` | The root |
| `closed` with an error | `WARN` (13) | The message of the error, with `runcil.session` and `runcil.machine` | The root |
| `handler` | `WARN` (13) | `the handler NAME was notified and did not run` | The root |
| `end` of a failed run | `ERROR` (17) | The message of the error, with `error.type` | The root |

---

# 4. What is not sent

- A value that is not public is in no span and in no log record. The rules are those of the event stream ([secrets.md](secrets.md), section 7): a key that is redacted there is absent here, a `message` with a text that is not public has no log record, and a process whose output has no `output` event has none either.
- The arguments and the result of a step are not sent, except the fields above. They are in the event stream and in the record of the run.
- The program sends no metrics. A collector can count spans.
- The processes of the scenario do not get a `TRACEPARENT` of their step. The variable of the program goes on to them as every other does.

---

# 5. Delivery

The collector never changes what a run does. It does not hold up a step, and neither the output nor the exit status depends on it.

- A span is sent after its end. The program collects spans and log records for some seconds and sends them together.
- An answer with the status 408, 429, 502, 503 or 504 and a connection that fails are tried again with growing pauses until the time of `OTEL_EXPORTER_OTLP_TIMEOUT` is over. A pause is not shorter than `Retry-After` asks for, with a number of seconds or a date, but at most 10 minutes. The batch then waits for the next one, which comes after such a pause too. The end of the run waits for no pause of a batch that was refused before, and makes a last try. Any other status that is not 2xx loses the batch.
- What waits is limited: a program keeps at least 2,048 spans and 2,048 log records, or 16 MiB of the texts of each. Beyond its limit, new ones are lost.
- At the end of the run the program sends what is left, before the event `end` and the last lines of the report. It waits for that no longer than `OTEL_EXPORTER_OTLP_TIMEOUT`, or the longer time if the two signals have their own. A `SIGINT` or `SIGTERM` during the wait ends it, and does not change the result of the run.
- The record of the run ([tool.md](tool.md), section "The record of a run") does not wait for the collector. It has its last line before this wait.
- If something is lost, the run has one warning, with the numbers of spans and log records and the last reason. A partial success, in which the collector refuses some of them, counts as such a loss. The warning comes after the last line of the record, so the record does not have it.
- A run that is killed leaves the spans of the steps that did not end unsent.

For a run on a remote machine (tool.md, section "A run on a remote machine") the variables are those of that machine, because the program sends from there.

---

# 6. Conformance cases

The cases are in `conformance/run/otlp.yaml`. The harness starts a collector that takes `http/json`, and compares spans and log records without their ids and times ([conformance/README.md](../conformance/README.md)).
