# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from odoo.tools import frozendict

import datetime
import ast
import random
import logging

_logger = logging.getLogger(__name__)
_advisory_lock_number = random.randint(1, 10000000000000)

_SALES_SOURCES = [
    ('Middleware', 'Middleware'),
    ('Fleet', 'Fleet'),
    ('Import', 'Import'),
    ('RHT FBS', 'RHT FBS'),
    ('Fuelize', 'Fuelize'),
    ('Bahwan HOS', 'Bahwan HOS'),
    ('Bahwan Fleet', 'Bahwan Fleet'),
]
_SALES_TYPES = [
    ('CASH SALE', 'CASH SALE'),
    ('CARD SALE', 'CARD SALE'),
    ('CREDIT SALE', 'CREDIT SALE'),
    ('FLEET', 'FLEET'),
    ('OWN CON', 'OWN CON'),
    ('PUMP TEST', 'PUMP TEST'),
    ('LYLT A', 'LYLT A'),
    ('LYLT R', 'LYLT R'),
    ('ADVANCED', 'ADVANCED'),
]


class RetailSaleRequestLog(models.Model):
    _name = 'retail.sale.request.log'
    _description = 'Retail Sale Request Error Log'
    _order = 'id DESC'
    
    platform = fields.Char('Platform', index=True)
    endpoint = fields.Char('Endpoint')
    full_path_req = fields.Char('Full Path')
    date_time = fields.Datetime(default=fields.Datetime.now, index=True)
    payload = fields.Text('Payload')
    http_resp_code = fields.Integer('Response Code', aggregator=None)
    http_resp_msg = fields.Char('Response Message')
    fail_transactions = fields.Char('Failed Transaction IDs')
    
    @api.model
    @api.readonly
    def web_read_group(self, domain, fields, groupby, limit=None, offset=0, orderby=False, lazy=True):
        if not orderby and any(g for g in groupby if 'date_time' in g): orderby = 'date_time DESC'
        return super().web_read_group(domain, fields, groupby, limit=limit, offset=offset, orderby=orderby, lazy=lazy)
    

class RetailSaleErrorTag(models.Model):
    _name = 'retail.sale.error.tag'
    _description = 'Retail Sale Error Tag'
    
    name = fields.Char('Name', required=True)
    key = fields.Char('Technical Key', required=True, readonly=True)
    color = fields.Integer('Color')
    

class RetailSaleOrder(models.Model):
    _name = 'retail.sale.order'
    _description = 'Retail Sale Order'
    _rec_name = 'order_ref'
    
    order_ref = fields.Char('Order Reference', required=True, index=True)
    source = fields.Selection(_SALES_SOURCES, 'Source', required=True)
    po_code = fields.Char('PO Code')
    convenience_fee = fields.Monetary('Convenience Fee')
    company_id = fields.Many2one('res.company', 'Company', index=True)
    currency_id = fields.Many2one('res.currency', 'Currency')
    line_ids = fields.One2many('retail.sale', 'order_id', 'Order Lines')
    payment_reference = fields.Char('Payment Reference')
    delivery_code = fields.Char('Delivery Code')
    
    date = fields.Date('Order Date')
    timestamp = fields.Char('Timestamp')
    
    _sql_constraints = [
        ('order_ref_source_uniq', "unique(order_ref, source)", "Order reference and source need to be unique!")
    ]
    

