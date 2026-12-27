import http.client
import io
import json
import urllib.error
import urllib.request
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger

LOG = "odoo.addons.currency_rate_update.models.res_currency_rate_provider"


@tagged("post_install", "-at_install")
class TestBch(TransactionCase):
    """El dólar de cada día según el Banco Central de Honduras."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.usd, cls.hnl = cls.env.ref("base.USD"), cls.env.ref("base.HNL")
        (cls.usd | cls.hnl).active = True
        cls.company = cls.env["res.company"].create({"name": "Hondureña", "currency_id": cls.hnl.id, "currency_rates_autoupdate": True})
        cls.env.user.company_ids |= cls.company
        cls.env = cls.env(context={**cls.env.context, "allowed_company_ids": cls.company.ids})
        cls.today = fields.Date.context_today(cls.env.user)
        cls.provider = cls.env["res.currency.rate.provider"].create({
            "service": "BCH", "company_id": cls.company.id, "currency_ids": [(6, 0, cls.usd.ids)], "bch_key": "secreta", "last_successful_run": cls.today - timedelta(days=3)})

    def _run(self, *values, error=None):
        """Corre la tarea diaria con lo que contesta el BCH: [(días atrás, lempiras)], del más nuevo al más viejo."""
        answer = json.dumps([{"IndicadorId": 97, "Fecha": f"{self.today - timedelta(days=ago)}T00:00:00Z", "Valor": value} for ago, value in values]).encode()
        with patch.object(urllib.request, "urlopen", side_effect=error, return_value=io.BytesIO(answer)) as call, mute_logger(LOG):
            self.provider._scheduled_update()
        return call

    def _lempiras(self, ago=0):
        return round(self.usd._convert(1, self.hnl, self.company, self.today - timedelta(days=ago), round=False), 4)

    def test_each_day_gets_its_rate(self):
        call = self._run((0, 26.9010), (1, 26.8950), (90, 25.1))
        self.assertEqual((self._lempiras(), self._lempiras(1)), (26.9010, 26.8950))
        self.assertEqual(self.provider.last_successful_run, self.today)
        self.assertEqual(self.env["res.currency.rate"].search_count([("company_id", "=", self.company.id)]), 2, "Lo viejo no se vuelve a guardar")
        request = call.call_args.args[0]
        self.assertNotIn("secreta", request.full_url)
        self.assertEqual(request.get_header("Clave"), "secreta")
        self.assertIn("&fechaInicio=", request.full_url, "Se pide solo lo que falta")

    def test_the_fields_may_come_in_lower_case(self):
        row = json.dumps([{"id": 1, "indicadorId": 97, "fecha": f"{self.today}T00:00:00", "valor": 26.9}]).encode()
        with patch.object(urllib.request, "urlopen", return_value=io.BytesIO(row)), mute_logger(LOG):
            self.provider._scheduled_update()
        self.assertEqual(self._lempiras(), 26.9)

    def test_connecting_tries_the_key_and_leaves_it_running(self):
        self.company.currency_rates_autoupdate = False
        user = new_test_user(self.env, "contador", groups="account.group_account_manager", company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        provider = self.provider.with_user(user)
        with patch.object(urllib.request, "urlopen", side_effect=urllib.error.HTTPError("u", 401, "no", {}, None)), self.assertRaises(UserError):
            provider.action_bch_connect()
        self.assertFalse(self.company.currency_rates_autoupdate)
        rows = json.dumps([{"Fecha": f"{self.today}T00:00:00Z", "Valor": 26.901}]).encode()
        with patch.object(urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(rows)):
            said = provider.action_bch_connect()
        self.assertIn("26.9010", said["params"]["message"])
        self.assertEqual((self.company.currency_rates_autoupdate, self._lempiras()), (True, 26.901))

    def test_connecting_does_not_say_yes_if_the_rates_were_not_saved(self):
        self.company.currency_rates_autoupdate = False
        good = json.dumps([{"IndicadorId": 97, "Fecha": f"{self.today}T00:00:00Z", "Valor": 26.9}]).encode()
        with patch.object(urllib.request, "urlopen", side_effect=[io.BytesIO(good), OSError()]), mute_logger(LOG), self.assertRaises(UserError):
            self.provider.action_bch_connect()
        self.assertFalse(self.company.currency_rates_autoupdate)

    def test_a_weekend_keeps_the_last_one(self):
        self._run((1, 26.8950))
        self._run((1, 26.8950))
        self.assertEqual((self._lempiras(), self.provider.last_successful_run), (26.8950, self.today - timedelta(days=1)))

    def test_what_makes_no_sense_is_not_saved(self):
        for bad in (0, 2.69, 269.01, "26.9", None, True):
            self._run((0, bad))
        self.assertFalse(self.env["res.currency.rate"].search([("company_id", "=", self.company.id)]))
        self.assertTrue(self.provider.message_ids)

    def test_errors_are_told_without_the_key(self):
        for error, said in ((urllib.error.HTTPError("u", 401, "no", {}, None), "key"), (urllib.error.HTTPError("u", 500, "no", {}, None), "500"), (TimeoutError(), "did not answer")):
            with patch.object(urllib.request, "urlopen", side_effect=error), self.assertRaises(UserError) as caught:
                self.provider._bch_read()
            self.assertIn(said, str(caught.exception))
            self.assertNotIn("secreta", str(caught.exception))

    def test_a_dollar_that_stopped_is_told_once(self):
        self.provider.last_successful_run = self.today - timedelta(days=8)
        for _round in range(2):
            self._run(error=TimeoutError())
        self.assertEqual(len(self.provider.activity_ids), 1)
        self._run((0, 26.9))
        self.assertFalse(self.provider.activity_ids)

    def test_a_new_system_starts_with_the_dollar_and_without_a_key(self):
        company = self.env["res.company"].create({"name": "Cliente", "currency_id": self.hnl.id})
        self.assertEqual(self.usd._convert(100, self.hnl, company, self.today), 100, "Lo que se corrige: un dólar por un lempira")
        friday = [{"fecha": f"{self.today - timedelta(days=4)}", "valor": 26.8305}]
        with patch.object(urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps(friday).encode())) as call:
            self.assertEqual(self.env["res.currency.rate.provider"]._bch_start(company), "L 26.8305")
            self.env["res.currency.rate.provider"]._bch_start(company)
        request = call.call_args.args[0]
        self.assertEqual((request.full_url, request.get_header("Clave")), ("https://www.justbeflow.com/api/tasa", None))
        for ago in (0, 4, 30):
            self.assertEqual(self.usd._convert(100, self.hnl, company, self.today - timedelta(days=ago)), 2683.05)
        self.assertEqual(self.env["res.currency.rate.provider"].search_count([("company_id", "=", company.id)]), 1)

    def test_a_system_born_without_an_answer_gets_it_with_the_daily_task(self):
        company = self.env["res.company"].create({"name": "Cliente", "currency_id": self.hnl.id})
        for answer in ({"side_effect": TimeoutError()}, {"side_effect": http.client.IncompleteRead(b"")}, {"return_value": io.BytesIO(b"<html>")}, {"return_value": io.BytesIO(b'{"a": 1}')}, {"return_value": io.BytesIO(b"[]")}):
            with patch.object(urllib.request, "urlopen", **answer), mute_logger(LOG):
                self.assertNotIn("L ", self.env["res.currency.rate.provider"]._bch_start(company))
        provider = self.env["res.currency.rate.provider"].search([("company_id", "=", company.id)])
        with patch.object(urllib.request, "urlopen", side_effect=TimeoutError()), mute_logger(LOG):
            provider._scheduled_update()
        self.assertEqual(len(provider.activity_ids), 1, "Sin ningún tipo de cambio no se esperan seis días para avisar")
        friday = json.dumps([{"fecha": f"{self.today - timedelta(days=4)}", "valor": 26.8305}]).encode()
        with patch.object(urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(friday)), mute_logger(LOG):
            provider._scheduled_update()
        self.assertEqual(self.usd._convert(100, self.hnl, company, self.today), 2683.05)
        self.assertFalse(provider.activity_ids)

    def test_a_company_added_later_also_gets_it(self):
        company = self.env["res.company"].create({"name": "Sucursal aparte", "currency_id": self.hnl.id})
        off = self.env["res.company"].create({"name": "Sin actualización", "currency_id": self.hnl.id, "currency_rates_autoupdate": False})
        old = json.dumps([{"fecha": f"{self.today - timedelta(days=40)}", "valor": 26.5}]).encode()
        with patch.object(urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(old)), mute_logger(LOG):
            self.env["res.currency.rate.provider"]._scheduled_update()
        self.assertEqual(self.usd._convert(100, self.hnl, company, self.today), 2650, "Uno viejo es mejor que ninguno")
        providers = self.env["res.currency.rate.provider"].search([("company_id", "in", (company | off).ids)])
        self.assertEqual(providers.company_id, company)
        self.assertEqual(len(providers.activity_ids), 1, "Pero se avisa que es viejo")

    def test_the_warning_goes_to_a_person(self):
        person = new_test_user(self.env, "contadora", groups="account.group_account_manager", company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        admin = self.env.ref("base.user_admin")
        admin.write({"name": "Administrator", "company_ids": [(4, self.company.id)], "group_ids": [(4, self.env.ref("account.group_account_manager").id)]})
        self.provider.unlink()
        for installer in (self.env.ref("base.user_root"), admin):
            provider = self.env["res.currency.rate.provider"].with_user(installer).sudo().create({"service": "BCH", "company_id": self.company.id, "currency_ids": [(6, 0, self.usd.ids)]})
            self.assertEqual(provider._who_is_told(), person)
            provider.unlink()

    def test_only_who_runs_accounting_reads_the_key(self):
        user = new_test_user(self.env, "cobros", groups="account.group_account_invoice", company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        with self.assertRaises(AccessError):
            self.provider.with_user(user).read(["bch_key"])
