# -*- coding: utf-8 -*-

from odoo import models, fields, api, tools, _
from odoo.exceptions import ValidationError
from odoo.addons.sale_purchase_inter_company_rules.models.sale_order import sale_order as ICBaseSaleOrder
from odoo.addons.sale.models.sale_order import SaleOrder as BaseSaleOrder
from odoo.addons.sale.models.sale_order_line import SaleOrderLine as BaseSaleOrderLine

from markupsafe import Markup


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"
    
    user_can_edit_price = fields.Boolean(compute='_compute_user_can_edit_price')
    original_price_unit = fields.Float('FOB Unit Price', digits='Product Price', readonly=True, copy=False)
    freight_cost = fields.Monetary('Freight Cost', copy=False)
    insurance_cost = fields.Monetary('Insurance Cost', copy=False)
    weight_expected = fields.Float('Weight Expected', digits='Product Unit of Measure', compute='_compute_weight_expected', store=True)
    weight_uom_id = fields.Many2one('uom.uom', 'Weight UoM', default=lambda self: self.env.ref('uom.product_uom_ton', raise_if_not_found=False))
    volume = fields.Float('Volume', digits='Volume', compute='_compute_volume', store=True)
    
    can_change_tax = fields.Boolean(compute='_compute_can_change_tax', default=lambda self: self.env.user.has_group('ai_mtme_account.change_line_tax_group'))
    
    def _compute_can_change_tax(self):
        user_can_change_tax = self.env.user.has_group('ai_mtme_account.change_line_tax_group')
        for sol in self:
            sol.can_change_tax = user_can_change_tax
    
    @api.depends('product_uom_qty', 'product_id', 'product_id.volume')
    def _compute_volume(self):
        for sol in self:
            sol.volume = sol.product_uom_qty * sol.product_id.volume
    
    @api.depends('product_uom_qty', 'product_id.weight', 'weight_uom_id')
    def _compute_weight_expected(self):
        sys_base_weight = self.env['product.template']._get_weight_uom_id_from_ir_config_parameter()
        uom_env = self.env['uom.uom']
        
        for sol in self:
            if sol.weight_uom_id and sol.product_uom_qty and sol.product_id.weight:
                sol.weight_expected = sys_base_weight._compute_quantity(sol.product_id.weight * sol.product_uom_qty, sol.weight_uom_id, raise_if_failure=False)
            else:
                sol.weight_expected = False
    
    def _compute_user_can_edit_price(self):
        user_can_edit_price = self.env.user.has_group('ai_mtme_sale.can_edit_sales_prices_group')
        for sol in self:
            sol.user_can_edit_price = user_can_edit_price
    
    @api.depends_context('sol_only_show_product_description')
    def _compute_display_name(self):
        if self._context.get('sol_only_show_product_description'):
            for sol in self:
                sol.display_name = sol.product_id and sol.product_id.display_name or sol.name
        else:
            super()._compute_display_name()
    
    @api.onchange("product_id")
    def _onchange_product_id_to_set_weight_uom_id(self):
        if self.product_id.weight_uom_id:
            self.weight_uom_id = self.product_id.weight_uom_id
    
    @api.onchange("freight_cost", "insurance_cost")
    def _onchange_freight_insurance_costs(self):
        if self.original_price_unit and self.product_uom_qty:
            self.price_unit = self.original_price_unit + ((self.freight_cost + self.insurance_cost) / self.product_uom_qty)
    
    def _purchase_posted(self):
        self._update_price_from_purchase_price()
    
    def _update_price_from_purchase_price(self):
        for sol in self:
            if sol.company_id.dropship_sale_markup and sol.order_id.state != 'cancel':
                if sol.purchase_line_ids:
                    purchase_lines = sol.purchase_line_ids
                else:
                    purchase_lines = sol.order_id._get_purchase_orders().order_line.filtered(lambda pol: pol.product_id == sol.product_id)
                
                if purchase_lines:
                    total_qty = 0.0
                    total_price = 0.0
                    
                    for pol in purchase_lines:
                        purchase_price = pol.price_subtotal
                        
                        if pol.currency_id != sol.currency_id:
                            if pol.currency_id == sol.company_id.currency_id and sol.order_id.apply_manual_exchange and sol.order_id.base_per_unit:
                                purchase_price /= sol.order_id.base_per_unit
                            else:
                                purchase_price = pol.currency_id._convert(purchase_price, sol.currency_id, company=sol.company_id)
                        
                        total_qty += pol.product_qty
                        total_price += purchase_price
                    
                    if total_qty:
                        total_price_with_markup = total_price * ((sol.company_id.dropship_sale_markup / 100) + 1)
                        average_unit_price_with_markup = tools.float_round(total_price_with_markup / total_qty, precision_digits=self.env['decimal.precision'].precision_get('Product Price'))
                        if sol.price_unit != average_unit_price_with_markup:
                            sol.sudo().with_context(avoid_locked_sale_protected_fields=True).price_unit = average_unit_price_with_markup
                            sol.order_id.message_post(body=Markup(_("%s price updated with a %s%% markup from the purchase %s") % (sol.product_id.display_name or sol.name, f'{sol.company_id.dropship_sale_markup:g}', ', '.join(po._get_html_link() for po in sol.purchase_line_ids.order_id))))
    
    def _get_protected_fields(self):
        if self._context.get('avoid_locked_sale_protected_fields'):
            return []
        else:
            return super()._get_protected_fields()
    

