import tailwindcss from "@tailwindcss/vite";

// https://nuxt.com/docs/api/configuration/nuxt-config
// EONA-X overlay: extends the create-prez-app scaffold with branding in
// app.head (document title + dark theme-color) and a self-hosted Manrope
// webfont (no CDN — @fontsource bundles the woff2 into the static SPA, served
// same-origin). The rest mirrors the create-prez-app template — keep in sync
// if it changes upstream.
export default defineNuxtConfig({
    compatibilityDate: "2024-04-03",
    devtools: { enabled: true },
    modules: ["@nuxtjs/color-mode", "shadcn-nuxt"],
    extends: ["prez-ui"],
    // Self-hosted Manrope (installed via @fontsource in the Dockerfile). Vite
    // fingerprints and emits the woff2 into the bundle at `nuxt generate`.
    css: [
        "@fontsource/manrope/400.css",
        "@fontsource/manrope/500.css",
        "@fontsource/manrope/600.css",
        "@fontsource/manrope/700.css",
    ],
    app: {
        head: {
            title: "EONA-X Vocabularies Services",
            meta: [
                { name: "theme-color", content: "#0b1228" },
                {
                    name: "description",
                    content: "EONA-X mobility data vocabularies — browse mobilityDCAT-AP concept schemes, classes and terms.",
                },
            ],
        },
    },
    shadcn: {
        prefix: "",
        componentDir: "./app/components/ui"
    },
    vite: {
        plugins: [tailwindcss()],
    },
    // SSG scope. This deployment is a static ontology-browsing site, not the full
    // Prez UI, so we keep only the landing page and the OWL browser and prune every
    // other base-layer route (search, object, the catch-all resource views,
    // profiles, about, docs and — critically — /sparql). Pruning /sparql removes
    // the only importer of @triply/yasgui, whose bundled jquery.dataTables CSS uses
    // the legacy `*cursor` star-hack that LightningCSS refuses to minify; it was
    // failing `pnpm generate`. See Eona-X/eona-vocabulary-services#5 (root cause
    // upstream: RDFLib/prez-ui#263) tracking the YASGUI replacement.
    hooks: {
        "pages:extend"(pages) {
            const keep = new Set(["/", "/ontologies"]);
            const prune = (list: typeof pages) =>
                list.filter((page) => {
                    if (page.children) page.children = prune(page.children);
                    return keep.has(page.path) || (page.children?.length ?? 0) > 0;
                });
            pages.splice(0, pages.length, ...prune(pages));
        },
    },
    nitro: {
        // Only these two routes are real SPA pages now. Don't crawl links — the
        // header's "Docs" link points at the static /docs/ tree served by nginx,
        // which is outside the Nuxt router and must not be prerendered.
        prerender: {
            crawlLinks: false,
            routes: ["/", "/ontologies"],
        },
    },
});
