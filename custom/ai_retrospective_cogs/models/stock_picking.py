# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = "stock.picking"
    
    effective_date_done = fields.Date("Actual Delivered/Received", copy=False, help="Actual date that the goods were delivered/received.")
    effective_date_warning = fields.Boolean('Show Actual Date In Past', compute='_compute_effective_date_warning')
    
    @api.depends('effective_date_done')
    def _compute_effective_date_warning(self):
        today = fields.Date.today()
        
        for pick in self:
            if pick.state not in ('done', 'cancel') and pick.effective_date_done and pick.effective_date_done < today:
                pick.effective_date_warning = True
            else:
                pick.effective_date_warning = False
    
    def init(self):
        super().init()
        
        self._cr.execute("SELECT 1 FROM stock_picking WHERE effective_date_done IS NOT NULL LIMIT 1;")
        if not self._cr.fetchone():
            self._cr.execute("UPDATE stock_move SET effective_date_done=date_done::DATE WHERE state = 'done';")
    
    def _action_done(self):
        today = fields.Date.today()
        
        for pick in self:
            if not pick.effective_date_done:
                if self._context.get('make_effective_date_done_set_check'):
                    raise UserError(_("At least one picking being validated doesn't have the 'Actual Delivered/Received' date set!"))
                else:
                    pick.effective_date_done = today
                
            if pick.effective_date_done > today:
                raise UserError(_("The 'Actual Delivered/Received' date can't be set in the future!"))
        
        return super()._action_done()
    