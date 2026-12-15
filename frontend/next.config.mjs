/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // three.js ships ESM that Next must transpile for the App Router
  transpilePackages: ["three"],
  images: {
    remotePatterns: [
      { protocol: "http", hostname: "localhost", port: "8000" }, // KYC / product images from Django media
      { protocol: "https", hostname: "*.tile.openstreetmap.org" },
    ],
  },
};

export default nextConfig;
