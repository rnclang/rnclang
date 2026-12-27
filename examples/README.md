# Examples

Each block marked `rcl file` is a complete scenario. The
[specification](../spec/) defines the language.

## Greet a visitor

Save this example as `greet.rcl`. Run `runcil check greet.rcl` to check
the scenario, then `runcil run greet.rcl` to print the greeting.

```rcl file
## The name to include in the greeting.
param visitor: string = "world"

message "Hello, $visitor!"
```

To check the formatting of every example and the names in complete files, run
`python3 tools/check_examples.py --runcil PATH` at the root of this
repository. Replace `PATH` with the path to the `runcil` executable.
