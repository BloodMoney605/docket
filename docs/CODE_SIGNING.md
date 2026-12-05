[English](CODE_SIGNING.en.md) · [Español](CODE_SIGNING.md)

# Firma de código

Los binarios de Windows todavía no están firmados, así que SmartScreen muestra
"Windows protegió tu PC" la primera vez. Acá queda anotado cómo se resuelve y
qué se va a firmar cuando haya certificado.

## Qué se firma

Solo los artefactos de una release publicada en GitHub:

- `Docket.exe` (binario de Windows)
- `Docket-2.0.0-win64.zip` (portable de Windows)
- `Docket` (binario de Linux, se firma aparte con GPG o cosign)

Nada que no venga de una release. No se firman compilaciones locales ni
archivos que mande un tercero.

## Cómo se compila

Todo sale de este repositorio con el workflow `build-binaries`
(`.github/workflows/build.yml`), que corre en runners de GitHub sobre el código
del tag. La clave privada no vive en el repositorio ni en ninguna máquina del
proyecto: cuando haya firma, la maneja el proveedor del certificado.

## Verificar una descarga

Cada release publica el SHA-256 de sus archivos. En Windows:

```powershell
Get-FileHash .\Docket-2.0.0-win64.zip -Algorithm SHA256
```

El resultado tiene que coincidir con el que figura en la release.

## Estado

- Windows: sin firma. Pendiente de aprobación en SignPath Foundation, que firma
  proyectos open source sin costo. El certificado queda a nombre de la
  fundación.
- Linux: sin firma por ahora; la idea es firmar los binarios con cosign.

## Equipo

Proyecto de un solo maintainer. Los cambios externos entran
por pull request y los revisa el maintainer antes de mezclarlos.
