import re
import unicodedata

from odoo import api, models
from odoo.tools import SQL

ROLES = {'customer': 'is_customer', 'supplier': 'is_supplier'}
MIN_LETTERS = 3
WHOLE_NAME = 5  # letras para reconocer un nombre guardado dentro de uno más largo: «Imprenta» en «Imprenta Internacional»
SHOWN = 5


def plain(text):
    """Solo letras y números, sin tildes: «Casa Sol», «casa.sol» y «CasaSol» son el mismo nombre."""
    letters = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', letters.lower())


class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Aquí y no en la vista: donde esté el autocompletado de Odoo, que manda a su servicio lo que se escribe, también se busca primero en lo propio."""
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'form':
            for node in arch.xpath("//h1/field[@name='name']"):
                node.set('widget', 'beflow_contact_name')
                node.set('class', f"{node.get('class', '')} o_field_text")  # el aspecto del campo de siempre
        return arch, view

    @api.model
    def known_contacts(self, name):
        """Los contactos que ya se llaman así, para usarlos en vez de crear otro."""
        typed = plain(name)
        if len(typed) < MIN_LETTERS:
            return []
        self.flush_model(['name', 'parent_id', 'active'])
        saved = SQL("regexp_replace(translate(lower(name), 'áéíóúüñ', 'aeiouun'), '[^a-z0-9]', '', 'g')")
        rows = self.env.execute_query(SQL(
            "SELECT id FROM res_partner WHERE active AND parent_id IS NULL AND (%(saved)s LIKE %(inside)s OR (length(%(saved)s) >= %(whole)s AND starts_with(%(typed)s, %(saved)s)))"
            " ORDER BY %(saved)s = %(typed)s DESC, length(name), id LIMIT 50",
            saved=saved, inside=f'%{typed}%', typed=typed, whole=WHOLE_NAME))
        found = {contact.id: contact for contact in self.search([('id', 'in', [row[0] for row in rows])])}  # solo los que esta persona puede ver
        return [found[row[0]]._as_known() for row in rows if row[0] in found][:SHOWN]

    def _as_known(self):
        roles = [label for field, label in (('is_customer', self.env._('Cliente')), ('is_supplier', self.env._('Proveedor'))) if self[field]]
        return {'id': self.id, 'name': self.name, 'detail': ' · '.join(filter(None, [' y '.join(roles), self.vat, self.city]))}

    def add_role(self, mode):
        """El contacto que ya existía pasa a ser también cliente o proveedor."""
        self.ensure_one()
        if mode in ROLES and not self[ROLES[mode]]:
            self[ROLES[mode]] = True
        return True
