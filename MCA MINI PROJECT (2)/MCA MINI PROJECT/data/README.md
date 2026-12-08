# FridgeSmart Data Management

This directory is designated for project datasets, initial seed fixtures, data backups, and documentation concerning the FridgeSmart database layer.

## Active Database
The active development database is located at the project root:
- `FRIDGESMART/db.sqlite3`

## Django Models Overview
The primary database models managed under the `core` application include:
1. **Brand**: Top refrigerator manufacturers (LG, Samsung, Whirlpool, Bosch, Haier, Godrej).
2. **Category**: Refrigerator categories (Single Door, Double Door, Side by Side, French Door, Mini Fridge).
3. **Product**: Comprehensive technical specifications, pricing, energy ratings, dimensions, warranty, and stock status for refrigerator models.
4. **ProductImage**: High-resolution gallery shots (front, open doors, side, back, feature highlights, and specification schematics).
5. **UserProfile**: Customer profiles, phone numbers, delivery addresses, and saved preferences.
6. **Order & OrderItem**: E-commerce order lifecycle, tracking IDs, payment references, and line items.
7. **Payment**: Payment transaction records, Razorpay/UPI mock transaction statuses.
8. **StockHistory**: Inventory adjustments and audit trails.
9. **Wishlist**: Saved refrigerator units per customer account.

## Backup and Restore Fixtures
To generate a JSON dump of the current catalog data:
```bash
python manage.py dumpdata core.Brand core.Category core.Product core.ProductImage --indent 2 > data/catalog_backup.json
```

To load fixtures back into the database:
```bash
python manage.py loaddata data/catalog_backup.json
```
