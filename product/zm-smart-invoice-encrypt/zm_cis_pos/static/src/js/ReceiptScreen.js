/** @odoo-module */

import { ReceiptScreen } from "@point_of_sale/app/screens/receipt_screen/receipt_screen";
import { ZmOrderReceipt, ZmReceiptHeader } from "@zm_cis_pos/js/OrderReceipt";


ReceiptScreen.components = {
    ...ReceiptScreen.components,
    ZmOrderReceipt,
    ZmReceiptHeader
};
