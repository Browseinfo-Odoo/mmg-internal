/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { FormController } from "@web/views/form/form_controller";
import { ListController } from "@web/views/list/list_controller";
import { session } from "@web/session";

patch(FormController.prototype, {
    getStaticActionMenuItems() {
        const items = super.getStaticActionMenuItems();
        if (session.restrict_delete && items.delete) {
            items.delete.isAvailable = () => false;
        }
        if (session.restrict_duplicate && items.duplicate) {
            items.duplicate.isAvailable = () => false;
        }
        return items;
    },
});

patch(ListController.prototype, {
    getStaticActionMenuItems() {
        const items = super.getStaticActionMenuItems();
        if (session.restrict_delete && items.delete) {
            items.delete.isAvailable = () => false;
        }
        if (session.restrict_duplicate && items.duplicate) {
            items.duplicate.isAvailable = () => false;
        }
        if (session.restrict_export && items.export) {
            items.export.isAvailable = () => false;
        }
        return items;
    },
});
