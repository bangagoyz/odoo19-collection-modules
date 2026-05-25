from odoo import models, fields, api
from odoo.exceptions import UserError


class CollectionPlan(models.Model):
    _name = 'collection.plan'
    _description = 'Collection Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        required=True,
        copy=False,
        default='New'
    )

    date = fields.Date(
        default=fields.Date.today
    )

    collector_id = fields.Many2one(
        'res.users',
        string='Collector',
        required=True
    )

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('assigned', 'Assigned'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')
    ], default='draft', tracking=True)

    route_line_ids = fields.One2many(
        'collection.route.line',
        'plan_id',
        string='Route Lines'
    )

    total_outstanding = fields.Monetary(
        compute='_compute_amounts',
        store=True
    )

    total_collected = fields.Monetary(
        compute='_compute_amounts',
        store=True
    )

    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id
    )

    achievement_percent = fields.Float(
        compute='_compute_achievement',
        store=True
    )

    total_visit_count = fields.Integer(
        compute='_compute_visit_stats'
    )

    success_visit_count = fields.Integer(
        compute='_compute_visit_stats'
    )

    failed_visit_count = fields.Integer(
        compute='_compute_visit_stats'
    )

    success_rate = fields.Float(
        compute='_compute_visit_stats'
    )

    @api.model_create_multi
    def create(self, vals_list):

        for vals in vals_list:

            if vals.get('name', 'New') == 'New':

                vals['name'] = self.env[
                    'ir.sequence'
                ].next_by_code(
                    'collection.plan'
                ) or 'New'

        return super().create(vals_list)
    
    @api.depends('route_line_ids.visit_result')
    def _compute_visit_stats(self):

        for rec in self:

            success = rec.route_line_ids.filtered(
                lambda x: x.visit_result in [
                    'success',
                    'partial'
                ]
            )

            failed = rec.route_line_ids.filtered(
                lambda x: x.visit_result == 'failed'
            )

            visited = rec.route_line_ids.filtered(
                lambda x: x.visit_result != 'no_visit'
            )

            rec.success_visit_count = len(success)

            rec.failed_visit_count = len(failed)

            rec.total_visit_count = len(visited)

            if rec.total_visit_count:

                rec.success_rate = (
                    rec.success_visit_count
                    / rec.total_visit_count
                ) * 100

            else:

                rec.success_rate = 0

    @api.depends('route_line_ids.outstanding_amount',
                 'route_line_ids.collected_amount')
    def _compute_amounts(self):
        for rec in self:
            rec.total_outstanding = sum(
                rec.route_line_ids.mapped('outstanding_amount')
            )

            rec.total_collected = sum(
                rec.route_line_ids.mapped('collected_amount')
            )

    @api.depends('total_outstanding', 'total_collected')
    def _compute_achievement(self):
        for rec in self:
            if rec.total_outstanding:
                rec.achievement_percent = (
                    rec.total_collected /
                    rec.total_outstanding
                ) * 100
            else:
                rec.achievement_percent = 0

    def action_assign(self):

        for rec in self:

            if not rec.route_line_ids:
                raise UserError(
                    'You cannot assign this collection plan because there are no route lines.'
                )

            incomplete_lines = rec.route_line_ids.filtered(
                lambda line: not line.partner_id or not line.invoice_id
            )

            if incomplete_lines:
                raise UserError(
                    'All route lines must have Customer and Invoice before assigning this collection plan.'
                )

            rec.state = 'assigned'

            rec.message_post(
                body="""
                <b>Collection Plan Assigned</b><br/>
                This collection plan has been assigned to the collector.
                """,
                body_is_html=True,
                subtype_xmlid='mail.mt_note'
            )

    def action_start(self):
        self.state = 'in_progress'

    def action_done(self):

        for rec in self:

            if not rec.route_line_ids:
                raise UserError(
                    'You cannot mark this collection plan as done because there are no route lines.'
                )

            not_success_lines = rec.route_line_ids.filtered(
                lambda line: line.visit_result != 'success'
            )

            if not_success_lines:
                raise UserError(
                    'You cannot mark this collection plan as done. All route lines must have Success visit result.'
                )

            rec.state = 'done'

            rec.message_post(
                body="""
                <b>Collection Plan Completed</b><br/>
                All route lines have been successfully collected.
                """,
                body_is_html=True,
                subtype_xmlid='mail.mt_note'
            )

    def action_cancel(self):

        for rec in self:

            if rec.state == 'done':
                raise UserError(
                    'Done collection plan cannot be cancelled.'
                )

            rec.state = 'cancel'

            rec.message_post(
                body="""
                <b>Collection Plan Cancelled</b><br/>
                This collection plan has been cancelled.
                """,
                body_is_html=True,
                subtype_xmlid='mail.mt_note'
            )