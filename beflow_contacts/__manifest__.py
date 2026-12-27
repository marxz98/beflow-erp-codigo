{
    'name': 'BeFlow: contactos con roles',
    'version': '19.0.1.0.0',
    'summary': 'Cliente y proveedor como casillas del contacto, y los contactos existentes al escribir el nombre de uno nuevo',
    'category': 'Sales/Contacts',
    'license': 'AGPL-3',  # extiende partner_manual_rank, que lo es
    'author': 'BeFlow',
    'website': 'https://github.com/marxz98/beflow-erp-codigo/tree/main/beflow_contacts',
    'depends': ['contacts', 'partner_manual_rank'],
    'data': ['views/res_partner_views.xml'],
    'assets': {'web.assets_backend': ['beflow_contacts/static/src/*']},
    'installable': True,
}
