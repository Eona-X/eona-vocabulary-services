#!/usr/bin/env bash
#
# Generate WIDOCO static HTML documentation for every ontology listed in
# manifest.tsv and assemble them under a single publishable site directory
# (public/) with a landing page linking to each.
#
# This is the single source of truth for the docs build: the GitHub Actions
# workflow (.github/workflows/publish-widoco-docs.yml) and the GitLab CI `pages`
# job (.gitlab-ci.yml) both just invoke this script, and it runs the same way
# locally. It needs only a JRE (17+) and curl or wget; the pinned WIDOCO jar is
# downloaded once and cached under .widoco/.
#
# Tunable via environment:
#   WIDOCO_VERSION  WIDOCO release to use            (default: 1.4.25)
#   WIDOCO_JDK      JDK variant of the jar to fetch  (default: 17; matches CI)
#   WIDOCO_JAR      path to (or cache for) the jar   (default: <repo>/.widoco/...)
#   OUT_DIR         site output directory            (default: <repo>/public)
#   MANIFEST        manifest file                    (default: ./manifest.tsv)
#   WIDOCO_LANG     documentation language           (default: en)
#   SITE_TITLE      landing-page heading             (default: Eona-X ...)
#
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/../.." && pwd)"

WIDOCO_VERSION="${WIDOCO_VERSION:-1.4.25}"
WIDOCO_JDK="${WIDOCO_JDK:-17}"
WIDOCO_JAR="${WIDOCO_JAR:-${REPO_ROOT}/.widoco/widoco-${WIDOCO_VERSION}-JDK${WIDOCO_JDK}.jar}"
OUT_DIR="${OUT_DIR:-${REPO_ROOT}/public}"
MANIFEST="${MANIFEST:-${SCRIPT_DIR}/manifest.tsv}"
DOC_LANG="${WIDOCO_LANG:-en}"
SITE_TITLE="${SITE_TITLE:-Eona-X Vocabulary Documentation}"

