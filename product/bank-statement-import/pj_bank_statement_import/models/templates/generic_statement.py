# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['xlsx'] += [
        (_is_bank_generic_xlsx_statement, _parse_bank_generic_xlsx_statement),
        (_is_bank_generic_xlsx_statement_2, _parse_bank_generic_xlsx_statement_2),
    ]

def _is_bank_generic_xlsx_statement(journal, attachment, xlsx_data_file):
    try:
        sheet_1 = xlsx_data_file._sheets[0]  # sheet
        
        if sheet_1._cells[(1,1)].value.strip() != 'Date':  # A1
            return False

        if sheet_1._cells[(1,2)].value.strip() != 'Amount':  # B1
            return False
        
        if sheet_1._cells[(1,3)].value.strip() != 'Balance':  # C1
            return False
        
        if sheet_1._cells[(1,4)].value.strip() != 'Partner':  # D1
            return False
        
        if sheet_1._cells[(1,5)].value.strip() != 'Bank Account Number':  # E1
            return False
        
        if sheet_1._cells[(1,6)].value.strip() != 'Reference':  # F1
            return False
        
        if sheet_1._cells[(1,7)].value.strip() != 'Label':  # G1
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_bank_generic_xlsx_statement verification")
        return False

def _parse_bank_generic_xlsx_statement(journal, attachment, xlsx_data_file): 
    try:
        def clean_date(dt):
            if dt:
                if isinstance(dt, datetime):
                    dt = dt.strftime('%d/%m/%Y')
                dt = dt[:10]
                for dt_format in ('%d-%m-%Y', '%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d'):
                    try:
                        return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                    except ValueError:
                        pass
                raise UserError(_("Date with unknown format!"))
        
        ptn_cache = {}
        def get_partner_details(partner_info, partner_bank_info):
            if partner_info:
                partner_account = partner_bank_info
                partner_name = partner_info
                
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

        partner_info = False
        partner_bank_info = False
        reference = False

        table_row = 2 # table body first row
        table_column = 1 # table body first column
        transactions = []
        consumed_refs = set() # checks duplicates in same file

        while (table_row, table_column) in cells:
            transaction_date = clean_date(cells[(table_row, table_column)].value)

            if not transaction_date:
                table_row += 1
                continue

            amount_str = cells[(table_row, table_column + 1)].value
            if amount_str is None:
                raise UserError(_("Amount is a required field and cannot be empty."))
            try:
                amount = float(amount_str.replace(',', '')) if isinstance(amount_str, str) else float(amount_str)
            except ValueError:
                raise UserError(_(f"Invalid amount value in row {table_row}: {amount_str}"))
            
            balance_str = cells[(table_row, table_column + 2)].value
            if balance_str is not None:
                try:
                    balance = float(balance_str.replace(',', '')) if isinstance(balance_str, str) else float(balance_str or 0.0)
                except ValueError:
                    raise UserError(_(f"Invalid balance value in row {table_row}: {balance_str}"))
            
            if (table_row, table_column+6) in cells:
                label = cells[(table_row, table_column+6)].value
            else:
                raise UserError(_("Label is a required field and cannot be empty."))

            if cells.get((table_row, table_column + 3)):
                partner_info = cells[(table_row, table_column + 3)].value
            else:
                partner_info = None
            if cells.get((table_row, table_column + 4)):
                partner_bank_info = cells[(table_row, table_column+4)].value
            else:
                partner_bank_info = None
            if cells.get((table_row, table_column + 5)):
                reference = cells[(table_row, table_column+5)].value
            else:
                reference = None
            
            ref = f"{transaction_date}/{amount}/{label}"
            
            if ref in consumed_refs:
                raise UserError(_(f'Same transaction date, amount and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {transaction_date}'))
            else:
                consumed_refs.add(ref)
            
            transactions.append({
                'date': transaction_date,
                'amount': amount,
                'balance': balance,
                'label': label,
                'partner_info': partner_info,
                'partner_bank_info': partner_bank_info,
                'reference': reference
            })

            table_row += 1

        transactions.sort(key=lambda x: datetime.strptime(x['date'], DEFAULT_SERVER_DATE_FORMAT), reverse=False)

        balance_start = balance_end = None
        if transactions:
            if transactions[0]['balance'] is not None:
                balance_start = transactions[0]['balance']
                balance_end = transactions[-1]['balance']

            line_ids = []
            for trans in transactions:
                partner_id, ptn_account_number = get_partner_details(trans['partner_info'], trans['partner_bank_info'])
                ref = f"{trans['date']}/{trans['amount']}/{trans['label']}"

                line_ids.append({
                    'payment_ref': trans['label'],
                    'date': trans['date'],
                    'amount': trans['amount'],
                    'unique_import_id': ref,
                    'ref': trans['reference'] or ref,
                    'partner_id': partner_id,
                    'account_number': ptn_account_number,
                    'partner_bank_id': None,
                })

            bank_statements_data = {
                'name': os.path.splitext(file_name)[0],
                'balance_start': balance_start,
                'balance_end_real': balance_end,
                'transactions': line_ids,
                'date': transactions and transactions[-1]['date'] or None,
            }

        return currency_code, account_number, [bank_statements_data]

    except UserError:
        raise

    except Exception as e:
        _logger.exception(f"{attachment.name} _parse_bank_generic_xlsx_statement exception caught: {e}")
        return None

