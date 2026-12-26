"""Gắn dòng nhập trả cho Ticket đã nhận hàng trước khi có return_move_id."""


def migrate(cr, version):
    cr.execute("""
        UPDATE refund_case_line AS line
           SET return_move_id = move.id
          FROM refund_case AS ticket, stock_move AS move, stock_move AS outgoing
         WHERE line.case_id = ticket.id
           AND move.picking_id = ticket.return_picking_id
           AND outgoing.id = move.origin_returned_move_id
           AND outgoing.sale_line_id = line.sale_line_id
           AND move.state = 'done'
           AND move.quantity = line.received_qty
           AND line.received_qty > 0
           AND line.return_move_id IS NULL
    """)
