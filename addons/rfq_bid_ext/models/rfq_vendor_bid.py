from odoo import models, fields, api

class RFQVendorBid(models.Model):
    _name = 'rfq.vendor.bid'
    _description = 'RFQ Vendor Bid'
    _order = 'create_date desc'

    name = fields.Char('Reference', readonly=True, default='New')
    vendor_id = fields.Many2one('res.partner', 'Vendor', required=True)
    rfq_id = fields.Many2one('purchase.order', 'RFQ', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
    ], default='draft')
    bid_lines = fields.One2many('rfq.vendor.bid.line', 'bid_id', 'Bid Lines')
    delivery_date = fields.Date('Delivery Date')
    payment_terms = fields.Char('Payment Terms')
    notes = fields.Text('Notes')
    total_amount = fields.Float('Total', compute='_compute_total', store=True)

    @api.depends('bid_lines.subtotal')
    def _compute_total(self):
        for bid in self:
            bid.total_amount = sum(bid_line.subtotal for bid_line in bid.bid_lines)

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('rfq.vendor.bid') or 'New'
        if not vals.get('vendor_id'):
            partner = self.env.user.partner_id
            vals['vendor_id'] = partner.id
        return super().create(vals)


class RFQVendorBidLine(models.Model):
    _name = 'rfq.vendor.bid.line'
    _description = 'RFQ Vendor Bid Line'

    bid_id = fields.Many2one('rfq.vendor.bid', 'Bid', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Product', required=True)
    name = fields.Char('Description')
    quantity = fields.Float('Quantity', required=True)
    product_uom_id = fields.Many2one('uom.uom', 'Unit of Measure')
    unit_price = fields.Float('Unit Price', required=True)
    subtotal = fields.Float('Subtotal', compute='_compute_subtotal', store=True)

    @api.depends('quantity', 'unit_price')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = (line.quantity or 0.0) * (line.unit_price or 0.0)
