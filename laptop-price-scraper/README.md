# Laptop Price Table

Scrapes laptop listings from any retailer link you add, puts every shop's wording into your own names, and gives you one table to download as Excel. One general scraper reads every site; there are no per-retailer scripts.

## Set it up (about 15 minutes, once)

You need a free GitHub account. Nothing is installed on your computer.

### 1. Unzip the project
Unzip `laptop-price-scraper.zip` and open the folder. You should see `docs`, `scraper`, `tests`, `.github`, `README.md` and a few other files.
On a Mac, press **Cmd + Shift + .** in Finder to show `.github`, which is hidden by default.

### 2. Create the repository
1. On github.com press **+** (top right) > **New repository**.
2. Name it `laptop-price-scraper`.
3. Choose **Public**. The free plan only hosts websites from public repositories. Your retailer list and scraped prices will be visible to anyone who finds them; your token will not. With GitHub Pro you can choose Private, but the website itself is still public.
4. Leave every other option off and press **Create repository**.

### 3. Upload the files
1. On the new repository page click **uploading an existing file**.
2. Select everything *inside* the unzipped folder and drag it into the browser. Drag the contents, not the outer folder.
3. Wait for the list to finish, then press **Commit changes**.
4. Check that the repository's front page lists `.github` and `docs`.

If `.github` is missing: press **Add file > Create new file**, type `.github/workflows/scrape.yml` as the name, paste in the contents of that file from the unzipped folder, and commit.

### 4. Turn on the website
1. In the repository open **Settings > Pages**.
2. Source: **Deploy from a branch**. Branch: **main**. Folder: **/docs**. Press **Save**.
3. After a minute or two your site is at `https://YOUR-NAME.github.io/laptop-price-scraper/`. Bookmark it.

### 5. Connect the website to GitHub
The website needs a token (a limited password) so that its buttons can start scrapes and save your lists.
1. Open your site, go to **Connection**, and click **Open GitHub's token page**.
   (By hand: your picture > Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token.)
2. **Repository access:** Only select repositories > `laptop-price-scraper`.
3. **Permissions:** check that **Actions** and **Contents** are both **Read and write**.
4. Press **Generate token** and copy it. GitHub shows it only once.
5. Paste it on the Connection tab and press **Connect**.

The token stays in that browser. Repeat this step on any other device. When it expires, make a new one the same way.

### 6. Run the first scrape
1. Open **Retailers**. The Incredible Connection laptop page is already there as an example.
2. Add others: paste the link of the page that *lists* the laptops, type the retailer name for the table, press **Add to list**.
3. Press **Scrape all that are on**. A full scrape opens every product page, so allow several minutes per retailer. You can close the page.
4. Open **Results**, filter if you want, and press **Download Excel**.

Try one retailer first with its own **Scrape** button.

### 7. If a retailer says "Blocked by the site"
Some shops refuse visits from data centres, which is where GitHub runs. The scraper does not disguise itself or get around that. The same website can run on your computer, using your own connection:
1. Install Python from https://www.python.org/downloads/.
2. Windows: double-click `start-windows.bat`. Mac: open Terminal in the folder and run `sh start-mac-linux.sh`.
3. The site opens at `http://localhost:8765`. No token is needed. Results stay in that folder and are not sent to GitHub.

A shop may still refuse. In that case ask it for a price feed, or leave it out.

## Using it

**Full scrape or quick refresh.** Full reads every product page. Quick takes prices from the list pages and only opens products it has not seen, so use it for regular price checks.

**Prices.** RRP is the everyday price. Promo is filled only when the page shows a lower price. Instalments, credit prices, "save" badges and related products are ignored.

**Spec library.**
- *Names to review* lists wording that is not in your library yet. Type the name you want, press **Add**, then **Save library**.
- Each entry has the name for your table and the other ways shops write it, separated by commas.
- Renaming an entry also renames laptops already in the table; nothing is scraped again.
- *Which spec-table headings mean what* is for a shop that uses an unusual heading, such as "Working memory" for RAM.

**"check" next to a model** means something needs your eye, such as a title and spec table that disagree. Hover over it for the reason. When a page does not list graphics, the built-in graphics for that CPU family are filled in, and flagged only on gaming models.

**Partly done** means the shop says it has more products than were reached, or some product pages failed. Rows for failed pages use what the list showed. If a site is fully blocked, your previous prices stay in the table.

**Scrape on a schedule.** In `.github/workflows/scrape.yml` remove the `# ` before the `schedule` lines. GitHub pauses schedules in public repositories after 60 days without activity.

## Good manners
The scraper follows each site's robots.txt and pauses between pages. Check each retailer's terms before relying on its data. Settings are at the bottom of `docs/data/retailers.json`: `max_pages`, `tabs`, `delay_seconds`, `respect_robots`.

## For developers
`scraper/probe.js` reads page structure, `prices.py` picks prices, `specs.py` standardises names, `browser.py` handles paging, `run.py` ties it together. Tests: `pip install pytest && python -m pytest`.
