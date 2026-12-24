# -*- coding: utf-8 -*-

from odoo import models, api


class StockLocation(models.Model):
    _inherit = "stock.location"
    
    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = self._get_pick_op_domain(args)
        return super().name_search(name=name, args=args, operator=operator, limit=limit)
    
    @api.model
    @api.readonly
    def web_search_read(self, domain, specification, offset=0, limit=None, order=None, count_limit=None):
        domain = self._get_pick_op_domain(domain)
        return super().web_search_read(domain, specification, offset=offset, limit=limit, order=order, count_limit=count_limit)
    
    def _get_pick_op_domain(self, domain):
        if self._context.get('filter_op_type_locations'):
            def set_op_domain(with_internal_check=True):
                nonlocal domain
                op_warehouse_domain = [('id','child_of',self.env['stock.picking.type'].browse(self._context['filter_op_type_locations']).warehouse_id.view_location_id.id )]
                if with_internal_check:
                    domain = op_warehouse_domain + [('usage','in',('internal', 'inventory', 'production', 'transit'))] + (domain or [])
                else:
                    domain = op_warehouse_domain + (domain or [])
            
            if self._context.get('pick_type') and self._context.get('loc_field'):
                if self._context['loc_field'] == 'location_dest_id' and self._context['pick_type'] == 'incoming':
                    set_op_domain()
                elif self._context['loc_field'] == 'location_id' and self._context['pick_type'] == 'outgoing':
                    set_op_domain()
                elif self._context['pick_type'] == 'internal':
                    if self._context['loc_field'] == 'location_id':
                        set_op_domain()
                    else:
                        domain = [('usage','!=','view')] + (domain or [])
            else:
                set_op_domain(with_internal_check=False)
        
        return domain
    