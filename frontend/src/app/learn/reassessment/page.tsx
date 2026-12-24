import { Suspense } from "react";
import { Workspace } from "@/features/learning/workspace";
import { Skeleton } from "@/components/ui";
export default function Page() {
  return (
    <Suspense fallback={<Skeleton />}>
      <Workspace screen="reassessment" />
    </Suspense>
  );
}
