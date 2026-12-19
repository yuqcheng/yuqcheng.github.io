# Yuqi Cheng · Academic homepage

[Website](https://yuqcheng.github.io/) · [Publishing workflow](https://github.com/yuqcheng/yuqcheng.github.io/actions/workflows/homepage.yml)

Open `index.html` in the extracted ZIP to see the page. Keep the adjacent `assets/` directory. The preview is generated and ignored by Git. The five files in [content](content/) are the editable source.

## Edit the site

| To change | Edit | How |
| --- | --- | --- |
| Biography and contacts | [about.md](content/about.md) | Use Markdown paragraphs and links. Keep contact links under `## Contact`. |
| News | [news.md](content/news.md) | Add a bullet at the top, for example `- [2026.12] LoRIT was accepted at **ICLR 2027**. 🎉` |
| Topics and their order | [research.md](content/research.md) | Move or rename a heading with its fields. Icons include `network`, `dna` and `microscope`. |
| Papers and project links | [publications.md](content/publications.md) | Copy an existing entry and edit its fields. The file order determines the All view. |
| Students and alumni | [mentoring.md](content/mentoring.md) | Move a person's entire bullet and degree lines under the appropriate heading. Indent each degree by two spaces. |
| Colors, fonts, widths and margins | [style.css](assets/style.css) | Edit the variables at the top. At the default browser size, 1rem equals 16px. |
| Portrait | [profile.jpg](assets/images/profile.jpg) | Replace this image with a JPEG of the same filename. |

Use UTF-8. Blank lines separate biography paragraphs. School emblems appear for links to Georgia Tech, Cornell and China Agricultural University. Use `→` or `->` at the start of a degree line for a placement. The HTML structure lives in [template.html](template.html). Navigation, grouping and citation badges live in [main.js](assets/main.js).

## Add a publication

Copy a block from `publications.md`. The heading is the short name used in Core Research Topics. Use one field per line. Here is a fictional example.

```markdown
## Example

- ID: example
- Title: A Study of Cooperative Reasoning
- Authors: Yuqi Cheng, A. Collaborator
- Venue: ICML
- Year: 2028
- Type: conference
- Topic: agents
- Highlight: true
- Forthcoming: true
- Paper: https://example.org/paper
- Code: https://example.org/code
```

- Keep each ID unique and stable. It powers direct links and the citation cache. Keep the complete title on one line.
- Separate authors with commas. Your English name is bold automatically. Add an asterisk to each equal contributor.
- Use `conference`, `journal` or `preprint` for Type. Use a short venue label. Common names expand automatically. For other venues, add a `Full venue` field containing the full name or proceedings title. An optional `Venue note` is shown only on hover.
- Match the Topic to an ID in `research.md`. Set `Highlight: true` to include the paper in the topic overview. Every paper appears under All and By topic, including those with Highlight set to false.
- Remove `Forthcoming` when the proceedings appear. The first HTTPS link is the title destination. Add further links in display order, for example `PDF`, `arXiv`, `LinkedIn post` or `WeChat`.
- Only the publication file generates paper links in the research overview. News remains separately editable.

## Preview changes locally

Use Python 3.12. From the extracted folder, run the setup commands once.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

After each Markdown or template edit, rebuild and reopen or refresh the preview.

```sh
.venv/bin/python build.py
open index.html
```

The last command is for macOS. You can also double-click the file. CSS edits only require a browser refresh. The default build works offline after setup. It writes `index.html` and a local citation snapshot. Use `--deploy` to build the isolated `_site/` output.

## Install on GitHub Pages

1. Keep a copy of any local edits. Copy the package **contents** to the root of the Pages repository, including `.github/workflows/homepage.yml` and `.gitignore`. On macOS, press **Command + Shift + .** in Finder to see these. Do not nest the package in the former `homepage/` folder.
2. The workflow now reads the repository root. The old `homepage/` directory is unused. Copying the package does not remove existing files. Leave any former Jekyll deployment disabled. Only the assets referenced by this page are copied into a fresh Pages build.
3. Keep GitHub Pages configured to publish through GitHub Actions. Review the source changes before committing them to `master`. The first commit with this workflow and a changed source file triggers publication. The root preview, local snapshot, virtual environment and `_site/` are generated files and can be left out of Git.
4. For later edits, use the pencil on any Markdown file on GitHub. Once a change reaches `master`, the workflow tests and publishes the page. Check the Actions run summary for build errors.

## Citations and checks

Content pushes read the previous site's snapshot and skip the Scholar lookup. The Monday 12:23 UTC schedule requests fresh counts. For a manual refresh, run the workflow on `master` with the saved-counts option unchecked. Only counts greater than 30 display. New papers may initially have no badge.

The updater keeps matching saved counts if the provider is unavailable and halts if the previous snapshot cannot be read safely. It treats a 404 as a first deployment. Existing `SERPAPI_KEY` support is unchanged. Keep secrets in GitHub Actions. The ZIP contains no API key or live counts.

The following checks use synthetic records and require Python and Node.js.

```sh
.venv/bin/python -m unittest discover -s tests --buffer
node tests/badges.cjs
```

[Cornell University seal](https://commons.wikimedia.org/wiki/File:Cornell_University_seal.svg) · The Lato license is included in `assets/style.css`.
