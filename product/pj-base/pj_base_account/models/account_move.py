# -*- coding: utf-8 -*-

from odoo import models, fields, _


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    def action_set_auto_post(self):
        moves = self.filtered(lambda acc_mv: acc_mv.state == 'draft' and (not acc_mv.auto_post or acc_mv.auto_post == 'no'))
        moves.write({'auto_post': 'at_date'})
        
        moves = self.filtered(lambda acc_mv: acc_mv.state == 'draft' and acc_mv.auto_post and acc_mv.auto_post != 'no')
        if moves:
            return self.env['pj.utils'].display_notification(_('Success'), _('Auto-post set on %d moves!') % len(moves), ntype='success', sticky=False)
        else:
            return self.env['pj.utils'].display_notification(_('Warning'), _('Auto-post not set on any moves!'), ntype='warning', sticky=False)
    
    def action_unset_auto_post(self):
        moves = self.filtered(lambda acc_mv: acc_mv.state == 'draft')
        moves.write({'auto_post': 'no'})
        if moves:
            return self.env['pj.utils'].display_notification(_('Success'), _('Auto-post removed from %d moves!') % len(moves), ntype='success', sticky=False)
        else:
            return self.env['pj.utils'].display_notification(_('Warning'), _('Auto-post not removed from any moves!'), ntype='warning', sticky=False)
    