from odoo import models, fields, api


class PurchaseRequest(models.Model):
    _name = 'purchase.request'
    _description = 'Purchase Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char('Request Reference', required=True, copy=False, default='New', tracking=True)
    request_date = fields.Date('Request Date', default=fields.Date.today, tracking=True)
    requester_id = fields.Many2one('res.users', 'Requested By', default=lambda self: self.env.user, tracking=True)
    employee_id = fields.Many2one('hr.employee', 'Employee')
    department_id = fields.Many2one('hr.department', 'Department', tracking=True)
    line_ids = fields.One2many('purchase.request.line', 'request_id', string='Request Lines')

    # Additional fields referenced in the view
    description = fields.Text('Description')
    notes = fields.Text('Notes')
    estimated_budget = fields.Float('Estimated Budget', tracking=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rfq_created', 'RFQ Created'),
        ('done', 'Done')
    ], default='draft', tracking=True)

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('purchase.request') or 'New'
        return super().create(vals)

    def action_submit(self):
        """Submit the purchase request"""
        for record in self:
            record.state = 'submitted'
        return True

    def action_approve(self):
        """Approve the purchase request"""
        for record in self:
            record.state = 'approved'
        return True

    def action_reject(self):
        """Reject the purchase request"""
        for record in self:
            record.state = 'draft'
        return True

    def action_create_rfq(self):
        """Create RFQ from approved purchase request"""
        for record in self:
            # Add your logic here to create RFQ from this purchase request
            # For now, we'll just mark it as RFQ created
            record.state = 'rfq_created'
        return True