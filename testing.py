import cloudscraper

scraper = cloudscraper.create_scraper(
    browser={'browser': 'chrome', 'platform': 'windows', 'mobile': False}
)
url = ("https://gmgn.ai/vas/api/v1/wallet_activity/sol"
       "?type=buy&wallet=suqh5sHtr8HyJ7q8scBimULPkPpA557prMG47xCHQfK"
       "&limit=100&cost=10")

resp = scraper.get(url, timeout=15)
resp.raise_for_status()          # will raise if Cloudflare still blocks
data = resp.json()               # ← your expected JSON
print(data)
