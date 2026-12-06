import unittest

from refunds import RefundError, RefundService


class RefundServiceTest(unittest.TestCase):
    def setUp(self):
        self.service = RefundService({"A1": 5000})

    def test_creates_a_refund(self):
        refund = self.service.create_refund("A1", 2000)
        self.assertEqual((refund.order_id, refund.amount_cents), ("A1", 2000))

    def test_rejects_unknown_order(self):
        with self.assertRaises(RefundError):
            self.service.create_refund("Z9", 100)

    def test_rejects_non_positive_amount(self):
        with self.assertRaises(RefundError):
            self.service.create_refund("A1", 0)

    def test_rejects_refund_above_paid_amount(self):
        self.service.create_refund("A1", 4000)
        with self.assertRaises(RefundError):
            self.service.create_refund("A1", 2000)


if __name__ == "__main__":
    unittest.main()
