# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['csv'].append((_is_inm_csv_statement, _parse_inm_csv_statement))
    templates_data['xlsx'] += [
        (_is_inm_bank_statement_2, _parse_inm_bank_statement_2),
        (_is_inm_xlsx_bank_statement_3, _parse_inm_xlsx_bank_statement_3),
        ]
    templates_data['xls'] += [
        (_is_inm_bank_statement, _parse_inm_bank_statement),
        (_is_inm_xls_bank_statement_2, _parse_inm_xls_bank_statement_2),
    ]

def _is_inm_bank_statement(journal, attachment, xls_data_file):
    try:
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        if sheet_1.cell_value(1, 1).strip() != 'ACCOUNT STATEMENT': # A1
            return False
        
        if sheet_1.cell_value(3, 1).strip() != 'Number:': # A1
            return False
        
        if sheet_1.cell_value(5, 1).strip() != 'Currency:': # A1
            return False
        
        if sheet_1.cell_value(7, 1).strip() != 'Available Balance:': # A1
            return False
        
        if sheet_1.cell_value(11, 1).strip() != 'Transaction Date': # A1
            return False
        
        if sheet_1.cell_value(11, 3).strip() != 'Description': # A1
            return False
        
        if sheet_1.cell_value(11, 7).strip() != 'Debit': # A1
            return False
        
        if sheet_1.cell_value(11, 9).strip() != 'Credit': # A1
            return False
        
        if sheet_1.cell_value(11, 10).strip() != 'Balance': # A1
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the inm_bank_1 verification")
        return False

