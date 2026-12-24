# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools import format_date
from odoo.exceptions import ValidationError


class StockActualDateMixin(models.AbstractModel):
    _inherit = "stock.actual.date.mixin"
    _company_field = 'company_id'
    
    @api.constrains('actual_date')
    def _check_actual_date(self):
        if not self.env.su:
            for record in self:
                if record.actual_date:
                    if record.actual_date > fields.Date.today():
                        raise ValidationError(_("The actual date can't be set in the future!"))
                    
                    record_company = hasattr(record, self._company_field) and self[self._company_field] or self.env.company
                    
                    if record_company:
                        if record_company.user_purchase_lock_date and record_company.user_purchase_lock_date >= record.actual_date:
                            raise ValidationError(_("The actual date needs to be set after the purchase lock date of %s!") % format_date(self.env, record_company.user_purchase_lock_date))
                        
                        if record_company.user_fiscalyear_lock_date and record_company.user_fiscalyear_lock_date >= record.actual_date:
                            raise ValidationError(_("The actual date needs to be set after the global lock date of %s!") % format_date(self.env, record_company.user_fiscalyear_lock_date))
    