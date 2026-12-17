# Yuqi Cheng · Academic homepage

The homepage is a single HTML file. The scheduled build adds Google Scholar counts to that file. Opening the file locally never contacts Scholar. A visitor sees only counts above 30. A badge links to the citing papers when Scholar provides a numeric identifier, with a paper-title search as the fallback. Hover over a badge to see the date of its last successful update.

## Publish at https://yuqcheng.github.io/

The ZIP is arranged for [yuqcheng/yuqcheng.github.io](https://github.com/yuqcheng/yuqcheng.github.io). Extract it locally first. Open `homepage/index.html` to preview the design. The two paths to add at the repository root are `homepage/` and `.github/workflows/homepage.yml`. They leave the existing Jekyll source, README and workflow in place.

### Switch from the current Jekyll site

1. Record the current revision of `master` and the current [Pages source](https://github.com/yuqcheng/yuqcheng.github.io/settings/pages). Check any old subpages or files you still want to serve. The new deployment publishes the new homepage and citation snapshot only. Existing subpages and old asset URLs will no longer be served by this deployment.
2. Open [Deploy Jekyll site to Pages](https://github.com/yuqcheng/yuqcheng.github.io/actions/workflows/jekyll.yml). Choose **… → Disable workflow** before pushing the new files. This keeps the current site online until you switch. Keep `jekyll.yml` for rollback.
3. In a local checkout, copy the `homepage` directory into the repository root. On a Mac, press **Command + Shift + .** in Finder to reveal hidden folders. Copy just `homepage.yml` from the extracted `.github/workflows/` into the existing `.github/workflows/` folder. Preserve the existing folder. Commit and push these additions to `master`. GitHub Desktop can do this using **Commit to master → Push origin**. You can also merge a reviewed pull request into `master`.
4. In [Settings → Pages](https://github.com/yuqcheng/yuqcheng.github.io/settings/pages), check that **Build and deployment → Source** is **GitHub Actions**.
5. Open [Update citations and publish homepage](https://github.com/yuqcheng/yuqcheng.github.io/actions/workflows/homepage.yml). Choose **Run workflow** on `master`. For a first deployment independent of Google Scholar availability, check **Publish using saved counts without contacting Google Scholar**. Run it and wait for the build and publish jobs to succeed. Verify [the live site](https://yuqcheng.github.io/) and its links.
6. To fetch citations now, run the workflow again with the option unchecked. It also checks every Monday at about 12:23 UTC. An unsuccessful refresh leaves the last successful site online. To publish future content edits sooner, run the workflow manually after pushing them.

### Roll back

Disable **Update citations and publish homepage** and wait for any active deployment to finish. Restore the recorded Pages source if you changed it. Re-enable **Deploy Jekyll site to Pages** and run it on `master` to republish the old homepage. To restore the exact former source tree, revert the commit that added the two new paths before republishing. Avoid leaving both deployment workflows enabled.

No Scholar login, API key, or repository write token is required. The workflow does not commit changes to your source branch. It deploys only the generated HTML and the small public data file `scholar-citations.json`. If a public repository has no activity for 60 days, GitHub may disable scheduled workflows. Re-enable the workflow on the Actions tab if needed.

## Data and failure handling

The updater checks the site's crawler rules before requesting the first page of [Yuqi Cheng's public Google Scholar profile](https://scholar.google.com/citations?user=JPFlY-UAAAAJ&hl=en). It checks the author's name and profile ID, then matches unique paper titles after ignoring capitalization, spacing, and punctuation. Keep the full paper title in the link inside each article heading. New articles with unique IDs and titles are picked up automatically.

A verified count of 30 or below hides a badge, including one that was visible before. Unmatched or ambiguous papers retain a previously verified count and its date only if the ID and title still match. Without a prior count, the badge stays hidden. Check the workflow log if a paper is missing. Only the public first page is read. No search-result pages are crawled.

The updater reads the last published snapshot from your Pages URL. A complete profile failure, an access restriction, or a page with no matching papers stops the build before deployment. The previous site stays online. If the first refresh fails, the **Publish using saved counts** option lets you publish the homepage without badges. That option can also publish unrelated content edits during an outage. There are no sample counts in the homepage.

## Local checks and other hosts

With Python 3.12 and Node.js installed, run the following from the folder containing this README.

```sh
python3 -m pip install --only-binary=:all: -r requirements.txt
python3 -m unittest discover -s tests
node tests/badges.cjs
python3 update_citations.py --cached-only
```

The tests run offline and use synthetic values. The last command builds `_site/index.html` without querying Scholar. To refresh the public data for another host, run `python3 update_citations.py` in a permitted build environment, retain `_site/scholar-citations.json` between builds, and publish the two output files only after a successful build. Edit the source `homepage/index.html` in the repository for future changes.

[Google Scholar access guidance](https://scholar.google.com/intl/en/scholar/help.html) · [GitHub Pages workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) · [Scheduled events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
