# -*- coding: utf-8 -*-

from odoo import models, fields, api, _, SUPERUSER_ID
from odoo.exceptions import UserError

from markupsafe import Markup
import logging

_logger = logging.getLogger(__name__)


class StockPicking(models.Model):
    _inherit = "stock.picking"
    
    weighbridge_active = fields.Boolean('Weighbridge Active', compute='_compute_weighbridge_account')
    weighbridge_account_id = fields.Many2one('weighbridge.account', 'Weighbridge Account', compute='_compute_weighbridge_account')
    weighbridge_sync = fields.Boolean('Weighbridge Sync', inverse='_inverse_weighbridge_sync', copy=False, default=True, tracking=True, help='If record to be sent to weighbridge or not.')
    weighbridge_code = fields.Integer('Weighbridge ID', readonly=True, copy=False)
    weighbridge_ticket_ids = fields.One2many('weighbridge.ticket', 'picking_id', 'Weighbridge Tickets')
    
    weight_final = fields.Float('Weight Final', digits='Product Unit of Measure', compute='_compute_weight_weighbridge', store=True)
    weight_difference = fields.Float('Weight Difference', digits='Product Unit of Measure', compute='_compute_weight_weighbridge', store=True)
    
    @api.depends('weight_expected', 'weight_uom_id', 'weighbridge_ticket_ids')
    def _compute_weight_weighbridge(self):
        sys_base_weight = self.env['product.template']._get_weight_uom_id_from_ir_config_parameter()
        
        for pick in self:
            if pick.weight_uom_id:
                pick.weight_final = sys_base_weight._compute_quantity(sum(pick.weighbridge_ticket_ids.mapped('final_weight')), pick.weight_uom_id, raise_if_failure=False)
                pick.weight_difference = pick.weight_final - pick.weight_expected
            else:
                pick.weight_final = pick.weight_difference = False
    
    @api.depends('location_id', 'location_dest_id', 'picking_type_code')
    def _compute_weighbridge_account(self):
        for pick in self:
            origin_weighbridge_account = pick.location_id.warehouse_id.weighbridge_account_id.state == 'active' and pick.location_id.warehouse_id.weighbridge_account_id or False
            destination_weighbridge_account = pick.location_dest_id.warehouse_id.weighbridge_account_id.state == 'active' and pick.location_dest_id.warehouse_id.weighbridge_account_id or False
            if pick.picking_type_code in ('incoming', 'outgoing') and origin_weighbridge_account != destination_weighbridge_account:
                pick.weighbridge_account_id = origin_weighbridge_account or destination_weighbridge_account
            else:
                pick.weighbridge_account_id = False
            pick.weighbridge_active = bool(pick.weighbridge_account_id)
    
    def _inverse_weighbridge_sync(self):
        self.filtered(lambda picking: picking.state not in ('draft', 'cancel'))._schedule_weighbridge_sync()
    
    def action_confirm(self):
        pickings = self.with_context(weighbridge_split_by_number_of_trucks=False)
        
        if self._context.get('weighbridge_split_by_number_of_trucks'):
            pickings |= pickings._split_by_sale_number_of_trucks()
        
        ret = super(StockPicking, pickings).action_confirm()
        pickings._schedule_weighbridge_sync()
        return ret
    
    def action_cancel(self):
        ret = super().action_cancel()
        self._schedule_weighbridge_sync()
        return ret
    
    def _schedule_weighbridge_sync(self):
        if not self:
            return
        
        postcommit = self.env.cr.postcommit
        data_key = 'ai_mtme_weighbridge.picking_sync_ids'
        
        if data_key not in postcommit.data:
            picking_ids = postcommit.data[data_key] = set()
            registry, uid, su, context = self.env.registry, self.env.uid or SUPERUSER_ID, self.env.su, dict(self.env.context)
            
            def run_weighbridge_sync():
                for picking_id in sorted(picking_ids):
                    StockPicking._run_weighbridge_sync(registry, uid, su, context, picking_id)
            
            postcommit.add(run_weighbridge_sync)
        
        postcommit.data[data_key].update(self.ids)
    
    @staticmethod
    def _run_weighbridge_sync(registry, uid, su, context, picking_id):
        """ Syncs one picking with the weighbridge in its own transaction, based on its committed state. """
        try:
            with registry.cursor() as cr:
                env = api.Environment(cr, uid, context, su=su)
                picking = env['stock.picking'].browse(picking_id).exists()
                if picking:
                    picking._sync_to_weighbridge()
        
        except Exception as exp:
            _logger.exception('Weighbridge sync of the picking %s failed', picking_id)
            
            try:
                with registry.cursor() as cr:
                    env = api.Environment(cr, SUPERUSER_ID, context)
                    picking = env['stock.picking'].browse(picking_id).exists()
                    if picking:
                        picking.message_post(body=_('Weighbridge sync failed: %s', exp))
            except Exception:
                _logger.exception('Unable to log the weighbridge sync failure on the picking %s', picking_id)
    
    def _sync_to_weighbridge(self):
        to_remove = self.filtered(lambda pick: pick.state == 'cancel' or not pick.weighbridge_sync)
        to_remove._remove_from_weighbridge()
        (self - to_remove)._update_to_weighbridge()
    
    def button_validate(self):
        for pick in self:
            if pick.weighbridge_active and pick.weighbridge_sync:
                raise UserError(_("Pickings with 'Weighbridge Sync' turned on can't be manually validated! Please either use the weighbridge application or toggle the weighbridge sync off."))
        
        return super().button_validate()
    
    def btn_force_report_to_weighbridge(self):
        picks_sent_to_weighbridge = self._update_to_weighbridge()
        
        if picks_sent_to_weighbridge:
            notification_type = 'success'
            notification_message = _('Delivery reported to weighbridge successfully')
        else:
            notification_type = 'warning'
            notification_message = _('Delivery not reported to weighbridge. Check if the origin or destination warehouses have active weighbridge accounts.')
        
        return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Weighbridge API',
                    'message': notification_message,
                    'type': notification_type,
                    'sticky': False,
                    'next': {'type': 'ir.actions.act_window_close'},
                }
            }
    
    def _split_by_sale_number_of_trucks(self):
        new_picks = self.env['stock.picking']
        
        for pick in self:
            number_of_trucks = pick.sale_id.sudo().number_of_trucks
            
            if number_of_trucks <= 1 or not pick.weighbridge_active or pick.picking_type_code != 'outgoing':
                continue
            
            pick_moves = pick.move_ids.filtered(lambda stk_mv: stk_mv.state not in ('draft', 'done', 'cancel'))
            if not pick_moves:
                continue
            
            moves_truck_qty = {}
            for stk_mv in pick_moves:
                truck_qty = stk_mv.product_uom_qty // number_of_trucks
                if not truck_qty:
                    raise UserError(_("The quantity of '%s' (%s) can't be split by %d trucks!") % (stk_mv.product_id.display_name, f'{stk_mv.product_uom_qty:g}{stk_mv.product_uom.name}', number_of_trucks))
                
                moves_truck_qty[stk_mv] = stk_mv.product_uom._compute_quantity(truck_qty, stk_mv.product_id.uom_id, rounding_method='HALF-UP')
            
            pick_moves._do_unreserve()  # reserved before the split (reservation at confirmation), reserved again after it to match the new demand
            
            pick_new_picks = self.env['stock.picking']
            for _truck in range(number_of_trucks - 1):
                new_pick = pick.sudo().copy({'name': '/', 'move_ids': [], 'move_line_ids': [], 'weighbridge_sync': pick.weighbridge_sync})
                
                new_moves_vals = []
                for stk_mv, truck_qty in moves_truck_qty.items():
                    new_moves_vals += [{**mv_vals, 'picking_id': new_pick.id} for mv_vals in stk_mv._split(truck_qty)]
                
                self.env['stock.move'].create(new_moves_vals).with_context(bypass_entire_pack=True, bypass_procurement_creation=True)._action_confirm(merge=False)
                pick_new_picks |= new_pick
            
            pick_moves._action_assign()
            pick.sudo().message_post(body=_('Delivery split by %(number_of_trucks)d trucks, new deliveries: %(deliveries)s', number_of_trucks=number_of_trucks, deliveries=Markup(', ').join(p._get_html_link() for p in pick_new_picks)))
            new_picks |= pick_new_picks
        
        return new_picks
    
    def action_view_weighbridge_sync_logs(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('ai_mtme_weighbridge.weighbridge_sync_log_action')
        action['domain'] = [('res_model', '=', 'stock.picking'), ('res_id', '=', self.id)]
        action['context'] = {}
        return action
    
    def _update_to_weighbridge(self, raise_exception=True):
        picks_sent_to_weighbridge = self.env['stock.picking']
        
        for pick in self:
            if pick.weighbridge_active and pick.weighbridge_sync and pick.state in ('waiting', 'confirmed', 'assigned') and pick.move_ids_without_package:
                origin_weighbridge_account = pick.location_id.warehouse_id.weighbridge_account_id.state == 'active' and pick.location_id.warehouse_id.weighbridge_account_id
                destination_weighbridge_account = pick.location_dest_id.warehouse_id.weighbridge_account_id.state == 'active' and pick.location_dest_id.warehouse_id.weighbridge_account_id
                
                if (origin_weighbridge_account or destination_weighbridge_account) and origin_weighbridge_account != destination_weighbridge_account:
                    if origin_weighbridge_account:
                        origin_weighbridge_account._report_stock_movement(pick, 'out')
                    else:
                        destination_weighbridge_account._report_stock_movement(pick, 'in')
                    
                    picks_sent_to_weighbridge |= pick
        
        return picks_sent_to_weighbridge
    
    def _remove_from_weighbridge(self):
        picks_removed_from_weighbridge = self.env['stock.picking']
        
        for pick in self:
            if pick.weighbridge_code:
                origin_weighbridge_account = pick.location_id.warehouse_id.weighbridge_account_id.state == 'active' and pick.location_id.warehouse_id.weighbridge_account_id
                destination_weighbridge_account = pick.location_dest_id.warehouse_id.weighbridge_account_id.state == 'active' and pick.location_dest_id.warehouse_id.weighbridge_account_id
                
                if (origin_weighbridge_account or destination_weighbridge_account) and origin_weighbridge_account != destination_weighbridge_account:
                    if origin_weighbridge_account:
                        # origin_weighbridge_account._remove_stock_movement(pick, 'out')
                        continue # returning 404
                    else:
                        destination_weighbridge_account._remove_stock_movement(pick, 'in')
                    
                    picks_removed_from_weighbridge |= pick
        
        return picks_removed_from_weighbridge
    