# -*- coding: utf-8 -*-

from odoo import models, api, tools, _

from num2words import num2words


class Currency(models.Model):
    _inherit = "res.currency"
    
    def amount_to_text(self, amount):
        self.ensure_one()
        
        if self.name == 'INR':
            return self._inr_to_words(amount)
        else:
            return super().amount_to_text(amount)
    
    @api.model
    def _inr_to_words(self, amount):
        amount_str = f"{amount:.2f}"
        rupees_part, paise_part = amount_str.split(".")
        
        rupees = int(rupees_part)
        paise = int(paise_part)
        
        ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
                "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
        tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
        
        def num_to_words(n):
            if n < 20:
                return ones[n]
            elif n < 100:
                return tens[n // 10] + ("-" + ones[n % 10] if (n % 10 != 0) else "")
            elif n < 1000:
                return ones[n // 100] + " Hundred" + (" " + num_to_words(n % 100) if (n % 100 != 0) else "")
            return ""
        
        def convert_inr(n):
            if n == 0:
                return "Zero"
    
            parts = []
    
            crore = n // 10000000
            if crore:
                parts.append(num_to_words(crore) + " Crore")
                n %= 10000000
    
            lakh = n // 100000
            if lakh:
                parts.append(num_to_words(lakh) + " Lakh")
                n %= 100000
    
            thousand = n // 1000
            if thousand:
                parts.append(num_to_words(thousand) + " Thousand")
                n %= 1000
    
            if n > 0:
                parts.append(num_to_words(n))
    
            return " ".join(parts)
        
        rupees_words = convert_inr(rupees)
        
        if paise == 0:
            return f"Rupees {rupees_words}"
        else:
            paise_words = num_to_words(paise)
            return f"Rupees {rupees_words} Rupees and Paise {paise_words}"
        