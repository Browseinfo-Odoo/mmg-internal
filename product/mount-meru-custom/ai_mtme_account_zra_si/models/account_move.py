# -*- coding: utf-8 -*-

from odoo import models, api, _
from odoo.exceptions import UserError

import logging

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    @api.model
    def default_get(self, default_fields):
        if 'move_type' in default_fields and self._context.get('default_move_type') == 'out_refund':
            out_refund = True
        else:
            out_refund = False
        
        ret = super().default_get(default_fields)
        
        if out_refund and ret['move_type'] != 'out_refund':
            ret['move_type'] = 'out_refund'
            
        return ret
    
    def _zm_cis_sale_refund_validation_to_certify(self, refund, copy=False):
        to_certify = super()._zm_cis_sale_refund_validation_to_certify(refund, copy=copy)
        
        if to_certify and not self.sale_refunded_id.zm_cis_sale_invcNo:
            inv_prd_lines = self.invoice_line_ids.filtered(lambda invl: invl.display_type == 'product')
            if inv_prd_lines and all(inv_ln.product_id.product_type == 'Cylinder' for inv_ln in inv_prd_lines):
                self.message_post(body='Cylinder refund not reported to Smart Invoice due to not having a link with a previously reported sale.')
                return False
            else:
                raise UserError(_("Refunds that don't contain only cylinder type products can't be posted in Zambia without being linked to a sales previously reported to Smart Invoice."))
            
        return to_certify
    
    def __zm_cis_gloabal_sale_validation_to_certify(self, inv_record, copy=False):
        if inv_record.block_sale_localization_report:
            return False
        else:
            return super().__zm_cis_gloabal_sale_validation_to_certify(inv_record, copy=copy)
    
    def _post(self, *args, **kwargs):
        posted_moves = super()._post(*args, **kwargs)
        
        for posted_move in posted_moves:
            if posted_move.block_sale_localization_report and posted_move.zm_cis_active:
                if posted_move.move_type == 'out_invoice':
                    posted_move.message_post(body=_('Invoice not reported to Smart Invoice since it was already reported by another internal system.'))
                elif posted_move.move_type == 'out_refund':
                    posted_move.message_post(body=_('The credit note was not reported to Smart Invoice because it refunds an invoice that was not previously signed by Odoo.'))
        
        return posted_moves
    
    def _zm_cis_certify(self, *args, **kwargs):
        non_sign_sales = self.filtered(lambda mv: not mv.zm_cis_sale_id and mv.move_type in ('out_invoice', 'out_refund', 'out_receipt'))
        ret = super()._zm_cis_certify(*args, **kwargs)
        
        if not self.env.context.get('force_send_sale_to_smart_invoice'):
            sign_sales = non_sign_sales.filtered(lambda mv: mv.zm_cis_sale_id)
            sign_sales._send_invoice_email()
        
        return ret
    
    def _send_invoice_email(self):
        send_email_wiz_env = self.env['account.move.send.wizard']
        
        for acc_move in self:
            if acc_move.move_type in ('out_invoice', 'out_refund') and acc_move.partner_id.email:
                if acc_move.zm_sale_printed:
                    acc_move.zm_sale_printed = False
                
                try:
                    send_email_wiz_env.create({
                        'move_id': acc_move.id,
                        'sending_methods': ['email'],
                    }).action_send_and_print()
                except:
                    _logger.exception(f'Exception caught trying to send invoice/credit note email! ID: {acc_move.id}')
                    try:
                        self.env['bus.bus']._sendone(self.env.user.partner_id, 'simple_notification', {
                            'title': _("Warning!"),
                            'message': _("It was not possible to send the sale %s by mail due to an error, please send it manually if necessary.") % acc_move.display_name,
                            'sticky': True,
                        })
                    except:
                        _logger.exception(f'Exception caught trying to send sale mail failure notification! ID: {acc_move.id}')
        