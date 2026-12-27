{
    "name": "Tipo de cambio del Banco Central de Honduras",
    "version": "19.0.1.1.0",
    "category": "Financial Management/Configuration",
    "license": "AGPL-3",
    "summary": "Tipo de Cambio de Referencia del dólar, cada día, desde la API oficial del BCH o por medio de BeFlow",
    "author": "BeFlow",
    "website": "https://github.com/marxz98/beflow-erp-codigo/tree/main/currency_rate_update_bch",
    "depends": ["currency_rate_update"],
    "data": ["security/ir.model.access.csv", "views/res_currency_rate_provider_views.xml"],
    "installable": True,
}
