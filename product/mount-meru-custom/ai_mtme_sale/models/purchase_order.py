# -*- coding: utf-8 -*-

from odoo import models, fields, api


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"
    
    truck_shipment_ids = fields.One2many('truck.shipment', 'purchase_order_id', 'Truck Shipments')
    truck_shipment_count = fields.Integer('Truck Shipments #', compute='_compute_truck_shipment_count')
    
    @api.depends('truck_shipment_ids')
    def _compute_truck_shipment_count(self):
        for po in self:
            po.truck_shipment_count = len(po.truck_shipment_ids)
    
    def button_approve(self, force=False):
        ret = super().button_approve(force=force)
        
        for po in self.filtered(lambda po: po.state in ('purchase', 'done')):
            sale_order_lines = po.order_line.sale_line_id
            sale_order_lines._purchase_posted()
        
        return ret
    
    def action_view_truck_shipment(self):
        tss = self.truck_shipment_ids
        action = self.env['ir.actions.actions']._for_xml_id('ai_mtme_sale.truck_shipment_action')
        
        if len(tss) > 1:
            action['domain'] = [('id', 'in', tss.ids)]
        
        elif len(tss) == 1:
            action.update({
                'views': [(self.env.ref('ai_mtme_sale.truck_shipment_form').id, 'form')],
                'res_id': tss.id,
            })
        else:
            action = {'type': 'ir.actions.act_window_close'}
        
        return action
    
    def inter_company_create_sale_order(self, *args, **kwargs):
        ret = super().inter_company_create_sale_order(*args, **kwargs)
        
        sale_orders_ref = self.env['sale.order']
        for purchase_order in self:
            order_sale = sale_orders_ref.search([('auto_purchase_order_id','=',purchase_order.id)], order='id DESC', limit=1)
            if order_sale:
                purchase_order.origin = order_sale.name
        
        return ret
    
    def _prepare_sale_order_data(self, *args, **kwargs):
        so_data = super()._prepare_sale_order_data(*args, **kwargs)
        
        if self.payment_term_id.company_id:
            self.payment_term_id.sudo().write({'company_id': False})
        
        if self.vendor_bank_account_id.company_id:
            self.vendor_bank_account_id.sudo().write({'company_id': False})
        
        so_data.update({
            'incoterm': self.incoterm_id.id,
            'incoterm_location': self.incoterm_location,
            'payment_term_id': self.payment_term_id.id,
            'bank_account_id': self.vendor_bank_account_id.id,
            'origin': self.name,
            'client_order_ref': self.partner_ref or self.name,
            'partner_shipping_id': self._get_so_partner_shipping_address_from_po(so_data).id,
        })
        
        return so_data
    
    def _get_so_partner_shipping_address_from_po(self, so_data):
        self.ensure_one()
        
        partners_env = self.env['res.partner'].sudo()
        
        so_company_id = so_data['company_id']
        so_partner_id = so_data['partner_id']
        so_partner = partners_env.browse(so_partner_id)
        po_location_name = self.picking_type_id.warehouse_id.name
        
        shipping_partner = partners_env.search([('name','=ilike',po_location_name)], limit=1)
        if shipping_partner:
            if shipping_partner.company_ids and so_company_id not in shipping_partner.company_ids.ids:
                shipping_partner.write({'company_ids': [(4,so_company_id)]})
            
            if not shipping_partner.parent_id:
                shipping_partner.write({
                    'parent_id': so_partner.id,
                    'type': 'delivery',
                })
            
            return shipping_partner
        
        else:
            return partners_env.create({
                'name': po_location_name,
                'parent_id': so_partner.id,
                'type': 'delivery',
                'street': so_partner.street,
                'street2': so_partner.street2,
                'city': so_partner.city,
                'state_id': so_partner.state_id.id,
                'zip': so_partner.zip,
                'country_id': so_partner.country_id.id,
                'company_ids': [(6,0,so_partner.company_ids.ids)],
            })
        