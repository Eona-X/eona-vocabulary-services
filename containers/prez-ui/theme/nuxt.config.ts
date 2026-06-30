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
        optimizeDeps: {
            include: ["@triply/yasgui"]
        }
    },
});
