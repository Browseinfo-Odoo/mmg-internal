# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request, Response
from odoo.tools import config, DEFAULT_SERVER_DATE_FORMAT
from odoo.addons.ai_mtme_hos.models.retail_sale import _SALES_TYPES

from datetime import datetime
import json
import os
import logging

_logger = logging.getLogger(__name__)
_AVAILABLE_SALES_TYPES = [st[0] for st in _SALES_TYPES]


class HOSController(http.Controller):
    
    @http.route(["/api-docs/retail_sales"], methods=["GET"], type="http", auth="public")
    def get_docs(self, **params):
        return request.render("ai_mtme_hos.hos_docs")
    
    @http.route('/tid_retail_sale/<string:source>/<string:transaction_id>', type='http', auth='none', methods=['GET'], cors='*', csrf=False)
    def get_retail_sale_tid(self, source, transaction_id):
        if not self._hos_authentication():
            return Response("Unauthorized", status=401)
        
        if not transaction_id:
            return self.__return_failure_response("transaction_id missing", status=400, platform=source)
        
        if not source:
            return self.__return_failure_response("source missing", status=400, platform=source)
        
        retail_sales_env = request.env['retail.sale'].sudo()
        
        available_sources = [s[0] for s in retail_sales_env._fields['source'].selection]
        if source not in available_sources:
            return self.__return_failure_response(f"'source' incorrect value received. Expect one of: {', '.join(available_sources)}", status=400, platform=source)
        
        transaction = retail_sales_env.search([('source','=',source), ('transaction_id','=',transaction_id)], limit=1)
        
        if transaction:
            return Response(json.dumps({
                'odoo_id': transaction.id,
                'ref': transaction.transaction_ref or None,
                'date': transaction.date and transaction.date.strftime(DEFAULT_SERVER_DATE_FORMAT) or None,
                'product_name': transaction.product_name or None,
                'product_code': transaction.product_code or None,
                'warehouse_code': transaction.warehouse_code or None,
                'warehouse_name': transaction.warehouse_name or None,
                'customer_code': transaction.customer_code or None,
                'customer_name': transaction.customer_name or None,
                'quantity': transaction.qty,
                'unit_price': transaction.unit_price,
                'total_price': transaction.total_price,
                'processed': transaction.processed,
            }), status=200)
        else:
            return self.__return_failure_response(f"Transaction with source {source} and ID {transaction_id} not found", status=404, platform=source)
    
    @http.route('/oid_retail_sale/<int:odoo_id>', type='http', auth='none', methods=['GET'], cors='*', csrf=False)
    def get_retail_sale_oid(self, odoo_id):
        if not self._hos_authentication():
            return Response("Unauthorized", status=401)
        
        if not odoo_id:
            return self.__return_failure_response("odoo_id missing", status=400)
        
        transaction = request.env['retail.sale'].sudo().browse(odoo_id)
        
        if transaction.exists():
            return Response(json.dumps({
                'transaction_id': transaction.transaction_id or None,
                'source': transaction.source or None,
                'ref': transaction.transaction_ref or None,
                'date': transaction.date and transaction.date.strftime(DEFAULT_SERVER_DATE_FORMAT) or None,
                'product_name': transaction.product_name or None,
                'product_code': transaction.product_code or None,
                'warehouse_code': transaction.warehouse_code or None,
                'warehouse_name': transaction.warehouse_name or None,
                'customer_code': transaction.customer_code or None,
                'customer_name': transaction.customer_name or None,
                'quantity': transaction.qty,
                'unit_price': transaction.unit_price,
                'total_price': transaction.total_price,
                'processed': transaction.processed,
            }), status=200)
        else:
            return self.__return_failure_response(f"Transaction with odoo ID {odoo_id} not found", status=404)
    
    @http.route('/retail_sales', type='http', auth='none', methods=['POST'], cors='*', csrf=False)
    def record_retail_sales(self):
        if not self._hos_authentication():
            return Response("Unauthorized", status=401)
        
        source = None
        
        try:
            payload = request.httprequest.json
            env = request.env
            env.su = True
            
            retail_sales_env = env['retail.sale'].sudo()
            available_sources = [s[0] for s in retail_sales_env._fields['source'].selection if s[0] not in ('Import', 'Fleet')]
            
            transactions_duplicated = []
            retail_sales_to_create = []
            same_requests_transactions_added = []
            
            if isinstance(payload, dict):
                payload = [payload]
            
            for entity_sales in payload:
                source = entity_sales.get('source')
                if not source:
                    source = 'Middleware'
                else:
                    if source not in available_sources:
                        if source == 'Fleet':
                            return self.__return_failure_response("This endpoint does not allow source = Fleet", status=400, platform=source)
                        else:
                            return self.__return_failure_response(f"'source' incorrect value received. Expect one of: {', '.join(available_sources)}", status=400, platform=source)
                
                sales = entity_sales.get('sales')
                if not sales or not isinstance(sales, list):
                    return self.__return_failure_response("sales missing or in incorrect format", status=400, platform=source)
                
                entity_code = entity_sales.get('entity')
                if not entity_code:
                    return self.__return_failure_response("entity_code missing", status=400, platform=source)
                company = env['res.company'].search([('hos_code','=',entity_code)])
                if not company:
                    return self.__return_failure_response(f"entity with entity_code '{entity_code}' not found in Odoo! Please configure it.", status=400, platform=source)
                
                for sale in sales:
                    transaction_id = sale.get('id')
                    if not transaction_id:
                        return self.__return_failure_response("'id' required on each sale transaction", status=400, platform=source)
                    env.cr.execute("SELECT id FROM retail_sale WHERE transaction_id=%s AND company_id=%s AND source = %s;", (transaction_id, company.id, source))
                    tid = env.cr.fetchone()
                    if tid and tid[0]:
                        transactions_duplicated.append(transaction_id)
                        continue # transaction already on Odoo
                    
                    if (transaction_id, source, company.id) in same_requests_transactions_added:
                        transactions_duplicated.append(transaction_id)
                        continue # transaction repeated on same request
                    
                    transaction_ref = sale.get('reference')
                    if not transaction_ref:
                        return self.__return_failure_response("'reference' required on each sale transaction", status=400, platform=source)
                    
                    date = sale.get('date')
                    if not date:
                        return self.__return_failure_response("'date' required on each sale transaction", status=400, platform=source)
                    try:
                        date = datetime.strptime(date, DEFAULT_SERVER_DATE_FORMAT).date()
                    except ValueError:
                        return self.__return_failure_response("'date' with incorrect format. Expected YYYY-MM-DD", status=400, platform=source)
                    
                    business_date = sale.get('business_date')
                    if business_date:
                        try:
                            business_date = datetime.strptime(business_date, DEFAULT_SERVER_DATE_FORMAT).date()
                        except ValueError:
                            return self.__return_failure_response("'business_date' with incorrect format. Expected YYYY-MM-DD", status=400, platform=source)
                    
                    warehouse_code = sale.get('station_code')
                    if not warehouse_code:
                        return self.__return_failure_response("'station_code' required on each sale transaction", status=400, platform=source)
                    
                    smart_invoice_indicator = sale.get('smart_invoice_indicator')
                    
                    if smart_invoice_indicator not in ('N', 'Y'):
                        return self.__return_failure_response("'smart_invoice_indicator' not set or with incorrect format. Expected 'N' or 'Y'", status=400, platform=source)
                    
                    smart_invoice_indicator = False if smart_invoice_indicator == 'N' else True
                    smart_invoice_code = sale.get('smart_invoice_no')
                    
                    if smart_invoice_indicator and not smart_invoice_code:
                        return self.__return_failure_response("'smart_invoice_no' required if 'smart_invoice_indicator' is true", status=400, platform=source)
                    if not smart_invoice_indicator and smart_invoice_code:
                        return self.__return_failure_response("'smart_invoice_no' requires 'smart_invoice_indicator' to be true", status=400, platform=source)
                    
                    warehouse_name = sale.get('station_name')
                    shift = sale.get('shift')
                    pump = sale.get('pump')
                    
                    sale_type = sale.get('sale_type')
                    if not sale_type:
                        return self.__return_failure_response("'sale_type' required on each sale transaction", status=400, platform=source)
                    if sale_type not in ('CASH SALE', 'CARD SALE', 'CREDIT SALE', 'FLEET', 'OWN CON', 'PUMP TEST', 'LYLT A', 'LYLT R'):
                        return self.__return_failure_response("'sale_type' with incorrect value. Expected 1 of: 'CASH SALE' 'CARD SALE' 'CREDIT SALE', 'FLEET', 'OWN CON', 'PUMP TEST', 'LYLT A', 'LYLT R'", status=400, platform=source)
                    if sale_type == 'FLEET' and source not in ('Bahwan Fleet', 'Bahwan HOS', 'Fleet'):
                        return self.__return_failure_response("'FLEET' sale types can only be set by 'Bahwan Fleet' or 'Fleet' sources", status=400, platform=source)
                    
                    customer_code = sale.get('customer_code')
                    customer_name = sale.get('customer_name')
                    card_number = sale.get('card_number')
                    booklet_code = sale.get('booklet_number')
                    product_name = sale.get('product_name')
                    
                    product_code = sale.get('product_code')
                    if not product_code:
                        return self.__return_failure_response("'product_code' required on each sale transaction", status=400, platform=source)
                    
                    qty = sale.get('quantity')
                    if qty is None:
                        return self.__return_failure_response("'quantity' required on each sale transaction", status=400, platform=source)
                    
                    unit_price = sale.get('unit_price')
                    if unit_price is None:
                        return self.__return_failure_response("'unit_price' required on each sale transaction", status=400, platform=source)
                    
                    total_price = sale.get('total_price')
                    employee_code = sale.get('employee_code')
                    vehicle_plate = sale.get('vehicle_plate')
                    timestamp = sale.get('timestamp')
                    
                    retail_sales_to_create.append({
                        'company_id': company.id,
                        'currency_id': company.currency_id.id,
                        'transaction_id': transaction_id,
                        'transaction_ref': transaction_ref,
                        'business_date': business_date,
                        'date': date,
                        'timestamp': timestamp,
                        'warehouse_code': warehouse_code,
                        'warehouse_name': warehouse_name,
                        'shift': shift,
                        'pump': pump,
                        'sale_type': sale_type,
                        'customer_code': customer_code,
                        'customer_name': customer_name,
                        'card_number': card_number,
                        'booklet_code': booklet_code,
                        'product_name': product_name,
                        'product_code': product_code,
                        'qty': qty,
                        'unit_price': unit_price,
                        'total_price': total_price,
                        'employee_code': employee_code,
                        'vehicle_plate': vehicle_plate,
                        'smart_invoice_indicator': smart_invoice_indicator,
                        'smart_invoice_code': smart_invoice_code,
                        'source': source,
                    })
                    
                    same_requests_transactions_added.append((transaction_id, source, company.id))
            
            retail_sales_created = retail_sales_env.create(retail_sales_to_create)
            
            if retail_sales_created:
                transctions_created = [{
                    rs.transaction_id: rs.id,
                } for rs in retail_sales_created]
                
                response_message = f"OK - {len(retail_sales_created)} records created"
                response_status_code = 201
                
                if transactions_duplicated:
                    response_message += f", {len(transactions_duplicated)} transactions were ignored due to duplication"
                    
                    request.env['retail.sale.request.log'].sudo().create({
                        'platform': source,
                        'endpoint': request.httprequest.path,
                        'full_path_req': request.httprequest.full_path,
                        'payload': request.httprequest.data.decode(),
                        'http_resp_code': response_status_code,
                        'http_resp_msg': response_message,
                        'fail_transactions': ', '.join(transactions_duplicated),
                    })
                
                return Response(json.dumps({
                    'transctions_created': transctions_created,
                    'transactions_ignored': transactions_duplicated, 
                    'message': response_message,
                }), status=response_status_code)
            
            else:
                return self.__return_failure_response("trnxs Id is already available in Odoo", status=406, platform=source, fail_transactions=', '.join(transactions_duplicated))
            
        except:
            _logger.exception('HOS retail_sales exception')
            return self.__return_failure_response("BadRequest", status=400, platform=source)
    
    @http.route('/fleet_retail_sales/zambia', type='http', auth='none', methods=['POST'], cors='*', csrf=False)
    def fleet_retail_sales_zambia(self):
        return self.fleet_retail_sales('ZM')
    
    @http.route('/fleet_retail_sales/zimbabwe', type='http', auth='none', methods=['POST'], cors='*', csrf=False)
    def fleet_retail_sales_zimbabwe(self):
        return self.fleet_retail_sales('ZW')

    @http.route('/fleet_retail_sales/malawi', type='http', auth='none', methods=['POST'], cors='*', csrf=False)
    def fleet_retail_sales_malawi(self):
        return self.fleet_retail_sales('MW')
    
    @http.route('/fleet_retail_sales/<country_code>', type='http', auth='none', methods=['POST'], cors='*', csrf=False)
    def fleet_retail_sales_gen(self, country_code):
        return self.fleet_retail_sales(country_code)
    
    def fleet_retail_sales(self, country_code):
        if not self._hos_authentication():
            return Response("Unauthorized", status=401)
        
        try:
            payload = request.httprequest.json
            env = request.env
            env.su = True
            
            retail_sales_to_create = []
            transactions_duplicated = []
            
            sales = payload.get('FLEETDATAItem', [])
            if not sales or not isinstance(sales, list):
                return self.__return_failure_response("FLEETDATAItem missing or in incorrect format", status=400, platform='Fleet')
            
            company = env['res.company'].search([('hos_code','=',country_code)])
            if not company:
                return self.__return_failure_response(f"entity with entity_code {country_code} not found in Odoo!", status=400, platform='Fleet')
            
            for sale in sales:
                transaction_id = sale.get('po_no')
                if not transaction_id:
                    return self.__return_failure_response("'po_no' required on each sale transaction", status=400, platform='Fleet')
                env.cr.execute("SELECT id FROM retail_sale WHERE transaction_id=%s AND company_id=%s AND source = 'Fleet';", (transaction_id, company.id))
                tid = env.cr.fetchone()
                if tid and tid[0]:
                    transactions_duplicated.append(transaction_id)
                    continue # transaction already on Odoo
                
                transaction_ref = transaction_id
                
                trans_date = sale.get('trans_date')
                if not trans_date:
                    return self.__return_failure_response("'trans_date' required on each sale transaction", status=400, platform='Fleet')
                try:
                    date = datetime.strptime(trans_date, '%Y%m%d%H%M%S').date()
                except ValueError:
                    return self.__return_failure_response("'trans_date' with incorrect format. Expected YYYYMMDDHHMMSS", status=400, platform='Fleet')
                
                warehouse_code = sale.get('plant_id')
                if not warehouse_code:
                    return self.__return_failure_response("'station_code' required on each sale transaction", status=400, platform='Fleet')
                
                product_code = sale.get('product')
                if not product_code:
                    return self.__return_failure_response("'product' required on each sale transaction", status=400, platform='Fleet')
                
                qty = sale.get('quantity')
                if qty is None:
                    return self.__return_failure_response("'quantity' required on each sale transaction", status=400, platform='Fleet')
                
                unit_price = sale.get('unit_price')
                if unit_price is None:
                    return self.__return_failure_response("'unit_price' required on each sale transaction", status=400, platform='Fleet')
                
                customer_code = sale.get('customer_no')
                card_number = sale.get('card_no')
                total_price = sale.get('total_price')
                vehicle_plate = sale.get('reg_num')
                discount = sale.get('discount')
                fleet_cust_code = sale.get('fleet_cust_id')
                
                retail_sales_to_create.append({
                    'company_id': company.id,
                    'currency_id': company.currency_id.id,
                    'transaction_id': transaction_id,
                    'transaction_ref': transaction_ref,
                    'date': date,
                    'warehouse_code': warehouse_code,
                    'shift': None,
                    'pump': None,
                    'sale_type': 'CREDIT SALE',
                    'customer_code': customer_code,
                    'customer_name': None,
                    'card_number': card_number,
                    'booklet_code': None,
                    'product_name': None,
                    'product_code': product_code,
                    'qty': qty,
                    'unit_price': unit_price,
                    'total_price': total_price,
                    'employee_code': None,
                    'vehicle_plate': vehicle_plate,
                    'discount': discount,
                    'fleet_cust_code': fleet_cust_code,
                    'source': 'Fleet',
                })
                
            retail_sales_created = env['retail.sale'].sudo().create(retail_sales_to_create)
            
            if retail_sales_created:
                transctions_created = [{
                    rs.transaction_id: rs.id,
                } for rs in retail_sales_created]
                
                response_message = f"OK - {len(retail_sales_created)} records created"
                response_status_code = 201
                
                if transactions_duplicated:
                    response_message += f", {len(transactions_duplicated)} transactions were ignored due to duplication"
                    
                    request.env['retail.sale.request.log'].sudo().create({
                        'platform': 'Fleet',
                        'endpoint': request.httprequest.path,
                        'full_path_req': request.httprequest.full_path,
                        'payload': request.httprequest.data.decode(),
                        'http_resp_code': response_status_code,
                        'http_resp_msg': response_message,
                        'fail_transactions': ', '.join(transactions_duplicated),
                    })
                
                return Response(json.dumps({
                    'transctions_created': transctions_created,
                    'transactions_ignored': transactions_duplicated, 
                    'message': response_message,
                }), status=response_status_code)
            else:
                return self.__return_failure_response("trnxs Id is already available in Odoo", status=406, platform='Fleet', fail_transactions=', '.join(transactions_duplicated))
            
        except:
            _logger.exception('HOS retail_sales exception')
            return self.__return_failure_response("BadRequest", status=400, platform='Fleet')
    
    @http.route('/rht_fbs_retail_sales', type='http', auth='none', methods=['POST'], cors='*', csrf=False)
    def rht_fbs_retail_sales(self):
        if not self._hos_authentication():
            return Response("Unauthorized", status=401)
        
        try:
            payload = request.httprequest.json
            env = request.env
            env.su = True
            
            retail_sales_to_create = []
            transactions_duplicated = []
            same_requests_transactions_added = []
            
            if isinstance(payload, dict):
                payload = [payload]
            
            for entity_sales in payload:
                sales = entity_sales.get('sales')
                if not sales or not isinstance(sales, list):
                    return self.__return_failure_response("sales missing or in incorrect format", status=400, platform='RHT FBS')
                
                entity_code = entity_sales.get('entity')
                if not entity_code:
                    return self.__return_failure_response("entity_code missing", status=400, platform='RHT FBS')
                company = env['res.company'].search([('hos_code','=',entity_code)])
                if not company:
                    return self.__return_failure_response(f"entity with entity_code '{entity_code}' not found in Odoo! Please configure it.", status=400, platform='RHT FBS')
                
                for sale in sales:
                    transaction_id = sale.get('id')
                    if not transaction_id:
                        return self.__return_failure_response("'id' required on each sale transaction", status=400, platform='RHT FBS')
                    env.cr.execute("SELECT id FROM retail_sale WHERE transaction_id=%s AND company_id=%s AND source='RHT FBS';", (transaction_id, company.id))
                    tid = env.cr.fetchone()
                    if tid and tid[0]:
                        transactions_duplicated.append(transaction_id)
                        continue # transaction already on Odoo
                    
                    if (transaction_id, company.id) in same_requests_transactions_added:
                        transactions_duplicated.append(transaction_id)
                        continue # transaction repeated on same request
                    
                    transaction_ref = sale.get('reference')
                    if not transaction_ref:
                        return self.__return_failure_response("'reference' required on each sale transaction", status=400, platform='RHT FBS')
                    
                    date = sale.get('date')
                    if not date:
                        return self.__return_failure_response("'date' required on each sale transaction", status=400, platform='RHT FBS')
                    try:
                        date = datetime.strptime(date, DEFAULT_SERVER_DATE_FORMAT).date()
                    except ValueError:
                        return self.__return_failure_response("'date' with incorrect format. Expected YYYY-MM-DD", status=400, platform='RHT FBS')
                    
                    warehouse_code = sale.get('station_code')
                    if not warehouse_code:
                        return self.__return_failure_response("'station_code' required on each sale transaction", status=400, platform='RHT FBS')
                    
                    warehouse_name = sale.get('station_name')
                    shift = sale.get('shift')
                    pump = sale.get('pump')
                    
                    sale_type = sale.get('sale_type')
                    if not sale_type:
                        return self.__return_failure_response("'sale_type' required on each sale transaction", status=400, platform='RHT FBS')
                    if sale_type not in ('CASH SALE', 'CARD SALE', 'CREDIT SALE'):
                        return self.__return_failure_response("'sale_type' with incorrect value. Expected 1 of: 'CASH SALE' 'CARD SALE' 'CREDIT SALE'", status=400, platform='RHT FBS')
                    
                    customer_code = sale.get('customer_code')
                    customer_name = sale.get('customer_name')
                    card_number = sale.get('card_number')
                    booklet_code = sale.get('booklet_number')
                    product_name = sale.get('product_name')
                    
                    product_code = sale.get('product_code')
                    if not product_code:
                        return self.__return_failure_response("'product_code' required on each sale transaction", status=400, platform='RHT FBS')
                    
                    qty = sale.get('quantity')
                    if qty is None:
                        return self.__return_failure_response("'quantity' required on each sale transaction", status=400, platform='RHT FBS')
                    
                    unit_price = sale.get('unit_price')
                    if unit_price is None:
                        return self.__return_failure_response("'unit_price' required on each sale transaction", status=400, platform='RHT FBS')
                    
                    total_price = sale.get('total_price')
                    discount = sale.get('discount')
                    employee_code = sale.get('employee_code')
                    vehicle_plate = sale.get('vehicle_plate')
                    fleet_cust_code = sale.get('fleet_cust_id')
                    
                    retail_sales_to_create.append({
                        'company_id': company.id,
                        'currency_id': company.currency_id.id,
                        'transaction_id': transaction_id,
                        'transaction_ref': transaction_ref,
                        'date': date,
                        'warehouse_code': warehouse_code,
                        'warehouse_name': warehouse_name,
                        'shift': shift,
                        'pump': pump,
                        'sale_type': sale_type,
                        'customer_code': customer_code,
                        'customer_name': customer_name,
                        'card_number': card_number,
                        'booklet_code': booklet_code,
                        'product_name': product_name,
                        'product_code': product_code,
                        'qty': qty,
                        'unit_price': unit_price,
                        'total_price': total_price,
                        'discount': discount,
                        'employee_code': employee_code,
                        'vehicle_plate': vehicle_plate,
                        'fleet_cust_code': fleet_cust_code,
                        'source': 'RHT FBS',
                    })
                    
                    same_requests_transactions_added.append( (transaction_id, company.id) )
            
            retail_sales_created = env['retail.sale'].sudo().create(retail_sales_to_create)
            
            if retail_sales_created:
                transctions_created = [{
                    rs.transaction_id: rs.id,
                } for rs in retail_sales_created]
                
                response_message = f"OK - {len(retail_sales_created)} records created"
                response_status_code = 201
                
                if transactions_duplicated:
                    response_message += f", {len(transactions_duplicated)} transactions were ignored due to duplication"
                    
                    request.env['retail.sale.request.log'].sudo().create({
                        'platform': 'RHT FBS',
                        'endpoint': request.httprequest.path,
                        'full_path_req': request.httprequest.full_path,
                        'payload': request.httprequest.data.decode(),
                        'http_resp_code': response_status_code,
                        'http_resp_msg': response_message,
                        'fail_transactions': ', '.join(transactions_duplicated),
                    })
                
                return Response(json.dumps({
                    'transctions_created': transctions_created,
                    'transactions_ignored': transactions_duplicated, 
                    'message': response_message,
                }), status=response_status_code)
            else:
                return self.__return_failure_response("trnxs Id is already available in Odoo", status=406, platform='RHT FBS', fail_transactions=', '.join(transactions_duplicated))
            
        except:
            _logger.exception('HOS retail_sales exception')
            return self.__return_failure_response("BadRequest", status=400, platform='RHT FBS')
    
    @http.route('/fuelize_sales', type='http', auth='none', methods=['POST'], cors='*', csrf=False)
    def record_fuelize_sales(self):
        if not self._hos_authentication():
            return Response("Unauthorized", status=401)
        
        try:
            payload = request.httprequest.json
            env = request.env
            env.su = True
            total_orders_recorded = 0
            
            transactions_duplicated = []
            retail_sales_to_create = []
            retail_sales_created = env['retail.sale']
            
            if isinstance(payload, dict):
                payload = [payload]
            
            retail_sale_orders_env = env['retail.sale.order'].sudo()
            retail_sales_env = env['retail.sale'].sudo()
            
            for entity_sales in payload:
                sales = entity_sales.get('sales')
                if not sales or not isinstance(sales, list):
                    return self.__return_failure_response("sales missing or in incorrect format", status=400, platform='Fuelize')
                
                entity_code = entity_sales.get('entity')
                if not entity_code:
                    return self.__return_failure_response("entity_code missing", status=400, platform='Fuelize')
                company = env['res.company'].search([('hos_code','=',entity_code)])
                if not company:
                    return self.__return_failure_response(f"entity with entity_code '{entity_code}' not found in Odoo! Please configure it.", status=400, platform='Fuelize')
                
                source = 'Fuelize'
                
                for sale in sales:
                    order_id = sale.get('order_id')
                    if not order_id:
                        return self.__return_failure_response("'order_id' required on each sale transaction", status=400, platform='Fuelize')
                    env.cr.execute("SELECT id FROM retail_sale_order WHERE order_ref=%s AND company_id=%s AND source = %s;", (order_id, company.id, source))
                    oid = env.cr.fetchone()
                    if oid and oid[0]:
                        transactions_duplicated.append(order_id)
                        continue # transaction order already on Odoo
                    
                    sale_lines = sale.get('lines')
                    if not sale_lines:
                        return self.__return_failure_response("'sale_lines' required on each sale transaction", status=400, platform='Fuelize')
                    
                    date = sale.get('date')
                    if not date:
                        return self.__return_failure_response("'date' required on each sale transaction", status=400, platform='Fuelize')
                    try:
                        date = datetime.strptime(date, DEFAULT_SERVER_DATE_FORMAT).date()
                    except ValueError:
                        return self.__return_failure_response("'date' with incorrect format. Expected YYYY-MM-DD", status=400, platform='Fuelize')
                    
                    warehouse_code = sale.get('station_code')
                    if not warehouse_code:
                        return self.__return_failure_response("'station_code' required on each sale transaction", status=400, platform='Fuelize')
                    
                    sale_type = sale.get('sale_type')
                    if not sale_type:
                        return self.__return_failure_response("'sale_type' required on each sale transaction", status=400, platform=source)
                    if sale_type not in _AVAILABLE_SALES_TYPES:
                        return self.__return_failure_response("'sale_type' with incorrect value. Expected 1 of: %s" % ', '.join(f"'{st}'" for st in _AVAILABLE_SALES_TYPES), status=400, platform=source)
                    
                    customer_code = sale.get('customer_code')
                    customer_name = sale.get('customer_name')
                    location_name = sale.get('location_name')
                    warehouse_name = sale.get('station_name')
                    po_code = sale.get('po_code')
                    convenience_fee = sale.get('convenience_fee')
                    vehicle_plate = sale.get('vehicle_plate')
                    shift = sale.get('shift')
                    employee_code = sale.get('employee_code')
                    
                    payment_reference = sale.get('payment_reference')
                    delivery_code = sale.get('delivery_code')
                    pump = sale.get('pump')
                    card_number = sale.get('card_number')
                    timestamp = sale.get('timestamp')
                    
                    order = retail_sale_orders_env.create({
                        'company_id': company.id,
                        'currency_id': company.currency_id.id,
                        'source': source,
                        'order_ref': order_id,
                        'po_code': po_code,
                        'convenience_fee': convenience_fee,
                        'payment_reference': payment_reference,
                        'delivery_code': delivery_code,
                        'date': date,
                        'timestamp': timestamp,
                    })
                    
                    for idx, sale_line in enumerate(sale_lines, start=1):
                        transaction_id = f'{order_id}_{idx}'
                        transaction_ref = transaction_id
                        
                        product_code = sale_line.get('product_code')
                        if not product_code:
                            return self.__return_failure_response("'product_code' required on each sale line transaction", status=400, platform='Fuelize')
                        
                        qty = sale_line.get('quantity')
                        if qty is None:
                            return self.__return_failure_response("'quantity' required on each sale line transaction", status=400, platform='Fuelize')
                        
                        unit_price = sale_line.get('unit_price')
                        if unit_price is None:
                            return self.__return_failure_response("'unit_price' required on each sale line transaction", status=400, platform='Fuelize')
                        
                        product_name = sale_line.get('product_name')
                        discount = sale_line.get('discount')
                        total_price = sale_line.get('total_price')
                        
                        retail_sales_to_create.append({
                            'order_id': order.id,
                            'company_id': company.id,
                            'currency_id': company.currency_id.id,
                            
                            'transaction_id': transaction_id,
                            'transaction_ref': transaction_ref,
                            'date': date,
                            'timestamp': timestamp,
                            'warehouse_code': warehouse_code,
                            'warehouse_name': warehouse_name,
                            'shift': shift,
                            
                            'customer_code': customer_code,
                            'customer_name': customer_name,
                            'location_name': location_name,
                            
                            'product_name': product_name,
                            'product_code': product_code,
                            'qty': qty,
                            'unit_price': unit_price,
                            'total_price': total_price,
                            'discount': discount,
                            'employee_code': employee_code,
                            'vehicle_plate': vehicle_plate,
                            
                            'sale_type': sale_type,
                            'pump': pump,
                            'card_number': card_number,
                            
                            'source': source,
                        })
                    
                    total_orders_recorded += 1
                    
                retail_sales_created += retail_sales_env.create(retail_sales_to_create)
            
            if total_orders_recorded:
                transctions_created = [{
                    rs.transaction_id: rs.id,
                } for rs in retail_sales_created]
                
                response_message = f"OK - {len(retail_sales_created)} records created"
                response_status_code = 201
                
                if transactions_duplicated:
                    response_message += f", {len(transactions_duplicated)} transactions were ignored due to duplication"
                    
                    request.env['retail.sale.request.log'].sudo().create({
                        'platform': source,
                        'endpoint': request.httprequest.path,
                        'full_path_req': request.httprequest.full_path,
                        'payload': request.httprequest.data.decode(),
                        'http_resp_code': response_status_code,
                        'http_resp_msg': response_message,
                        'fail_transactions': ', '.join(transactions_duplicated),
                    })
                
                return Response(json.dumps({
                    'transctions_created': transctions_created,
                    'transactions_ignored': transactions_duplicated, 
                    'message': response_message,
                }), status=response_status_code)
            else:
                return self.__return_failure_response("trnxs Id is already available in Odoo", status=406, platform='Fuelize', fail_transactions=', '.join(transactions_duplicated))
            
        except:
            _logger.exception('HOS retail_sales exception')
            return self.__return_failure_response("BadRequest", status=400, platform='Fuelize')
    
    def _hos_authentication(self):
        api_key = request.httprequest.headers.get('Authorization')
        if not api_key:
            _logger.warning(f"Failed API authentication! No 'Authorization' header or empty!")
            return False
        
        user_id = request.env['res.users.apikeys']._check_credentials(scope='altech_api', key=api_key)
        
        if user_id:
            request.env.user = request.env['res.users'].browse(user_id)
            request.env.uid = user_id
            return True
        
        else:
            _logger.warning(f"Failed API authentication! Authorization: {api_key}")
            return False
        
        return True
    
    def __return_failure_response(self, msg, status=400, platform=None, fail_transactions=None):
        try:
            request.env['retail.sale.request.log'].sudo().create({
                'platform': platform,
                'endpoint': request.httprequest.path,
                'full_path_req': request.httprequest.full_path,
                'payload': request.httprequest.data.decode(),
                'http_resp_code': status,
                'http_resp_msg': msg,
                'fail_transactions': fail_transactions,
            })
        except:
            _logger.exception('hos __return_failure_response crash')
        
        return Response(msg, status=status)
    