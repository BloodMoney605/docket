[English](TROUBLESHOOTING.en.md) · [Español](TROUBLESHOOTING.md)

# Solución de problemas

## Python no encontrado

- Windows: probar `py -3 --version` o reinstalar Python marcando “Add to PATH”.
- Linux/macOS: probar `python3 --version`.

Se requiere 3.10 o superior.

## Error de configuración al arrancar

Revisar `.env` y las variables de entorno. Los valores numéricos tienen rangos
válidos y se informan en el error. `DOCKET_HOST` distinto de loopback exige
`DOCKET_ALLOW_REMOTE=1` y `DOCKET_API_TOKEN` de 24+ caracteres.

## La base no se crea

- Verificar permisos en el directorio de datos.
- Definir `DOCKET_DATA_DIR` a una ruta escribible.
- En Windows, revisar que el antivirus no bloquee `%LOCALAPPDATA%`.

## DNS no responde

El módulo usa DNS-over-HTTPS (443), no el puerto 53. Si la red bloquea
Cloudflare, se intenta Google. Si ambos fallan, el resultado es `error` y el
resto de la investigación continúa.

El cliente HTTP/TLS usa el resolver del sistema y, si falla, cae a Cloudflare
DoH. Esto permite analizar hosts en redes con DNS local restrictivo.

## El ejecutable no arranca

- Windows puede mostrar SmartScreen porque el binario no está firmado:
  “Más información” → “Ejecutar de todas formas”.
- El ejecutable abre una consola; si se cierra, el servidor se detiene.
- Si el puerto está ocupado, la aplicación prueba los siguientes 10 puertos e
  informa la URL real.
- El `.env` se lee desde la misma carpeta que el ejecutable.
- En Linux, el binario se compila contra la glibc de la distribución donde se
  genera; para máxima compatibilidad, constrúyelo en el sistema objetivo.
- Algunos antivirus pueden marcar binarios PyInstaller sin firma; verifica el
  hash y añade una exclusión solo si confías en el origen.

## El dashboard no carga

- Verificar que el proceso siga vivo y el puerto sea el correcto.
- Abrir `http://127.0.0.1:8765/` o `http://localhost:8765/`. El servidor rechaza
  otros valores de `Host` en modo loopback.
- Revisar la consola del navegador; la CSP no permite recursos externos.
- Si el puerto está ocupado, la aplicación prueba los siguientes 10 puertos e
  informa la URL real en la consola.

## No llegan actualizaciones en vivo

El dashboard usa SSE y, si falla, polling cada 1,5 s. Revisar que un proxy no
corte `text/event-stream`; en local no debería. El historial se actualiza al
recargar o al terminar la investigación.

## Acceso remoto

`DOCKET_ALLOW_REMOTE=1` exige `DOCKET_API_TOKEN` de 24+ caracteres. El dashboard no
incluye login: el modo remoto está pensado para clientes API con
`Authorization: Bearer`. No exponer el puerto a Internet.

## Certificados TLS o proxies corporativos

El cliente usa el almacén de confianza del sistema. Un proxy que intercepta TLS
puede provocar errores de validación; ejecutar en una red sin inspección o
configurar el almacén del sistema. No se desactiva la verificación por defecto.

## Límite de GitHub

Sin token, la API permite 60 peticiones por hora. Definir `GITHUB_TOKEN` en el
entorno (nunca en el repositorio). El módulo informará el límite alcanzado.

## Consola de Windows con acentos

La aplicación fuerza UTF-8 en la salida si es posible. Usar Windows Terminal o
PowerShell 7. Si aún se ven caracteres raros, ejecutar:

```powershell
chcp 65001
```

## Las pruebas fallan por red

Las pruebas unitarias no usan internet. Si fallan, revisar el mensaje: usan un
servidor HTTP local en `127.0.0.1`. Un firewall que bloquee loopback puede
afectarlas.

## Cancelación

La cancelación es cooperativa. Una petición ya iniciada puede tardar hasta el
timeout HTTP en terminar, pero su resultado se descarta y los módulos ya
completados se conservan.
