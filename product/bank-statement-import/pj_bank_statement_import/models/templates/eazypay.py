# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['xls'] += [
        (_is_eazypay_xls_statement, _parse_eazypay_xls_statement),
        (_is_eazypay_xls_1_statement, _parse_eazypay_xls_1_statement),
    ]

def _is_eazypay_xls_statement(journal, attachment, xls_data_file):
    try:
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        if sheet_1.cell_value(1, 1).strip().upper() != 'ACCOUNT STATEMENT':
            return False
        
        if not sheet_1.cell_value(4, 10).strip().upper().startswith('ACCOUNT NUMBER :'):
            return False
        
        if not sheet_1.cell_value(5, 10).strip().upper().startswith('FROM DATE :'):
            return False
        
        if not sheet_1.cell_value(7, 10).strip().upper().startswith('TOTAL SEARCH RESULTS:'):
            return False
        
        if sheet_1.cell_value(8, 2).strip().upper() != 'TRANSACTION DATE':
            return False
        
        if sheet_1.cell_value(8, 3).strip().upper() != 'VALUE DATE':
            return False
        
        if sheet_1.cell_value(8, 4).strip().upper() != 'NARRATIVE':
            return False
        
        if sheet_1.cell_value(8, 5).strip().upper() != 'TRANSACTION REFERENCE':
            return False
        
        if sheet_1.cell_value(8, 6).strip().upper() != 'DEBIT':
            return False
        
        if sheet_1.cell_value(8, 7).strip().upper() != 'CREDIT':
            return False
        
        if sheet_1.cell_value(8, 8).strip().upper() != 'CUSTOMER REFERENCE':
            return False
        
        if sheet_1.cell_value(8, 9).strip().upper() != 'RUNNING BALANCE':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_eazypay_xls_statement verification")
        return False

