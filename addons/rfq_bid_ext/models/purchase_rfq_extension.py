from odoo import models, fields, api
from odoo.exceptions import ValidationError


class PurchaseRFQExtension(models.Model):
    _inherit = 'purchase.order'

    vendor_ids = fields.One2many(
        'purchase.rfq.vendor',
        'rfq_id',
        string='Assigned Vendors'
    )

    bid_count = fields.Integer(
        string='Bid Count',
        compute='_compute_bid_count',
        store=False
    )

    purchase_request_description = fields.Text('Purchase Request Description')

    request_id = fields.Many2one(
        'purchase.request',
        string='Source Request'
    )

    # ----------------------------------------
    # NEW FIELDS REQUIRED FOR ODOO 18 UI RULES
    # ----------------------------------------
    show_send_to_vendors = fields.Boolean(
        compute="_compute_button_visibility",
        string="Show Send Button",
        store=False
    )

    show_view_bids = fields.Boolean(
        compute="_compute_button_visibility",
        string="Show View Bids Button",
        store=False
    )

    @api.depends('state', 'bid_count')
    def _compute_button_visibility(self):
        """Replaces old attrs behavior in Odoo 18."""
        for rec in self:
            rec.show_send_to_vendors = rec.state == 'sent'
            rec.show_view_bids = rec.bid_count > 0

    # ----------------------------------------

    @api.depends('vendor_ids')
    def _compute_bid_count(self):
        Bid = self.env['rfq.bid']
        for rfq in self:
            rfq.bid_count = Bid.search_count([
                ('rfq_id', '=', rfq.id),
                ('state', '!=', 'draft')
            ])

    def action_send_to_vendors(self):
        """Send RFQ to all assigned vendors with tracking."""
        if not self.vendor_ids:
            raise ValidationError('Please assign at least one vendor before sending.')

        template = self.env.ref('rfq_bid_ext.email_template_rfq_invitation', raise_if_not_found=False)

        for vendor_line in self.vendor_ids:
            vendor_line.sent_date = fields.Datetime.now()
            vendor_line.state = 'sent'

            if template and vendor_line.vendor_id.email:
                template.send_mail(vendor_line.id, force_send=True)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'RFQ Sent',
                'message': f'{len(self.vendor_ids)} vendor(s) notified.',
                'sticky': False,
            }
        }

    def action_view_vendor_assignments(self):
        """Smart button: view all vendor assignments for this RFQ."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f'Vendor Assignments - {self.name}',
            'res_model': 'purchase.rfq.vendor',
            'domain': [('rfq_id', '=', self.id)],
            'view_mode': 'tree,form',
            'context': {
                'default_rfq_id': self.id,
            }
        }

    def action_view_bids(self):
        """Smart button: view all bids for this RFQ."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f'Bids for {self.name}',
            'res_model': 'rfq.bid',
            'domain': [('rfq_id', '=', self.id)],
            'view_mode': 'tree,form',
            'context': {
                'default_rfq_id': self.id,
            }
        }

    def get_bid_portal_url(self):
        """Generate vendor portal URL to submit a bid."""
        return f"/my/rfq/{self.id}/submit-bid"
