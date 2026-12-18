# Yuqi Cheng · Academic homepage

[Published site](https://yuqcheng.github.io/) · [Publication workflow](https://github.com/yuqcheng/yuqcheng.github.io/actions/workflows/homepage.yml)

Open `homepage/index.html` to preview the site. Edit that file to update the bio, news, publications or mentoring. It embeds the portrait, school emblems and fonts. Keep article IDs stable and use complete paper titles so the citation updater can match records.

## Deploy

Copy the package contents to the repository root, including the hidden `.github` directory. On macOS, press **Command + Shift + .** to show hidden files. Keep the `homepage` folder in place. If you also want to remove the old Jekyll files, follow the optional cleanup section **before** copying.

After the changes are on `master`, open the publication workflow and choose **Run workflow** on `master`. A push alone does not trigger this workflow. Select **Publish using saved counts without contacting Google Scholar** only when you want to skip the citation lookup. Check the run summary, then verify the published page.

## Citation updates

The workflow runs on Mondays at 12:23 UTC and on manual requests. It tests the site, builds `homepage/_site/` and publishes only `index.html` and `scholar-citations.json`. Visitors do not call the citation services.

- Only counts **above 30** appear. A blocked or unavailable lookup keeps previously verified counts and dates. A paper without a saved count has no badge.
- If direct Scholar access returns HTTP 403, the optional [SerpApi Google Scholar Author API](https://serpapi.com/google-scholar-author-api) can supply the counts. Set `SERPAPI_KEY` in [Actions secrets](https://github.com/yuqcheng/yuqcheng.github.io/settings/secrets/actions). This sends the public author ID to SerpApi and uses your quota. Keep credentials out of the repository.
- If the previous site snapshot cannot be read, check the workflow summary before retrying. The build protects existing data by stopping on an unreadable snapshot. A missing snapshot is allowed on the first run.

## Optional cleanup of the previous repository

Overlaying a ZIP leaves the old Jekyll files in place. The package contains all 12 files needed for the cleaned repository. It retains the license and consolidates the documentation and ignore rules at the root.

The following **preview** is for a clean checkout of [the reviewed revision](https://github.com/yuqcheng/yuqcheng.github.io/tree/b9dcb128cc7c3d96ec2d8d9d2aba1919504f0dc3). Run it from the repository root before copying the package. It lists 137 legacy files and the superseded guide at `homepage/README.md`. The legacy files include the old experience page, bibliography and profile photos. They remain accessible at the linked revision.

```sh
(
  set -eu
  test "$(git rev-parse --show-toplevel)" = "$PWD"
  test "$(git rev-parse HEAD)" = "b9dcb128cc7c3d96ec2d8d9d2aba1919504f0dc3"
  test -z "$(git status --porcelain)"
  git rm -r --dry-run -- .all-contributorsrc .github/workflows/jekyll.yml \
    .pre-commit-config.yaml 404.html CONTRIBUTING.md Dockerfile Gemfile \
    _bibliography _config.yml _data _includes _layouts _news _pages \
    _plugins _posts _projects _sass assets bin blog docker-compose.yml \
    docker-local.yml news.html robots.txt homepage/README.md
)
```

Review the list. To stage those removals locally, repeat the block without `--dry-run`. Copy this package into the repository root and inspect `git status --short` before committing. If the checkout differs from the reviewed revision, compare it with this package before deciding which files to keep.

## Local checks

Use Python 3.12 and Node.js. Run these commands from the repository root.

```sh
cd homepage
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests --buffer
node tests/badges.cjs
python3 update_citations.py --cached-only
```

The tests use synthetic data. The last command builds a preview without fetching new counts.

[Cornell University seal](https://commons.wikimedia.org/wiki/File:Cornell_University_seal.svg) · [Previous site files](https://github.com/yuqcheng/yuqcheng.github.io/tree/b9dcb128cc7c3d96ec2d8d9d2aba1919504f0dc3)
