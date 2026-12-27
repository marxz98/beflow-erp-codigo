from odoo import SUPERUSER_ID, api

NAMES = {'Este mes': 'Mes actual', 'Este año': 'Año actual', 'Hoy': 'A la fecha'}


def migrate(cr, version):
    """Las columnas son noupdate: solo cambia la que conserva el nombre anterior."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid in ('income_instance', 'balance_instance'):
        report = env.ref(f'mis_template_hn.{xmlid}', raise_if_not_found=False)
        for period in report.period_ids if report else ():
            period.name = NAMES.get(period.name, period.name)
