from datetime import date

from freezegun import freeze_time

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.tests import Form, tagged


@tagged('post_install', '-at_install')
class TestBudget(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.budget = cls.env['mis.budget.by.account'].create({'name': '2030', 'date_from': '2030-01-01', 'date_to': '2030-12-31'})
        cls.expense, cls.income = cls.company_data['default_account_expense'], cls.company_data['default_account_revenue']

    def _item(self, account, planned, **values):
        return self.env['mis.budget.by.account.item'].create({
            'budget_id': self.budget.id, 'account_id': account.id, 'planned': planned, 'date_from': '2030-01-01', 'date_to': '2030-12-31', **values})

    def _bill(self, amount, kind='in_invoice', day='2030-06-15', post=True):
        return self.init_invoice(kind, invoice_date=day, amounts=[amount], post=post)

    def test_amounts_are_written_as_positive(self):
        spend, earn = self._item(self.expense, 1000), self._item(self.income, 5000)
        self.assertEqual((spend.debit, spend.credit, earn.debit, earn.credit), (1000, 0, 0, 5000))
        self.assertEqual((spend.planned, earn.planned), (1000, 5000))

    def test_the_light_follows_the_posted_spending_of_the_period(self):
        item = self._item(self.expense, 1000)
        for amount, light, total in ((700, 'good', 700), (150, 'near', 850), (150, 'near', 1000), (1, 'bad', 1001)):
            self._bill(amount)
            item.invalidate_recordset()
            self.assertEqual((item.actual, item.light), (total, light))
        self.assertEqual(item.available, -1)
        self._bill(500, post=False)
        self._bill(500, day='2031-01-02')
        item.invalidate_recordset()
        self.assertEqual(item.actual, 1001, 'Ni borradores ni otros períodos')

    def test_income_is_compared_with_what_should_have_come_in(self):
        item = self._item(self.income, 3650)
        self._bill(1500, 'out_invoice', '2030-02-10')
        for day, light in (('2030-05-01', 'good'), ('2030-06-20', 'near'), ('2030-12-31', 'bad')):
            with freeze_time(day):
                item.invalidate_recordset()
                self.assertEqual(item.light, light, day)

    def test_a_new_line_covers_the_whole_budget(self):
        view = 'mis_builder_budget.mis_budget_by_account_item_list_view'
        with Form(self.env['mis.budget.by.account.item'].with_context(default_budget_id=self.budget.id), view=view) as line:
            line.account_id = self.income
            line.planned = 200
        item = line.record
        self.assertEqual((item.date_from, item.date_to, item.credit), (date(2030, 1, 1), date(2030, 12, 31), 200))

    def test_an_empty_budget_line_does_not_break(self):
        item = self._item(self.expense, 0)
        self.assertEqual((item.progress, item.light), (0, 'good'))
        self._bill(10)
        item.invalidate_recordset()
        self.assertEqual(item.light, 'bad')

    def test_who_runs_accounting_can_reconcile(self):
        self.assertIn(self.env.ref('account.group_account_user'), self.env.ref('account.group_account_manager').all_implied_ids)
