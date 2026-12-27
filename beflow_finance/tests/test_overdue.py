from datetime import date

from freezegun import freeze_time

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.tests import tagged

TODAY = date(2030, 3, 4)


@tagged('post_install', '-at_install')
class TestOverdue(AccountTestInvoicingCommon):

    def _invoice(self, partner, amount, due, kind='out_invoice'):
        move = self.init_invoice(kind, partner=partner, invoice_date='2030-01-01', amounts=[amount])
        move.invoice_payment_term_id = False
        move.invoice_date_due = due
        move.action_post()
        return move

    def _report(self):
        before = self.env['mail.message'].search([], limit=1, order='id desc').id or 0
        with freeze_time('2030-03-04 13:00:00'):
            self.env['res.company']._cron_overdue_report()
        return self.env['mail.message'].search([('id', '>', before), ('subject', 'like', 'Cobros vencidos')])

    def test_each_customer_with_what_is_overdue_net_of_credits(self):
        company = self.company_data['company']
        self._invoice(self.partner_a, 1000, '2030-02-02')
        self._invoice(self.partner_a, 500, '2030-02-20')
        self._invoice(self.partner_a, 300, '2030-02-20', 'out_refund')
        self._invoice(self.partner_a, 9000, '2030-04-01')
        self._invoice(self.partner_b, 2000, '2030-03-01')
        self.assertEqual(company._overdue_customers(TODAY), [(self.partner_b, 2000, date(2030, 3, 1)), (self.partner_a, 1200, date(2030, 2, 2))])

    def test_what_is_due_today_or_was_paid_is_not_overdue(self):
        self._invoice(self.partner_a, 1000, '2030-03-04')
        paid = self._invoice(self.partner_b, 2000, '2030-02-01')
        self.env['account.payment.register'].with_context(active_model='account.move', active_ids=paid.ids).create({})._create_payments()
        self.assertEqual(self.company_data['company']._overdue_customers(TODAY), [])

    def test_it_reaches_who_runs_accounting_and_never_the_customer(self):
        self._invoice(self.partner_a, 1000, '2030-02-02')
        message = self._report().filtered(lambda m: self.partner_a.display_name in m.body)
        self.assertEqual(len(message), 1)
        self.assertIn(self.env.user.partner_id, message.notified_partner_ids | message.partner_ids)
        self.assertNotIn(self.partner_a, message.notified_partner_ids | message.partner_ids)
        self.assertIn('30 días', message.body)

    def test_without_overdue_there_is_no_report(self):
        self._invoice(self.partner_a, 1000, '2030-04-01')
        self.assertFalse(self._report().filtered(lambda m: self.partner_a.display_name in m.body))
