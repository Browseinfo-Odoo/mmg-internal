# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['csv'].append((_is_mpesa_csv_statement, _parse_mpesa_csv_statement))
    templates_data['xlsx'].append((_is_mpesa_xlsx_statement, _parse_mpesa_xlsx_statement))

def _is_mpesa_csv_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
                    
        if csv_reader_list[0][0] != 'Account Holder:':
            return False
        
        if csv_reader_list[1][0] != 'Short Code:':
            return False
        
        if csv_reader_list[2][0] != 'Account:':
            return False
        
        if csv_reader_list[3][0] != 'Time Period:':
            return False
        
        if csv_reader_list[3][1] != 'From':
            return False
        
        if csv_reader_list[3][3] != 'To':
            return False
        
        if csv_reader_list[4][0] != 'Operator:':
            return False
        
        if csv_reader_list[5][0] != 'Opening Balance:':
            return False
        
        if csv_reader_list[5][2] != 'Closing Balance:':
            return False
        
        if csv_reader_list[6][0] != 'Receipt No.':
            return False
        
        if csv_reader_list[6][1] != 'Completion Time':
            return False
        
        if csv_reader_list[6][2] != 'Initiation Time':
            return False
        
        if csv_reader_list[6][3] != 'Details':
            return False
        
        if csv_reader_list[6][4] != 'Transaction Status':
            return False
        
        if csv_reader_list[6][5] != 'Paid In':
            return False
        
        if csv_reader_list[6][6] != 'Withdrawn':
            return False
        
        if csv_reader_list[6][7] != 'Balance':
            return False
        
        if csv_reader_list[6][8] != 'Balance Confirmed':
            return False
        
        if csv_reader_list[6][9] != 'Reason Type':
            return False
        
        if csv_reader_list[6][10] != 'Other Party Info':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_mpesa_csv_statement verification")
        return False

def _parse_mpesa_csv_statement(journal, attachment, csv_data_file):
    try:
        def clean_float(numb):
            if numb:
                return float(numb.replace(',',''))
            else:
                return 0.0
        
        def clean_date(dt):
            dt = dt[:10]
            for dt_format in ('%d-%m-%Y', '%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d'):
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
        csv_file_data = list(csv_reader)
                    
        account_number = None
        currency_code = None
        file_name = attachment.name
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': clean_float(csv_file_data[5][1]),
                                'balance_end_real': clean_float(csv_file_data[5][3]),
                                'transactions': line_ids,
                                'date': clean_date(csv_file_data[3][4] or csv_file_data[4][5]),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_file_data[7:], start=1):
            transaction_id = data_row[0]
            completion_time = clean_date(data_row[1])
            # initiation_time = clean_date(data_row[2])
            details = data_row[3]
            transaction_status = data_row[4]
            paid_in = clean_float(data_row[5])
            withdrawn = clean_float(data_row[6])
            # balance = clean_float(data_row[7])
            # balance_confirmed = data_row[8]
            # reason_type = data_row[9]
            other_info = data_row[10]
            
            if transaction_status != 'Completed':
                continue
            
            ref = f'{transaction_id} - {details}'
            
            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{transaction_id}] and details [{details}], row {idx}.'))
            else:
                consumed_refs.add(ref)
            
            partner_id, ptn_account_number = get_partner_details(other_info)
            
            line_ids.append({
                'payment_ref': ref,
                'date': completion_time,
                'amount': paid_in + withdrawn,  # withdrawn comes negative
                'unique_import_id': ref,
                'ref': transaction_id,
                'partner_id': partner_id,
                'account_number': ptn_account_number,
                'partner_bank_id': None,
            })
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_mpesa_csv_statement exception caught")
        return None

