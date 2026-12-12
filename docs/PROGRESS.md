# Progress note

## Done
- Django admin removed; the owner/staff area lives under `/studio/` in the new `staff` app.
- Staff authentication (email + password), throttling, POST logout, password change,
  superuser-only staff account management and `deactivate_customer_accounts`.
- Studio dashboard, paintings, categories, orders, deliveries, COD ledger, reports + CSV,
  gallery settings, audit log.
- Online payment code paths and templates removed; COD only.
- Gallery settings singleton (`gallery.GalleryProfile`) drives the public footer/About/Contact
  and the checkout delivery charge.
- Audit actions extended for staff, painting, category and settings events.
- 110 tests passing across the project.

## Open items / notes
- PostgreSQL prints a collation-version warning (2.43 vs 2.44) in this environment; tests pass.
- The `wishlist` app is no longer installed but its migrations/tables remain. Drop them later
  if the data is not needed.
- `accounts.CustomerAddress` is kept for historical data but is no longer used by checkout.
- The `reports` app remains an uninstalled placeholder; reporting lives in `staff`.
