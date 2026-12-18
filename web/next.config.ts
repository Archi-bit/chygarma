import type { NextConfig } from "next";

const upstream = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
const config: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  async redirects() {
    return [{ source: "/", destination: "/ky", permanent: false }];
  },
  async rewrites() {
    return { fallback: ["api", "admin", "static", "media"].map((route) => ({
      source: `/${route}/:path*`,
      destination: `${upstream}/${route}/:path*`,
    })) };
  },
};

export default config;
