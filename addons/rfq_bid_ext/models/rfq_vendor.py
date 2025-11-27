from odoo import models, fields


class PurchaseRFQVendor(models.Model):
    _name = 'purchase.rfq.vendor'
    _description = 'RFQ Vendor Assignment'

    rfq_id = fields.Many2one('purchase.order', 'RFQ', required=True, ondelete='cascade')

    vendor_id = fields.Many2one('res.partner', 'Vendor', required=True,
                                domain=[('supplier_rank', '>', 0)])

    email = fields.Char('Email', related='vendor_id.email')

    sent_date = fields.Datetime('Sent Date')

    state = fields.Selection([
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('viewed', 'Viewed'),
        ('bid_submitted', 'Bid Submitted'),
    ], 'State', default='pending', tracking=True)

    notes = fields.Text('Notes')

    _sql_constraints = [
        ('unique_rfq_vendor', 'unique(rfq_id, vendor_id)',
         'A vendor can only be assigned once per RFQ'),
    ]