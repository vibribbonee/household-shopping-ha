import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('model', Path(__file__).parents[1] / 'custom_components/household_shopping/model.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

STORES = {'Albert Heijn': {'alias': 'ah'}, 'Action': {}, 'Old Shop': {'active': False, 'alias': ''}}

class ReceiptTests(unittest.TestCase):
    def test_existing_list_preserves_uid_store_quantity_requester(self):
        item = m.parse_item({'uid':'original', 'summary':'[Albert Heijn] 2x Milk (Alex)'}, STORES)
        self.assertEqual((item['store'],item['quantity'],item['item'],item['requester'],item['uid']), ('Albert Heijn',2,'Milk','Alex','original'))
        plain = m.parse_item({'uid':'unassigned','summary':'2 x Milk'}, STORES)
        self.assertEqual((plain['store'], plain['quantity'], plain['item']), (None, 2, 'Milk'), 'no store: any store will do')
        self.assertIsNone(m.parse_item({'uid':'x','summary':'[Unknown] Milk'}, STORES), 'an unknown store is not guessed')
        self.assertIsNone(m.parse_item({'uid':'x','summary':'   '}, STORES))

    def test_people_stay_separate_when_item_is_grouped(self):
        items=[m.parse_item({'uid':'a','summary':'[Action] 2x Tape (Alex)'}, STORES),m.parse_item({'uid':'b','summary':'[Action] 3x tape (Sam)'}, STORES)]
        self.assertEqual(m.receipt_lines(items),'[ ] 5x Tape (2 Alex, 3 Sam)')

    def test_loyalty_formats(self):
        self.assertEqual(m.loyalty_block('_abc')['data'],'abc')
        self.assertEqual(m.loyalty_block('qr:abc')['type'],'qr')
        self.assertEqual(m.loyalty_block('123456789012')['code_type'],'ean13')
        self.assertEqual(m.loyalty_block('AB123')['code_type'],'code128')
        self.assertEqual(m.loyalty_block('image:cards/ah.png')['image_path'],'cards/ah.png')
        self.assertIsNone(m.loyalty_block('None'))

    def test_currency_avoids_float_rounding_and_invalid_amounts(self):
        self.assertEqual(m.cents('12,34'),1234)
        self.assertIsNone(m.cents(''))
        for value in ('NaN','Infinity','-1','1.001'):
            with self.assertRaises(ValueError):m.cents(value)

class StoreTests(unittest.TestCase):
    def test_short_names_and_removed_stores(self):
        self.assertEqual(m.parse_item({'uid':'x','summary':'[AH] Milk'}, STORES)['store'], 'Albert Heijn')
        self.assertEqual(m.store_name('old shop', STORES), 'Old Shop', 'old list items still parse')
        with self.assertRaisesRegex(ValueError, 'Albert Heijn, Action'):
            m.store_name('old shop', STORES, active_only=True)

    def test_no_stores_yet_says_where_to_add_one(self):
        with self.assertRaisesRegex(ValueError, 'No stores yet'):
            m.store_name('anything', {})

    def test_short_name_rules(self):
        self.assertEqual(m.check_alias(' cs ', 'Corner Shop', STORES), 'cs')
        self.assertEqual(m.check_alias('', 'Corner Shop', STORES), '')
        self.assertEqual(m.check_alias('ah', 'Albert Heijn', STORES), 'ah', 'its own short name is fine')
        for taken in ('AH', 'action'):
            with self.assertRaisesRegex(ValueError, 'already uses'):
                m.check_alias(taken, 'Corner Shop', STORES)
        self.assertEqual(m.check_alias('old', 'Corner Shop', {'Old': {'active': False}}), 'old', 'removed stores free their names')
        for bad in ('two words', 'x' * 13, '[x]'):
            with self.assertRaises(ValueError):
                m.check_alias(bad, 'Corner Shop', STORES)

    def test_upgrade_keeps_built_in_stores_their_cards_and_overrides(self):
        helpers = {'input_text.bonuskaart_ah': '2620000000001', 'input_text.bonuskaart_vm': 'unknown'}
        stores = m.migrate_stores(
            {'Hema': {'active': False, 'loyalty': ''}, 'Action': {'active': True, 'loyalty': 'qr:1', 'tag': ''},
             'Corner Shop': {'active': True, 'loyalty': '', 'tag': 'abc'}},
            lambda entity: helpers.get(entity))
        self.assertEqual(list(stores), ['Albert Heijn', 'Vomar', 'Action', 'DekaMarkt', 'Kruidvat', 'Corner Shop'])
        self.assertEqual(stores['Albert Heijn'], {'active': True, 'alias': 'ah', 'loyalty': '2620000000001', 'tag': 'AH-Tag'})
        self.assertEqual(stores['Vomar']['loyalty'], '')
        self.assertNotIn('loyalty_from', stores['Vomar'], 'a loaded but empty helper is simply empty')
        self.assertEqual(stores['Action'], {'active': True, 'alias': 'ac', 'loyalty': 'qr:1', 'tag': ''})
        self.assertEqual(stores['Corner Shop']['tag'], 'abc')

    def test_upgrade_waits_for_helpers_that_have_not_loaded(self):
        stores = m.migrate_stores({}, lambda entity: None)
        self.assertEqual(stores['Albert Heijn']['loyalty_from'], 'input_text.bonuskaart_ah')
        self.assertNotIn('loyalty_from', stores['Hema'], 'stores without a helper need nothing')

if __name__=='__main__':unittest.main()
