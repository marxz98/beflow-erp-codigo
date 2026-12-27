from odoo import SUPERUSER_ID, api
from odoo.addons.beflow_finance import rename


def migrate(cr, _version):
    rename(api.Environment(cr, SUPERUSER_ID, {}))
