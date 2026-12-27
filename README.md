# BeFlow ERP — módulos con licencia AGPL-3

Código fuente de los módulos con licencia AGPL-3 que forman parte de BeFlow ERP, sobre Odoo 19
Community. Se publica por la sección 13 de la licencia: quien usa el sistema por la red puede
obtener el código que corre. En el sistema, **Acerca de BeFlow** enlaza a cada uno.

Cada commit de este repositorio es la copia de un commit desplegado, indicado en su mensaje.

## Contabilidad y contactos

| Módulo | Qué hace |
|---|---|
| `beflow_finance` | Presupuesto por cuenta con su ejecución, reporte semanal de saldos vencidos y carga de estados de cuenta. |
| `mis_template_hn` | Estado de resultados y balance general para el plan de cuentas de Honduras. |
| `currency_rate_update_bch` | Tipo de cambio de referencia del Banco Central de Honduras, cada día. |
| `beflow_contacts` | Cliente y proveedor como casillas del contacto, y aviso al escribir un nombre que ya existe. |

## Renta de flota

| Módulo | Qué hace |
|---|---|
| `fleet_rental` | Módulo de Cybrosys (AGPL-3), sin cambios de código; repo, commit y cambios locales en `fleet_rental/UPSTREAM`. |
| `beflow_fleet_rental_fixes` | Correcciones a `fleet_rental` por herencia: reservas, facturación, cierre y permisos. |
| `beflow_fleet_rental_ext` | Tarifa por día o por horas de motor, cargo de contrato, equipo y operador, calendario de disponibilidad. |
| `beflow_fleet_rental_traccar` | Toma las horas de motor del GPS. Necesita `fleet_traccar` (LGPL-3), de [traccar/traccar-odoo](https://github.com/traccar/traccar-odoo). |

## Instalación

Copiar las carpetas en el `addons_path` de un Odoo 19 Community e instalar el módulo deseado.
Los de contabilidad y contactos dependen de módulos de la [Odoo Community Association](https://github.com/OCA),
que se usan sin cambios. `OCA.lock` indica el repositorio y el commit exacto de cada uno.
Para renta de flota, `beflow_fleet_rental_ext` instala también `fleet_rental` y `beflow_fleet_rental_fixes`.

## Licencia

AGPL-3, ver `LICENSE`. `fleet_rental` © Cybrosys Techno Solutions; los demás © BeFlow.
