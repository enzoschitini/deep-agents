# Testing

- **TST-1** A bug fix includes a test that failed before.
- **TST-2** A new rule tests the normal case, the limits and the error case.
- **TST-3** A test checks observable behavior, not internal details.
- **TST-4** The name states the scenario and the result: `test_order_without_items_is_rejected`.
- **TST-5** Tests are independent of order, real network, clock and production data.
- **TST-6** Replace only the boundaries (network, database, clock), not the logic under test.
- **TST-7** A skipped test (`skip`) comes with the reason.
