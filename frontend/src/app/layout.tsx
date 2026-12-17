import type { Metadata } from "next";
import { Cormorant_Garamond, Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const cormorant = Cormorant_Garamond({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-cormorant",
  display: "swap",
});

const jetbrains = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-jetbrains",
  display: "swap",
});

export const metadata: Metadata = {
  title: "The Human Origins Engine — Historical Atlas & Surname Intelligence",
  description:
    "Interactive historical civilization boundaries and global surname intelligence atlas.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`dark ${inter.variable} ${cormorant.variable} ${jetbrains.variable}`}
    >
      <body className="font-sans bg-[#07090d] text-[#e6e2d8] antialiased selection:bg-[#d8b56c]/30 selection:text-[#f5ebd6]">
        {children}
      </body>
    </html>
  );
}
