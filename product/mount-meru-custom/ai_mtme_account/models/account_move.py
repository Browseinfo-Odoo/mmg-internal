# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from odoo.addons.account.models.account_move import AccountMove as BaseAccountMove

from datetime import date
from markupsafe import Markup
from json.decoder import JSONDecodeError
import traceback
import logging

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    def _get_default_exporter_partner_id(self):
        if self.env.company.country_id.code == 'IN':
            return self.env.company.partner_id
        else:
            return False
    
    source = fields.Char('Source Document', readonly=True, copy=False, index=True)
    
    comp_country_code = fields.Char(related='company_id.country_id.code')
    
    interest_charged = fields.Boolean(compute='_compute_interest_charged', store=True, index=True)
    interest_amount = fields.Monetary(compute='_compute_interest_amount', store=True)
    force_readonly_lines = fields.Boolean(copy=False, readonly=True)
    readonly_draft_fields = fields.Boolean(compute='_compute_readonly_draft_fields')
    can_edit_invoice_line = fields.Boolean(compute='_compute_can_edit_invoice_line')
    can_edit_invoice_line_qty = fields.Boolean(compute='_compute_can_edit_invoice_line')
    
    package_detail_ids = fields.One2many('account.move.package.detail', 'move_id', 'Package Details', copy=True)
    
    exporter_partner_id = fields.Many2one('res.partner', 'Exporter', default=_get_default_exporter_partner_id, tracking=True)
    importer_partner_id = fields.Many2one('res.partner', 'Importer', tracking=True)
    
    vessel_flight_code = fields.Char('Vessel/Flight No.', tracking=True)
    
    sale_order_id = fields.Many2one('sale.order', 'Sale Order', compute='_compute_sale_order_id')
    purchase_order_id = fields.Many2one('purchase.order', 'Purchase Order', compute='_compute_purchase_order_id')
    
    l10n_in_mode_view = fields.Char('Transportation Mode *', compute='_compute_l10n_in_mode_view')
    
    # shipping details (IN) ##########
    egm_code = fields.Integer('EGM No', help="Export General Manifest Number")
    egm_date = fields.Date('EGM Date', help="Export General Manifest Date")
    bl_code = fields.Char('BL No', help="Bill of Lading number")
    bl_date = fields.Date('BL Date', help="Bill of Lading Date")
    sb_code = fields.Integer('SB No', help="Shipping Bill number")
    sb_date = fields.Date('SB Date', help='Shipping Bill Date')
    rodtep_amount = fields.Float('RODTEP Amount', help='MEIS benefit')
    dbk_amount = fields.Float('DBK Amount', help='Duty Drawback Amount')
    port_loading_id = fields.Many2one('l10n_in.port.code', 'Port of Loading')
    port_destination_id = fields.Many2one('l10n_in.port.code', 'Port of Destination')
    port_discharge_id = fields.Many2one('l10n_in.port.code', 'Port of Discharge')
    ff_partner_id = fields.Many2one('res.partner', 'CHA/Freight Forwarder', help="Custom House Agent / Freight Forwarder")
    trip_code = fields.Integer('Vessel/Flight No')
    pre_carriage_by = fields.Char('Pre-Carriage By')
    pre_carrier_receipt_place = fields.Char('Place Of Receipt By Pre-Carrier')
    ##################################
    
    # export values (IN) #############
    nature_of_transaction_id = fields.Many2one('account.move.export.value.declaration.nature', 'Nature of Transaction')
    related_seller_buyer = fields.Boolean('Related Seller/Buyer', help='Whether seller and buyer are related?')
    dbk_type = fields.Char('DBK Type')
    dealer_partner_id = fields.Many2one('res.partner', 'Export Benefit Dealer', help='Authorized Dealer for Export Benefit')
    valuation_method = fields.Char('Method of Valuation')
    price_influence = fields.Boolean('Relationship Price Influence', help='Relationship has influenced the price')
    prev_export = fields.Boolean('Previous Export', help="Previous export of identical/similar goods")
    other_info = fields.Char('Any Other relevant information', help="Any Other relevant information (Attach Separate Sheet,if necessary)")
    export_declaration = fields.Text("Export Declaration", default="1 I / We hereby declare that the information furnished above is true, complete and correct in every correct in every respect.\n2 I/ We Undertake that the invoice is raised on the basis of Arm Length Method of pricing as the transfer pricing rules.")
    place = fields.Char('Place', default='Mumbai')
    signatory = fields.Char('Signatory', default='This is a computer generated document and hence does not require signature.')
    end_use_code = fields.Char('End Use Code')
    ##################################
    
    # commercial invoice values (AE) #############
    delivery_terms = fields.Char('Terms Of Delivery')
    dispatch_document = fields.Char('Dispatch Document No.')
    footer_note = fields.Text('Invoice Footer Notes', change_default=True)
    ##################################
    
    tangible_product_ids = fields.Many2many('product.product', 'Tangible Products', compute='_compute_tangible_product_ids')
    
    divison_analytic_account_id = fields.Many2one('account.analytic.account', 'Division Analytic Account', readonly=True)
    
    total_volume = fields.Float('Total Volume', compute='_compute_total_volume', store=True, tracking=True)
    
    freight_cost = fields.Float('Freight Cost', readonly=True, copy=False, digits=(16, 4))
    insurance_cost = fields.Float('Insurance Cost', readonly=True, copy=False, digits=(16, 4))
    
    @api.depends('state', 'readonly_draft_fields', 'freight_cost', 'insurance_cost')
    def _compute_can_edit_invoice_line(self):
        user_can_edit_line_qty = self.env.user.has_group('ai_mtme_account.edit_invoice_quantity_group')
        for acc_mv in self:
            acc_mv.can_edit_invoice_line = acc_mv.state == 'draft' and (not (acc_mv.readonly_draft_fields or acc_mv.freight_cost or acc_mv.insurance_cost))
            acc_mv.can_edit_invoice_line_qty = acc_mv.state == 'draft' and (user_can_edit_line_qty or not (acc_mv.readonly_draft_fields or acc_mv.freight_cost or acc_mv.insurance_cost))
    
    @api.depends('invoice_line_ids.total_volume')
    def _compute_total_volume(self):
        for acc_mv in self:
            acc_mv.total_volume = sum(acc_mv.invoice_line_ids.mapped('total_volume'))
    
    def _compute_lines_divison_analytic_account_id(self):        
        for acc_mv in self:
            analytic_account_ids = []
            
            for inv_line in acc_mv.invoice_line_ids:
                if inv_line.analytic_distribution:
                    for aa_id_str in inv_line.analytic_distribution.keys():
                        for aa_id in aa_id_str.split(','):
                            aa_id = int(aa_id)
                            if aa_id not in analytic_account_ids:
                                analytic_account_ids.append(aa_id)
            
            analytic_accounts = self.env['account.analytic.account'].browse(analytic_account_ids)
            divison_analytic_accounts = analytic_accounts.filtered(lambda aa: aa.plan_id.name.lower() in ('division', 'divisions'))
            
            if len(divison_analytic_accounts) > 1:
                raise UserError(_("You can only have 1 'Division' analytic account per entry but the following accounts were found: %s") % ', '.join(divison_analytic_accounts.mapped('name')))
            
            if divison_analytic_accounts:
                acc_mv.line_ids.divison_analytic_account_id = divison_analytic_accounts
                
                receivable_lines = acc_mv.line_ids.filtered_domain([('account_id.account_type','=','asset_receivable')])
                for receivable_line in receivable_lines:
                    if divison_analytic_accounts:
                        receivable_line.analytic_distribution = {divison_analytic_accounts.id: 100.0}
                    else:
                        receivable_line.analytic_distribution = {}
    
    @api.depends('invoice_line_ids.product_id')
    def _compute_tangible_product_ids(self):
        for acc_mv in self:
            acc_mv.tangible_product_ids = acc_mv.invoice_line_ids.product_id.filtered(lambda prd: prd.type == 'consu')
        
    def _compute_l10n_in_mode_view(self):
        l10n_in_mode_vals = dict(self._fields['l10n_in_mode'].selection)
        for acc_mv in self:
            if acc_mv.l10n_in_mode:
                acc_mv.l10n_in_mode_view = l10n_in_mode_vals.get(acc_mv.l10n_in_mode)
            else:
                acc_mv.l10n_in_mode_view = False
    
    def _compute_sale_order_id(self):
        for acc_mv in self:
            line_sale_orders = acc_mv.line_ids.sale_line_ids.order_id
            if line_sale_orders:
                acc_mv.sale_order_id = line_sale_orders[0]
            else:
                acc_mv.sale_order_id = False
    
    def _compute_purchase_order_id(self):
        for acc_mv in self:
            line_purchase_orders = acc_mv.line_ids.purchase_order_id
            if line_purchase_orders:
                acc_mv.purchase_order_id = line_purchase_orders[0]
            else:
                acc_mv.purchase_order_id = False
    
    def _compute_readonly_draft_fields(self):
        for acc_mv in self:
            acc_mv.readonly_draft_fields = bool(acc_mv.force_readonly_lines)
    
    @api.depends('move_type', 'invoice_payment_term_id', 'state', 'amount_residual')
    def _compute_interest_charged(self):
        for acc_mv in self:
            acc_mv.interest_charged = (
                acc_mv.move_type == 'out_invoice' and 
                acc_mv.state == 'posted' and 
                bool(acc_mv.invoice_payment_term_id.interest_charge) and 
                acc_mv.amount_residual > 0.0
            )
    
    @api.depends('invoice_date_due', 'interest_charged')
    def _compute_interest_amount(self):
        to_date = date.today()
        for acc_mv in self:
            acc_mv.interest_amount = acc_mv.invoice_payment_term_id._calc_interest(acc_mv.amount_total, acc_mv.invoice_date_due, to_date)
    
    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('active_model') in ('sale.order', 'purchase.order') and len(self.env.context.get('active_ids') or []) == 1:
            source = self.env[self.env.context['active_model']].browse(self.env.context['active_ids']).name
            for vals in vals_list:
                if not vals.get('source'): vals['source'] = source
        return super().create(vals_list)
    
    def btn_update_amount_with_fx(self):
        for acc_mv in self:
            if acc_mv.state == 'draft':
                conversion_rate = None
                lines_vals = []
                
                for line in acc_mv.line_ids:
                    if line.currency_id != line.company_id.currency_id:
                        if not conversion_rate:
                            conversion_rate = self.env['res.currency']._get_conversion_rate(line.currency_id, line.company_id.currency_id, company=line.company_id, date=line.date)
                        if line.credit:
                            lines_vals.append( (1, line.id, {'credit': line.company_id.currency_id.round(abs(line.amount_currency) * conversion_rate)}) )
                        elif line.debit:
                            lines_vals.append( (1, line.id, {'debit': line.company_id.currency_id.round(abs(line.amount_currency) * conversion_rate)}) )
                
                if lines_vals:
                    acc_mv.write({'line_ids': lines_vals})
    
    def btn_split(self):
        moves_affected = self.env['account.move']
        
        for acc_mv in self:
            record_a, record_b = acc_mv._split()
            moves_affected += (acc_mv + record_a + record_b)
        
        action = self.env['ir.actions.act_window']._for_xml_id('account.action_move_line_form')
        action['domain'] = [('id','in',moves_affected.ids)]
        return action
    
    def btn_remove_freight_insurance_cost(self):
        self.action_remove_freight_insurance_cost()
    
    def action_remove_freight_insurance_cost(self):
        self.write({'freight_cost': False, 'insurance_cost': False})
        
        for line in self.invoice_line_ids:
            if line.original_price_unit:
                line.price_unit = line.original_price_unit
                line.original_price_unit = line.freight_cost = line.insurance_cost = 0.0
        
        for inv in self:
            inv.message_post(body=_('Freight/insurance costs removed.'))
    
    def _split(self):
        self.ensure_one()
        
        if self.state != 'draft':
            raise ValidationError(_("Only draft invoices/refunds can be splitted!"))
        
        if len(self.invoice_line_ids) < 2:
            raise ValidationError(_("Only invoices/refunds with 2 or more lines can be splitted!"))
        
        self_html_link = self._get_html_link(title=_('Splited Record'))
        
        copy_false_fields = [f.name for f in list(self._fields.values()) if not f.copy]
        
        product_lines = self.invoice_line_ids.filtered(lambda invl: invl.display_type == 'product')
        half = int(len(product_lines) / 2)
        a_lines = product_lines[:half]
        b_lines = product_lines[half:]
        
        acc_mv_copy_values = {
            'line_ids': [],
            'invoice_date': self.invoice_date,
            'invoice_date_due': self.invoice_date_due,
            'user_id': self.user_id.id,
            'bank_partner_id': self.bank_partner_id.id,
            'zm_lpo_number': self.zm_lpo_number,
            'retail_sale': self.retail_sale,
        }
        
        invoice_a = self.with_context(avoid_message_log_batch=True).copy(acc_mv_copy_values)
        for a_line in a_lines:
            a_line.copy({'move_id': invoice_a.id, 'purchase_line_id': a_line.purchase_line_id.id, 'sale_line_ids': a_line.sale_line_ids.ids})
        invoice_a.message_post(body=Markup(_('Record created from the split of %s') % self_html_link))
        
        invoice_b = self.with_context(avoid_message_log_batch=True).copy(acc_mv_copy_values)
        for b_line in b_lines:
            b_line.copy({'move_id': invoice_b.id, 'purchase_line_id': b_line.purchase_line_id.id, 'sale_line_ids': b_line.sale_line_ids.ids})
        invoice_b.message_post(body=Markup(_('Record created from the split of %s') % self_html_link))
        
        self.button_cancel()
        self.message_post(body=Markup(_('Record splited into %s and %s') % (invoice_a._get_html_link(title=_('Slip Record A')), invoice_b._get_html_link(title=_('Slip Record B')))))
        
        return invoice_a, invoice_b
    
    def _post(self, soft=True):
        for acc_mv in self:
            if acc_mv.move_type in ('in_invoice', 'in_receipt', 'in_refund'):
                if not acc_mv.ref:
                    raise ValidationError(_('Bill reference is required to be set!'))
                
                posted_duplicated_moves = acc_mv.duplicated_ref_ids.filtered(lambda dp: dp.state == 'posted')
                if posted_duplicated_moves:
                    raise ValidationError(_(f"The bill reference is being used by another purchase: {', '.join(posted_duplicated_moves.mapped('name'))}"))
        
        return super()._post(soft=soft)
    
    def _get_l10n_in_edi_response_json(self):
        try:
            return super()._get_l10n_in_edi_response_json()
        except (JSONDecodeError, AttributeError):
            _logger.exception('IN invoice credentials json crash')
            return None
    
    def _get_l10n_in_supplier_details(self, inv_lines):
        ret = {}
        
        for inv_line in inv_lines:
            if inv_line.vendor_bill_id.partner_id:
                if inv_line.vendor_bill_id.partner_id not in ret:
                    ret[inv_line.vendor_bill_id.partner_id] = {
                        'supplier': inv_line.vendor_bill_id.partner_id,
                        'bills': inv_line.vendor_bill_id,
                    }
                else:
                    ret[inv_line.vendor_bill_id.partner_id]['bills'] |= inv_line.vendor_bill_id
        
        return list(ret.values())
    
    def _get_name_invoice_report(self):
        if self.comp_country_code == 'AE':
            return 'ai_mtme_account.report_commercial_invoice_document'
        return super()._get_name_invoice_report()
    
    def _reverse_moves(self, default_values_list=None, cancel=False):
        if default_values_list:
            for move, default_values in zip(self, default_values_list):
                default_values.update({
                    'source': move.source,
                })
        return super()._reverse_moves(default_values_list=default_values_list, cancel=cancel)
    
    def _inter_company_create_invoices(self):
        if not self.env.context.get('avoid_inter_company_create_invoice'):
            return super()._inter_company_create_invoices() # return super(AccountMove, self.with_context(validate_analytic=False))._inter_company_create_invoices()
    
    def _cron_invoices_interest_amount_update(self):
        invoices = self.search([('interest_charged','=',True)])
        invoices._compute_field_value(self._fields['interest_amount'])
    

