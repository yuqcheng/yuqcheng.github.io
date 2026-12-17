# Yuqi Cheng · Academic homepage

This update is for the existing [GitHub Pages repository](https://github.com/yuqcheng/yuqcheng.github.io). The maximum desktop width is 55 rem (880 px at the default font size). The phone layout and all publication content are unchanged.

## Update the site

1. Extract the ZIP. Open `homepage/index.html` to preview the new layout locally.
2. Copy the included `homepage/` files and `.github/workflows/homepage.yml` to the same paths in your checkout. On macOS, press **Command + Shift + .** to show hidden folders. Keep all unrelated files in `.github/`. Commit both changes to `master`. The old Jekyll workflow should stay disabled.
3. To use the optional Scholar Author API, follow the setup below. The direct profile reader is the default.
4. Open [Update citations and publish homepage](https://github.com/yuqcheng/yuqcheng.github.io/actions/workflows/homepage.yml) and choose **Run workflow → master**. Leave the saved-counts option **unchecked** to attempt a refresh. Check it only to skip both data sources. The same workflow checks for updates on Mondays at about 12:23 UTC.
5. Check **Summary → Citation update** in that run. A successful deployment can include a warning about unavailable citation data. Look for the data source and the number of badges shown. Verify [the published page](https://yuqcheng.github.io/).

## If Google Scholar returns HTTP 403

Direct access from a hosted runner can be refused. The updater checks the crawler rules and requests the first public profile page only when allowed. It never retries a blocked request using a different identity. Regular page updates can still be published during a Scholar outage.

An optional [SerpApi Google Scholar Author API](https://serpapi.com/google-scholar-author-api) integration reads Google Scholar counts for the same profile. SerpApi is an independent provider. It receives the public author ID and the request uses your provider quota. Check your plan before enabling it.

1. Obtain a key from your own [SerpApi dashboard](https://serpapi.com/manage-api-key).
2. Go to [Settings → Secrets and variables → Actions](https://github.com/yuqcheng/yuqcheng.github.io/settings/secrets/actions) and create a **New repository secret** named `SERPAPI_KEY`. Paste the key only in the secret value field. Keep it out of the HTML, scripts, workflow inputs and Git history.
3. Run the new workflow with the saved-counts box unchecked. With this secret set, the build requests the Scholar author data from SerpApi instead of requesting the public profile from GitHub. The API key is passed only to the build step. Delete the secret to return to direct access.

## Reading the result

- **Updated from the Google Scholar profile** or **Updated from the SerpApi Google Scholar Author** indicates a refresh. Only integer counts greater than 30 are displayed. Each badge links to the citing papers if a Scholar cluster ID is available. Hover over the badge to see the last successful date.
- **Google Scholar /robots.txt** or **Google Scholar /citations** identifies a problem with the direct reader. An HTTP 403, rate limit, timeout, verification page or invalid profile leaves saved counts and dates unchanged. Without a previous count, no badge is shown.
- **SerpApi Google Scholar Author** with an error means the provider did not return verified data. Check the repository secret, provider status and remaining quota. The updater keeps the saved data.
- **Matching publication titles** indicates that the profile returned data but none of the titles could be matched uniquely. Check the titles in the publication heading links. Punctuation and capitalization differences are ignored.
- **Pages /scholar-citations.json** means the previous snapshot could not be loaded from your own site. The build stops before deploying over an unreadable snapshot. A missing file (404) is treated as a first deployment.

## Maintenance

Edit `homepage/index.html` for future content changes. Keep stable article IDs and full paper titles. Citation matches are checked against the author and paper title. Unmatched papers retain an earlier record only when their ID and normalized title still agree. Counts are embedded at build time. Visitors make no requests to Scholar or SerpApi when opening the homepage.

The workflow publishes only `homepage/_site/index.html` and `homepage/_site/scholar-citations.json`. This archive contains no production counts or credentials. To roll back this update, revert the commit that installed it and run the workflow using saved counts.

With Python 3.12 and Node.js, run these checks inside the `homepage` directory.

```sh
python3 -m pip install --only-binary=:all: -r requirements.txt
python3 -m unittest discover -s tests --buffer
node tests/badges.cjs
python3 update_citations.py --cached-only
```

The tests use synthetic data offline. The last command builds a local copy using only an existing local snapshot, if present.

[GitHub Actions secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) · [Google Scholar access guidance](https://scholar.google.com/intl/en/scholar/help.html)
