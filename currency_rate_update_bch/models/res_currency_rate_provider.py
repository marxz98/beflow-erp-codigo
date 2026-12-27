import http.client
import json
import urllib.error
import urllib.request
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

# https://bchapi-am.developer.azure-api.net: indicator 97, EC-TCR-01, «Tipo de Cambio de Referencia», daily, in lempiras per dollar.
URL = "https://bchapi-am.azure-api.net/api/v1/indicadores/97/cifras?formato=json"
# The same answer for who has no key: BeFlow asks once a few hours, and its clients read it here. Only the newest day.
BEFLOW_URL = "https://www.justbeflow.com/api/tasa"
TIMEOUT = 30
MAX_ANSWER = 5_000_000
# Outside of this, it is a mistake and not an exchange rate: better the last good one.
SOUND = (15, 60)
# Holy Week and the holidays of December leave several days without a new one.
STALE_AFTER = timedelta(days=6)
# To start, even an old one is better than none, which is one lempira per dollar.
RECENT = timedelta(days=90)


class ResCurrencyRateProvider(models.Model):
    _name = "res.currency.rate.provider"
    _inherit = ["res.currency.rate.provider", "mail.activity.mixin"]

    service = fields.Selection(selection_add=[("BCH", "Banco Central de Honduras")], ondelete={"BCH": "set default"})
    bch_key = fields.Char(string="BCH Key", groups="account.group_account_manager", copy=False, help="Optional. Without it, BeFlow provides the rate of the Banco Central. It is free: https://bchapi-am.developer.azure-api.net")

    @api.model
    def _bch_start(self, company):
        """New systems are born with it. Without a rate, Odoo takes one dollar for one lempira and says nothing."""
        today = fields.Date.context_today(self)
        provider = self.search([("service", "=", "BCH"), ("company_id", "=", company.id)], limit=1) or self.create({
            "service": "BCH", "company_id": company.id, "currency_ids": [(6, 0, self.env.ref("base.USD").ids)], "last_successful_run": today - RECENT})
        try:
            provider.action_bch_connect()
        except UserError as error:
            return str(error)  # the daily task tries again, from the same day
        return "L %.4f" % self.env.ref("base.USD")._convert(1, company.currency_id, company, today, round=False)

    def action_bch_connect(self):
        """Asks for the last days and, if there is an answer, leaves it running every day."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        rates = self._obtain_rates("HNL", ["USD"], today - RECENT, today)
        if not rates:
            raise UserError(_("There are no recent rates of the Banco Central de Honduras."))
        self.sudo()._update(today - RECENT, today)  # who runs accounting may not write rates by hand
        newest = max(rates)
        if not self.env["res.currency.rate"].sudo().search_count([("name", "=", newest), ("currency_id.name", "=", "USD"), ("company_id", "=", self.company_id.id)]):
            raise UserError(_("The Banco Central de Honduras did not answer."))  # _update reports its failures in the chatter and goes on
        self.last_successful_run = newest
        self.sudo().company_id.currency_rates_autoupdate = True
        return {"type": "ir.actions.client", "tag": "display_notification", "params": {
            "type": "success", "message": _("The dollar is at L %(rate).4f since %(day)s, and it will be updated every day.", rate=rates[newest]["USD"]["inverted"], day=newest),
            "next": {"type": "ir.actions.client", "tag": "soft_reload"}}}

    def _get_supported_currencies(self):
        self.ensure_one()
        return ["HNL", "USD"] if self.service == "BCH" else super()._get_supported_currencies()

    def _obtain_rates(self, base_currency, currencies, date_from, date_to):
        self.ensure_one()
        if self.service != "BCH":
            return super()._obtain_rates(base_currency, currencies, date_from, date_to)
        if base_currency != "HNL" or "USD" not in currencies:
            raise UserError(_("The Banco Central de Honduras only gives the dollar in lempiras."))
        first, last = fields.Date.to_date(date_from), fields.Date.to_date(date_to)
        rates = {}
        for day, lempiras in self._bch_read(first, last):
            if first <= day <= last:
                if isinstance(lempiras, bool) or not isinstance(lempiras, (int, float)) or not SOUND[0] < lempiras < SOUND[1]:
                    raise UserError(_("The Banco Central de Honduras sent a rate that makes no sense for %s.", day))
                rates[fields.Date.to_string(day)] = {"USD": {"inverted": lempiras}}  # Odoo keeps dollars per lempira
        return rates

    def _bch_read(self, first=None, last=None):
        key = (self.sudo().bch_key or "").strip()
        period = f"&fechaInicio={first}&fechaFinal={last}" if first and last else ""
        request = urllib.request.Request(URL + period if key else BEFLOW_URL, headers={"Accept": "application/json", "User-Agent": "beflow-erp/1.0"})
        if key:
            request.add_unredirected_header("clave", key)
        source = _("The Banco Central de Honduras") if key else "BeFlow"
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                answer = response.read(MAX_ANSWER + 1)
        except urllib.error.HTTPError as error:
            raise UserError(_("%s did not accept the key.", source) if key and error.code in (401, 403) else _("%(source)s answered %(code)s.", source=source, code=error.code)) from None
        except (OSError, http.client.HTTPException):
            raise UserError(_("%s did not answer.", source)) from None
        if len(answer) > MAX_ANSWER:
            raise UserError(_("%s sent too much data.", source))
        try:
            # the documentation says «fecha» and the answers have said «Fecha»
            rows = [{name.lower(): value for name, value in row.items()} for row in json.loads(answer)]
            return [(fields.Date.to_date(row["fecha"][:10]), row["valor"]) for row in rows]
        except (AttributeError, KeyError, TypeError, ValueError):
            raise UserError(_("%s did not send a rate.", source)) from None

    @api.model
    def _scheduled_update(self):
        """A rate that stopped changing is worse than none: every invoice keeps using it and nobody notices."""
        for company in self.env["res.company"].search([("parent_id", "=", False), ("currency_id.name", "=", "HNL"), ("currency_rates_autoupdate", "=", True)]):
            if not self.with_context(active_test=False).search_count([("company_id", "=", company.id)]):
                self._bch_start(company)
        result = super()._scheduled_update()
        kind = "mail.mail_activity_data_warning"
        limit = fields.Date.context_today(self) - STALE_AFTER
        for provider in self.search([("service", "=", "BCH"), ("company_id.currency_rates_autoupdate", "=", True)]):
            pending = provider.activity_search([kind])
            if provider.last_successful_run and provider.last_successful_run >= limit:
                pending.unlink()
            elif not pending:
                provider.activity_schedule(kind, summary=_("The dollar has not been updated for days"), user_id=provider._who_is_told().id)
        return result

    def _who_is_told(self):
        """Not the two users of the installation, if there is a person: nobody reads what reaches them."""
        nobody = self.env.ref("base.user_root") | self.env.ref("base.user_admin")
        managers = self.env.ref("account.group_account_manager").all_user_ids.filtered(lambda user: user.active and not user.share and self.company_id in user.company_ids)
        return (self.create_uid - nobody).filtered("active") or (managers - nobody)[:1] or managers[:1] or self.env.user
