/** @odoo-module */

import { PosStore } from "@point_of_sale/app/store/pos_store";
import { patch } from "@web/core/utils/patch";
import { ZmOrderReceipt } from "@zm_cis_pos/js/OrderReceipt";


patch(PosStore.prototype, {
	
    getReceiptHeaderData(order) {
		const headerdata = super.getReceiptHeaderData(...arguments);
		headerdata.receipt = order;
		return headerdata;
    },
    
    async printReceipt({ basic = false, order = this.get_order() } = {}) {
		if (this.company.zm_cis_active && !basic){
			var receipt_data = this.orderExportForPrinting(order);
			receipt_data.is_copy = true;
			
	        await this.printer.print(
	            ZmOrderReceipt,
	            {
	                data: receipt_data,
	                formatCurrency: this.env.utils.formatCurrency,
	            },
	            { webPrintFallback: true }
	        );
	        const nbrPrint = order.nb_print;
	        await this.data.write("pos.order", [order.id], { nb_print: nbrPrint + 1 });
	        return true;
		
		} else {
			return super.printReceipt(...arguments);
		}
    }
    
});