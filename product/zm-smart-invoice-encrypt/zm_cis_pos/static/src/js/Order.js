/** @odoo-module */

import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { PosOrderline } from "@point_of_sale/app/models/pos_order_line";
import { Orderline } from "@point_of_sale/app/generic_components/orderline/orderline";
import { getTaxesAfterFiscalPosition, getTaxesValues } from "@point_of_sale/app/models/utils/tax_utils";

import {roundPrecision as round_pr} from "@web/core/utils/numbers";
import { patch } from "@web/core/utils/patch";


patch(PosOrder.prototype, {
	setup(vals) {
		super.setup(vals);
		
		this.zm_sdc_info = undefined;
		this.is_refund = false;
		this.zm_refunded_receipt = undefined;
		this.is_copy = false;
		this.zm_lpo_number = false;
	},
	
	export_for_printing(){
		var props_data = super.export_for_printing(...arguments);
		
		if (this.company.zm_cis_active){
			props_data.zm_sdc_info = {
				zm_rcpt_dt: this.zm_cis_conf_datetime,
				zm_sdc_id: this.zm_cis_sale_sdcId,
				zm_rcpt_nb: this.zm_cis_sale_rcptNo,
				zm_int_data: this.zm_cis_sale_intrlData,
				zm_rcpt_sig: this.zm_cis_sale_rcptSign,
				zm_sale_id: this.zm_cis_sale_invcNo,
				zm_mrc: this.company_id.zm_cis_mrc || this.zm_cis_sale_mrcNo,
				zm_qrcode_url: this.zm_cis_sale_qrCodeUrl,
			};
			props_data.zm_tax_details = this.zm_get_tax_details();
			props_data.zm_refunded_receipt = this.refunded_order_id ? this.refunded_order_id.zm_cis_sale_invcNo : null;
			props_data.zm_sdc_qrcode = this.zm_get_sdc_qrcode(props_data);
			props_data.zm_cis_version = this.company.zm_cis_version;
			props_data.zm_lpo_number = this.zm_lpo_number;
			props_data.address = this.company.address;
			props_data.odoo_supplier = this.company.odoo_supplier;
			props_data.is_refund = (typeof this.refunded_order_id !== 'undefined') ? true : false;
			props_data.is_copy = this.is_copy;
		}
		
		return props_data;
	},
  	
	get_tax_details(){
		var taxDetails = super.get_tax_details();
		
		if (this.company.zm_cis_active) {
			return taxDetails.sort((a, b) => a.tax.zm_tax_type_code.localeCompare(b.tax.zm_tax_type_code));
		} else {
			return taxDetails;
		}
	},
	
	zm_get_tax_details(){
		var details = {};
		var fulldetails = [];
		
		for(var idx in this.lines){
			var line = this.lines[idx];
			var ldetails = line.zm_get_tax_details();
			for(var id in ldetails){
				if(ldetails.hasOwnProperty(id)){
					if (!details[id]) {
						details[id] = {
							base: 0.0,
							amount: 0.0
						}
					}
					
					details[id].base += ldetails[id].base;
					details[id].amount += ldetails[id].amount;
				}
			}
		}
		
		for(var id in details){
			if(details.hasOwnProperty(id)){
				var tax = this.models["account.tax"].get(id);
				fulldetails.push({amount: details[id].amount, base: details[id].base, tax: tax, name: tax.invoice_label || tax.zm_tax_type_code});
			}
		}
		
		return fulldetails.sort((a, b) => a.tax.zm_tax_type_code.localeCompare(b.tax.zm_tax_type_code));
	},
	
	zm_get_sdc_qrcode(receipt) {
		if(receipt.zm_sdc_info && receipt.zm_sdc_info.zm_qrcode_url) {
			var qrcodjs = new QRCode(document.createElement("div"), {
				   text: receipt.zm_sdc_info.zm_qrcode_url,
				   width: 64,
				   height: 64,
				   colorDark : "#000000",
				   colorLight : "#ffffff",
				   correctLevel : QRCode.CorrectLevel.M
				   });
			qrcodjs._oDrawing._fSuccess();
			return qrcodjs._el.lastElementChild.src;
		}
		else {
			return null;
		}
	}
});


patch(PosOrderline.prototype, {	
	getDisplayData() {
		const result = super.getDisplayData(...arguments);
		
		if (this.company.zm_cis_active){
			result.vat_label = this.zm_get_vat_label();
			
			const prices = this.get_all_prices();
			
			result.discount_perc = this.get_discount();
			result.unit_price_without_discount = this.get_unit_price();
			result.unit_price_with_discount = round_pr(result.unit_price_without_discount * (1.0 - result.discount_perc / 100.0), this.currency.rounding);
			result.total_amount_with_discount = prices.priceWithTax;
			result.total_amount_without_discount = prices.priceWithTaxBeforeDiscount;
		}
		
		return result;
	},
	
	zm_get_vat_label(){
   		if (this.tax_ids) {
			return this.tax_ids[0].invoice_label;
		}
		else {
			return '';
		}
	},
	
	zm_get_tax_details(){
		var taxed_detail = {};
		
		const qty = this.get_quantity();
		const product = this.get_product();
		const priceUnit = this.get_unit_price();
		const discount = this.get_discount();
		const priceUnitAfterDiscount = priceUnit * (1.0 - discount / 100.0);
				
		let taxes = this.tax_ids || product.taxes_id;
		const fiscalPosition = this.order_id.fiscal_position_id;
		if (fiscalPosition) {
			taxes = getTaxesAfterFiscalPosition(taxes, fiscalPosition, this.models);
		}
		
		const taxesData = getTaxesValues(
			taxes,
			priceUnitAfterDiscount,
			qty,
			product,
			this.config._product_default_values,
			this.company,
			this.currency
		);
		
		for(var idx in taxesData.taxes_data){
			var tax = taxesData.taxes_data[idx];
			taxed_detail[tax.id] = {
				amount: tax.tax_amount,
				base: tax.base_amount
			}
		}
		
		return taxed_detail;
	},
	
});


patch(Orderline, {
	props: {
		...Orderline.props,
		line: {
			...Orderline.props.line,
			shape: {
				...Orderline.props.line.shape,
				vat_label: { type: String, optional: true },
				discount_perc: { type: Number, optional: true },
				unit_price_without_discount: { type: Number, optional: true },
				unit_price_with_discount: { type: Number, optional: true },
				total_amount_with_discount: { type: Number, optional: true },
				total_amount_without_discount: { type: Number, optional: true },
			},
		},
	},
});
