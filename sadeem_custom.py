# -*- coding: utf-8 -*-
"""Sadeem Custom - professional Odoo customization (v2.0).
Approval workflow with amount-based routing, categories, priorities,
due dates and overdue escalation, management KPIs, and pure-Python
business logic that is unit-testable without an Odoo server
(run: python sadeem_custom.py --test). Inside Odoo it registers
the sadeem.approval model as before.
Author: Alhussein Eldaw, Rawabi Systems, Muscat, Oman.
"""
import argparse
from collections import Counter
from datetime import date, timedelta
try:
    from odoo import api, fields, models
    from odoo.exceptions import UserError
    HAS_ODOO = True
except ImportError:  # standalone / CI mode
    HAS_ODOO = False
    class UserError(Exception):
        pass
    class _Field:
        def __init__(self, *args, **kwargs):
            self.args, self.kwargs = args, kwargs
    class _Fields:
        def __getattr__(self, name):
            return _Field
    class _Models:
        Model = object
    class _Api:
        @staticmethod
        def depends(*args):
            return lambda fn: fn
        @staticmethod
        def model(fn):
            return fn
    fields, models, api = _Fields(), _Models(), _Api()

# ---------- pure business logic (tested in CI) ----------
APPROVAL_LIMITS = [(100, 'team_lead'), (1000, 'manager'), (10000, 'director'), (float('inf'), 'owner')]
CATEGORIES = ('purchase', 'expense', 'discount', 'leave', 'project', 'other')

def approval_route(amount):
    """Who must approve an amount (OMR)."""
    if amount < 0:
        raise ValueError('amount cannot be negative')
    for limit, role in APPROVAL_LIMITS:
        if amount <= limit:
            return role
    return 'owner'

def sla_days(priority):
    return {'low': 5, 'normal': 3, 'high': 1, 'urgent': 0}.get(priority, 3)

def due_date(priority, start=None):
    return (start or date.today()) + timedelta(days=sla_days(priority))

def is_overdue(state, due, today=None):
    return state == 'pending' and due is not None and due < (today or date.today())

def compute_kpis(requests):
    """requests: iterable of dicts with state/amount/category."""
    reqs = list(requests)
    by_state = Counter(r['state'] for r in reqs)
    approved = [r for r in reqs if r['state'] == 'approved']
    decided = by_state['approved'] + by_state['rejected']
    return {
        'total_requests': len(reqs),
        'by_state': dict(by_state),
        'approved_amount_omr': round(sum(r['amount'] for r in approved), 3),
        'pending_amount_omr': round(sum(r['amount'] for r in reqs if r['state'] == 'pending'), 3),
        'approval_rate_pct': round(100 * by_state['approved'] / decided, 1) if decided else 0.0,
        'by_category': dict(Counter(r.get('category', 'other') for r in reqs)),
        'routes': dict(Counter(approval_route(r['amount']) for r in reqs)),
    }

def validate_request(name, amount, category):
    errors = []
    if not (name or '').strip():
        errors.append('title is required')
    if amount is None or amount <= 0:
        errors.append('amount must be greater than zero')
    if category not in CATEGORIES:
        errors.append('unknown category: ' + str(category))
    return errors

# ---------- Odoo model ----------
class SadeemApproval(models.Model):
    _name = 'sadeem.approval'
    _description = 'Sadeem Approval Request'
    _order = 'priority desc, create_date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin'] if HAS_ODOO else []

    name = fields.Char(required=True, tracking=True)
    amount = fields.Monetary(currency_field='currency_id', tracking=True)
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id if HAS_ODOO else None)
    requester_id = fields.Many2one('res.users', required=True)
    approver_id = fields.Many2one('res.users', tracking=True)
    category = fields.Selection([(c, c.title()) for c in CATEGORIES], default='purchase', required=True)
    priority = fields.Selection([('low', 'Low'), ('normal', 'Normal'), ('high', 'High'), ('urgent', 'Urgent')], default='normal', required=True)
    state = fields.Selection([('draft', 'Draft'), ('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')], default='draft', required=True, tracking=True)
    due_date_field = fields.Date(string='Due Date')
    decided_on = fields.Datetime(readonly=True)
    required_role = fields.Char(compute='_compute_required_role', store=True)
    is_overdue_field = fields.Boolean(string='Overdue', compute='_compute_overdue')
    note = fields.Text()
    rejection_reason = fields.Text()

    @api.depends('amount')
    def _compute_required_role(self):
        for rec in self:
            rec.required_role = approval_route(rec.amount or 0)

    def _compute_overdue(self):
        for rec in self:
            rec.is_overdue_field = is_overdue(rec.state, rec.due_date_field)

    def action_submit(self):
        for rec in self:
            errors = validate_request(rec.name, rec.amount, rec.category)
            if errors:
                raise UserError('; '.join(errors))
            rec.state = 'pending'
            rec.due_date_field = due_date(rec.priority)
        return True

    def action_approve(self):
        for rec in self:
            if rec.state != 'pending':
                raise UserError('Only pending requests can be approved.')
            rec.state = 'approved'
            if HAS_ODOO:
                rec.decided_on = fields.Datetime.now()
        return True

    def action_reject(self):
        for rec in self:
            if rec.state != 'pending':
                raise UserError('Only pending requests can be rejected.')
            rec.state = 'rejected'
            if HAS_ODOO:
                rec.decided_on = fields.Datetime.now()
        return True

    def action_reset_draft(self):
        for rec in self:
            rec.state = 'draft'
            rec.rejection_reason = False
        return True

    @api.model
    def cron_escalate_overdue(self):
        """Daily cron: flag pending requests past their SLA due date."""
        if not HAS_ODOO:
            return []
        overdue = self.search([('state', '=', 'pending'), ('due_date_field', '<', fields.Date.today())])
        for rec in overdue:
            rec.message_post(body='Approval overdue since %s - please decide or escalate.' % rec.due_date_field)
        return overdue.ids

    @api.model
    def management_kpis(self):
        if not HAS_ODOO:
            return compute_kpis([])
        records = self.search([])
        return compute_kpis([{'state': r.state, 'amount': r.amount or 0, 'category': r.category} for r in records])

def demo():
    sample = [
        {'state': 'approved', 'amount': 250.0, 'category': 'purchase'},
        {'state': 'approved', 'amount': 80.0, 'category': 'expense'},
        {'state': 'pending', 'amount': 5400.0, 'category': 'project'},
        {'state': 'rejected', 'amount': 40.0, 'category': 'discount'},
    ]
    print('KPIs:', compute_kpis(sample))
    print('Route for 5,400 OMR:', approval_route(5400))

def self_test():
    assert approval_route(50) == 'team_lead'
    assert approval_route(500) == 'manager'
    assert approval_route(5000) == 'director'
    assert approval_route(50000) == 'owner'
    assert sla_days('urgent') == 0 and sla_days('low') == 5
    assert is_overdue('pending', date(2020, 1, 1)) is True
    assert is_overdue('approved', date(2020, 1, 1)) is False
    assert validate_request('', -1, 'nope') and not validate_request('Laptops', 900, 'purchase')
    kpis = compute_kpis([{'state': 'approved', 'amount': 100, 'category': 'purchase'},
                         {'state': 'rejected', 'amount': 50, 'category': 'expense'}])
    assert kpis['approval_rate_pct'] == 50.0 and kpis['approved_amount_omr'] == 100
    print('ALL TESTS PASSED: odoo-sadeem (odoo present:', HAS_ODOO, ')')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Sadeem approval logic')
    parser.add_argument('--test', action='store_true')
    args = parser.parse_args()
    self_test() if args.test else demo()
