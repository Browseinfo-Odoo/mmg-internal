# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['xls'].append((_is_crdb_bank_statement, _parse_crdb_bank_statement))

def _is_crdb_bank_statement(journal, attachment, xls_data_file):
    try:
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        if sheet_1.cell_value(0, 0).strip() != 'Account Bank Statement':
            return False
        
        if sheet_1.cell_value(6, 0).strip() != 'Account:':
            return False
        
        if sheet_1.cell_value(7, 0).strip() != 'Available Balance:':
            return False
        
        if not sheet_1.cell_value(11, 0).startswith('Summary of Book Balance as at'):
            return False
        
        if sheet_1.cell_value(14, 0).strip() != 'Posting Date':
            return False
        
        if sheet_1.cell_value(14, 1).strip() != 'Details':
            return False
        
        if sheet_1.cell_value(14, 2).strip() != 'Value Date':
            return False
        
        if sheet_1.cell_value(14, 3).strip() != 'Debit':
            return False
        
        if sheet_1.cell_value(14, 4).strip() != 'Credit':
            return False
        
        if sheet_1.cell_value(14, 5).strip() != 'Book Balance':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_crdb_bank_statement verification")
        return False

def _parse_crdb_bank_statement(journal, attachment, xls_data_file):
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
        
        book_balance_date = sheet_1.cell_value(11, 0)
        date = clean_date(book_balance_date.split(' as at ')[1].replace(':', ''))
        
        book_balance_data = sheet_1.cell_value(11, 1)
        balance_end_real, currency_code = book_balance_data.split(' ')
        journal._cr.execute("SELECT 1 FROM res_currency WHERE name ILIKE %s LIMIT 1", (currency_code,))
        if not journal._cr.fetchone():
            currency_code = None
        
        line_ids = []
        account_number = sheet_1.cell_value(6, 1).strip()
        
        balance_start = clean_float(sheet_1.cell_value(15, 5)) + clean_float(sheet_1.cell_value(15, 3)) - clean_float(sheet_1.cell_value(15, 4))
        
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': clean_float(balance_end_real),
                                'transactions': line_ids,
                                'date': date,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        while table_row < sheet_1.nrows:
            tx_datetime = sheet_1.cell_value(table_row, table_col)
            
            if not tx_datetime:
                table_row += 1
                continue
            
            description = sheet_1.cell_value(table_row, table_col+1)
            # value_date = clean_date(sheet_1.cell_value(table_row, table_col+2))
            debit = clean_float(sheet_1.cell_value(table_row, table_col+3))
            credit = clean_float(sheet_1.cell_value(table_row, table_col+4))
            # balance = clean_float(sheet_1.cell_value(table_row, table_col+5))
            
            date_ref = f"{tx_datetime} - {description}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date-time and details found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            tx_date_formated = clean_date(tx_datetime)
            
            line_ids.append({
                'payment_ref': description,
                'date': tx_date_formated,
                'amount': credit - debit,
                'unique_import_id': date_ref,
                'ref': date_ref,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_crdb_bank_statement exception caught")
        return None
