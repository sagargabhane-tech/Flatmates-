import type { Metadata } from "next";
import Header from "@/components/Header";
import "./globals.css";

export const metadata: Metadata = {
  title: "Flatmate Finder: rooms in shared flats across India",
  description: "Find a spot in a flat that's already running. Flats post 1, 2 or 3 vacancies, male, female or anyone. No brokers.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Outfit:wght@600;700;800&display=swap"
        />
      </head>
      <body>
        <Header />
        <main>{children}</main>
        <footer>
          <div className="wrap band row between small muted">
            <span>© Flatmate Finder. No brokerage, ever.</span>
            <a href="/plans">Pricing</a>
          </div>
        </footer>
      </body>
    </html>
  );
}
