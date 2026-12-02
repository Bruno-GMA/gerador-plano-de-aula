import type { NextConfig } from "next";

// Sem cacheComponents: a página e as rotas são sempre dinâmicas (auth, subprocesso, stream).
const nextConfig: NextConfig = {
  output: "standalone",
  agentRules: false,
};

export default nextConfig;
