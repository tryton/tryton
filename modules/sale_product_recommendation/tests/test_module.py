# This file is part of Tryton.  The COPYRIGHT file at the top level of
# this repository contains the full copyright notices and license terms.
from trytond.modules.company.tests import CompanyTestMixin
from trytond.tests.test_tryton import ModuleTestCase


class SaleProductRecommendationTestCase(CompanyTestMixin, ModuleTestCase):
    "Test Sale Product Recommendation module"
    module = 'sale_product_recommendation'
    extras = ['sale_point']


del ModuleTestCase
