# This file is part of Tryton.  The COPYRIGHT file at the top level of
# this repository contains the full copyright notices and license terms.

from collections import defaultdict

from trytond.model import fields
from trytond.pool import Pool, PoolMeta
from trytond.pyson import Eval, If
from trytond.transaction import Transaction


class InventoryTurnover(metaclass=PoolMeta):
    __name__ = 'stock.reporting.inventory.turnover'

    lead_time = fields.Function(
        fields.TimeDelta("Lead Time"),
        'get_lead_time')
    lead_time_demand = fields.Function(
        fields.Float("Lead Time Demand", digits=(None, 3)),
        'get_lead_time_demand')
    order_point = fields.Function(
        fields.Many2One(
            'stock.order_point', "Order Point",
            depends=['order_point_min_quantity', 'order_point_max_quantity']),
        'get_order_point')
    order_point_min_quantity = fields.Function(
        fields.Float("Order Point Minimal Quantity", digits='unit'),
        'get_order_point_quantity')
    order_point_max_quantity = fields.Function(
        fields.Float("Order Point Max Quantity", digits='unit'),
        'get_order_point_quantity')

    def get_lead_time(self, name):
        pool = Pool()
        Location = pool.get('stock.location')
        transaction = Transaction()
        context = transaction.context

        lead_time = None
        if location := context.get('location'):
            location = Location(location)
            if (location.type == 'warehouse'
                    and self.product_reference.purchasable):
                suppliers = list(
                    self.product_reference.product_suppliers_used())
                lead_time = min(
                    (s.lead_time for s in suppliers
                        if s.lead_time is not None),
                    default=None)
                if lead_time is None:
                    lead_time = min(
                        (s.average_lead_time for s in suppliers
                            if s.average_lead_time is not None),
                        default=None)
        return lead_time

    def get_lead_time_demand(self, name):
        if self.lead_time is not None and self.output_quantity is not None:
            days = self.lead_time.total_seconds() / (60 * 60 * 24)
            demand = self.output_quantity * days
            return self.unit.ceil(round(demand, 3))

    @classmethod
    def get_order_point(cls, records, name):
        pool = Pool()
        OrderPoint = pool.get('stock.order_point')
        transaction = Transaction()
        context = transaction.context

        company = context.get('company')
        location = context.get('location')
        products = {r.product: r.id for r in records if r.product}

        order_points = defaultdict(type(None))
        for order_point in OrderPoint.search([
                    ('company', '=', company),
                    ('location', '=', location),
                    ('product', 'in', list(products.keys())),
                    ]):
            order_points[products[order_point.product]] = order_point.id
        return order_points

    def get_order_point_quantity(self, name):
        if self.order_point:
            field_name = name[len('order_point_'):]
            if self.order_point.type == 'internal':
                if field_name == 'min_quantity':
                    field_name = 'target_quantity'
            else:
                if field_name == 'max_quantity':
                    field_name = 'target_quantity'
            return getattr(self.order_point, field_name)

    @classmethod
    def view_attributes(cls):
        return super().view_attributes() + [
            ('/tree/field[@name="order_point"]', 'visual',
                If(Eval('lead_time_demand',
                        Eval('order_point_min_quantity', 0))
                    > Eval('order_point_min_quantity', 0),
                    'danger',
                    If(Eval('lead_time_demand',
                            Eval('order_point_max_quantity', 0))
                        < Eval('order_point_max_quantity', 0),
                        'warning', ''))),
            ]
