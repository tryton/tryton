=========================================
Stock Supply Reporting Inventory Scenario
=========================================

Imports::

    >>> import datetime as dt
    >>> from decimal import Decimal
    >>> from unittest.mock import patch

    >>> from proteus import Model
    >>> from trytond.ir.date import Date
    >>> from trytond.modules.company.tests.tools import create_company
    >>> from trytond.modules.currency.tests.tools import get_currency
    >>> from trytond.modules.stock.move import Move
    >>> from trytond.tests.tools import activate_modules, assertEqual

Patch today::

    >>> mock = patch.object(Date, 'today', return_value=dt.date(2026, 1, 15))
    >>> _ = mock.start()

Patch on_change_with_assignation_required::

    >>> _ = patch.object(
    ...     Move, 'on_change_with_assignation_required',
    ...     return_value=False).start()

Patch check_origin::

    >>> _ = patch.object(
    ...     Move, 'check_origin',
    ...     return_value=set()).start()

Activate modules::

    >>> config = activate_modules('stock_supply', create_company)

    >>> InventoryTurnover = Model.get('stock.reporting.inventory.turnover')
    >>> Location = Model.get('stock.location')
    >>> Move = Model.get('stock.move')
    >>> OrderPoint = Model.get('stock.order_point')
    >>> Party = Model.get('party.party')
    >>> Period = Model.get('stock.period')
    >>> ProductTemplate = Model.get('product.template')
    >>> UoM = Model.get('product.uom')

Get currency::

    >>> currency = get_currency()

Create party::

    >>> supplier = Party(name="Supplier")
    >>> supplier.save()

Create product::

    >>> unit, = UoM.find([('name', '=', "Unit")])

    >>> template = ProductTemplate()
    >>> template.name = 'Product'
    >>> template.default_uom = unit
    >>> template.type = 'goods'
    >>> template.purchasable = True
    >>> product_supplier = template.product_suppliers.new()
    >>> product_supplier.party = supplier
    >>> product_supplier.lead_time = dt.timedelta(days=5)
    >>> template.save()
    >>> product, = template.products

Get stock locations::

    >>> warehouse_loc, = Location.find([('code', '=', 'WH')])
    >>> supplier_loc, = Location.find([('code', '=', 'SUP')])
    >>> customer_loc, = Location.find([('code', '=', 'CUS')])
    >>> storage_loc, = Location.find([('code', '=', 'STO')])

Create order point::

    >>> order_point = OrderPoint(product=product)
    >>> order_point.type = 'purchase'
    >>> order_point.location = warehouse_loc
    >>> order_point.min_quantity = 1
    >>> order_point.target_quantity = 3
    >>> order_point.save()

Fill warehouse::

    >>> move = Move()
    >>> move.product = product
    >>> move.from_location = supplier_loc
    >>> move.to_location = storage_loc
    >>> move.quantity = 10
    >>> move.effective_date = dt.date(2026, 1, 1)
    >>> move.unit_price = Decimal('10.0000')
    >>> move.currency = currency
    >>> move.click('do')
    >>> move.state
    'done'

    >>> move = Move()
    >>> move.product = product
    >>> move.from_location = storage_loc
    >>> move.to_location = customer_loc
    >>> move.unit = unit
    >>> move.quantity = 5
    >>> move.effective_date = dt.date(2026, 1, 1)
    >>> move.unit_price = Decimal('20.0000')
    >>> move.currency = currency
    >>> move.click('do')
    >>> move.state
    'done'

    >>> move = Move()
    >>> move.product = product
    >>> move.from_location = storage_loc
    >>> move.to_location = customer_loc
    >>> move.unit = unit
    >>> move.quantity = 3
    >>> move.effective_date = dt.date(2026, 1, 10)
    >>> move.unit_price = Decimal('20.0000')
    >>> move.currency = currency
    >>> move.click('do')
    >>> move.state
    'done'

Check Inventory turnover::

    >>> with config.set_context(
    ...         location=warehouse_loc.id,
    ...         from_date=dt.date(2026, 1, 1),
    ...         to_date=dt.date(2026, 1, 20),
    ...         product_type='product.product'):
    ...     turnover, = InventoryTurnover.find([])

    >>> turnover.output_quantity
    0.4
    >>> turnover.lead_time
    datetime.timedelta(days=5)
    >>> turnover.lead_time_demand
    2.0
    >>> assertEqual(turnover.order_point, order_point)
    >>> turnover.order_point_min_quantity
    1.0
    >>> turnover.order_point_max_quantity
    3.0
