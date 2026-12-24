# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['csv'].append((_is_standard_chartered_csv_statement, _parse_standard_chartered_csv_statement))

def _is_standard_chartered_csv_statement(self, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        first_row = csv_reader_list[0]
        if first_row[0].strip().replace('\ufeff', '') != 'Account Number':
            return False
        if first_row[1].strip() != 'Account Name':
            return False
        if first_row[2].strip() != 'Address':
            return False
        if first_row[3].strip() != 'Currency':
            return False
        if first_row[4].strip() != 'Date':
            return False
        if first_row[5].strip() != 'Description':
            return False
        if first_row[6].strip() != 'Withdrawal':
            return False
        if first_row[7].strip() != 'Deposit':
            return False
        if first_row[8].strip() != 'Balance':
            return False
        return True
    except:
        _logger.exception(f"{attachment.name} failed the _is_standard_chartered_csv_statement verification")
        return False

def _parse_standard_chartered_csv_statement(self, attachment, csv_data_file):
    try:
        def clean_date(dt):
            dt = dt[:11]
            dt_format = '%d %b %Y'
            try:
                return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
            except ValueError:
                raise UserError(_(f"Date '{dt}' with unknown format!"))
        
        def clean_float(numb):
            if numb:
                return float(numb.replace(',',''))
            else:
                return 0.0
            
        def extract_transaction_reference(description):
            patterns = [
                r'\bST\d{6,}\b',
                r'\bPIBCNG\d+\b', 
                r'\b\d{12,}\b'
            ]
            for pattern in patterns:
                match = re.search(pattern, description)
                if match:
                    return match.group(0)
            # if no match, take the entire description text
            return description
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        file_name = attachment.name
        
        account_number = None

        table_row = 1

        if len(csv_reader_list) > 1:
            first_row = csv_reader_list[1]
            last_row = csv_reader_list[-1]
        else:
            first_row = last_row = None

        first_balance = first_row and clean_float(first_row[8]) or 0.0
        balance_end = last_row and clean_float(last_row[8]) or 0.0

        currency_code = None

        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': first_balance,
                                'balance_end_real': balance_end,
                                'transactions': line_ids,
                                'date': clean_date(first_row[4]),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_reader_list[table_row:-1], start=1):
            transaction_datetime = data_row[4]
            
            if not transaction_datetime:
                table_row += 1
                continue
            
            t_currency_code = data_row[3]
            if t_currency_code:
                if not currency_code:
                    currency_code = t_currency_code
                elif currency_code != t_currency_code:
                    raise UserError(_(f"There are multiple currencies on the statement which is not allowed."))
            
            description = data_row[5]
            transaction_ref = extract_transaction_reference(description)

            debit = clean_float(data_row[6])
            credit = clean_float(data_row[7])
            amount = credit - debit
            balance = clean_float(data_row[8])

            ref = f'{transaction_datetime} - {transaction_ref} - {amount} - {balance}'
            
            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction description [{description}] and datetime [{transaction_datetime}] and transaction reference [{transaction_ref}], row {idx}.'))
            else:
                consumed_refs.add(ref)
            
            line_ids.append({
                'payment_ref': transaction_ref,
                'date': clean_date(transaction_datetime),
                'amount': amount,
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
        _logger.exception(f"{attachment.name} _parse_standard_chartered_csv_statement exception caught")
        return None