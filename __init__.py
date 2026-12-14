from .google_trends import GoogleTrendsDaily, GoogleTrendsWeekly
from .autocomplete import Autocomplete
from .keyword_planner import KeywordPlanner
from .pinterest import Pinterest
from .tiktok import TikTok
from .youtube import YouTube
from .instagram import Instagram
from .ga4 import GA4
from .pharmacies import Pharmacies
from .brand_listening import BrandListening

ALL = [GoogleTrendsDaily, GoogleTrendsWeekly, Autocomplete, KeywordPlanner, Pinterest, TikTok, YouTube,
       Instagram, GA4, Pharmacies, BrandListening]
