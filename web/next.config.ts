import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Pages always refetch the FastAPI JSON API. Cache Components would freeze
  // landing and memo data until a rebuild.
  cacheComponents: false,
  agentRules: false,
  // No next/image. Dropping sharp keeps LGPL libvips out of the lockfile.
  images: { unoptimized: true },
};

export default nextConfig;
