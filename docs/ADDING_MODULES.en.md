[English](ADDING_MODULES.en.md) · [Español](ADDING_MODULES.md)

# How to add a module

1. Create `app/modules/<name>/__init__.py` and `module.py`.
2. Implement `run(ctx)`.
3. Register it with the decorator.
4. Add it to `app/modules/__init__.py` so it is imported.
5. Add it to `engine/planner.py` if it should run automatically.
6. Write tests with simulated responses and, if appropriate, an opt-in
   integration test.

## Skeleton

```python
from ...core.errors import UpstreamError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module


@register_module(
    name="example",
    label="Example",
    description="Queries a public source.",
    target_types={"domain"},
    timeout=30,
)
def run(ctx: ModuleContext) -> ModuleResult:
    url = f"https://api.example.test/v1/{ctx.target.value}"
    try:
        data, response = ctx.client.get_json(
            url,
            timeout=ctx.request_timeout(10),
            cancel=ctx.cancel,
        )
    except UpstreamError as exc:
        return ModuleResult.failure(
            module="example",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="upstream_error",
            message=str(exc),
        )

    if response.status != 200:
        return ModuleResult.failure(
            module="example",
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="http_error",
            message=f"HTTP {response.status}",
        )

    return ModuleResult.ok(
        module="example",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data={"result": data},
        sources=[Source(name="Example API", url=url)],
    )
```

## Rules

- Always use `ctx.client`; never `urllib`, `requests` or direct sockets. This
  applies SSRF protection, limits, timeouts and retries.
- Respect `ctx.cancel` and `ctx.request_timeout()`.
- Do not return huge raw data: trim lists and text.
- Report sources and warnings.
- A source failure must not lead to invented data.
- Do not put secrets in `data`, `errors` or logs.
- Do not use local paths or platform-specific commands.
- Unit tests must not access the Internet.

## Tests

- Correct response and interpreted fields (not just "status 200").
- Empty response, invalid JSON, HTTP 4xx/5xx, timeout and cancellation.
- The module returns `partial` when appropriate.
- No secrets leak.
