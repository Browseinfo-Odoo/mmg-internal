/** @odoo-module **/

import { Component, useEffect, useRef } from "@odoo/owl";
import { omit } from "@web/core/utils/objects";
import { CenteredIcon } from "@point_of_sale/app/generic_components/centered_icon/centered_icon";


export class ZmReceiptHeader extends Component {
    static template = "zm_cis_pos.ZmReceiptHeader";
    static props = {
        data: {
            type: Object,
            shape: {
                company: Object,
                receipt: Object,
                header: { type: [String, { value: false }], optional: true },
                cashier: { type: String, optional: true },
                "*": true,
            },
        },
    };
}


export class ZmOrderWidget extends Component {
    static template = "zm_cis_pos.ZmOrderWidget";
    static props = {
        lines: { type: Array, element: Object },
        slots: { type: Object },
        total: { type: String, optional: true },
        tax: { type: String, optional: true },
    };
    static components = { CenteredIcon };
    setup() {
        this.scrollableRef = useRef("scrollable");
        useEffect(() => {
            this.scrollableRef.el
                ?.querySelector(".orderline.selected")
                ?.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    }
    emptyCartText() {
        return _t("Start adding products");
    }
}


export class ZmOrderline extends Component {
    static template = "zm_cis_pos.ZmOrderline";
    static props = {
        class: { type: Object, optional: true },
        line: {
            type: Object,
            shape: {
                productName: String,
                price: String,
                qty: String,
                unit: { type: String, optional: true },
                unitPrice: String,
                discount: { type: String, optional: true },
                comboParent: { type: String, optional: true },
                oldUnitPrice: { type: String, optional: true },
                customerNote: { type: String, optional: true },
                internalNote: { type: String, optional: true },
                attributes: { type: Array, optional: true },
                "*": true,
            },
        },
        slots: { type: Object, optional: true },
    };
    static defaultProps = {
        class: {},
    };
}


export class ZmOrderReceipt extends Component {
    static template = "zm_cis_pos.ZmOrderReceipt";
    static components = {
        ZmOrderline,
        ZmOrderWidget,
        ZmReceiptHeader,
    };
    static props = {
        data: Object,
        formatCurrency: Function,
    };
    omit(...args) {
        return omit(...args);
    }
}
