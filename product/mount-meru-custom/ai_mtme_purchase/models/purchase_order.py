# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools.misc import format_amount

from markupsafe import Markup


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'
    
    source_document_pr = fields.Char("Source Document PR", copy=False)
    revision_counter = fields.Integer("Revision Counter", default=0, copy=False)
    rfq_ref = fields.Char('Source Document RFQ', readonly=True, copy=False)
    cha_bill = fields.Boolean('CHA Bill', tracking=True) # only applicable on India POs
    cha_bill_readonly = fields.Boolean(compute='_compute_cha_bill_readonly')
    
    vendor_bank_account_id = fields.Many2one('res.partner.bank', 'Vendor Bank Account', tracking=True)
    packing_and_forwarding = fields.Char('Packing & Forwarding', tracking=True, change_default=True)
    standard_terms = fields.Html(string="And", default=lambda self: self.env.company.po_standard_terms, change_default=True, help="Prefilled from Settings → Purchase. You can still edit per order.")
    dest_address_id = fields.Many2one(string='Delivery Address') # inherited field
    
    port_discharge_id = fields.Many2one('l10n_in.port.code', 'Port of Discharge', tracking=True)
    
    weight_expected = fields.Float('Weight Expected', digits='Product Unit of Measure', compute='_compute_weight_expected', store=True)
    weight_uom_id = fields.Many2one('uom.uom', 'Weight UoM', default=lambda self: self.env.ref('uom.product_uom_ton', raise_if_not_found=False))
    
    @api.depends('order_line.weight_expected', 'weight_uom_id')
    def _compute_weight_expected(self):
        for po in self:
            po.weight_expected = 0.0
            
            if po.weight_uom_id:
                for pol in po.order_line:
                    if pol.weight_uom_id:
                        po.weight_expected += pol.weight_uom_id._compute_quantity(pol.weight_expected, po.weight_uom_id, raise_if_failure=False)
    
    def _compute_cha_bill_readonly(self):
        for po in self:
            po.cha_bill_readonly = any(inv.state == 'posted' for inv in po.invoice_ids)
    
    @api.onchange('partner_id')
    def onchange_partner_id(self):
        ret = super().onchange_partner_id()
        
        if self.partner_id.bank_ids:
            self.vendor_bank_account_id = self.partner_id.bank_ids[0]
        else:
            self.vendor_bank_account_id = False
        
        return ret
    
    @api.model_create_multi
    def create(self, vals_list):
        orders = self.env['purchase.order']
        
        for vals in vals_list:
            company_id = vals.get('company_id', self.default_get(['company_id'])['company_id'])
            # Ensures default picking type and currency are taken from the right company.
            self_comp = self.with_company(company_id)
            if vals.get('name', 'New') == 'New':
                seq_date = None
                if 'date_order' in vals:
                    seq_date = fields.Datetime.context_timestamp(self, fields.Datetime.to_datetime(vals['date_order']))
                vals['name'] = self_comp.env['ir.sequence'].next_by_code('purchase.order.rfq', sequence_date=seq_date) or 'New'
            orders |= super(PurchaseOrder, self_comp).create(vals)
        
        purchase_requests = self._context.get('copy_purchase_request_attachements')
        if purchase_requests:
            pr_attachments = self.env['ir.attachment'].sudo().search([('res_id','in',purchase_requests.ids), ('res_model','=',purchase_requests._name)])
            if pr_attachments:
                for order in orders:
                    for attachment in pr_attachments:
                        attachment.copy({'res_model': order._name, 'res_id': order.id})
        
        return orders
    
    def write(self, vals):
        if 'order_line' in vals:
            for record in self.filtered(lambda po: po.state == 'purchase'):
                msg = ''
                msg_header = Markup("<p><b>%s: %s</p></b> <br/>" % (_('Revision number'), record.revision_counter+1))
                for line in vals['order_line']:
                    if line[0] != 1: # Skip if creating or deleting a line. Already logged by purchase line create and unlink
                        continue
                    msg += self.env['purchase.order.line'].browse(line[1])._compute_changes_message(line[2])
                if msg:
                    record.revision_counter += 1
                    record._message_log(body=msg_header + msg)
        
        return super().write(vals)
    
    def button_approve(self, force=False):
        for po in self:
            if not po.rfq_ref or not po.name:
                po.rfq_ref = po.name
                po.origin = po.name if not po.origin else f'{po.origin} - {po.name}'
                po.name = self.with_company(po.company_id.id).env['ir.sequence'].next_by_code('purchase.order', sequence_date=po.date_order) or po.rfq_ref
                
                po_so = po.sudo().auto_sale_order_id
                if not po_so:
                    po_so = self.env['sale.order'].sudo().search([('auto_purchase_order_id','=',po.id)], order='id DESC', limit=1)
                if po_so:
                    if not po_so.origin or po_so.origin == po.rfq_ref:
                        po_so.origin = po.name
                    if not po_so.client_order_ref or po_so.client_order_ref == po.rfq_ref:
                        po_so.client_order_ref = po.name
        
        return super().button_approve(force=force)
    
    def button_confirm(self):
        for po in self.filtered(lambda po: po.state in ('draft','sent')):
            for po_line in po.order_line.filtered(lambda pol: pol.product_id and pol.product_id.allowed_cost_price_variance > 0.0):
                product = po_line.product_id
                
                product_unit_cost = product.standard_price
                product_cost_currency = product.cost_currency_id
                allowed_cost_price_variance = product.allowed_cost_price_variance
                delta_cost_amount = product_cost_currency.round(product_unit_cost * (allowed_cost_price_variance/100))
                min_cost_threshold_amount = product_cost_currency.round(product_unit_cost - delta_cost_amount)
                max_cost_threshold_amount = product_cost_currency.round(product_unit_cost + delta_cost_amount)
                
                purchase_unit_cost = po_line.price_unit
                purchase_currency = po.currency_id
                if purchase_currency != product_cost_currency:
                    if po.apply_manual_exchange:
                        purchase_unit_cost *= po.base_per_unit
                    else:
                        purchase_unit_cost = purchase_currency._convert(purchase_unit_cost, product_cost_currency, company=po.currency_id)
                if po_line.product_uom != product.uom_id:
                    qty_delta = po_line.product_uom._compute_quantity(1.0, product.uom_id)
                    purchase_unit_cost /= qty_delta
                
                if purchase_unit_cost > max_cost_threshold_amount:
                    raise UserError(_("The product '%s' unit cost (%s%s) bypasses the allowed maximum threshold amount of %s, which is %s%% of the defined product cost (%s)! Either correct this product unit cost or update the default product cost on the product form view.") % (
                        product.display_name,
                        format_amount(self.env, po_line.price_unit, purchase_currency),
                        f' [{format_amount(self.env, purchase_unit_cost, product_cost_currency)}]' if purchase_currency != product_cost_currency else '',
                        format_amount(self.env, max_cost_threshold_amount, product_cost_currency),
                        f'{allowed_cost_price_variance:g}',
                        format_amount(self.env, product_unit_cost, product_cost_currency),
                    ))
                if purchase_unit_cost < min_cost_threshold_amount:
                    raise UserError(_("The product '%s' unit cost (%s%s) is lower than the allowed minimum threshold amount of %s, which is %s%% less of the defined product cost (%s)! Either correct this product unit cost or update the default product cost on the product form view.") % (
                        product.display_name,
                        format_amount(self.env, po_line.price_unit, purchase_currency),
                        f' [{format_amount(self.env, purchase_unit_cost, product_cost_currency)}]' if purchase_currency != product_cost_currency else '',
                        format_amount(self.env, min_cost_threshold_amount, product_cost_currency),
                        f'{allowed_cost_price_variance:g}',
                        format_amount(self.env, product_unit_cost, product_cost_currency),
                    ))
        
        return super().button_confirm()
    
    def action_create_invoice(self, *args, **kwargs):
        return super(PurchaseOrder, self.with_context(force_refund_readonly_lines=True)).action_create_invoice(*args, **kwargs)
    
    def _prepare_invoice(self, *args, **kwargs):
        invoice_vals = super()._prepare_invoice(*args, **kwargs)
        invoice_vals['source'] = self.name
        return invoice_vals
    
    def _prepare_sale_order_data(self, name, partner, company, direct_delivery_address):
        ret = super()._prepare_sale_order_data(name, partner, company, direct_delivery_address)
        ret['validity_date'] = self.date_order and self.date_order.date() or fields.Date.today()
        return ret
    