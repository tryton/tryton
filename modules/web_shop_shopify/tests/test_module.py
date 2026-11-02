# This file is part of Tryton.  The COPYRIGHT file at the top level of
# this repository contains the full copyright notices and license terms.

import os
import unittest
import warnings

from shopify_app import admin_graphql_request

from trytond.modules.party.tests import PartyCheckReplaceMixin
from trytond.modules.web_shop_shopify import SHOPIFY_VERSION
from trytond.modules.web_shop_shopify.common import gid2id, id2gid
from trytond.tests.test_tryton import TEST_NETWORK, ModuleTestCase


class WebShopShopifyTestCase(PartyCheckReplaceMixin, ModuleTestCase):
    'Test Web Shop Shopify module'
    module = 'web_shop_shopify'
    extras = [
        'carrier', 'customs', 'product_image', 'product_image_attribute',
        'product_kit', 'product_measurements', 'sale_discount',
        'sale_invoice_grouping', 'sale_secondary_unit', 'sale_shipment_cost',
        'stock_package_shipping']

    def test_id2gid(self):
        "Test ID to GID"
        self.assertEqual(id2gid('Product', '123'), 'gid://shopify/Product/123')

    def test_gid2id(self):
        "Test GID to ID"
        self.assertEqual(gid2id('gid://shopify/Product/123'), 123)

    @unittest.skipUnless(
        TEST_NETWORK
        and os.getenv('SHOPIFY_ACCESS_TOKEN')
        and os.getenv('SHOPIFY_SHOP'),
        "need network and shopify access")
    def test_version(self):
        "Test last version"
        result = admin_graphql_request(
            query='''{
              publicApiVersions {
                handle
                supported
                }
            }''',
            shop=os.getenv('SHOPIFY_SHOP'),
            access_token=os.getenv('SHOPIFY_ACCESS_TOKEN'),
            api_version=SHOPIFY_VERSION)
        self.assertTrue(result.ok)
        supported = {
            v['handle'] for v in result.data['publicApiVersions']
            if v['supported']}
        if SHOPIFY_VERSION not in supported:
            warnings.warn(
                f"Unsupported Shopify API version {SHOPIFY_VERSION}",
                DeprecationWarning)
        if SHOPIFY_VERSION != max(supported):
            warnings.warn(
                f"A new Shopify API version {max(supported)} is available",
                DeprecationWarning)


del ModuleTestCase
