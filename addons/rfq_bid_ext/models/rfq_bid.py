# models/rfq_bid.py
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class RFQBid(models.Model):
    _name = 'rfq.bid'
    _description = 'RFQ Bid'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(
        'Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('rfq.bid')
    )

    rfq_id = fields.Many2one('purchase.order', 'RFQ', required=True, ondelete='cascade')

    vendor_id = fields.Many2one('res.partner', 'Vendor', required=True, tracking=True)

    submission_date = fields.Datetime('Submission Date', default=fields.Datetime.now)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
    ], 'State', default='draft', tracking=True)

    bid_lines = fields.One2many('rfq.bid.line', 'bid_id', 'Bid Items')

    total_amount = fields.Float('Total Amount', compute='_compute_total_amount', store=True)

    delivery_date = fields.Date('Delivery Date')

    payment_terms = fields.Char('Payment Terms')

    notes = fields.Text('Notes')

    winning_bid = fields.Boolean('Winning Bid', default=False, tracking=True)

    @api.depends('bid_lines.subtotal')
    def _compute_total_amount(self):
        for bid in self:
            bid.total_amount = sum(line.subtotal for line in bid.bid_lines)

    def get_state_display(self):
        """Get human readable state for portal templates"""
        state_mapping = {
            'draft': 'Draft',
            'submitted': 'Submitted',
            'accepted': 'Accepted',
            'rejected': 'Rejected'
        }
        return state_mapping.get(self.state, self.state)

    def action_submit_bid(self):
        """Vendor submits their bid"""
        self.ensure_one()

        if self.state != 'draft':
            raise ValidationError('Bid is already submitted')

        # Validate that all bid lines have prices
        if not self.bid_lines:
            raise ValidationError('Please add bid items before submitting')

        for line in self.bid_lines:
            if line.unit_price <= 0:
                raise ValidationError('Please provide valid prices for all items')

        self.state = 'submitted'
        self.submission_date = fields.Datetime.now()

        # Update RFQ vendor assignment state (if vendor assignment model exists)
        rfq_vendor = self.env['purchase.rfq.vendor'].search([
            ('rfq_id', '=', self.rfq_id.id),
            ('vendor_id', '=', self.vendor_id.id)
        ], limit=1)
        if rfq_vendor:
            rfq_vendor.state = 'bid_submitted'

        # Send notification to purchase team
        self._send_bid_submission_notification()

        return True

    def _send_bid_submission_notification(self):
        """Send notification to purchase team about new bid submission"""
        template = self.env.ref('rfq_bid_ext.email_template_bid_submission', raise_if_not_found=False)
        if template:
            template.send_mail(self.id, force_send=True)

    def action_accept_bid(self):
        """Admin accepts this bid as winning bid"""
        self.ensure_one()

        if self.state != 'submitted':
            raise ValidationError('Only submitted bids can be accepted')

        self.winning_bid = True
        self.state = 'accepted'

        # Mark other bids as rejected
        other_bids = self.env['rfq.bid'].search([
            ('rfq_id', '=', self.rfq_id.id),
            ('id', '!=', self.id),
            ('state', '=', 'submitted'),
        ])

        for bid in other_bids:
            bid.state = 'rejected'
            # Send rejection notification
            bid._send_bid_rejection_notification()

        # Update RFQ state - use Purchase order's state field (common value is 'purchase')
        # If your RFQ extension uses a custom rfq_state field, adapt accordingly.
        try:
            self.rfq_id.write({'state': 'purchase'})
        except Exception:
            # If write fails due to workflow, ignore — procurement user will handle transition
            pass

        # Send acceptance notification to vendor
        self._send_bid_acceptance_notification()

        return True

    def action_reject_bid(self):
        """Admin rejects this bid"""
        self.ensure_one()

        if self.state != 'submitted':
            raise ValidationError('Only submitted bids can be rejected')

        self.state = 'rejected'
        self._send_bid_rejection_notification()
        return True

    def _send_bid_rejection_notification(self):
        """Send notification to vendor that their bid was not selected"""
        template = self.env.ref('rfq_bid_ext.email_template_bid_rejection', raise_if_not_found=False)
        if template:
            template.send_mail(self.id, force_send=True)

    def _send_bid_acceptance_notification(self):
        """Send notification to vendor that their bid was accepted"""
        template = self.env.ref('rfq_bid_ext.email_template_bid_acceptance', raise_if_not_found=False)
        if template:
            template.send_mail(self.id, force_send=True)

    def action_reset_to_draft(self):
        """Reset bid to draft state (admin only)"""
        self.ensure_one()

        if self.state not in ['submitted', 'rejected']:
            raise ValidationError('Only submitted or rejected bids can be reset to draft')

        self.state = 'draft'
        self.winning_bid = False
        return True

    def action_create_purchase_order(self):
        """Create purchase order from accepted bid"""
        self.ensure_one()

        if not self.winning_bid or self.state != 'accepted':
            raise ValidationError('Only accepted bids can create purchase orders')

        # Create purchase order lines
        po_lines = []
        for line in self.bid_lines:
            po_lines.append((0, 0, {
                'product_id': line.product_id.id,
                'product_qty': line.quantity,
                'product_uom': line.product_uom_id.id,
                'price_unit': line.unit_price,
                'name': line.product_id.display_name,
                'date_planned': self.delivery_date or fields.Date.today(),
            }))

        # Create purchase order
        po = self.env['purchase.order'].create({
            'partner_id': self.vendor_id.id,
            'order_line': po_lines,
            'origin': f"RFQ Bid: {self.name}",
            'date_order': fields.Datetime.now(),
            'rfq_bid_id': self.id,
        })

        # Unlink bid -> rfq if that is desired in your workflow. Comment out if you want to keep link.
        self.rfq_id = False

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'purchase.order',
            'res_id': po.id,
            'view_mode': 'form',
            'target': 'current',
            'name': f'Purchase Order - {self.vendor_id.name}',
        }

    def action_view_rfq(self):
        """View the associated RFQ"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'purchase.order',
            'res_id': self.rfq_id.id,
            'view_mode': 'form',
            'target': 'current',
            'name': 'RFQ Details',
        }

    def name_get(self):
        """Custom display name for bids"""
        result = []
        for bid in self:
            name = f"{bid.name} - {bid.vendor_id.name} - {bid.rfq_id.name}"
            result.append((bid.id, name))
        return result

    @api.model
    def create(self, vals):
        """Override create to set initial values"""
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('rfq.bid') or 'New'

        # Set vendor from current user's partner if not specified
        if not vals.get('vendor_id'):
            partner = self.env.user.partner_id
            if partner and partner.supplier_rank > 0:
                vals['vendor_id'] = partner.id

        return super().create(vals)

    def write(self, vals):
        """Override write to track important changes"""
        if 'state' in vals:
            # Log state changes in message thread
            # Use selection definition instead of internal descriptor helper
            state_sel = dict(self._fields['state'].selection)
            for bid in self:
                old_state = state_sel.get(bid.state, bid.state)
                new_state = state_sel.get(vals.get('state'), vals.get('state'))
                bid.message_post(
                    body=f"Bid state changed from {old_state} to {new_state}",
                    subject="Bid State Update"
                )

        return super().write(vals)


class RFQBidLine(models.Model):
    _name = 'rfq.bid.line'
    _description = 'RFQ Bid Line'
    _order = 'id'

    bid_id = fields.Many2one('rfq.bid', 'Bid', required=True, ondelete='cascade')

    product_id = fields.Many2one('product.product', 'Product', required=True)

    quantity = fields.Float('Quantity', required=True, default=1.0)

    product_uom_id = fields.Many2one('uom.uom', 'Unit of Measure', required=True)

    unit_price = fields.Float('Unit Price', required=True, default=0.0)

    subtotal = fields.Float('Subtotal', compute='_compute_subtotal', store=True)

    @api.depends('quantity', 'unit_price')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = (line.quantity or 0.0) * (line.unit_price or 0.0)

    @api.model
    def create(self, vals):
        """Set default UoM if not provided"""
        if not vals.get('product_uom_id') and vals.get('product_id'):
            product = self.env['product.product'].browse(vals['product_id'])
            vals['product_uom_id'] = product.uom_id.id
        return super().create(vals)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        """Set UoM and quantity when product changes"""
        if self.product_id:
            self.product_uom_id = self.product_id.uom_id

    def name_get(self):
        """Custom display name for bid lines"""
        result = []
        for line in self:
            name = f"{line.product_id.display_name} - {line.quantity} {line.product_uom_id.name}"
            result.append((line.id, name))
        return result
