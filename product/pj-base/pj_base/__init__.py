# -*- coding: utf-8 -*-

from . import models
from . import wizard
from . import controllers

def post_init_hook(env):
    #env["res.company"].search([])._prepare_theme_style()
    pass