# -*- coding: utf-8 -*-

from odoo import models, api

from collections import defaultdict


class ResPartner(models.Model):
    _inherit = "res.partner"
    
    def _get_address(self):
        self.ensure_one()
        address_format = self._get_address_format().replace('\n',' ')
        args = defaultdict(str, {
            'state_code': self.state_id.code or '',
            'state_name': self.state_id.name or '',
            'country_code': self.country_id.code or '',
            'country_name': self._get_country_name(),
            'company_name': self.commercial_company_name or '',
        })
        for field in self._formatting_address_fields():
            args[field] = self[field] or ''
        return (address_format % args).strip().replace('  ',' ')
    