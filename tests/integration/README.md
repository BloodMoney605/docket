# Pruebas de integración

Estas pruebas consultan servicios reales y están desactivadas por defecto.

```bash
# Linux/macOS
DOCKET_INTEGRATION=1 python -m unittest discover -s tests/integration -t . -v

# Windows PowerShell
$env:DOCKET_INTEGRATION="1"
python -m unittest discover -s tests/integration -t . -v
```

Si un servicio no está disponible, la prueba puede fallar: no forma parte de la
suite unitaria y no debe usarse como puerta de CI sin tolerancia a fallos
externos.
