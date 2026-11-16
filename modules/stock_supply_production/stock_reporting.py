# This file is part of Tryton.  The COPYRIGHT file at the top level of
# this repository contains the full copyright notices and license terms.

from trytond.pool import Pool, PoolMeta
from trytond.transaction import Transaction


class InventoryTurnover(metaclass=PoolMeta):
    __name__ = 'stock.reporting.inventory.turnover'

    def get_lead_time(self, name):
        pool = Pool()
        Location = pool.get('stock.location')
        transaction = Transaction()
        context = transaction.context

        lead_time = super().get_lead_time(name)
        if location := context.get('location'):
            location = Location(location)
            if (location.type == 'warehouse'
                    and self.product_reference.producible):
                if self.product:
                    production_lead_times = self.product.production_lead_times
                else:
                    production_lead_times = sum(
                        (p.production_lead_times
                            for p in self.product_template.products),
                        start=())
                production_lead_time = min(
                    (plt.lead_time for plt in production_lead_times
                        if plt.lead_time is not None),
                    default=None)
                if production_lead_time is not None:
                    if lead_time is not None:
                        lead_time = min(lead_time, production_lead_time)
                    else:
                        lead_time = production_lead_time
        return lead_time
