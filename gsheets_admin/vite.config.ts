import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

export default defineConfig({
    plugins: [tailwindcss(), svelte()],
    build: {
        outDir: "../server/templates/admin/gsheets",
        emptyOutDir: false,
        rolldownOptions: {
            input: "src/main.js",
            preserveEntrySignatures: "strict",
            output: {
                entryFileNames: "gsheets.js",
                assetFileNames: "gsheets.[ext]",
                minify: { mangle: { reserved: ["$"] } },
            },
        },
    },
    oxc: {
        assumptions: {},
    },
});
