import type { Metadata } from "next";
import { MobaGame } from "./MobaGame";

export const metadata: Metadata = {
  title: "远古守卫：三线战场",
  description: "一名玩家与九名 AI 展开的本地单机三路 MOBA 对战。",
};

export default function Home() {
  return <MobaGame />;
}
