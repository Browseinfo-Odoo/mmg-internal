/** @odoo-module **/

import { patch } from "@web/core/utils/patch";

import { ExportDataDialog } from "@web/views/view_dialogs/export_data_dialog";
import { rpc } from "@web/core/network/rpc";

patch(ExportDataDialog.prototype, {
	setup() {
		super.setup();
		this.rpc = rpc;
    },
});
