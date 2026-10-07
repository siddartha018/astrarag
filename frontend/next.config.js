/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://127.0.0.1:8000/api/:path*',
      },
    ];
  },
  // Next.js 15: turbopack is now the default dev bundler
  // Disable React strict mode double-renders if needed
  reactStrictMode: true,
};

module.exports = nextConfig;