def _is_bank_generic_xlsx_statement_2(journal, attachment, xlsx_data_file):
    try:
        sheet_1 = xlsx_data_file._sheets[0]  # sheet
        
        if sheet_1._cells[(1,1)].value.strip() != 'Date':  # A1
            return False

        if not sheet_1._cells[(1,2)].value.strip().startswith('Debit'):  # B1
            return False
        
        if not sheet_1._cells[(1,3)].value.strip().startswith('Credit'):  # C1
            return False
        
        if sheet_1._cells[(1,4)].value.strip() != 'Balance':  # D1
            return False
        
        if sheet_1._cells[(1,5)].value.strip() != 'Partner':  # E1
            return False
        
        if sheet_1._cells[(1,6)].value.strip() != 'Bank Account Number':  # F1
            return False
        
        if sheet_1._cells[(1,7)].value.strip() != 'Reference':  # G1
            return False
        
        if sheet_1._cells[(1,8)].value.strip() != 'Label':  # H1
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_bank_generic_xlsx_statement_2 verification")
        return False

def _parse_bank_generic_xlsx_statement_2(journal, attachment, xlsx_data_file): 
    try:
        def clean_date(dt):
            if dt:
                if isinstance(dt, datetime):
                    dt = dt.strftime('%d/%m/%Y')
                dt = dt[:10]
                for dt_format in ('%d-%m-%Y', '%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d'):
                    try:
                        return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                    except ValueError:
                        pass
                raise UserError(_("Date with unknown format!"))
        
        ptn_cache = {}
        def get_partner_details(partner_info, partner_bank_info):
            if partner_info:
                partner_account = partner_bank_info
                partner_name = partner_info
                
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

        partner_info = False
        partner_bank_info = False
        reference = False

        table_row = 2 # table body first row
        table_column = 1 # table body first column
        transactions = []
        consumed_refs = set() # checks duplicates in same file

        while (table_row, table_column) in cells:
            transaction_date = clean_date(cells[(table_row, table_column)].value)

            if not transaction_date:
                table_row += 1
                continue
            
            try:
                debit_value = str(cells[(table_row, table_column + 1)].value)
                if debit_value == 'None':
                    debit = 0.0
                else:
                    debit = float(debit_value.replace(',', '') if cells[(table_row, table_column + 1)] else 0.0)
            except ValueError:
                raise UserError(_(f"Invalid debit value in row {table_row}: {cells[(table_row, table_column + 1)]}"))
            try:
                credit_value = str(cells[(table_row, table_column + 2)].value)
                if credit_value == 'None':
                    credit = 0.0
                else:
                    credit = float(credit_value.replace(',', '') if cells[(table_row, table_column + 2)] else 0.0)
            except ValueError:
                raise UserError(_(f"Invalid credit value in row {table_row}: {cells[(table_row, table_column + 2)]}"))

            amount = credit - debit
            balance_str = cells[(table_row, table_column + 3)].value
            if balance_str is not None:
                try:
                    balance = float(balance_str.replace(',', '')) if isinstance(balance_str, str) else float(balance_str or 0.0)
                except ValueError:
                    raise UserError(_(f"Invalid balance value in row {table_row}: {balance_str}"))
            
            if (table_row, table_column+7) in cells:
                label = cells[(table_row, table_column+6)].value
            else:
                raise UserError(_("Label is a required field and cannot be empty."))

            if cells.get((table_row, table_column + 4)):
                partner_info = cells[(table_row, table_column + 4)].value
            else:
                partner_info = None
            if cells.get((table_row, table_column + 5)):
                partner_bank_info = cells[(table_row, table_column+5)].value
            else:
                partner_bank_info = None
            if cells.get((table_row, table_column + 6)):
                reference = cells[(table_row, table_column+6)].value
            else:
                reference = None
            
            ref = f"{transaction_date}/{amount}/{label}"
            
            if ref in consumed_refs:
                raise UserError(_(f'Same transaction date, amount and reference found in the file. These need to be unique. Erroneous row: {table_row} - value: {transaction_date}'))
            else:
                consumed_refs.add(ref)
            
            transactions.append({
                'date': transaction_date,
                'amount': amount,
                'balance': balance,
                'label': label,
                'partner_info': partner_info,
                'partner_bank_info': partner_bank_info,
                'reference': reference
            })

            table_row += 1

        transactions.sort(key=lambda x: datetime.strptime(x['date'], DEFAULT_SERVER_DATE_FORMAT), reverse=False)

        balance_start = balance_end = None
        if transactions:
            if transactions[0]['balance'] is not None:
                balance_start = transactions[0]['balance']
                balance_end = transactions[-1]['balance']

            line_ids = []
            for trans in transactions:
                partner_id, ptn_account_number = get_partner_details(trans['partner_info'], trans['partner_bank_info'])
                ref = f"{trans['date']}/{trans['amount']}/{trans['label']}"

                line_ids.append({
                    'payment_ref': trans['label'],
                    'date': trans['date'],
                    'amount': trans['amount'],
                    'unique_import_id': ref,
                    'ref': trans['reference'] or ref,
                    'partner_id': partner_id,
                    'account_number': ptn_account_number,
                    'partner_bank_id': None,
                })

            bank_statements_data = {
                'name': os.path.splitext(file_name)[0],
                'balance_start': balance_start,
                'balance_end_real': balance_end,
                'transactions': line_ids,
                'date': transactions and transactions[-1]['date'] or None,
            }

        return currency_code, account_number, [bank_statements_data]

    except UserError:
        raise

    except Exception as e:
        _logger.exception(f"{attachment.name} _parse_bank_generic_xlsx_statement_2 exception caught: {e}")
        return None
