{
    'name': 'BeFlow: presupuestos y bancos',
    'version': '19.0.1.2.0',
    'summary': 'Presupuesto por cuenta con ejecución real y semáforo; reporte semanal de saldos vencidos; conciliación y carga de estados de cuenta, con los módulos de la OCA',
    'category': 'Accounting/Accounting',
    'license': 'AGPL-3',
    'author': 'BeFlow',
    'website': 'https://github.com/marxz98/beflow-erp-codigo/tree/main/beflow_finance',
    'depends': ['mis_builder_budget', 'account_reconcile_oca', 'account_statement_import_sheet_file_xlsx', 'account_statement_import_file_reconcile_oca'],
    'data': ['security/groups.xml', 'data/statement_format.xml', 'data/ir_cron.xml', 'views/budget_views.xml', 'views/bank_views.xml'],
    'post_init_hook': 'rename',
    'installable': True,
}
