"""Gỡ liên kết điều khoản tới ô hạn mức duyệt đã bỏ, để còn tạo được phiên bản chính sách mới."""


def migrate(cr, version):
    cr.execute("""
        UPDATE refund_policy_clause
           SET link_topics = link_topics - 'lead_limit'
         WHERE link_topics ? 'lead_limit'
    """)
