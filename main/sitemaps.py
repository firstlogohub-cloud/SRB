from django.contrib.sitemaps import Sitemap
from django.urls import reverse
# from . import views

class StaticSitemap(Sitemap):
    changefreq = "always" #'always' 'hourly' 'daily' 'weekly' 'monthly' 'yearly' 'never'
    priority = 0.8
    # protocol = 'https'

    def items(self):
        return ['index', 'cashier_cash_progress']
        # return [views.index,views.cashier_cash_progress]

    def location(self, item):
        return reverse(item)