# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['xlsx'].append((_is_stanbic_statement, _parse_stanbic_statement))
    templates_data['csv'].append((_is_stanbic_csv_statement, _parse_stanbic_csv_statement))
    
def _is_stanbic_statement(journal, attachment, xlsx_data_file):
    try:
        cells = xlsx_data_file._sheets[0]._cells
        
        if cells[(1,1)].value != 'Transactions Report':
            return False
        
        if cells[(2,1)].value != 'Account Name:':
            return False
        
        if cells[(3,1)].value != 'Account No:':
            return False
        
        if cells[(4,1)].value != 'BIC (SWIFT):':
            return False
        
        if cells[(5,1)].value != 'Bank Name:':
            return False
        
        if cells[(6,1)].value != 'Sort Code:':
            return False
        
        if cells[(7,1)].value != 'Currency:':
            return False
        
        if cells[(11,1)].value != 'Range To:':
            return False
        
        if cells[(12,1)].value != 'Date':
            return False
        
        if cells[(12,2)].value != 'Description':
            return False
        
        if cells[(12,3)].value != 'Value Date':
            return False
        
        if cells[(12,4)].value != 'Debit':
            return False
        
        if cells[(12,5)].value != 'Credit':
            return False
        
        if cells[(12,6)].value != 'Account owner reference':
            return False
        
        if cells[(12,7)].value != 'Type':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} _is_stanbic_statement exception caught")
        return False

