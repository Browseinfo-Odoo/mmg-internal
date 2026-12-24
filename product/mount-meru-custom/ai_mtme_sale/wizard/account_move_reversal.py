# -*- coding: utf-8 -*-

from odoo import models


class AccountMoveReversal(models.TransientModel):
    _inherit = 'account.move.reversal'
    
    def refund_moves(self, *args, **kwargs):
        ret = super().refund_moves(*args, **kwargs)
        draft_cn_w_ts = self.new_move_ids.filtered(lambda acc_mv: acc_mv.move_type == 'out_refund' and acc_mv.state == 'draft' and (acc_mv.truck_shipment_id or acc_mv.reversed_entry_id.truck_shipment_id))
        if draft_cn_w_ts:
            draft_cn_w_ts._post()
        return ret
    