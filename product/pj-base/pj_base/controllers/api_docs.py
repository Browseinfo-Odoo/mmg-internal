# -*- coding: utf-8 -*-

from odoo.http import Controller, request, route, content_disposition
from odoo.modules import get_module_path

import os


class ApiDocsController(Controller):
    
    @route(["/api-docs-yaml/<path:yaml_path>"], methods=["GET"], type="http", auth="public")
    def get_api_docs_yaml(self, yaml_path):
        if not yaml_path or not yaml_path.endswith('.yaml'):
            return Response("Incorrect YAML path!", status=400)
        
        yaml_path_divided = yaml_path.split('/')
        
        if len(yaml_path_divided) < 2:
            return Response("Incorrect YAML path!", status=400)
        
        module_name = yaml_path_divided[0]
        module_path = get_module_path(module_name)
        yaml_path = os.path.join(module_path, '/'.join(yaml_path_divided[1:]))
        
        if not os.path.exists(yaml_path):
            return Response("Incorrect YAML path!", status=400)
        
        with open(yaml_path, 'rb') as f:
            yaml_content = f.read()
            
        return request.make_response(
            yaml_content,
            headers=[
                ('Content-Type', 'application/yaml'),
                ('Content-Disposition', content_disposition(yaml_path_divided[-1]))
            ]
        )
    