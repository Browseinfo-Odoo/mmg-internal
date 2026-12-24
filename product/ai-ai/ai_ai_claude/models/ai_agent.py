# -*- coding: utf-8 -*-

from odoo import _, api, models, fields
from odoo.exceptions import UserError

from odoo.addons.ai.utils.llm_api_service import LLMApiService
from odoo.addons.ai.utils.llm_providers import PROVIDERS
from odoo.addons.ai.models.ai_agent import PREPROMPTS

from ..utils.claude_llm_service import (
    ClaudeLLMApiService,
    get_claude_models,
    is_claude_model,
)

import logging

_logger = logging.getLogger(__name__)

TEMPERATURE_MAP = {
    'analytical': 0.2,
    'balanced': 0.5,
    'creative': 0.8,
}


class AIAgent(models.Model):
    _inherit = 'ai.agent'
    
    @api.model
    def _get_llm_model_selection(self):
        """Extend the LLM model dropdown with Claude models fetched from the API."""
        selection = super()._get_llm_model_selection()
        selection.extend(get_claude_models(self.env))
        return selection
    
    llm_model = fields.Selection(selection=_get_llm_model_selection)
    
    def _get_provider(self):
        """Return 'claude' for Claude models, delegate to super otherwise."""
        self.ensure_one()
        if is_claude_model(self.env, self.llm_model):
            return "claude"
        return super()._get_provider()
    
    def _get_embedding_model(self):
        """Claude has no embedding API – fall back to OpenAI's model."""
        self.ensure_one()
        
        if self._get_provider() == "claude":
            for p in PROVIDERS: # Use the OpenAI embedding model as a fallback.
                if p.name == "openai":
                    return p.embedding_model
            
            raise UserError(_("No embedding model available. Claude does not provide embeddings – please configure an OpenAI API key."))
        
        return super()._get_embedding_model()
    
    def _get_llm_service(self):
        """Return the appropriate LLM service instance for this agent."""
        self.ensure_one()
        provider = self._get_provider()
        
        if provider == "claude":
            return ClaudeLLMApiService(env=self.env)
        else:
            return LLMApiService(env=self.env, provider=provider)
    
    def _get_embedding_service(self):
        """Return an LLM service suitable for embedding requests."""
        self.ensure_one()
        provider = self._get_provider()
        
        if provider == "claude":
            return LLMApiService(env=self.env, provider="openai") # Claude has no embedding API; delegate to OpenAI.
        else:
            return LLMApiService(env=self.env, provider=provider)
    
    # -- base overrides ----------------------------------
    
    def _generate_response(self, prompt, chat_history=None, extra_system_context=""):
        self.ensure_one()
        
        _logger.debug("[AI Prompt] %s", prompt)
        
        system_messages = self._build_system_context(extra_system_context=extra_system_context)
        
        if rag_context := self._build_rag_context(prompt):
            system_messages.extend(rag_context)
        
        llm_response = self._get_llm_service().request_llm(
            self.llm_model,
            system_messages,
            [],
            inputs=(chat_history or []) + [{"role": "user", "content": prompt}],
            tools=self.topic_ids.tool_ids._get_ai_tools(),
            temperature=TEMPERATURE_MAP[self.response_style],
        )
        
        if rag_context:
            llm_response = self._get_llm_response_with_sources(llm_response)
        
        return llm_response
    
    def _build_rag_context(self, prompt):
        self.ensure_one()
        messages = []
        context = ""
        
        if self.sources_ids:
            embedding_model = self._get_embedding_model()
            
            response = self._get_embedding_service().get_embedding(
                input=prompt,
                dimensions=self.env['ai.embedding']._get_dimensions(),
                model=embedding_model,
            )
            if not response or "data" not in response:
                raise UserError(_("Failed to get embeddings for the prompt."))
            
            prompt_embedding = response['data'][0]['embedding']
            similar_embeddings = self.env['ai.embedding']._get_similar_chunks(
                query_embedding=prompt_embedding,
                sources=self.sources_ids,
                embedding_model=self._get_embedding_model(),
                top_n=5,
            )
            
            if similar_embeddings:
                embeddings_attachment_checksums = similar_embeddings.mapped('attachment_id.checksum')
                agent_sources = self.env['ai.agent.source'].search([
                    ('attachment_id.checksum', 'in', embeddings_attachment_checksums),
                    ('agent_id', '=', self.id),
                ])
                source_map = {source.attachment_id.checksum: source for source in agent_sources}
                
                for embedding in similar_embeddings:
                    checksum = embedding.attachment_id.checksum
                    agent_source = source_map[checksum]
                    context += (
                        f"(Source Chunk {agent_source.name})\n"
                        f" (attachment_id: {agent_source.attachment_id.id})\n"
                        f"{embedding.content}\n\n"
                    )
                
                final_context_message = f"##RAG context information:\n\n{context}"
                messages.append(final_context_message)
                messages.append(PREPROMPTS['context'])
        
        return messages
    