import "@fontsource-variable/dm-sans/index.css";
import "@fontsource-variable/newsreader/index.css";
import "../styles/main.css";
export const metadata = {
  title: "BriefReady · Project workspace",
  icons: { icon: "/mark.svg" },
  description: "Turn client requests into traceable project briefs.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

import "../styles/workspace.css";
import "../styles/home.css";
import "../styles/interiors.css";
import "../styles/deck.css";
