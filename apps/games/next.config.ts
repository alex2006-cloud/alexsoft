import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  allowedDevOrigins: ["alexsoft.localhost", "auth.alexsoft.localhost"],
  agentRules: false,
  output: "export",
  basePath: "/games",
  // Как в лендинге: на хостинге страницы отдаются каталогами (см. apps/landing/next.config.ts).
  trailingSlash: true,
  images: {
    unoptimized: true,
  },
};

export default nextConfig;
