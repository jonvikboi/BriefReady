import next from "eslint-config-next/core-web-vitals";
const config = [
  ...next,
  { settings: { next: { rootDir: "apps/web" } } },
  {
    ignores: [
      "**/.e2e-next/**",
      "**/.test-next/**",
      "**/.next/**",
      "**/next-env.d.ts",
    ],
  },
];

export default config;
