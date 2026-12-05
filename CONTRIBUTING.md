[English](CONTRIBUTING.en.md) · [Español](CONTRIBUTING.md)

# Contribuir

## Antes de empezar

- Python 3.10+.
- Sin dependencias externas obligatorias.
- Ejecutar `python scripts/check.py` antes de abrir un pull request.
- No incluir rutas personales, bases de datos, capturas privadas ni secretos.

## Estilo

- Código y nombres en inglés; documentación y mensajes de usuario en español.
- Funciones pequeñas, errores explícitos y tipos cuando aportan claridad.
- Sin `eval`, sin comandos de shell para lógica de la aplicación y sin rutas
  absolutas.
- Los módulos usan `ctx.client`, nunca HTTP directo.

## Módulos nuevos

Seguir [`docs/ADDING_MODULES.md`](docs/ADDING_MODULES.md). Un módulo se acepta
si:

- interpreta los datos, no solo devuelve “HTTP 200”;
- maneja errores, timeouts y respuestas vacías;
- informa fuentes y advertencias;
- tiene pruebas unitarias sin red;
- no inventa resultados cuando la fuente falla.

## Pruebas

```bash
python -m unittest discover -s tests/unit -t .
```

Pruebas del servidor MCP (requieren el extra opcional):

```bash
python -m pip install -e ".[mcp]"
python -m unittest tests.unit.test_mcp -v
```

Las pruebas de integración se ejecutan solo con `DOCKET_INTEGRATION=1`.

Si agregás o cambiás una herramienta MCP, actualizá
[`docs/MCP.md`](docs/MCP.md) y agregá una prueba en `tests/unit/test_mcp.py`.

## Pull requests

- Un cambio por PR, con contexto y limitaciones.
- Actualizar documentación y CHANGELOG si cambia el comportamiento.
- No reformatear archivos ajenos al cambio.
