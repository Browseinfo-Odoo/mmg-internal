# -*- coding: utf-8 -*-

from odoo import models, fields, api, _

from markupsafe import Markup

POL_TRACKED_FIELDS = {'product_id': 'Product', 'product_qty': 'Quantity', 'price_unit': 'Price'}


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'
    
    product_group_id = fields.Many2one('product.group', 'Product Group')
    weight_expected = fields.Float('Weight Expected', digits='Product Unit of Measure', compute='_compute_weight_expected', store=True)
    weight_uom_id = fields.Many2one('uom.uom', 'Weight UoM', default=lambda self: self.env.ref('uom.product_uom_ton', raise_if_not_found=False))
    
    can_change_tax = fields.Boolean(compute='_compute_can_change_tax', default=lambda self: self.env.user.has_group('ai_mtme_account.change_line_tax_group'))
    
    def _compute_can_change_tax(self):
        user_can_change_tax = self.env.user.has_group('ai_mtme_account.change_line_tax_group')
        for pol in self:
            pol.can_change_tax = user_can_change_tax
    
    @api.depends('product_qty', 'product_id.weight', 'weight_uom_id')
    def _compute_weight_expected(self):
        sys_base_weight = self.env['product.template']._get_weight_uom_id_from_ir_config_parameter()
        uom_env = self.env['uom.uom']
        
        for pol in self:
            if pol.weight_uom_id and pol.product_qty and pol.product_id.weight:
                pol.weight_expected = sys_base_weight._compute_quantity(pol.product_id.weight * pol.product_qty, pol.weight_uom_id, raise_if_failure=False)
            else:
                pol.weight_expected = False
    
    @api.onchange("product_id")
    def _onchange_product_id_to_set_weight_uom_id(self):
        if self.product_id.weight_uom_id:
            self.weight_uom_id = self.product_id.weight_uom_id
    
    def unlink(self):
        for line in self.filtered(lambda line: line.order_id.state == 'purchase'):
            values = f"Product: {line.name} Quantity: {line.product_uom_qty} Price: {line.price_unit}"
            msg = _("A purchase line with values %(vals)s has been deleted", vals=values)
            line.order_id._message_log(body=msg)
        
        return super().unlink()
    
    def _compute_changes_message(self, vals):
        # compute log message from to order lines values to be logged on the purchase order
        self.ensure_one()
        
        msg = ''
        product_changed = False
        changes = []
        
        for field, label in POL_TRACKED_FIELDS.items():
            if field in vals:
                original_value = self[field]
                new_value = vals[field]
                
                if original_value != new_value:
                    if field == 'product_id':
                        product_changed = True
                        original_value = original_value.name if original_value else "None"
                        new_value = self.env['product.product'].browse(new_value).name if new_value else "None"
                    
                    changes.append(Markup("- %s from %s to %s" % (label, original_value, new_value)))
        
        if changes:
            line_title = "#{self.id}" if product_changed else self.product_id.display_name
            msg += Markup("<p>Purchase Line %s adjusted the following fields:</p>" % self._get_html_link(title=line_title))
            for change in changes:
                msg += Markup("<p>%s</p>" % change)
        
        return msg if changes else ''
    
    def _get_tax_totals(self):
        self.ensure_one()
        AccountTax = self.env['account.tax']
        base_lines = [self._prepare_base_line_for_taxes_computation()]
        AccountTax._add_tax_details_in_base_lines(base_lines, self.company_id)
        AccountTax._round_base_lines_tax_details(base_lines, self.company_id)
        tax_totals = AccountTax._get_tax_totals_summary(base_lines=base_lines, currency=self.currency_id, company=self.company_id)
        return tax_totals
    