from odoo import api, fields, models

# Desde aquí el gasto se acerca a su límite, y por debajo de aquí el ingreso va atrasado.
NEAR = 0.80
# Las cuentas que crecen por el haber: su presupuesto se escribe en positivo, como los demás.
CREDIT_GROUPS = ('income', 'liability', 'equity')


class MisBudgetByAccountItem(models.Model):
    _inherit = 'mis.budget.by.account.item'

    planned = fields.Monetary(string='Presupuesto', compute='_compute_planned', inverse='_inverse_planned', currency_field='company_currency_id')
    actual = fields.Monetary(string='Ejecutado', compute='_compute_actual', currency_field='company_currency_id', help='Asientos publicados de la cuenta en el período.')
    available = fields.Monetary(string='Diferencia', compute='_compute_actual', currency_field='company_currency_id')
    progress = fields.Float(string='Avance', compute='_compute_actual')
    light = fields.Selection([('good', 'En orden'), ('near', 'Atención'), ('bad', 'Fuera de presupuesto')], string='Estado', compute='_compute_actual')

    @api.model
    def default_get(self, fields_list):
        """Una línea nueva cubre todo el período del presupuesto; se acorta solo si hace falta."""
        values = super().default_get(fields_list)
        budget = self.env['mis.budget.by.account'].browse(values.get('budget_id') or self.env.context.get('default_budget_id'))
        for name in ('date_from', 'date_to'):
            if name in fields_list and budget and not values.get(name):
                values[name] = budget[name]
        return values

    def _sign(self):
        return -1 if self.account_id.internal_group in CREDIT_GROUPS else 1

    @api.depends('debit', 'credit', 'account_id')
    def _compute_planned(self):
        for item in self:
            item.planned = (item.debit - item.credit) * item._sign()

    @api.onchange('planned', 'account_id')
    def _inverse_planned(self):
        for item in self:
            balance = item.planned * item._sign()
            item.debit, item.credit = max(balance, 0), max(-balance, 0)

    @api.depends('planned', 'account_id', 'date_from', 'date_to', 'company_id')
    @api.depends_context('tz')
    def _compute_actual(self):
        today = fields.Date.context_today(self)
        for (company, start, end), items in self.grouped(lambda i: (i.company_id, i.date_from, i.date_to)).items():
            spent = {} if not (start and end) else dict(self.env['account.move.line']._read_group(
                [('company_id', '=', company.id), ('account_id', 'in', items.account_id.ids), ('date', '>=', start), ('date', '<=', end), ('parent_state', '=', 'posted')],
                ['account_id'], ['balance:sum']))
            elapsed = min(max((today - start).days + 1, 0) / ((end - start).days + 1), 1) if start and end and end >= start else 0
            for item in items:
                item.actual = spent.get(item.account_id._origin, 0) * item._sign()
                item.available = item.planned - item.actual
                item.progress = item.actual / item.planned if item.planned else 0
                item.light = item._light(elapsed)

    def _light(self, elapsed):
        """El gasto se compara con su límite; el ingreso, con lo que ya debería haber entrado a esta fecha."""
        if self.account_id.internal_group == 'income':
            expected = self.planned * elapsed
            return 'good' if self.actual >= expected else 'near' if self.actual >= expected * NEAR else 'bad'
        if self.company_currency_id.compare_amounts(self.actual, self.planned) > 0:
            return 'bad'
        return 'near' if self.planned and self.actual >= self.planned * NEAR else 'good'
