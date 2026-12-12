import type { Metadata, Viewport } from "next";

import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://proofline-gray-sigma.vercel.app"),
  title: {
    default: "Proofline",
    template: "%s · Proofline",
  },
  description:
    "A Solana token due-diligence memo. Every figure is a CoinGecko receipt. The bundle hash is a Memo on chain.",
  icons: {
    icon: [
      { url: "/proofline-mark-32.png", type: "image/png", sizes: "32x32" },
      { url: "/proofline-mark-512.png", type: "image/png", sizes: "512x512" },
    ],
    apple: "/proofline-mark-512.png",
  },
  openGraph: {
    images: ["/proofline-mark-512.png"],
  },
};

export const viewport: Viewport = {
  themeColor: "#16303c",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