class SaleOrder(models.Model):
    _inherit = "sale.order"
    
    advance_payment_method = fields.Selection(
        selection=[
            ('no_dp', "No Down Payment"),
            ('percentage', "Down Payment (percentage)"),
            ('fixed', "Down Payment (fixed amount)"),
        ], string="Sale Down Payment", default='no_dp')
    advance_amount = fields.Float("DP Percentage Amount")
    advance_fixed_amount = fields.Monetary('DP Fixed Amount')
    validity_date = fields.Date(compute=None, precompute=False, required=True, copy=True) # base inherited field
    
    bank_account_id = fields.Many2one('res.partner.bank', "Bank Account", tracking=True)
    company_bank_ids = fields.One2many('res.partner.bank', compute='_compute_company_bank_ids')
    
    freight_cost = fields.Monetary('Freight Cost', readonly=True, copy=False)
    insurance_cost = fields.Monetary('Insurance Cost', readonly=True, copy=False)
    
    weight_expected = fields.Float('Weight Expected', digits='Product Unit of Measure', compute='_compute_weight_expected', store=True)
    weight_uom_id = fields.Many2one('uom.uom', 'Weight UoM', default=lambda self: self.env.ref('uom.product_uom_ton', raise_if_not_found=False))
    
    truck_shipment_ids = fields.One2many('truck.shipment', 'sale_order_id', 'Truck Shipments')
    truck_shipment_count = fields.Integer('Truck Shipments #', compute='_compute_truck_shipment_count')
    
    total_volume = fields.Float('Total Volume', digits='Volume', compute='_compute_total_volume', store=True)
    total_quantity = fields.Float('Total Quantity', digits='Volume', compute='_compute_total_quantity', store=True)
    
    @api.depends('order_line.product_uom_qty')
    def _compute_total_quantity(self):
        for so in self:
            so.total_quantity = sum(so.order_line.mapped('product_uom_qty'))
    
    @api.depends('order_line.volume')
    def _compute_total_volume(self):
        for so in self:
            so.total_volume = sum(so.order_line.mapped('volume'))
    
    @api.depends('truck_shipment_ids')
    def _compute_truck_shipment_count(self):
        for so in self:
            so.truck_shipment_count = len(so.truck_shipment_ids)
    
    @api.depends('order_line.weight_expected', 'weight_uom_id')
    def _compute_weight_expected(self):
        for so in self:
            so.weight_expected = 0.0
            
            if so.weight_uom_id:
                for sol in so.order_line:
                    if sol.weight_uom_id:
                        so.weight_expected += sol.weight_uom_id._compute_quantity(sol.weight_expected, so.weight_uom_id, raise_if_failure=False)
    
    @api.depends('company_id')
    def _compute_company_bank_ids(self):
        for so in self:
            so.company_bank_ids = so.company_id.partner_id.bank_ids
    
    def btn_remove_freight_insurance_cost(self):
        self.action_remove_freight_insurance_cost()
    
    def action_confirm(self):
        ret = super().action_confirm()
        
        for so in self:
            if so.advance_payment_method in ('percentage', 'fixed'):
                if so.advance_payment_method == 'percentage' and not (0.0 < so.advance_amount <= 100.0):
                    raise ValidationError(_('The down payment percentage amount needs to be bigger than 0% and lower or equal than 100%!'))
                elif so.advance_payment_method == 'fixed' and not (0.0 < so.advance_fixed_amount <= so.amount_total):
                    raise ValidationError(_(f"The down payment amount needs to be bigger than 0 {so.currency_id.symbol} and lower or equal than {'%g' % so.amount_total} {so.currency_id.symbol}!"))
                
                self.env['sale.advance.payment.inv'].sudo().with_context(active_ids=so.ids).create({
                    'advance_payment_method': so.advance_payment_method,
                    'amount': so.advance_amount,
                    'fixed_amount': so.advance_fixed_amount,
                }).create_invoices()
        
        return ret
    
    def action_update_prices(self):
        self.ensure_one()
        
        if self.company_id.dropship_sale_markup and self.purchase_order_count:
            self.order_line._update_price_from_purchase_price()
        else:
            return super().action_update_prices()
    
    def action_remove_freight_insurance_cost(self):
        self.write({'freight_cost': False, 'insurance_cost': False})
        for line in self.order_line:
            if line.original_price_unit:
                line.price_unit = line.original_price_unit
                line.original_price_unit = 0.0
            
        for so in self:
            so.message_post(body=_('Freight/insurance costs removed.'))
    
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
    
    def _create_invoices(self, *args, **kwargs):
        return super(SaleOrder, self.with_context(force_refund_readonly_lines=True))._create_invoices(*args, **kwargs)
    
    def inter_company_create_purchase_order(self, *args, **kwargs):
        ret = super().inter_company_create_purchase_order(*args, **kwargs)
         
        purchases_env = self.env['purchase.order'].sudo()
        
        for so in self:
            intercompany_po = purchases_env.search([('auto_sale_order_id','=',so.id)], order='id DESC', limit=1)
            if intercompany_po:
                so.origin = intercompany_po.name
        
        return ret
    
    def _prepare_invoice(self, *args, **kwargs):
        invoice_vals = super()._prepare_invoice(*args, **kwargs)
        invoice_vals['source'] = self.name
        return invoice_vals
    
    def _prepare_purchase_order_data(self, *args, **kwargs):
        po_data = super()._prepare_purchase_order_data(*args, **kwargs)
        
        if self.payment_term_id.company_id:
            self.payment_term_id.sudo().write({'company_id': False})
        
        po_data.update({
            'incoterm_id': self.incoterm.id,
            'incoterm_location': self.incoterm_location,
            'origin': self.name,
            'payment_term_id': self.payment_term_id.id,
            'partner_ref': self.client_order_ref,
        })
        
        return po_data
    
    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = self._change_dynamic_domain(args)
        return super().name_search(name=name, args=args, operator=operator, limit=limit)
    
    @api.model
    @api.readonly
    def web_search_read(self, domain, specification, offset=0, limit=None, order=None, count_limit=None):
        domain = self._change_dynamic_domain(domain)
        return super().web_search_read(domain, specification, offset=offset, limit=limit, order=order, count_limit=count_limit)
    
    @api.model
    @api.readonly
    def web_read_group(self, domain, fields, groupby, limit=None, offset=0, orderby=False, lazy=True):
        domain = self._change_dynamic_domain(domain)
        return super().web_read_group(domain, fields, groupby, limit=limit, offset=offset, orderby=orderby, lazy=lazy)
    
    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        domain = self._change_dynamic_domain(domain)
        return super().read_group(domain, fields, groupby, offset=offset, limit=limit, orderby=orderby, lazy=lazy)
    
    def _change_dynamic_domain(self, pre_domain=None):
        if self._context.get('search_intercompany_so'):
            self._cr.execute("""
                SELECT id FROM sale_order WHERE auto_purchase_order_id IS NOT NULL
                UNION
                SELECT auto_sale_order_id FROM purchase_order WHERE auto_sale_order_id IS NOT NULL
            """)
            pre_domain = [('id', 'in', [so[0] for so in self._cr.fetchall()])] + (pre_domain or [])
        
        return pre_domain