def _parse_eazypay_xls_statement(journal, attachment, xls_data_file):
    try:
        def clean_date(dt):
            dt = dt[:10]
            for dt_format in ('%d-%m-%Y', '%d/%m/%Y', '%Y-%m-%d', '%Y/%m/%d'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_("Date with unknown format!"))
        
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        table_row = 9 # table body first row
        table_column = 2 # table body first column
        
        file_name = attachment.name
        
        account_currency = sheet_1.cell_value(4, 10)
        account_number = account_currency[account_currency.find(':')+1 : account_currency.find('(')].strip()
        currency_code = account_currency[account_currency.find('(')+1 : account_currency.find(')')].strip().upper()
        date_to = clean_date(sheet_1.cell_value(5, 10).split(' To ')[1])
        
        journal._cr.execute("SELECT 1 FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        currency_tpl = journal._cr.fetchone()
        if not currency_tpl:
            currency_code = None
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': None,
                                'balance_end_real': None,
                                'transactions': line_ids,
                                'date': date_to,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        last_body_row = table_row - 1
        
        while table_row < sheet_1.nrows:
            tx_date = sheet_1.cell_value(table_row, table_column)
            
            if not tx_date:
                table_row += 1
                continue
            
            last_body_row = table_row
            
            #value_date = sheet_1.cell_value(table_row, table_column+1)
            description = sheet_1.cell_value(table_row, table_column+2).strip()
            transc_ref = sheet_1.cell_value(table_row, table_column+3).strip()
            debit = float(sheet_1.cell_value(table_row, table_column+4).replace(',','') or 0.0)
            credit = float(sheet_1.cell_value(table_row, table_column+5).replace(',','') or 0.0)
            cust_ref = sheet_1.cell_value(table_row, table_column+6).strip()
            balance = float(sheet_1.cell_value(table_row, table_column+7).replace(',','') or 0.0)
            
            date_ref = f"{tx_date}/{transc_ref}/{balance}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row+1} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            line_ids.append({
                'payment_ref': f"{description} - {transc_ref} - {cust_ref}",
                'date': clean_date(tx_date),
                'amount': credit - debit,
                'unique_import_id': date_ref,
                'ref': transc_ref,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1
        
        balance_start = float(sheet_1.cell_value(last_body_row+5, table_column+2).replace(',','') or 0.0)
        balance_end_real = float(sheet_1.cell_value(last_body_row+5, table_column+5).replace(',','') or 0.0)
        
        bank_statements_data.update({
            'balance_start': balance_start,
            'balance_end_real': balance_end_real,
        })
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_eazypay_xls_statement exception caught")
        return None

def _is_eazypay_xls_1_statement(journal, attachment, xls_data_file):
    try:
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        if sheet_1.cell_value(1, 1).strip().upper() != 'ACCOUNT STATEMENT':
            return False
        
        if not sheet_1.cell_value(4, 9).strip().upper().startswith('ACCOUNT NUMBER :'):
            return False
        
        if not sheet_1.cell_value(5, 9).strip().upper().startswith('FROM DATE :'):
            return False
        
        if not sheet_1.cell_value(7, 9).strip().upper().startswith('TOTAL SEARCH RESULTS:'):
            return False
        
        if sheet_1.cell_value(8, 2).strip().upper() != 'TRANSACTION DATE':
            return False
        
        if sheet_1.cell_value(8, 3).strip().upper() != 'VALUE DATE':
            return False
        
        if sheet_1.cell_value(8, 4).strip().upper() != 'NARRATIVE':
            return False
        
        if sheet_1.cell_value(8, 5).strip().upper() != 'TRANSACTION REFERENCE':
            return False
        
        if sheet_1.cell_value(8, 6).strip().upper() != 'DEBIT':
            return False
        
        if sheet_1.cell_value(8, 7).strip().upper() != 'CREDIT':
            return False
        
        if sheet_1.cell_value(8, 8).strip().upper() != 'RUNNING BALANCE':
            return False
        
        if sheet_1.cell_value(8, 9).strip().upper() != 'CHEQUE NUMBER':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_eazypay_xls_1_statement verification")
        return False

def _parse_eazypay_xls_1_statement(journal, attachment, xls_data_file):
    try:
        def clean_date(dt):
            dt = dt[:10]
            for dt_format in ('%d-%m-%Y', '%d/%m/%Y', '%Y-%m-%d', '%Y/%m/%d'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_("Date with unknown format!"))
        
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        table_row = 9 # table body first row
        table_column = 2 # table body first column
        
        file_name = attachment.name
        
        account_currency = sheet_1.cell_value(4, 9)
        account_number = account_currency[account_currency.find(':')+1 : account_currency.find('(')].strip()
        currency_code = account_currency[account_currency.find('(')+1 : account_currency.find(')')].strip().upper()
        date_to = clean_date(sheet_1.cell_value(5, 9).split(' To ')[1])
        
        journal._cr.execute("SELECT 1 FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        currency_tpl = journal._cr.fetchone()
        if not currency_tpl:
            currency_code = None
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': None,
                                'balance_end_real': None,
                                'transactions': line_ids,
                                'date': date_to,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        last_body_row = table_row - 1
        
        while table_row < sheet_1.nrows:
            tx_date = sheet_1.cell_value(table_row, table_column)
            
            if not tx_date:
                table_row += 1
                continue
            
            last_body_row = table_row
            
            #value_date = sheet_1.cell_value(table_row, table_column+1)
            description = sheet_1.cell_value(table_row, table_column+2).strip()
            transc_ref = sheet_1.cell_value(table_row, table_column+3).strip()
            debit = float(sheet_1.cell_value(table_row, table_column+4).replace(',','') or 0.0)
            credit = float(sheet_1.cell_value(table_row, table_column+5).replace(',','') or 0.0)
            balance = float(sheet_1.cell_value(table_row, table_column+6).replace(',','') or 0.0)
            cust_ref = sheet_1.cell_value(table_row, table_column+7).strip()
            
            date_ref = f"{tx_date}/{transc_ref}/{balance}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row+1} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            line_ids.append({
                'payment_ref': f"{description} - {transc_ref} - {cust_ref}",
                'date': clean_date(tx_date),
                'amount': credit - debit,
                'unique_import_id': date_ref,
                'ref': transc_ref,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1
        
        balance_start = float(sheet_1.cell_value(last_body_row+5, table_column+2).replace(',','') or 0.0)
        balance_end_real = float(sheet_1.cell_value(last_body_row+5, table_column+5).replace(',','') or 0.0)
        
        bank_statements_data.update({
            'balance_start': balance_start,
            'balance_end_real': balance_end_real,
        })
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_eazypay_xls_1_statement exception caught")
        return None
    
