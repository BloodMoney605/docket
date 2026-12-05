# Distribución de Docket

Checklist para que Docket se pueda instalar sin fricción y aparezca en los
circuitos OSINT.

## Identidad

- Nombre: **Docket**
- Paquete: `docket-osint`
- Comandos: `docket`, `docket-mcp`
- Variables: `DOCKET_*`
- Repositorio previsto: `https://github.com/<owner>/docket`
- Imagen Docker: `ghcr.io/<owner>/docket` o Docker Hub `<owner>/docket`

> El remoto de GitHub debe renombrarse a `docket`; hacerlo es
> parte del lanzamiento. GitHub mantiene redirecciones para los enlaces viejos.

## PyPI

```bash
python -m build
python -m twine upload dist/*
```

Verificar en un entorno limpio:

```bash
pipx install docket-osint
docket --version
docket-mcp --version
```

## Docker

```bash
docker build -t <owner>/docket:2.0.0 .
docker tag <owner>/docket:2.0.0 <owner>/docket:latest
docker push <owner>/docket:2.0.0
docker push <owner>/docket:latest
```

El puerto debe publicarse solo en `127.0.0.1`.

## GitHub

Topics sugeridos:

```text
osint
osint-tools
mcp
ai-agents
reconnaissance
security-tools
threat-intelligence
local-first
privacy
python
docker
```

Release mínima:

- `docket.exe`
- `Docket-2.0.0-win64.zip`
- `docket_osint-2.0.0-py3-none-any.whl`
- checksums SHA-256
- changelog y demo GIF

## README y demo

- GIF de 60 segundos: objetivo → grafo → timeline → reporte → MCP.
- Captura de teléfono.
- Comparación honesta con Sherlock, Maigret, SpiderFoot y PhoneInfoga.
- “Qué NO hace”: no es un buscador de titulares, no devuelve teléfonos privados,

## Lanzamiento

1. Publicar wheel y contenedor.
2. Crear release `v2.0.0`.
3. Enviar PR a `awesome-osint`, `OSINT-Framework` y listas de herramientas.
4. Publicar en Hacker News, Reddit r/OSINT, X y LinkedIn.
5. Videos cortos: “Docket en 60 segundos” y “Docket + Claude/Cursor”.
6. Responder issues y publicar releases cada 2–4 semanas.

## Métricas

- Instalaciones PyPI por semana.
- Estrellas y forks.
- Issues respondidos.
- Tiempo medio de primera respuesta.
- Número de módulos y checks por release.
