# -*- coding: utf-8 -*-

from odoo import _, api, models
from odoo.exceptions import AccessError
from odoo.addons.mail.tools.discuss import Store

import random


class DiscussChannel(models.Model):
    _inherit = 'discuss.channel'
    
    @api.model
    def create_ai_draft_channel(
        self,
        caller_component,
        channel_title=None,
        record_model=None,
        record_id=None,
        front_end_info=None,
        text_selection=None,
    ):
        """Override to use the configured default AI agent.

        If an ``ai.default_ask_agent_id`` config parameter is set, that
        agent is used instead of the composer's default.  Everything else
        (prompts, context, etc.) still comes from the matched composer.
        """
        ai_composer = None
        if record_model:
            ai_composer = self.env['ai.composer'].sudo().search([
                ('interface_key', '=', caller_component),
                ('focused_models', 'in', record_model),
            ], limit=1, order="create_date DESC")
        if not ai_composer:
            ai_composer = self.env['ai.composer'].sudo().search([
                ('interface_key', '=', caller_component),
                ('focused_models', '=', False),
            ], limit=1, order="create_date DESC")
        
        ai_agent = ai_composer.ai_agent
        
        # Use the configured default agent if set
        default_agent_id = int(self.env['ir.config_parameter'].sudo().get_param('ai.default_ask_agent_id', '0'))
        
        if default_agent_id:
            default_agent = self.env['ai.agent'].browse(default_agent_id).exists()
            if default_agent:
                ai_agent = default_agent
        
        if not ai_agent:
            raise AccessError(_("AI not reachable, AI Agent not found."))
        
        channel_name = (self.env._("AI: %(name)s", name=channel_title) if channel_title else ai_agent.name)
        channel = ai_agent._create_ai_chat_channel(channel_name=channel_name)
        
        model_context = []
        if ai_composer and (composer_prompt := ai_composer.default_prompt):
            model_context.append(composer_prompt)
        
        model_has_thread = False
        if record_model:
            original_record = self.env[record_model].search([('id', '=', record_id)])
            model_context += original_record._ai_initialise_context(caller_component, text_selection, front_end_info)
            
            if isinstance(original_record, self.pool['mail.thread']):
                model_has_thread = True
        
        channel.ai_env_context = model_context
        
        prompts = ai_composer.available_prompts if ai_composer else []
        if caller_component == "chatter_ai_button" and not model_has_thread:
            chatter_prompts = {
                self.env.ref('ai.ai_prompt_summarize_chatter', raise_if_not_found=False),
                self.env.ref('ai.ai_prompt_write_followup_chatter', raise_if_not_found=False),
            }
            prompts = [p for p in prompts if p not in chatter_prompts]
        
        random_prompts = random.sample(prompts, min(3, len(prompts)))
        
        return {
            "ai_channel_id": channel.id,
            "data": Store().add(channel).get_result(),
            "prompts": [prompt.name for prompt in random_prompts],
            "model_has_thread": model_has_thread,
        }
    