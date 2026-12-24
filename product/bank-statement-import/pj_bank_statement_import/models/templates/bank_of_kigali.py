# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['csv'].append((_is_bank_of_kigali_csv_statement, _parse_bank_of_kigali_csv_statement))
    templates_data['xlsx'] += [
        (_is_bank_of_kigali_statement, _parse_bank_of_kigali_statement),
        (_is_bank_of_kigali_statement_2, _parse_bank_of_kigali_statement_2),
        (_is_bank_of_kigali_statement_3, _parse_bank_of_kigali_statement_3),
        (_is_bank_of_kigali_statement_4, _parse_bank_of_kigali_statement_4),
    ]

def _is_bank_of_kigali_csv_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        first_row = csv_reader_list[0]
        bok_csv_header = ["Account", "Currency", "Reference", "Book Date", "Value Date", "Narration", "Credit", "Debit", "Balance"]
        for index, header in enumerate(first_row[:9]):
            if header.strip() != bok_csv_header[index]:
                return False
        return True
    except:
        _logger.exception(f"{attachment.name} failed the _is_bank_of_kigali_csv_statement verification")
        return False

def _parse_bank_of_kigali_csv_statement(journal, attachment, csv_data_file):
    try:
        def clean_date(dt):
            dt = dt[:10]
            for dt_format in ('%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%Y/%m/%d'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_(f"Date '{dt}' with unknown format!"))
        
        def clean_float(numb):
            if numb:
                return float(numb.replace("'",''))
            else:
                return 0.0
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_data = list(csv_reader)
        account_number = None
        file_name = attachment.name
        if len(csv_file_data) > 1:
            first_row = csv_file_data[1]
            last_row = csv_file_data[-1]
        else:
            first_row = last_row = None
        currency_code = first_row and (first_row[1].strip()) or None
        if currency_code:
            journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
            if not journal._cr.fetchone():
                raise UserError(_("Currency %s not found in the database") % currency_code)
        
        line_ids = []
        balance_start = clean_float(first_row[8]) + clean_float(first_row[7]) - clean_float(first_row[6])
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': last_row and clean_float(last_row[8]),
                                'date': last_row and clean_date(last_row[3]),
                                'transactions': line_ids,
                                }
        consumed_refs = set() # checks duplicates in same file
        for idx, data_row in enumerate(csv_file_data[1:], start=2):
            trans_idx = data_row[2]
            trans_date = clean_date(data_row[3])
            description = data_row[5]
            credit = clean_float(data_row[6])
            debit = clean_float(data_row[7])
            amount = credit - debit
            
            unique_ref = f"{trans_date}/{trans_idx}/{amount}"
            if unique_ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{trans_idx}] on file, row {idx}.'))
            else:
                consumed_refs.add(unique_ref)
            line_ids.append({
                'payment_ref': description,
                'date': trans_date,
                'amount': amount,
                'unique_import_id': unique_ref,
                'ref': trans_idx,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
        return currency_code, account_number, [bank_statements_data]
    except UserError:
        raise
    except:
        _logger.exception(f"{attachment.name} _parse_bank_of_kigali_csv_statement exception caught")
        return None

def _is_bank_of_kigali_statement(journal, attachment, xlsx_data_file):
    try:
        sheet_1 = xlsx_data_file._sheets[0] # sheet Transaction History
        
        if sheet_1._cells[(1,1)].value.strip() != 'Account No': # A1
            return False
        
        if sheet_1._cells[(5,1)].value.strip() != 'Opening Balance': # A5
            return False
        
        if sheet_1._cells[(6,1)].value.strip() != 'Closing Balance': # A6
            return False
        
        if sheet_1._cells[(7,1)].value.strip() != 'Txn Date': # A7
            return False
        
        if sheet_1._cells[(7,2)].value.strip() != 'Ref No.': # B7
            return False
        
        if sheet_1._cells[(7,3)].value.strip() != 'Description': # C7
            return False
        
        if sheet_1._cells[(7,4)].value.strip() != 'Value Date': # D7
            return False
        
        if sheet_1._cells[(7,5)].value.strip() != 'Withdrawals': # E7
            return False
        
        if sheet_1._cells[(7,6)].value.strip() != 'Lodgments': # F7
            return False
        
        if sheet_1._cells[(7,7)].value.strip() != 'Balance': # G7
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the bank_of_kigali_1 verification")
        return False

def _parse_bank_of_kigali_statement(journal, attachment, xlsx_data_file):
    try:
        def format_date_to_system_format(date_txt):
            return f"{date_txt[7:]}-{_en_locale_months_formats[date_txt[3:6]]}-{date_txt[:2]}"
        
        table_row = 8
        table_column = 1
        cells = xlsx_data_file._sheets[0]._cells
        
        file_name = attachment.name
        
        currency_code = file_name[:3].upper()
        journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        currency_tpl = journal._cr.fetchone()
        if not currency_tpl:
            currency_code = None
        
        account_number = cells[(1, 2)].value or None
        
        opening_balance = float(cells[(5, 2)].value or 0.0)
        closing_balance = float(cells[(6, 2)].value or 0.0)
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': opening_balance,
                                'balance_end_real': closing_balance,
                                'transactions': line_ids,
                                'date': None,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        last_entry_date = None
        
        while (table_row, table_column) in cells:
            tx_date = cells[(table_row, table_column)].value
            reference = cells[(table_row, table_column+1)].value
            description = cells[(table_row, table_column+2)].value
            #value_date = cells[(table_row, table_column+3)].value
            withdrawals = cells[(table_row, table_column+4)].value
            lodgments = cells[(table_row, table_column+5)].value
            #balance = cells[(table_row, table_column+6)].value
            
            date_ref = f"{tx_date}/{reference}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            tx_date_formated = format_date_to_system_format(tx_date)
            
            line_ids.append({
                'payment_ref': description,
                'date': tx_date_formated,
                'amount': float(lodgments or 0.0) - float(withdrawals or 0.0),
                'unique_import_id': date_ref,
                'ref': reference,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            last_entry_date = tx_date_formated
            table_row += 1
        
        bank_statements_data['date'] = last_entry_date
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_bank_of_kigali_statement exception caught")
        return None

def _is_bank_of_kigali_statement_2(journal, attachment, xlsx_data_file):
    try:
        sheet_1 = xlsx_data_file._sheets[0] # sheet Transaction History
        
        if sheet_1._cells[(2,11)].value.strip() != 'AccountNumber': # K2
            return False
        
        if sheet_1._cells[(4,11)].value.strip() != 'Currency': # K4
            return False
        
        if sheet_1._cells[(8,11)].value.strip() != 'Start Date.': # K8
            return False
        
        if sheet_1._cells[(10,11)].value.strip() != 'End Date': # K10
            return False
        
        if sheet_1._cells[(16,11)].value.strip() != 'Opening Balance': # K16
            return False
        
        if sheet_1._cells[(19,11)].value.strip() != 'Closing Balance': # K19
            return False
        
        if sheet_1._cells[(24,4)].value.strip() != 'Date': # D24
            return False
        
        if sheet_1._cells[(24,6)].value.strip() != 'Narration': # F24
            return False
        
        if sheet_1._cells[(24,9)].value.strip() != 'OP Code': # I24
            return False
        
        if sheet_1._cells[(24,10)].value.strip() != 'Event Number': # J24
            return False
        
        if sheet_1._cells[(24,12)].value.strip() != 'Money In': # J24
            return False
        
        if sheet_1._cells[(24,13)].value.strip() != 'Money Out': # L24
            return False
        
        if sheet_1._cells[(24,18)].value.strip() != 'Balance': # L24
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the bank_of_kigali_2 verification")
        return False

def _parse_bank_of_kigali_statement_2(journal, attachment, xlsx_data_file):
    try:
        table_row = 26
        table_column = 4
        cells = xlsx_data_file._sheets[0]._cells
        
        file_name = attachment.name
        
        currency_code = cells[(5, 17)].value.strip()
        journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        currency_tpl = journal._cr.fetchone()
        if not currency_tpl:
            currency_code = None
        
        account_number = cells[(2, 17)].value.strip()
        
        line_ids = []
        
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': float(cells[(16,17)].value.strip().replace(',','') or 0.0), # Q16
                                'balance_end_real': float(cells[(19,17)].value.strip().replace(',','') or 0.0), # Q19
                                'transactions': line_ids,
                                'date': cells[(11, 17)].value.strip(),
                                }
                    
        consumed_refs = set() # checks duplicates in same file
        idx = 0
        
        while (table_row, table_column) in cells:
            tx_date = cells[(table_row, table_column)].value
            
            if not tx_date:
                table_row += 1
                continue
            
            idx += 1
            
            description = cells[(table_row, table_column+2)].value
            op_code = cells[(table_row, table_column+5)].value
            reference = cells[(table_row, table_column+6)].value
            money_in = cells[(table_row, table_column+8)].value
            money_out = cells[(table_row, table_column+9)].value
            #balance = cells[(table_row, table_column+14)].value
            
            date_ref = f"{tx_date}/{description}/{op_code}/{reference}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            line_ids.append({
                'payment_ref': description,
                'date': tx_date,
                'amount': (money_in and float(money_in.strip().replace(',','')) or 0.0) - (money_out and float(money_out.strip().replace(',','')) or 0.0),
                'unique_import_id': date_ref,
                'ref': reference,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1
            
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_bank_of_kigali_statement_2 exception caught")
        return None

def _is_bank_of_kigali_statement_3(journal, attachment, xlsx_data_file):
    try:
        sheet_1 = xlsx_data_file._sheets[0] # sheet Transaction History
        
        if sheet_1._cells[(2,10)].value.strip() != 'AccountNumber': # K2
            return False
        
        if sheet_1._cells[(4,10)].value.strip() != 'Currency': # K4
            return False
        
        if sheet_1._cells[(8,10)].value.strip() != 'Start Date.': # K8
            return False
        
        if sheet_1._cells[(10,10)].value.strip() != 'End Date': # K10
            return False
        
        if sheet_1._cells[(16,10)].value.strip() != 'Opening Balance': # K16
            return False
        
        if sheet_1._cells[(19,10)].value.strip() != 'Closing Balance': # K19
            return False
        
        if sheet_1._cells[(24,2)].value.strip() != 'Date': # D24
            return False
        
        if sheet_1._cells[(24,6)].value.strip() != 'Narration': # F24
            return False
        
        if sheet_1._cells[(24,9)].value.strip() != 'Ref Number': # I24
            return False
        
        if sheet_1._cells[(24,11)].value.strip() != 'Money In': # J24
            return False
        
        if sheet_1._cells[(24,12)].value.strip() != 'Money Out': # L24
            return False
        
        if sheet_1._cells[(24,16)].value.strip() != 'Balance': # L24
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the bank_of_kigali_3 verification")
        return False

def _parse_bank_of_kigali_statement_3(journal, attachment, xlsx_data_file):
    try:
        table_row = 25
        table_column = 2
        cells = xlsx_data_file._sheets[0]._cells
        
        file_name = attachment.name
        
        currency_code = cells[(5, 15)].value.strip()
        journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        currency_tpl = journal._cr.fetchone()
        if not currency_tpl:
            currency_code = None
        
        account_number = cells[(5, 15)].value.strip()
        
        line_ids = []
        
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': float(cells[(16,15)].value.strip().replace(',','') or 0.0), # Q16
                                'balance_end_real': float(cells[(19,15)].value.strip().replace(',','') or 0.0), # Q19
                                'transactions': line_ids,
                                'date': cells[(11, 15)].value.strip(),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        idx = 0
        
        while (table_row, table_column) in cells:
            tx_date = cells[(table_row, table_column)].value
            
            if not tx_date:
                table_row += 1
                continue
            
            idx += 1
            
            description = cells[(table_row, table_column+4)].value
            reference = cells[(table_row, table_column+7)].value
            money_in = cells[(table_row, table_column+9)].value
            money_out = cells[(table_row, table_column+10)].value
            #balance = cells[(table_row, table_column+14)].value
            
            date_ref = f"{tx_date}/{reference}/{description}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            line_ids.append({
                'payment_ref': description,
                'date': tx_date,
                'amount': (money_in and float(money_in.strip().replace(',','')) or 0.0) - (money_out and float(money_out.strip().replace(',','')) or 0.0),
                'unique_import_id': date_ref,
                'ref': reference,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_bank_of_kigali_statement_3 exception caught")
        return None

def _is_bank_of_kigali_statement_4(journal, attachment, xls_data_file):
    try:
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        if sheet_1.cell_value(1, 9).strip() != 'AccountNumber': # K2
            return False
        
        if sheet_1.cell_value(3, 9).strip() != 'Currency': # K4
            return False
        
        if sheet_1.cell_value(7, 9).strip() != 'Start Date.': # K8
            return False
        
        if sheet_1.cell_value(9, 9).strip() != 'End Date': # K10
            return False
        
        if sheet_1.cell_value(15, 9).strip() != 'Opening Balance': # K16
            return False
        
        if sheet_1.cell_value(18, 9).strip() != 'Closing Balance': # K19
            return False
        
        if sheet_1.cell_value(23, 1).strip() != 'Date': # D24
            return False
        
        if sheet_1.cell_value(23, 5).strip() != 'Narration': # F24
            return False
        
        if sheet_1.cell_value(23, 8).strip() != 'Ref Number': # I24
            return False
        
        if sheet_1.cell_value(23, 10).strip() != 'Money In': # J24
            return False
        
        if sheet_1.cell_value(23, 11).strip() != 'Money Out': # L24
            return False
        
        if sheet_1.cell_value(23, 15).strip() != 'Balance': # L24
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the bank_of_kigali_4 verification")
        return False

def _parse_bank_of_kigali_statement_4(journal, attachment, xls_data_file):
    try:
        table_row = 24
        table_column = 1
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        file_name = attachment.name
        account_number = sheet_1.cell_value(2, 14).strip() # TO CHECK!
        
        currency_code = sheet_1.cell_value(4, 14).strip()
        journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        if not journal._cr.fetchone():
            currency_code = None
        
        line_ids = []
        
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': float(sheet_1.cell_value(15, 14).strip().replace(',','') or 0.0),
                                'balance_end_real': float(sheet_1.cell_value(18, 14).strip().replace(',','') or 0.0),
                                'transactions': line_ids,
                                'date': sheet_1.cell_value(9, 14).strip(), # TO CHECK!
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        while table_row < sheet_1.nrows:
            tx_date = sheet_1.cell_value(table_row, table_column).strip()
            
            if not tx_date:
                table_row += 1
                continue
            
            description = sheet_1.cell_value(table_row, table_column+4).strip()
            reference = sheet_1.cell_value(table_row, table_column+7).strip()
            money_in = sheet_1.cell_value(table_row, table_column+9).strip()
            money_out = sheet_1.cell_value(table_row, table_column+10).strip()
            #balance = sheet_1.cell_value(table_row, table_column+14).strip()
            
            date_ref = f"{tx_date}/{reference}/{description}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            line_ids.append({
                'payment_ref': f"{reference} - {description}",
                'date': tx_date,
                'amount': (money_in and float(money_in.strip().replace(',','')) or 0.0) - (money_out and float(money_out.strip().replace(',','')) or 0.0),
                'unique_import_id': date_ref,
                'ref': reference,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1
            
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_bank_of_kigali_statement_4 exception caught")
        return None
    