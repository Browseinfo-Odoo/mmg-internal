# -*- coding: utf-8 -*-

from odoo import http, fields
from odoo.http import request, Response
from odoo.exceptions import UserError

import json
import logging

_logger = logging.getLogger(__name__)


class WeighbridgeController(http.Controller):
    
    @http.route(["/api-docs/weighbridge"], methods=["GET"], type="http", auth="public")
    def get_docs(self, **params):
        return request.render("ai_mtme_weighbridge.weighbridge_docs")
    
    @http.route('/weighbridge_ticket', type='http', auth='none', methods=['POST'], cors='*', csrf=False)
    def record_weighbridge_ticket(self):
        if not self._weighbridge_authentication():
            return Response(json.dumps({"message": "Unauthorized"}), status=401, mimetype="application/json")
        
        env = request.env
        env.su = True
        cr = env.cr
        
        try:
            payload = request.httprequest.json
            weighbridge_tickets_env = env['weighbridge.ticket']
            products_env = env['product.product']
            
            picking_id = payload.get('order_id')
            if not picking_id:
                return Response(json.dumps({"message": "'order_id' missing but required!"}), status=400, mimetype="application/json")
            picking = env['stock.picking'].browse(picking_id)
            if not picking.exists():
                return Response(json.dumps({"message": f"Delivery with 'order_id' {picking_id} not found!"}), status=404, mimetype="application/json")
            
            if not picking.weighbridge_sync:
                return Response(json.dumps({"message": f"Delivery with 'order_id' {picking_id} with weighbridge sync disabled!"}), status=400, mimetype="application/json")
            
            weighbridge_account = picking.weighbridge_account_id
            if not weighbridge_account:
                return Response(json.dumps({"message": f"Delivery with 'order_id' {picking_id} with weighbridge account disabled!"}), status=400, mimetype="application/json")
            
            name = payload.get('ticket_number')
            if not name:
                return Response(json.dumps({"message": "'ticket_number' missing but required!"}), status=400, mimetype="application/json")
            
            cr.execute("SELECT id FROM weighbridge_ticket WHERE weighbridge_account_id = %s AND name = %s AND picking_id = %s", (weighbridge_account.id, name, picking_id))
            duplicated_ticket_tpl = cr.fetchone()
            if duplicated_ticket_tpl and duplicated_ticket_tpl[0]:
                return Response(json.dumps({"message": f"Ticket '{name}' with order ID '{picking_id}' already previously posted!"}), status=406, mimetype="application/json")
            
            available_types = [s[0] for s in weighbridge_tickets_env._fields['type'].selection]
            type = payload.get('ticket_type')
            if not type:
                return Response(json.dumps({"message": "'ticket_type' missing but required!"}), status=400, mimetype="application/json")
            type = type.lower()
            if type not in available_types:
                return Response(json.dumps({"message": f"'ticket_type' incorrect value received. Expect one of: {', '.join(available_types)}"}), status=400, mimetype="application/json")
            
            if 'gross_weight' not in payload:
                return Response(json.dumps({"message": "'gross_weight' missing but required!"}), status=400, mimetype="application/json")
            try:
                gross_weight = float(payload['gross_weight'])
            except ValueError:
                return Response(json.dumps({"message": "'gross_weight' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
            
            if 'tare_weight' not in payload:
                return Response(json.dumps({"message": "'tare_weight' missing but required!"}), status=400, mimetype="application/json")
            try:
                tare_weight = float(payload['tare_weight'])
            except ValueError:
                return Response(json.dumps({"message": "'tare_weight' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
            
            if 'net_weight' not in payload:
                return Response(json.dumps({"message": "'net_weight' missing but required!"}), status=400, mimetype="application/json")
            try:
                net_weight = float(payload['net_weight'])
            except ValueError:
                return Response(json.dumps({"message": "'net_weight' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
            
            if 'deduction_weight' not in payload:
                return Response(json.dumps({"message": "'deduction_weight' missing but required!"}), status=400, mimetype="application/json")
            try:
                deduction_weight = float(payload['deduction_weight'])
            except ValueError:
                return Response(json.dumps({"message": "'deduction_weight' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
            
            if 'final_weight' not in payload:
                return Response(json.dumps({"message": "'final_weight' missing but required!"}), status=400, mimetype="application/json")
            try:
                final_weight = float(payload['final_weight'])
            except ValueError:
                return Response(json.dumps({"message": "'final_weight' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
                        
            partner_name = payload.get('contact_name')
            truck = payload.get('truck_plate')
            
            line_items = payload.get('line_items')
            if not line_items or not isinstance(line_items, list):
                return Response(json.dumps({"message": "'line_items' missing or in incorrect format (expected array)!"}), status=400, mimetype="application/json")
            
            lines_data = []
            for line_item in line_items:
                product_id = line_item.get('product_id')
                if not product_id:
                    return Response(json.dumps({"message": "'product_id' on 'line_items' missing but required!"}), status=400, mimetype="application/json")
                product = products_env.browse(product_id)
                if not product.exists():
                    return Response(json.dumps({"message": f"'product_id' {product_id} on 'line_items' not found!"}), status=404, mimetype="application/json")
                
                product_name = line_item.get('product_name')
                if not product_name:
                    return Response(json.dumps({"message": "'product_name' on 'line_items' missing but required!"}), status=400, mimetype="application/json")
                
                price_unit = line_item.get('rate')
                if price_unit:
                    try:
                        price_unit = float(price_unit)
                    except ValueError:
                        return Response(json.dumps({"message": "'rate' on 'line_items' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
                
                amount_total = line_item.get('amount')
                if amount_total:
                    try:
                        amount_total = float(amount_total)
                    except ValueError:
                        return Response(json.dumps({"message": "'amount' on 'line_items' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
                
                if 'quantity_total' not in line_item:
                    return Response(json.dumps({"message": "'quantity_total' on 'line_items' missing but required!"}), status=400, mimetype="application/json")
                try:
                    quantity_total = float(line_item['quantity_total'])
                except ValueError:
                    return Response(json.dumps({"message": "'quantity_total' on 'line_items' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
                            
                if 'quantity_balance' not in line_item:
                    return Response(json.dumps({"message": "'quantity_balance' on 'line_items' missing but required!"}), status=400, mimetype="application/json")
                try:
                    quantity_balance = float(line_item['quantity_balance'])
                except ValueError:
                    return Response(json.dumps({"message": "'quantity_balance' on 'line_items' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
                
                if 'quantity' not in line_item:
                    return Response(json.dumps({"message": "'quantity' on 'line_items' missing but required!"}), status=400, mimetype="application/json")
                try:
                    quantity = float(line_item['quantity'])
                except ValueError:
                    return Response(json.dumps({"message": "'quantity' on 'line_items' with incorrect format, expected decimal/float number!"}), status=400, mimetype="application/json")
                            
                lines_data.append((0,0,{
                    'product_number': product_id,
                    'product_name': product_name,
                    'price_unit': price_unit,
                    'amount_total': amount_total,
                    'quantity_total': quantity_total,
                    'quantity_balance': quantity_balance,
                    'quantity': quantity,
                    'product_id': product.id,
                }))
            
            weighbridge_ticket = weighbridge_tickets_env.create({
                'weighbridge_account_id': weighbridge_account.id,
                'name': name,
                'type': type,
                'order_number': picking_id,
                'partner_name': partner_name,
                'truck': truck,
                'gross_weight': gross_weight,
                'tare_weight': tare_weight,
                'net_weight': net_weight,
                'deduction_weight': deduction_weight,
                'final_weight': final_weight,
                'picking_id': picking.id,
                'line_ids': lines_data,
                'actual_date': fields.Date.today(),
            })
            
            try:
                weighbridge_ticket.process()
            except UserError as exp:
                cr.rollback()
                return Response(json.dumps({"message": f"It was not possible to process the ticket: {exp}"}), status=400, mimetype="application/json")
            
            return Response(json.dumps({"message": f"Ticket {weighbridge_ticket.id} created and successfully processed!"}), status=200, mimetype="application/json")
            
        except:
            cr.rollback()
            _logger.exception('Weighbridge exception')
            return Response(json.dumps({"message": "BadRequest"}), status=400, mimetype="application/json")
    
    def _weighbridge_authentication(self):
        api_key = request.httprequest.headers.get('Authorization')
        if not api_key:
            _logger.warning(f"Failed API authentication! No 'Authorization' header or empty!")
            return False
        
        user_id = request.env['res.users.apikeys']._check_credentials(scope='weighbridge', key=api_key)
        
        if user_id:
            request.env.user = request.env['res.users'].browse(user_id)
            request.env.uid = user_id
            return True
        
        else:
            _logger.warning(f"Failed API authentication! Authorization: {api_key}")
            return False
        
        return True
    