# -*- coding: utf-8 -*-

from odoo import api, models, _
from odoo.exceptions import ValidationError
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as ODTF, DEFAULT_SERVER_DATE_FORMAT as ODF
from odoo.addons.zm_cis.models.cis_vsdc_constants import ZAMBIA_TIMEZONE, VSDC_DATETIME_FORMAT

from typing import Optional
from datetime import datetime, date
import pytz
from curl_cffi import requests
import random
import logging

_logger = logging.getLogger(__name__)


class ZmCisCron(models.AbstractModel):
    _inherit = 'zm.cis.cron'
    
    def _get_supplier(self, company, purchase_data):
        supplier = None
        
        spplrTpin = purchase_data.get('spplrTpin')
        if spplrTpin:
            self._cr.execute("""
                                SELECT id
                                FROM res_partner
                                WHERE vat = %s
                                  AND (company_id = %s OR company_id IS NULL)
                                ORDER BY company_id NULLS LAST
                                LIMIT 1
                             """, (spplrTpin, company.id))
            supplier_tpl = self._cr.fetchone()
            if supplier_tpl and supplier_tpl[0]:
                supplier = self.env['res.partner'].browse(supplier_tpl[0])
        
        #=======================================================================
        # spplrNm = purchase_data.get('spplrNm')
        # if spplrNm and not supplier:
        #     self._cr.execute("""
        #                         SELECT id
        #                         FROM res_partner
        #                         WHERE (%s ~* name OR name ~* %s)
        #                           AND (company_id = %s OR company_id IS NULL)
        #                           AND COALESCE(vat, '') = ''
        #                         ORDER BY company_id NULLS LAST
        #                      """, (spplrNm, spplrNm, company.id))
        #     supplier_tpl = self._cr.fetchone()
        #     if supplier_tpl and supplier_tpl[0]:
        #         supplier = self.env['res.partner'].browse(supplier_tpl[0])
        #=======================================================================
        
        spplrNm = purchase_data.get('spplrNm')  # This is a replacement from the above
        if spplrNm and not supplier:
            self._cr.execute("""
                                SELECT id
                                FROM res_partner
                                WHERE (name ILIKE %s)
                                  AND (company_id = %s OR company_id IS NULL)
                                  AND COALESCE(vat, '') = ''
                                ORDER BY company_id NULLS LAST
                             """, (spplrNm, company.id))
            supplier_tpl = self._cr.fetchone()
            if supplier_tpl and supplier_tpl[0]:
                supplier = self.env['res.partner'].browse(supplier_tpl[0])
        
        if supplier: # found! update...   For MM, do not update the supplier name
            update_vals = {}
            if spplrTpin and supplier.vat != spplrTpin:
                update_vals['vat'] = spplrTpin
            #===================================================================
            # if spplrNm and supplier.name != spplrNm:
            #     update_vals['name'] = spplrNm
            #===================================================================
            if not supplier.supplier_rank:
                update_vals['supplier_rank'] = 1
            if update_vals:
                supplier.write(update_vals)
            return supplier, False
        
        else: # not found! creating...
            new_supplier = self.env['res.partner'].create({
                'name': spplrNm or '--Unknown--',
                'vat': spplrTpin,
                'supplier_rank': 1,
                'company_id': company.id,
                'company_type': 'company',
            })
            return new_supplier, True
    