def _parse_inm_bank_statement(journal, attachment, xls_data_file):
    try:
        table_row = 12 # table body first row
        sheet_1 = xls_data_file.sheet_by_index(0)
        
        file_name = attachment.name
        
        currency_code = sheet_1.cell_value(5, 3).upper()
        journal._cr.execute("SELECT 1 FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        if not journal._cr.fetchone():
            currency_code = None
        
        account_number = sheet_1.cell_value(3, 3).strip()
        balance_start = 0.0 # to be calculated by the statement body
        line_ids = []
        
        statement_date = datetime.strptime(sheet_1.cell_value(table_row, 1), '%d/%m/%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)
        
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': float((sheet_1.cell_value(7, 3) or "").replace(currency_code or "", "").replace(",","").strip()),
                                'transactions': line_ids,
                                'date': statement_date,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        while table_row < sheet_1.nrows:
            balance = float(sheet_1.cell_value(table_row, 10).replace(",","")) if isinstance(sheet_1.cell_value(table_row, 10), str) else float(sheet_1.cell_value(table_row, 10))
            balance_start = balance
            
            tx_date = sheet_1.cell_value(table_row, 1)
            
            if not tx_date:
                table_row += 1
                continue
            
            #value_date = sheet_1.cell_value(table_row, 2)
            description = sheet_1.cell_value(table_row, 3).strip()
            debit = float(sheet_1.cell_value(table_row, 7).replace(",","")) if isinstance(sheet_1.cell_value(table_row, 7), str) else float(sheet_1.cell_value(table_row, 7))
            credit = float(sheet_1.cell_value(table_row, 9).replace(",","")) if isinstance(sheet_1.cell_value(table_row, 9), str) else float(sheet_1.cell_value(table_row, 9))
            
            date_ref = f"{tx_date}/{description}/{balance}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            tx_date_formated = datetime.strptime(tx_date, '%d/%m/%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)
            
            line_ids.append({
                'payment_ref': description,
                'date': tx_date_formated,
                'amount': credit - debit,
                'unique_import_id': date_ref,
                'ref': None,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1
        
        bank_statements_data['balance_start'] = balance_start
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_inm_bank_statement exception caught")
        return None

def _is_inm_xls_bank_statement_2(journal, attachment, xls_data_file):
    try:
        sheet_1 = xls_data_file.sheet_by_index(0)

        if sheet_1.cell_value(1, 1).strip() != 'ACCOUNT STATEMENT':
            return False

        if sheet_1.cell_value(3, 1).strip() != 'Number:':
            return False

        if sheet_1.cell_value(5, 1).strip() != 'Currency:':
            return False

        if sheet_1.cell_value(7, 1).strip() != 'Available Balance:':
            return False

        if sheet_1.cell_value(12, 1).strip() != 'Transaction Date':
            return False

        if sheet_1.cell_value(12, 3).strip() != 'Description':
            return False

        if sheet_1.cell_value(12, 7).strip() != 'Debit':
            return False

        if sheet_1.cell_value(12, 9).strip() != 'Credit':
            return False

        if sheet_1.cell_value(12, 10).strip() != 'Balance':
            return False

        return True

    except:
        _logger.exception(f"{attachment.name} failed the inb_bank_2 verification")
        return False

def _parse_inm_xls_bank_statement_2(journal, attachment, xls_data_file):
    try:
        table_row = 13 # table body first row
        sheet_1 = xls_data_file.sheet_by_index(0)

        file_name = attachment.name

        currency_code = sheet_1.cell_value(5, 3).upper()
        journal._cr.execute("SELECT 1 FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        if not journal._cr.fetchone():
            currency_code = None
        
        account_number = sheet_1.cell_value(3, 3)
        
        if account_number:
            if isinstance(account_number, float):
                account_number = str(int(account_number))
            else:
                account_number = account_number.strip()
        
        balance_start = 0.0 # to be calculated by the statement body
        line_ids = []

        statement_date = datetime.strptime(sheet_1.cell_value(table_row, 1), '%d/%m/%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)

        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': float((sheet_1.cell_value(7, 3) or "").replace(currency_code or "", "").replace(",","").strip()),
                                'transactions': line_ids,
                                'date': statement_date,
                                }

        consumed_refs = set() # checks duplicates in same file

        while table_row < sheet_1.nrows:
            balance = float(sheet_1.cell_value(table_row, 10).replace(",","")) if isinstance(sheet_1.cell_value(table_row, 10), str) else float(sheet_1.cell_value(table_row, 10))
            balance_start = balance

            tx_date = sheet_1.cell_value(table_row, 1)

            if not tx_date:
                table_row += 1
                continue

            #value_date = sheet_1.cell_value(table_row, 2)
            description = sheet_1.cell_value(table_row, 3).strip()
            debit = float(sheet_1.cell_value(table_row, 7).replace(",","")) if isinstance(sheet_1.cell_value(table_row, 7), str) else float(sheet_1.cell_value(table_row, 7))
            credit = float(sheet_1.cell_value(table_row, 9).replace(",","")) if isinstance(sheet_1.cell_value(table_row, 9), str) else float(sheet_1.cell_value(table_row, 9))

            date_ref = f"{tx_date}/{description}/{balance}"

            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)

            tx_date_formated = datetime.strptime(tx_date, '%d/%m/%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)

            line_ids.append({
                'payment_ref': description,
                'date': tx_date_formated,
                'amount': credit - debit,
                'unique_import_id': date_ref,
                'ref': None,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })

            table_row += 1

        bank_statements_data['balance_start'] = balance_start

        return currency_code, account_number, [bank_statements_data]

    except UserError:
        raise

    except:
        _logger.exception("_parse_inm_xls_bank_statement_2 exception caught")
        return None

def _is_inm_xlsx_bank_statement_3(journal, attachment, xlsx_data_file):
    try:
        sheet_1 = xlsx_data_file._sheets[0]
        
        if not sheet_1._cells[(8,1)].value.startswith('Account Address'):
            return False
        
        if not sheet_1._cells[(9,1)].value.startswith('Account Currency'):
            return False
        
        if not sheet_1._cells[(11,1)].value.startswith('From'):
            return False
        
        if not sheet_1._cells[(11,2)].value.startswith('To'):
            return False
        
        if sheet_1._cells[(13, 1)].value != 'Transaction Date':
            return False
        
        if sheet_1._cells[(13, 2)].value.strip() != 'Value Date':
            return False

        if sheet_1._cells[(13, 3)].value.strip() != 'Description / Narration':
            return False
        
        if sheet_1._cells[(13, 4)].value.strip() != 'Transaction Reference':
            return False

        if sheet_1._cells[(13, 5)].value.strip() != 'Withdrawal':
            return False

        if sheet_1._cells[(13, 6)].value.strip() != 'Deposit':
            return False

        if sheet_1._cells[(13, 7)].value.strip() != 'Balance':
            return False

        return True

    except:
        _logger.exception(f"{attachment.name} failed the inb_bank_3 verification")
        return False

def _parse_inm_xlsx_bank_statement_3(journal, attachment, xlsx_data_file):
    try:
        table_row = 14 # table body first row
        table_column = 1
        sheet_1 = xlsx_data_file._sheets[0]

        file_name = attachment.name
        data_cells = sheet_1._cells
        
        currency_value = data_cells[(9, 1)].value
        currency_code = currency_value and currency_value.splitlines()[1] or ''
        journal._cr.execute("SELECT 1 FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        if not journal._cr.fetchone():
            currency_code = None
        
        account_number = False
        
        balance_start = None
        balance_end = None
        line_ids = []

        statement_date = datetime.strptime(data_cells[(table_row, 1)].value, '%d-%b-%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)

        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': balance_end,
                                'transactions': line_ids,
                                'date': statement_date,
                                }

        consumed_refs = set() # checks duplicates in same file

        while (table_row, table_column) in data_cells:
            tx_date = data_cells[(table_row, 1)].value
            
            if not tx_date:
                table_row += 1
                continue
            
            balance_value = data_cells[(table_row, 7)].value.replace(",","")
            balance = float(balance_value) if balance_value else 0.0

            #value_date = sheet_1.cell_value(table_row, 2)
            description = data_cells[(table_row, 3)].value.strip()
            debit_value = data_cells[(table_row, 5)].value
            debit = float(debit_value.replace(",","")) if debit_value and isinstance(debit_value, str) else 0.0
            credit_value = data_cells[(table_row, 6)].value
            credit = float(credit_value.replace(",","")) if credit_value and isinstance(credit_value, str) else 0.0
            
            date_ref = f"{tx_date}/{description}/{balance}"

            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)

            tx_date_formated = datetime.strptime(tx_date, '%d-%b-%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)

            line_ids.append({
                'payment_ref': description,
                'date': tx_date_formated,
                'amount': credit - debit,
                'unique_import_id': date_ref,
                'ref': None,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })

            table_row += 1

        balance_start = float(data_cells[(table_row+1, 7)].value.replace(',','') or 0.0)
        balance_end_real = float(data_cells[(table_row+4, 7)].value.replace(',','') or 0.0)
        bank_statements_data.update({
            'balance_start': balance_start,
            'balance_end_real': balance_end_real,
            'balance_end': balance,
        })
        return currency_code, account_number, [bank_statements_data]

    except UserError:
        raise

    except:
        _logger.exception("_parse_inm_xls_bank_statement_3 exception caught")
        return None

def _is_inm_bank_statement_2(journal, attachment, xlsx_data_file):
    try:
        sheet_1 = xlsx_data_file._sheets[0]
        
        if sheet_1._cells[(2,2)].value.strip() != 'ACCOUNT STATEMENT':
            return False
        
        if sheet_1._cells[(4,2)].value.strip() != 'Number:':
            return False
        
        if sheet_1._cells[(6,2)].value.strip() != 'Currency:':
            return False
        
        if sheet_1._cells[(8,2)].value.strip() != 'Available Balance:':
            return False
        
        if sheet_1._cells[(12,2)].value.strip() != 'Transaction Date':
            return False
        
        if sheet_1._cells[(12,4)].value.strip() != 'Description':
            return False
        
        if sheet_1._cells[(12,8)].value.strip() != 'Debit':
            return False
        
        if sheet_1._cells[(12,10)].value.strip() != 'Credit':
            return False
        
        if sheet_1._cells[(12,11)].value.strip() != 'Balance':
            return False
        
        return True
        
    except:
        _logger.exception("_is_inm_bank_statement_2 exception caught")
        return False

def _parse_inm_bank_statement_2(journal, attachment, xlsx_data_file):
    try:
        table_row = 13 # table body first row
        table_column = 2 # table body first column
        
        cells = xlsx_data_file._sheets[0]._cells
        
        file_name = attachment.name
        
        file_currency_code = cells[(6, 4)].value.strip().upper()
        journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (file_currency_code,))
        currency_tpl = journal._cr.fetchone()
        if currency_tpl:
            currency_code = file_currency_code
        else:
            currency_code = None
        
        account_number = cells[(4, 4)].value.strip()
        balance_start = 0.0 # to be calculated by the statement body
        line_ids = []
        
        statement_date = cells[(10, 4)].value and datetime.strptime(cells[(10, 4)].value, '%d/%m/%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)
        if not statement_date:
            statement_date = datetime.strptime(cells[(table_row, table_column)].value, '%d/%m/%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)
        
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': float((cells[(8, 4)].value.strip() or "").replace(file_currency_code or "", "").replace(",","").strip()),
                                'transactions': line_ids,
                                'date': statement_date,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        while (table_row, table_column) in cells:
            tx_date = cells[(table_row, table_column)].value
            
            if not tx_date:
                table_row += 1
                continue
            
            #value_date = cells[(table_row, table_column+1)].value
            description = cells[(table_row, table_column+2)].value.strip()
            debit = float(cells[(table_row, table_column+6)].value)
            credit = float(cells[(table_row, table_column+8)].value)
            balance = float(cells[(table_row, table_column+9)].value)
            
            date_ref = f"{tx_date}/{description}/{balance}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {date_ref}'))
            else:
                consumed_refs.add(date_ref)
            
            tx_date_formated = datetime.strptime(tx_date, '%d/%m/%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)
            
            line_ids.append({
                'payment_ref': description,
                'date': tx_date_formated,
                'amount': credit - debit,
                'unique_import_id': date_ref,
                #'ref': ,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            balance_start = balance
            
            table_row += 1
        
        bank_statements_data['balance_start'] = balance_start
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_inm_bank_statement exception caught")
        return None

def _is_inm_csv_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        first_row = csv_reader_list[0]
        
        if first_row[0].strip() != 'Transaction Date':
            return False
        
        if first_row[1].strip() != 'Value date':
            return False
        
        if first_row[2].strip() != 'Description':
            return False
        
        if first_row[3].strip() != 'Transaction Reference':
            return False
        
        if first_row[4].strip() != 'Withdrawal':
            return False
        
        if first_row[5].strip() != 'Deposit':
            return False
        
        if first_row[6].strip() != 'Running Balance':
            return False
                    
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_inm_csv_statement verification")
        return False

def _parse_inm_csv_statement(journal, attachment, csv_data_file):
    try:
        def clean_date(dt):
            dt = dt.strip()[:11]
            
            if dt and len(dt) > 2 and dt[1] == '-':
                dt = f'0{dt}'
            
            for dt_format in ('%d-%b-%y', '%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%Y/%m/%d', '%d-%b-%Y'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            
            raise UserError(_(f"Date {dt} has an unknown format!"))
        
        def validate_currency(currency_code):
            journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
            currency_tpl = journal._cr.fetchone()
            return bool(currency_tpl)
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        file_name = attachment.name
        
        account_number = None
        balance_end = 0.0
        currency_code = file_name[:3].upper()
        if not validate_currency(currency_code):
            file_name_str = file_name.split('-')
            try:
                currency_code = file_name_str[0].strip().split()[1].upper()
            except Exception:
                currency_code = None
        
        table_row = 1 
        table_column = 0 
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': float(csv_reader_list[1][6].replace(',', '')) + (csv_reader_list[1][4] and float(csv_reader_list[1][4].replace(',', '')) or 0.0) - (csv_reader_list[1][5] and float(csv_reader_list[1][5].replace(',', '')) or 0.0),
                                'balance_end_real': balance_end,
                                'transactions': line_ids,
                                'date': clean_date(csv_reader_list[1][1]),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_reader_list[table_row:], start=table_row+1):
            transaction_datetime = data_row[table_column]
            
            if not transaction_datetime:
                table_row += 1
                continue
            
            description = data_row[table_column+2]
            transaction_ref = data_row[table_column+3]

            debit = float(data_row[table_column + 4].replace(',', '') if data_row[table_column + 4] else 0.0)
            credit = float(data_row[table_column + 5].replace(',', '') if data_row[table_column + 5] else 0.0)
            amount = credit - debit
            balance = float(data_row[table_column + 6].replace(',', '') if data_row[table_column + 6] else 0.0)
            ref = f'{transaction_datetime} - {description} - {transaction_ref} - {amount} - {balance}'
            
            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction description [{description}] and datetime [{transaction_datetime}] and transaction reference [{transaction_ref}], row {idx}.'))
            else:
                consumed_refs.add(ref)
            
            line_ids.append({
                'payment_ref': description,
                'date': clean_date(transaction_datetime),
                'amount': amount,
                'unique_import_id': ref,
                'ref': ref,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            balance_end = balance
            
            table_row += 1
        
        bank_statements_data['balance_end_real'] = balance_end
            
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_inm_csv_statement exception caught")
        return None
    