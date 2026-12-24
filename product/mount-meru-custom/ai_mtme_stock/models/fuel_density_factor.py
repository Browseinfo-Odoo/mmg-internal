# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.tools import index_exists

import math


class FuelDensityFactor59(models.Model):
    _name = "fuel.density.factor.59"
    _description = "Fuel Density Factor 59B"
    _order = 'temperature, density'
    
    temperature = fields.Float('Temperature (C)', digits=(16, 1), required=True)
    density = fields.Float('Density', digits=(16, 3), required=True)
    index = fields.Float('Index', digits=(16, 4), required=True)
    
    def _auto_init(self):
        super()._auto_init()
        
        if not index_exists(self.env.cr, 'fuel_density_factor_59_idx'):
            self.env.cr.execute("""
                CREATE INDEX fuel_density_factor_59_idx ON fuel_density_factor_59(temperature, density);    
            """)
    
    @api.model
    def calc_correction_factor(self, temperature, density):
        if not temperature or not density:
            return 0.0
        
        density_rounded = round(density, 3)
        temp_floor = math.floor(temperature / 0.5) * 0.5
        temp_ceil = round(temp_floor + 0.5, 10)
        
        self.env.cr.execute("SELECT index FROM fuel_density_factor_60 WHERE density=%s AND temperature IN (%s, %s) ORDER BY temperature;", (density_rounded, temp_floor, temp_ceil))
        factors = [f[0] for f in self.env.cr.fetchall()]
        
        if len(factors) == 2:
            factor_low = factors[0]
            factor_high = factors[1]
        elif len(factors) == 1:
            factor_low = factor_high = factors[0]
        else:
            return 0.0
        
        corrected_factor = factor_low + (temperature - temp_floor) * (factor_high - factor_low) / 0.5
        return round(corrected_factor, 4)
    
    @api.model
    def _import_fuel_density_factor(self):
        self._cr.execute('SELECT 1 FROM fuel_density_factor_59 LIMIT 1;')
        if not self._cr.fetchone():
            from odoo.tools import file_open
            with file_open("ai_mtme_stock/static/src/xlsx/VCF calculator.xlsx", 'rb') as vcf_calc_file:
                self.__import_vcf_calc_file(vcf_calc_file.read())
    
    def __import_vcf_calc_file(self, file_bytes_data):
        from openpyxl import load_workbook
        from io import BytesIO
        
        report_file = BytesIO(file_bytes_data)
        workbook = load_workbook(filename=report_file, data_only=True)
        
        factor59b_sheet = workbook._sheets[1]
        factor59b_vals = []
        for temp_idx in range(4, 125):
            temperature = factor59b_sheet._cells[(3, temp_idx)].value
            for dens_idx in range(5, 416):
                density = factor59b_sheet._cells[(dens_idx, 3)].value
                density_index = factor59b_sheet._cells[(dens_idx, temp_idx)].value
                factor59b_vals.append({
                    'temperature': temperature,
                    'density': density,
                    'index': density_index,
                })
        self.sudo().create(factor59b_vals)
    
    def __round_down_float(self, val, round_dec_cases=2):
        if val:
            exponent = (10 ** round_dec_cases)
            return int(val * exponent) / exponent
        else:
            return 0.0
    

class FuelDensityFactor60(models.Model):
    _name = "fuel.density.factor.60"
    _description = "Fuel Density Factor 60B"
    _order = 'temperature, density'
    
    temperature = fields.Float('Temperature (C)', digits=(16, 1), required=True)
    density = fields.Float('Density', digits=(16, 3), required=True)
    index = fields.Float('Index', digits=(16, 4), required=True)
    
    def _auto_init(self):
        super()._auto_init()
        
        if not index_exists(self.env.cr, 'fuel_density_factor_60_idx'):
            self.env.cr.execute("""
                CREATE INDEX fuel_density_factor_60_idx ON fuel_density_factor_60(temperature, density);    
            """)
    
    @api.model
    def _import_fuel_density_factor(self):
        self._cr.execute('SELECT 1 FROM fuel_density_factor_60 LIMIT 1;')
        if not self._cr.fetchone():
            from odoo.tools import file_open
            with file_open("ai_mtme_stock/static/src/xlsx/60B table with 4 Decimal Value (Odoo).xlsx", 'rb') as vcf_calc_file:
                self.__import_vcf_calc_file(vcf_calc_file.read())
    
    def __import_vcf_calc_file(self, file_bytes_data):
        from openpyxl import load_workbook
        from io import BytesIO
        
        report_file = BytesIO(file_bytes_data)
        workbook = load_workbook(filename=report_file, data_only=True)
        
        factor60b_sheet = workbook._sheets[1]
        factor60b_vals = []
        for temp_idx in range(4, 125):
            temperature = factor60b_sheet._cells[(3, temp_idx)].value
            for dens_idx in range(5, 416):
                density = factor60b_sheet._cells[(dens_idx, 3)].value
                density_index = factor60b_sheet._cells[(dens_idx, temp_idx)].value
                factor60b_vals.append({
                    'temperature': temperature,
                    'density': density,
                    'index': density_index,
                })
        self.sudo().create(factor60b_vals)
    