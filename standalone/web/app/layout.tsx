import "./style.css";
export const metadata = {
  title: "BriefReady — Project workspace",
  description: "Turn client requests into clear, reviewable project briefs.",
  referrer: "no-referrer",
};
export default function Root({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
