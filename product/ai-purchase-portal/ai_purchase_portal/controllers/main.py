# -*- coding: utf-8 -*-

import binascii
import logging
from functools import partial

from odoo import fields, _, http
from odoo.exceptions import AccessError, MissingError
from odoo.http import request
from odoo.tools import formatLang

from odoo.addons.purchase.controllers.portal import CustomerPortal

_logger = logging.getLogger(__name__)


class PurchaseRFQPortal(CustomerPortal):
    @http.route(["/my/purchase/<int:order_id>/update_line"], type="json", auth="public", website=True)
    def update_po_line(self, line_id, remove=False, unlink=False, order_id=None, access_token=None, **post):
        values = self.update_line_dict(line_id, remove, unlink, order_id, access_token, **post)
        if values:
            return [values["order_line_price_unit"], values["order_amount_total"]]
        return values

    @http.route(["/my/purchase/<int:order_id>/update_line_dict"], type="json", auth="public", website=True)
    def update_po_line_dict(self, order_id, remove=False, unlink=False, line_id=None, access_token=None, input_price=False, **kwargs):
        try:
            order_sudo = self._document_check_access("purchase.order", order_id, access_token=access_token)
        except (AccessError, MissingError):
            _logger.exception("")
            return request.redirect("/my")

        if order_sudo.state not in ("draft", "sent"):
            return False
        
        order_line = request.env["purchase.order.line"].sudo().browse(int(line_id))
        if order_line.order_id != order_sudo:
            return False
        
        if unlink:
            order_line.unlink()
            return False

        price = input_price if input_price is not False else order_line.price_unit + (-1 if remove else 1)
        price = max(price, 0.0)
        order_line.write({"price_unit": price})
        
        currency = order_sudo.currency_id
        format_price = partial(formatLang, request.env, digits=currency.decimal_places)

        results = {
            "order_line_price_unit": format_price(price),
            "order_line_price_total": format_price(order_line.price_total),
            "order_line_price_subtotal": format_price(order_line.price_subtotal),
            "order_amount_total": format_price(order_sudo.amount_total),
            "order_amount_untaxed": format_price(order_sudo.amount_untaxed),
        }
        try:
            results["order_totals_table"] = request.env["ir.ui.view"]._render_template(
                "ai_purchase_portal.purchase_order_portal_content_totals_table",
                {"purchase_order": order_sudo},
            )
        except ValueError:
            _logger.exception("RFQ: error when updating purchase line")
        return results
    
    @http.route(["/my/purchase/<int:order_id>"], type="http", auth="public", website=True)
    def portal_my_purchase_order(self, order_id=None, access_token=None, **kw):
        response = super().portal_my_purchase_order(order_id, access_token, **kw)
        
        if response.qcontext.get("order") and not kw.get("report_type"):
            purchase_order = response.qcontext["order"]
            response.qcontext["purchase_order"] = purchase_order
            response.template = "ai_purchase_portal.purchase_order_portal_template"
            backend_url = (
                f"/web#model={purchase_order._name}"
                f"&id={purchase_order.id}"
                f"&action={purchase_order._get_portal_return_action().id}"
                f"&view_type=form"
            )
            response.qcontext["backend_url"] = backend_url
        
        if kw.get("message"):
            response.qcontext["message"] = kw["message"]
        
        return response

    @http.route(["/my/purchase/<int:order_id>/accept"], type="json", auth="public", website=True)
    def purchase_order_rfq_accept(self, order_id, access_token=None, name=None, signature=None):
        access_token = access_token or request.httprequest.args.get("access_token")
        try:
            order_sudo = self._document_check_access("purchase.order", order_id, access_token=access_token)
        except (AccessError, MissingError):
            _logger.exception("")
            return {"error": _("Access denied. The access token may have expired.")}

        if not signature:
            return {"error": _("Signature is missing.")}

        if order_sudo.state not in ("draft", "sent"):
            return {
                "force_refresh": True,
                "redirect_url": order_sudo.get_portal_url(query_string="&message=cant_sign"),
            }

        try:
            order_sudo.write({
                "signed_by": name,
                "signed_on": fields.Datetime.now(),
                "signature": signature,
            })
        except (TypeError, binascii.Error):
            _logger.exception("")
            return {"error": _("Invalid signature data.")}

        pdf = request.env["ir.actions.report"].sudo()._render_qweb_pdf("purchase.action_report_purchase_order", [order_sudo.id])[0]

        order_sudo.message_post(
            author_id=request.env.user.partner_id.id if not request.env.user._is_public() else order_sudo.partner_id.id,
            body=_("Purchase Quotation has been sent by %s") % name,
            attachments=[("%s.pdf" % order_sudo.name, pdf)],
            message_type='comment',
            subtype_xmlid='mail.mt_comment'
        )

        return {
            "force_refresh": True,
            "redirect_url": order_sudo.get_portal_url(query_string="&message=sign_ok"),
        }

    @http.route(["/my/purchase/<int:order_id>/decline"], type="http", auth="public", methods=["POST"], website=True)
    def purchase_order_rfq_decline(self, order_id, access_token=None, **post):
        try:
            order_sudo = self._document_check_access("purchase.order", order_id, access_token=access_token)
        except (AccessError, MissingError):
            _logger.exception("")
            return {"error": _("Access denied. The access token may have expired.")}

        message = post.get("decline_message")
        query_string = False

        if message:
            order_sudo.button_cancel()
            order_sudo.message_post(
                author_id=request.env.user.partner_id.id if not request.env.user._is_public() else order_sudo.partner_id.id,
                body=f"Purchase Quotation has been rejected {message}",
                message_type='comment',
                subtype_xmlid='mail.mt_comment',
            )
        else:
            query_string = "&message=cant_reject"

        return request.redirect(order_sudo.get_portal_url(query_string=query_string))

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        
        PurchaseOrder = request.env["purchase.order"]
        if "purchase_count" in counters:
            values["purchase_count"] = (
                PurchaseOrder.search_count([("state", "in", ["sent", "purchase", "done", "cancel"])])
                if PurchaseOrder.check_access_rights("read", raise_exception=False)
                else 0
            )
        return values