def _parse_stanbic_statement(journal, attachment, xlsx_data_file):
    try:
        def clean_date(dt):
            dt = dt[:10]
            for dt_format in ('%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%Y/%m/%d'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_("Date with unknown format!"))
        
        ptn_cache = {}
        def get_partner_details(other_info):
            if other_info:
                other_party_info_split = other_info.split(' - ')
                if len(other_party_info_split) == 2:
                    partner_account = other_party_info_split[0]
                    partner_name = other_party_info_split[1]
                    
                    if partner_name in ptn_cache:
                        return (ptn_cache[partner_name], partner_account)
                    
                    journal._cr.execute("SELECT id FROM res_partner WHERE name ILIKE %s AND (company_id IS NULL OR company_id = %s)", (partner_name, journal.company_id.id))
                    ptn_tlp = journal._cr.fetchone()
                    if ptn_tlp and ptn_tlp[0]:
                        ptn_cache[partner_name] = ptn_tlp[0]
                        return (ptn_cache[partner_name], partner_account)
                    else:
                        ptn_cache[partner_name] = False
                        return (False, partner_account)
            
            return (False, False)
        
        cells = xlsx_data_file._sheets[0]._cells
        file_name = attachment.name
        
        account_number = None
        account_numb_bic = cells[(3,2)].value
        if account_numb_bic:
            account_numb_bic_split = account_numb_bic.split(' - ')
            if len(account_numb_bic_split) == 2:
                account_number = account_numb_bic_split[0]
        
        currency_code = None
        currency_code_name = cells[(7,2)].value
        if currency_code_name:
            currency_code_name_split = currency_code_name.split(' - ')
            if len(currency_code_name_split) == 2:
                currency_code = currency_code_name_split[0]
                journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
                currency_tpl = journal._cr.fetchone()
                if not currency_tpl:
                    currency_code = None
        
        file_name = attachment.name
        
        table_row = 13 # table body first row
        table_column = 1 # table body first column
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': None,
                                'balance_end_real': None,
                                'transactions': line_ids,
                                'date': cells[(11,2)].value.date(),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        while (table_row, table_column) in cells:
            transaction_datetime = cells[(table_row, table_column)].value
            
            if not transaction_datetime:
                table_row += 1
                continue
            
            extra_col = 0
            
            description = cells[(table_row, table_column+1+extra_col)].value
            # value_date = clean_date(cells[(table_row, table_column+2)].value)
            
            try:
                debit = float(cells[(table_row, table_column+3+extra_col)].value)
            except KeyError:
                debit = 0.0
            except TypeError:
                extra_col += 1
                description += cells[(table_row, table_column+1+extra_col)].value
                try:
                    debit = float(cells[(table_row, table_column+3+extra_col)].value)
                except KeyError:
                    debit = 0.0
            try:
                credit = float(cells[(table_row, table_column+4+extra_col)].value)
            except KeyError:
                credit = 0.0
            
            # account_owner_ref = cells[(table_row, table_column+5+extra_col)].value
            # transaction_type = cells[(table_row, table_column+6+extra_col)].value
            
            ref = f'{transaction_datetime} - {description}'
            
            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction description [{description}] and datetime [{transaction_datetime}], row {table_row}.'))
            else:
                consumed_refs.add(ref)
            
            line_ids.append({
                'payment_ref': description,
                'date': transaction_datetime.date(),
                'amount': credit + debit,  # debit comes negative
                'unique_import_id': ref,
                'ref': ref,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1
            
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_stanbic_statement exception caught")
        return None
    
def _is_stanbic_csv_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        
        if csv_reader_list[0][0] != 'Transactions Report':
            return False
        
        if csv_reader_list[1][0] != 'Account Name:':
            return False
        
        if csv_reader_list[2][0] != 'Account No:':
            return False
        
        if csv_reader_list[3][0] != 'BIC (SWIFT):':
            return False
        
        if csv_reader_list[4][0] != 'Bank Name:':
            return False
        
        if csv_reader_list[5][0] != 'Sort Code:':
            return False
        
        if csv_reader_list[6][0] != 'Currency:':
            return False
        
        if csv_reader_list[10][0] != 'Range To:':
            return False
        
        if csv_reader_list[11][0] != 'Date':
            return False
        
        if csv_reader_list[11][1] != 'Description':
            return False
        
        if csv_reader_list[11][2] != 'Value Date':
            return False
        
        if csv_reader_list[11][3] != 'Debit':
            return False
        
        if csv_reader_list[11][4] != 'Credit':
            return False
        
        if csv_reader_list[11][5] != 'Account owner reference':
            return False
        
        if csv_reader_list[11][6] != 'Type':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_stanbic_csv_statement verification")
        return False

def _parse_stanbic_csv_statement(journal, attachment, csv_data_file):
    try:
        def clean_date(dt):
            dt = dt[:10]
            for dt_format in ('%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%Y/%m/%d'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_("Date with unknown format!"))
        
        ptn_cache = {}
        def get_partner_details(other_info):
            if other_info:
                other_party_info_split = other_info.split(' - ')
                if len(other_party_info_split) == 2:
                    partner_account = other_party_info_split[0]
                    partner_name = other_party_info_split[1]
                    
                    if partner_name in ptn_cache:
                        return (ptn_cache[partner_name], partner_account)
                    
                    journal._cr.execute("SELECT id FROM res_partner WHERE name ILIKE %s AND (company_id IS NULL OR company_id = %s)", (partner_name, journal.company_id.id))
                    ptn_tlp = journal._cr.fetchone()
                    if ptn_tlp and ptn_tlp[0]:
                        ptn_cache[partner_name] = ptn_tlp[0]
                        return (ptn_cache[partner_name], partner_account)
                    else:
                        ptn_cache[partner_name] = False
                        return (False, partner_account)
            
            return (False, False)
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        file_name = attachment.name
        
        account_number = None
        account_numb_bic = csv_reader_list[2][1]
        if account_numb_bic:
            account_numb_bic_split = account_numb_bic.split(' - ')
            if len(account_numb_bic_split) == 2:
                account_number = account_numb_bic_split[0]
        
        currency_code = None
        currency_code_name = csv_reader_list[6][1]
        if currency_code_name:
            currency_code_name_split = currency_code_name.split(' - ')
            if len(currency_code_name_split) == 2:
                currency_code = currency_code_name_split[0]
                journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
                currency_tpl = journal._cr.fetchone()
                if not currency_tpl:
                    currency_code = None
        
        file_name = attachment.name
        
        table_row = 12 # table body first row
        table_column = 0 # table body first column
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': None,
                                'balance_end_real': None,
                                'transactions': line_ids,
                                'date': clean_date(csv_reader_list[10][1]),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_reader_list[table_row:], start=table_row+1):
            transaction_datetime = data_row[table_column]
            
            if not transaction_datetime:
                table_row += 1
                continue
            
            description = data_row[table_column+1]
            # value_date = data_row[table_column+2]
            
            debit = float(data_row[table_column+3] or 0.0)
            credit = float(data_row[table_column+4] or 0.0)
            
            # account_owner_ref = data_row[table_column+5]
            # transaction_type = data_row[table_column+6]
            
            ref = f'{transaction_datetime} - {description}'
            
            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction description [{description}] and datetime [{transaction_datetime}], row {idx}.'))
            else:
                consumed_refs.add(ref)
            
            line_ids.append({
                'payment_ref': description,
                'date': clean_date(transaction_datetime),
                'amount': credit + debit,  # debit comes negative
                'unique_import_id': ref,
                'ref': ref,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1
            
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_stanbic_csv_statement exception caught")
        return None
