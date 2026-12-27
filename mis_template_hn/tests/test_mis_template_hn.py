from odoo import Command
from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.tests import tagged


@tagged('post_install', '-at_install')
class TestFinancialStatements(AccountTestInvoicingCommon):
    @classmethod
    @AccountTestInvoicingCommon.setup_country('hn')
    @AccountTestInvoicingCommon.setup_chart_template('hn')
    def setUpClass(cls):
        super().setUpClass()

    def statement(self, name):
        instance = self.env.ref(f'mis_template_hn.{name}').sudo().copy({'company_id': self.env.company.id})
        rows = instance.with_company(self.env.company).compute()['body']
        return {row['label']: row['cells'][0].get('val') for row in rows if not row.get('parent_row_id')}

    def account(self, code):
        return self.env['account.account'].search([('code', '=', code), ('company_ids', 'in', self.env.company.id)], limit=1)

    def test_statements_add_up(self):
        bank = self.company_data['default_journal_bank'].default_account_id
        balances = {bank: 1450, self.account('1.3.04.01'): 800, self.account('5.1.01.01'): 200, self.account('6.2.01.01'): 50,
                    self.account('4.1.01.01'): -650, self.account('4.2.01.01'): -10, self.account('3.1.01.01'): -1840}
        self.env['account.move'].create({'move_type': 'entry', 'line_ids': [
            Command.create({'account_id': account.id, 'balance': amount}) for account, amount in balances.items()]}).action_post()
        income = self.statement('income_instance')
        self.assertEqual([income[label] for label in ('Ventas', 'Costo de ventas', 'Utilidad bruta', 'Gastos', 'Otros ingresos', 'Utilidad neta')],
                         [650, 200, 450, 50, 10, 410])
        balance = self.statement('balance_instance')
        self.assertEqual([balance[label] for label in ('Banco y efectivo', 'Inventario', 'Capital', 'Utilidad del ejercicio', 'Diferencia de cuadre')],
                         [1450, 800, 1840, 410, 0])

    def test_the_menu_opens_each_report(self):
        for name in ('income', 'balance'):
            action = self.env.ref(f'mis_template_hn.{name}_instance_action').run()
            report = self.env.ref(f'mis_template_hn.{name}_instance')
            self.assertEqual((action['res_id'], action['context'].get('active_model'), action['context'].get('active_id')), (report.id, 'mis.report.instance', report.id))
