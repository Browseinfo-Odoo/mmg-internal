# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.tools import html2plaintext, ormcache

import json
import re
from lxml import etree
import logging

_logger = logging.getLogger(__name__)


class AIValidator(models.Model):
    _name = 'ai.validator'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'AI Validator'
    
    _CACHE_INVALIDATING_FIELDS = {'model_id', 'trigger_method_id', 'active'}
    
    name = fields.Char("Automation Rule Name", required=True, tracking=True)
    ai_agent_id = fields.Many2one('ai.agent', required=True, tracking=True, ondelete="restrict")
    model_id = fields.Many2one("ir.model", "Model", domain=[("abstract", "=", False)], required=True, ondelete="cascade", tracking=True)
    filter_domain = fields.Char('Apply on')
    trigger_method_id = fields.Many2one('ai.validator.method', string='Trigger Method', domain="[('model_id', '=', model_id)]", required=True, tracking=True, ondelete='restrict')
    ai_action_prompt = fields.Html("AI Action Prompt", required=True, sanitize=True, sanitize_output_method="xml")
    group_ids = fields.Many2many('res.groups', 'ai_validator_groups_rel', 'ai_validator_id', 'group_id', 'Can Bypass Groups', help='Users with any of these groups can bypass the validation with a warning.')
    nv_group_ids = fields.Many2many('res.groups', 'ai_validator_nv_groups_rel', 'ai_validator_id', 'group_id', 'No Validation Groups', help="Users with any of these groups will not make this AI validation requests. It will always count as 'validated'.")
    active = fields.Boolean('Active', default=True, help="When unchecked, the validator will not be executed.")
    log_level = fields.Selection([('none', 'No Logs'),('short', 'Short'),('detailed','Detailed')], 'Warning Bypass Logs', required=True, tracking=True, default='none', help="On AI validation bypassed -> Short: AI warning description not logged. Detailed: AI warning description logged.")
    
    model_name = fields.Char(related="model_id.model", string="Model Name", readonly=True)
    trigger_method = fields.Char(related='trigger_method_id.method_name', store=True, readonly=True)
    model_has_chatter = fields.Boolean('Has Chatter', compute='_compute_model_has_chatter')
    
    @api.depends('model_id')
    def _compute_model_has_chatter(self):
        for aiv in self:
            aiv.model_has_chatter = (aiv.model_id and 'message_ids' in self.env[aiv.model_id.model]._fields)
    
    @api.onchange('model_id')
    def _onchange_model_id(self):
        self.trigger_method_id = False
        if self.model_id:
            self.env['ai.validator.method'].populate_for_model(self.model_id)
    
    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._clear_validator_cache()
        return records
    
    def write(self, vals):
        if self._CACHE_INVALIDATING_FIELDS & set(vals):
            self._clear_validator_cache()
        return super().write(vals)
    
    def unlink(self):
        self._clear_validator_cache()
        return super().unlink()
    
    @api.model
    @ormcache('model_name', 'trigger_method')
    def _get_validators_cache(self, model_name, trigger_method):
        validators = self.search([
            ('model_name', '=', model_name),
            ('trigger_method', '=', trigger_method),
            ('active', '=', True),
        ], order='id')
        if validators:
            return validators.ids
        return False
    
    def _clear_validator_cache(self):
        self.env.registry.clear_cache()
    
    def _request_ai_validation(self, obj):
        self.ensure_one()
        obj.ensure_one()
        
        # Read only stored, non-binary/non-serialized fields.
        # Skipping computed fields avoids triggering extra DB queries, and
        # excluding binary/HTML blobs keeps the JSON small (fewer LLM tokens).
        _SKIP_TYPES = frozenset({'binary', 'serialized', 'html'})
        field_names = [fname for fname, f in obj._fields.items() if f.store and f.type not in _SKIP_TYPES]
        obj_data = obj.read(field_names)[0]
        obj_description = json.dumps(obj_data, default=str)
        
        # Strip HTML from the prompt field to get plain text rules
        action_prompt_text = html2plaintext(self.ai_action_prompt or '').strip()
        
        env = self.env
        
        def get_record_data(arguments):
            """Fetch all fields from one or more related records on demand."""
            model_name = arguments.get('model_name', '')
            record_ids = arguments.get('record_ids') or []
            try:
                if model_name not in env:
                    return f"Unknown model '{model_name}'.", None
                
                targets = env[model_name].sudo().browse([int(i) for i in record_ids]).exists()
                
                if not targets:
                    return f"No records found for {model_name}({record_ids}).", None
                
                field_names = [fname for fname, f in env[model_name]._fields.items() if f.store and f.type not in _SKIP_TYPES]
                return json.dumps(targets.read(field_names), default=str), None
            
            except Exception as e:
                _logger.warning("[AIValidator] get_record_data error: %s", e)
                return f"Error fetching data: {e}", e
        
        tools = {
            'get_record_data': (
                (
                    "Fetch all field values from one or more records of a related model. "
                    "Pass all IDs at once in record_ids to retrieve them in a single call. "
                    "IMPORTANT: always call this tool before concluding that a related record "
                    "is missing data. For example, if you see a partner_id but the VAT is not "
                    "in the main record data, call this tool with the partner model and ID "
                    "before reporting it as missing."
                ),
                False,
                get_record_data,
                {
                    "type": "object",
                    "properties": {
                        "model_name": {
                            "type": "string",
                            "description": "The Odoo model technical name (e.g. 'res.partner', 'sale.order.line')",
                        },
                        "record_ids": {
                            "type": "array",
                            "items": {"type": "integer"},
                            "description": "List of record IDs to fetch. Pass all IDs at once to avoid multiple calls.",
                        },
                    },
                    "required": ["model_name", "record_ids"],
                },
            ),
        }
        
        system_prompt = (
            "You are performing a data validation task on an Odoo record.\n\n"
            "VALIDATION RULES:\n"
            f"{action_prompt_text}\n\n"
            "You have access to the tool `get_record_data` to fetch additional fields from related "
            "records whenever you need more information. You MUST call this tool before drawing any "
            "conclusion about a related record — never assume a field is missing just because it is "
            "absent from the main record data. For example: if the rule checks whether a partner has "
            "a VAT number, and the main record only contains the partner_id, you must call "
            "get_record_data with the partner model and ID to fetch the 'vat' field before reporting "
            "it as missing.\n\n"
            "After gathering all needed information, respond with ONLY a valid JSON object "
            "— no markdown, no extra text — in exactly this format:\n"
            '{"validation": "passed" | "warning" | "block", "message": "<html explanation>"}\n\n'
            "Definitions:\n"
            '- "passed": the record satisfies all validation rules; set "message" to ""\n'
            '- "warning": the record has issues but may proceed with caution; provide an HTML message\n'
            '- "block": the record has critical issues and must not proceed; provide an HTML message\n'
        )
        
        user_prompt = (
            f"Validate the following record (model: {obj._name}, id: {obj.id}):\n\n"
            f"{obj_description}"
        )
        
        _logger.debug("[AIValidator] Sending validation prompt for %s(%s)", obj._name, obj.id)
        
        agent = self.ai_agent_id
        responses = agent._get_llm_service().request_llm(llm_model=agent.llm_model, system_prompts=[system_prompt], user_prompts=[user_prompt], tools=tools)
        response_text = responses[0] if responses else ''
        
        _logger.debug("[AIValidator] Raw AI response: %s", response_text)
        
        # Parse the JSON response
        validation = 'passed'; message = ''
        try:
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                validation = result.get('validation', 'passed')
                message = result.get('message', '')
                if validation not in ('passed', 'warning', 'block'):
                    _logger.warning("[AIValidator] Unexpected validation value '%s', defaulting to 'passed'", validation)
                    validation = 'passed'
            else:
                _logger.warning("[AIValidator] Could not extract JSON from AI response: %s", response_text)
        except (json.JSONDecodeError, AttributeError) as e:
            _logger.error("[AIValidator] Failed to parse AI validation response: %s\nResponse: %s", e, response_text)
        
        return validation, message
    

