# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.exceptions import ValidationError

import requests
import uuid
import logging
import json
import time

_logger = logging.getLogger(__name__)

_TOKEN_CACHE = {}
_TOKEN_MAX_AGE_SECONDS = 60
_SYNC_LOG_MAX_TEXT_SIZE = 100000


class WeighbridgeAccount(models.Model):
    _name = 'weighbridge.account'
    _inherit = ['mail.thread']
    _description = 'Weighbridge Account'
    
    name = fields.Char('Weighbridge Description', required=True, copy=False, tracking=True, help='Free text to identify this weighbridge account')
    url = fields.Char('Machine Domain/URL', required=True, copy=False, inverse='_inverse_url', tracking=True)
    state = fields.Selection([('inactive','Inactive'),('active','Active')], 'State', required=True, copy=False, default='inactive', tracking=True)
    username = fields.Char('API User Name', required=True, copy=False, exportable=False)
    password = fields.Char('API Password', required=True, copy=False, exportable=False)
    token = fields.Char('API Token', readonly=True, exportable=False)
    token_datetime = fields.Datetime('API Token Datetime', readonly=True)
    company_id = fields.Many2one('res.company', 'Company', required=True, ondelete='cascade', default=lambda self: self.env.company, tracking=True, help='Company that this weighbridge account belongs to.')
    
    _sql_constraints = [
        ('unique_url', 'UNIQUE(url)', 'Machine Domain/URL is unique.'),
    ]
    
    def _inverse_url(self):
        for wacc in self:
            if wacc.url:
                while wacc.url.endswith('/'):
                    wacc.url = wacc.url[:-1]
    
    def btn_activate(self):
        for wacc in self:
            if wacc.state != 'active':
                wacc.state = 'active'
                self._get_auth_token()
                
                if not wacc.company_id.weighbridge_uuid:
                    wacc.company_id.sudo().weighbridge_uuid = uuid.uuid4()
    
    def btn_deactivate(self):
        self.write({'state': 'inactive'})
        
    def get_wb_customer_record(self, partner):
        self.ensure_one()
        return self.env['weighbridge.customer'].sudo().search([('partner_id','=',partner.id),('weighbridge_account_id','=',self.id)])
    
    def get_wb_product_record(self, product):
        self.ensure_one()
        return self.env['weighbridge.product'].sudo().search([('product_id','=',product.id),('weighbridge_account_id','=',self.id)])
    
    def _get_all_customers(self):
        return self.__make_weighbridge_request('get', 'customer/view_all_customers')
    
    def _create_customer(self, partner):
        wb_cust = self.get_wb_customer_record(partner)
        if wb_cust and not self._context.get('weighbridge_force_report_customer_create'):
            return self._update_customer(partner)
        
        if not wb_cust:
            wb_cust = self.env['weighbridge.customer'].sudo().create({
                'weighbridge_account_id': self.id,
                'partner_id': partner.id,
            })
        
        if not partner.weighbridge_uuid:
            partner.sudo().weighbridge_uuid = uuid.uuid4()
        
        payload = {
            "Short_No": str(partner.id),
            "Cust_Name": partner.name or None,
            "Add1": partner.street or None,
            "Add2": partner.street2 or None,
            "Contact_No": partner.phone or None,
            "WhatsApp_No": partner.mobile or None,
            "Email_ID": partner.email or None,
            "Group_Name": None,
            "Cust_Add1": partner.street or None,
            "Cust_Add2": partner.street2 or None,
            "Cust_Add3": None,
            "Cust_Add4": None,
            "Cust_Add5": None,
            "Cust_Country": partner.country_id.name or None,
            "Cust_State": partner.state_id.name or None,
            "Cust_Parent": partner.parent_id.name or None,
            "ALTERID": str(partner.id),
            "GUID": partner.weighbridge_uuid,
            "CompGUID": self.company_id.weighbridge_uuid,
            "Cust_PinCode": None,
        }
        response_data = self.__make_weighbridge_request('post', 'customer/add_customer', payload=payload, log_record=partner)
        
        if response_data.get('Code') == '101':
            return self._update_customer(partner)
        
        elif response_data.get('Code') != '100':
            warning_message = _("Weighbridge API - add_customer for '%s' (%d) got the unexpected code '%s' - %s" % (partner.display_name, partner.id, response_data.get('Code'), response_data.get('Description') or '/'))
            _logger.warning(warning_message)
            raise ValidationError(warning_message)
        
        else:
            wb_cust.write({'customer_code': response_data.get('AffectedId')})
    
    def _update_customer(self, partner):
        wb_cust = self.get_wb_customer_record(partner)
        if not wb_cust:
            return self._create_customer(partner)
        
        if not wb_cust.customer_code:
            wb_cust.set_cutomer_code()
            if not wb_cust.customer_code:
                wb_cust.sudo().unlink()
                return self._update_customer(partner)
                # raise ValidationError(_("Not able to get weighbridge contact id of %s (%s)!") % (partner.display_name, partner.id))
        
        payload = {
            "Cust_Code": wb_cust.customer_code,
            "Short_No": str(partner.id),
            "Cust_Name": partner.name or None,
            "Add1": partner.street or None,
            "Add2": partner.street2 or None,
            "Contact_No": partner.phone or None,
            "WhatsApp_No": partner.mobile or None,
            "Email_ID": partner.email or None,
            "Group_Name": None,
            "Cust_Add1": partner.street or None,
            "Cust_Add2": partner.street2 or None,
            "Cust_Add3": None,
            "Cust_Add4": None,
            "Cust_Add5": None,
            "Cust_Country": partner.country_id.name or None,
            "Cust_State": partner.state_id.name or None,
            "Cust_Parent": partner.parent_id.name or None,
            "ALTERID": str(partner.id),
            "GUID": partner.weighbridge_uuid,
            "CompGUID": self.company_id.weighbridge_uuid or None,
            "Cust_PinCode": None,
        }
        response_data = self.__make_weighbridge_request('put', 'customer/update_customer', payload=payload, log_record=partner)
        
        if response_data.get('Code') == '103':
            return self.with_context(weighbridge_force_report_customer_create=True)._create_customer(partner)
        
        if response_data.get('Code') != '100':
            warning_message = _("Weighbridge API - update_customer for '%s' (%d) got the unexpected code '%s' - %s" % (partner.display_name, partner.id, response_data.get('Code'), response_data.get('Description') or '/'))
            _logger.warning(warning_message)
            raise ValidationError(warning_message)
        
        elif not wb_cust.customer_code:
            wb_cust.write({'customer_code': response_data.get('AffectedId')})
    
    def _get_all_products(self):
        return self.__make_weighbridge_request('get', 'product/view_all_products')
    
    def _create_product(self, product):
        wb_prod = self.get_wb_product_record(product)
        
        if wb_prod and not self._context.get('weighbridge_force_report_product_create'):
            return self._update_product(product)
        
        if not wb_prod:
            wb_prod = self.env['weighbridge.product'].sudo().create({
                'weighbridge_account_id': self.id,
                'product_id': product.id,
            })
        
        if not product.weighbridge_uuid:
            product.sudo().weighbridge_uuid = uuid.uuid4()
        
        product_name = product.name.strip()
        if product.product_template_attribute_value_ids:
            product_name += f" ({', '.join(v.name for v in product.product_template_attribute_value_ids)})"
        
        payload = {
            "Short_No": str(product.id),
            "Prod_Name": product_name,
            "Prod_Unit": product.uom_id.name or None,
            "PARENT": product.categ_id.name or None,
            "Unit_Name": product.uom_id.name or None,
            "Standard_Weight": str(product.weight),
            "ALTERID": str(product.id),
            "GUID": product.weighbridge_uuid,
            "CompGUID": self.company_id.weighbridge_uuid or None,
        }
        response_data = self.__make_weighbridge_request('post', 'product/add_product', payload=payload, log_record=product)
        
        if response_data.get('Code') == '101' and not self._context.get('weighbridge_force_report_product_create'):
            return self._update_product(product)
        
        elif response_data.get('Code') != '100':
            warning_message = _("Weighbridge API - add_product for '%s' (%d) got the unexpected code '%s' - %s" % (product.display_name, product.id, response_data.get('Code'), response_data.get('Description') or '/'))
            _logger.warning(warning_message)
            raise ValidationError(warning_message)
        
        else:
            wb_prod.write({'product_code': response_data.get('AffectedId')})
    
    def _update_product(self, product):
        wb_prod = self.get_wb_product_record(product)
        if not wb_prod:
            return self._create_product(product)
        
        if not wb_prod.product_code:
            wb_prod.set_product_code()
            if not wb_prod.product_code:
                raise ValidationError(_("Not able to get weighbridge product id of %s (%s)!") % (product.display_name, product.id))
        
        product_name = product.name.strip()
        if product.product_template_attribute_value_ids:
            product_name += f" ({', '.join(v.name for v in product.product_template_attribute_value_ids)})"
        
        payload = {
            "Prod_Code": wb_prod.product_code,
            "Short_No": str(product.id),
            "Prod_Name": product_name,
            "Prod_Unit": product.uom_id.name or None,
            "PARENT": product.categ_id.name or None,
            "Unit_Name": product.uom_id.name or None,
            "Standard_Weight": str(product.weight),
            "ALTERID": str(product.id),
            "GUID": product.weighbridge_uuid,
            "CompGUID": self.company_id.weighbridge_uuid or None,
        }
        response_data = self.__make_weighbridge_request('put', 'product/update_product', payload=payload, log_record=product)
        
        if response_data.get('Code') == '103':
            return self.with_context(weighbridge_force_report_product_create=True)._create_product(product)
        
        if response_data.get('Code') != '200':
            warning_message = _("Weighbridge API - update_product for '%s' (%d) got the unexpected code '%s' - %s" % (product.display_name, product.id, response_data.get('Code'), response_data.get('Description') or '/'))
            _logger.warning(warning_message)
            raise ValidationError(warning_message)
        
        elif not wb_prod.product_code:
            wb_prod.write({'product_code': response_data.get('AffectedId')})
    
    def _remove_product(self, product):
        wb_prod = self.get_wb_product_record(product)
        if not wb_prod:
            return
        
        if not wb_prod.product_code:
            wb_prod.set_product_code()
            
            if not wb_prod.product_code:
                raise ValidationError(_("Weighbridge API - remove_product for '%s' (%d) could not get the weighbridge product code." % (product.display_name, product.id)))
        
        payload = {
            "id": wb_prod.product_code,
        }
        response_data = self.__make_weighbridge_request('delete', 'product/delete_product_by_id', payload=payload, log_record=product)
        
        if response_data.get('Code') != '300':
            warning_message = _("Weighbridge API - remove_product for '%s' (%d) got the unexpected code '%s' - %s" % (product.display_name, product.id, response_data.get('Code'), response_data.get('Description') or '/'))
            _logger.warning(warning_message)
            raise ValidationError(warning_message)
        
        else:
            wb_prod.unlink()
    
    def _get_all_out_stock_movements(self): # "sales orders"
        return self.__make_weighbridge_request('get', 'sales/view_all_salesorder')
    
    def _get_all_in_stock_movements(self): # "purchase orders"
        return self.__make_weighbridge_request('get', 'purchase/view_all_purchasorder')
    
    def _report_stock_movement(self, picking, in_out_movement):
        partner = picking.partner_id or picking.company_id.partner_id
        
        wb_cust = self.get_wb_customer_record(partner)
        if not wb_cust:
            self._create_customer(partner)
        
        items_data = []
        for stk_mv in picking.move_ids_without_package:
            product = stk_mv.product_id
            
            wb_prod = self.get_wb_product_record(product)
            if not wb_prod:
                self._create_product(product)
            
            product_name = product.name.strip()
            if product.product_template_attribute_value_ids:
                product_name += f" ({', '.join(v.name for v in product.product_template_attribute_value_ids)})"
            
            unit_price = stk_mv.sale_line_id.price_unit or stk_mv.purchase_line_id.price_unit
            
            items_data.append({
                "ITEMNO": product.id,
                "ITEMNAME": product_name,
                "GODOWNNAME": (in_out_movement == 'out' and picking.location_id or picking.location_dest_id).warehouse_id.name or None,
                "QTY": str(int(stk_mv.product_uom_qty)),
                "RATE": str(int(unit_price)),
                "AMOUNT": round(unit_price * stk_mv.product_uom_qty, 2),
                "BALANCEQTY": str(int(stk_mv.product_uom_qty)),
                "DUEDATE": picking.scheduled_date.strftime("%Y-%m-%d"),
            })
        
        order_ref = picking.name or ''
        if picking.sale_id:
            order_ref = f'{picking.sale_id.name} - {order_ref}'
        elif picking.purchase_id:
            order_ref = f'{picking.purchase_id.name} - {order_ref}'
        
        payload = {
            "VOUCHERNO": picking.id,
            "ORDERNO": order_ref,
            "ORDERDATE": picking.date.strftime("%Y-%m-%d"),
            "VOUCHERLEDNAME": partner.name or None,
            "VOUCHERSTATE": partner.state_id.name or None,
            "VOUCHERCOUNTRY": partner.country_id.name or self.company_id.country_id.name or None,
            "PARTYNAME": partner.name or None,
            "PARTYADDRESS": partner.street or None,
            "CONTACTNUMBER": partner.phone or None,
            "EMAILADDRESS": partner.email and partner.email.split(',')[0].strip() or None,
            "VOUCHERTYPE": in_out_movement == 'out' and "Sales Order" or "Purchase",
            "ITEMS": items_data,
        }
        if not picking.weighbridge_code:
            if in_out_movement == 'out':
                endpoint = 'sales/add_salesorder'
            else:
                endpoint = 'purchase/add_purchasorder'
            
            response_data = self.__make_weighbridge_request('post', endpoint, payload=payload, log_record=picking)
            
            if response_data.get('Code') != '100':
                warning_message = _("Weighbridge API - add stock %s for '%s' (%d) got the unexpected code '%s' - %s" % (in_out_movement, picking.display_name, picking.id, response_data.get('Code'), response_data.get('Description') or '/'))
                _logger.warning(warning_message)
                
                if response_data.get('Code') != '101':  # Record Exist
                    raise ValidationError(warning_message)
        
        else:
            if in_out_movement == 'out':
                endpoint = 'sales/update_salesorder'
            else:
                endpoint = 'purchase/update_purchase'
            
            response_data = self.__make_weighbridge_request('put', endpoint, payload=payload, log_record=picking)
            
            if response_data.get('Code') != '200':
                warning_message = _("Weighbridge API - update stock %s for '%s' (%d) got the unexpected code '%s' - %s" % (in_out_movement, picking.display_name, picking.id, response_data.get('Code'), response_data.get('Description') or '/'))
                _logger.warning(warning_message)
                raise ValidationError(warning_message)
        
        if not picking.weighbridge_code:
            picking.sudo().write({'weighbridge_code': response_data.get('AffectedId')})
    
    def _remove_stock_movement(self, picking, in_out_movement):
        payload = {
            'id': picking.weighbridge_code,
        }
        
        if in_out_movement == 'out':
            endpoint = 'sales/delete_sales_by_id'
        else:
            endpoint = 'purchase/delete_purchase_by_id'
        
        response_data = self.__make_weighbridge_request('delete', endpoint, payload=payload, log_record=picking)
        
        if response_data.get('Code') not in ('103', '300'):
            warning_message = _("Weighbridge API - delete stock %s for '%s' (%d) got the unexpected code '%s' - %s" % (in_out_movement, picking.display_name, picking.id, response_data.get('Code'), response_data.get('Description') or '/'))
            _logger.warning(warning_message)
            raise ValidationError(warning_message)
        
        picking.sudo().weighbridge_code = False
    
    def _get_auth_token(self):
        self.ensure_one()
        
        payload = {
            'UserName': self.username,
            'Password': self.password,
        }
        response_data = self.__make_weighbridge_request('post', 'login/checklogin', payload=payload, no_header_token=True)
        
        if not response_data.get('Token'):
            raise ValidationError(_("Weighbridge API - Unable to get the API access token - %s") % response_data.get('Description'))
        
        token, token_datetime = response_data['Token'], fields.Datetime.now()
        _TOKEN_CACHE[(self.env.cr.dbname, self.id)] = (token, token_datetime)
        self._store_auth_token(token, token_datetime)
        return token
    
    def _store_auth_token(self, token, token_datetime):
        self.ensure_one()        
        self.flush_recordset()
        
        try:
            with self.env.registry.cursor() as cr:
                cr.execute("""
                    UPDATE weighbridge_account
                       SET token = %s, token_datetime = %s
                     WHERE id IN (SELECT id FROM weighbridge_account WHERE id = %s FOR UPDATE SKIP LOCKED)
                """, (token, token_datetime, self.id))
        except Exception:
            _logger.info("Weighbridge API - unable to store the new API token of account %s, kept only in the worker cache", self.id, exc_info=True)
    
    def _get_valid_auth_token(self, force_new=False):
        self.ensure_one()
        
        token, token_datetime = _TOKEN_CACHE.get((self.env.cr.dbname, self.id), (None, None))
        if self.token and self.token_datetime and (not token_datetime or self.token_datetime > token_datetime):
            token, token_datetime = self.token, self.token_datetime
        
        if force_new or not token or not token_datetime or (fields.Datetime.now() - token_datetime).total_seconds() >= _TOKEN_MAX_AGE_SECONDS:
            token = self._get_auth_token()
        
        return token
    
    def _create_sync_log(self, http_method, endpoint, payload=None, form_data=None, log_record=None, response=None, response_data=None, error=None, duration=0.0):
        self.ensure_one()
        
        def to_text(value):
            if value is None:
                return False
            if not isinstance(value, str):
                value = json.dumps(value, indent=2, default=str, ensure_ascii=False)
            return value[:_SYNC_LOG_MAX_TEXT_SIZE]
        
        vals = {
            'weighbridge_account_id': self.id,
            'http_method': http_method.upper(),
            'endpoint': endpoint,
            'payload': to_text(payload or form_data),
            'response_status': response is not None and response.status_code or False,
            'response_body': response is not None and to_text(response.text) or False,
            'api_code': isinstance(response_data, dict) and str(response_data.get('Code') or '') or False,
            'api_description': isinstance(response_data, dict) and str(response_data.get('Description') or '') or False,
            'state': error and 'error' or 'success',
            'error_message': error and str(error) or False,
            'duration': duration,
            'user_id': self.env.uid,
        }
        if log_record:
            vals.update({
                'res_model': log_record._name,
                'res_id': log_record.id,
                'res_name': log_record.display_name,
            })
        
        try:
            with self.env.registry.cursor() as cr:
                self.env(cr=cr, su=True)['weighbridge.sync.log'].create(vals)
        except Exception:
            _logger.exception("Weighbridge API - unable to write the sync log of '%s'", endpoint)
    
    def __make_weighbridge_request(self, http_method, endpoint, payload=None, form_data=None, headers=None, timeout=60, no_header_token=False, raise_401=False, log_record=None):
        self.ensure_one()
        
        if self.state != 'active':
            raise ValidationError(_("Only active weighbridge accounts can make requests to weighbridge API."))
        
        request_url = f"{self.url}/{endpoint}"
        request_headers = dict(headers or {})
        
        if not no_header_token:
            request_headers['Authorization'] = f'Bearer {self._get_valid_auth_token(force_new=raise_401)}'
        
        log_request = endpoint != 'login/checklogin'
        response = response_data = None
        start_time = time.monotonic()
        
        try:
            if log_request:
                _logger.info(f"""WEIGHBRIDGE Request:
  - URL: {request_url}
  - HTTP Method: {http_method.upper()}
  - Payload: {payload or ' - No Payload - '}
            """)
            
            response = getattr(requests, http_method)(request_url, json=payload, params=form_data, headers=request_headers, timeout=timeout)
            
            if response.status_code == 401 and not no_header_token and not raise_401:
                if log_request:
                    self._create_sync_log(http_method, endpoint, payload=payload, form_data=form_data, log_record=log_record, response=response, error=_('Unauthorized, retrying with a new API token'), duration=time.monotonic() - start_time)
            
            else:
                if not (200 <= response.status_code < 300):
                    raise ValidationError(_(f"Weighbridge request got an unexpected HTTP code '{response.status_code}'"))
                
                response_data = response.json()
                
                if log_request:
                    self._create_sync_log(http_method, endpoint, payload=payload, form_data=form_data, log_record=log_record, response=response, response_data=response_data, duration=time.monotonic() - start_time)
                
                return response_data
        
        except ValidationError as exp:
            if log_request:
                self._create_sync_log(http_method, endpoint, payload=payload, form_data=form_data, log_record=log_record, response=response, error=exp, duration=time.monotonic() - start_time)
            raise
        
        except Exception as exp:
            _logger.exception(f"Weighbridge request to '{endpoint}' raised an exception! Payload: {payload or '{}'}")
            if log_request:
                self._create_sync_log(http_method, endpoint, payload=payload, form_data=form_data, log_record=log_record, response=response, error=exp, duration=time.monotonic() - start_time)
            raise ValidationError(_(f'Weighbridge request failed! Problem: {exp}'))
        
        return self.__make_weighbridge_request(http_method, endpoint, payload=payload, form_data=form_data, headers=headers, timeout=timeout, no_header_token=False, raise_401=True, log_record=log_record)
    

