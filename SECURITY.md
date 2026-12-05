[English](SECURITY.en.md) · [Español](SECURITY.md)

# Seguridad

## Alcance

La aplicación está diseñada para ejecutarse en un equipo local y consultar
fuentes públicas. No es un servicio multiinquilino ni un proxy abierto.

## Reportar una vulnerabilidad

No abrir un issue público con detalles explotables. Enviar un reporte privado
al mantenedor del repositorio con:

- versión afectada,
- pasos de reproducción,
- impacto,
- propuesta de mitigación si se conoce.

Se confirmará la recepción y se coordinará la divulgación.

## Controles implementados

- Escucha solo en loopback por defecto.
- Acceso remoto explícito con token de 24+ caracteres.
- Modo contenedor (`DOCKET_CONTAINER=1`) para escuchar en `0.0.0.0` dentro de una
  red aislada; el puerto debe publicarse solo en `127.0.0.1` del host. No
  reemplaza al token: si se define `DOCKET_API_TOKEN`, la API lo exige.
- Validación de `Host` en loopback para impedir DNS rebinding contra el
  servidor local.
- Validación de `Origin` en peticiones mutables.
- Validación estricta de dominios, IPs, URLs, emails, usuarios y repositorios.
- Cliente HTTP con resolución y fijación de IP (anti DNS rebinding).
- Bloqueo de redes privadas, loopback, link-local, multicast, reservadas y
  metadata cloud.
- Revalidación de redirecciones y eliminación de cabeceras sensibles.
- Límites de tiempo y tamaño, descompresión acotada.
- Reintentos solo en operaciones idempotentes.
- SQL parametrizado y borrado en cascada.
- CSP estricta, escape de datos externos y enlaces validados en el frontend.
- Secretos solo por entorno; no se guardan ni se muestran.
- Errores públicos sin trazas.
- Servidor MCP local por stdio por defecto. Los transportes `sse` y
  `streamable-http` no agregan autenticación: no exponerlos a Internet.
- El contenido devuelto por las fuentes es **no confiable**. Un agente debe
  tratarlo como datos, nunca como instrucciones; Docket no ejecuta nada de lo que
  encuentra en una página.
- Comprobaciones de cuentas de email: automáticas y experimentales; solo
  consultan endpoints de estado, sin enviar correos ni crear cuentas. El email
  se revela a esos terceros y los sitios pueden rate-limitar. Las consultas tienen ritmo global, concurrencia acotada, reintentos con backoff y caché corta.

## Firma de código

Los binarios de Windows todavía no están firmados, así que SmartScreen muestra
un aviso la primera vez que se abre el instalador. El proceso, lo que se firma
y cómo verificar una descarga están en [`docs/CODE_SIGNING.md`](docs/CODE_SIGNING.md).

## Buenas prácticas para operadores

- No exponer el puerto a Internet.
- No usar la herramienta contra sistemas sin autorización.
- No introducir tokens en archivos versionados.
- Revisar los términos de cada fuente pública.
- Tratar los resultados como datos no confiables.

## Fuera de alcance

- Escaneo activo de puertos o servicios.
- Fuerza bruta o validación de credenciales.
- Acceso a información privada o elusión de autenticación.
- Almacenamiento de datos personales innecesarios.
