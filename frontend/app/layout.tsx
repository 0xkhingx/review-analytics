import "./globals.css";

export const metadata = { title: "Review Intelligence", description: "Upload reviews → classify sentiment + topics → dashboard" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-background font-sans text-foreground antialiased">{children}</body>
    </html>
  );
}
