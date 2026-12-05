[English](ADDING_MODULES.en.md) · [Español](ADDING_MODULES.md)

# Cómo agregar un módulo

1. Crear `app/modules/<nombre>/__init__.py` y `module.py`.
2. Implementar `run(ctx)`.
3. Registrarlo con el decorador.
4. Agregarlo a `app/modules/__init__.py` para que se importe.
5. Añadirlo a `engine/planner.py` si debe ejecutarse automáticamente.
6. Escribir pruebas con respuestas simuladas y, si corresponde, una de
   integración opt-in.

## Esqueleto

```python
from ...core.errors import UpstreamError
from ...core.results import ModuleResult, Source
from ...engine.context import ModuleContext
from ...engine.registry import register_module


@register_module(
    name="example",
    label="Ejemplo",
    description="Consulta una fuente pública.",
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

## Reglas

- Usar siempre `ctx.client`; nunca `urllib`, `requests` ni sockets directos.
  Así se aplican SSRF, límites, timeouts y reintentos.
- Respetar `ctx.cancel` y `ctx.request_timeout()`.
- No devolver datos crudos enormes: recortar listas y textos.
- Informar fuentes y advertencias.
- Un fallo de una fuente no debe implicar inventar datos.
- No incluir secretos en `data`, `errors` ni logs.
- No usar rutas locales ni comandos de una plataforma.
- Las pruebas unitarias no deben salir a internet.

## Pruebas

- Respuesta correcta y campos interpretados (no solo “status 200”).
- Respuesta vacía, JSON inválido, HTTP 4xx/5xx, timeout y cancelación.
- Que el módulo devuelva `partial` cuando corresponda.
- Que no se filtren secretos.
