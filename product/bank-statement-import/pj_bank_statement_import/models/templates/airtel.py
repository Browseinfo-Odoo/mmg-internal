# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['csv'] += [
        (_is_airtel_csv_statement, _parse_airtel_csv_statement),
        (_is_airtel_extended_csv_statement, _parse_airtel_extended_csv_statement),
        (_is_airtel_extended_csv_statement_2, _parse_airtel_extended_csv_statement_2),
    ]

def _is_airtel_csv_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        first_row = csv_reader_list[0]
        
        if first_row[0].strip() != 'Date & Time':
            return False
        
        if first_row[1].strip() != 'Service':
            return False
        
        if first_row[2].strip() != 'Txn ID':
            return False
        
        if first_row[3].strip() != 'Receiver':
            return False
        
        if first_row[4].strip() != 'Sender':
            return False
        
        if first_row[5].strip() != 'Net Amount':
            return False
        
        if first_row[6].strip() != 'Memo':
            return False
        
        if first_row[7].strip() != 'Status':
            return False
        
        if first_row[8].strip() != 'Merchant Previous Balance':
            return False
        
        if first_row[9].strip() != 'Merchant Post Balance':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_airtel_csv_statement verification")
        return False

def _parse_airtel_csv_statement(journal, attachment, csv_data_file):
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
        def get_partner_details(ptn_name, ptn_account_number):
            if ptn_account_number:
                if ptn_account_number in ptn_cache:
                    return ptn_cache[ptn_account_number]
                
                journal._cr.execute("SELECT id FROM res_partner WHERE (company_id IS NULL OR company_id = %s) AND (phone = %s OR mobile = %s)", (journal.company_id.id, ptn_account_number, ptn_account_number))
                ptn_tlp = journal._cr.fetchone()
                if ptn_tlp and ptn_tlp[0]:
                    ptn_cache[ptn_account_number] = ptn_tlp[0]
                    return ptn_cache[ptn_account_number]
                
                else:
                    ptn_cache[ptn_account_number] = False
            
            if ptn_name:
                if ptn_name in ptn_cache:
                    return ptn_cache[ptn_name]
                
                journal._cr.execute("SELECT id FROM res_partner WHERE (company_id IS NULL OR company_id = %s) AND name ILIKE %s", (journal.company_id.id, ptn_name))
                ptn_tlp = journal._cr.fetchone()
                if ptn_tlp and ptn_tlp[0]:
                    ptn_cache[ptn_name] = ptn_tlp[0]
                    return ptn_cache[ptn_name]
                
                else:
                    ptn_cache[ptn_name] = False
            
            return False
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_data = list(csv_reader)
        
        account_number = None
        currency_code = None
        balance_start = None
        statement_date = None
        file_name = attachment.name
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': len(csv_file_data) > 1 and float(csv_file_data[1][9]) or None,
                                'transactions': line_ids,
                                'date': statement_date,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_file_data[1:], start=2):
            trans_date = clean_date(data_row[0])
            trans_type = data_row[1]
            trans_idx = data_row[2]
            # receiver_number = data_row[3] # comes deformed, converted to int like 2.56709E+11
            # sender_number = data_row[4] # comes deformed, converted to int like 2.56709E+11
            net_amount = float(data_row[5])
            description = data_row[6]
            trans_status = data_row[7]
            pre_balance = float(data_row[8])
            # post_balance = float(data_row[9])
            
            if trans_type not in ['Merchant Payment', 'Allocation Transfer']:
                raise UserError(_(f"Unknown transaction type '{trans_type}' on line {idx}. Please get in touch with Advance Insight support team."))
            
            if trans_status != 'COMPLETED':
                continue
            
            if trans_idx in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{trans_idx}] on file, row {idx}.'))
            else:
                consumed_refs.add(trans_idx)
            
            #if trans_type in ['Merchant Payment']: # commented until contact numbers format are corrected
            #    if not account_number:
            #        account_number = receiver_number
            #    ptn_account_number = sender_number
            
            description_split = description.split('/Customer Name:')
            if len(description_split) > 1:
                partner_name = description_split[1]
            else:
                partner_name = None
            
            partner_id = get_partner_details(partner_name, None)
            
            line_ids.append({
                'payment_ref': f"{trans_type} - {trans_idx} - {description}",
                'date': trans_date,
                'amount': net_amount,
                'unique_import_id': trans_idx,
                'ref': trans_idx,
                'partner_id': partner_id,
                'account_number': None, #ptn_account_number,
                'partner_bank_id': None,
            })
            
            balance_start = pre_balance
            statement_date = trans_date
        
        bank_statements_data.update({
            'balance_start': balance_start,
            'date': statement_date
        })
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_airtel_csv_statement exception caught")
        return None

