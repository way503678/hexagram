"""Public merchant information: no login, charges, mail, or provider requests."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import site_disclosures as disclosures


class MerchantProfileTests(unittest.TestCase):
    def setUp(self):
        self.profile = disclosures.load_profile()

    def load(self, data):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'profile.json'
            path.write_text(json.dumps(data), encoding='utf-8')
            return disclosures.load_profile(path)

    def test_invalid_prices_and_contact_links_fail_before_publication(self):
        for price, quantity in ((0, 1), (-1, 1), (60, 0), (True, 1), ('60', 1)):
            profile = copy.deepcopy(self.profile)
            profile['pricing']['plans'] = [{'name': 'test', 'price_twd': price, 'fruits': quantity}]
            with self.assertRaises(ValueError):
                self.load(profile)
        for key, value in (('email', 'x@example.com\r\nBcc:evil@example.com'), ('phone', 'javascript:alert(1)')):
            profile = copy.deepcopy(self.profile)
            profile['support'][key] = value
            with self.assertRaises(ValueError):
                self.load(profile)

    def test_missing_operator_information_cannot_be_marked_ready(self):
        self.profile['business'].update(representative=None, address=None)
        self.assertEqual(set(disclosures.missing_information(self.profile)), {'負責人', '交易聯絡地址'})
        profile = copy.deepcopy(self.profile)
        profile['business'].update(representative='僅供測試', address='僅供測試')
        self.assertEqual(disclosures.missing_information(profile), [])
        profile['pricing']['plans'] = []
        profile['refunds']['policy'] = 'pending'
        missing = disclosures.missing_information(profile)
        self.assertIn('果實方案與新台幣售價', missing)
        self.assertIn('退款規則確認', missing)

    def test_unit_price_is_derived_only_for_a_single_exact_exchange(self):
        self.assertEqual(disclosures.view_profile(self.profile)['unit_price'], 60)
        self.profile['pricing']['plans'][0]['fruits'] = 7
        self.assertIsNone(disclosures.view_profile(self.profile)['unit_price'])


class PublicDisclosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import app
        cls.web = app

    def setUp(self):
        self.client = self.web.app.test_client()
        self.db = patch.object(self.web.db, '_conn', side_effect=AssertionError('Public pages must not query member or billing data'))
        self.db.start()
        self.addCleanup(self.db.stop)

    def test_all_pages_are_public_and_linked_from_home_and_registration(self):
        for path in ('/', '/register', *(p for _, _, p in disclosures.PAGES)):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            body = response.get_data(as_text=True)
            for _, _, link in disclosures.PAGES:
                self.assertIn(f'href="{link}"', body, path)
            self.assertIn('fuguogongzuoshi1@gmail.com', body)

    def test_price_and_contact_match_real_configuration_without_opening_checkout(self):
        body = self.client.get('/pricing').get_data(as_text=True)
        self.assertIn('NT$60', body)
        self.assertIn('NT$120', body)
        self.assertIn('線上付款尚未開放', body)
        self.assertIn('分別選用、分別計費', body)
        self.assertNotIn('<form', body)
        self.assertEqual(self.web.app.test_client().post('/pricing', json={'price': 1}).status_code, 405)
        contact = self.client.get('/contact').get_data(as_text=True)
        self.assertIn('href="mailto:fuguogongzuoshi1@gmail.com"', contact)
        self.assertIn('href="tel:0905510485"', contact)
        self.assertIn('09:00–19:00', contact)
        self.assertIn('福果工作室', contact)

    def test_legal_rights_privacy_source_and_refund_contact_are_available(self):
        privacy = self.client.get('/privacy').get_data(as_text=True)
        doc = next(d for d in self.web.LEGAL['documents'] if d['key'] == 'privacy')
        self.assertIn(doc['body'][1], privacy)
        self.assertIn('Anthropic', privacy)
        refund = self.client.get('/refunds').get_data(as_text=True)
        self.assertIn('未使用的付費果實', refund)
        self.assertIn('原卡退刷', refund)
        self.assertIn('十五日', refund)
        rights = self.client.get('/consumer-rights').get_data(as_text=True)
        self.assertIn('不把註冊同意視為每一筆交易已同意放棄權利', rights)
        self.assertIn('https://appeal.cpc.ey.gov.tw/', rights)

    def test_untrusted_display_text_is_escaped(self):
        profile = copy.deepcopy(self.web.MERCHANT_PROFILE)
        profile['business']['representative'] = '<script>alert(1)</script>'
        with patch.object(self.web, 'MERCHANT_PROFILE', profile):
            body = self.client.get('/contact').get_data(as_text=True)
        self.assertNotIn('<script>alert(1)</script>', body)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', body)

    def test_mobile_legal_api_contract_is_preserved(self):
        response = self.client.get('/api/v1/legal')
        self.assertEqual(response.get_json(), self.web.LEGAL)
        self.assertEqual({d['key'] for d in response.get_json()['documents']}, {'privacy', 'disclaimer'})
