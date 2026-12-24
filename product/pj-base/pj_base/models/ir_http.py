# -*- coding: utf-8 -*-

from odoo import models
from odoo.http import request


class Http(models.AbstractModel):
    _inherit = "ir.http"

    def session_info(self):
        """
        A boolean field to track if there is an image under web_background_image.
        Use this to set the background url or default to the odoo background.
        """
        result = super(Http, self).session_info()
        
        if request.env and request.env.uid and request.env.user._is_internal():
            for company in request.env.user.company_ids:
                result['user_companies']['allowed_companies'][company.id].update({
                    'has_web_background_image': bool(company.web_background_image),
                })
            user = request.env.user
            result['restrict_delete'] = not user.has_group('pj_base.group_allow_delete')
            result['restrict_duplicate'] = not user.has_group('pj_base.group_allow_duplicate')
            result['restrict_export'] = not user.has_group('pj_base.group_allow_export')

        return result
    