class AiValidatorMethod(models.Model):
    _name = 'ai.validator.method'
    _description = 'AI Validator Method'
    _order = 'method_name'
    
    model_id = fields.Many2one('ir.model', required=True, ondelete='cascade', index=True)
    method_name = fields.Char('Method', required=True, index=True)
    display_name = fields.Char(compute='_compute_display_name')
    
    _sql_constraints = [('unique_model_method', 'UNIQUE(model_id, method_name)', 'Method already exists for this model.')]
    
    @api.depends('method_name')
    def _compute_display_name(self):
        show_technical = self.env.user.has_group('base.group_no_one')
        for rec in self:
            title = ' '.join(w.capitalize() for w in (rec.method_name or '').split('_'))
            rec.display_name = f'{title} ({rec.method_name})' if show_technical else title
    
    @api.model
    def populate_for_model(self, model_id):
        """Sync button methods from the model's views into ai.validator.method.

        Only methods referenced by <button type="object"> in the model's active
        views are included — this avoids exposing internal/utility methods like
        web_search_read that are never triggered from the UI.

        Obsolete entries (no longer in any view) are removed unless they are
        still referenced by an existing ai.validator record.
        """
        if not model_id or model_id.model not in self.env: return
        
        model_cls = type(self.env[model_id.model])
        
        # Collect all <button type="object" name="..."> from the model's views
        views = self.env['ir.ui.view'].sudo().search([('model', '=', model_id.model), ('active', '=', True)])
        button_methods = set()
        for view in views:
            try:
                arch = etree.fromstring((view.arch_db or '').encode())
                for btn in arch.iter('button'):
                    name = btn.get('name', '')
                    if btn.get('type') == 'object' and name and not name.startswith('_'):
                        button_methods.add(name)
            except Exception:
                continue
        
        # Keep only methods that actually exist on the model class
        valid_methods = sorted(name for name in button_methods if callable(getattr(model_cls, name, None)))
        
        # Remove obsolete entries not referenced by any validator
        obsolete = self.search([('model_id', '=', model_id.id), ('method_name', 'not in', valid_methods)])
        unreferenced_obsolete = obsolete.filtered(lambda m: not self.env['ai.validator'].search([('trigger_method_id', '=', m.id)], limit=1))
        if unreferenced_obsolete: unreferenced_obsolete.unlink()
        
        # Add missing entries
        existing = set(self.search([('model_id', '=', model_id.id)]).mapped('method_name'))
        new_methods = [n for n in valid_methods if n not in existing]
        if new_methods: self.create([{'model_id': model_id.id, 'method_name': n} for n in new_methods])
    