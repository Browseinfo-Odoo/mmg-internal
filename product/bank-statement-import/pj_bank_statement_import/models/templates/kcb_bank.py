# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['xls'].append((_is_kcb_bank_statement, _parse_kcb_bank_statement))

def _is_kcb_bank_statement(journal, attachment, xls_data_file):
    try:
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        if sheet_1.cell_value(0, 0).strip() != 'Account Statement':
            return False
        
        if sheet_1.cell_value(4, 0).strip() != 'Account:':
            return False
        
        if sheet_1.cell_value(5, 0).strip() != 'Account Name:':
            return False
        
        if sheet_1.cell_value(6, 0).strip() != 'Available Balance:':
            return False
        
        if sheet_1.cell_value(7, 0).strip() != 'Period:':
            return False
        
        if sheet_1.cell_value(9, 0).strip() != 'Balance At Period End:':
            return False
        
        if sheet_1.cell_value(14, 0).strip() != 'Transaction Date':
            return False
        
        if sheet_1.cell_value(14, 1).strip() != 'Value Date':
            return False
        
        if sheet_1.cell_value(14, 2).strip() != 'Transaction Details':
            return False
        
        if sheet_1.cell_value(14, 3).strip() != 'Money Out':
            return False
        
        if sheet_1.cell_value(14, 4).strip() != 'Money In':
            return False
        
        if sheet_1.cell_value(14, 5).strip() != 'Ledger Balance':
            return False
        
        if sheet_1.cell_value(14, 6).strip() != 'Bank Reference Number':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_kcb_bank_statement verification")
        return False

def _parse_kcb_bank_statement(journal, attachment, xls_data_file):
    try:
        def clean_float(val):
            if val:
                return float(val.replace(',',''))
            else:
                return 0.0
        
        def clean_date(dt):
            dt = dt.strip()[:10]
            for dt_format in ('%d.%m.%Y', '%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%Y/%m/%d'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_("Date with unknown format!"))
        
        table_row = 15
        table_col = 0
        
        sheet_1 = xls_data_file.sheet_by_index(0)
        file_name = attachment.name
        
        currency_code = None
        available_balance = sheet_1.cell_value(6, 1)
        if available_balance:
            available_balance_split = available_balance.split(' ')
            if len(available_balance_split) > 1:
                currency_code = available_balance_split[0]
                journal._cr.execute("SELECT 1 FROM res_currency WHERE name ILIKE %s LIMIT 1", (currency_code,))
                if not journal._cr.fetchone():
                    currency_code = None            
        
        line_ids = []
        account_number = sheet_1.cell_value(4, 1).strip()
        
        statement_date = None
        period = sheet_1.cell_value(7, 1)
        if period:
            period_split = period.split(' - ')
            if len(period_split) > 1:
                period_start = period_split[0]
                statement_date = clean_date(period_start)
        
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': clean_float(sheet_1.cell_value(8, 1)),
                                'balance_end_real': clean_float(sheet_1.cell_value(9, 1)),
                                'transactions': line_ids,
                                'date': statement_date,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        while table_row < sheet_1.nrows:                
            tx_date = sheet_1.cell_value(table_row, table_col)
            
            if not tx_date:
                table_row += 1
                continue
            
            # value_date = sheet_1.cell_value(table_row, table_col+1)
            description = sheet_1.cell_value(table_row, table_col+2)
            money_out = clean_float(sheet_1.cell_value(table_row, table_col+3))
            money_in = clean_float(sheet_1.cell_value(table_row, table_col+4))
            # balance = clean_float(sheet_1.cell_value(table_row, table_col+5))
            transaction_ref = sheet_1.cell_value(table_row, table_col+6)
            
            date_ref = f"{transaction_ref} - {description}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction reference and details found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            tx_date_formated = clean_date(tx_date)
            amount = money_in + money_out # money_out comes negative
            
            if amount != 0.0:
                line_ids.append({
                    'payment_ref': date_ref,
                    'date': tx_date_formated,
                    'amount': amount,
                    'unique_import_id': date_ref,
                    'ref': transaction_ref,
                    'partner_id': None,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
            table_row += 1
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_kcb_bank_statement exception caught")
        return None
