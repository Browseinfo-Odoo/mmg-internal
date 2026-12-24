# -*- coding: utf-8 -*-

from odoo import models, api


class BaseModel(models.AbstractModel):
    _inherit = 'base'
    
    @api.model_create_multi
    def create(self, vals_list):
        return super(BaseModel, self.with_context(mail_notrack_child=True)).create(vals_list)
    
    def unlink(self):
        self.env['delete.log'].record_delete(self)
        return super().unlink()
    