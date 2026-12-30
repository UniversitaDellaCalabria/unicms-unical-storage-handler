import logging

from django.conf import settings
from django.contrib.sitemaps import GenericSitemap, Sitemap
from django.contrib.sitemaps.views import sitemap
from django.core.cache import cache
from django.http import HttpResponse
from django.utils import timezone

from cms.contexts.models import WebSite, WebPath
from cms.contexts.settings import SITEMAP_WEBPATHS_PRIORITY
from cms.contexts.views import _get_site_from_host, uniCMSSiteMap

from . api_client import StorageAPIError, get_json
from . settings import *

logger = logging.getLogger(__name__)

SITEMAP_CACHE_KEY = 'unicms_storage_api:sitemap_addressbook'


class AddressbookSitemap(uniCMSSiteMap):
    def items(self):
        cached = cache.get(SITEMAP_CACHE_KEY)
        if cached is not None:
            return cached

        all_results = []
        roles = ','.join(settings.ALLOWED_ADDRESSBOOK_ROLES)
        next_url = f"{settings.CMS_STORAGE_BASE_API}{CMS_STORAGE_ADDRESSBOOK_API}?role={roles}&page_size=500"
        timeout = getattr(settings, 'CMS_STORAGE_API_LONG_TIMEOUT', CMS_STORAGE_API_LONG_TIMEOUT)

        while next_url:
            try:
                data = get_json(next_url, timeout=timeout, cache_timeout=0)
            except StorageAPIError as e:
                # incomplete list: don't cache it
                logger.warning("Addressbook sitemap error: %s", e)
                return all_results

            # only the ID is needed, keep the cached value small
            all_results.extend({'ID': i.get('ID')} for i in data.get('results', []))

            next_url = data.get('next')
            if next_url and next_url.startswith('//'):
                next_url = f"https:{next_url}"

        cache.set(SITEMAP_CACHE_KEY, all_results,
                  getattr(settings, 'CMS_STORAGE_API_CACHE_SITEMAP', CMS_STORAGE_API_CACHE_SITEMAP))
        return all_results

    def location(self, obj):
        return f"/{settings.CMS_PATH_PREFIX}{CMS_STORAGE_BASE_PATH}/{CMS_STORAGE_ADDRESSBOOK_API}{obj.get('ID')}/"

    def lastmod(self, obj):
        return None


def rich_unicms_sitemap(request):
    website = _get_site_from_host(request)

    sitemap_dict = {
        'webpath': uniCMSSiteMap(website=website, protocol=request.scheme)
    }

    if website.pk == settings.MAIN_WEBSITE:
        sitemap_dict['addressbook'] = AddressbookSitemap(website=website, protocol=request.scheme)

    sitemaps = sitemap(request, sitemaps=sitemap_dict)
    return HttpResponse(sitemaps.render(), content_type='text/xml')

