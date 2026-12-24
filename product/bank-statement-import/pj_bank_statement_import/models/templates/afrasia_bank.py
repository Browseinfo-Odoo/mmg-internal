# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['csv'].append((_is_afrasia_csv_statement, _parse_afrasia_csv_statement))

def _is_afrasia_csv_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        first_row = csv_reader_list[0]
        
        if first_row[0].strip() != 'Transaction_Date':
            return False
        
        if first_row[1].strip() != 'BeneficiaryAccountName':
            return False
        
        if first_row[2].strip() != 'Value_Date':
            return False
        
        if first_row[3].strip() != 'Description':
            return False
        
        if first_row[4].strip() != 'Transaction_Particular':
            return False
        
        if first_row[5].strip() != 'Reference':
            return False
        
        if first_row[6].strip() != 'DebitAmount':
            return False
        
        if first_row[7].strip() != 'CreditAmount':
            return False
        
        if first_row[8].strip() != 'Balance':
            return False
        
        return True
    
    except:
        _logger.exception(f"{attachment.name} failed the _is_afrasia_csv_statement verification")
        return False

def _parse_afrasia_csv_statement(journal, attachment, csv_data_file):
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
                return float(numb.replace(',','.'))
            else:
                return 0.0
        

        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        file_name = attachment.name
        
        account_number = None

        table_row = 2
        table_column = 0 

        if len(csv_reader_list) > 1:
            first_row = csv_reader_list[1]
            last_row = csv_reader_list[-1]
        else:
            first_row = last_row = None

        first_balance = first_row and float(first_row[8].replace(',', '')) or 0.0
        balance_end = last_row and clean_float(last_row[8]) or 0.0

        currency_code = None

        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': first_balance,
                                'balance_end_real': balance_end,
                                'transactions': line_ids,
                                'date': clean_date(first_row[0] or first_row[2]),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_reader_list[table_row:-1], start=1):
            transaction_datetime = data_row[table_column]
            
            if not transaction_datetime:
                table_row += 1
                continue
            
            description = data_row[table_column+3]
            particulars = data_row[table_column+4]
            transaction_ref = data_row[table_column+5]

            debit = float(data_row[table_column + 6].replace(',', '') if data_row[table_column + 6] else 0.0)
            credit = float(data_row[table_column + 7].replace(',', '') if data_row[table_column + 7] else 0.0)
            amount = credit - debit
            balance = float(data_row[table_column + 8].replace(',', '') if data_row[table_column + 8] else 0.0)

            ref = f'{transaction_datetime} - {description} - {transaction_ref} - {amount} - {balance}'
            
            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction description [{description}] and datetime [{transaction_datetime}] and transaction reference [{transaction_ref}], row {idx}.'))
            else:
                consumed_refs.add(ref)
            
            line_ids.append({
                'payment_ref': particulars,
                'date': clean_date(transaction_datetime),
                'amount': amount,
                'unique_import_id': ref,
                'ref': ref,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            table_row += 1

        bank_statements_data['balance_end_real'] = balance_end
            
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_afrasia_csv_statement exception caught")
        return None
        