def _is_airtel_extended_csv_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        first_row = csv_reader_list[0]
        
        if first_row[0].strip() != 'Transaction ID':
            return False
        
        if first_row[1].strip() != 'External Reference':
            return False
        
        if first_row[2].strip() != 'Transaction Date':
            return False
        
        if first_row[3].strip() != 'Sender Mobile Number':
            return False
        
        if first_row[4].strip() != 'Receiver Mobile Number':
            return False
        
        if first_row[5].strip() != 'Transaction Amount':
            return False
        
        if first_row[6].strip() != 'Previous Balance':
            return False
        
        if first_row[7].strip() != 'Post Balance':
            return False
        
        if first_row[8].strip() != 'Service Type':
            return False
        
        if first_row[9].strip() != 'Status':
            return False
        
        if first_row[10].strip() != 'Charges':
            return False
        
        if first_row[11].strip() != 'Employee Detail':
            return False
        
        if first_row[12].strip() != 'Payer Details':
            return False
        
        if first_row[13].strip() != 'Approved value':
            return False
        
        if first_row[14].strip() != 'Transaction Type':
            return False
                    
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_airtel_extended_csv_statement verification")
        return False

def _parse_airtel_extended_csv_statement(journal, attachment, csv_data_file):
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
        def get_partner_details(ptn_name, ptn_account_number):
            if ptn_account_number:
                if ptn_account_number in ptn_cache:
                    return ptn_cache[ptn_account_number]
                
                journal._cr.execute("SELECT id FROM res_partner WHERE (company_id IS NULL OR company_id = %s) AND (phone = %s OR mobile = %s)", (journal.company_id.id, ptn_account_number, ptn_account_number))
                ptn_tlp = journal._cr.fetchone()
                if ptn_tlp and ptn_tlp[0]:
                    ptn_cache[ptn_account_number] = ptn_tlp[0]
                    return ptn_cache[ptn_account_number]
                
                else:
                    ptn_cache[ptn_account_number] = False
            
            if ptn_name:
                if ptn_name in ptn_cache:
                    return ptn_cache[ptn_name]
                
                journal._cr.execute("SELECT id FROM res_partner WHERE (company_id IS NULL OR company_id = %s) AND name ILIKE %s", (journal.company_id.id, ptn_name))
                ptn_tlp = journal._cr.fetchone()
                if ptn_tlp and ptn_tlp[0]:
                    ptn_cache[ptn_name] = ptn_tlp[0]
                    return ptn_cache[ptn_name]
                
                else:
                    ptn_cache[ptn_name] = False
            
            return False
        
        def clean_float(numb):
            if numb:
                return float(numb.replace(',',''))
            else:
                return 0.0
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_data = list(csv_reader)
        
        account_number = None
        currency_code = None
        balance_start = None
        file_name = attachment.name
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': len(csv_file_data) > 1 and clean_float(csv_file_data[1][7]) or None,
                                'transactions': line_ids,
                                'date': len(csv_file_data) > 1 and clean_date(csv_file_data[1][2]) or None,
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_file_data[1:], start=2):
            trans_idx = data_row[0]
            ext_ref = data_row[1]
            trans_date = clean_date(data_row[2])
            sender_number = data_row[3]
            # receiver_number = data_row[4]
            amount = clean_float(data_row[5])
            pre_balance = clean_float(data_row[6])
            # post_balance = clean_float(data_row[7])
            service_type = data_row[8]
            trans_status = data_row[9]
            charges = clean_float(data_row[10])
            # employee_detail = data_row[11]
            payer_details = data_row[12]
            # approved_amount = clean_float(data_row[13])
            # trans_type = data_row[13]
            
            partner_name = None
            partner_id = None
            ptn_account_number = None
            
            if service_type in ('Merchant Payment', 'Allocation Transfer'):
                if payer_details:
                    payer_details_split = payer_details.split(' (')
                    if len(payer_details_split) == 2:
                        partner_name = payer_details_split[0]
                        ptn_account_number = payer_details_split[1].replace(')','')
                        partner_id = get_partner_details(partner_name, ptn_account_number)
            
            elif service_type in ('ChannelWallet To Bank Transfer',):
                amount *= -1
                
            else:
                raise UserError(_(f"Unknown service type '{service_type}' on line {idx}. Please get in touch with Advance Insight support team."))
            
            if trans_status != 'Transaction Success':
                continue
            
            if trans_idx in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{trans_idx}] on file, row {idx}.'))
            else:
                consumed_refs.add(trans_idx)
            
            payment_ref = f"{sender_number}{partner_name and (' - ' + partner_name) or ''} - {trans_idx} - {ext_ref}"
            
            if amount != 0.0:
                line_ids.append({
                    'payment_ref': payment_ref,
                    'date': trans_date,
                    'amount': amount,
                    'unique_import_id': trans_idx,
                    'ref': trans_idx,
                    'partner_id': partner_id,
                    'account_number': None, #ptn_account_number,
                    'partner_bank_id': None,
                })
            
            if charges != 0.0:
                line_ids.append({
                    'payment_ref': 'Bank Charges',
                    'date': trans_date,
                    'amount': charges * -1,
                    'unique_import_id': trans_idx + '-fee',
                    'ref': trans_idx + '-fee',
                    'partner_id': partner_id,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
            balance_start = pre_balance
        
        bank_statements_data['balance_start'] = balance_start
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_airtel_extended_csv_statement exception caught")
        return None

def _is_airtel_extended_csv_statement_2(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_reader_list = list(csv_reader)
        first_row = csv_reader_list[0]
        
        if first_row[0].strip() != 'Transaction ID':
            return False
        
        if first_row[1].strip() != 'External Reference':
            return False
        
        if first_row[2].strip() != 'Transaction Date':
            return False
        
        if first_row[3].strip() != 'Sender Mobile Number':
            return False
        
        if first_row[4].strip() != 'Receiver Mobile Number':
            return False
        
        if first_row[5].strip() != 'Transaction Amount':
            return False
        
        if first_row[6].strip() != 'Previous Balance':
            return False
        
        if first_row[7].strip() != 'Post Balance':
            return False
        
        if first_row[8].strip() != 'Service Type':
            return False
        
        if first_row[9].strip() != 'Status':
            return False
        
        if first_row[10].strip() != 'External Transaction Id':
            return False
        
        if first_row[11].strip() != 'Service Charge':
            return False
        
        if first_row[12].strip() != 'Employee Detail':
            return False
        
        if first_row[13].strip() != 'Payer Details':
            return False
        
        if first_row[14].strip() != 'Approved value':
            return False
                    
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_airtel_extended_csv_statement_2 verification")
        return False

def _parse_airtel_extended_csv_statement_2(journal, attachment, csv_data_file):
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
        def get_partner_details(ptn_name, ptn_account_number):
            if ptn_account_number:
                if ptn_account_number in ptn_cache:
                    return ptn_cache[ptn_account_number]
                
                journal._cr.execute("SELECT id FROM res_partner WHERE (company_id IS NULL OR company_id = %s) AND (phone = %s OR mobile = %s)", (journal.company_id.id, ptn_account_number, ptn_account_number))
                ptn_tlp = journal._cr.fetchone()
                if ptn_tlp and ptn_tlp[0]:
                    ptn_cache[ptn_account_number] = ptn_tlp[0]
                    return ptn_cache[ptn_account_number]
                
                else:
                    ptn_cache[ptn_account_number] = False
            
            if ptn_name:
                if ptn_name in ptn_cache:
                    return ptn_cache[ptn_name]
                
                journal._cr.execute("SELECT id FROM res_partner WHERE (company_id IS NULL OR company_id = %s) AND name ILIKE %s", (journal.company_id.id, ptn_name))
                ptn_tlp = journal._cr.fetchone()
                if ptn_tlp and ptn_tlp[0]:
                    ptn_cache[ptn_name] = ptn_tlp[0]
                    return ptn_cache[ptn_name]
                
                else:
                    ptn_cache[ptn_name] = False
            
            return False
        
        def clean_float(numb):
            if numb:
                return float(numb.replace(',',''))
            else:
                return 0.0
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_data = list(csv_reader)
        
        account_number = None
        currency_code = None
        balance_start = None
        file_name = attachment.name
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': len(csv_file_data) > 1 and clean_float(csv_file_data[1][7]) or None,
                                'transactions': line_ids,
                                'date': len(csv_file_data) > 1 and clean_date(csv_file_data[1][2]) or None,
                                }
        
        consumed_refs = set()
        
        for idx, data_row in enumerate(csv_file_data[1:], start=2):
            trans_idx = data_row[0]
            ext_ref = data_row[1]
            trans_date = clean_date(data_row[2])
            sender_number = data_row[3]
            amount = clean_float(data_row[5])
            pre_balance = clean_float(data_row[6])
            service_type = data_row[8]
            trans_status = data_row[9]
            charges = clean_float(data_row[11])
            payer_details = data_row[13]
            
            partner_name = None
            partner_id = None
            ptn_account_number = None
            
            if service_type in ('Merchant Payment', 'Allocation Transfer'):
                if payer_details:
                    payer_details_split = payer_details.split(' (')
                    if len(payer_details_split) == 2:
                        partner_name = payer_details_split[0]
                        ptn_account_number = payer_details_split[1].replace(')','')
                        partner_id = get_partner_details(partner_name, ptn_account_number)
            
            elif service_type in ('ChannelWallet To Bank Transfer',):
                amount *= -1
                
            else:
                raise UserError(_(f"Unknown service type '{service_type}' on line {idx}. Please get in touch with Advance Insight support team."))
            
            if trans_status != 'Transaction Success':
                continue
            
            if trans_idx in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{trans_idx}] on file, row {idx}.'))
            else:
                consumed_refs.add(trans_idx)
            
            payment_ref = f"{sender_number}{partner_name and (' - ' + partner_name) or ''} - {trans_idx} - {ext_ref}"
            
            if amount != 0.0:
                line_ids.append({
                    'payment_ref': payment_ref,
                    'date': trans_date,
                    'amount': amount,
                    'unique_import_id': trans_idx,
                    'ref': trans_idx,
                    'partner_id': partner_id,
                    'account_number': None, #ptn_account_number,
                    'partner_bank_id': None,
                })
            
            if charges != 0.0:
                line_ids.append({
                    'payment_ref': 'Bank Charges',
                    'date': trans_date,
                    'amount': charges * -1,
                    'unique_import_id': trans_idx + '-fee',
                    'ref': trans_idx + '-fee',
                    'partner_id': partner_id,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
            balance_start = pre_balance
        
        bank_statements_data['balance_start'] = balance_start
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_airtel_extended_csv_statement_2 exception caught")
        return None
    