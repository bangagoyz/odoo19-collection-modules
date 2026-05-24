{
    'name': 'Account Collection',
    'version': '1.0',
    'depends': [
        'account',
        'mail',
    ],
    'data': [
        'security/ir.model.access.csv',

        'data/sequence.xml',

        'views/collection_plan_views.xml',

        'views/collection_visit_history_views.xml',

        'views/collection_plan_action.xml',

        'views/menus.xml',

        'reports/collection_plan_report.xml',
        'reports/collection_plan_template.xml',
    ],
    'application': True,
}