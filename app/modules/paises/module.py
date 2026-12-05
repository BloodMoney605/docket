"""Países: directorio de fuentes OSINT públicas por país (en desarrollo)."""

from __future__ import annotations

from ...core.results import ModuleResult
from ...engine.context import ModuleContext
from ...engine.registry import register_module

COUNTRIES = [
    {
        "country": "Argentina",
        "code": "AR",
        "status": "en desarrollo",
        "sources": [
            {
                "name": "Nosis — Informes comerciales",
                "url": "https://informes.nosis.com/",
                "description": "Informes comerciales de personas y empresas por DNI, CUIT o CUIL. Tiene consultas gratuitas e informes pagos.",
                "access": "parcial",
                "data": [
                    "DNI",
                    "CUIT/CUIL",
                    "Domicilio",
                    "Teléfono",
                    "Situación crediticia",
                    "Antecedentes",
                    "Propiedades",
                    "Vehículos",
                ],
            },
            {
                "name": "SETI AFIP — Constancia de inscripción",
                "url": "https://seti.afip.gob.ar/padron-puc-constancia-internet/ConsultaConstanciaAction.do",
                "description": "Consulta la constancia de inscripción y la situación tributaria con el CUIT.",
                "access": "público",
                "data": [
                    "CUIT",
                    "Constancia de inscripción",
                    "Monotributo",
                    "Actividad",
                    "Domicilio fiscal",
                ],
            },
            {
                "name": "AFIP — Monotributo",
                "url": "https://www.afip.gob.ar/monotributo/default.asp",
                "description": "Información del régimen de monotributo, categorías, vencimientos y constancias.",
                "access": "público",
                "data": [
                    "Categoría",
                    "Vencimientos",
                    "Constancias",
                    "Credencial de pago",
                ],
            },
            {
                "name": "ANSES — Consultas",
                "url": "https://www.anses.gob.ar/",
                "description": "Consultas de seguridad social, asignaciones y jubilaciones. Algunas requieren CUIL y autenticación.",
                "access": "parcial",
                "data": ["CUIL", "Asignaciones", "Jubilación", "Prestaciones"],
            },
        ],
    },
    {"country": "Chile", "code": "CL", "status": "en desarrollo", "sources": [
        {
            "name": "SII — Situación tributaria de terceros",
            "url": "https://www2.sii.cl/stc/noauthz",
            "description": "Consulta la situación tributaria de un contribuyente por RUT.",
            "access": "público",
            "data": ["RUT", "Razón social", "Inicio de actividades", "Actividades económicas", "Domicilio"],
        },
        {
            "name": "Poder Judicial — Consulta de causas",
            "url": "https://oficinajudicialvirtual.pjud.cl/includes/sesion-consultaunificada.php",
            "description": "Consulta causas judiciales por RUT, nombre o rol.",
            "access": "público",
            "data": ["RUT", "Nombre", "Rol de causa", "Tribunal", "Estado", "Movimientos"],
        },
        {
            "name": "Registro Civil — Certificados",
            "url": "https://www.registrocivil.cl/",
            "description": "Certificados de nacimiento, matrimonio y defunción. Requiere pago y autenticación.",
            "access": "parcial",
            "data": ["Nombre", "Fecha de nacimiento", "Filiación", "Estado civil"],
        },
        {
            "name": "ChileAtiende — Trámites",
            "url": "https://www.chileatiende.gob.cl/",
            "description": "Guía de trámites y servicios públicos con enlaces a cada organismo.",
            "access": "público",
            "data": ["Trámites", "Requisitos", "Organismos", "Enlaces oficiales"],
        },
    ]},
    {"country": "Uruguay", "code": "UY", "status": "en desarrollo", "sources": [
        {
            "name": "DGI — Servicios en línea",
            "url": "https://servicios.dgi.gub.uy/serviciosenlinea",
            "description": "Consulta de datos registrales del contribuyente por RUC.",
            "access": "parcial",
            "data": ["RUC", "Denominación", "País de residencia", "Fecha de inscripción", "Estado"],
        },
        {
            "name": "Poder Judicial — Expedientes",
            "url": "https://expedientes.poderjudicial.gub.uy/",
            "description": "Consulta de expedientes judiciales por IUE.",
            "access": "público",
            "data": ["IUE", "Carátula", "Partes", "Tribunal", "Movimientos"],
        },
        {
            "name": "IMPO — Diario Oficial",
            "url": "https://www.impo.com.uy/diariooficial",
            "description": "Diario Oficial en línea: leyes, avisos, edictos y publicaciones.",
            "access": "público",
            "data": ["Leyes", "Avisos", "Edictos", "Publicaciones"],
        },
        {
            "name": "BPS — Consultas",
            "url": "https://www.bps.gub.uy/",
            "description": "Historia laboral, asignaciones y jubilaciones. Requiere autenticación.",
            "access": "parcial",
            "data": ["Historia laboral", "Asignaciones", "Jubilación", "Prestaciones"],
        },
    ]},
    {"country": "Brasil", "code": "BR", "status": "en desarrollo", "sources": [
        {
            "name": "Receita Federal — CPF",
            "url": "https://servicos.receita.fazenda.gov.br/servicos/cpf/consultasituacao/consultapublica.asp",
            "description": "Comprobante de situación cadastral del CPF.",
            "access": "público",
            "data": ["CPF", "Nombre", "Fecha de nacimiento", "Situación cadastral"],
        },
        {
            "name": "Receita Federal — CNPJ",
            "url": "https://solucoes.receita.fazenda.gov.br/servicos/cnpjreva/cnpjreva_solicitacao.asp",
            "description": "Comprobante de inscripción y situación cadastral del CNPJ.",
            "access": "público",
            "data": ["CNPJ", "Razón social", "Nombre fantasma", "Actividad", "Domicilio", "Situación"],
        },
        {
            "name": "Portal da Transparência",
            "url": "https://portaldatransparencia.gov.br/",
            "description": "Datos públicos de gastos, sanciones, servidores y beneficiarios.",
            "access": "público",
            "data": ["Sanciones", "Pagos", "Servidores", "Beneficiarios", "Contratos"],
        },
        {
            "name": "Imprensa Nacional — DOU",
            "url": "https://www.gov.br/imprensanacional/pt-br",
            "description": "Diario Oficial de la União: actos, contratos, avisos y publicaciones.",
            "access": "público",
            "data": ["Actos", "Contratos", "Avisos", "Publicaciones"],
        },
    ]},
    {"country": "España", "code": "ES", "status": "en desarrollo", "sources": [
        {
            "name": "Agencia Tributaria",
            "url": "https://www.agenciatributaria.gob.es/",
            "description": "Consulta de situación censal y datos fiscales. Requiere certificado o Cl@ve.",
            "access": "parcial",
            "data": ["NIF", "Situación censal", "Domicilio fiscal", "Actividades"],
        },
        {
            "name": "Catastro — Sede Electrónica",
            "url": "https://www.sedecatastro.gob.es/",
            "description": "Consulta y certificación de bienes inmuebles por dirección o referencia catastral.",
            "access": "público",
            "data": ["Referencia catastral", "Dirección", "Superficie", "Uso", "Año", "Titular (limitado)"],
        },
        {
            "name": "BOE — Boletín Oficial del Estado",
            "url": "https://www.boe.es/",
            "description": "Leyes, nombramientos, anuncios y actos publicados en el BOE.",
            "access": "público",
            "data": ["Leyes", "Nombramientos", "Anuncios", "Actos"],
        },
        {
            "name": "Seguridad Social",
            "url": "https://www.seg-social.es/",
            "description": "Vida laboral, prestaciones y situación de cotización. Requiere autenticación.",
            "access": "parcial",
            "data": ["Número de afiliación", "Vida laboral", "Prestaciones", "Cotizaciones"],
        },
    ]},
    {"country": "México", "code": "MX", "status": "en desarrollo", "sources": [
        {
            "name": "RENAPO — Consulta de CURP",
            "url": "https://www.gob.mx/curp/",
            "description": "Consulta la CURP por nombre y datos de nacimiento o por CURP.",
            "access": "público",
            "data": ["CURP", "Nombre", "Fecha de nacimiento", "Sexo", "Entidad de nacimiento"],
        },
        {
            "name": "SAT — Constancia de situación fiscal",
            "url": "https://www.sat.gob.mx/portal/public/tramites/constancia-de-situacion-fiscal",
            "description": "Constancia con RFC, régimen fiscal y domicilio. Requiere autenticación.",
            "access": "parcial",
            "data": ["RFC", "Régimen fiscal", "Domicilio fiscal", "Actividades"],
        },
        {
            "name": "DOF — Diario Oficial de la Federación",
            "url": "https://dof.gob.mx/",
            "description": "Leyes, decretos, avisos y nombramientos publicados en el DOF.",
            "access": "público",
            "data": ["Leyes", "Decretos", "Avisos", "Nombramientos"],
        },
        {
            "name": "IMSS — Consultas",
            "url": "https://www.imss.gob.mx/",
            "description": "Semanas cotizadas, prestaciones y datos laborales. Requiere CURP y autenticación.",
            "access": "parcial",
            "data": ["NSS", "Semanas cotizadas", "Prestaciones", "Datos laborales"],
        },
    ]},
]

INTRO = (
    "Directorio de páginas OSINT públicas organizadas por país. La idea es "
    "reunir en un solo lugar las fuentes oficiales y de consulta pública de "
    "cada país: por ejemplo, SETI AFIP en Argentina para ver monotributo, "
    "situación fiscal y constancia de inscripción."
)


@register_module(
    name="paises",
    label="Países",
    description="Fuentes OSINT por país. Módulo en desarrollo.",
    target_types={"text"},
    timeout=5,
)
def run(ctx: ModuleContext) -> ModuleResult:
    return ModuleResult.ok(
        module="paises",
        target=ctx.target.value,
        target_type=ctx.target.type.value,
        data={
            "status": "en desarrollo",
            "intro": INTRO,
            "countries": COUNTRIES,
            "note": (
                "Módulo informativo: todavía no consulta datos. Las fichas y "
                "enlaces de cada país se irán agregando en próximas versiones."
            ),
        },
        warnings=["Módulo en desarrollo: por ahora solo muestra el directorio de fuentes."],
    )
