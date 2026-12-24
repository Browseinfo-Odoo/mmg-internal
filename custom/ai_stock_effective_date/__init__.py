# -*- coding: utf-8 -*-

from . import models
from . import wizard


def post_init_hook(env):
    for company in env['res.company'].search([]):
        env['journal.setup.effective'].sudo().create({
            'name': 'Default Effective Stock Journal',
            'company_id': company.id,
        })
    