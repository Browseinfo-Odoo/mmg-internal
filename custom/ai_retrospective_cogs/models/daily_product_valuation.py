# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools import format_date

from datetime import timedelta


class DailyProductValuation(models.Model):
    _name = "daily.product.valuation"
    _inherit = ['mail.thread']
    _description = "Daily Product Valuation"
    _order = 'product_id, date DESC, company_id'
    
    date = fields.Date('Date', index=True, required=True, tracking=True)
    product_id = fields.Many2one('product.product', 'Product', index=True, required=True, domain=[('type','=','consu')], tracking=True)
    uom_id = fields.Many2one(related='product_id.uom_id', string='Product UoM')
    
    open_qty = fields.Float('Opening Stock Quantity', digits='Product Unit of Measure', tracking=True)
    open_avg_cost = fields.Monetary('Opening Average Cost', aggregator=None, tracking=True)
    open_valuation = fields.Monetary('Opening Valuation', tracking=True)
    
    in_qty = fields.Float('Received Quantity', digits='Product Unit of Measure', tracking=True)
    in_valuation = fields.Monetary('Received Valuation', tracking=True)
    in_landed_cost = fields.Monetary('Landed Costs', tracking=True)
    in_avg_cost = fields.Monetary('Average Cost IN', compute='_compute_in_avg_cost', store=True, aggregator=None)
    
    out_qty = fields.Float('Delivered Quantity', digits='Product Unit of Measure', tracking=True)
    out_valuation = fields.Monetary('Delivered Valuation', compute='_compute_out_valuation', store=True)
    out_avg_cost = fields.Monetary('Average Cost OUT', compute='_compute_out_avg_cost', store=True, aggregator=None)
    
    qty = fields.Float('Closing Stock Quantity', digits='Product Unit of Measure', compute='_compute_qty', store=True, readonly=True)
    valuation = fields.Monetary('Closing Valuation', compute='_compute_valuation', store=True)
    avg_cost = fields.Monetary('Closing Average Cost', compute='_compute_avg_cost', store=True, aggregator=None)
    
    company_id = fields.Many2one('res.company', 'Company', required=True, index=True, default=lambda self: self.env.company, tracking=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    
    stock_move_ids = fields.Many2many('stock.move', 'daily_product_valuation_stock_moves_rel', 'valuation_id', 'stock_move_id', 'Stock Moves')
    stock_move_count = fields.Integer('Number Of Stock Moves', compute='_compute_stock_move_count')
    
    landaded_cost_line_ids = fields.Many2many('stock.valuation.adjustment.lines', 'daily_product_valuation_landaded_cost_lines_rel', 'valuation_id', 'landaded_cost_line_id', 'Landed Costs')
    landaded_cost_line_count = fields.Integer('Number Of Landed Costs', compute='_compute_landaded_cost_line_count')
    
    _sql_constraints = [
        ('unique_date_product_company', 'UNIQUE(date, product_id, company_id)', 'Only one daily product valuation can be created for product/date/company')
    ]
    
    @api.depends('out_qty', 'out_avg_cost')
    def _compute_out_valuation(self):
        for dpv in self:
            dpv.out_valuation = dpv.currency_id.round(dpv.out_avg_cost * dpv.out_qty)
    
    @api.depends('open_qty', 'in_qty', 'open_valuation', 'in_valuation', 'in_landed_cost')
    def _compute_out_avg_cost(self):
        for dpv in self:
            total_qty = dpv.open_qty + dpv.in_qty
            if total_qty:
                dpv.out_avg_cost = dpv.currency_id.round((dpv.open_valuation + dpv.in_valuation + dpv.in_landed_cost) / total_qty)
            else:
                dpv.out_avg_cost = 0.0
    
    @api.depends('in_qty', 'in_valuation', 'in_landed_cost')
    def _compute_in_avg_cost(self):
        for dpv in self:
            dpv.in_avg_cost = dpv.currency_id.round(dpv.in_qty and ((dpv.in_valuation + dpv.in_landed_cost) / dpv.in_qty) or 0.0)
    
    @api.depends('product_id', 'date')
    def _compute_display_name(self):
        for dpv in self:
            dpv.display_name = _('%s - %s Valuation') % (dpv.product_id.display_name, format_date(self.env, dpv.date))
    
    @api.depends('landaded_cost_line_ids')
    def _compute_landaded_cost_line_count(self):
        for dpv in self:
            dpv.landaded_cost_line_count = len(dpv.landaded_cost_line_ids)
    
    @api.depends('stock_move_ids')
    def _compute_stock_move_count(self):
        for dpv in self:
            dpv.stock_move_count = len(dpv.stock_move_ids)
    
    @api.depends('open_qty', 'in_qty', 'out_qty')
    def _compute_qty(self):
        for dpv in self:
            dpv.qty = dpv.open_qty + dpv.in_qty - dpv.out_qty
    
    @api.depends('open_valuation', 'in_valuation', 'out_valuation', 'in_landed_cost')
    def _compute_valuation(self):
        for dpv in self:
            dpv.valuation = dpv.currency_id.round(dpv.open_valuation + dpv.in_valuation + dpv.in_landed_cost - dpv.out_valuation)
    
    @api.depends('qty', 'valuation')
    def _compute_avg_cost(self):
        for dpv in self:
            dpv.avg_cost = dpv.currency_id.round(dpv.qty and (dpv.valuation / dpv.qty) or 0.0)
    
    def write(self, vals):
        dpvs_pre_closing_values = {dpv.id: {'qty': dpv.qty, 'valuation': dpv.valuation} for dpv in self}
        
        ret = super().write(vals)
        
        dpvs_to_escalate = self.env['daily.product.valuation']
        for dpv in self:
            dpv_pre_closing_values = dpvs_pre_closing_values[dpv.id]
            if dpv.qty != dpv_pre_closing_values['qty'] or dpv.valuation != dpv_pre_closing_values['valuation']:
                dpvs_to_escalate += dpv
        
        if dpvs_to_escalate:
            dpvs_to_escalate = dpvs_to_escalate.sorted('date')
            for dpv_to_escalate in dpvs_to_escalate:
                dpv_to_escalate._escalate_closing_values()
        
        return ret
    
    @api.model
    @api.readonly
    def web_read_group(self, domain, fields, groupby, limit=None, offset=0, orderby=False, lazy=True):
        if not orderby and any(g for g in groupby if 'date' in g): orderby = 'date DESC'
        return super().web_read_group(domain, fields, groupby, limit=limit, offset=offset, orderby=orderby, lazy=lazy)
    
    def action_view_moves(self):
        action = self.env["ir.actions.act_window"]._for_xml_id('stock.stock_move_action')
        action['domain'] = [('id','in',self.stock_move_ids.ids)]
        
        action_views = action.get('views', [])
        if action_views and len(action_views) > 1:
            action['views'] = sorted(action_views, key=lambda vd: (0 if vd[1] == 'list' else 1))
        
        return action
    
    def action_view_landed_costs(self):
        action = self.env["ir.actions.act_window"]._for_xml_id('ai_retrospective_cogs.stock_valuation_adjustment_lines_action')
        action['domain'] = [('id','in',self.landaded_cost_line_ids.ids)]
        return action
    
    @api.model
    def compute_valuations(self, company, valuation_date):
        if company.last_prd_val_date and valuation_date <= company.last_prd_val_date:
            raise UserError(_("The next valuation date needs to be after the previous valuation date (%s)!") % format_date(self.env, company.last_prd_val_date))    
        
        if valuation_date >= fields.Date.today():
            raise UserError(_("The inventory valuation date can't be set as 'today' or any future days, can only be set as past days!"))
        
        company.ensure_one()
        self = self.with_company(company)
        prd_uom_round = self.env['decimal.precision'].precision_get('Product Unit of Measure')
        
        currencies_cache = {}
        def get_currency_obj(currency_id):
            if currency_id not in currencies_cache:
                currencies_cache[currency_id] = self.env['res.currency'].browse(currency_id)
            return currencies_cache[currency_id]
        
        valuation_products = self._get_products(company)
        valuations_data = []
        
        def compute_data_in_valuation(val_data, product):
            qty = valuation = mvs_qty_without_cost = 0.0
            stk_mv_ids = []
            
            for stk_mv_id, quantity, unit_cost, unit_cost_curr, move_date in val_data:
                if quantity > 0.0:
                    stk_mv_ids.append(stk_mv_id)
                    
                    if unit_cost:
                        qty += quantity
                        
                        move_valuation = unit_cost * quantity
                        
                        if unit_cost_curr != company.currency_id.id and move_valuation:
                            move_valuation = get_currency_obj(unit_cost_curr)._convert(move_valuation, company.currency_id, company=company, date=move_date, round=False)
                        
                        valuation += company.currency_id.round(move_valuation)
                    
                    else:
                        mvs_qty_without_cost += quantity
            
            if qty: qty = round(qty, prd_uom_round)
            
            if mvs_qty_without_cost:
                mvs_qty_without_cost = round(mvs_qty_without_cost, prd_uom_round)
                if qty:
                    unit_cost = valuation / qty
                else:
                    unit_cost = product.with_company(company).standard_price
                
                unit_cost = company.currency_id.round(unit_cost)
                qty += mvs_qty_without_cost
                valuation += company.currency_id.round(mvs_qty_without_cost * unit_cost)
            
            valuation = company.currency_id.round(valuation)
            
            return qty, valuation, stk_mv_ids
        
        def compute_data_out_valuation(val_data):
            qty = 0.0
            stk_mv_ids = []
            
            for stk_mv_id, quantity, move_date in val_data:
                if quantity > 0.0:
                    stk_mv_ids.append(stk_mv_id)
                    qty += quantity
            
            if qty: qty = round(qty, prd_uom_round)
            
            return qty, stk_mv_ids
        
        def compute_landed_costs_data(lc_data):
            landed_costs_total = 0.0
            landaded_cost_line_ids = []
            
            for lcl_id, landed_cost in lc_data:
                landaded_cost_line_ids.append(lcl_id)
                landed_costs_total += company.currency_id.round(landed_cost)
            
            landed_costs_total = company.currency_id.round(landed_costs_total)
            
            return landed_costs_total, landaded_cost_line_ids
        
        for product in valuation_products:
            last_prd_valuation = self.search([('company_id','=',company.id),('product_id','=',product.id)], order='date DESC, id DESC', limit=1)
            
            if last_prd_valuation:
                valuation_day = last_prd_valuation.date + timedelta(days=1)
                
                while valuation_day <= valuation_date:
                    stock_in_data, stock_out_data = self._get_product_moves_data(product, company, valuation_day, valuation_day)
                    in_qty, in_valuation, in_stk_mv_ids = compute_data_in_valuation(stock_in_data, product)
                    out_qty, out_stk_mv_ids = compute_data_out_valuation(stock_out_data)
                    
                    landed_costs_data = self._get_landed_costs_data(product, company, valuation_day, valuation_day)
                    landed_costs_total, landaded_cost_line_ids = compute_landed_costs_data(landed_costs_data)
                    
                    last_prd_valuation = self.sudo().create({
                        'product_id': product.id,
                        'date': valuation_day,
                        'company_id': company.id,
                        
                        'open_qty': last_prd_valuation.qty,
                        'open_valuation': last_prd_valuation.valuation,
                        'open_avg_cost': last_prd_valuation.avg_cost,
                        
                        'in_qty': in_qty,
                        'in_valuation': in_valuation,
                        'in_landed_cost': landed_costs_total,
                        
                        'out_qty': out_qty,
                        
                        'stock_move_ids': [(6,0, in_stk_mv_ids+out_stk_mv_ids)],
                        'landaded_cost_line_ids': [(6,0, landaded_cost_line_ids)],
                    })
                    
                    valuation_day += timedelta(days=1)
            
            else:
                stock_in_data, stock_out_data = self._get_product_moves_data(product, company, valuation_date)
                in_qty, in_valuation, in_stk_mv_ids = compute_data_in_valuation(stock_in_data, product)
                out_qty, out_stk_mv_ids = compute_data_out_valuation(stock_out_data)
                
                landed_costs_data = self._get_landed_costs_data(product, company, valuation_date)
                landed_costs_total, landaded_cost_line_ids = compute_landed_costs_data(landed_costs_data)
                
                self.sudo().create({
                    'product_id': product.id,
                    'date': valuation_date,
                    'company_id': company.id,
                    
                    'open_qty': 0.0,
                    'open_valuation': 0.0,
                    'open_avg_cost': 0.0,
                    
                    'in_qty': in_qty,
                    'in_valuation': in_valuation,
                    'in_landed_cost': landed_costs_total,
                    
                    'out_qty': out_qty,
                    
                    'stock_move_ids': [(6,0, in_stk_mv_ids+out_stk_mv_ids)],
                    'landaded_cost_line_ids': [(6,0, landaded_cost_line_ids)],
                })
               
        company.sudo().last_prd_val_date = valuation_date
        
    @api.model
    def _get_products(self, company):
        company.ensure_one()
        
        if company.day_val_product_ids:
            return company.day_val_product_ids
        else:
            return self.env['product.product'].with_company(company).search([('type','=','consu'), ('company_id','in',[company.id, False])])
    
    def _get_product_moves_data(self, product, company, date_to, date_from=None):
        stock_in_query = """
            SELECT
                sm.id AS move_id,
                sm.quantity AS quantity,
                COALESCE(pol.price_unit, 0.0) AS unit_cost,
                COALESCE(pol.currency_id, %s) AS unit_cost_curr,
                sm.effective_date_done AS move_date
            FROM stock_move sm
            LEFT JOIN stock_location oloc ON sm.location_id = oloc.id
            LEFT JOIN stock_location dloc ON sm.location_dest_id = dloc.id
            LEFT JOIN purchase_order_line pol ON sm.purchase_line_id = pol.id
            WHERE sm.product_id = %s
              AND sm.state = 'done'
              AND sm.company_id = %s
              AND oloc.usage NOT IN ('internal', 'transit') AND dloc.usage IN ('internal', 'transit')
              AND sm.effective_date_done <= %s"""
        stock_in_params = (company.currency_id.id, product.id, company.id, date_to)
        
        if date_from:
            stock_in_query += """
              AND sm.effective_date_done >= %s"""
            stock_in_params += (date_from,)
        
        self._cr.execute(stock_in_query, stock_in_params)
        stock_in_data = self._cr.fetchall()
        
        stock_out_query = """
            SELECT
                sm.id AS move_id,
                sm.quantity AS quantity,
                sm.effective_date_done AS move_date
            FROM stock_move sm
            INNER JOIN product_product prd ON sm.product_id = prd.id
            LEFT JOIN stock_location oloc ON sm.location_id = oloc.id
            LEFT JOIN stock_location dloc ON sm.location_dest_id = dloc.id
            WHERE sm.product_id = %s
              AND sm.state = 'done'
              AND sm.company_id = %s
              AND oloc.usage IN ('internal', 'transit') AND dloc.usage NOT IN ('internal', 'transit')
              AND sm.effective_date_done <= %s"""
        stock_out_params = (product.id, company.id, date_to)
        
        if date_from:
            stock_out_query += """
              AND sm.effective_date_done >= %s"""
            stock_out_params += (date_from,)
        
        self._cr.execute(stock_out_query, stock_out_params)
        stock_out_data = self._cr.fetchall()
        
        return stock_in_data, stock_out_data
    
    def _get_landed_costs_data(self, product, company, date_to, date_from=None):
        landed_costs_query = """
            SELECT lcl.id, additional_landed_cost
            FROM stock_valuation_adjustment_lines lcl
            INNER JOIN stock_landed_cost lc ON lcl.cost_id = lc.id AND lc.state = 'done' AND lc.company_id = %s
            WHERE lcl.product_id = %s
              AND lc.date <= %s"""
        landed_costs_params = (company.id, product.id, date_to)
        
        if date_from:
            landed_costs_query += """
              AND lc.date >= %s"""
            landed_costs_params += (date_from,)
        
        self._cr.execute(landed_costs_query, landed_costs_params)
        return self._cr.fetchall()
    
    def _escalate_closing_values(self):
        self.ensure_one()
        next_prd_valuation = self.search([
            ('company_id','=',self.company_id.id),
            ('product_id','=',self.product_id.id),
            ('date','>',self.date),
            ], order='date ASC, id ASC', limit=1)
        if next_prd_valuation:
            next_prd_valuation.write({
                'open_qty': self.qty,
                'open_valuation': self.valuation,
            })
    