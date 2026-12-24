# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.exceptions import UserError, ValidationError

from datetime import datetime, date
from pytz import timezone


class StockPicking(models.Model):
    _inherit = "stock.picking"
    
    date_of_transfer = fields.Datetime("Effective Date", copy=False)
    
    def wiz_open(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'change.effective.wizard',
            'name': _('Change Effective Date'),
            'view_mode': 'form',
            'target': 'new',
        }
    
    def button_validate(self):
        res = super(StockPicking, self).button_validate()
        
        for picking in self:
            company = picking.company_id
            
            if picking.date_of_transfer:
                account_move = self.env['account.move'].search([('ref','=ilike',picking.name+'%'), ('company_id','=',company.id)])
                account_move_short_code = self.env['journal.setup.effective'].sudo().search([('company_id','=',company.id)]).account_stock_journal
                
                if not account_move_short_code:
                    raise ValidationError('Account Stock Journal (Inventory Valuation Journal) for ' + company.name + ' is not identified yet! Go to Invoicing (Accounting) > Configuration > Default Effective Date Journal')
                
                selected_date = picking.date_of_transfer.replace(tzinfo=None)
                picking.date_done = selected_date
                
                self.env.cr.execute("UPDATE stock_valuation_layer SET create_date = (%s) WHERE description LIKE (%s)", [selected_date, picking.name + "%"])
                
                for stock_move_line in self.env['stock.move.line'].search([('reference', 'ilike', picking.name + "%"), ('company_id', '=', company.id)]):
                    stock_move_line.date = selected_date
                    
                for stock_move in self.env['stock.move'].search([('reference', 'ilike', picking.name + "%"), ('company_id', '=', company.id)]):
                    stock_move.date = selected_date
                    
                self.env.cr.execute("UPDATE account_move_line SET date = (%s) WHERE ref SIMILAR TO %s", [selected_date, picking.name + "%"])
                
                self.env.cr.execute("UPDATE account_move set date = (%s) WHERE ref SIMILAR TO %s", [selected_date, picking.name + "%"])
                
                current_picking_type = picking.picking_type_id.code
                purchase_order = self.purchase_id
                
                if current_picking_type == 'incoming':
                    if purchase_order:
                        if purchase_order.currency_id != purchase_order.company_id.currency_id:
                            rate = float(self.env['res.currency.rate'].search([('currency_id','=',purchase_order.currency_id.id), ('name','=',selected_date.strftime('%Y-%m-%d')), ('company_id','=',purchase_order.company_id.id)]).company_rate)
                            
                            if rate == 0.0:
                                rate = float(self.env['res.currency.rate'].search([('currency_id','=',purchase_order.currency_id.id), ('company_id','=',purchase_order.company_id.id)], order='id asc', limit=1).company_rate)
                                
                                if rate == 0.0:
                                    raise UserError('The currency rate for ' + purchase_order.currency_id.name + ' of selected date ' + '(' + selected_date.strftime('%Y-%m-%d') + '). is not available. Please update it under Accounting > Settings > Currencies > '  + purchase_order.currency_id.name + '!')
                            
                            po_quantity = []
                            po_price_unit = []
                            po_tax_include = []
                            po_tax_amount = []
                            po_subtotal = []
                            
                            for product in purchase_order.order_line:
                                po_quantity.append(product.product_qty)
                                po_price_unit.append(product.price_unit)
                                po_tax_include.append(product.taxes_id.price_include)
                                po_tax_amount.append(product.price_tax)
                                po_subtotal.append(product.price_subtotal)
                                
                            price_unit = []
                            counter = 0
                            for id in po_quantity:
                                if po_tax_include[counter] == True:
                                    unit_value = (float(po_quantity[counter]) * float(po_price_unit[counter]) - float(po_tax_amount[counter])) * float(rate)
                                    price_unit.append(float(unit_value))
                                else:
                                    unit_value = float(rate) * float(po_price_unit[counter]) * po_quantity[counter]
                                    price_unit.append(float(unit_value))
                                    
                                counter += 1
                                
                            # Menghitung stock.valuation.layer
                            counter = 0
                            for product in self.env['stock.valuation.layer'].search([('description','ilike',picking.name + "%"), ('company_id','=',purchase_order.company_id.id)]):
                                product.unit_cost = price_unit[counter] / product.quantity
                                product.value = product.unit_cost * product.quantity
                                product.remaining_value = product.remaining_qty * (price_unit[counter] / product.quantity)
                                counter += 1
                                
                            # Menghitung account.move
                            account_move_ids = []
                            account_move_search = self.env['account.move'].search([('ref', 'like', picking.name + "%") , ('company_id','=',purchase_order.company_id.id)])
                            for item in account_move_search:
                                account_move_ids.append((int(item.id)))
                                
                            journal_entry = sorted(account_move_ids)
                            
                            account_move_line = []
                            debit = []
                            credit = []
                            
                            for journal_id in journal_entry:
                                for item in self.env['account.move.line'].search([('move_id','=',journal_id), ('company_id','=',purchase_order.company_id.id)]):
                                    account_move_line.append(item)
                                    debit.append(int(item.debit))
                                    credit.append(int(item.credit))
                            
                            account_move_lines = [account_move_line[i:i + 2] for i in range(0, len(account_move_line), 2)]
                            
                            counter = 0
                            for record in account_move_lines:
                                if counter >= len(price_unit):
                                    debit_credit = float(abs(price_unit[-1]))
                                else:
                                    debit_credit = float(abs(price_unit[counter]))
                                
                                record[0].move_id.with_context(skip_readonly_check=True).write({
                                    'line_ids': [
                                        (1, record[0].id, {'credit': debit_credit}),
                                        (1, record[1].id, {'debit': debit_credit}),
                                    ]
                                })
                                
                                counter += 1
                            
                            # Update Cost di master product, initially
                            for product in picking.move_ids_without_package:
                                if product.product_tmpl_id.categ_id.property_cost_method == 'average':
                                    try:
                                        valuations = self.env['stock.valuation.layer'].search([('product_id','=',product.product_id.id), ('company_id','=',purchase_order.company_id.id)])
                                        sum = 0
                                        qty = 0
                                        for valuation in valuations:
                                            sum += valuation.value
                                            qty += valuation.quantity
                                            
                                            standard_price = sum / qty
                                            res_id = 'product.product,' + str(product.product_id.id)
                                            
                                            # self.env.cr.execute("UPDATE ir_property SET value_float = (%s) WHERE res_id = (%s)", [standard_price, res_id])
                                            ir_property_standard = self.env['ir.property'].sudo().search([('res_id','=',res_id), ('name','=','standard_price'), ('company_id','=',purchase_order.company_id.id)])
                                            ir_property_standard.value_float = standard_price
                                    except:
                                        pass
                                    
                                elif product.product_tmpl_id.categ_id.property_cost_method == 'fifo':
                                    valuation = self.env['stock.valuation.layer'].search([('product_id','=',product.product_id.id), ('company_id','=',purchase_order.company_id.id)])
                                    if len(valuation) == 1:
                                        res_id = 'product.product,' + str(product.product_id.id)
                                        self.env.cr.execute("UPDATE ir_property SET value_float = (%s) WHERE res_id = (%s)", [valuation.unit_cost, res_id])
                
                def update_journal_name(selected_prefix, picking_name):
                    already_created_sequence_prefix = self.env['account.move'].search([('sequence_prefix', '=', str(selected_prefix))])
                    seq_numbers = [account_move.sequence_number for account_move in already_created_sequence_prefix]
                    max_sequence_number = max(seq_numbers, default=0) + 1
                    
                    for journal_entries in self.env['account.move'].search([('ref', 'like', picking_name)]):
                        new_name = selected_prefix + str(max_sequence_number).zfill(4)
                        self.env.cr.execute("UPDATE account_move SET name = (%s) WHERE id = %s", [new_name, int(journal_entries.id)])
                        journal_entries.sequence_number = max_sequence_number
                        journal_entries.sequence_prefix = selected_prefix
                        
                        for invoice_line_ids in journal_entries.invoice_line_ids:
                            invoice_line_ids.move_name = new_name
                            
                        max_sequence_number += 1
                
                selected_year = selected_date.strftime("%Y")
                selected_month = selected_date.strftime("%m")
                
                currentMonth = datetime.now().month
                currentYear = datetime.now().year
                
                selected_prefix = str(account_move_short_code.code + "/" + selected_year + "/" + selected_month + "/")
                collected_name = []
                for created_journals in self.env['account.move'].search([('name', 'like', str(selected_prefix)), ('company_id', '=', company.id)]):
                    collected_name.append(created_journals.name)
                sorted_collected_name = sorted(collected_name, reverse=True)
                
                picking_name = str(picking.name)
                
                if account_move_short_code:
                    if int(selected_month) != picking.date_done.strftime("%m") and int(selected_year) != picking.date_done.strftime("%Y"):
                        update_journal_name(selected_prefix, picking_name)
                    elif int(selected_month) == picking.date_done.strftime("%m") and int(selected_year) == picking.date_done.strftime("%Y"):
                        pass
                    else:
                        update_journal_name(selected_prefix, picking_name)
                
        return res
    