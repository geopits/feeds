# Geopits feeds

RSS feeds of the [Geopits blog](https://www.geopits.com/blog) for community aggregators.

| Feed | URL | Used by |
|---|---|---|
| MySQL posts | https://geopits.github.io/feeds/mysql.xml | [Planet MySQL](https://planet.mysql.com/) |

## How it updates

A GitHub Action (`.github/workflows/update-mysql-feed.yml`) runs every day at 06:47 IST:

1. It reads `https://www.geopits.com/sitemap.xml` and finds blog posts it hasn't checked before.
2. It opens each new post and counts MySQL terms in the article text, against PostgreSQL, SQL Server, MongoDB and Oracle.
3. A post goes in the feed if MySQL is named in its URL, title or description and MySQL terms are at least as common as other databases, or if the article mentions MySQL at least 10 times and three times as often as other databases.
4. Comparison posts (`-vs-` in the URL or " vs " in the title) never go in, because Planet MySQL rejects content that promotes other databases.
5. It rebuilds `mysql.xml` with the newest 50 MySQL posts and commits it. GitHub Pages serves the new file within a minute or two.

Every decision is kept in `data/posts.json`, so you can see why a post was or wasn't included.

## Day to day

Nothing. Publish in Webflow as usual; the post reaches the feed by the next morning.

- **Update now:** Actions tab → "Update MySQL feed" → Run workflow.
- **Force a post in:** add its slug (the part after `/blog/`) to `include.txt`.
- **Keep a post out:** add its slug to `exclude.txt`.
- **Re-check every post** (after changing the rules): run `python scripts/build_mysql_feed.py --recheck` locally.