def _recompute_prices(self):
    lines_to_recompute = self._get_update_prices_lines()
    lines_to_recompute.invalidate_recordset(['pricelist_item_id'])
    lines_to_recompute.with_context(force_price_recomputation=True)._compute_price_unit()
    #lines_to_recompute.discount = 0.0
    #lines_to_recompute._compute_discount()
    self.show_update_pricelist = False

BaseSaleOrder._recompute_prices = _recompute_prices


def _prepare_purchase_order_data(self, company, company_partner):
    """ Generate purchase order values, from the SO (self)
        :param company_partner : the partner representing the company of the SO
        :rtype company_partner : res.partner record
        :param company : the company in which the PO line will be created
        :rtype company : res.company record
    """
    self.ensure_one()

    return {
        'name': 'New', #self.env['ir.sequence'].sudo().next_by_code('purchase.order'),
        'origin': self.name,
        'partner_id': company_partner.id,
        'date_order': self.date_order,
        'company_id': company.id,
        'fiscal_position_id': self.env['account.fiscal.position']._get_fiscal_position(company_partner).id,
        'payment_term_id': company_partner.property_supplier_payment_term_id.id,
        'auto_generated': True,
        'auto_sale_order_id': self.id,
        'partner_ref': self.name,
        'currency_id': self.currency_id.id,
        'order_line': [],
    }

ICBaseSaleOrder._prepare_purchase_order_data = _prepare_purchase_order_data


def _reset_price_unit(self):
    self.ensure_one()
    
    line = self.with_company(self.company_id)
    price = line._get_display_price()
    #product_taxes = line.product_id.taxes_id._filter_taxes_by_company(line.company_id)
    #price_unit = line.product_id._get_tax_included_unit_price_from_price(
    #    price,
    #    product_taxes=product_taxes,
    #    fiscal_position=line.order_id.fiscal_position_id,
    #)
    price_unit = price
    line.update({
        'price_unit': price_unit,
        'technical_price_unit': price_unit,
    })

BaseSaleOrderLine._reset_price_unit = _reset_price_unit
