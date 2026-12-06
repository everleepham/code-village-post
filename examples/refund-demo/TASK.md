# Task: make refunds idempotent

Clients sometimes retry `create_refund` after a timeout, which can refund the same order twice.

Add an optional idempotency key to `RefundService.create_refund`. A retry with the same key must not create a second refund. Keep the existing behaviour for calls without a key.
