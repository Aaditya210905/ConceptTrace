import { redirect } from "next/navigation";
import { LearningLibrary } from "@/features/learning/library";

export default function Page() {
  if (process.env.NEXT_PUBLIC_LEARNING_DEMO === "true") redirect("/learn/roadmap");
  return <LearningLibrary />;
}
