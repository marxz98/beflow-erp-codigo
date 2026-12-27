from . import models

NAMES = {
    'mis_builder_budget.mis_budget_by_account_menu': 'Presupuestos',
    'mis_builder_budget.mis_budget_by_account_act_window': 'Presupuestos',
    'mis_builder_budget.mis_budget_by_account_item_act_window': 'Presupuesto y ejecución',
    'account_reconcile_oca.menu_account_reconcile_model': 'Modelos de conciliación',
}


def rename(env):
    """El XML solo cambia el nombre original: la traducción que trae la OCA («Presupuestos MIS») seguiría a la vista."""
    for xmlid, name in NAMES.items():
        env.ref(xmlid).update_field_translations('name', {code: name for code, _label in env['res.lang'].get_installed()})
