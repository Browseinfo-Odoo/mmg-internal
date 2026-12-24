# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools import float_compare

from markupsafe import Markup
from datetime import timedelta
import base64

LOADING_TRUCK_FIELDS_REQUIRED = ['vehicle_id', 'trailer_no', 'product_id', 'loading_date', 'transport_partner_id', 'expected_arrival_date']
TRUCK_LOADED_FIELDS_REQUIRED = LOADING_TRUCK_FIELDS_REQUIRED + ['quantity', 'tracking_ref', 'vessel', 'driver_name', 'driver_license']
EN_ROUTE_FIELDS_REQUIRED = TRUCK_LOADED_FIELDS_REQUIRED


class TruckShipment(models.Model):
    _name = "truck.shipment"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Truck Shipment"
    _order = 'loading_date DESC NULLS LAST, id DESC'
    
    name = fields.Char('Reference', copy=False, readonly=True)
    sale_order_id = fields.Many2one('sale.order', 'Sale Order', required=True, ondelete='restrict', tracking=True, domain=[('state','=','sale')], context={'search_intercompany_so': True})
    sale_order_line_id = fields.Many2one('sale.order.line', 'Product Line', required=True, tracking=True, ondelete='restrict', domain="[('order_id','=',sale_order_id),('product_id.type','=','consu'),('invoice_status','!=','invoiced')]")
    purchase_order_id = fields.Many2one('purchase.order', 'Dest. Purchase Order', compute='_compute_purchase_order_id', store=True)
    origin_warehouse_id = fields.Many2one(related='sale_order_id.warehouse_id', string='Origin', store=True, readonly=True)
    dest_warehouse_id = fields.Many2one(related='purchase_order_id.picking_type_id.warehouse_id', string='Destination', store=True, readonly=True)
    quantity = fields.Float('Quantity', digits='Product Unit of Measure', tracking=True)
    remain_qty = fields.Float('Remaining Quantity', digits='Product Unit of Measure', compute='_compute_remain_qty', help='Remaining quantity to be delivered to date')
    
    sale_partner_id = fields.Many2one(related='sale_order_id.partner_id', string='Customer')
    sale_partner_shipping_id = fields.Many2one(related='sale_order_id.partner_shipping_id', string='Customer Address')
    
    vehicle_id = fields.Many2one('fleet.vehicle', 'Truck', tracking=True)
    transport_partner_id = fields.Many2one('res.partner', 'Transporter', help='The transport company that manages this vehicle', tracking=True)
    trailer_no = fields.Char('Trailer No.', tracking=True)
    driver_name = fields.Char('Driver Name', tracking=True)
    driver_license = fields.Char('Driver License Number', tracking=True)
    
    loading_date = fields.Date('Loading Date', tracking=True, copy=False)
    expected_arrival_date = fields.Date('Expected Delivery Date', tracking=True, copy=False)
    grn_actual_date = fields.Date('GRN Actual Date', tracking=True, copy=False, inverse='_inverse_grn_actual_date')
    
    tracking_ref = fields.Char('Tracking Reference No.', tracking=True)
    bl_number = fields.Char('BL Number', help="Bill of lading number", tracking=True)
    vessel = fields.Char('Vessel Name', related='sale_order_id.client_order_ref', readonly=True)
    note = fields.Html('Shipment Notes', change_default=True)
    
    state = fields.Selection([('draft','Draft'), ('loading','Loading Truck'), ('loaded','Truck Loaded'), ('in_transit','En Route'), ('cancel','Cancelled'), ('done','Delivered')], 'State', required=True, copy=False, default='draft', tracking=True)
    
    origin_pick_id = fields.Many2one('stock.picking', 'Delivery Note', compute='_compute_origin_pick_id')
    dest_pick_id = fields.Many2one('stock.picking', 'GRN', compute='_compute_dest_pick_id')
    frz_origin_pick_id = fields.Many2one('stock.picking', 'Delivery Note (Frozen)', copy=False)
    frz_dest_pick_id = fields.Many2one('stock.picking', 'GRN (Frozen)', copy=False)
    
    sale_company_id = fields.Many2one(related='sale_order_id.company_id', store=True)
    purc_company_id = fields.Many2one(related='purchase_order_id.company_id', store=True)
    product_id = fields.Many2one(related='sale_order_line_id.product_id', string='Product', store=True)
    product_tracking = fields.Selection(related='product_id.tracking')
    
    has_sale_company_access = fields.Boolean(compute='_has_company_access')
    has_purc_company_access = fields.Boolean(compute='_has_company_access')
    
    is_fuel_product = fields.Boolean(compute='_compute_is_fuel_product')
    fuel_delivery_ids = fields.One2many('fuel.delivery', 'truck_shipment_id', 'Fuel Parameters', copy=False)
    
    def _inverse_grn_actual_date(self):
        for ts in self:
            if ts.grn_actual_date and ts.frz_dest_pick_id:
                ts.frz_dest_pick_id.actual_date = ts.grn_actual_date
    
    @api.depends('product_id')
    def _compute_remain_qty(self):
        for ts in self.sudo():
            if ts.product_id:
                ts.remain_qty = sum(ts.sale_order_id.order_line.filtered(lambda sol: sol.product_id == ts.product_id).mapped('product_uom_qty'))
                for stk_mv in ts.sale_order_id.picking_ids.move_ids.filtered(lambda sm: sm.product_id == ts.product_id and sm.state == 'done'):
                    ts.remain_qty -= stk_mv.quantity
            else:
                ts.remain_qty = 0.0
    
    @api.depends('sale_order_id')
    def _compute_purchase_order_id(self):
        for ts in self:
            if not ts.sale_order_id:
                ts.purchase_order_id = False
            elif ts.sale_order_id.auto_purchase_order_id:
                ts.purchase_order_id = ts.sale_order_id.auto_purchase_order_id
            else:
                ts.purchase_order_id = self.env['purchase.order'].sudo().search([('auto_sale_order_id','=',ts.sale_order_id.id)], order='id DESC', limit=1)
    
    @api.depends('name')
    def _compute_display_name(self):
        for ts in self:
            if ts.name:
                ts.display_name = ts.name
            elif isinstance(ts.id, int):
                ts.display_name = _('Draft Truck Shipment %d') % ts.id
            else:
                ts.display_name = _('Draft Truck Shipment')
    
    @api.depends('product_id')
    def _compute_is_fuel_product(self):
        for ts in self.sudo():
            if ts.product_id.product_type == 'Fuel':
                ts.is_fuel_product = True
            else:
                ts.is_fuel_product = False
    
    @api.depends('sale_company_id', 'purc_company_id')
    def _has_company_access(self):
        user_companies = self.env.user.company_ids
        for ts in self.sudo():
            ts.has_sale_company_access = ts.sale_company_id in user_companies
            ts.has_purc_company_access = ts.purc_company_id in user_companies
    
    @api.depends('sale_order_id', 'sale_order_line_id', 'frz_origin_pick_id', 'quantity')
    def _compute_origin_pick_id(self):
        for ts in self.sudo():
            if ts.frz_origin_pick_id:
                ts.origin_pick_id = ts.frz_origin_pick_id
            else:
                if ts.sale_order_id:
                    so_valid_picks = ts.sale_order_id.picking_ids.filtered(lambda pick: pick.state not in ('draft','cancel','done') and pick.picking_type_code == 'outgoing' and not pick.avoid_ts_validation).sorted('id')
                    so_valid_picks -= ts.sale_order_id.truck_shipment_ids.frz_origin_pick_id
                    if so_valid_picks:
                        if ts.quantity and ts.sale_order_line_id:
                            sol_uom = ts.sale_order_line_id.product_uom
                            exact_qty_picks = so_valid_picks.filtered(lambda pick: any(
                                float_compare(stk_mv.product_uom._compute_quantity(stk_mv.product_uom_qty, sol_uom), ts.quantity, precision_rounding=sol_uom.rounding) == 0
                                for stk_mv in pick.move_ids if stk_mv.sale_line_id == ts.sale_order_line_id and stk_mv.state != 'cancel'
                            ))
                            ts.origin_pick_id = (exact_qty_picks or so_valid_picks)[0]
                        
                        else:
                            ts.origin_pick_id = so_valid_picks[0]
                    else:
                        ts.origin_pick_id = False
                else:
                    ts.origin_pick_id = False
    
    @api.depends('purchase_order_id', 'frz_dest_pick_id')
    def _compute_dest_pick_id(self):
        for ts in self.sudo():
            if ts.frz_dest_pick_id:
                ts.dest_pick_id = ts.frz_dest_pick_id
            else:
                if ts.purchase_order_id:
                    po_valid_picks = ts.purchase_order_id.picking_ids.filtered(lambda pick: pick.state not in ('draft','cancel','done') and pick.picking_type_code == 'incoming' and not pick.avoid_ts_validation).sorted('id')
                    po_valid_picks -= ts.purchase_order_id.truck_shipment_ids.frz_dest_pick_id
                    if po_valid_picks:
                        ts.dest_pick_id = po_valid_picks[-1]
                    else:
                        ts.dest_pick_id = False
                else:
                    ts.dest_pick_id = False
    
    @api.onchange('sale_order_id')
    def _onchange_sale_order_id(self):
        self = self.sudo()
        
        if self.sale_order_id:
            so_consu_product_line = self.sale_order_id.order_line.filtered(lambda sol: sol.product_id.type == 'consu' and sol.invoice_status != 'invoiced')
            if len(so_consu_product_line) == 1:
                self.sale_order_line_id = so_consu_product_line
                self.quantity = 0.0 # min(so_consu_product_line.product_uom_qty - so_consu_product_line.qty_delivered, 50000)
            else:
                self.sale_order_line_id = False
            
            if self.origin_pick_id:
                if self.origin_pick_id.scheduled_date:
                    self.expected_arrival_date = self.origin_pick_id.scheduled_date.date()
                if self.origin_pick_id.note:
                    self.note = self.origin_pick_id.note
            
        else:
            self.sale_order_line_id = False
    
    @api.onchange('vehicle_id')
    def _onchange_vehicle_id(self):
        self = self.sudo()
        
        if self.vehicle_id:
            if self.vehicle_id.trailer_no:
                self.trailer_no = self.vehicle_id.trailer_no
            if self.vehicle_id.driver_id:
                self.driver_name = self.vehicle_id.driver_id.name
            if self.vehicle_id.driver_license:
                self.driver_license = self.vehicle_id.driver_license
            if self.vehicle_id.transport_partner_id:
                self.transport_partner_id = self.vehicle_id.transport_partner_id
    
    def unlink(self):
        for ts in self:
            if ts.state == 'done':
                raise UserError(_("Completed/delivered truck shipments can't be deleted!"))
            if ts.state == 'cancel' and ts.name:
                raise UserError(_("Truck shipments with a reference can't be deleted!"))
            if ts.name:
                raise UserError(_("Truck shipments with a reference can't be deleted! Cancel it instead!"))
        
        return super().unlink()
    
    def action_draft(self):
        self.ensure_one()
        
        if self.state == 'done':
            raise UserError(_("Completed truck shipments can't be set back to draft!"))
        
        self.state = 'draft'
    
    def action_cancel(self):
        self.ensure_one()
        self = self.sudo()
        
        if self.state == 'done':
            raise UserError(_("Delivered truck shipments can't be cancelled!"))
        
        self.write({
            'state': 'cancel',
            'frz_origin_pick_id': False
        })
    
    def action_loading_truck(self):
        self.ensure_one()
        self = self.sudo()
        
        if self.state != 'draft':
            raise UserError(_("Expected draft status to set as loading truck!"))
        
        missing_fields = self.__check_required_fields(LOADING_TRUCK_FIELDS_REQUIRED)
        if missing_fields:
            raise UserError(_("The following fields are required to be set before moving the truck shipment status to being loaded:\n%s") % missing_fields)
        
        if self.loading_date and self.loading_date > fields.Date.today():
            raise UserError(_("Loading date can't be set on the future!"))
        
        if self.product_tracking == 'serial':
            raise UserError(_("Products tracked by unique serial numbers are not accepted on truck shipments, only products tracked by quantity or lot!"))
        
        if self.purchase_order_id.state not in ('purchase', 'done'):
            if not self.purchase_order_id or self.purchase_order_id.state == 'cancel':
                raise UserError(_("The client purchase was cancelled/removed! It is not possible to proceed with this shipment anymore. Please cancel it and create a new one."))
            else:
                raise UserError(_("The client purchase wasn't yet approved! The client needs to first approve the purchase order to be able to continue with the shipment workflow."))
        
        #self._check_origin_pick_quantity()
        
        if not self.name:
            self.name = self.env['ir.sequence'].next_by_code('truck.shipment')
        
        self._update_picking_values()
        
        self.write({
            'state': 'loading',
        })        
    
    def action_truck_loaded(self):
        self.ensure_one()
        self = self.sudo()
        
        if self.state != 'loading':
            raise UserError(_("Expected loading status to set as truck loaded!"))
        
        self._check_origin_pick_quantity()
        
        missing_fields = self.__check_required_fields(TRUCK_LOADED_FIELDS_REQUIRED)
        if missing_fields:
            raise UserError(_("The following fields are required to be set before moving the truck shipment status to truck loaded:\n%s") % missing_fields)
        
        if self.quantity <= 0.0:
            raise UserError(_("Quantity needs to be bigger than 0!"))
        
        if self.is_fuel_product:
            if not self.fuel_delivery_ids:
                raise UserError(_("Fuel parameters required to be set before proceeding!"))
            
            if self.quantity > 50000.0:
                raise UserError(_("Quantity for fuel type products can't be bigger than 50000!"))
            
            for fuel_delivery in self.fuel_delivery_ids:
                if not fuel_delivery.bl_number and fuel_delivery.product_id.is_storable and fuel_delivery.product_id.tracking != 'none':
                    raise UserError(_("At least 1 fuel parameter doesn't have the BL Number set!"))
            
            #if sum(self.fuel_delivery_ids.mapped('volume_in')) != self.quantity:
            #    raise UserError(_("The sum of the fuel volume in (%s) needs to be the same as the quantity being transported (%s)!") % (sum(self.fuel_delivery_ids.mapped('volume_in')), self.quantity))
        
        elif not self.bl_number and self.product_id.is_storable and self.product_id.tracking != 'none':
            raise UserError(_("BL Number required to be set!"))
        
        if self.sale_order_id.incoterm.add_transport_cost:
            self._add_transport_costs()
        
        self._assign_grn()
        self._set_origin_picking_done()
        self._update_picking_values()
        invoice = self._create_sale_invoice()
        bill = self._create_purchase_bill(invoice)
        self._post_bill_with_invoice_attached(invoice, bill)
        self._set_dest_fuel_parameters()
        
        self.write({
            'state': 'loaded',
        })
    
    def action_in_transit(self):
        self.ensure_one()
        self = self.sudo()
        
        if self.state != 'loaded':
            raise UserError(_("Expected loaded status to set as en-route!"))
        
        missing_fields = self.__check_required_fields(EN_ROUTE_FIELDS_REQUIRED)
        if missing_fields:
            raise UserError(_("The following fields are required to be set before moving the truck shipment status to en route:\n%s") % missing_fields)
        
        self._send_delivery_invoice_email()
        
        self.state = 'in_transit'
    
    def action_done(self):
        self.ensure_one()
        self = self.sudo()
        
        if self.state != 'in_transit':
            raise UserError(_("Expected en-route status to set as delivered!"))
        
        if not self.grn_actual_date:
            raise UserError(_("GRN actual date missing!"))
        
        if self.is_fuel_product:
            for fuel_delivery in self.fuel_delivery_ids:
                if not fuel_delivery.volume_out or not fuel_delivery.density_out:
                    raise UserError(_("Off loading fuel parameters missing but required!"))
        
        self._set_dest_picking_done()
        
        self.state = 'done'
    
    def _check_origin_pick_quantity(self):
        self.ensure_one()
        
        if not self.origin_pick_id:
            raise UserError(_("The sale '%s' doesn't have an incoming shipment on a waiting or ready status that is not being used by another truck shipment!") % self.sale_order_id.display_name)
        
        prd_stk_mvs = self.origin_pick_id.move_ids_without_package.filtered(lambda stk_mv: stk_mv.product_id == self.product_id and stk_mv.state not in ('done','cancel'))
        
        if not prd_stk_mvs:
            raise UserError(_("The incoming shipment '%s' doesn't have an stock move, on a waiting or ready status, with the product '%s'!") % (self.origin_pick_id.display_name, self.product_id.display_name))
        
        demand_quantity = sum(prd_stk_mvs.mapped('product_uom_qty'))
        
        if self.quantity > demand_quantity:
            raise UserError(_("The quantity set on the truck shipment (%s) is bigger than the quantity expected (%s) for the product '%s' on the incoming shipment '%s'!") % (f'{self.quantity:g}', f'{demand_quantity:g}', self.product_id.display_name, self.origin_pick_id.display_name))
    
    def _assign_grn(self):
        self.ensure_one()
        
        po_valid_picks = self.purchase_order_id.picking_ids.filtered(lambda pick: pick.state not in ('draft','cancel','done') and pick.picking_type_code == 'incoming' and not pick.avoid_ts_validation).sorted('id', reverse=True)
        po_valid_picks -= self.purchase_order_id.truck_shipment_ids.frz_dest_pick_id
        
        if not po_valid_picks:
            raise UserError(_("The purchase '%s' doesn't have any GRN available!") % self.purchase_order_id.display_name)
        
        grn_pick = None
        
        for po_valid_pick in po_valid_picks:
            pick_mv = po_valid_pick.move_ids_without_package.filtered(lambda stk_mv: stk_mv.product_id == self.product_id)
            if len(pick_mv) == 1 and pick_mv.product_uom_qty == self.quantity:
                grn_pick = po_valid_pick
                break
        
        if not grn_pick:
            for po_valid_pick in po_valid_picks:
                pick_mv = po_valid_pick.move_ids_without_package.filtered(lambda stk_mv: stk_mv.product_id == self.product_id)
                if len(pick_mv) == 1 and pick_mv.product_uom_qty > self.quantity:
                    backorder_move = pick_mv.copy({
                        'product_uom_qty': pick_mv.product_uom_qty - self.quantity,
                        'quantity': 0.0,
                    })
                    pick_mv.quantity = self.quantity
                    pick_mv.product_uom_qty = self.quantity
                    
                    backorders = po_valid_pick._create_backorder(backorder_moves=backorder_move)
                    grn_pick = po_valid_pick
                    break
        
        if not grn_pick:
            raise UserError(_("The purchase '%s' doesn't have any GRN available with a demand bigger or equal than %s!") % (self.purchase_order_id.display_name, self.quantity))
        
        self.frz_dest_pick_id = grn_pick
    
    def _set_origin_picking_done(self):
        self.ensure_one()
        
        origin_pick = self.origin_pick_id
        
        origin_pick.fuel_delivery_ids.unlink()
        self.fuel_delivery_ids.write({'picking_id': origin_pick.id})
        
        quantity = self.quantity
        prd_stk_mvs = origin_pick.move_ids_without_package.filtered(lambda stk_mv: stk_mv.product_id == self.product_id and stk_mv.state not in ('done','cancel'))
        
        for prd_stk_mv in prd_stk_mvs:
            if self.is_fuel_product:
                if prd_stk_mv.move_line_ids:
                    prd_stk_mv.move_line_ids.unlink()
                
                for fuel_delivery in self.fuel_delivery_ids:
                    move_qty = min(quantity, fuel_delivery.volume_in)
                    sml = self.env['stock.move.line'].create({
                        'move_id': prd_stk_mv.id,
                        'picking_id': prd_stk_mv.picking_id.id,
                        'product_id': prd_stk_mv.product_id.id,
                        'quantity': move_qty,
                        'lot_name': fuel_delivery.bl_number,
                        'lot_id': fuel_delivery.lot_id.id,
                        'picked': True,
                    })
                    
                    if sml.product_id.tracking == 'lot' and not fuel_delivery.lot_id:
                        sml._create_and_assign_production_lot()
                        fuel_delivery.lot_id = sml.lot_id
                    
                    quantity -= move_qty
                
            else:
                move_qty = min(quantity, prd_stk_mv.product_uom_qty)
                prd_stk_mv.write({'quantity': move_qty})
                prd_stk_mv.move_line_ids.write({'picked': True})
                quantity -= move_qty
            
            so_line = self.sale_order_id.order_line.filtered(lambda sol: sol.product_id == self.product_id and sol.product_uom_qty == self.quantity and sol.qty_delivered == 0.0 and sol != self.sale_order_line_id)
            if so_line:
                prd_stk_mv.sale_line_id = so_line[0]
            
            if not quantity:
                break
        
        origin_pick.with_context(cancel_backorder=False, avoid_offload_pick_fuel_details_check=True, avoid_pick_truck_shipment_check=True)._action_done()
        origin_pick.message_post(body=Markup(_('Completed by truck shipment %s') % self._get_html_link()))
        self.frz_origin_pick_id = origin_pick
    
    def _create_sale_invoice(self):
        self.ensure_one()
        
        invoices = self.env['sale.advance.payment.inv'].create({
            'advance_payment_method': 'delivered',
            'sale_order_ids': self.sale_order_id.ids,
        })._create_invoices(self.sale_order_id)
        
        if self.sale_company_id.user_fiscalyear_lock_date and self.loading_date < self.sale_company_id.user_fiscalyear_lock_date:
            invoice_acc_date = self.sale_company_id.user_fiscalyear_lock_date + timedelta(days=1)
        elif self.sale_company_id.user_sale_lock_date and self.loading_date < self.sale_company_id.user_sale_lock_date:
            invoice_acc_date = self.sale_company_id.user_sale_lock_date + timedelta(days=1)
        else:
            invoice_acc_date = self.loading_date
        
        invoices.write({
            'truck_shipment_id': self.id,
            'invoice_date': self.loading_date,
            'delivery_date': self.loading_date,
            'date': invoice_acc_date,
        })
        
        for invoice in invoices:
            invoice.message_post(body=Markup(_('Created by truck shipment %s') % self._get_html_link()))
        
        invoices.with_context(avoid_inter_company_create_invoice=True)._post()
        
        return invoices
    
    def _create_purchase_bill(self, sale_invoice):
        self.ensure_one()
        
        order = self.purchase_order_id.with_company(self.purchase_order_id.company_id)
        transport_product_order_line = order.order_line.filtered(lambda pol: pol.product_id == self.product_id)
        
        if not transport_product_order_line:
            raise UserError(_("The client purchase order doesn't have the product '%s' included in it!") % self.product_id.display_name)
        
        product_line_vals = []
        
        transport_product_vals = transport_product_order_line[0]._prepare_account_move_line()
        transport_product_vals['quantity'] = self.quantity
        product_line_vals.append((0,0,transport_product_vals))
        
        if self.sale_order_id.incoterm.add_transport_cost:
            trasport_cost_product = self.__get_transport_costs_product()
            trasport_cost_lines = order.order_line.filtered(lambda pol: pol.product_id == trasport_cost_product)
            
            for trasport_cost_line in trasport_cost_lines:
                if not trasport_cost_line.qty_invoiced and trasport_cost_line.product_qty == self.quantity:
                    transport_cost_product_vals = trasport_cost_line._prepare_account_move_line()
                    transport_cost_product_vals['quantity'] = self.quantity
                    product_line_vals.append((0,0,transport_cost_product_vals))
                    break
        
        bill_vals = order._prepare_invoice()
        
        if self.purc_company_id.user_fiscalyear_lock_date and self.loading_date < self.purc_company_id.user_fiscalyear_lock_date:
            bill_acc_date = self.purc_company_id.user_fiscalyear_lock_date + timedelta(days=1)
        elif self.purc_company_id.user_purchase_lock_date and self.loading_date < self.purc_company_id.user_purchase_lock_date:
            bill_acc_date = self.purc_company_id.user_purchase_lock_date + timedelta(days=1)
        else:
            bill_acc_date = self.loading_date
        
        bill_vals.update({
            'invoice_date': self.loading_date,
            'invoice_line_ids': product_line_vals,
            'truck_shipment_id': self.id,
            'force_readonly_lines': False,
            'ref': sale_invoice.name,
            'date': bill_acc_date,
        })
        bill = self.env['account.move'].with_company(order.company_id).create(bill_vals)
        
        bill.message_post(body=Markup(_('Created by truck shipment %s') % self._get_html_link()))
        
        return bill
    
    def _post_bill_with_invoice_attached(self, invoice, bill):
        if invoice and bill:
            report = self.env.ref('account.account_invoices').sudo()
            pdf_content, _content_type = self.env['ir.actions.report'].sudo()._render_qweb_pdf(report, res_ids=invoice.ids)
            
            self.env['ir.attachment'].create({
                'name': f'{invoice.name}.pdf',
                'type': 'binary',
                'datas': base64.b64encode(pdf_content),
                'res_model': 'account.move',
                'res_id': bill.id,
                'mimetype': 'application/pdf',
            })
            
            bill.action_post()
    
    def _set_dest_picking_done(self):
        self.ensure_one()
        
        dest_pick = self.dest_pick_id.with_company(self.purc_company_id)
        
        quantity = self.quantity
        prd_stk_mvs = dest_pick.move_ids_without_package.filtered(lambda stk_mv: stk_mv.product_id == self.product_id and stk_mv.state not in ('done','cancel'))
        
        for prd_stk_mv in prd_stk_mvs:
            if self.is_fuel_product:
                if prd_stk_mv.move_line_ids:
                    prd_stk_mv.move_line_ids.unlink()
                
                for fuel_delivery in self.fuel_delivery_ids:
                    self.env['stock.move.line'].create({
                        'move_id': prd_stk_mv.id,
                        'picking_id': prd_stk_mv.picking_id.id,
                        'product_id': prd_stk_mv.product_id.id,
                        'quantity': fuel_delivery.volume_out,
                        'lot_id': fuel_delivery.lot_id.id,
                        'picked': True,
                    })
                    quantity -= fuel_delivery.volume_out
                
            else:
                move_qty = min(quantity, prd_stk_mv.product_uom_qty)
                prd_stk_mv.write({'quantity': move_qty})
                prd_stk_mv.move_line_ids.write({'picked': True})
                quantity -= move_qty
            
            if not quantity:
                break
        
        dest_pick.with_context(cancel_backorder=False, avoid_pick_truck_shipment_check=True)._action_done()
        dest_pick.message_post(body=Markup(_('Completed by truck shipment %s') % self._get_html_link()))
    
    def _post_bill(self):
        self.ensure_one()
        
        bills = self.env['account.move'].sudo().search([('truck_shipment_id','=',self.id),('move_type','=','in_invoice')], order='id DESC')
        bill_posted = None
        
        for bill in bills:
            if bill.state == 'posted':
                bill_posted = bill
            
            elif bill.state == 'draft':
                bill._post()
                bill.message_post(body=Markup(_('Posted by truck shipment %s') % self._get_html_link()))
                return bill
        
        if not bill_posted:
            raise UserError(_("The customer bill was cancelled or removed!"))
        
        return bill_posted
    
    def _set_dest_fuel_parameters(self):
        self.ensure_one()
        
        self.dest_pick_id.fuel_delivery_ids.unlink()
        truck_fuel_deliveries = self.fuel_delivery_ids
        
        for truck_fuel_delivery in truck_fuel_deliveries:
            truck_fuel_delivery.copy({
                'compartment': truck_fuel_delivery.compartment,
                'seal': truck_fuel_delivery.seal,
                'bl_number': truck_fuel_delivery.bl_number,
                'volume_in': truck_fuel_delivery.volume_in,
                'density_in': truck_fuel_delivery.density_in,
                'temperature_in': truck_fuel_delivery.temperature_in,
                'volume_out': truck_fuel_delivery.volume_in,
                'density_out': truck_fuel_delivery.density_in,
                'temperature_out': truck_fuel_delivery.temperature_in,
            })
        
        truck_fuel_deliveries.write({'picking_id': self.dest_pick_id.id})
    
    def _add_transport_costs(self):
        self.ensure_one()
        
        transport_product = self.__get_transport_costs_product()
        transport_price_unit = self.sale_order_id.pricelist_id and self.sale_order_id.pricelist_id._get_product_price(transport_product.with_context(price_compute_company=self.sale_company_id), 1.0) or transport_product.list_price
        
        sale_order = self.sale_order_id.with_context(avoid_locked_sale_protected_fields=True)
        
        sale_taxes = transport_product.taxes_id._filter_taxes_by_company(self.sale_company_id)
        sale_fpos = sale_order.fiscal_position_id
        if sale_fpos:
            sale_taxes = sale_fpos.map_tax(sale_taxes)
        
        sol = self.sale_order_line_id
        
        max_sequence = max(self.sale_order_id.order_line.mapped('sequence'))
        
        new_transport_line_data = (0, 0, {
            'product_id': transport_product.id,
            'name': _('Shipment %s Transport Cost') % self.name,
            'price_unit': transport_price_unit,
            'product_uom_qty': self.quantity,
            'tax_id': [(6, 0, sale_taxes.ids)],
            'analytic_distribution': self.sale_order_line_id.analytic_distribution,
            'sequence': max_sequence + 2,
        })
        
        so_lines_data = [new_transport_line_data]
        
        if transport_price_unit:
            if sol.product_uom_qty == self.quantity:
                so_lines_data += [
                    (1, sol.id, {
                        'name': _('Shipment %s') % self.name,
                        'price_unit': sol.price_unit - transport_price_unit,
                        'sequence': max_sequence + 1,
                    })
                ]
            
            else:
                sol_data_copy = sol.copy_data()[0]
                sol_data_copy.update({
                    'name': _('Shipment %s') % self.name,
                    'price_unit': sol.price_unit - transport_price_unit,
                    'product_uom_qty': self.quantity,
                    'sequence': max_sequence + 1,
                })
                so_lines_data += [
                    (0,0,sol_data_copy),
                    (1, sol.id, {
                        'product_uom_qty': sol.product_uom_qty - self.quantity,
                        'price_unit': sol.price_unit,
                    })
                ]
        
        sale_order.write({'order_line': so_lines_data})
    
    def _update_picking_values(self):
        self.ensure_one()
        self = self.sudo()
        
        pick_update_vals = {
            'x_studio_vehicle_no': self.vehicle_id.id,
            'driver_name': self.driver_name,
            'trailer_no': self.trailer_no,
            'transporter_name': self.transport_partner_id.name,
            'carrier_tracking_ref': self.tracking_ref,
            'note': self.note,
            'actual_date': self.loading_date,
        }
        
        if self.origin_pick_id:
            self.origin_pick_id.write(pick_update_vals)
        
        if self.dest_pick_id:
            if self.grn_actual_date:
                pick_update_vals['actual_date'] = self.grn_actual_date
            self.dest_pick_id.write(pick_update_vals)
    
    def _send_delivery_invoice_email(self):
        self.ensure_one()
        
        mail_template = self.env.ref('ai_mtme_sale.truck_shipment_delivery_invoice_mail_template')
        attachment_ids = []
        
        attachments_env = self.env['ir.attachment'].sudo()
        reports_env = self.env['ir.actions.report'].sudo()
        
        invoices = self.sale_order_id.invoice_ids.filtered(lambda inv: inv.state != 'cancel' and inv.truck_shipment_id == self)
        if invoices:
            if 'draft' in invoices.mapped('state'):
                raise UserError(_('The sale invoice is still in draft status! Please confirm the invoice before proceeding.'))
            
            inv_pdf_data = reports_env._render_qweb_pdf('account.account_invoices', invoices.ids)[0]
            
            inv_att = attachments_env.create({
                'name': f"{_('Invoice')} {', '.join([inv.name or _('Draft Invoice') for inv in invoices])}.pdf",
                'type': 'binary',
                'mimetype': 'application/pdf',
                'raw': inv_pdf_data,
                'res_model': self._name,
                'res_id': self.id,
            })
            attachment_ids.append(inv_att.id)
        
        else:
            raise UserError(_('The sale invoice of this truck shipment is either cancelled or was removed!'))
        
        if self.origin_pick_id:
            pick_pdf_data = reports_env._render_qweb_pdf('ai_mtme_stock.action_report_whc_petroleum_delivery_slip', self.origin_pick_id.ids)[0]
            
            pick_att = attachments_env.create({
                'name': f"{_('Delivery Order')} {self.origin_pick_id.name}.pdf",
                'type': 'binary',
                'mimetype': 'application/pdf',
                'raw': pick_pdf_data,
                'res_model': self._name,
                'res_id': self.id,
            })
            attachment_ids.append(pick_att.id)
        
        mail_template.with_context(truck_shipment_attachment_ids=attachment_ids).send_mail(self.id, email_layout_xmlid='mail.mail_notification_light')
    
    def _process_attachments_for_template_post(self, mail_template):
        result = super()._process_attachments_for_template_post(mail_template)
        
        if self._context.get('truck_shipment_attachment_ids'):
            for ts in self:
                payslip_result = result.setdefault(ts.id, {})
                payslip_result.setdefault('attachment_ids', [])
                payslip_result['attachment_ids'] += self._context['truck_shipment_attachment_ids']
        
        return result
    
    def __check_required_fields(self, list_of_fields):
        self.ensure_one()
        
        missing_fields = []
        for field_name in list_of_fields:
            if not self[field_name]:
                missing_fields.append(field_name)
        
        if missing_fields:
            return '\n'.join([('  - %s' % self._fields[fn].string) for fn in missing_fields])
    
    def __get_transport_costs_product(self):
        self.ensure_one()
        
        transport_cost_product = self.env['product.product'].search([('transport_cost','=',True),('state','=','approved'),('company_ids','=',self.sale_company_id.id),('company_ids','=',self.purc_company_id.id)], order='id DESC')
        
        if transport_cost_product:
            return transport_cost_product[0]
        
        else:
            transport_cost_product = self.env['product.product'].search([('transport_cost','=',True),('state','=','approved'),('company_ids','=',False)], order='id DESC')
            if transport_cost_product:
                return transport_cost_product[0]
            
            else:
                raise UserError(_("No transport cost product was found! Please ensure that you have a product set as 'Transport Cost', that is approved and that includes both the companies '%s' and '%s'!") % (self.sale_company_id.display_name, self.purc_company_id.display_name))
    