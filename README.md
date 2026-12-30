# Odoo Sadeem

Odoo ERP implementation and customization for Sadeem: sales, purchasing, inventory, accounting, HR and management reporting in one integrated system.

## Overview
This project configures and extends Odoo around Sadeem's daily operations, replacing scattered spreadsheets with controlled workflows, approvals and real-time stock and financial visibility.

## Modules & Features
- Sales: quotations, orders, pricelists, customer follow-up
- Purchase: RFQs, vendor orders, receipts and bills
- Inventory: multi-location stock, barcode operations, reorder rules
- Accounting: invoices, payments, VAT (5%), bank reconciliation, reports
- HR & Payroll: employees, attendance, leave, contracts
- Custom module (`sadeem_custom.py`): approval workflow, dashboard KPIs, overdue alerts
- Role-based access rights per department

## Tech Stack
- Odoo 17/18, Python, PostgreSQL, XML views, QWeb reports
- Docker or Ubuntu deployment, daily automated backups

## Project Structure
```
sadeem_custom.py   # Custom Odoo model: approvals, KPIs, alerts
README.md
```

## Getting Started
```bash
git clone https://github.com/alhusseineldaw/odoo-sadeem.git
# copy sadeem_custom.py into your Odoo addons path as a module,
# then update the Apps list and install "Sadeem Custom".
```

## Implementation Notes
- Chart of accounts and taxes localized for Oman (OMR, 5% VAT)
- Opening balances and product/customer data migration
- User training and go-live support plan

## Roadmap
- WhatsApp / email notifications for approvals
- E-invoicing integration
- Mobile dashboard for management

## Author
Alhussein Eldaw — Rawabi Systems, Muscat, Oman
GitHub: https://github.com/alhusseineldaw
