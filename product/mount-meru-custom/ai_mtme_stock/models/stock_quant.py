# -*- coding: utf-8 -*-

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError

from markupsafe import Markup


class StockQuant(models.Model):
    _inherit = 'stock.quant'
    
    accounting_date = fields.Date('Actual Date', help='The actual date of when the stock take took actually took place.')  # inherited to change label, and help section
    can_approve = fields.Boolean(compute='_compute_can_approve')
    can_apply = fields.Boolean(compute='_compute_can_apply')
    
    @api.depends('location_id', 'inventory_quantity_set')
    def _compute_can_approve(self):
        user = self.env.user
        for stk_qt in self:
            if not stk_qt.is_approve_custom and stk_qt.inventory_quantity_set and \
            (not stk_qt.location_id.warehouse_id or user in stk_qt.location_id.warehouse_id.inv_approver_user_ids):
                stk_qt.can_approve = True
            else:
                stk_qt.can_approve = False
    
    @api.depends('location_id', 'is_approve_custom')
    def _compute_can_apply(self):
        user = self.env.user
        for stk_qt in self:
            if stk_qt.is_approve_custom and (not stk_qt.location_id.warehouse_id or \
            (user in stk_qt.location_id.warehouse_id.inv_apply_user_ids and user != stk_qt.approver_user_id)):
                stk_qt.can_apply = True
            else:
                stk_qt.can_apply = False
    
    def btn_approve_all(self):
        return self.env['stock.quant'].search(self.env.context['active_domain']).filtered(lambda quant: quant.can_approve).action_approve()
    
    def action_apply_all(self):
        return self.env['stock.quant'].search(self.env.context['active_domain']).filtered(lambda quant: quant.can_apply).action_apply_inventory()
    
    def action_apply_inventory(self):
        for stk_qt in self:
            if not stk_qt.can_apply:
                raise ValidationError(_("At least one inventory adjustment selected can't be applied!"))
        return super().action_apply_inventory()
    
    def action_approve(self):
        for stk_qt in self:
            if not stk_qt.can_approve:
                raise ValidationError(_("At least one inventory adjustment selected can't be approved!"))
        
        stk_qts_approved = super().action_approve()
        
        if stk_qts_approved:
            for stk_qt in stk_qts_approved:
                if len(stk_qt.location_id.warehouse_id.inv_apply_user_ids) == 1:
                    stk_qt.user_id = stk_qt.location_id.warehouse_id.inv_apply_user_ids
            
            stk_qts_approved._send_approved_stock_adjustment()
        
        return stk_qts_approved
    
    def _get_inventory_move_values(self, *args, **kwargs):
        move_vals = super()._get_inventory_move_values(*args, **kwargs)
        move_vals['actual_date_source'] = self.accounting_date
        return move_vals
    
    def _send_approved_stock_adjustment(self):
        email_template = self.env.ref('ai_mtme_stock.stock_quant_approved_mail_template', raise_if_not_found=False)
        
        if email_template:
            aux_recipient_quants = {}
            
            for stk_qt in self:
                recipients = (stk_qt.location_id.warehouse_id.inv_apply_user_ids - stk_qt.approver_user_id)
                
                if recipients not in aux_recipient_quants:
                    aux_recipient_quants[recipients] = stk_qt
                else:
                    aux_recipient_quants[recipients] |= stk_qt
            
            for recipients, stk_qts in aux_recipient_quants.items():
                stock_adjustments_details = ""
                for stk_qt in stk_qts:
                    stock_adjustments_details += f"<li><b>Location:</b> {stk_qt.location_id.display_name} | <b>Product:</b> {stk_qt.product_id.display_name} | <b>Quantity Expected:</b> {'%g' % stk_qt.quantity} | <b>Quantity Counted:</b> {'%g' % stk_qt.inventory_quantity} | <b>Difference:</b> {'%g' % stk_qt.inventory_diff_quantity}</li>"
                stock_adjustments_details = (Markup("<ul>" + stock_adjustments_details + "</ul>"))
                
                apply_recipient_names = ', '.join(u.name for u in recipients)
                recipient_partner_ids = ','.join(str(u.partner_id.id) for u in recipients)
                email_template.with_context(
                    recipient_partner_ids=recipient_partner_ids,
                    apply_recipient_names=apply_recipient_names,
                    stock_adjustments_details=stock_adjustments_details,
                ).send_mail(stk_qts[0].id, email_layout_xmlid=False)
    