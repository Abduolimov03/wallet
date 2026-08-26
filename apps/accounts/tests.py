from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient


class PhoneKeyedOTPThrottleTests(TestCase):
    """Regressiya: ScopedRateThrottle faqat so'rovchi IP manziliga qarab cheklaydi, shuning
    uchun turli IP'lardan (masalan botnet) bitta telefon raqamiga qarshi tarqoq hujum avval
    hech qanday cheklovga uchramas edi. Har bir so'rov shu testda ALOHIDA IP'dan keladi —
    shuning uchun IP-throttle hech qachon ishga tushmaydi, faqat telefonga bog'langan limit ishlaydi.
    """

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def tearDown(self):
        cache.clear()

    def test_distributed_ips_still_hit_phone_keyed_limit(self):
        phone = '+998905554433'
        url = '/api/v1/auth/otp/request/'
        statuses = []
        for i in range(6):
            response = self.client.post(
                url, {'phone_number': phone}, format='json', REMOTE_ADDR=f'10.0.0.{i}',
            )
            statuses.append(response.status_code)

        self.assertEqual(statuses[:5], [200] * 5, statuses)
        self.assertEqual(statuses[5], 429, statuses)

    def test_different_phone_numbers_are_not_affected_by_each_other(self):
        url = '/api/v1/auth/otp/request/'
        response_a = self.client.post(url, {'phone_number': '+998901110001'}, format='json', REMOTE_ADDR='10.1.1.1')
        response_b = self.client.post(url, {'phone_number': '+998901110002'}, format='json', REMOTE_ADDR='10.1.1.2')
        self.assertEqual(response_a.status_code, 200)
        self.assertEqual(response_b.status_code, 200)
