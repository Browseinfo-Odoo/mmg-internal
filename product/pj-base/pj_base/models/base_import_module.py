# -*- coding: utf-8 -*-

from odoo import models,_
from odoo.exceptions import UserError

class BaseImportModule(models.TransientModel):
    _inherit = "base.import.module"

    def import_module(self):
        if self.env.is_superuser():
            return super().import_module()
        raise UserError(_("You're not authorized to import applications/modules. Please contact Advance Insight support team."))