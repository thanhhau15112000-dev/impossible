from unittest.mock import patch
from types import SimpleNamespace
from odoo.addons.refund_agent.models import email_verification as otp
env=env(user=env.ref("base.user_admin").id,su=False)
class Session(dict):
    uid=env.uid
    sid='one'
session=Session()
def make(name,count,expected):
    src='sales' if name.startswith("SO") else 'pos'
    order=env['sale.order' if src=='sales' else 'pos.order'].search([('name','=',name)])
    w=env['refund.order.lookup'].create({})
    line=env['refund.order.lookup.line'].create(dict(lookup_id=w.id,order_id=order.id,source=src,order_name=name))
    w._open_products(line)
    assert w.session_verified==expected
    w.product_ids.filtered('available_qty')[:count].write(dict(chosen=True,return_qty=1,reason_code='damaged'))
    a=w.action_create_tickets()
    cases=env["refund.case"].browse([a['res_id']] if 'res_id' in a else a['domain'][0][2])
    print(name,cases.mapped('state'))
    assert len(cases)==1 and len(cases.line_ids)==count and all(c.state==('verified' if expected else 'draft') for c in cases)
    return cases
with patch.object(otp,'request',SimpleNamespace(session=session)),patch.object(type(env['refund.case']),'_deliver_code') as mail:
    cases=make('SO001',2,False)
    c=cases[0]
    c.action_send_otp(c.version)
    code=mail.call_args.args[-1]
    assert 'error' in c.action_verify_otp(c.version,'000000' if code!='000000' else '111111')
    assert not c._intake_proof(c._otp_order())
    assert c.action_verify_otp(c.version,code)['verified']
    assert all(r.state=='verified' for r in cases)
    print('multi-line OTP OK')
    # Ticket đã xác minh đang giữ hàng: hủy để có hàng cho lượt kế thừa phiên.
    for r in cases.sudo(): r._transition_state('verified','cancelled',reason='Giải phóng số lượng')
    make('SO001',1,True)
    make('SO188',1,False)
    make('POS107',1,False)
    session.sid='two'
    make('SO001',1,False)
    assert mail.call_count==1
    print('PASS')
env.cr.rollback()
