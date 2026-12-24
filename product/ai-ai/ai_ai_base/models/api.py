# -*- coding: utf-8 -*-

from odoo.addons.web.controllers.dataset import DataSet as BaseDataSet
from odoo.http import request

import ast


class DataSet(BaseDataSet):
    
    def call_button(self, model, method, args, kwargs, path=None):
        if args and isinstance(args, list) and isinstance(args[0], list) and len(args[0]) == 1 and isinstance(args[0][0], int):
            record_id = args[0][0]
            ai_validators_env = request.env['ai.validator']
            
            validator_ids = ai_validators_env._get_validators_cache(model, method)
            
            if validator_ids:
                record = request.env[model].browse(record_id)
                
                for validator in ai_validators_env.browse(validator_ids):
                    bypass_validation = any(g for g in validator.nv_group_ids if g in request.env.user.group_ids)
                    
                    if not bypass_validation:
                        if validator.filter_domain and validator.filter_domain != '[]':
                            record = record.filtered_domain(ast.literal_eval(validator.filter_domain))
                        
                        if record:
                            valid_type, message = validator._request_ai_validation(record)
                            
                            if valid_type in ('warning', 'block'):
                                if valid_type == 'block' and any(g for g in validator.group_ids if g in request.env.user.group_ids):
                                    valid_type = 'warning'
                                
                                blocker = valid_type == 'block'
                                
                                context = kwargs.get('context', {})
                                context.update({
                                    'ai_validation_log_level': validator.log_level,
                                    'ai_validation_record': [model, record_id],
                                })
                                
                                action_data = {'model': model, 'method': method, 'args': list(args), 'kwargs': dict(kwargs), 'path': path}
                                model = 'ai.validator.message.wizard'; method = 'open_message_wizard'; args = [message, blocker, action_data]; kwargs = {'context': context}; path=None
                                break
        
        return super().call_button(model, method, args, kwargs, path=path)
    