log() { printf '\033[1;34m>>\033[0m %s\n' "$*" >&2; }
die() { printf '\033[1;31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }

trim() {
  local s="$1"
  s="${s#"${s%%[![:space:]]*}"}"   # leading
  s="${s%"${s##*[![:space:]]}"}"   # trailing
  printf '%s' "$s"
}

json_escape() {
  # Minimal JSON string escaping for the manifest fields (backslash, quote,
  # control whitespace). Manifest values are plain prose, so this is sufficient.
  local s="$1"
  s="${s//\\/\\\\}"
  s="${s//\"/\\\"}"
  s="${s//$'\t'/\\t}"
  s="${s//$'\r'/}"
  s="${s//$'\n'/\\n}"
  printf '%s' "$s"
}

download() {
  # download <url> <dest>
  local url="$1" dest="$2"
  mkdir -p "$(dirname -- "$dest")"
  if command -v curl >/dev/null 2>&1; then
    curl -fL --retry 3 --retry-delay 2 -o "$dest" "$url"
  elif command -v wget >/dev/null 2>&1; then
    wget -q -O "$dest" "$url"
  else
    die "need curl or wget to download WIDOCO"
  fi
}

# --- WIDOCO jar (download once, then cache) --------------------------------
if [[ ! -f "$WIDOCO_JAR" ]]; then
  url="https://github.com/dgarijo/Widoco/releases/download/v${WIDOCO_VERSION}/widoco-${WIDOCO_VERSION}-jar-with-dependencies_JDK-${WIDOCO_JDK}.jar"
  log "downloading WIDOCO ${WIDOCO_VERSION} (JDK-${WIDOCO_JDK} build)"
  download "$url" "$WIDOCO_JAR"
else
  log "using cached WIDOCO jar: ${WIDOCO_JAR#"$REPO_ROOT"/}"
fi

command -v java >/dev/null 2>&1 || die "java (JRE 17+) not found on PATH"
[[ -f "$MANIFEST" ]] || die "manifest not found: $MANIFEST"

rm -rf "$OUT_DIR"
mkdir -p "$OUT_DIR"

# --- generate one doc set per manifest row ---------------------------------
CARDS=""
ITEMS=()   # JSON objects for ontologies.json (the Prez UI browser's selector)
count=0
while IFS='|' read -r slug title desc ont || [[ -n "${slug:-}" ]]; do
  slug="$(trim "${slug:-}")"
  [[ -z "$slug" || "$slug" == \#* ]] && continue
  title="$(trim "${title:-}")"
  desc="$(trim "${desc:-}")"
  ont="$(trim "${ont:-}")"

  ont_path="${REPO_ROOT}/${ont}"
  [[ -f "$ont_path" ]] || die "ontology file not found for '$slug': $ont_path"

  dest="${OUT_DIR}/${slug}"
  log "WIDOCO: ${slug} <- ${ont}"
  java -jar "$WIDOCO_JAR" \
    -ontFile "$ont_path" \
    -outFolder "$dest" \
    -lang "$DOC_LANG" \
    -getOntologyMetadata \
    -includeAnnotationProperties \
    -uniteSections \
    -webVowl \
    -noPlaceHolderText \
    -rewriteAll

  # WIDOCO nests the generated site under <dest>/doc/. Flatten it up into
  # <dest>/ so the published URL is just public/<slug>/ (relative links inside
  # the doc are preserved by moving the whole tree intact).
  if [[ -f "${dest}/doc/index-${DOC_LANG}.html" ]]; then
    shopt -s dotglob
    mv "${dest}/doc/"* "${dest}/"
    shopt -u dotglob
    rmdir "${dest}/doc" 2>/dev/null || true
  fi

  # WIDOCO writes index-<lang>.html; add a plain index.html entry point so the
  # folder URL (public/<slug>/) resolves without knowing the language suffix.
  if [[ ! -f "${dest}/index.html" && -f "${dest}/index-${DOC_LANG}.html" ]]; then
    cat > "${dest}/index.html" <<HTML
<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="0; url=index-${DOC_LANG}.html">
<link rel="canonical" href="index-${DOC_LANG}.html"><title>Redirecting…</title>
</head><body><a href="index-${DOC_LANG}.html">Open the documentation</a></body></html>
HTML
  fi

  CARDS+="    <a class=\"card\" href=\"${slug}/\">
      <h2>${title}</h2>
      <p>${desc}</p>
      <span class=\"go\">View documentation &rarr;</span>
    </a>
"

  # Machine-readable entry for the Prez UI ontology-browser selector. WIDOCO
  # writes an expanded JSON-LD serialisation next to the HTML; record its path
  # (relative to OUT_DIR / the served /docs root) so the browser can fetch it.
  jsonld_rel="${slug}/ontology.jsonld"
  if [[ -f "${OUT_DIR}/${jsonld_rel}" ]]; then
    ITEMS+=("$(printf '{"slug":"%s","title":"%s","description":"%s","jsonld":"%s","html":"%s/"}' \
      "$(json_escape "$slug")" "$(json_escape "$title")" "$(json_escape "$desc")" \
      "$(json_escape "$jsonld_rel")" "$(json_escape "$slug")")")
  else
    log "warning: ${jsonld_rel} not generated; omitting '${slug}' from ontologies.json"
  fi

  count=$((count + 1))
done < "$MANIFEST"

[[ "$count" -gt 0 ]] || die "manifest produced no ontologies"

# --- machine-readable manifest (drives the Prez UI browser's selector) ------
{
  printf '{\n'
  printf '  "generatedAt": "%s",\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
  printf '  "ontologies": [\n'
  for i in "${!ITEMS[@]}"; do
    sep=","
    [[ "$i" -eq $((${#ITEMS[@]} - 1)) ]] && sep=""
    printf '    %s%s\n' "${ITEMS[$i]}" "$sep"
  done
  printf '  ]\n'
  printf '}\n'
} > "${OUT_DIR}/ontologies.json"
log "manifest: ${OUT_DIR#"$REPO_ROOT"/}/ontologies.json (${#ITEMS[@]} ontolog$([[ ${#ITEMS[@]} -eq 1 ]] && echo y || echo ies))"

# --- landing page ----------------------------------------------------------
built_at="$(date -u +'%Y-%m-%d %H:%M UTC')"
git_sha="${CI_COMMIT_SHORT_SHA:-$(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)}"

cat > "${OUT_DIR}/index.html" <<HTML
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${SITE_TITLE}</title>
<style>
  :root {
    --bg: #f7f8fa; --fg: #1a1d21; --muted: #5a6470;
    --card: #ffffff; --border: #e2e6ea; --accent: #2b6cb0; --shadow: rgba(20,30,50,.08);
  }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #14171c; --fg: #e7ebef; --muted: #9aa4b0;
            --card: #1c2027; --border: #2a2f38; --accent: #6ab0f3; --shadow: rgba(0,0,0,.4); }
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--fg);
         font: 16px/1.6 system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
  .wrap { max-width: 820px; margin: 0 auto; padding: 4rem 1.25rem 3rem; }
  header p { color: var(--muted); max-width: 60ch; }
  h1 { font-size: 1.9rem; margin: 0 0 .4rem; letter-spacing: -.02em; }
  .cards { display: grid; gap: 1rem; margin: 2.5rem 0; }
  .card { display: block; text-decoration: none; color: inherit; background: var(--card);
          border: 1px solid var(--border); border-radius: 12px; padding: 1.25rem 1.4rem;
          box-shadow: 0 1px 3px var(--shadow); transition: transform .12s, box-shadow .12s, border-color .12s; }
  .card:hover { transform: translateY(-2px); border-color: var(--accent);
                box-shadow: 0 6px 18px var(--shadow); }
  .card h2 { margin: 0 0 .35rem; font-size: 1.15rem; }
  .card p { margin: 0 0 .75rem; color: var(--muted); }
  .go { color: var(--accent); font-weight: 600; font-size: .95rem; }
  footer { color: var(--muted); font-size: .85rem; border-top: 1px solid var(--border);
           padding-top: 1.25rem; }
  footer a { color: var(--accent); }
</style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>${SITE_TITLE}</h1>
      <p>Human-readable reference documentation generated directly from the
         source ontologies with <a href="https://github.com/dgarijo/Widoco">WIDOCO</a>.</p>
    </header>
    <main class="cards">
${CARDS}    </main>
    <footer>
      Built ${built_at} · commit <code>${git_sha}</code> · WIDOCO ${WIDOCO_VERSION}
    </footer>
  </div>
</body>
</html>
HTML

log "site ready in ${OUT_DIR} (${count} ontolog$([[ $count -eq 1 ]] && echo y || echo ies))"
