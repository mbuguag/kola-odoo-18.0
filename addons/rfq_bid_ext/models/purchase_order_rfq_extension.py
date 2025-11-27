from odoo import models, fields, api
from odoo.exceptions import ValidationError


class PurchaseOrderExtension(models.Model):
    """Extend purchase.order to track RFQ and Bid relationships"""
    _inherit = 'purchase.order'

    rfq_bid_id = fields.Many2one(
        'rfq.bid',
        'RFQ Bid',
        readonly=True,
        help='The bid from which this purchase order was created'
    )

    original_rfq_id = fields.Many2one(
        'purchase.order',
        'Original RFQ',
        readonly=True,
        help='The original RFQ that this purchase order is based on'
    )

    purchase_request_id = fields.Many2one(
        'purchase.request',
        'Source Purchase Request',
        compute='_compute_purchase_request_id',
        help='The original purchase request that started this process'
    )

    rfq_reference = fields.Char(
        'RFQ Reference',
        related='original_rfq_id.name',
        readonly=True,
        store=True,
        help='Reference number of the original RFQ'
    )

    bid_reference = fields.Char(
        'Bid Reference',
        related='rfq_bid_id.name',
        readonly=True,
        store=True,
        help='Reference number of the winning bid'
    )

    bid_vendor_id = fields.Many2one(
        'res.partner',
        'Bid Vendor',
        related='rfq_bid_id.vendor_id',
        readonly=True,
        store=True,
        help='The vendor who submitted the winning bid'
    )

    bid_submission_date = fields.Datetime(
        'Bid Submission Date',
        related='rfq_bid_id.submission_date',
        readonly=True,
        store=True
    )

    @api.depends('original_rfq_id')
    def _compute_purchase_request_id(self):
        """Compute source purchase request from RFQ"""
        for order in self:
            if order.original_rfq_id and order.original_rfq_id.request_id:
                order.purchase_request_id = order.original_rfq_id.request_id
            else:
                order.purchase_request_id = None

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to validate RFQ relationship"""
        for vals in vals_list:
            if 'rfq_bid_id' in vals:
                bid = self.env['rfq.bid'].browse(vals['rfq_bid_id'])
                # Verify bid is accepted
                if bid.state != 'accepted':
                    raise ValidationError(
                        f'Can only create PO from accepted bids. Bid {bid.name} is in {bid.state} state.'
                    )
                # Auto-set RFQ reference if not already set
                if 'original_rfq_id' not in vals and bid.rfq_id:
                    vals['original_rfq_id'] = bid.rfq_id.id

        return super().create(vals_list)

    def action_view_rfq(self):
        """Smart button action to view the source RFQ"""
        if not self.original_rfq_id:
            raise ValidationError('This PO is not linked to any RFQ')

        return {
            'type': 'ir.actions.act_window',
            'name': f'RFQ {self.original_rfq_id.name}',
            'res_model': 'purchase.order',  # ✅ FIXED
            'res_id': self.original_rfq_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_view_bid(self):
        """Smart button action to view the winning bid"""
        if not self.rfq_bid_id:
            raise ValidationError('This PO is not linked to any bid')

        return {
            'type': 'ir.actions.act_window',
            'name': f'Bid {self.rfq_bid_id.name}',
            'res_model': 'rfq.bid',
            'res_id': self.rfq_bid_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_view_purchase_request(self):
        """Smart button action to view the source purchase request"""
        if not self.purchase_request_id:
            raise ValidationError('This PO is not linked to any purchase request')

        return {
            'type': 'ir.actions.act_window',
            'name': f'Purchase Request {self.purchase_request_id.name}',
            'res_model': 'purchase.request',
            'res_id': self.purchase_request_id.id,
            'view_mode': 'form',
            'target': 'current',
        }