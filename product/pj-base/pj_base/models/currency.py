# -*- coding: utf-8 -*-

from odoo import models
from . import pj_api


class Currency(models.Model):
    _inherit = 'res.currency'
    
    @pj_api.block_unlink_with_xml_id
    def unlink(self):
        return super().unlink()
    
    @pj_api.block_write_with_xml_id('name')
    def write(self, vals):
        return super().write(vals)
    
    def is_rwf(self):
        return self.name == 'RWF'
    
    def is_zmw(self):
        return self.name == 'ZMW'
    