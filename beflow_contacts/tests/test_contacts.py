from odoo.exceptions import AccessError
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestContacts(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'CasaSol Ensayo', 'is_company': True, 'city': 'Tegucigalpa'})

    def names(self, typed):
        return [row['name'] for row in self.env['res.partner'].known_contacts(typed)]

    def test_the_same_name_written_in_other_ways(self):
        for typed in ('CasaSol Ensayo', 'casa sol ens', 'CASA.SOL-ENSAYO', 'cásasol ensayo'):
            self.assertIn('CasaSol Ensayo', self.names(typed), typed)
        self.assertIn('CasaSol Ensayo', self.names('CasaSol Ensayo Internacional'))
        self.assertEqual(self.names('pu'), [], 'Con dos letras no se busca')
        self.assertEqual(self.names('%%%___'), [])

    def test_the_name_looks_for_what_exists(self):
        arch = self.env['res.partner'].get_view(self.env.ref('base.view_partner_form').id, 'form')['arch']
        self.assertEqual(arch.count('widget="beflow_contact_name"'), 2)

    def test_accents_saved_with_the_name(self):
        self.env['res.partner'].create({'name': 'Ferretería Ñandú Única'})
        self.assertEqual(self.names('ferreteria nandu unica'), ['Ferretería Ñandú Única'])

    def test_people_inside_a_company_and_archived_ones_are_not_offered(self):
        self.env['res.partner'].create([{'name': 'Zutano Ensayo', 'parent_id': self.partner.id}, {'name': 'Zutano Archivado', 'active': False}])
        self.assertEqual(self.names('Zutano'), [])

    def test_the_existing_contact_takes_the_role(self):
        self.partner.add_role('supplier')
        self.assertEqual((self.partner.is_supplier, self.partner.supplier_rank, self.partner.is_customer), (True, 1, False))
        self.partner.add_role('customer')
        self.assertEqual((self.partner.customer_rank, self.partner.supplier_rank), (1, 1))
        self.assertEqual(self.env['res.partner'].known_contacts('CasaSol Ensayo')[0]['detail'], 'Cliente y Proveedor · Tegucigalpa')
        self.partner.supplier_rank = 7
        self.partner.add_role('supplier')
        self.assertEqual(self.partner.supplier_rank, 7)

    def test_the_boxes_put_it_in_each_list(self):
        with Form(self.partner) as form:
            form.is_supplier = True
        self.assertIn(self.partner, self.env['res.partner'].search([('supplier_rank', '>', 0)]))
        self.assertNotIn(self.partner, self.env['res.partner'].search([('customer_rank', '>', 0)]))
        with Form(self.partner) as form:
            form.is_supplier = False
        self.assertEqual(self.partner.supplier_rank, 0)

    def test_a_new_vendor_and_a_plain_contact(self):
        action = self.env['ir.actions.act_window']._for_xml_id('account.res_partner_action_supplier')
        from ast import literal_eval
        with Form(self.env['res.partner'].with_context(**{key: value for key, value in literal_eval(action['context']).items() if not key.startswith('search_')})) as form:
            form.name = 'Proveedor nuevo de ensayo'
        self.assertEqual((form.record.is_supplier, form.record.is_customer), (True, False))
        with Form(self.env['res.partner']) as form:
            form.name = 'Solo contacto de ensayo'
        self.assertEqual((form.record.is_supplier, form.record.is_customer), (False, False))

    def test_only_what_each_person_may_see_and_change(self):
        reader = new_test_user(self.env, 'lectura', groups='base.group_user')
        with self.assertRaises(AccessError):
            self.partner.with_user(reader).add_role('supplier')
        self.env['ir.rule'].create({'name': 'ninguno', 'model_id': self.env['ir.model']._get_id('res.partner'), 'domain_force': "[('id', '!=', %d)]" % self.partner.id, 'groups': [(6, 0, self.env.ref('base.group_user').ids)]})
        self.assertEqual(self.env['res.partner'].with_user(reader).known_contacts('CasaSol Ensayo'), [])
