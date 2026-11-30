# Payment intelligence
Each invoice's outstanding balance is its supplied net payable less qualifying applied allocations, floored at zero. Allocations count only when their actual payment is settled and both allocation/payment dates satisfy the effective and knowledge cutoffs. Future allocation arrays are excluded from exported evidence.

Ageing uses contractual due date, with not-due, 1–30, 31–60, 61–90, 91–180, 181–365 and over-365-day buckets. Missing due dates have their own unavailable bucket and are never classified overdue. Summary ageing covers all selected invoices; evidence is paginated.

The deterministic partial-payment fixture has 9,000 paise payable, 3,000 allocated and 6,000 outstanding. The national dataset may have no remaining balance; do not invent overdue invoices for display. Approval-time and retention metrics require additional source fields.

