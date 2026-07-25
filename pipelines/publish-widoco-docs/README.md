# publish-widoco-docs

Publishes human-readable reference documentation for the Eona-X ODRL ontologies
as **static pages**, generated with [WIDOCO](https://github.com/dgarijo/Widoco)
directly from the source Turtle. This is the "publishing artefact" path noted in
[ADR-005](../../docs/adr/005-vocabulary-browser-selection.md) — complementary to
the interactive Prez browser, not a replacement for it.

Currently documented (see [`manifest.tsv`](./manifest.tsv)):

| Slug                 | Ontology                                      | Source |
|----------------------|-----------------------------------------------|--------|
| `eonax-odrl-profile` | Eona-X ODRL Profile (`w3id.org/eonax/policy`) | [`../load-eonax-policy/eonax-odrl-profile.ttl`](../load-eonax-policy/eonax-odrl-profile.ttl) |
| `odrl22`             | W3C ODRL 2.2 Vocabulary                       | [`../load-odrl/odrl.ttl`](../load-odrl/odrl.ttl) |

## How it works

[`build.sh`](./build.sh) is the single source of truth for the build. It:

1. downloads the pinned WIDOCO jar once (cached under `.widoco/`),
2. runs WIDOCO for every row in `manifest.tsv` into `public/<slug>/`
   (flattening WIDOCO's nested `doc/` folder for clean URLs),
3. writes a landing page at `public/index.html` linking to each doc set, and
4. writes a machine-readable manifest at `public/ontologies.json` listing each
   ontology's `slug`, `title`, `description`, `jsonld` path and `html` path.

`ontologies.json` is what drives the **Prez UI ontology browser** (`/ontologies`):
that page fetches it to populate its selector, then loads the chosen ontology's
`ontology.jsonld` and renders a browseable view of its classes, properties and
individuals. The WIDOCO output is served to the UI at `/docs` (the `widoco` and
`prez-ui` containers share it via a volume — see [`docker-compose.yml`](../../docker-compose.yml)),
so the browser fetches `/docs/ontologies.json` and `/docs/<slug>/ontology.jsonld`.

Both CI pipelines just call this script, so local builds and CI stay identical:

- **GitHub Pages** — [`.github/workflows/publish-widoco-docs.yml`](../../.github/workflows/publish-widoco-docs.yml).
  Triggers on default-branch pushes that touch the ontology files or this
  pipeline, plus manual runs.
- **GitLab CI** — [`.gitlab-ci.yml`](../../.gitlab-ci.yml). Builds the `public/`
  site as an artifact on **merge requests** and the **default branch**, and
  deploys it to GitLab Pages from the default branch only. Artifact retention:
  `never` on the default branch, `2 days` on merge requests. "Keep only the
  latest" is GitLab's default artifact locking (project setting *Keep artifacts
  from most recent successful jobs*).

## Run it locally

With a JRE 17+ on your PATH:

```bash
bash pipelines/publish-widoco-docs/build.sh
# then open public/index.html
```

No Java installed? Use the same image CI uses:

```bash
docker run --rm -v "$PWD:/w" -w /w eclipse-temurin:17-jdk \
  bash -c 'apt-get update -qq && apt-get install -y -qq --no-install-recommends curl ca-certificates \
           && bash pipelines/publish-widoco-docs/build.sh'
```

Both `public/` (the generated site) and `.widoco/` (the cached jar) are
git-ignored.

## Add another ontology

Append a pipe-delimited row to `manifest.tsv`:

```
my-vocab | My Vocabulary | One-line description. | pipelines/load-foo/foo.ttl
```

and add its path to the `paths:` filter in the GitHub workflow so a change to it
triggers a rebuild. No other change is needed — the landing page and both CIs
pick it up automatically.

## Configuration

`build.sh` honours these environment variables (all optional):

| Variable         | Default              | Purpose                                  |
|------------------|----------------------|------------------------------------------|
| `WIDOCO_VERSION` | `1.4.25`             | WIDOCO release to use                    |
| `WIDOCO_JDK`     | `17`                 | JDK variant of the jar to fetch          |
| `WIDOCO_JAR`     | `<repo>/.widoco/...` | Path to (or cache location for) the jar  |
| `OUT_DIR`        | `<repo>/public`      | Output site directory                    |
| `MANIFEST`       | `./manifest.tsv`     | Manifest file                            |
| `WIDOCO_LANG`    | `en`                 | Documentation language                   |
| `SITE_TITLE`     | `Eona-X Vocabulary Documentation` | Landing-page heading        |

## Enabling the published site

- **GitHub:** repository **Settings → Pages → Build and deployment → Source =
  GitHub Actions**. The site then serves at
  `https://<owner>.github.io/<repo>/`.
- **GitLab:** the `pages` job publishes automatically; the URL appears under
  **Deploy → Pages** in the project.
