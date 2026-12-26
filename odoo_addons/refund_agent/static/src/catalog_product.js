import { Component, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

class CatalogProduct extends Component {
    static props = standardFieldProps;
    static template = xml`
        <button type="button" class="btn btn-link text-start w-100 p-0"
                t-on-click.stop="openOrders" t-esc="props.record.data[props.name]"/>
    `;

    setup() {
        this.action = useService("action");
    }

    openOrders() {
        const record = this.props.record;
        return this.action.doActionButton({
            type: "object",
            name: "action_orders",
            resModel: record.resModel,
            resId: record.resId,
            resIds: [record.resId],
            context: record.context,
        });
    }
}

registry.category("fields").add("refund_catalog_product", {
    component: CatalogProduct,
    supportedTypes: ["char"],
});