@api.depends('restrict_mode_hash_table', 'state', 'inalterable_hash', 'partner_id')
def _compute_show_reset_to_draft_button(self):
    companies = self.env['res.company'].sudo().search([])
    for move in self:
        move.show_reset_to_draft_button = (
            not self._is_move_restricted(move) \
            and (move.state == 'cancel' or (move.state == 'posted' and not move.need_cancel_request)) \
            and (move.partner_id not in companies.partner_id or (move.company_id.country_id.code == 'MW' and move.partner_id.country_id.code == 'MW'))  # 27690
        )
BaseAccountMove._compute_show_reset_to_draft_button = _compute_show_reset_to_draft_button

def _prepare_product_base_line_for_taxes_computation(self, product_line):  # copy from base to change price_unit due to rounding issues #21707
    self.ensure_one()
    is_invoice = self.is_invoice(include_receipts=True)
    sign = self.direction_sign if is_invoice else 1
    if is_invoice:
        rate = self.invoice_currency_rate
    else:
        rate = (abs(product_line.amount_currency) / abs(product_line.balance)) if product_line.balance else 0.0
    
    price_unit = ((product_line.freight_cost or product_line.insurance_cost) and (product_line.original_price_unit + ((product_line.freight_cost + product_line.insurance_cost) / product_line.quantity)) or product_line.price_unit) if is_invoice else product_line.amount_currency

    kwargs = {
        'price_unit': price_unit,
        'quantity': product_line.quantity if is_invoice else 1.0,
        'discount': product_line.discount if is_invoice else 0.0,
        'rate': rate,
        'sign': sign,
        'special_mode': False if is_invoice else 'total_excluded',
        'name': product_line.name,
    }

    if product_line in product_line._get_discount_lines():
        kwargs['special_type'] = 'global_discount'
    elif product_line in product_line._get_downpayment_lines():
        kwargs['special_type'] = 'down_payment'

    return self.env['account.tax']._prepare_base_line_for_taxes_computation(product_line, **kwargs)
