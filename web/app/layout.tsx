import type { Metadata } from "next";
import { Barlow, Barlow_Condensed, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const corpo = Barlow({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--fonte-corpo" });
const condensada = Barlow_Condensed({ subsets: ["latin"], weight: ["500", "600", "700"], variable: "--fonte-rotulo" });
const mono = JetBrains_Mono({ subsets: ["latin"], weight: ["500", "700"], variable: "--fonte-codigo" });

export const metadata: Metadata = {
  title: "Roteirize",
  description: "Do jeito que você pensou a aula ao plano no modelo da rede, com as habilidades da BNCC.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="pt-BR" className={`${corpo.variable} ${condensada.variable} ${mono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
