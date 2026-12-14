# This file is part of Tryton.  The COPYRIGHT file at the top level of
# this repository contains the full copyright notices and license terms.

from trytond.pool import Pool
from trytond.tests.test_tryton import ModuleTestCase, with_transaction


class QualityTestCase(ModuleTestCase):
    "Test Quality module"
    module = 'quality'
    extras = ['stock', 'production']

    @with_transaction()
    def test_inspect_operations(self):
        "Test if inspect operations exist"
        pool = Pool()
        Inspect = pool.get('quality.inspect', type='wizard')
        ModelData = pool.get('ir.model.data')

        inspect = Inspect()

        for xml_id, operation in inspect._operations.items():
            ModelData.get_id(xml_id)


del ModuleTestCase
