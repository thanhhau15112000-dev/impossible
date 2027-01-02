"""Run in an Odoo shell on a fresh gocsetup_demo database only. Rolls back all test data."""
from unittest.mock import Mock, patch

from odoo.addons.itc_return_demo import portal
from odoo.addons.refund_agent.services import read_order_snapshot


def check(env):
    assert env.cr.dbname == 'gocsetup_demo'
    reader = env['refund.order.source']._session()
    for name, expected in [('SO004', (2, 1, 0)), ('SO188', (1, 0, 0)), ('POS107', (1, 0, 0))]:
        channel = 'sales' if name.startswith('SO') else 'pos'
        order = env['sale.order' if channel == 'sales' else 'pos.order'].search([('name', '=', name)])
        snap = read_order_snapshot(reader, channel, order.id)
        item = snap.lines[0]
        assert (item.ordered_qty, item.returned_qty, item.held_qty) == expected, name
        if name == 'SO188':
            assert snap.total_collected_amount == 0
    assert not env['stock.move.line'].search_count([
        ('state', '=', 'done'), ('product_id.tracking', '=', 'serial'), ('lot_id', '=', False),
    ])
    assert not env['stock.quant'].search_count([('location_id.usage', '=', 'internal'), ('quantity', '<', 0)])
    user=env.ref('gocsetup_demo.portal_user_kh01')
    req=Mock(env=env(user=user.id,su=False))
    req.render.side_effect=lambda view,values:"ok"
    req.redirect.return_value="ok"
    req.httprequest.files.getlist.return_value=[]
    with patch.object(portal,'request',req):
        controller=portal.CustomerReturns()
        controller.returns()
        values=req.render.call_args.args[1]
        print(len(values['items']))
        channel, order, lines = next(i for i in values['items'] if i[1].name == "SO001")
        params = {}
        for item, available in lines:
            if available:
                params[f"qty_{item.line_ref.line_id}"] = "1"
                params[f"reason_{item.line_ref.line_id}"] = "damaged"
        controller.start(channel, order.id, **params)
        controller.returns()
        cases=[x['case'] for x in req.render.call_args.args[1]['cards']]
        assert cases[0].state=='waiting_return' and len(cases[0].line_ids) == 2
        print([c.state for c in cases])
        req.env=env(user=env.ref('gocsetup_demo.portal_user_kh02').id,su=False)
        try: controller._case(cases[0].id)
        except portal.NotFound: print('ownership OK')
        else: raise AssertionError


if __name__ == '__main__':
    try:
        check(env)
    finally:
        env.cr.rollback()
