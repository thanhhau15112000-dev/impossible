"""Endpoint JSON-RPC trả danh sách phường/xã theo tỉnh/thành phố cho form frontend."""

from odoo.http import Controller, request, route


class GocSetUpAddressController(Controller):
    @route(
        "/gocsetup/vn_wards/<int:state_id>",
        type="jsonrpc",
        auth="public",
        methods=["POST"],
        website=True,
        readonly=True,
    )
    def vn_wards_by_state(self, state_id: int, **kwargs):
        state = request.env["res.country.state"].sudo().browse(state_id).exists()
        if not state or state.country_id.code != "VN":
            return {"wards": []}
        wards = request.env["gocsetup.vn.ward"].sudo().search_read(
            [("state_id", "=", state.id)],
            ["id", "name", "code"],
            order="name asc, code asc",
        )
        return {"wards": wards}
