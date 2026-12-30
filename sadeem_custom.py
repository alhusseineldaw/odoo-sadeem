# -*- coding: utf-8 -*-
"""Sadeem Custom - Odoo customization module.
Approval workflow, management KPIs and overdue alerts for Sadeem.
Author: Alhussein Eldaw, Rawabi Systems, Muscat, Oman.
"""
from odoo import api, fields, models
from odoo.exceptions import UserError


class SadeemApproval(models.Model):
    _name = "sadeem.approval"
    _description = "Sadeem Approval Request"
    _order = "create_date desc"

    name = fields.Char(required=True)
    amount = fields.Monetary(currency_field="currency_id")
    currency_id = fields.Many2one("res.currency", default=lambda s: s.env.company.currency_id)
    requester_id = fields.Many2one("res.users", default=lambda s: s.env.user, required=True)
    approver_id = fields.Many2one("res.users")
    state = fields.Selection(
        [("draft", "Draft"), ("pending", "Pending"),
         ("approved", "Approved"), ("rejected", "Rejected")],
        default="draft", required=True)
    note = fields.Text()

    def action_submit(self):
        for rec in self:
            if rec.amount <= 0:
                raise UserError("Amount must be greater than zero.")
            rec.state = "pending"

    def action_approve(self):
        for rec in self:
            rec.write({"state": "approved", "approver_id": self.env.user.id})

    def action_reject(self):
        for rec in self:
            rec.write({"state": "rejected", "approver_id": self.env.user.id})


class SadeemDashboard(models.TransientModel):
    _name = "sadeem.dashboard"
    _description = "Sadeem Management KPIs"

    @api.model
    def get_kpis(self):
        """Return headline numbers for the management dashboard."""
        SaleOrder = self.env["sale.order"]
        Invoice = self.env["account.move"]
        return {
            "open_quotations": SaleOrder.search_count([("state", "in", ["draft", "sent"])]),
            "confirmed_orders": SaleOrder.search_count([("state", "in", ["sale", "done"])]),
            "overdue_invoices": Invoice.search_count([
                ("move_type", "=", "out_invoice"),
                ("payment_state", "in", ["not_paid", "partial"]),
                ("invoice_date_due", "<", fields.Date.today()),
            ]),
            "pending_approvals": self.env["sadeem.approval"].search_count(
                [("state", "=", "pending")]),
        }
