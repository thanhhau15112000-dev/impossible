import { user } from "@web/core/user";
import { registry } from "@web/core/registry";
import { ListController } from "@web/views/list/list_controller";
import { listView } from "@web/views/list/list_view";

class RefundCaseListController extends ListController {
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
