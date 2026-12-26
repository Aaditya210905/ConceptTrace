import { Dialog, Tooltip } from "radix-ui";
import { CircleAlert, X } from "lucide-react";
import Markdown from "react-markdown";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import { cn } from "@/lib/utils";
export { Button } from "./button";
export function Card({ className, ...props }: React.ComponentProps<"section">) {
  return <section className={cn("card", className)} {...props} />;
}
export function Badge({ className, ...props }: React.ComponentProps<"span">) {
  return <span className={cn("badge", className)} {...props} />;
}
export function Textarea(props: React.ComponentProps<"textarea">) {
  return <textarea {...props} />;
}
export function Input(props: React.ComponentProps<"input">) {
  return <input {...props} />;
}
export function Progress({ value }: { value: number }) {
  return (
    <div
      role="progressbar"
      aria-label="Progress"
      aria-valuenow={value}
      aria-valuemin={0}
      aria-valuemax={100}
      className="track"
    >
      <div style={{ width: value + "%" }} />
    </div>
  );
}
// Quiz prompts are plain text with optional inline code or fenced samples.
// Preserve whitespace and escape all input through React, including HTML examples.
export function PromptText({ children }: { children: string }) {
  const parts = children.split(/(```[\s\S]*?```|`[^`\n]+`)/g);
  return (
    <span className="prompt-text">
      {parts.map((part, i) => {
        if (i % 2 === 0) return part;
        if (part.startsWith("```")) {
          const code = part.slice(3, -3).replace(/^(?:[\w#+.-]+\r?\n|\r?\n|(?:python|javascript|ts|js|java|cpp|sql) +)/i, "");
          return <code className="prompt-block" key={i}>{code.trimEnd()}</code>;
        }
        return <code key={i}>{part.slice(1, -1)}</code>;
      })}
    </span>
  );
}

export function MathText({ children }: { children: string }) {
  return (
    <div className="math">
      <Markdown
        remarkPlugins={[remarkMath]}
        rehypePlugins={[rehypeKatex]}
        disallowedElements={["img", "a"]}
        unwrapDisallowed
      >
        {children}
      </Markdown>
    </div>
  );
}
export function ErrorMessage({ children }: { children: React.ReactNode }) {
  return (
    <div role="alert" className="error">
      <CircleAlert size={18} />
      {children}
    </div>
  );
}
export function EmptyState({ children }: { children: React.ReactNode }) {
  return <Card className="p-8 text-center muted">{children}</Card>;
}
export function Skeleton() {
  return (
    <div className="skeleton" role="status" aria-label="Loading workspace">
      <div />
      <div />
      <div />
    </div>
  );
}
export function Tip({
  label,
  children,
}: {
  label: string;
  children: React.ReactElement;
}) {
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content className="tooltip" sideOffset={6}>
          {label}
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}
export function Modal({
  title,
  trigger,
  children,
}: {
  title: string;
  trigger: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <Dialog.Root>
      <Dialog.Trigger asChild>{trigger}</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="modal card" aria-describedby={undefined}>
          <div className="row between">
            <h2>{title}</h2>
            <Dialog.Close aria-label="Close">
              <X size={20} />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
