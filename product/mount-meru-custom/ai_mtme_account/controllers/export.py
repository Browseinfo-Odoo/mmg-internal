# -*- coding: utf-8 -*-

from odoo.addons.web.controllers.export import Export as BaseExport


class ExtendedExport(BaseExport):

    def get_fields(self, model, domain=[], **kwargs):
        return super().get_fields(model, domain, **kwargs)
    