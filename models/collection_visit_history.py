from odoo import models, fields


class CollectionVisitHistory(models.Model):
    _name = 'collection.visit.history'
    _description = 'Collection Visit History'
    _order = 'visit_date desc, id desc'

    route_line_id = fields.Many2one(
        'collection.route.line',
        string='Route Line',
        required=True,
        ondelete='cascade'
    )

    plan_id = fields.Many2one(
        'collection.plan',
        string='Collection Plan',
        related='route_line_id.plan_id',
        store=True
    )

    collector_id = fields.Many2one(
        'res.users',
        string='Collector',
        related='route_line_id.plan_id.collector_id',
        store=True
    )

    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        related='route_line_id.partner_id',
        store=True
    )

    invoice_id = fields.Many2one(
        'account.move',
        string='Invoice',
        related='route_line_id.invoice_id',
        store=True
    )

    visit_date = fields.Datetime(
        string='Visit Date',
        default=fields.Datetime.now,
        required=True
    )

    outstanding_amount = fields.Monetary(
        string='Outstanding',
        related='route_line_id.outstanding_amount',
        store=True
    )

    collected_amount = fields.Monetary(
        string='Collected Reported'
    )

    remaining_amount = fields.Monetary(
        string='Remaining'
    )

    currency_id = fields.Many2one(
        related='route_line_id.currency_id',
        store=True
    )

    visit_result = fields.Selection([
        ('success', 'Success'),
        ('partial', 'Partial Payment'),
        ('promise', 'Promise To Pay'),
        ('failed', 'Failed'),
        ('no_visit', 'No Visit'),
    ], string='Visit Result')

    promise_date = fields.Date(
        string='Promise Date'
    )

    next_followup_date = fields.Date(
        string='Next Follow Up'
    )

    note = fields.Text(
        string='Note'
    )