# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.modules import get_module_path

DEFAULT_STYLES = {
    'web_background_image': False,
    'enterprise_color': '#714B67',
    'enterprise_action_color': '#017e84',
}

class CustomStyle(models.Model):
    _name = 'custom.style'
    _description = 'Custom Style'
    
    enterprise_color = fields.Char('Enterprise Color', default=DEFAULT_STYLES['enterprise_color'])
    enterprise_action_color = fields.Char('Enterprise Action Color', default=DEFAULT_STYLES['enterprise_action_color'])
    
    asset_id = fields.Many2one('ir.asset', 'Style Asset', readonly=True)
    

class CustomStylesWizard(models.TransientModel):
    _name = 'custom.styles.wizard'
    _description = 'Set Custom Styles Wizard'
    
    @api.model
    def _defaul_custom_style_id(self):
        style = self.env['custom.style'].search([], limit=1)
        if not style:
            style = self.env['custom.style'].sudo().create({})
        return style
    
    company_id = fields.Many2one('res.company', 'Company', readonly=True, required=True, default=lambda self: self.env.company)
    web_background_image = fields.Binary(related='company_id.web_background_image', string="Background Image", readonly=False)
    
    custom_style_id = fields.Many2one('custom.style', 'Custom Style', default=_defaul_custom_style_id, required=True)
    enterprise_color = fields.Char(related='custom_style_id.enterprise_color', readonly=False)
    enterprise_action_color = fields.Char(related='custom_style_id.enterprise_action_color', readonly=False)
    
    @api.onchange('company_id')
    def _onchange_company_id(self):
        self.web_background_image = self.company_id.web_background_image or DEFAULT_STYLES['web_background_image']
    
    @api.onchange('custom_style_id')
    def _onchange_custom_style_id(self):
        self.enterprise_color = self.custom_style_id.enterprise_color or DEFAULT_STYLES['enterprise_color']
        self.enterprise_action_color = self.custom_style_id.enterprise_action_color or DEFAULT_STYLES['enterprise_action_color']
    
    def btn_set_styles(self):
        self.ensure_one()
        
        style_file_name = f'custom_styles.scss'
        module_path = get_module_path('pj_base')
        
        sep = ('/' if '/' in module_path else '\\')
        styles_file_path = module_path + f"{sep}static{sep}src{sep}scss{sep}custom_styles{sep}{style_file_name}"
        
        styles_data = self._get_styles_data()
        with open(styles_file_path, 'w') as file :
            file.write(styles_data)
        
        asset_path = f'pj_base/static/src/scss/custom_styles/{style_file_name}'
        
        if not self.custom_style_id.asset_id:
            self.custom_style_id.asset_id = self.env['ir.asset'].sudo().create({
                'name': f'Dynamic Styles',
                'bundle': 'web._assets_primary_variables',
                'path': asset_path,
                'sequence': 1,
                'active': True,
            })
        else:
            self.env.registry.clear_cache('assets')
        
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
    
    def btn_set_default_styles(self):
        self.ensure_one()
        
        for field, value in DEFAULT_STYLES.items():
            self[field] = value
        
        return self.btn_set_styles()
    
    def _get_styles_data(self):
        self.ensure_one()
        return f"""
$o-enterprise-color: {self.enterprise_color};
$o-enterprise-action-color: {self.enterprise_action_color};
"""
    