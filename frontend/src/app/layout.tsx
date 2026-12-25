import type { Metadata } from "next";
import { GeistSans } from "geist/font/sans";
import "katex/dist/katex.min.css";
import "./globals.css";
import { Providers } from "@/components/layout/providers";
export const metadata: Metadata = {
  title: "ConceptTrace AI · Learning workspace",
  description: "Discover the root of every learning gap.",
};
export default function Root({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={GeistSans.className}>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
