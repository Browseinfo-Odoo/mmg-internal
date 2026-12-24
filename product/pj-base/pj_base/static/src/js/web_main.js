/** @odoo-module **/

import { url } from "@web/core/utils/urls";
import { patch } from "@web/core/utils/patch";
import { HomeMenu } from "@web_enterprise/webclient/home_menu/home_menu";

patch(HomeMenu.prototype, {
    setup() {
    	super.setup();
    	if(this.env.services.company.currentCompany.has_web_background_image) {
        	this.background_image_url = url('/web/image', {
                model: 'res.company',
                field: 'web_background_image',
                id: this.env.services.company.currentCompany.id,
            });
        } else {
    		this.background_image_url = '/web_enterprise/static/img/background-light.svg';
    	}
    }
});
