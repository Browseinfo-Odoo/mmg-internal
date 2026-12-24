# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.exceptions import UserError


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'
    
    def unlink(self):
        for attachment in self.sudo():
            if attachment.res_id:
                if attachment.res_model == 'account.move':
                    acc_mv = self.env['account.move'].browse(attachment.res_id)
                    if acc_mv.state == 'posted':
                        raise UserError(_("Attachments from posted entries can't be removed/deleted!"))
                elif attachment.res_model == 'account.payment':
                    payment = self.env['account.payment'].browse(attachment.res_id)
                    if payment.state in ('in_process', 'paid'):
                        raise UserError(_("Attachments from confirmed payments can't be removed/deleted!"))
                elif attachment.res_model == 'sale.order':
                    sale = self.env['sale.order'].browse(attachment.res_id)
                    if sale.state == 'sale':
                        raise UserError(_("Attachments from confirmed sales orders can't be removed/deleted!"))
                elif attachment.res_model == 'purchase.order':
                    purchase = self.env['purchase.order'].browse(attachment.res_id)
                    if purchase.state in ('purchase', 'done'):
                        raise UserError(_("Attachments from confirmed purchase orders can't be removed/deleted!"))
        
        return super().unlink()
    