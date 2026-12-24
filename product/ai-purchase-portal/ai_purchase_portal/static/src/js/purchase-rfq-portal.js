/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";
import { rpc } from "@web/core/network/rpc";

publicWidget.registry.MyPOUpdateLineButton = publicWidget.Widget.extend({
    selector: ".o_portal_purchase_sidebar a.js_update_line_json",
    events: {
        click: "_onClick",
    },

    start: function () {
        var self = this;
        return this._super.apply(this, arguments).then(function () {
            self.elems = self._getUpdatableElements();
            // eslint-disable-next-line no-unused-vars
            self.elems.$linePriceUnit.change(function (ev) {
                var price = parseFloat(this.value);
                console.log(ev);
                console.log(price);
                // self._onChangePriceUnit(price);
            });
        });
    },
    
    _onChangePriceUnit: function (price) {
        var href = this.$el.attr("href");
        var orderID = href.match(/my\/purchase\/([0-9]+)/);
        var lineID = href.match(/update_line\/([0-9]+)/);
        var params = {
            line_id: parseInt(lineID[1], 10),
            remove: this.$el.is('[href*="remove"]'),
            unlink: this.$el.is('[href*="unlink"]'),
            input_price: price >= 0 ? price : false,
        };
        var token = href.match(/token=([\w\d-]*)/)[1];
        if (token) {
            params.access_token = token;
        }

        orderID = parseInt(orderID[1], 10);
        this._callUpdateLineRoute(orderID, params).then(
            this._updateOrderValues.bind(this)
        );
    },

    _onClick: function (ev) {
        ev.preventDefault();
        var price = this.$el.closest("td").find(".js_po_line_price_unit").val();
        price = parseFloat(price);
        return this._onChangePriceUnit(price);
    },
    
    _callUpdateLineRoute: function (order_id, params) {
        var url = "/my/purchase/" + order_id + "/update_line_dict";
        return rpc(url, params);
    },

    _updateOrderValues: function (data) {
        if (!data) {
            window.location.reload();
        }

        var orderAmountTotal = data.order_amount_total;
        var orderAmountUntaxed = data.order_amount_untaxed;
        var orderTotalsTable = $(data.order_totals_table);

        var linePriceUnit = data.order_line_price_unit;
        var linePriceTotal = data.order_line_price_total;
        var linePriceSubTotal = data.order_line_price_subtotal;

        this.elems.$linePriceUnit.val(linePriceUnit);

        if (this.elems.$linePriceTotal.length && linePriceTotal !== undefined) {
            this.elems.$linePriceTotal.text(linePriceTotal);
        }
        if (this.elems.$linePriceSubTotal.length && linePriceSubTotal !== undefined) {
            this.elems.$linePriceSubTotal.text(linePriceSubTotal);
        }

        if (orderAmountUntaxed !== undefined) {
            this.elems.$orderAmountUntaxed.text(orderAmountUntaxed);
        }

        if (orderAmountTotal !== undefined) {
            this.elems.$orderAmountTotal.text(orderAmountTotal);
        }

        if (orderTotalsTable) {
            this.elems.$orderTotalsTable.find("table").replaceWith(orderTotalsTable);
        }
    },
    
    _getUpdatableElements: function () {
        var $parentTr = this.$el.parents("tr:first");
        var $linePriceTotal = $parentTr.find(
            ".oe_order_line_price_total .oe_currency_value"
        );
        var $linePriceSubTotal = $parentTr.find(
            ".oe_order_line_price_subtotal .oe_currency_value"
        );

        if (!$linePriceTotal.length && !$linePriceSubTotal.length) {
            $linePriceTotal = $linePriceSubTotal = $parentTr
                .find(".oe_currency_value")
                .last();
        }

        var $orderAmountUntaxed = $('[data-id="total_untaxed"]').find("span, b");
        var $orderAmountTotal = $('[data-id="total_amount"]').find("span, b");

        if (!$orderAmountUntaxed.length) {
            $orderAmountUntaxed = $orderAmountTotal.eq(1);
            $orderAmountTotal = $orderAmountTotal.eq(0).add($orderAmountTotal.eq(2));
        }

        return {
            $linePriceUnit: this.$el
                .closest(".input-group")
                .find(".js_po_line_price_unit"),
            $linePriceSubTotal: $linePriceSubTotal,
            $linePriceTotal: $linePriceTotal,
            $orderAmountUntaxed: $orderAmountUntaxed,
            $orderAmountTotal: $orderAmountTotal,
            $orderTotalsTable: $("#total"),
        };
    },
});
export default publicWidget.registry.MyPOUpdateLineButton;
