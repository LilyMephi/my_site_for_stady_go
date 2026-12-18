# Deployment

The site is fully static: HTML + CSS + JS, with no build and no server. Any static hosting will do.
Below are three options, from simple to flexible.

## Current deployment of this project

- **Repository:** `https://github.com/LilyMephi/my_site_for_stady_go`
- **Site:** `https://lilymephi.github.io/my_site_for_stady_go/`
- **Branch:** `main`
- **Availability check:** `curl -I https://lilymephi.github.io/my_site_for_stady_go/`

If the site is available but a new page has not appeared, check that the changes are committed and pushed:

```bash
git status --short
git log --oneline -3
git push origin main
```

GitHub Pages updates after a push are not instant: usually 1–2 minutes, sometimes longer.

## If `git push` asks for a password

GitHub does not accept an account password. There are two options:

- **PAT (personal access token).** Create a fine-grained token with repository access and the
  `Contents: Read and write` permission. When prompted for `Username`, enter your login; for `Password`, the token.
- **SSH.** Add `~/.ssh/id_rsa.pub` in GitHub → Settings → SSH and GPG keys and switch the remote:
  `git remote set-url origin git@github.com:LilyMephi/my_site_for_stady_go.git`.

After a successful push, verify that GitHub Pages has updated via the URL from the "Current deployment" section.

## Option 1. GitHub Pages from a branch (the simplest)

1. Create a repository on GitHub, e.g. `middle-go`.
2. In the project folder:

```bash
git init
git add .
git commit -m "Middle Go course"
git branch -M main
git remote add origin git@github.com:<username>/middle-go.git
git push -u origin main
```

3. In GitHub open **Settings → Pages**.
4. **Build and deployment → Source:** `Deploy from a branch`.
5. **Branch:** `main`, **Folder:** `/ (root)`. Click **Save**.
6. After 1–2 minutes the site will be available:

```text
https://<username>.github.io/middle-go/
```

The `index.html` file in the root redirects to `lessons/0000-course-map.html`.
The `.nojekyll` file is already added so GitHub Pages does not try to process the site through Jekyll.

### If the repository is private

GitHub Pages for private repositories is available on paid plans. For a free account
the repository must be public. There are no secrets in the project, so publishing is safe.

## Option 2. GitHub Actions (auto-deploy on push)

The repository already has `.github/workflows/pages.yml`. To enable it:

1. **Settings → Pages → Build and deployment → Source:** `GitHub Actions`.
2. Push to `main`.
3. The `Deploy static site to GitHub Pages` workflow will build the artifact and deploy the site.

This option is more convenient if you will often change the theory and rebuild pages:

```bash
python3 scripts/build_theory.py
git add .
git commit -m "Update theory pages"
git push
```

## Option 3. Cloudflare Pages / Netlify / Vercel

Suitable if you do not want to use GitHub Pages:

- **Cloudflare Pages:** connect the GitHub repository, framework preset — `None`, build command — empty,
  output directory — `/`.
- **Netlify:** drag & drop the project folder or connect the repository; publish directory — `.`.
- **Vercel:** importing a static project; output directory — `.`.

All internal links are relative, so the site works in any subdirectory.

## Error `configure-pages`: `Get Pages site failed / Not Found`

This is not a code error. GitHub responds with 404 when **Pages is not yet enabled** for the repository or its source
is not configured for GitHub Actions.

### Quick fix

1. Open `https://github.com/<username>/<repo>/settings/pages`.
2. **Build and deployment → Source:** select **GitHub Actions**.
3. Click **Save**.
4. Return to **Actions** → select the failed workflow → **Re-run all jobs**.

After that `actions/configure-pages` will find the Pages site and deployment will continue.

### If that did not help

- **The repository is private and the plan is free.** GitHub Pages for private repositories is available on paid
  plans. Make the repository public (`Settings → General → Danger Zone → Change visibility`) or
  use Cloudflare Pages / Netlify — they can deploy from private repositories.
- **The organization forbids Pages.** Check Organization settings → Pages; an admin may be needed.
- **The source is set to `Deploy from a branch`.** The workflow requires `GitHub Actions`. Either switch the
  source, or abandon the workflow and choose branch `main` / `/ (root)` — the site is static and doesn't
  require a workflow.
