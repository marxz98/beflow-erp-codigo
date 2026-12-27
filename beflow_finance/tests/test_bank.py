import base64
import io

import openpyxl

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.tests import tagged


@tagged('post_install', '-at_install')
class TestBank(AccountTestInvoicingCommon):
    """Del estado de cuenta en Excel a la nota de cobro pagada."""

    def _import(self, *rows):
        book = openpyxl.Workbook()
        for row in (('Fecha', 'Descripción', 'Referencia', 'Débito', 'Crédito', 'Saldo'), *rows):
            book.active.append(row)
        content = io.BytesIO()
        book.save(content)
        journal = self.company_data['default_journal_bank']
        self.env['account.statement.import'].with_context(journal_id=journal.id).create({
            'statement_file': base64.b64encode(content.getvalue()), 'statement_filename': 'estado.xlsx',
            'sheet_mapping_id': self.env.ref('beflow_finance.statement_format').id,
        }).import_file_button()
        return self.env['account.bank.statement.line'].search([('journal_id', '=', journal.id)], order='date, id')

    def test_the_statement_is_loaded_and_the_deposit_pays_the_invoice(self):
        invoice = self.init_invoice('out_invoice', partner=self.partner_a, invoice_date='2030-01-05', amounts=[1500], post=True)
        lines = self._import(('10/01/2030', 'DEPOSITO CLIENTE', invoice.name, None, '1,500.00', '1,500.00'), ('11/01/2030', 'COMISION', 'X1', '25.50', None, '1,474.50'))
        self.assertEqual(lines.mapped('amount'), [1500, -25.5])
        deposit, fee = lines
        receivable = invoice.line_ids.filtered(lambda l: l.account_type == 'asset_receivable')
        if not deposit.is_reconciled:
            deposit.add_account_move_line_id = receivable
            deposit._onchange_add_account_move_line_id()
            deposit.reconcile_bank_line()
        self.assertTrue(deposit.is_reconciled)
        self.assertEqual((invoice.amount_residual, invoice.payment_state), (0, 'paid'))
        self.assertFalse(fee.is_reconciled)