BaseAccountMove._prepare_product_base_line_for_taxes_computation = _prepare_product_base_line_for_taxes_computation


class AccountMoveExportValueDeclaration(models.Model):
    _name = 'account.move.export.value.declaration.nature'
    _description = 'Invoice Export Value Declaration Nature'
    
    name = fields.Char('Name', required=True)
    

class AccountMovePackageDetail(models.Model):
    _name = 'account.move.package.detail'
    _description = 'Invoice Package Details'
    _order = 'package_number ASC'
    
    move_id = fields.Many2one('account.move', 'Invoice', required=True, ondelete='cascade', readonly=True)
    package_number = fields.Integer('Package Number', required=True)
    number_of_packages = fields.Integer('Number Of Packages', default=1, required=True)
    product_id = fields.Many2one('product.product', 'Product', required=False)
    quantity = fields.Float('Quantity', readonly=True, compute='_compute_quantity', store=True)
    uom_id = fields.Many2one('uom.uom', 'UOM', required=True, domain=[('category_id.name', '=', 'Length / Distance')], help="The Unit Of Measure for this Package")
    length = fields.Float('Length', digits=(16, 4))
    width = fields.Float('Width', digits=(16, 4))
    height = fields.Float('Height', digits=(16, 4))
    package_type = fields.Char('Type of Package', required=True)
    weight_net = fields.Float('Net Weight (Kg)', digits=(16, 4))
    weight_gross = fields.Float('Gross Weight (Kg)', digits=(16, 4))
    package_detail_line_ids = fields.One2many('account.move.package.detail.line', 'detail_id', 'Package Detail Lines', copy=True)
    
    @api.depends('package_detail_line_ids.product_qty')
    def _compute_quantity(self):
        for detail in self:
            detail.quantity = sum(detail.package_detail_line_ids.mapped('product_qty'))
    
    @api.onchange('package_number')
    def _onchange_package_number(self):
        if self.package_number == 0:
            self.package_number = len(self.move_id.package_detail_ids)
    
    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id
    
    @api.model
    def default_get(self, default_fields):
        ret = super().default_get(default_fields)
        
        if 'package_detail_line_ids' in default_fields and not ret.get('package_detail_line_ids') and self._context.get('lines_default_from_move'):
            move = self.env['account.move'].browse(self._context['lines_default_from_move'])
            
            package_detail_line_ids = []
            for inv_line in move.invoice_line_ids:
                if inv_line.display_type == 'product' and inv_line.product_id.type == 'consu':
                    package_detail_line_ids.append((0, 0, {
                        'account_move_line_id': inv_line.id,
                    }))
            
            ret['package_detail_line_ids'] = package_detail_line_ids
        
        return ret
    