def _is_mpesa_xlsx_statement(journal, attachment, xlsx_data_file):
    try:
        sheet_1 = xlsx_data_file._sheets[0]
        
        if sheet_1._cells[(1,1)].value != 'Account Holder:':
            return False
        
        if sheet_1._cells[(2,1)].value != 'Short Code:':
            return False
        
        if sheet_1._cells[(3,1)].value != 'Account:':
            return False

        if sheet_1._cells[(4,1)].value != 'Time Period:':
            return False
        
        if sheet_1._cells[(4,2)].value != 'From':
            return False
        
        if sheet_1._cells[(4,4)].value != 'To':
            return False

        if sheet_1._cells[(5,1)].value != 'Operator:':
            return False
        
        if sheet_1._cells[(6,1)].value != 'Opening Balance:':
            return False
        
        if sheet_1._cells[(6,3)].value != 'Closing Balance:':
            return False
        
        if sheet_1._cells[(7,1)].value != 'Receipt No.':
            return False
        
        if sheet_1._cells[(7,2)].value != 'Completion Time':
            return False
        
        if sheet_1._cells[(7,3)].value != 'Initiation Time':
            return False
        
        if sheet_1._cells[(7,4)].value != 'Details':
            return False
        
        if sheet_1._cells[(7,5)].value != 'Transaction Status':
            return False
        
        if sheet_1._cells[(7,6)].value != 'Paid In':
            return False
        
        if sheet_1._cells[(7,7)].value != 'Withdrawn':
            return False

        if sheet_1._cells[(7,8)].value != 'Balance':
            return False
        
        if sheet_1._cells[(7,9)].value != 'Balance Confirmed':
            return False
        
        if sheet_1._cells[(7,10)].value != 'Reason Type':
            return False

        if sheet_1._cells[(7,11)].value != 'Other Party Info':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} _is_mpesa_xlsx_statement exception caught")
        return False

def _parse_mpesa_xlsx_statement(journal, attachment, xlsx_data_file):
    try:
        def clean_date(dt):
            dt = dt[:10]
            for dt_format in ('%d-%m-%Y', '%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d'):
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
        currency_code = None
        file_name = attachment.name
        
        table_row = 8 # table body first row
        table_column = 1 # table body first column
        balance_start = cells[(6,2)].value
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': cells[(6,4)].value,
                                'transactions': line_ids,
                                'date': clean_date(cells[(4,5)].value or cells[(5,6)].value),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        while (table_row, table_column) in cells:
            transaction_id = cells[(table_row, table_column)].value
            
            if not transaction_id:
                table_row += 1
                continue
            
            completion_time = clean_date(cells[(table_row, table_column+1)].value)
            # initiation_time = clean_date(cells[(table_row, table_column+2)].value)
            details = cells[(table_row, table_column+3)].value
            transaction_status = cells[(table_row, table_column+4)].value
            paid_in = float(cells[(table_row, table_column+5)].value or 0.0)
            withdrawn = float(cells[(table_row, table_column+6)].value or 0.0)
            balance = cells[(table_row, table_column+7)].value
            # balance_confirmed = cells[(table_row, table_column+8)].value
            # reason_type = cells[(table_row, table_column+9)].value
            other_info = cells[(table_row, table_column+10)].value
            
            if transaction_status != 'Completed':
                continue
            
            ref = f'{transaction_id} - {details}'
            
            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{transaction_id}] and details [{details}], row {table_row}.'))
            else:
                consumed_refs.add(ref)
            
            partner_id, ptn_account_number = get_partner_details(other_info)
            
            line_ids.append({
                'payment_ref': ref,
                'date': completion_time,
                'amount': paid_in + withdrawn,  # withdrawn comes negative
                'unique_import_id': ref,
                'ref': transaction_id,
                'partner_id': partner_id,
                'account_number': ptn_account_number,
                'partner_bank_id': None,
            })
            
            balance_start = balance - (paid_in + withdrawn)
            
            table_row += 1
        
        bank_statements_data['balance_start'] = balance_start
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_mpesa_xlsx_statement exception caught")
        return None
