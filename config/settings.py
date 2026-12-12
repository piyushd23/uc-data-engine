# config/settings.py
# Every tunable for the fetchers lives here. Change a query or a limit here, not in the code.

# ---------------------------------------------------------------- apps
PLAY_APP_ID = "com.urbanclap.urbanclap"
PLAY_COUNTRY, PLAY_LANG = "in", "en"
APPSTORE_ID = "1032480595"
APPSTORE_COUNTRY = "in"

# ---------------------------------------------------------------- time window
MONTHS_BACK = 24

# ---------------------------------------------------------------- per-source limits
# "click" = what the Fetch button runs (a few minutes); "full" = CLI deep run
LIMITS = {
    "click": {"google_play": 3000, "app_store": 500, "youtube_videos": 10, "youtube_comments_per_video": 150,
              "reddit_posts_per_query": 25, "reddit_comments_per_post": 30, "trustpilot_pages": 8,
              "consumer_complaints_pages": 4, "uc_filings": 6},
    "full": {"google_play": 50000, "app_store": 500, "youtube_videos": 40, "youtube_comments_per_video": 400,
             "reddit_posts_per_query": 100, "reddit_comments_per_post": 100, "trustpilot_pages": 40,
             "consumer_complaints_pages": 20, "uc_filings": 12},
}

# ---------------------------------------------------------------- YouTube
YOUTUBE_QUERIES = [
    "urban company review", "urban company deep cleaning", "urban company AC service",
    "urban company plumber", "urban company salon at home", "urban company experience",
    "home deep cleaning india review", "AC service at home india",
]

# ---------------------------------------------------------------- Reddit
# UC-specific queries catch opinions about UC; the generic ones catch people choosing
# a provider without naming UC, which is where quiet churners show up.
REDDIT_SUBREDDITS = ["bangalore", "mumbai", "delhi", "pune", "hyderabad", "chennai", "gurgaon", "noida", "kolkata", "india", "IndiaInvestments"]
REDDIT_QUERIES_UC = ["urban company", "urbanclap", "urban company instahelp"]
REDDIT_QUERIES_GENERIC = ["plumber recommendation", "AC service recommendation", "deep cleaning service", "electrician recommendation", "maid agency app"]

# ---------------------------------------------------------------- review / complaint sites
TRUSTPILOT_DOMAINS = ["www.urbancompany.com", "urbanclap.com"]
CONSUMER_COMPLAINTS_URL = "https://www.consumercomplaints.in/urban-company-b115885"

# ---------------------------------------------------------------- UC public filings (shareholder letters, call transcripts)
# Add new quarters here as they are published on NSE / the IR site.
UC_FILINGS = [
    ("Shareholders' Letter Q2 FY27", "https://nsearchives.nseindia.com/corporate/URBANCO_16102026160706_Urban_Company_Shareholders_Letter_Q2_FY27.pdf"),
    ("Earnings call transcript Q2 FY27", "https://nsearchives.nseindia.com/corporate/URBANCO_17102026193006_Urban_Company_Transcript_16102026.pdf"),
    ("Shareholders' Letter Q3 FY26", "https://nsearchives.nseindia.com/corporate/URBANCO_23012026153501_UC_Shareholders_Letter_23012026.pdf"),
    ("Shareholders' Letter Q2 FY26", "https://nsearchives.nseindia.com/corporate/URBANCO_01112025144033_shareholdersletterfinal.pdf"),
    ("Annual Business Summary FY23", "https://investorrelations.urbancompany.com/announcements-and-highlights/urban-company-annual-business-summary-fy-2023"),
    ("Q3 FY26 earnings call transcript", "https://bsmedia.business-standard.com/_media/bs/data/announcements/bse/31012026/303452a6-6035-4dc6-9e0f-5c9b5a0c31ad.pdf"),
]
FILING_KEYWORDS = r"repeat|retention|retain|cohort|frequency|transacting users|word of mouth|churn|new users|first-time|habit|top of mind|penetration|NTV per"

# ---------------------------------------------------------------- politeness
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
REQUEST_PAUSE_S = 0.25
REDDIT_USER_AGENT = "uc-discovery-engine/1.0 (research; contact via github)"

# ---------------------------------------------------------------- cleaning
MIN_WORDS = 5
