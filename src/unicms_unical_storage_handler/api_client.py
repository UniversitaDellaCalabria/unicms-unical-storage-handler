"""
Server side calls to the Storage API: use get_json() instead of requests.get()
"""

import hashlib
import logging

import requests
from django.conf import settings
from django.core.cache import cache

from . import settings as app_settings

logger = logging.getLogger(__name__)

CMS_STORAGE_API_TIMEOUT = getattr(
    settings, "CMS_STORAGE_API_TIMEOUT", app_settings.CMS_STORAGE_API_TIMEOUT
)
CMS_STORAGE_API_CACHE_TIMEOUT = getattr(
    settings,
    "CMS_STORAGE_API_CACHE_TIMEOUT",
    app_settings.CMS_STORAGE_API_CACHE_TIMEOUT,
)
# after a failure, seconds to wait before calling the same URL again
ERROR_CACHE_TIMEOUT = 30


class StorageAPIError(Exception):
    """The API is unreachable or its response is not valid"""


class StorageAPINotFound(StorageAPIError):
    """The API works, but the requested resource doesn't exist (404)"""


def get_json(
    url, timeout=CMS_STORAGE_API_TIMEOUT, cache_timeout=CMS_STORAGE_API_CACHE_TIMEOUT
):
    """
    Return the JSON of any API url, or raise StorageAPIError.
    Use cache_timeout=0 to always call the API.
    """
    key = f"unicms_storage_api:{hashlib.sha256(url.encode()).hexdigest()}"
    cached = cache.get(key) if cache_timeout else None
    if cached:
        if "error" in cached:
            raise StorageAPIError(cached["error"])
        return cached["data"]

    try:
        response = requests.get(url, timeout=timeout)
        if response.status_code == 404:
            raise StorageAPINotFound(url)
        if response.status_code != 200:
            raise StorageAPIError(f"{url}: HTTP status {response.status_code}")
        data = response.json()
    except StorageAPINotFound:
        raise
    # ValueError: the response is not a valid JSON
    except (StorageAPIError, requests.RequestException, ValueError) as e:
        logger.warning("Storage API error: %s", e)
        if cache_timeout:
            cache.set(key, {"error": str(e)}, ERROR_CACHE_TIMEOUT)
        raise StorageAPIError(str(e)) from e

    if cache_timeout:
        cache.set(key, {"data": data}, cache_timeout)
    return data
