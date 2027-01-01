import { onWillStart, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { registry } from "@web/core/registry";
import { ListController } from "@web/views/list/list_controller";
import { listView } from "@web/views/list/list_view";

class RefundCaseListController extends ListController {
    static template = "refund_agent.RefundCaseListView";

    setup() {
        super.setup();
        this.orm = useService("orm");
        this.roleState = useState({
            views: [],
            active: this.props.context?.rf_view_role || "all",
            open: false,
        });
        onWillStart(async () => {
            this.roleState.views = await this.orm.call("refund.case", "get_available_role_views", []);
        });
    }

    get currentRoleLabel() {
        if (this.roleState.active === "all") return "Góc nhìn: Tất cả";
        const found = this.roleState.views.find((v) => v.key === this.roleState.active);
        return found ? `Góc nhìn: ${found.label}` : "Góc nhìn: Tất cả";
    }

    toggleRoleMenu() {
        this.roleState.open = !this.roleState.open;
    }

    async switchRoleView(roleKey) {
        this.roleState.open = false;
        const action = await this.orm.call("refund.case", "action_open_role_home", [roleKey === "all" ? false : roleKey]);
        return this.actionService.doAction(action, { clearBreadcrumbs: true });
    }

    async createRecord(options) {
        // Only intake staff can open the order lookup wizard.
        if (!(await user.hasGroup("refund_agent.group_refund_intake"))) {
            return super.createRecord(options);
        }
        return this.actionService.doAction("refund_agent.refund_lookup_recent");
    }
}

registry.category("views").add("refund_case_list", {
    ...listView,
    Controller: RefundCaseListController,
});
