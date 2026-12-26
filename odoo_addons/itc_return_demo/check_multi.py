"""Run with Odoo shell on the local demo only. Each scenario rolls back."""
assert env.cr.dbname == 'gocsetup_demo'
from unittest.mock import patch
from odoo.exceptions import UserError
from odoo.addons.itc_return_demo import portal
from types import SimpleNamespace
from odoo.addons.refund_agent.models import email_verification as otp
env=env(user=env.ref("base.user_admin").id,su=False)
class Session(dict):
    uid=env.uid
    sid='one'
session=Session()
def make(name,count,expected,partial):
    src='sales' if name.startswith("SO") else 'pos'
    order=env['sale.order' if src=='sales' else 'pos.order'].search([('name','=',name)])
    w=env['refund.order.lookup'].create({})
    line=env['refund.order.lookup.line'].create(dict(lookup_id=w.id,order_id=order.id,source=src,order_name=name))
    w._open_products(line)
    assert w.session_verified==expected
    w.product_ids[:count].write(dict(chosen=True,return_qty=1,reason_code='damaged'))
    if partial:
        w.product_ids[1].reason_code = 'change_of_mind'
    if name == 'SO188':
        w.product_ids[0].reason_code='wrong_item'
    a=w.action_create_tickets()
    cases=env["refund.case"].browse([a['res_id']] if 'res_id' in a else a['domain'][0][2])
    print(name,cases.mapped('state'))
    assert len(cases)==1 and len(cases.line_ids)==count and all(c.state==('verified' if expected else 'draft') for c in cases)
    return cases

def run(name, count, expected_total, partial=False, decline=False):
    session.clear()
    if partial:
        # Temporary category fixture for the opened hygiene-product exclusion.
        product = env['product.product'].sudo().search([('default_code', '=', 'GS-09')])
        product.categ_id = env['product.category'].sudo().create({'name': 'in_ear'})
    with patch.object(otp, 'request', SimpleNamespace(session=session)), patch.object(
        type(env['refund.case']), '_deliver_code'
    ) as mail:
        c = make(name, count, False, partial)
        c.action_send_otp(c.version)
        assert c.action_verify_otp(c.version, mail.call_args.args[-1])['verified']
        assert mail.call_count == 1

    def step(**kw):
        action = c.action_flow()
        # Bước tính tiền chạy ngay, không mở hộp thoại.
        if 'context' in action:
            env['refund.flow'].with_context(**action['context']).create(kw).action_apply()

    if name.startswith('POS'):
        step(method='ghn', confirm_pickup=True)
        for _ in range(6):
            if c._next_step() != 'shipping':
                break
            c.action_shipping_sync()
        assert c.shipping_status == 'delivered'
    else:
        step(method='counter')
    assert len(c.return_picking_id.move_ids) == count
    step(serials=','.join(filter(None, c.line_ids.mapped('reserved_serials'))))
    for line in c.line_ids:
        condition={'damaged':'loi_nsx','wrong_item':'giao_sai','change_of_mind':'khong_loi'}[line.reason_code]
        step(condition=condition, disposition='stock' if name=='SO188' else 'fault',
             seal='broken' if partial else 'intact', complete=True,
             inspection_photo=env.company.logo)
    assert c.state == 'inspected'
    step()
    def respond(choice):
        user = env.ref('gocsetup_demo.portal_user_kh01')
        req = SimpleNamespace(env=env(user=user.id, su=False), redirect=lambda url: 'ok')
        with patch.object(portal, 'request', req):
            portal.CustomerReturns().confirm(c.id, c.current_assessment_id.id, choice, 'Kiểm tra lại tình trạng hàng')
    if name == 'SO001' and not partial:
        assert c.approval_level == 'Quản lý'
        old = c.current_assessment_id.id
        respond('review')
        assert c.state == 'received' and not c.current_assessment_id
        for dest in ('warranty','liquidation'):
            step(condition='loi_nsx',seal='intact',complete=True,disposition=dest,
                 inspection_note='Kiểm lại '+dest,inspection_photo=env.company.logo)
        assert all(c.line_ids.mapped('inspection_photo'))
        step()
        assert old != c.current_assessment_id.id
        try:
            c.sudo()._confirm_customer(old)
        except UserError:
            pass
        else:
            raise AssertionError('stale offer')
        if decline:
            respond('decline')
            assert not c._next_step() and c.has_rejected
            c.return_channel='counter'
            c.action_demo_close()
            assert c.state=='closed' and not c.payment_id
            print('decline, counter OK')
            return
    if name == 'POS096':
        assert c.approval_level == 'Trưởng ca'
    if expected_total:
        c.sudo()._confirm_customer(c.current_assessment_id.id)
        c.action_demo_approve()
        cashier=c.with_user(env['res.users'].sudo().search([('login', '=', 'chi.demo')]))
        if partial:
            cashier.action_demo_pay()
        else:
            cashier.action_demo_uncertain()
            assert c.state=='approved' and c.checking_payment
            docs=(c.credit_id.id,c.pos_refund_id.id)
            try:
                cashier.action_demo_pay()
            except UserError:
                pass
            else:
                raise AssertionError('duplicate payment')
            cashier.action_demo_reconcile()
            assert c.state=='paid' and not c.checking_payment
            assert docs==(c.credit_id.id,c.pos_refund_id.id)
            print('reconciled without duplicate',c.approval_level)
    else:
        assert c.current_assessment_id.route == 'unpaid'
    if partial:
        c.return_channel='carrier'
        try:
            c.action_demo_close()
        except UserError:
            pass
        else:
            raise AssertionError('missing tracking')
        c.outbound_tracking='DEMO-RETURN'
    c.action_demo_close()
    assert c.state == 'closed'
    moves = env['stock.picking'].search([('origin','=',c.name),('state','=','done'),('picking_type_id.code','=','internal')]).move_ids
    assert len(moves) == count - int(partial)
    print('Destinations',moves.location_dest_id.mapped('name'))
    assert set(moves.move_line_ids.lot_id.ids) == set(c.return_picking_id.move_ids.move_line_ids.lot_id.ids)
    src='sales' if c.line_id.sale_line_id else 'pos'
    from odoo.addons.refund_agent.services import read_order_snapshot
    s=read_order_snapshot(env['refund.order.source']._session(),src,c._otp_order().id)
    print(c.state,s.already_refunded_amount,[(i.returned_qty,i.held_qty) for i in s.lines])
    assert s.already_refunded_amount == expected_total
    assert all(not i.held_qty for i in s.lines)
    assert sum(i.returned_qty for i in s.lines) == count - int(partial)


for name, count, total, partial in [('SO001', 2, 6330000, False), ('POS096', 2, 3329000, False),
                                    ('SO001', 2, 5490000, True), ('SO188', 1, 0, False)]:
    try:
        run(name, count, total, partial)
    finally:
        env.cr.rollback()


try:
    run('SO001',2,6330000,decline=True)
finally:
    env.cr.rollback()