class WeighbridgeCustomer(models.Model):
    _name = 'weighbridge.customer'
    _description = 'Weighbridge Customer'
    _log_access = False
    
    weighbridge_account_id = fields.Many2one('weighbridge.account', 'Weighbridge Account', required=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', 'Customer', required=True, ondelete='cascade')
    customer_code = fields.Integer('WB Customer Code')
    
    _sql_constraints = [
        ('unique_weighbridge_account_partner', 'UNIQUE(weighbridge_account_id, partner_id)', 'Only one weighbridge account/customer allowed.'),
    ]
    
    def _auto_init(self):
        super()._auto_init()
        
        self._cr.execute("""
            CREATE INDEX IF NOT EXISTS weighbridge_customer_account_partner_idx
                      ON weighbridge_customer(weighbridge_account_id, partner_id)
        """)
    
    def set_cutomer_code(self):
        for weighbridge_account in self.weighbridge_account_id:
            if weighbridge_account.state == 'active':
                all_customers_data = weighbridge_account._get_all_customers()
                for wcust in self:
                    wcust_data = next((cdata for cdata in all_customers_data if cdata.get('short_No') == wcust.partner_id.id), None)
                    if wcust_data:
                        wcust.customer_code = wcust_data['cust_Code']
                    else:
                        wcust_data = next((cdata for cdata in all_customers_data if cdata.get('cust_Name') == wcust.partner_id.name), None)
                        if wcust_data:
                            wcust.customer_code = wcust_data['cust_Code']
    
    def _cron_update_customer_codes(self):
        self.sudo().search([('customer_code','=',False)]).set_cutomer_code()
    

class WeighbridgeProduct(models.Model):
    _name = 'weighbridge.product'
    _description = 'Weighbridge Product'
    _log_access = False
    
    weighbridge_account_id = fields.Many2one('weighbridge.account', 'Weighbridge Account', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Product', required=True, ondelete='cascade')
    product_code = fields.Integer('WB Product Code')
    
    _sql_constraints = [
        ('unique_weighbridge_account_partner', 'UNIQUE(weighbridge_account_id, partner_id)', 'Only one weighbridge account/customer allowed.'),
    ]
    
    def _auto_init(self):
        super()._auto_init()
        
        self._cr.execute("""
            CREATE INDEX IF NOT EXISTS weighbridge_product_account_product_idx
                      ON weighbridge_product(weighbridge_account_id, product_id)
        """)
    
    def set_product_code(self):
        for weighbridge_account in self.weighbridge_account_id:
            if weighbridge_account.state == 'active':
                all_products_data = weighbridge_account._get_all_products()
                
                for wprod in self:
                    wprod_data = next((pdata for pdata in all_products_data if pdata.get('short_No') == wprod.product_id.id), None)
                    if wprod_data:
                        wprod.product_code = wprod_data['prod_Code']
                    else:
                        product_name = wprod.product_id.name.strip()
                        if wprod.product_id.product_template_attribute_value_ids:
                            product_name += f" ({', '.join(v.name for v in wprod.product_id.product_template_attribute_value_ids)})"
                        
                        wprod_data = next((pdata for pdata in all_products_data if pdata.get('prod_Name') == product_name), None)
                        if wprod_data:
                            wprod.product_code = wprod_data['prod_Code']
                    
    def _cron_update_product_codes(self):
        self.sudo().search([('product_code','=',False)]).set_product_code()
    