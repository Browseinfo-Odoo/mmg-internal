# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    truck_shipment_id = fields.Many2one('truck.shipment', 'Truck Shipment', readonly=True, copy=False)
    truck_shipment_name = fields.Char(related='truck_shipment_id.name', readonly=True)
    
    def _compute_readonly_draft_fields(self):
        super()._compute_readonly_draft_fields()
        
        for acc_mv in self:
            if not acc_mv.readonly_draft_fields:
                if acc_mv.sale_order_count and acc_mv.state == 'draft' and acc_mv.move_type != 'out_refund' and acc_mv.country_code != 'IN':
                    acc_mv.readonly_draft_fields = True
    
    def action_switch_move_type(self, *args, **kwargs):
        out_invoices = self.filtered(lambda acc_mv: acc_mv.move_type == 'out_invoice')
        
        ret = super().action_switch_move_type(*args, **kwargs)
        
        if out_invoices and self._context.get('force_refund_readonly_lines'):
            out_invoices.filtered(lambda acc_mv: acc_mv.move_type == 'out_refund').write({'force_readonly_lines': True})
        
        return ret
    
    def action_view_truck_shipment(self):
        self.ensure_one()
        
        if self.truck_shipment_id:
            action = self.env['ir.actions.actions']._for_xml_id('ai_mtme_sale.truck_shipment_action')
            action.update({
                'views': [(self.env.ref('ai_mtme_sale.truck_shipment_form').id, 'form')],
                'res_id': self.truck_shipment_id.id,
            })
        else:
            action = {'type': 'ir.actions.act_window_close'}
            
        return action
        
    def _inter_company_create_invoices(self):
        if not self.env.context.get('avoid_inter_company_create_invoice'):
            purchase_orders_env = self.env['purchase.order'].sudo()
            sale_orders_env = self.env['sale.order'].sudo()
            
            for inv in self:
                if inv.line_ids.sale_line_ids.order_id:
                    for po in purchase_orders_env.search([('auto_sale_order_id','in',inv.line_ids.sale_line_ids.order_id.ids)]):
                        if po.state not in ('purchase', 'done'):
                            raise UserError(_("The inter-company client purchase order %s is not confirmed/posted! This needs to be done before confirming the invoice.") % po.display_name)
                
                if inv.line_ids.purchase_line_id.order_id:
                    for so in sale_orders_env.search([('auto_purchase_order_id','in',inv.line_ids.purchase_line_id.order_id.ids)]):
                        if so.state != 'sale':
                            raise UserError(_("The inter-company supplier sales order %s is not confirmed/posted! This needs to be done before confirming the bill.") % so.display_name)
            
            moves = super()._inter_company_create_invoices()
            
            for move in moves:
                if move.state == 'draft':
                    move._post()
            
            return moves
    
    def _post(self, *args, **kwargs):
        cn_w_ts = self.filtered(lambda acc_mv: acc_mv.move_type == 'out_refund' and (acc_mv.truck_shipment_id or acc_mv.reversed_entry_id.truck_shipment_id))
        ret = super(AccountMove, self - cn_w_ts)._post(*args, **kwargs)
        if cn_w_ts:
            ret += super(AccountMove, cn_w_ts.with_context(validate_analytic=False))._post(*args, **kwargs)
        return ret
    

class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'
    
    def _inter_company_get_counterpart_line_vals(self):
        self.ensure_one()
        vals = {}
        
        if self.sale_line_ids:
            pos = (self.env['purchase.order'].sudo().search([('auto_sale_order_id','in',self.sale_line_ids.order_id.ids)]) | self.sale_line_ids.order_id.auto_purchase_order_id)
            for po in pos:
                pol = po.order_line.filtered(lambda pol: pol.product_id == self.product_id)
                if pol:
                    pol = pol[0]
                    vals['purchase_line_id'] = pol.id
                    if pol.analytic_distribution:
                        vals['analytic_distribution'] = pol.analytic_distribution
                    break
        
        if self.purchase_line_id:
            sos = (self.env['sale.order'].sudo().search([('auto_purchase_order_id','in',self.purchase_line_id.order_id.ids)]) | self.purchase_line_id.order_id.auto_sale_order_id)
            for so in sos:
                sol = so.order_line.filtered(lambda sol: sol.product_id == self.product_id)
                if sol:
                    sol = sol[0]
                    vals['sale_line_ids'] = [(4, sol.id)]
                    if sol.analytic_distribution:
                        vals['analytic_distribution'] = sol.analytic_distribution
                    break
        
        return vals
    
    def _inter_company_prepare_invoice_line_data(self):
        vals = super()._inter_company_prepare_invoice_line_data()
        counterpart_vals = self._inter_company_get_counterpart_line_vals()
        vals.update(counterpart_vals)
        
        if 'analytic_distribution' not in counterpart_vals and self.display_type == 'product':
            for sibling_line in self.move_id.invoice_line_ids.filtered(lambda line: line.display_type == 'product') - self:
                sibling_analytic_distribution = sibling_line._inter_company_get_counterpart_line_vals().get('analytic_distribution')
                if sibling_analytic_distribution:
                    vals['analytic_distribution'] = sibling_analytic_distribution
                    break
        
        if not vals.get('analytic_distribution') and self.analytic_distribution:  # 27690
            company = self.env['res.company'].sudo().search([('partner_id','=',self.move_id.partner_id.id)], limit=1)
            analytic_accounts_env = self.env['account.analytic.account'].sudo()
            analytic_distribution = {}
            for aa_id_str, value in self.analytic_distribution.items():
                for aa_id in aa_id_str.split(','):
                    aa = analytic_accounts_env.browse(int(aa_id))
                    caa = analytic_accounts_env.search([('name','=ilike',aa.name),('plan_id','=',aa.plan_id.id),'|',('company_id','=',company.id),('company_id','=',False)])
                    if caa:
                        analytic_distribution[caa.id] = value
                    else:
                        analytic_distribution[aa.id] = value # this should be rethink, should not use aa of different company
            vals['analytic_distribution'] = analytic_distribution
        
        return vals
    