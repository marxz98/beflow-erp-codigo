from markupsafe import Markup

from odoo import api, fields, models
from odoo.tools import format_amount, format_date


class ResCompany(models.Model):
    _inherit = 'res.company'

    def _overdue_customers(self, today):
        """Lo vencido de cada cliente, neto de sus pagos y notas de crédito sin aplicar: [(cliente, vencido, fecha más antigua)]."""
        self.ensure_one()
        groups = self.env['account.move.line']._read_group([
            ('company_id', '=', self.id), ('parent_state', '=', 'posted'), ('account_type', '=', 'asset_receivable'), ('partner_id', '!=', False),
            ('amount_residual', '!=', 0), ('date_maturity', '<', today)], ['partner_id'], ['amount_residual:sum', 'date_maturity:min'])
        totals = {}
        for partner, amount, oldest in groups:
            total, since = totals.get(partner.commercial_partner_id, (0, oldest))
            totals[partner.commercial_partner_id] = (total + amount, min(since, oldest))
        rows = [(partner, amount, since) for partner, (amount, since) in totals.items() if self.currency_id.compare_amounts(amount, 0) > 0]
        return sorted(rows, key=lambda row: -row[1])

    @api.model
    def _cron_overdue_report(self):
        """Cada lunes, a quien lleva la contabilidad. A los clientes no se les escribe: eso lo decide una persona."""
        for company in self.search([]):
            managers = self.env.ref('account.group_account_manager').all_user_ids.filtered(lambda u: u.active and not u.share and company in u.company_ids and u.id != self.env.ref('base.user_root').id)
            for lang, users in managers.grouped('lang').items():
                company = company.with_context(lang=lang, tz=users[0].tz or 'America/Tegucigalpa')
                today = fields.Date.context_today(company)
                rows = company._overdue_customers(today)
                if rows:
                    self.env['mail.thread'].with_company(company).message_notify(
                        partner_ids=users.partner_id.ids, author_id=company.partner_id.id, subject=f'Cobros vencidos al {format_date(company.env, today)}',
                        body=company._overdue_body(rows, today), email_layout_xmlid='mail.mail_notification_light')

    def _overdue_body(self, rows, today):
        money = lambda amount: format_amount(self.env, amount, self.currency_id)
        cell = Markup('<td style="padding:6px 14px 6px 0;border-bottom:1px solid #d5dcd8">%s</td>')
        right = Markup('<td style="padding:6px 0;border-bottom:1px solid #d5dcd8;text-align:right">%s</td>')
        lines = Markup().join(
            Markup('<tr>%s%s%s</tr>') % (
                cell % (Markup('<a href="/odoo/res.partner/%s">%s</a>') % (partner.id, partner.display_name)),
                cell % f'{(today - since).days} días', right % money(amount))
            for partner, amount, since in rows)
        return Markup(
            '<p>Total vencido: <strong>%s</strong>, de %s.</p><table style="border-collapse:collapse"><thead><tr>%s%s%s</tr></thead><tbody>%s</tbody></table>') % (
            money(sum(amount for _partner, amount, _since in rows)), '1 cliente' if len(rows) == 1 else f'{len(rows)} clientes',
            cell % Markup('<strong>Cliente</strong>'), cell % Markup('<strong>Desde hace</strong>'), right % Markup('<strong>Vencido</strong>'), lines)
