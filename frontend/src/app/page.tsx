import Landing from "@/features/diagnosis/components/Landing";
import { redirect } from "next/navigation";

export default function Home() {
  if (process.env.NEXT_PUBLIC_LEARNING_DEMO === "true") redirect("/learn/roadmap");
  return <Landing />;
}
