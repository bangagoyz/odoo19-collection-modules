from odoo import models, fields, api
from datetime import timedelta
from odoo.exceptions import UserError


class CollectionRouteLine(models.Model):
    _name = 'collection.route.line'
    _description = 'Collection Route Line'
    _order = 'sequence asc'
    _inherit = ['mail.thread', 'mail.activity.mixin']


    sequence = fields.Integer(default=10)

    plan_id = fields.Many2one(
        'collection.plan',
        required=True,
        ondelete='cascade'
    )

    partner_id = fields.Many2one(
        'res.partner',
        required=True,
        tracking=True
    )

    commercial_partner_id = fields.Many2one(
        'res.partner',
        related='partner_id.commercial_partner_id',
        store=True
    )


    invoice_id = fields.Many2one(
        'account.move',
        string='Invoice',
        domain="""
        [
            ('commercial_partner_id', '=', commercial_partner_id),
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('amount_residual', '>', 0)
        ]
        """,
        required=True,
        tracking=True
    )

    due_date = fields.Date(
        related='invoice_id.invoice_date_due',
        store=True
    )

    outstanding_amount = fields.Monetary(
        related='invoice_id.amount_residual',
        store=True
    )

    currency_id = fields.Many2one(
        related='invoice_id.currency_id'
    )

    collected_amount = fields.Monetary()

    payment_status = fields.Selection([
        ('unpaid', 'Unpaid'),
        ('partial', 'Partial'),
        ('paid', 'Paid'),
        ('promise', 'Promise To Pay'),
        ('failed', 'Failed'),
    ], default='unpaid', tracking=True)

    visit_result = fields.Selection([
        ('success', 'Success'),
        ('partial', 'Partial Payment'),
        ('promise', 'Promise To Pay'),
        ('failed', 'Failed'),
        ('no_visit', 'No Visit'),
    ], tracking=True)

    visit_note = fields.Text(
        string='Visit Note'
    )

    # =====================================================
    # FOLLOW UP
    # =====================================================

    followup_note = fields.Text(
        tracking=True
    )

    next_followup_date = fields.Date(
        tracking=True
    )

    followup_count = fields.Integer(
        default=0
    )

    # =====================================================
    # PROMISE TO PAY
    # =====================================================

    promise_date = fields.Date(
        tracking=True
    )

    promise_amount = fields.Monetary()

    promise_note = fields.Text()

    # =====================================================
    # ESCALATION
    # =====================================================

    escalation_status = fields.Selection([
        ('normal', 'Normal'),
        ('warning', 'Warning'),
        ('legal', 'Legal'),
        ('blacklist', 'Blacklist'),
    ], default='normal', tracking=True)

    # =====================================================
    # VISIT
    # =====================================================

    checkin_time = fields.Datetime()

    checkout_time = fields.Datetime()

    latitude = fields.Float()

    longitude = fields.Float()

    visit_note = fields.Text()

    # =====================================================
    # COMPUTE
    # =====================================================

    overdue_days = fields.Integer(
        compute='_compute_overdue_days',
        store=True
    )


    def _update_collection_status(self):
        for rec in self:

            if rec.collected_amount < 0:
                rec.collected_amount = 0

            if (
                rec.outstanding_amount
                and rec.collected_amount > rec.outstanding_amount
            ):
                raise UserError(
                    'Collected amount cannot exceed outstanding amount.'
                )

            if rec.collected_amount == 0:
                rec.payment_status = 'unpaid'

                if rec.visit_result in ['partial', 'success']:
                    rec.visit_result = False

            elif rec.collected_amount < rec.outstanding_amount:
                rec.payment_status = 'partial'
                rec.visit_result = 'partial'

            else:
                rec.payment_status = 'paid'
                rec.visit_result = 'success'
   
    @api.onchange('collected_amount')
    def _onchange_collected_amount(self):
        self._update_collection_status()
    

    @api.model_create_multi
    def create(self, vals_list):

        records = super().create(vals_list)

        records._update_collection_status()

        return records


    def write(self, vals):

        res = super().write(vals)

        if 'collected_amount' in vals or 'invoice_id' in vals:
            self._update_collection_status()

        return res

    @api.depends('due_date')
    def _compute_overdue_days(self):

        today = fields.Date.today()

        for rec in self:

            if rec.due_date:
                rec.overdue_days = (
                    today - rec.due_date
                ).days
            else:
                rec.overdue_days = 0

    # =====================================================
    # ACTIONS
    # =====================================================

    def action_checkin(self):

        self.checkin_time = fields.Datetime.now()

        self.message_post(
            body="Collector checked in."
        )

    def action_checkout(self):

        self.checkout_time = fields.Datetime.now()

        self.message_post(
            body="Collector checked out."
        )

    def action_followup(self):

        self.ensure_one()

        self.followup_count += 1

        self.next_followup_date = (
            fields.Date.today() + timedelta(days=3)
        )

        remaining_amount = max(
            self.outstanding_amount - self.collected_amount,
            0
        )

        visit_result_label = dict(
            self._fields['visit_result'].selection
        ).get(
            self.visit_result,
            '-'
        ) or '-'

        # Create structured visit history
        self.env['collection.visit.history'].create({
            'route_line_id': self.id,
            'collected_amount': self.collected_amount,
            'remaining_amount': remaining_amount,
            'visit_result': self.visit_result,
            'promise_date': self.promise_date,
            'next_followup_date': self.next_followup_date,
            'note': self.visit_note or False,
        })

        # Log readable note to Collection Plan chatter
        self.plan_id.message_post(
            body=f"""
            <b>Customer Follow Up</b><br/>
            Customer: {self.partner_id.name}<br/>
            Invoice: {self.invoice_id.name}<br/>
            Outstanding: {self.outstanding_amount}<br/>
            Collected Reported: {self.collected_amount}<br/>
            Remaining: {remaining_amount}<br/>
            Visit Result: {visit_result_label}<br/>
            Promise Date: {self.promise_date or '-'}<br/>
            Next Follow Up: {self.next_followup_date or '-'}
            """,
            body_is_html=True,
            subtype_xmlid='mail.mt_note'
        )

        # Schedule next reminder on Collection Plan
        self.plan_id.activity_schedule(
            'mail.mail_activity_data_call',
            summary='Customer Follow Up',
            note=f'Follow up customer {self.partner_id.name} again.',
            date_deadline=self.next_followup_date,
            user_id=self.plan_id.collector_id.id,
        )

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Success',
                'message': 'Follow up scheduled and visit history recorded.',
                'type': 'success',
                'next': {
                    'type': 'ir.actions.client',
                    'tag': 'reload',
                }
            }
        }
    
    def action_mark_promise(self):

        self.payment_status = 'promise'

        self.message_post(
            body="Customer promised to pay."
        )

    def action_view_visit_history(self):

        self.ensure_one()

        return {
            'type': 'ir.actions.act_window',
            'name': 'Visit History',
            'res_model': 'collection.visit.history',
            'view_mode': 'list,form',
            'target': 'new',
            'domain': [
                ('route_line_id', '=', self.id)
            ],
            'context': {
                'default_route_line_id': self.id,
            }
        }