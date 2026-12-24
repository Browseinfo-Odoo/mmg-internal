# -*- coding: utf-8 -*-

from functools import partial

from odoo import models
from odoo.tools import formatLang


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    def formatted_price(self):
        """
        Return unit price in decimal accuracy formatted
        """
        self.ensure_one()
        format_price = partial(
            formatLang, self.env, digits=self.order_id.currency_id.decimal_places
        )
        price = self.price_unit
        return format_price(price)