class AccountMovePackageDetailLine(models.Model):
    _name = 'account.move.package.detail.line'
    _description = 'Account Move Package Detail Line'
    
    detail_id = fields.Many2one('account.move.package.detail', 'Packaging Detail', required=True, ondelete='cascade', readonly=True)
    move_id = fields.Many2one(related='detail_id.move_id', readonly=True, store=True)
    account_move_line_id = fields.Many2one('account.move.line', 'Invoice Line', required=True)
    product_id = fields.Many2one(related='account_move_line_id.product_id', readonly=True, store=True)
    product_uom_id = fields.Many2one(related='account_move_line_id.product_uom_id', readonly=True, store=True)
    invoice_qty = fields.Float('Invoiced Quantity', related='account_move_line_id.quantity', readonly=True, store=True)
    product_qty = fields.Float('Packed Quantity', required=True, default=0.0)
    product_qty_delivered = fields.Float('Product Quantity Delivered', compute='_compute_qtys', readonly=True)
    product_qty_left = fields.Float('Quantity Left', compute='_compute_qtys', readonly=True)
    
    @api.depends('product_qty', 'invoice_qty', 'account_move_line_id', 'detail_id', 'detail_id.package_detail_line_ids.product_qty', 'detail_id.package_detail_line_ids.account_move_line_id',)
    def _compute_qtys(self):
        for line in self:
            if not line.detail_id or not line.account_move_line_id:
                line.product_qty_delivered = 0.0
                line.product_qty_left = line.invoice_qty or 0.0
                
            else:
                siblings = self.search([('account_move_line_id', '=', line.account_move_line_id.id), ('id', 'not in', line.ids)])
                previous_total = siblings and sum(siblings.mapped('product_qty')) or 0.0
                
                line.product_qty_delivered = line.product_qty + previous_total
                line.product_qty_left = line.invoice_qty - line.product_qty - previous_total
    
    @api.constrains('product_qty', 'account_move_line_id', 'detail_id')
    def _check_not_overpack(self):
        for line in self:
            if not line.detail_id or not line.account_move_line_id:
                continue
            
            siblings = self.search([('account_move_line_id', '=', line.account_move_line_id.id)])
            total = siblings and sum(siblings.mapped('product_qty')) or 0.0
            inv_qty = line.invoice_qty or 0.0
            
            if total - inv_qty > 1e-6:
                raise ValidationError(_("Packed quantity (%.2f) exceeds invoiced quantity (%.2f) for line '%s'.") % (total, inv_qty, line.account_move_line_id.display_name))
    

class L10nInPortCode(models.Model):
    _inherit = 'l10n_in.port.code'
    _rec_names_search = ['name', 'code']
    
    type = fields.Selection([('Air','Air'),('Ship','Ship')], 'Port Type')
    address = fields.Char('Port Address')
    
    @api.depends('name', 'code')
    def _compute_display_name(self):
        for port in self:
            port.display_name = f'[{port.code}] {port.name}'
    