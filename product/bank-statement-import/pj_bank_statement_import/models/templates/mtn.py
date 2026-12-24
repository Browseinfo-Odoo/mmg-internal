# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['csv'] += [
        (_is_mtn_momo_statement, _parse_mtn_momo_statement),
        (_is_extended_mtn_momo_statement, _parse_extended_mtn_momo_statement),
        (_is_extended_mtn_momo_statement_2, _parse_extended_mtn_momo_statement_2),
        (_is_extended_mtn_momo_statement_3, _parse_extended_mtn_momo_statement_3),
    ]

def _is_mtn_momo_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_row_1 = list(csv_reader)[0]
        
        if csv_file_row_1[0] != 'Id':
            return False
        
        if csv_file_row_1[1] != 'Date':
            return False
        
        if csv_file_row_1[2] != 'Type':
            return False
        
        if csv_file_row_1[3] != 'From':
            return False
        
        if csv_file_row_1[4] != 'To':
            return False
        
        if csv_file_row_1[5] != 'Amount':
            return False
        
        if csv_file_row_1[6] != 'Currency':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the mtn_momo verification")
        return False

def _parse_mtn_momo_statement(journal, attachment, csv_data_file):
    try:
        def clean_number(numb):
            return numb.replace('FRI:','').replace('/MM','').replace('/MSISDN','')
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_data = list(csv_reader)[1:]
        
        first_row = csv_file_data[0]
        
        mm_from = clean_number(first_row[3])
        mm_to = clean_number(first_row[4])
        
        account_number = journal.bank_account_id.acc_number
        if not account_number or account_number not in (mm_from, mm_to):
            raise UserError(_(f"The journal '{journal.display_name}' needs to have the account number set as '{mm_from}' or as '{mm_to}' to be able import this statement. You can configure the bank account number of this journal on it form view."))
        
        currency_code = None
        file_name = attachment.name
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': None,
                                'balance_end_real': None,
                                'transactions': line_ids,
                                'date': first_row[1][:10],
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_file_data, start=1):
            momo_id = data_row[0]
            momo_datetime = data_row[1]
            momo_type = data_row[2]
            momo_from = data_row[3]
            momo_to = data_row[4]
            momo_amount = float(data_row[5])
            momo_currency = data_row[6]
            
            if not currency_code:
                journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (momo_currency,))
                if journal._cr.fetchone():
                    currency_code = momo_currency
            elif currency_code != momo_currency:
                raise UserError(_(f"The statement has multiple currencies on its lines! Odoo import bank statement only accepts statements with one currency!"))
            
            momo_from_clean = clean_number(momo_from)
            momo_to_clean = clean_number(momo_to)
            
            if account_number not in (momo_from_clean, momo_to_clean):
                raise UserError(_(f"The statement line # {idx} doesn't have the expected account number {account_number} on neither the origin nor the destination of the transaction."))
            
            if momo_type == 'Payment':
                sign = 1
            elif momo_type == 'Payment fee':
                sign = -1
            else:
                raise UserError(_(f"Unexpected payment type received [{momo_type}]! Only the payment types {', '.join(['Payment','Payment fee'])} are known and expected on this import statement template."))
            
            if momo_from_clean == account_number and sign == 1:
                sign *= -1
            
            ref = f'{momo_type} {momo_id}'
            
            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{momo_id}] and type [{momo_type}], row {idx}.'))
            else:
                consumed_refs.add(ref)
            
            line_ids.append({
                'payment_ref': ref,
                'date': momo_datetime[:10],
                'amount': momo_amount * sign,
                'unique_import_id': ref,
                'ref': momo_id,
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_mtn_momo_statement exception caught")
        return None

def _is_extended_mtn_momo_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_row_1 = list(csv_reader)[0]
        
        if csv_file_row_1[0] != 'Id':
            return False
        
        if csv_file_row_1[1] != 'External Transaction Id':
            return False
        
        if csv_file_row_1[2] != 'Date':
            return False
        
        if csv_file_row_1[3] != 'Status':
            return False
        
        if csv_file_row_1[4] != 'Type':
            return False
        
        if csv_file_row_1[5] != 'Provider Category':
            return False
        
        if csv_file_row_1[6] != 'Information':
            return False
        
        if csv_file_row_1[7] != 'Note/Message':
            return False
        
        if csv_file_row_1[8] != 'From':
            return False
        
        if csv_file_row_1[9] != 'From Name':
            return False
        
        if csv_file_row_1[10] != 'From Handler Name':
            return False
        
        if csv_file_row_1[11] != 'To':
            return False
        
        if csv_file_row_1[12] != 'To Name':
            return False
        
        if csv_file_row_1[13] != 'To Handler Name':
            return False
        
        if csv_file_row_1[14] != 'Initiated By':
            return False
        
        if csv_file_row_1[15] != 'On Behalf Of':
            return False
        
        if csv_file_row_1[16] != 'Amount':
            return False
        
        if csv_file_row_1[17] != 'Currency':
            return False
        
        if csv_file_row_1[18] != 'External Amount':
            return False
        
        if csv_file_row_1[19] != 'Currency':
            return False
        
        if csv_file_row_1[20] != 'External FX Rate':
            return False
        
        if csv_file_row_1[21] != 'External Service Provider':
            return False
        
        if csv_file_row_1[22] != 'Fee':
            return False
        
        if csv_file_row_1[23] != 'Currency':
            return False
        
        if csv_file_row_1[24] != 'Discount':
            return False
        
        if csv_file_row_1[25] != 'Currency':
            return False
        
        if csv_file_row_1[26] != 'Promotion':
            return False
        
        if csv_file_row_1[27] != 'Currency':
            return False
        
        if csv_file_row_1[28] != 'Coupon':
            return False
        
        if csv_file_row_1[29] != 'Currency':
            return False
        
        if csv_file_row_1[30] != 'Balance':
            return False
        
        if csv_file_row_1[31] != 'Currency':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} _is_extended_mtn_momo_statement exception caught")
        return False

def _parse_extended_mtn_momo_statement(journal, attachment, csv_data_file):
    try:
        def clean_number(numb):
            return numb.replace('FRI:','').replace('/MM','').replace('/MSISDN','').replace('@bok.bank/SP','')
        
        def clean_date(dt):
            dt = dt.strip()
            for dt_format in ('%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d', '%d-%m-%Y'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_("Date with unknown format!"))
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_data = list(csv_reader)[1:]
        
        first_row = csv_file_data[0]
        file_name = attachment.name
        
        #mm_from = clean_number(first_row[8])
        #mm_to = clean_number(first_row[11])
        
        account_number = None
        
        #if mm_to == 'HE@HE.sp1/SP' or mm_from == 'HE@HE.sp1/SP':
        #    comp_account_number = 'HE@HE.sp1/SP'
        #else:
        #    comp_account_number = account_number
        
        #if not comp_account_number or comp_account_number not in (mm_from, mm_to):
        #    raise UserError(_(f"The journal '{journal.display_name}' needs to have the account number set as '{mm_from}' or as '{mm_to}' to be able import this statement. You can configure the bank account number of this journal on it form view."))
        
        ptn_cache = {}
        def get_partner_id(partner_name):
            if partner_name:
                if partner_name in ptn_cache:
                    return ptn_cache[partner_name]
                 
                journal._cr.execute("SELECT id FROM res_partner WHERE name ILIKE %s AND (company_id IS NULL OR company_id = %s)", (partner_name, journal.company_id.id))
                ptn_tlp = journal._cr.fetchone()
                if ptn_tlp and ptn_tlp[0]:
                    ptn_cache[partner_name] = ptn_tlp[0]
                    return ptn_cache[partner_name]
                else:
                    ptn_cache[partner_name] = False
            
            return False
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': None,
                                'balance_end_real': float(first_row[30] or 0.0),
                                'transactions': line_ids,
                                'date': clean_date(first_row[2][:10]),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        balance_start = 0.0
        currency_code = None
        
        for idx, data_row in enumerate(csv_file_data, start=1):
            momo_id = data_row[0]
            # momo_external_id = data_row[1]
            momo_datetime = data_row[2]
            momo_status = data_row[3]
            momo_type = data_row[4]
            momo_note = data_row[7]
            momo_from = data_row[8]
            # momo_to = data_row[11]
            momo_amount = float(data_row[16] or 0.0)
            momo_amount_currency = data_row[17]
            momo_fee_amount = float(data_row[22] or 0.0)
            momo_fee_currency = data_row[23]
            momo_balance_amount = float(data_row[30] or 0.0)
            
            momo_from_clean = clean_number(momo_from)
            # momo_to_clean = clean_number(momo_to)
            
            if momo_status != 'Successful':
                continue
            
            if momo_type not in ['External payment', 'Withdrawal', 'Debit', 'Transfer']:
                raise UserError(_(f"Unknown transaction type '{momo_type}' on line {idx+1}. Please get in touch with Advance Insight support team."))
            
            #if comp_account_number not in (momo_from_clean, momo_to_clean):
            #    raise UserError(_(f"The statement line # {idx+1} doesn't have the expected account number {comp_account_number} on neither the origin nor the destination of the transaction."))
            
            if not currency_code:
                journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (momo_amount_currency,))
                if journal._cr.fetchone():
                    currency_code = momo_amount_currency
            
            elif currency_code != momo_amount_currency or currency_code != momo_fee_currency:
                raise UserError(_(f"The statement has multiple currencies on its lines! Odoo import bank statement only accepts statements with one currency!"))
            
            ref = f'{momo_type} {momo_id}'
            
            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction ID [{momo_id}] and type [{momo_type}], row {idx+1}.'))
            else:
                consumed_refs.add(ref)
            
            # FROM
            partner_name = data_row[9]
            ptn_account_number = momo_from_clean
            
            # TO
            # partner_name = data_row[12]
            # account_number = momo_to_clean
            
            if ptn_account_number:
                if ptn_account_number.startswith('256'):
                    ptn_account_number = ptn_account_number[3:]
            
            transaction_date = clean_date(momo_datetime[:10])
            partner_id = get_partner_id(partner_name)
            
            trans_name = f"{ptn_account_number} - {partner_name} - {momo_id} - {momo_note or momo_type}"
            
            if momo_fee_amount:
                line_ids.append({
                    'payment_ref': 'Bank Charges',
                    'date': transaction_date,
                    'amount': momo_fee_amount * -1,
                    'unique_import_id': f"{momo_id}-fee",
                    'ref': f"{momo_id}-fee",
                    'partner_id': None,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
            if momo_amount:
                line_ids.append({
                    'payment_ref': trans_name,
                    'date': transaction_date,
                    'amount': momo_amount,
                    'unique_import_id': momo_id,
                    'ref': momo_id,
                    'partner_id': partner_id,
                    'account_number': None, #ptn_account_number,
                    'partner_bank_id': None,
                })
            
            balance_start = momo_balance_amount - momo_amount - momo_fee_amount
        
        bank_statements_data['balance_start'] = balance_start
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_extended_mtn_momo_statement exception caught")
        return None

def _is_extended_mtn_momo_statement_2(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_row_1 = list(csv_reader)[0]
        
        if csv_file_row_1[0] != 'Id':
            return False
        
        if csv_file_row_1[1] != 'External id':
            return False
        
        if csv_file_row_1[2] != 'Date':
            return False
        
        if csv_file_row_1[3] != 'Status':
            return False
        
        if csv_file_row_1[4] != 'Type':
            return False
        
        if csv_file_row_1[6] != 'From':
            return False
        
        if csv_file_row_1[7] != 'From account':
            return False
        
        if csv_file_row_1[8] != 'From name':
            return False
        
        if csv_file_row_1[9] != 'From handler name':
            return False
        
        if csv_file_row_1[10] != 'To':
            return False
        
        if csv_file_row_1[11] != 'To account':
            return False
        
        if csv_file_row_1[12] != 'To name':
            return False
        
        if csv_file_row_1[13] != 'To handler name':
            return False
        
        if csv_file_row_1[14] != 'To message':
            return False
                    
        if csv_file_row_1[20] != 'From / Fee':
            return False
        
        if csv_file_row_1[21] != 'Currency':
            return False
        
        if csv_file_row_1[48] != 'Amount':
            return False
        
        if csv_file_row_1[49] != 'Currency':
            return False
        
        if csv_file_row_1[50] != 'Balance':
            return False
        
        if csv_file_row_1[51] != 'Currency':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} _is_extended_mtn_momo_statement_2 exception caught")
        return False

def _parse_extended_mtn_momo_statement_2(journal, attachment, csv_data_file):
    try:
        def clean_number(numb):
            clean_number =  numb.replace('FRI:','').replace('/MM','').replace('/MSISDN','')
            
            at_idx = clean_number.find('@')
            if at_idx >= 0:
                clean_number = clean_number[:at_idx]
            
            return clean_number
        
        def clean_date(dt):
            dt = dt.strip()
            for dt_format in ('%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d', '%d-%m-%Y'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_("Date with unknown format!"))
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_data = list(csv_reader)[1:]
        
        first_row = csv_file_data[0]
        file_name = attachment.name
        
        account_number = None
        
        currency_code = first_row and (first_row[51] or first_row[49]) or None
        journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        if not journal._cr.fetchone():
            raise UserError(_("Currency %s not found in the database") % currency_code)
        
        ptn_cache = {}
        def get_partner_id(partner_name):
            if partner_name:
                if partner_name in ptn_cache:
                    return ptn_cache[partner_name]
                 
                journal._cr.execute("SELECT id FROM res_partner WHERE name ILIKE %s AND (company_id IS NULL OR company_id = %s)", (partner_name, journal.company_id.id))
                ptn_tlp = journal._cr.fetchone()
                if ptn_tlp and ptn_tlp[0]:
                    ptn_cache[partner_name] = ptn_tlp[0]
                    return ptn_cache[partner_name]
                else:
                    ptn_cache[partner_name] = False
            
            return False
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': None,
                                'balance_end_real': first_row and first_row[50] and float(first_row[50] or 0.0) or None,
                                'transactions': line_ids,
                                'date': first_row and first_row[2] and clean_date(first_row[2][:10]) or None,
                                }
        
        balance_start = None
        
        for idx, data_row in enumerate(csv_file_data, start=1):
            momo_id = data_row[0]
            momo_external_id = data_row[1]
            momo_datetime = data_row[2]
            momo_status = data_row[3]
            momo_type = data_row[4]
            momo_note = data_row[14]
            momo_amount = float(data_row[48] or 0.0)
            momo_amount_currency = data_row[49]
            momo_balance_amount = data_row[50] and float(data_row[50] or 0.0) or None
            
            if momo_status != 'Successful':
                continue
            
            if momo_amount < 0: # debit move
                momo_fee_amount = float(data_row[20] or 0.0)
                momo_fee_currency = data_row[21] or currency_code
                other_party_account = clean_number(data_row[10])
                other_party_name = data_row[12]
                
            else: # credit move
                momo_fee_amount = float(data_row[24] or 0.0)
                momo_fee_currency = data_row[25] or currency_code
                other_party_account = clean_number(data_row[6])
                other_party_name = data_row[8]
                
            if currency_code != momo_amount_currency or currency_code != momo_fee_currency:
                raise UserError(_(f"The statement has multiple currencies on its lines! Odoo import bank statement only accepts statements with one currency!"))
            
            transaction_date = clean_date(momo_datetime[:10])
            partner_id = get_partner_id(other_party_name)
            
            trans_name = f"{other_party_account} - {other_party_name} - {momo_id}{(' - ' + momo_external_id) if momo_external_id else''} - {momo_note or momo_type}"
            
            if momo_fee_amount:
                line_ids.append({
                    'payment_ref': 'Bank Charges',
                    'date': transaction_date,
                    'amount': momo_fee_amount * -1,
                    'unique_import_id': f"{momo_id}-fee",
                    'ref': f"{momo_id}-fee",
                    'partner_id': None,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
            if momo_amount:
                line_ids.append({
                    'payment_ref': trans_name,
                    'date': transaction_date,
                    'amount': momo_amount,
                    'unique_import_id': momo_id,
                    'ref': momo_id,
                    'partner_id': partner_id,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
            if momo_balance_amount:
                balance_start = momo_balance_amount - momo_amount - momo_fee_amount
        
        bank_statements_data['balance_start'] = balance_start
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_extended_mtn_momo_statement_2 exception caught")
        return None

def _is_extended_mtn_momo_statement_3(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_row_1 = list(csv_reader)[0]
        
        if csv_file_row_1[0] != 'Id':
            return False
        
        if csv_file_row_1[1] != 'External id':
            return False
        
        if csv_file_row_1[2] != 'Date':
            return False
        
        if csv_file_row_1[3] != 'Status':
            return False
        
        if csv_file_row_1[4] != 'Type':
            return False
        
        if csv_file_row_1[6] != 'From':
            return False
        
        if csv_file_row_1[7] != 'From name':
            return False
        
        if csv_file_row_1[9] != 'To':
            return False
        
        if csv_file_row_1[10] != 'To name':
            return False
        
        if csv_file_row_1[11] != 'To handler name':
            return False
        
        if csv_file_row_1[12] != 'To message':
            return False
        
        if csv_file_row_1[13] != 'Initiated by':
            return False
        
        if csv_file_row_1[14] != 'Initiated by':
            return False
        
        if csv_file_row_1[15] != 'On behalf of':
            return False
        
        if csv_file_row_1[16] != 'On behalf of':
            return False
        
        if csv_file_row_1[17] != 'Approved by':
            return False
        
        if csv_file_row_1[18] != 'From / Fee':
            return False
        
        if csv_file_row_1[19] != 'Currency':
            return False
        
        if csv_file_row_1[20] != 'From / External fee':
            return False
        
        if csv_file_row_1[48] != 'Balance':
            return False
        
        if csv_file_row_1[49] != 'Currency':
            return False
        
        if csv_file_row_1[50] != 'External amount':
            return False
        
        if csv_file_row_1[51] != 'Currency':
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} _is_extended_mtn_momo_statement_3 exception caught")
        return False

def _parse_extended_mtn_momo_statement_3(journal, attachment, csv_data_file):
    try:
        def clean_number(numb):
            clean_number =  numb.replace('FRI:','').replace('/MM','').replace('/MSISDN','')
            
            at_idx = clean_number.find('@')
            if at_idx >= 0:
                clean_number = clean_number[:at_idx]
            
            return clean_number
        
        def clean_date(dt):
            dt = dt.strip()
            for dt_format in ('%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d', '%d-%m-%Y'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_("Date with unknown format!"))
        
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=',')
        csv_file_data = list(csv_reader)[1:]
        
        first_row = csv_file_data[0]
        file_name = attachment.name
        
        account_number = None
        
        currency_code = first_row and (first_row[23] or first_row[47]) or None
        journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        if not journal._cr.fetchone():
            raise UserError(_("Currency %s not found in the database") % currency_code)
        
        ptn_cache = {}
        def get_partner_id(partner_name):
            if partner_name:
                if partner_name in ptn_cache:
                    return ptn_cache[partner_name]
                 
                journal._cr.execute("SELECT id FROM res_partner WHERE name ILIKE %s AND (company_id IS NULL OR company_id = %s)", (partner_name, journal.company_id.id))
                ptn_tlp = journal._cr.fetchone()
                if ptn_tlp and ptn_tlp[0]:
                    ptn_cache[partner_name] = ptn_tlp[0]
                    return ptn_cache[partner_name]
                else:
                    ptn_cache[partner_name] = False
            
            return False
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': None,
                                'balance_end_real': first_row and first_row[48] and float(first_row[48] or 0.0) or None,
                                'transactions': line_ids,
                                'date': first_row and first_row[2] and clean_date(first_row[2][:10]) or None,
                                }
        
        balance_start = None
        
        for idx, data_row in enumerate(csv_file_data, start=1):
            momo_id = data_row[0]
            momo_external_id = data_row[1]
            momo_datetime = data_row[2]
            momo_status = data_row[3]
            momo_type = data_row[4]
            momo_note = data_row[12]
            momo_amount = float(data_row[46] or 0.0)
            momo_amount_currency = data_row[47]
            momo_balance_amount = data_row[48] and float(data_row[48] or 0.0) or None
            
            if momo_status != 'Successful':
                continue
            
            if momo_amount < 0: # debit move
                momo_fee_amount = float(data_row[18] or 0.0)
                momo_fee_currency = data_row[19] or currency_code
                other_party_account = clean_number(data_row[9])
                other_party_name = data_row[10]
                
            else: # credit move
                momo_fee_amount = float(data_row[22] or 0.0)
                momo_fee_currency = data_row[23] or currency_code
                other_party_account = clean_number(data_row[6])
                other_party_name = data_row[7]
                
            if currency_code != momo_amount_currency or currency_code != momo_fee_currency:
                raise UserError(_(f"The statement has multiple currencies on its lines! Odoo import bank statement only accepts statements with one currency!"))
            
            transaction_date = clean_date(momo_datetime[:10])
            partner_id = get_partner_id(other_party_name)
            
            trans_name = f"{other_party_account} - {other_party_name} - {momo_id}{(' - ' + momo_external_id) if momo_external_id else''} - {momo_note or momo_type}"
            
            if momo_fee_amount:
                line_ids.append({
                    'payment_ref': 'Bank Charges',
                    'date': transaction_date,
                    'amount': momo_fee_amount * -1,
                    'unique_import_id': f"{momo_id}-fee",
                    'ref': f"{momo_id}-fee",
                    'partner_id': None,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
            if momo_amount:
                line_ids.append({
                    'payment_ref': trans_name,
                    'date': transaction_date,
                    'amount': momo_amount,
                    'unique_import_id': momo_id,
                    'ref': momo_id,
                    'partner_id': partner_id,
                    'account_number': None,
                    'partner_bank_id': None,
                })
            
            if momo_balance_amount:
                balance_start = momo_balance_amount - momo_amount - momo_fee_amount
        
        bank_statements_data['balance_start'] = balance_start
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_extended_mtn_momo_statement_3 exception caught")
        return None
    