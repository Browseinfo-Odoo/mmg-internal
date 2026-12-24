# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['xlsx'].append((_is_pesaflash_statement, _parse_pesaflash_statement))

def _is_pesaflash_statement(journal, attachment, xlsx_data_file):
    try:
        cells = xlsx_data_file._sheets[0]._cells
        
        if cells[(1,1)].value != 'Account Full Statement':
            return False
        
        if cells[(3,1)].value != 'Date':
            return False
        
        if cells[(3,2)].value != 'Description':
            return False
        
        if cells[(3,3)].value != 'Reference Number':
            return False
        
        if cells[(3,4)].value != 'Amount Debit':
            return False
        
        if cells[(3,5)].value != 'Amount Credit':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} _is_pesaflash_statement exception caught")
        return False

def _parse_pesaflash_statement(journal, attachment, xlsx_data_file):
    try:
        def clean_date(dt):
            return f"{dt[7:]}-{_en_locale_months_formats[dt[3:6]]}-{dt[:2]}"
            
        cells = xlsx_data_file._sheets[0]._cells
        file_name = attachment.name
        
        account_number = None
        account_data = cells[(2,1)].value
        if account_data:
            account_data_split = account_data.split(' Account No ')
            if len(account_data_split) == 2:
                account_number = account_data_split[1].strip()
        
        currency_code = None
        file_name = attachment.name
        
        table_row = 4 # table body first row
        table_col = 1 # table body first column
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': None,
                                'balance_end_real': None,
                                'transactions': line_ids,
                                'date': clean_date(cells[(4,1)].value),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        while (table_row, table_col) in cells:
            description = cells[(table_row, table_col+1)].value
            
            if not description:
                table_row += 1
                continue
            
            transaction_date = clean_date(cells[(table_row, table_col)].value)
            transaction_ref = cells[(table_row, table_col+2)].value
            debit = cells[(table_row, table_col+3)].value
            credit = cells[(table_row, table_col+4)].value
            
            if transaction_ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction reference {transaction_ref}, row {table_row}.'))
            else:
                consumed_refs.add(transaction_ref)
            
            line_ids.append({
                'payment_ref': description,
                'date': transaction_date,
                'amount': credit - debit,
                'unique_import_id': transaction_ref,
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
        _logger.exception(f"{attachment.name} _parse_pesaflash_statement exception caught")
        return None
