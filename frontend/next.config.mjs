/** @type {import('next').NextConfig} */
const nextConfig = {
  // react-chessboard's drag-and-drop backend misbehaves when effects run twice in dev.
  reactStrictMode: false,
  eslint: { ignoreDuringBuilds: true },
};

export default nextConfig;
