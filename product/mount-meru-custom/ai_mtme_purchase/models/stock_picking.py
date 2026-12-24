# -*- coding: utf-8 -*-

from odoo import models, fields, api, _

from markupsafe import Markup


class StockPicking(models.Model):
    _inherit = 'stock.picking'
    
    def _action_done(self):
        ret = super()._action_done()
        
        for pick in self:
            if pick.state == 'done' \
            and len(pick.move_ids) == 1 \
            and pick.move_ids.location_id.usage == 'supplier' \
            and pick.move_ids.quantity \
            and pick.move_ids.product_id.landed_cost_ids.filtered(lambda plc: plc.company_id == pick.company_id):
                pick._create_auto_landed_cost()
        
        return ret
    
    def _create_auto_landed_cost(self):
        self.ensure_one()
        
        odoobot = self.env.ref('base.partner_root')
        company = self.company_id
        currency = company.currency_id
        
        bills = self.purchase_id.invoice_ids
        if bills:
            bill = bills[-1]
        else:
            bill = None
        
        cost_lines = []
        
        for plc in self.with_company(self.company_id).move_ids.product_id.landed_cost_ids.filtered(lambda plc: plc.company_id == company):
            if plc.calc_type == 'Quantity':
                cost = plc.amount * self.move_ids.quantity
            else:
                cost = plc.amount
            
            if currency != plc.currency_id:
                cost = plc.currency_id._convert(cost, currency, company=company, round=True)
            
            cost_lines.append((0,0,{
                'name': plc.description or plc.lc_product_id.display_name,
                'product_id': plc.lc_product_id.id,
                'price_unit': cost,
                'split_method': plc.lc_product_id.split_method_landed_cost,
                'account_id': plc.account_id.id,
            }))
        
        lc = self.env['stock.landed.cost'].with_context(mail_create_nolog=True).sudo().create({
            'target_model': 'picking',
            'picking_ids': [(6,0,self.ids)],
            'vendor_bill_id': bill and bill.id or False,
            'company_id': company.id,
            'cost_lines': cost_lines,
        })
        lc.message_post(body=_('Stock Landed Cost automatically created'), author_id=odoobot.id)
        
        log_message = _("The landed cost %s was automatically created") % lc._get_html_link()
        self.message_post(body=Markup(log_message), author_id=odoobot.id)
        if self.purchase_id:
            self.purchase_id.message_post(body=Markup(log_message), author_id=odoobot.id)
    
    def _validate_incoming_po_so_link(self):
        valid = super()._validate_incoming_po_so_link()
        
        if valid != True:
            valid = bool(self.purchase_id)
        
        return valid
    