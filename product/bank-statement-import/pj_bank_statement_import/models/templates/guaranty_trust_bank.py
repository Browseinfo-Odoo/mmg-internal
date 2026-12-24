# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['html'].append((_is_guaranty_trust_bank_1, _parse_guaranty_trust_bank_statement_1))

def _is_guaranty_trust_bank_1(journal, attachment, html_data_file):
    try:
        if not html_data_file.find(id='lblAcctName'):
            return False
        
        if not html_data_file.find(id='lblDate'):
            return False
        
        if not html_data_file.find(id='lblAcctNo'):
            return False
        
        if not html_data_file.find(id='lblCurrency'):
            return False
        
        if not html_data_file.find(id='lblOpenBal'):
            return False
        
        if not html_data_file.find(id='dgtrans'):
            return False
        
        return True
        
    except:
        _logger.exception(f"{attachment.name} _is_guaranty_trust_bank_1 exception caught")
        return False

def _parse_guaranty_trust_bank_statement_1(journal, attachment, html_data_file):
    try:
        file_name = attachment.name
        
        account_number = html_data_file.find(id='lblAcctNo').text
        
        currency_code = html_data_file.find(id='lblCurrency').text
        if currency_code == 'Rwandan Francs':
            currency_code = 'RWF'
        else:
            currency_code = currency_code[:3].upper()
        
        journal._cr.execute("SELECT 1 FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        if not journal._cr.fetchone():
            currency_code = None
        
        balance_end_real = 0.0
        line_ids = []
        statement_date = html_data_file.find(id='lblPeriod2').text
        
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': float(html_data_file.find(id='lblOpenBal').text.replace(',','')),
                                'balance_end_real': balance_end_real,
                                'transactions': line_ids,
                                'date': f"{statement_date[7:]}-{_en_locale_months_formats[statement_date[3:6]]}-{statement_date[:2]}",
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for tr in html_data_file.find(id='dgtrans').find_all('tr')[1:]:
            tr_tds = tr.find_all('td')
            
            tx_date = tr_tds[0].text
            
            if not tx_date:
                continue
            
            reference = tr_tds[1].text
            #value_date = tr_tds[2].text
            debit = float(tr_tds[3].text.replace(',','').strip() or 0.0)
            credit = float(tr_tds[4].text.replace(',','').strip() or 0.0)
            balance = float(tr_tds[5].text.replace(',','').strip() or 0.0)
            description = tr_tds[6].text.strip()
            
            date_ref = f"{tx_date}/{description}/{balance}"
            
            if date_ref in consumed_refs:
                raise UserError(_(f'Same transaction date and reference found in the file. These need to be unique. Erroneous row: {description}'))
            else:
                consumed_refs.add(date_ref)
            
            tx_date_formated = datetime.strptime(f'{tx_date[:2]}-{_en_locale_months_formats[tx_date[3:6]]}-{tx_date[7:]}', '%d-%m-%Y').strftime(DEFAULT_SERVER_DATE_FORMAT)
            
            line_ids.append({
                'payment_ref': description,
                'date': tx_date_formated,
                'amount': credit - debit,
                'unique_import_id': date_ref,
                'ref': f'{reference}-{description}',
                'partner_id': None,
                'account_number': None,
                'partner_bank_id': None,
            })
            
            balance_end_real = balance
            
        bank_statements_data['balance_end_real'] = balance_end_real
        
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception("_parse_equity_bank_statement_1 exception caught")
        return None
