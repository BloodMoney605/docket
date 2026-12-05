[English](CONTRIBUTING.en.md) · [Español](CONTRIBUTING.md)

# Contributing

## Before you start

- Python 3.10+.
- No mandatory external dependencies.
- Run `python scripts/check.py` before opening a pull request.
- Do not include personal paths, databases, private screenshots or secrets.

## Style

- Code and names in English; documentation and user messages in Spanish.
- Small functions, explicit errors and types when they add clarity.
- No `eval`, no shell commands for application logic and no absolute paths.
- Modules use `ctx.client`, never direct HTTP.

## New modules

Follow [`docs/ADDING_MODULES.en.md`](docs/ADDING_MODULES.en.md). A module is
accepted if it:

- interprets the data, not just returns "HTTP 200";
- handles errors, timeouts and empty responses;
- reports sources and warnings;
- has offline unit tests;
- does not invent results when the source fails.

## Tests

```bash
python -m unittest discover -s tests/unit -t .
```

MCP tests (require the optional extra):

```bash
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
```

Live integration tests run only with `DOCKET_INTEGRATION=1`.

If you add or change an MCP tool, update [`docs/MCP.md`](docs/MCP.md) and add a
test in `tests/unit/test_mcp.py`.

## Pull requests

- One change per PR, with context and limitations.
- Update documentation and CHANGELOG if behavior changes.
- Do not reformat files outside the change.
