import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "远古守卫：三线战场",
    template: "%s · 远古守卫",
  },
  description: "在浏览器本地运行的 1 真人 + 9 AI 三路 MOBA 单机游戏。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
