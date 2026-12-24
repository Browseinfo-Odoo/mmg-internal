# -*- coding: utf-8 -*-

from . import afrasia_bank
from . import airtel
from . import bank_of_kigali
from . import crdb_bank
from . import eazypay
from . import equity_bank
from . import generic_statement
from . import guaranty_trust_bank
from . import inm_bank
from . import kcb_bank
from . import mpesa
from . import mtn
from . import orabank
from . import orange
from . import pesaflash
from . import stanbic_bank
from . import standard_chartered

import sys
import types
import logging
from io import BytesIO, StringIO
from openpyxl import load_workbook
from bs4 import BeautifulSoup
import xlrd

# ------------------ Shared Namespaces ------------------

from odoo import _
from odoo.exceptions import UserError
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT

from datetime import datetime
import csv
import os
import re

_logger = logging.getLogger(__name__)
_en_locale_months_formats = {'Jan': '01', 'Feb': '02', 'Mar': '03', 'Apr': '04', 'May': '05', 'Jun': '06', 'Jul': '07', 'Aug': '08', 'Sep': '09', 'Oct': '10', 'Nov': '11', 'Dec': '12'}

# ------------------ ----------------- ------------------

_SHARED_NAMESPACES = {'_': _, 'UserError': UserError, 'DEFAULT_SERVER_DATE_FORMAT': DEFAULT_SERVER_DATE_FORMAT, 'datetime': datetime, 'csv': csv, 'os': os, 're': re, '_logger': _logger, '_en_locale_months_formats': _en_locale_months_formats}

_TEMPLATES_DATA = {
    'xlsx': [],
    'xls': [],
    'csv': [],
    'html': [],
}

for module in list(vars().values()):
    if isinstance(module, types.ModuleType) and hasattr(module, "get_statement_templates"):
        getattr(module, 'get_statement_templates')(_TEMPLATES_DATA)
        for shared_name, shared_value in _SHARED_NAMESPACES.items():
            setattr(module, shared_name, shared_value)

def parse_know_statement_template(journal, attachment):
    file_name = attachment.name
    file_type = None
    
    if file_name.endswith('.xlsx'):
        file_stream = __get_xlsx_file(attachment.raw)
        if file_stream:
            file_type = 'xlsx'
        
        else: # badly formated xlsx, should be a xls instead
            file_stream = __get_xls_file(attachment.raw)
            if file_stream:
                file_type = 'xls'
        
    elif file_name.endswith('.xls'):
        file_stream = __get_xls_file(attachment.raw)
        if file_stream:
            file_type = 'xls'
            
        else: # fake xls file
            file_stream = __get_html_file(attachment.raw)
            if file_stream:
                file_type = 'html'
    
    elif file_name.endswith('.csv'):
        file_stream = __get_csv_file(attachment.raw)
        if file_stream:
            file_type = 'csv'
    
    if file_type:
        for validation_func, computation_func in _TEMPLATES_DATA[file_type]:
            valid_file = None
            try:
                valid_file = validation_func(journal, attachment, file_stream)
            except Exception as e:
                _logger.exception(f"{validation_func}")
                continue
            if valid_file:
                computed_statement = computation_func(journal, attachment, file_stream)
                if computed_statement: return computed_statement
    
def __get_xlsx_file(data_file):
    try:
        return load_workbook(BytesIO(data_file))
    except:
        _logger.exception("")
        return None

def __get_generic_xlsx_file(data_file):
    try:
        return load_workbook(BytesIO(data_file), data_only=True)
    except:
        _logger.exception("")
        return None

def __get_xls_file(data_file):
    try:
        return xlrd.open_workbook(file_contents=data_file)
    except:
        _logger.exception("")
        return None

def __get_csv_file(data_file):
    try:
        return StringIO(data_file.decode("utf-8", 'ignore'))
    except:
        _logger.exception("")
        return None

def __get_html_file(data_file):
    try:
        return BeautifulSoup(data_file, 'html.parser')
    except:
        _logger.exception("")
        return None
