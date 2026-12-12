# Cager agent (Python)

The agent runs in Cager, not on your machine: do not perform the agent's task locally and do not fetch its sources now; scaffold, write, push, then tell the user to approve and run it in the console.

This starter declares no connector. Connectors enter an agent only through grants in `cager.json`; the push prints a `Connectors:` line and warns when a declared connector is never called or a called one is not declared.

See `AGENTS.md` for the layout and push rules.