class RetailSale(models.Model):
    _name = 'retail.sale'
    _description = 'Retail Sale'
    _rec_name = 'transaction_id'
    
    order_id = fields.Many2one('retail.sale.order', 'Retail Order', ondelete='cascade')
    transaction_id = fields.Char('Transaction ID', index=True)
    transaction_ref = fields.Char('Transaction Reference')
    business_date = fields.Date('Business Date')
    date = fields.Date('Transaction Date')
    timestamp = fields.Char('Timestamp')
    warehouse_code = fields.Char('Plant/Station Code')
    warehouse_name = fields.Char('Plant/Station Name')
    shift = fields.Char('Shift')
    pump = fields.Char('Pump #')
    sale_type = fields.Char('Sale Type')
    customer_code = fields.Char('Customer #')
    customer_name = fields.Char('Customer Name')
    location_code = fields.Char('Location #')
    location_name = fields.Char('Location Name')
    card_number = fields.Char('Card Number')
    booklet_code = fields.Char('Booklet #')
    product_name = fields.Char('Product Name')
    product_code = fields.Char('Product Code')
    qty = fields.Float('Sale Quantity')
    unit_price = fields.Monetary('Unit Price')
    total_price = fields.Monetary('Total Price')
    employee_code = fields.Char('Employee #')
    vehicle_plate = fields.Char('Vehicle Register Number')
    discount = fields.Float('Discount')
    fleet_cust_code = fields.Char('Fleet Customer ID')
    vat_code = fields.Char('VAT Code')
    
    comp_error_message = fields.Text('Comp. Error Message')
    
    warehouse_id = fields.Many2one('stock.warehouse', 'Plant/Station', index=True)
    partner_id = fields.Many2one('res.partner', 'Client', index=True)
    partner_shipping_id = fields.Many2one('res.partner', 'Delivery Address')
    employee_id = fields.Many2one('hr.employee', 'Employee', index=True)
    sale_order_id = fields.Many2one('sale.order', 'Sale Order', index=True, copy=False)
    company_id = fields.Many2one('res.company', 'Company', index=True)
    journal_id = fields.Many2one('account.journal', 'Payment Journal', index=True)
    product_id = fields.Many2one('product.product', 'Product', index=True)
    currency_id = fields.Many2one('res.currency', 'Currency')
    
    smart_invoice_indicator = fields.Boolean('Smart Invoice Indicator')
    smart_invoice_code = fields.Char('Smart Invoice Number')
    
    source = fields.Selection(_SALES_SOURCES, 'Source', required=True, default='Middleware')
    
    error_tag_ids = fields.Many2many('retail.sale.error.tag', 'retail_sale_error_tags_rel', 'retail_sale_id', 'error_tag_id', 'Error Tags')
    
    processed = fields.Boolean('Processed', compute='_compute_processed', store=True, index=True)
    with_error = fields.Boolean('With Errors', compute='_compute_with_error', store=True, index=True)
    ignored = fields.Boolean('Ignored', compute='_compute_ignored', store=True, index=True)
    
    _sql_constraints = [
        ('transaction_id_source_company_id_uniq', "unique(transaction_id, source, company_id)", "Retail sale duplication warning by Transaction ID / Source / Company!")
    ]
    
    @api.depends('source', 'sale_type')
    def _compute_ignored(self):
        for rs in self:
            rs.ignored = (rs.source == 'Bahwan Fleet') or \
                         (rs.source == 'Bahwan HOS' and rs.sale_type in ('FLEET', 'OWN CON', 'PUMP TEST', 'LYLT A', 'LYLT R'))
    
    @api.depends('sale_order_id')
    def _compute_processed(self):
        for rs in self:
            rs.processed = bool(rs.sale_order_id)
    
    @api.depends('comp_error_message')
    def _compute_with_error(self):
        for rs in self:
            rs.with_error = bool(rs.comp_error_message)
    
    def _compute_display_name(self):
        for retail_sale in self:
            retail_sale.display_name = _('Retail Sale %s') % retail_sale.transaction_id
    
    @api.constrains('date')
    def _check_date(self):
        today = fields.Date.today()
        for rs in self:
            if rs.date and rs.date > today:
                raise UserError(_("Transaction date can't be set in the future!"))
    
    def unlink(self):
        if any(self.mapped('processed')):
            raise UserError(_('At least one retail sale being deleted is already processed! Only unprocessed retail sales can be removed!'))
        
        orders_to_check = self.order_id
        
        ret = super().unlink()
        
        for order_to_check in orders_to_check:
            if not order_to_check.line_ids:
                order_to_check.unlink()
        
        return ret
    
    def btn_validate_all(self):
        sales = self.search([('sale_order_id','=',False),('ignored','=',False)])
        if not sales:
            return self._return_notification(_('Retail sales validation'), _('No available sales to validate'), ntype='info', sticky=True)
        
        return sales.btn_validate_selected()
    
    def btn_validate_selected(self):
        if not self:
            return
        
        sales_to_validate = self.filtered(lambda rs: not rs.sale_order_id and not rs.ignored)
        
        if not sales_to_validate:
            return self._return_notification(_('Retail sales validation'), _('Only unprocessed and valid (not ignored) sales can be validated!'), ntype='warning', sticky=True)
        
        sales_to_validate._validate_sales()
        
        error_sales = sales_to_validate.filtered(lambda rs: rs.comp_error_message)
        valid_sales = sales_to_validate - error_sales
        
        if valid_sales and not error_sales:
            return self._return_notification(_('Retail sales validation'), _('All %s sales were successfully validated.') % len(valid_sales), ntype='success', sticky=True)
        elif valid_sales and error_sales:
            return self._return_notification(_('Retail sales validation'), _('%s sales were successfully validated but %s sales have warnings!') % (len(valid_sales), len(error_sales)), ntype='warning', sticky=True)
        else:
            return self._return_notification(_('Retail sales validation'), _('All %s sales have warnings!') % len(error_sales), ntype='danger', sticky=True)
    
    def btn_process_all(self):
        sales = self.search([('sale_order_id','=',False),('ignored','=',False)])
        if not sales:
            return self._return_notification(_('Retail sales validation'), _('No available sales to process!'), ntype='info', sticky=True)
        
        return sales.btn_process_selected()
    
    def btn_process_selected(self):
        if not self:
            return
        
        sales_to_process = self.filtered(lambda rs: not rs.sale_order_id and not rs.ignored)
        
        if not sales_to_process:
            return self._return_notification(_('Retail sales process'), _('Only unprocessed and valid (not ignored) sales can be processed!'), ntype='warning', sticky=True)
        
        sales_to_process._validate_sales()
        
        error_sales = sales_to_process.filtered(lambda rs: rs.comp_error_message)
        if error_sales:
            return self._return_notification(_('Retail sales process'), _("From a total of %s sales %s weren't successfully validated! All sales need to be valid to process the entire sales batch.") % (len(sales_to_process), len(error_sales)), ntype='danger', sticky=True)
        
        sales_to_process._process_sales()
        
        error_sales = sales_to_process.filtered(lambda rs: rs.comp_error_message)
        processed_sales = sales_to_process - error_sales
        
        if processed_sales and not error_sales:
            return self._return_notification(_('Retail sales process'), _('All %s sales were successfully processed.') % len(processed_sales), ntype='success', sticky=True)
        elif processed_sales and error_sales:
            return self._return_notification(_('Retail sales validation'), _('%s sales were successfully processed but %s sales had errors and were not processed!') % (len(processed_sales), len(error_sales)), ntype='warning', sticky=True)
        else:
            return self._return_notification(_('Retail sales validation'), _('All %s sales had errors and were not processed!') % len(error_sales), ntype='danger', sticky=True)
    
    def _validate_sales(self):
        if not self:
            return
        
        cr = self._cr
        
        cr.execute('SELECT key, id FROM retail_sale_error_tag')
        error_tags_cache = dict(cr.fetchall())
        
        for company in self.mapped('company_id'):
            company_id = company.id
            
            company_sales = self.filtered(lambda rs: rs.company_id == company)
            company_sales |= company_sales.order_id.line_ids.filtered(lambda rs: not rs.processed and not rs.ignored)
            
            cr.execute('SELECT UPPER(hos_code), id, cash_journal_id, analytic_account_id FROM stock_warehouse WHERE company_id = %s AND hos_code IS NOT NULL', (company_id,))
            warehouses_cache = {j[0]: {'id': j[1], 'cj': j[2], 'ac': j[3]} for j in cr.fetchall()}
            
            cr.execute('''
                SELECT DISTINCT ON (ptn1.ref) ptn1.ref, ptn1.id, COUNT(ptn2.*)
                FROM res_partner ptn1
                LEFT JOIN (
                    SELECT partner_id, COUNT(*) AS count
                    FROM res_partner_companies_rel
                    GROUP BY partner_id
                ) ptnc ON ptnc.partner_id = ptn1.id
                LEFT JOIN (
                    SELECT partner_id, company_id, COUNT(*) AS count
                    FROM res_partner_companies_rel
                    GROUP BY partner_id, company_id
                ) ptnc2 ON ptnc2.partner_id = ptn1.id AND ptnc2.company_id = %s
                LEFT JOIN res_partner ptn2 ON ptn1.id != ptn2.id AND ptn1.ref = ptn2.ref
                WHERE (ptnc IS NULL OR ptnc2.count = 1)
                AND ptn1.ref IS NOT NULL
                AND ptn1.type = 'contact'
                GROUP BY ptn1.id
            ''', (company_id,))
            clients_cache = {j[0]: {'id': j[1], 'ct': j[2]} for j in cr.fetchall()}
            
            cr.execute('SELECT barcode, id FROM hr_employee WHERE company_id = %s AND barcode IS NOT NULL', (company_id,))
            employees_cache = dict(cr.fetchall())
            
            cr.execute('SELECT hos_code, id FROM account_journal WHERE company_id = %s AND hos_code IS NOT NULL', (company_id,))
            journals_cache = dict(cr.fetchall())
            
            cr.execute('''
                SELECT DISTINCT prd.hos_product_code, prd.id
                FROM product_product prd
                INNER JOIN product_template prdt ON prd.product_tmpl_id = prdt.id
                LEFT JOIN (
                    SELECT product_id, COUNT(*) AS count
                    FROM product_template_companies_rel
                    GROUP BY product_id
                ) prdc ON prdc.product_id = prdt.id
                LEFT JOIN (
                    SELECT product_id, company_id, COUNT(*) AS count
                    FROM product_template_companies_rel
                    GROUP BY product_id, company_id
                ) prdc2 ON prdc2.product_id = prdt.id AND prdc2.company_id = %s
                WHERE prd.hos_product_code IS NOT NULL
                AND prdt.active = TRUE
                AND (prdc IS NULL OR prdc2.count = 1)
                GROUP BY prd.id
            ''', (company_id,))
            products_cache = dict(cr.fetchall())
            
            walkin_customer = self.env.ref('ai_mtme_hos.walkin_customer', raise_if_not_found=False)
            ecommerce_gas_customer = self.env.ref('__export__.res_partner_702276_3f17c339', raise_if_not_found=False)
            ecommerce_gas_customer_id = ecommerce_gas_customer and ecommerce_gas_customer.id or clients_cache.get('205256', {}).get('id')
            default_cash_pricelist = self._get_cash_pricelist(company_id)
            
            cr.execute("SELECT hos_code, id FROM account_tax WHERE hos_code IS NOT NULL AND company_id = %s", (company_id,))
            taxes_cache = dict(cr.fetchall())
            
            for retail_sale in company_sales.sudo():
                if retail_sale.ignored:
                    continue
                
                if retail_sale.sale_order_id:  # was processed?
                    continue
                
                comp_error_messages = []
                error_tag_ids = []
                
                if retail_sale.qty <= 0.0:
                    comp_error_messages.append(_('- Sale quantity needs to be bigger than 0'))
                    error_tag_ids.append(error_tags_cache.get('no_qty'))
                
                if retail_sale.warehouse_code:
                    wh_code = retail_sale.warehouse_code.upper()
                    warehouse_data = warehouses_cache.get(wh_code)
                    if not warehouse_data:
                        comp_error_messages.append(_('- Warehouse with HOS code %s not found') % retail_sale.warehouse_code)
                        error_tag_ids.append(error_tags_cache.get('wh_code_not_found'))
                        warehouse_id = cash_journal_id = None
                    else:
                        warehouse_id = warehouse_data['id']
                        cash_journal_id = warehouse_data['cj']
                        analytic_account_id = warehouse_data['ac']
                        
                        if not analytic_account_id:
                            comp_error_messages.append(_('- Warehouse with HOS code %s has no analytic account set') % retail_sale.warehouse_code)
                            error_tag_ids.append(error_tags_cache.get('wh_no_cc'))
                else:
                    comp_error_messages.append(_('- Warehouse code not supplied!'))
                    error_tag_ids.append(error_tags_cache.get('no_wh_code'))
                    warehouse_id = cash_journal_id = wh_code = None
                
                if retail_sale.product_code:
                    product_id = products_cache.get(retail_sale.product_code)
                    if not product_id:
                        comp_error_messages.append(_("- Product with HOS code '%s' not found") % retail_sale.product_code)
                        error_tag_ids.append(error_tags_cache.get('prd_code_not_found'))
                else:
                    comp_error_messages.append(_('- Product code not supplied!'))
                    error_tag_ids.append(error_tags_cache.get('no_prd_code'))
                    product_id = False
                
                if retail_sale.source == 'Fuelize' and retail_sale.sale_type == 'CASH SALE' and ecommerce_gas_customer:
                    partner_id = ecommerce_gas_customer_id
                
                else:
                    if retail_sale.customer_code:
                        partner_data = clients_cache.get(retail_sale.customer_code.strip())
                        if not partner_data:
                            customer_name = retail_sale.customer_name
                            if customer_name:
                                partner_id = self.env['res.partner'].sudo().create({
                                    'name': customer_name,
                                    'ref': retail_sale.customer_code,
                                }).id
                                clients_cache[retail_sale.customer_code] = {'id': partner_id, 'ct': 0}
                            else:
                                comp_error_messages.append(_('- Customer with code %s not found and no customer name received!') % retail_sale.customer_code)
                                error_tag_ids.append(error_tags_cache.get('ptn_code_not_found'))
                                partner_id = None
                        else:
                            if partner_data['ct']:
                                comp_error_messages.append(_("- There are %d contacts with the same customer code '%s'!") % (partner_data['ct'] + 1, retail_sale.customer_code))
                                error_tag_ids.append(error_tags_cache.get('multi_prd_code'))
                                partner_id = None
                            else:
                                partner_id = partner_data['id']
                    else:
                        if walkin_customer:
                            partner_id = walkin_customer.id
                        else:
                            comp_error_messages.append(_('- Walk In customer not found!'))
                            error_tag_ids.append(error_tags_cache.get('no_wic'))
                            partner_id = None
                
                if partner_id:
                    if retail_sale.location_code:
                        cr.execute("SELECT id FROM res_partner WHERE parent_id = %s AND type = 'delivery' AND ref = %s", (partner_id, retail_sale.location_code))
                        partner_shipping_tpl = cr.fetchone()
                        
                        if partner_shipping_tpl and partner_shipping_tpl[0]:
                            partner_shipping_id = partner_shipping_tpl[0]
                        
                        else:
                            if retail_sale.location_name:
                                partner_shipping_id = self.env['res.partner'].sudo().create({
                                    'name': f'{retail_sale.customer_name or retail_sale.customer_code} ' + _('Address') + f' - {retail_sale.location_code}',
                                    'ref': retail_sale.location_code,
                                    'street': retail_sale.location_name,
                                    'type': 'delivery',
                                    'parent_id': partner_id,
                                }).id
                            
                            else:
                                comp_error_messages.append(_('- Customer address/location with code %s not found and no address/location name received!') % retail_sale.location_name)
                    else:
                        partner_shipping_id = partner_id

                else:
                    partner_shipping_id = None
                
                if retail_sale.employee_code and employees_cache.get(retail_sale.employee_code):
                    employee_id = employees_cache[retail_sale.employee_code]
                else:
                    employee_id = None
                
                if not retail_sale.sale_type:
                    comp_error_messages.append(_('- Sale type not received!'))
                    error_tag_ids.append(error_tags_cache.get('no_sale_type'))
                
                journal_id = False
                if retail_sale.sale_type == 'CASH SALE':
                    if warehouse_id and not cash_journal_id:
                        comp_error_messages.append(_('- No cash journal defined on the warehouse %s!') % (wh_code or '?'))
                        error_tag_ids.append(error_tags_cache.get('wh_co_cash_jn'))
                    else:
                        journal_id = cash_journal_id
                    
                    if not default_cash_pricelist and (not warehouse_id or not self.env['stock.warehouse'].browse(warehouse_id).hos_pricelist_id):
                        comp_error_messages.append(_('- No company HOS cash pricelist defined!'))
                        error_tag_ids.append(error_tags_cache.get('no_comp_pricel'))
                
                elif retail_sale.sale_type == 'CARD SALE':
                    journal_id = journals_cache.get(retail_sale.customer_name)
                    if not journal_id:
                        comp_error_messages.append(_("- Bank journal with HOS code '%s' not found!") % retail_sale.customer_name)
                        error_tag_ids.append(error_tags_cache.get('jn_code_not_found'))
                    
                    if not default_cash_pricelist and (not warehouse_id or not self.env['stock.warehouse'].browse(warehouse_id).hos_pricelist_id):
                        comp_error_messages.append(_('- No company HOS cash pricelist defined!'))
                        error_tag_ids.append(error_tags_cache.get('no_comp_pricel'))
                
                elif retail_sale.sale_type in ('CREDIT SALE', 'FLEET'):
                    if partner_id:
                        partner = self.env['res.partner'].browse(partner_id)
                        if not partner.with_company(company).property_product_pricelist:
                            comp_error_messages.append(_('- Credit sale client has no pricelist set!'))
                            error_tag_ids.append(error_tags_cache.get('ptn_pricel_not_set'))
                
                if retail_sale.vat_code and retail_sale.vat_code not in taxes_cache:
                    comp_error_messages.append(_("- No tax found with the API VAT Code = '%s'!") % retail_sale.vat_code)
                
                if comp_error_messages:
                    comp_error_message = '\n'.join(comp_error_messages)
                    retail_sale.write({
                        'warehouse_id': warehouse_id,
                        'partner_id': partner_id,
                        'employee_id': employee_id,
                        'journal_id': journal_id,
                        'product_id': product_id,
                        'partner_shipping_id': partner_shipping_id,
                        'comp_error_message': comp_error_message,
                        'error_tag_ids': [(6,0,error_tag_ids)],
                    })
                else:
                    retail_sale.write({
                        'warehouse_id': warehouse_id,
                        'partner_id': partner_id,
                        'employee_id': employee_id,
                        'journal_id': journal_id,
                        'product_id': product_id,
                        'partner_shipping_id': partner_shipping_id,
                        'comp_error_message': False,
                        'error_tag_ids': [(6,0,[])],
                    })
    
    def _process_sales(self):
        self = self
        
        retail_sales_ac_cache = {}
        analytic_dest_cache = {}
        sales_grouped = {}
        
        self._cr.execute('SELECT pg_try_advisory_lock(%s);', (_advisory_lock_number,))
        lock_acquired = self._cr.fetchone()[0]
        
        if not lock_acquired:
            raise ValidationError(_('The computation of retail sales is already ongoing! Please wait until it is finished to process more retail sales.'))
        
        convenience_fee_product = None
        
        company_taxes_cache = {}
        def get_company_tax(company, tax_code):
            if company.id not in company_taxes_cache:
                cr.execute("SELECT hos_code, id FROM account_tax WHERE hos_code IS NOT NULL AND company_id = %s", (company.id,))
                company_taxes_cache[company.id] = dict(cr.fetchall())
            
            return company_taxes_cache[company.id][tax_code]
        
        self |= self.order_id.line_ids.filtered(lambda rs: not rs.processed and not rs.ignored)
        
        try:
            for rs in self.sudo().filtered(lambda rs: not rs.sale_order_id and not rs.ignored):
                group_key = (rs.sale_type, rs.warehouse_id, rs.partner_id, rs.partner_shipping_id, rs.date, rs.company_id, rs.journal_id, rs.warehouse_id.analytic_account_id.id, rs.source, rs.order_id)
                if group_key not in sales_grouped:
                    sales_grouped[group_key] = rs
                else:
                    sales_grouped[group_key] += rs
            
            if sales_grouped:
                cr = self._cr
                cr.commit()
                
                cr.execute('SELECT key, id FROM retail_sale_error_tag')
                error_tags_cache = dict(cr.fetchall())
                
                so_env = self.env['sale.order'].sudo().with_context(no_sale_date_update=True)
                payments_env = self.env['account.payment'].sudo()
                anal_acc_env = self.env['account.analytic.account'].sudo()
                block_sale_env = self.env['block.sale.localization.report'].sudo()
                
                immediate_payment_term = self.env.ref('account.account_payment_term_immediate', raise_if_not_found=False)
                pricelist_cache = {}
                
                for (sale_type, warehouse, partner, partner_shipping, t_date, company, pay_journal, loc_anac_acc_id, sale_source, rs_order), grouped_sales in sales_grouped.items():
                    company_id = company.id
                    partner = partner.with_company(company)
                    
                    if company_id not in pricelist_cache:
                        pricelist_cache[company_id] = self._get_cash_pricelist(company_id)
                    
                    if company_id not in retail_sales_ac_cache:
                        ac = anal_acc_env.search([('name','=','Retail'),('company_id','=',company_id)], limit=1)
                        retail_sales_ac_cache[company_id] = ac.id
                    
                    retail_ac_id = retail_sales_ac_cache[company_id]
                    if retail_ac_id:
                        sales_analytic_distribution = {retail_ac_id: 100.0, loc_anac_acc_id: 100.0}
                    else:
                        sales_analytic_distribution = {loc_anac_acc_id: 100.0}
                    
                    t_datetime = datetime.datetime(t_date.year, t_date.month, t_date.day, 10)
                    retail_sale_ids = []
                    lines_grouped = {}
                    
                    if sale_type in ('CASH SALE', 'CARD SALE') and not (sale_type == 'CASH SALE' and sale_source == 'Fuelize'): # exception #26602
                        pricelist = warehouse.hos_pricelist_id or pricelist_cache[company_id]
                    else:
                        pricelist = partner.property_product_pricelist
                    
                    fiscal_position = partner.property_account_position_id
                    
                    for sale in grouped_sales:
                        retail_sale_ids.append(sale.id)
                        
                        unit_price = pricelist._get_product_price(sale.product_id, sale.qty, date=t_datetime)
                        
                        discount_amount = sale.discount
                        if discount_amount:
                            total = unit_price*sale.qty
                            discount_perc = total and discount_amount * 100 / total or 0.0
                        else:
                            discount_perc = 0.0
                        
                        group_key = (sale.product_id.id, unit_price, discount_perc)
                        if group_key not in lines_grouped:
                            arguments = frozendict({
                                "product_id": sale.product_id.id,
                                "product_categ_id": sale.product_id.categ_id.id,
                                "partner_id": partner.id,
                                "partner_category_id": partner.category_id.ids,
                                "company_id": company_id,
                            })
                            if arguments not in analytic_dest_cache:
                                analytic_dest_cache[arguments] = self.env['account.analytic.distribution.model']._get_distribution(arguments)
                            
                            indiv_analytic_distribution = analytic_dest_cache[arguments]
                            analytic_distribution = sales_analytic_distribution | indiv_analytic_distribution
                            
                            if sale.vat_code:
                                tax_ids = [get_company_tax(company, sale.vat_code)]
                                taxes = None
                            else:
                                taxes = sale.product_id.taxes_id.filtered(lambda tax: tax.company_id == company)
                                tax_ids = taxes.ids
                            
                            if fiscal_position:
                                if not taxes and tax_ids:
                                    taxes = self.env['account.tax'].browse(tax_ids)
                                if taxes:
                                    taxes = fiscal_position.map_tax(taxes)
                                    tax_ids = taxes.ids
                            
                            lines_grouped[group_key] = {
                                'product_id': sale.product_id.id,
                                'name': sale.product_id.display_name,
                                'product_uom_qty': sale.qty,
                                'price_unit': unit_price,
                                'discount': discount_perc,
                                'tax_id': [(6,0,tax_ids)],
                                'analytic_distribution': analytic_distribution,
                            }
                        else:
                            lines_grouped[group_key]['product_uom_qty'] += sale.qty
                    
                    if rs_order and rs_order.convenience_fee > 0.0:
                        if not convenience_fee_product:
                            convenience_fee_product = self.env.ref('ai_mtme_hos.convenience_fee_product')
                        
                        cf_taxes = convenience_fee_product.taxes_id.filtered(lambda tax: tax.company_id == company)
                        if fiscal_position and cf_taxes:
                            cf_taxes = fiscal_position.map_tax(cf_taxes)
                        
                        lines_grouped[(convenience_fee_product.id, rs_order.convenience_fee)] = {
                            'product_id': convenience_fee_product.id,
                            'name': _('Convenience fee'),
                            'product_uom_qty': 1.0,
                            'product_uom': self.env.ref('uom.product_uom_unit').id,
                            'price_unit': rs_order.convenience_fee,
                            'tax_id': [(6,0,cf_taxes.ids)],
                            'analytic_distribution': sales_analytic_distribution,
                            'is_delivery': True,
                            'is_service': True,
                        }
                    
                    error_tag_ids = []
                    
                    try:
                        sale_order_lines = [(0,0,sol_vals) for sol_vals in lines_grouped.values()]
                        
                        sale_order_data = {
                            'partner_id': partner.id,
                            'partner_shipping_id': partner_shipping.id,
                            'date_order': t_datetime,
                            'validity_date': t_date,
                            'warehouse_id': warehouse.id,
                            'payment_term_id': immediate_payment_term and immediate_payment_term.id,
                            'fiscal_position_id': fiscal_position.id,
                            'origin': 'Plant/Station Connector',
                            'require_signature': False,
                            'team_id': False,
                            'user_id': False,
                            'order_line': sale_order_lines,
                            'company_id': company_id,
                            'retail_sale_ids': [(6,0,retail_sale_ids)],
                            'pricelist_id': pricelist.id,
                            'block_sale_localization_report': block_sale_env.check_if_blocked(company, sale_source, sale_type),
                        }
                        
                        sale_order = so_env.create(sale_order_data)
                        sale_order.action_confirm()
                        sale_order.date_order = t_datetime
                        
                        for pick in sale_order.picking_ids:
                            for move in pick.move_ids_without_package:
                                move.quantity = move.product_uom_qty
                            
                            pick.scheduled_date = t_datetime
                            pick.actual_date = t_date
                            
                            try:
                                pick.with_context(avoid_pick_fuel_details_check=True).button_validate()
                            except UserError as exc:
                                if str(exc) == 'Lot/Serial number is mandatory for product valuated by lot':
                                    error_tag_ids.append(error_tags_cache.get('not_enough_stock'))
                                    raise UserError(_("Not enough stock available on warehouse '%s'") % warehouse.display_name)
                                else:
                                    raise
                            
                            #stock_effective_date = grouped_sales[-1].create_date
                            #pick.date_done = stock_effective_date
                            #pick.move_ids.write({'date': stock_effective_date})
                        
                        if sale_type not in ('CREDIT SALE', 'FLEET'):
                            if sale_order.amount_total > 0.0:
                                invoices = sale_order._create_invoices()
                                if invoices:
                                    invoices.write({'invoice_date': t_date})
                            
                            if sale_order.amount_total > 0.0:
                                if sale_type == 'CASH SALE':
                                    payment = payments_env.create({
                                        'payment_type': 'inbound',
                                        'partner_id': partner.id,
                                        'amount': sale_order.amount_total,
                                        'currency_id': company.currency_id.id,
                                        'journal_id': pay_journal.id,
                                        'partner_bank_id': pay_journal.bank_account_id.id,
                                        'date': t_date,
                                        'sale_order_id': sale_order.id,
                                    })
                                    payment.action_post()
                                    
                                    if not payment.move_id:
                                        error_tag_ids.append(error_tags_cache.get('no_pay_entry'))
                                        raise ValidationError(f"Payment entry not created. Make sure the outstanding receipts account is set on the journal '{grouped_sales[0].journal_id.display_name}'")
                                
                                elif sale_type == 'CARD SALE':
                                    for sale in grouped_sales:
                                        if sale.total_price:
                                            payment = payments_env.create({
                                                'payment_type': 'inbound',
                                                'partner_id': partner.id,
                                                'amount': sale.total_price,
                                                'currency_id': company.currency_id.id,
                                                'journal_id': sale.journal_id.id,
                                                'partner_bank_id': sale.journal_id.bank_account_id.id,
                                                'memo': sale.booklet_code or sale.transaction_ref or sale.card_number,
                                                'date': t_date,
                                                'sale_order_id': sale_order.id,
                                            })
                                            payment.action_post()
                                            
                                            if not payment.move_id:
                                                error_tag_ids.append(error_tags_cache.get('no_pay_entry'))
                                                raise ValidationError(f"Payment entry not created. Make sure the outstanding receipts account is set on the journal '{sale.journal_id.display_name}'")
                        
                    except Exception as exp:
                        cr.rollback()
                        
                        comp_error_message = _('Unexpected error caught: %s') % str(exp)
                        _logger.exception('Exception caught processing retail sales')
                        
                        if not error_tag_ids:
                            error_tag_ids.append(error_tags_cache.get('unexpected_error'))
                        
                        self.browse(retail_sale_ids).sudo().write({
                            'comp_error_message': comp_error_message,
                            'error_tag_ids': error_tag_ids,
                        })
                    
                    cr.commit()
        
        finally:
            self._cr.execute('SELECT pg_advisory_unlock(%s);', (_advisory_lock_number,))
    
    @api.model
    def _return_notification(self, title, message, ntype='success', sticky=False):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': message,
                'type': ntype,
                'sticky': sticky,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }
    
    @api.model
    def _get_cash_pricelist(self, company_id):
        return self.env['product.pricelist'].search([('company_id','=',company_id),('hos_cash_pricelist','=',True)], limit=1)
    