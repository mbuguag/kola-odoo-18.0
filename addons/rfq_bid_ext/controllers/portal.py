from odoo import http, fields
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal


class RFQVendorPortal(CustomerPortal):

    # ---------------------------------------------------------
    # Portal Menu
    # ---------------------------------------------------------
    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        partner = request.env.user.partner_id

        if 'rfq_count' in counters:
            values['rfq_count'] = request.env['purchase.rfq.vendor'].search_count([
                ('vendor_id', '=', partner.id)
            ])

        return values

    # ---------------------------------------------------------
    # RFQ DETAIL VIEW
    # ---------------------------------------------------------
    @http.route(['/my/rfq/<int:rfq_id>'], type='http', auth='user', website=True)
    def portal_view_rfq(self, rfq_id, **kw):
        partner = request.env.user.partner_id

        rfq_vendor = request.env['purchase.rfq.vendor'].sudo().search([
            ('rfq_id', '=', rfq_id),
            ('vendor_id', '=', partner.id)
        ], limit=1)

        if not rfq_vendor:
            return request.not_found()

        # Mark vendor as "viewed"
        if rfq_vendor.state == 'sent':
            rfq_vendor.sudo().write({'state': 'viewed'})

        rfq = rfq_vendor.rfq_id

        return request.render("rfq_bid_ext.portal_rfq_bid", {
            'rfq': rfq,
            'rfq_vendor': rfq_vendor,
            'page_name': 'rfq',
        })

    # ---------------------------------------------------------
    # RFQ BID FORM VIEW
    # ---------------------------------------------------------
    @http.route(['/my/rfq/<int:rfq_id>/bid'], type='http', auth='user', website=True)
    def portal_bid_form(self, rfq_id, **kw):
        partner = request.env.user.partner_id

        rfq_vendor = request.env['purchase.rfq.vendor'].sudo().search([
            ('rfq_id', '=', rfq_id),
            ('vendor_id', '=', partner.id)
        ], limit=1)

        if not rfq_vendor:
            return request.not_found()

        rfq = rfq_vendor.rfq_id

        # Find or create a bid for this vendor
        bid = request.env['rfq.bid'].sudo().search([
            ('rfq_id', '=', rfq.id),
            ('vendor_id', '=', partner.id),
        ], limit=1)

        if not bid:
            bid = request.env['rfq.bid'].sudo().create({
                'rfq_id': rfq.id,
                'vendor_id': partner.id,
            })

        return request.render("rfq_bid_ext.portal_rfq_bid_form", {
            'rfq': rfq,
            'bid': bid,
            'page_name': 'rfq',
        })

    # ---------------------------------------------------------
    # SUBMIT BID (POST)
    # ---------------------------------------------------------
    @http.route(['/my/rfq/<int:rfq_id>/submit'], type='http', auth='user', website=True, methods=["POST"])
    def portal_submit_bid(self, rfq_id, **post):
        partner = request.env.user.partner_id

        bid = request.env['rfq.bid'].sudo().search([
            ('rfq_id', '=', rfq_id),
            ('vendor_id', '=', partner.id),
        ], limit=1)

        if not bid:
            return request.not_found()

        # Update header info
        bid.sudo().write({
            'delivery_date': post.get('delivery_date'),
            'payment_terms': post.get('payment_terms'),
            'notes': post.get('notes'),
        })

        # Update bid lines
        for key, val in post.items():
            if key.startswith("price_"):
                line_id = int(key.split("_")[1])
                price = float(val or 0.0)

                line = request.env['rfq.bid.line'].sudo().browse(line_id)
                if line and line.bid_id.id == bid.id:
                    line.sudo().write({'unit_price': price})

        # Submit bid
        bid.sudo().action_submit_bid()

        return request.render("rfq_bid_ext.portal_rfq_bid_success", {
            'bid': bid,
            'rfq': bid.rfq_id,
        })
