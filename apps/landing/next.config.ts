import type { NextConfig } from "next";

const devRewrites =
  process.env.NODE_ENV === "development"
    ? {
        async rewrites() {
          return [
            { source: "/games", destination: "http://127.0.0.1:3010/games" },
            {
              source: "/games/:path*",
              destination: "http://127.0.0.1:3010/games/:path*",
            },
          ];
        },
      }
    : {};

const nextConfig: NextConfig = {
  reactStrictMode: true,
  allowedDevOrigins: ["alexsoft.localhost", "auth.alexsoft.localhost"],
  agentRules: false,
  output: "export",
  // Хостинг (Apache за nginx) не переписывает /card → card.html, когда рядом есть
  // каталог card/ с RSC-данными: страницы экспортируются каталогами с index.html.
  trailingSlash: true,
  ...devRewrites,
};

export default nextConfig;
