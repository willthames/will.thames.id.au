# will.thames.id.au

Running, triathlon and trail racing blog, built with [Astro](https://docs.astro.build).

Content was restored from the old Drupal site (2008–2012) and the later Octopress blog (2012–2018).
The one-off import scripts were removed after the migration; they're in the git history
(the commit "Restore old Drupal and Octopress site content"). All content is now plain Markdown.

## Commands

| Command                   | Action                                              |
| :------------------------ | :-------------------------------------------------- |
| `pnpm install`            | Install dependencies                                |
| `astro dev --background`  | Start the dev server at `localhost:4321` (`astro dev stop` to stop) |
| `pnpm build`              | Build the site to `./dist/`                         |
| `pnpm preview`            | Preview the build locally                           |
| `pnpm new post "Title"`   | Create a skeleton blog post                         |
| `pnpm new race "Title" …` | Create a skeleton race result                       |

## Deployment

Pushing to `main` runs `.github/workflows/deploy.yml`, which:

1. builds the site
2. assumes an AWS role via GitHub OIDC (no stored AWS keys)
3. syncs `dist/` to a private S3 bucket
4. invalidates the CloudFront distribution that serves https://will.thames.id.au

Hashed `_astro/` assets are cached forever. Everything else is cached at CloudFront until the
next deploy's invalidation. You can also run the workflow by hand from the Actions tab.

The infrastructure (S3, CloudFront, ACM, Route 53 zone, OIDC role) is managed in
[willthames/terraform-will.thames.id.au](https://github.com/willthames/terraform-will.thames.id.au).
The workflow reads these repository variables, set from that repo's `github_variables` output:
`AWS_REGION`, `AWS_ROLE_ARN`, `S3_BUCKET` and `CLOUDFRONT_DISTRIBUTION_ID`.

## Adding a blog post

```sh
pnpm new post "Race report: Brisbane Marathon" --tags running,marathon
# Created src/content/blog/race-report-brisbane-marathon.md
```

Options: `--tags a,b` and `--date YYYY-MM-DD` (defaults to today).

This creates `src/content/blog/<year>/<slug>.md`, published at `/blog/<slug>/` (the year folder
is only for tidiness and isn't part of the URL, so slugs must be unique across years):

```markdown
---
title: "Race report: Brisbane Marathon"
description: ""  # one-line summary for listings and social cards
pubDate: 2026-08-02
tags: ["running", "marathon"]
---

Post body in Markdown.
```

- Put images in `public/images/` and reference them as `![caption](/images/name.jpg)`.
- Optional frontmatter: `updatedDate`.
- Posts with `dataUrl` or `usesD3` load the old Octopress d3 activity charts (`public/assets/activity/`).
  New posts shouldn't need these.

## Adding a race

```sh
pnpm new race "Brisbane Marathon" --date 2026-08-02 --distance 42.2 --time 3:45:00 \
  --report /blog/race-report-brisbane-marathon
# Created src/content/races/2020s/brisbane-marathon-2026.md
```

| Option       | Meaning                                                                 |
| :----------- | :---------------------------------------------------------------------- |
| `--date`     | Race date, `YYYY-MM-DD` (defaults to today)                             |
| `--distance` | Distance in km. Needed for PBs unless the title contains it (e.g. "Pinnacles 18km") |
| `--time`     | Finish time, `H:MM:SS` or `MM:SS`                                       |
| `--status`   | `Completed` (default), `DNF`, `DNS` or `Entered`                        |
| `--report`   | Link to the race report post                                            |
| `--pb`       | Bold the time in race results, e.g. a course PB                         |

This creates `src/content/races/<decade>s/<slug>-<year>.md`, published at `/races/<decade>s/<slug>-<year>/`:

```markdown
---
title: "Brisbane Marathon"
pubDate: 2026-08-02
raceDate: 2026-08-02
status: "Completed"
finishTime: "03:45:00"
distanceKm: 42.2
report: "/blog/race-report-brisbane-marathon"
---

Optional notes about the race.
```

Quote `finishTime`. Unquoted, YAML reads `03:45:00` as a number of seconds.

Races appear in:

- **`/races`**: every race, newest first.
- **Race results** (left sidebar): the 10 most recent races.
- **2020s PBs** and **All time PBs** (left sidebar). These are computed in `src/lib/pbs.ts`: the fastest
  completed race within 2% of 5km, 10km, 21.1km, 42.2km, 50km and 100km. Races with non-running legs
  (triathlons, duathlons) are ignored. Distance comes from `distanceKm`, then the title, then the sum of `parts`.

Multisport races can list their legs instead of `distanceKm`:

```yaml
parts:
  - { name: Swim 1.5km, discipline: swim, distanceKm: 1.5, time: "00:30:00" }
  - { name: Bike 40km, discipline: bike, distanceKm: 40, time: "01:15:00" }
  - { name: Run 10km, discipline: run, distanceKm: 10, time: "00:48:00" }
```

## Other content

| Collection | Folder                  | URL                | Notes                                            |
| :--------- | :---------------------- | :----------------- | :----------------------------------------------- |
| Pages      | `src/content/pages/`    | `/<slug>/`         | `kind: checklist` lists the page under `/checklists/` |
| Training   | `src/content/training/` | `/training/<slug>/` | Old training log entries (date, distance, duration, pace) |

The schemas for all collections are in `src/content.config.ts`.

- **Sidebars:** the left sidebar (photo, PBs, race results) is `src/components/LeftSidebar.astro`. The right
  sidebar links are `src/data/sidebar.json`, rendered by `src/components/Sidebar.astro`.
- **Header navigation:** `src/components/Header.astro`.
