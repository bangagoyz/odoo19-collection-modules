from odoo import models, fields
from odoo.exceptions import ValidationError


class CollectionPayment(models.Model):
    _name = 'collection.payment'
    _description = 'Collection Payment'

    route_line_id = fields.Many2one(
        'collection.route.line',
        required=True
    )

    invoice_id = fields.Many2one(
        related='route_line_id.invoice_id',
        store=True
    )

    partner_id = fields.Many2one(
        related='route_line_id.partner_id',
        store=True
    )

    amount = fields.Monetary(
        required=True
    )

    currency_id = fields.Many2one(
        related='invoice_id.currency_id'
    )

    payment_date = fields.Date(
        default=fields.Date.today
    )

    journal_id = fields.Many2one(
        'account.journal',
        domain=[('type', 'in', ['cash', 'bank'])],
        required=True
    )

    def action_confirm_payment(self):

        for rec in self:

            if rec.amount <= 0:
                raise ValidationError(
                    'Amount must be greater than zero.'
                )

            payment_register = self.env[
                'account.payment.register'
            ].with_context(
                active_model='account.move',
                active_ids=rec.invoice_id.ids
            ).create({
                'amount': rec.amount,
                'journal_id': rec.journal_id.id,
                'payment_date': rec.payment_date,
            })

            payment_register.action_create_payments()

            residual = rec.invoice_id.amount_residual

            if residual == 0:
                rec.route_line_id.payment_status = 'paid'
            else:
                rec.route_line_id.payment_status = 'partial'

            rec.route_line_id.collected_amount += rec.amount