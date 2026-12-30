from unittest import mock

import requests
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from . import api_client
from .api_client import StorageAPIError, StorageAPINotFound, get_json

URL = "https://api.example.org/teachers/1/"


def response(data=None, status=200):
    r = mock.Mock(status_code=status)
    r.json.return_value = data
    return r


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class GetJsonTest(SimpleTestCase):
    def setUp(self):
        cache.clear()
        patcher = mock.patch.object(api_client.requests, "get")
        self.get = patcher.start()
        self.addCleanup(patcher.stop)

    def test_timeout_and_cache(self):
        self.get.return_value = response({"results": []})
        for _ in range(3):
            self.assertEqual(get_json(URL, timeout=7), {"results": []})
        self.get.assert_called_once_with(URL, timeout=7)

    def test_empty_values_are_cached(self):
        self.get.return_value = response([])
        self.assertEqual(get_json(URL), [])
        self.assertEqual(get_json(URL), [])
        self.assertEqual(self.get.call_count, 1)

    def test_no_cache(self):
        self.get.return_value = response({})
        get_json(URL, cache_timeout=0)
        get_json(URL, cache_timeout=0)
        self.assertEqual(self.get.call_count, 2)

    def test_failure_is_not_repeated(self):
        self.get.side_effect = requests.Timeout("slow")
        for _ in range(3):
            with self.assertRaises(StorageAPIError):
                get_json(URL)
        self.assertEqual(self.get.call_count, 1)

    def test_not_found(self):
        self.get.return_value = response(status=404)
        with self.assertRaises(StorageAPINotFound):
            get_json(URL)

    def test_http_error(self):
        self.get.return_value = response(status=500)
        with self.assertRaises(StorageAPIError) as cm:
            get_json(URL)
        self.assertNotIsInstance(cm.exception, StorageAPINotFound)

    def test_invalid_json(self):
        self.get.return_value = response()
        self.get.return_value.json.side_effect = ValueError("html")
        with self.assertRaises(StorageAPIError):
            get_json(URL)
