# -*- coding: utf-8 -*-

def get_statement_templates(templates_data):
    templates_data['csv'].append((_is_orabank_csv_statement, _parse_orabank_csv_statement))

def _is_orabank_csv_statement(journal, attachment, csv_data_file):
    try:
        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=';')
        csv_reader_list = list(csv_reader)
        
        if csv_reader_list[12][0].strip() != 'Date':
            return False
        
        if csv_reader_list[12][2].strip() != "Libell de l'opration":
            return False
        
        if not csv_reader_list[12][3].split('(')[0].strip().startswith('Dbit'):
            return False
        
        if not csv_reader_list[12][4].split('(')[0].strip().startswith('Crdit'):
            return False
        
        if not csv_reader_list[12][5].strip().startswith('Solde'):
            return False
                    
        return True
        
    except:
        _logger.exception(f"{attachment.name} failed the _is_orabank_csv_statement verification")
        return False

def _parse_orabank_csv_statement(journal, attachment, csv_data_file):
    try:
        def clean_date(dt):
            dt = dt.strip()[:11]
            for dt_format in ('%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%Y/%m/%d', '%d-%b-%Y'):
                try:
                    return datetime.strptime(dt, dt_format).strftime(DEFAULT_SERVER_DATE_FORMAT)
                except ValueError:
                    pass
            raise UserError(_("Date with unknown format!"))

        csv_data_file.seek(0)
        csv_reader = csv.reader(csv_data_file, delimiter=';')
        csv_reader_list = list(csv_reader)
        file_name = attachment.name

        currency_balance_pattern = r'\((.*?)\).*?(\d{2}/\d{2}/\d{4}).*?:\s*(\d+)'
        currency_balance_match = re.search(currency_balance_pattern, csv_reader_list[11][2].strip())

        account_number = csv_reader_list[5][1].split(' ')[0].strip() or None
        currency_code = None
        date = clean_date(csv_reader_list[1][3].strip()) or None
        balance_start = None

        if currency_balance_match:
            currency_code = currency_balance_match.group(1)
            balance_start = int(currency_balance_match.group(3))
        
        journal._cr.execute("SELECT id FROM res_currency WHERE name = %s LIMIT 1", (currency_code,))
        currency_tpl = journal._cr.fetchone()
        if not currency_tpl:
            currency_code = None
        
        table_row = 13 
        table_column = 0 
        
        line_ids = []
        bank_statements_data = {
                                'name': os.path.splitext(file_name)[0],
                                'balance_start': balance_start,
                                'balance_end_real': None,
                                'transactions': line_ids,
                                'date': clean_date(date),
                                }
        
        consumed_refs = set() # checks duplicates in same file
        
        for idx, data_row in enumerate(csv_reader_list[table_row:], start=table_row+1):
            transaction_datetime = data_row[table_column+0].strip()
            description = data_row[table_column+2].strip()
            
            if not transaction_datetime:
                if description and not (description.startswith('Total') or description.startswith('Solde')):
                    if line_ids:
                        line_ids[-1]['payment_ref'] += f' - {description}'
                table_row += 1
                continue
            
            debit = float(data_row[table_column + 3].strip().replace(',', '') if data_row[table_column + 3] else 0.0)
            credit = float(data_row[table_column + 4].strip().replace(',', '') if data_row[table_column + 4] else 0.0)
            amount = credit - debit
            ref = f'{transaction_datetime} - {description} - {amount}'

            if ref in consumed_refs:
                raise UserError(_(f'Duplicated transaction description [{description}] and datetime [{transaction_datetime}], row {idx}.'))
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
            
            table_row += 1
            
        return currency_code, account_number, [bank_statements_data]
    
    except UserError:
        raise
    
    except:
        _logger.exception(f"{attachment.name} _parse_orabank_csv_statement exception caught")
        return None