- **`enablement: true` did not work.** This parameter is already added to the workflow. If GitHub still responds
  `Resource not accessible by integration`, enable Pages manually using the steps above. An alternative is a PAT
  with Pages access in the `PAGES_TOKEN` secret and `token: ${{ secrets.PAGES_TOKEN }}` in `configure-pages`.

### The simplest workaround

If you don't want to deal with Actions:

1. **Settings → Pages → Source:** `Deploy from a branch`.
2. **Branch:** `main`, **Folder:** `/ (root)`.
3. **Save**.

GitHub itself will publish the static files from the root. The workflow can be ignored.

## Learning progress and multiple devices

Progress (milestone checkboxes, theory, notes) is stored in the **browser's localStorage**, not on the server.
This means:

- on one computer, progress persists across reloads;
- on a phone and a laptop, progress is independent;
- on the route page there is **Export** and **Import** of JSON — this lets you move progress to another device
  or save a backup.

If automatic synchronization between devices is needed, a backend will be required: Supabase/Firebase,
GitHub Gist + OAuth or a small API. For a static course without accounts, export/import is the simplest
compromise.

## Local check "from all devices" on the same Wi-Fi network

Start a static server:

```bash
python3 -m http.server 8000 --bind 0.0.0.0
```

Find the computer's IP:

```bash
hostname -I
```

On your phone open:

```text
http://<computer-IP>:8000/
```

This is convenient for checking the layout on a phone, but the computer must be on and the devices must be on the same network.

## Custom domain

In **Settings → Pages → Custom domain** enter the domain and create a CNAME with your DNS provider:

```text
www.example.com  →  <username>.github.io
```

For an apex domain (`example.com`) use GitHub Pages A records or ALIAS/ANAME at your provider.
After the DNS check, enable **Enforce HTTPS**.

## Markdown and HTML

The site serves `.md` as plain text. For reading on the site, use the HTML versions:

- `projects/*/task.html` — assignment description and acceptance criteria;
- `projects/*/steps.html` — execution items M0–M6 with a checklist;
- `projects/*/theory.html` — §3 theory;
- `projects/*/plan.html` — the whole `PROJECT.md`;
- `reference/market.html` — market analysis;
- `reference/mission.html` — mission;
- `postgresql/*.html` — separate PostgreSQL section.

Markdown remains the canonical source in the repository; HTML is rebuilt with the
`python3 scripts/build_theory.py` command, the PostgreSQL section — `python3 scripts/build_postgresql.py`.

## Pre-publish checklist

- [ ] `index.html` opens and redirects to the course route.
- [ ] All links are relative (verified: no absolute `file://` links).
- [ ] There are no secrets or `.env`.
- [ ] `.nojekyll` is in the root.
- [ ] Theories 01–08, `task.html` assignments, `steps.html` execution items and `plan.html` plans open,
  highlighting and the "Copy" button work, the checklist saves progress.
- [ ] `reference/market.html` and `reference/mission.html` open.
- [ ] `postgresql/index.html` opens, blocks and test work, progress is saved.
- [ ] Navigation contains "Tests", "Q&A", "PostgreSQL", "Guide" on all pages.
- [ ] The test `lessons/0009-knowledge-check.html` responds, computes the result and resets.
- [ ] Q&A `lessons/0010-qa.html` is filtered by search and reveals answers.
- [ ] The guide `reference/site-guide.html` opens from any page.
- [ ] Progress is saved, "Continue" leads to the next step, export/import works.
- [ ] Mobile width 390–430 px is checked, no horizontal scroll.
- [ ] After push, the home page, test, Q&A, one theory, one `task.html` and one `steps.html` are checked on the live site.

## Post-deployment check

```bash
curl -I https://lilymephi.github.io/my_site_for_stady_go/
curl -I https://lilymephi.github.io/my_site_for_stady_go/lessons/0009-knowledge-check.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/lessons/0010-qa.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/reference/site-guide.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/projects/01-taskflow/plan.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/reference/market.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/postgresql/index.html
curl -I https://lilymephi.github.io/my_site_for_stady_go/postgresql/test.html
```

All requests must return `200`. Then open the site in a browser and walk through the test on a phone or
in DevTools at width 390 px.
