# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['csv'] += [
        (_is_orange_csv_statement, _parse_orange_csv_statement),
        (_is_orange_csv_statement_2, _parse_orange_csv_statement_2)
    ]

def _is_orange_csv_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=';')
        csv_reader_list = list(csv_reader)
        first_row = csv_reader_list[0]
        if first_row[0].strip() != 'TRANSFER_DATE':
            return False
        if first_row[1].strip() != 'TRANSFER_ID':
            return False
        if first_row[2].strip() != 'MSISDN':
            return False
        if first_row[3].strip() != 'REFERENCE_NUMBER':
            return False
        if first_row[4].strip() != 'STATEMENT':
            return False
        if first_row[5].strip() != 'TRANSFER_AMOUNT':
            return False
        if first_row[6].strip() != 'CREDIT':
            return False
        if first_row[7].strip() != 'DEBIT':
            return False
        if first_row[8].strip() != 'FEES':
            return False
        if first_row[9].strip() != 'PREVIOUS_BALANCE':
            return False
        if first_row[10].strip() != 'POST_BALANCE':
            return False
        return True
    except:
        _logger.exception(f"{attachment.name} failed the _is_orange_csv_statement verification")
        return False

def _parse_orange_csv_statement(journal, attachment, csv_data_file):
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
        csv_reader = csv.reader(csv_data_file, delimiter=';')
        csv_file_data = list(csv_reader)
        
        account_number = None
        currency_code = None
        file_name = attachment.name
        
        if len(csv_file_data) > 1:
            first_row = csv_file_data[1]
            last_row = csv_file_data[-1]
        else:
            first_row = last_row = None
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': first_row and clean_float(first_row[9]),
                                'balance_end_real': last_row and clean_float(last_row[10]),
                                'date': last_row and clean_date(last_row[0]),
                                'transactions': line_ids,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_file_data[1:], start=2):
            trans_date = clean_date(data_row[0])
            trans_idx = data_row[1]
            description = data_row[4]
            description_split = description.split(' ')
            trans_type = len(description_split) > 2 and description_split[2] or description
            credit = clean_float(data_row[6])
            debit = clean_float(data_row[7])
            fees = clean_float(data_row[8])
            
            if trans_idx in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{trans_idx}] on file, row {idx}.'))
            else:
                consumed_refs.add(trans_idx)
            
            line_ids.append({
                'payment_ref': f"{trans_type} - {trans_idx} - {description}",
                'date': trans_date,
                'amount': credit - debit,
                'unique_import_id': trans_idx,
                'ref': trans_idx,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            if fees:
                line_ids.append({
                    'payment_ref': 'Bank Charges',
                    'date': trans_date,
                    'amount': fees * -1,
                    'unique_import_id': trans_idx + '-fee',
                    'ref': trans_idx + '-fee',
                    'partner_id': None,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_orange_csv_statement exception caught")
        return None
    
def _is_orange_csv_statement_2(self, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=';')
        csv_reader_list = list(csv_reader)
        first_row = csv_reader_list[0]
        if first_row[0].strip() != 'TRANSFER_DATE':
            return False
        if first_row[1].strip() != 'TRANSFER_STATUS':
            return False
        if first_row[2].strip() != 'TRANSFER_ID':
            return False
        if first_row[3].strip() != 'ORDER_ID':
            return False
        if first_row[4].strip() != 'MSISDN':
            return False
        if first_row[5].strip() != 'REFERENCE_NUMBER':
            return False
        if first_row[6].strip() != 'STATEMENT':
            return False
        if first_row[7].strip() != 'TRANSFER_AMOUNT':
            return False
        if first_row[8].strip() != 'CREDIT':
            return False
        if first_row[9].strip() != 'DEBIT':
            return False
        if first_row[10].strip() != 'FEES':
            return False
        if first_row[11].strip() != 'PREVIOUS_BAL':
            return False
        if first_row[12].strip() != 'AFTER_BAL':
            return False
        if first_row[13].strip() != 'REMARKS':
            return False
        if first_row[14].strip() != 'FTXN_ID':
            return False
        return True
    except:
        _logger.exception(f"{attachment.name} failed the _is_orange_csv_statement_2 verification")
        return False

def _parse_orange_csv_statement_2(self, attachment, csv_data_file):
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
        csv_reader = csv.reader(csv_data_file, delimiter=';')
        csv_file_data = list(csv_reader)
        
        account_number = None
        currency_code = None
        file_name = attachment.name
        
        if len(csv_file_data) > 1:
            first_row = csv_file_data[1]
            last_row = csv_file_data[-1]
        else:
            first_row = last_row = None
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': first_row and clean_float(first_row[11]),
                                'balance_end_real': last_row and clean_float(last_row[12]),
                                'date': last_row and clean_date(last_row[0]),
                                'transactions': line_ids,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_file_data[1:], start=2):
            trans_date = clean_date(data_row[0])
            trans_idx = data_row[2]
            description = data_row[6]
            description_split = description.split(' ')
            trans_type = len(description_split) > 2 and description_split[2] or description
            credit = clean_float(data_row[8])
            debit = clean_float(data_row[9])
            fees = clean_float(data_row[10])
            
            if trans_idx in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{trans_idx}] on file, row {idx}.'))
            else:
                consumed_refs.add(trans_idx)
            
            line_ids.append({
                'payment_ref': f"{trans_type} - {trans_idx} - {description}",
                'date': trans_date,
                'amount': credit - debit,
                'unique_import_id': trans_idx,
                'ref': trans_idx,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            if fees:
                line_ids.append({
                    'payment_ref': 'Bank Charges',
                    'date': trans_date,
                    'amount': fees * -1,
                    'unique_import_id': trans_idx + '-fee',
                    'ref': trans_idx + '-fee',
                    'partner_id': None,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_orange_csv_statement_2 exception caught")
        return None