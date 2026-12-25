import { useEffect, useRef, useState } from "react";
import { Mic, Square, Volume2 } from "lucide-react";
import { Button, Tip } from "@/components/ui";
import { post } from "./services";
import { useAI, useLearning } from "./store";

export function AiToggle({ provider }: { provider: string }) {
  const ai = useAI(provider);
  const setAI = useLearning((s) => s.setAI);
  if (provider === "off") return <small>Using lesson notes</small>;
  return (
    <label className="row ai-switch">
      <input
        type="checkbox"
        checked={ai}
        onChange={(e) => setAI(provider, e.target.checked)}
      />
      {provider === "ollama"
        ? "Use local AI"
        : "Send text and context to " + provider}
    </label>
  );
}
export function Listen({ text }: { text: string }) {
  const [reading, set] = useState(false);
  const [error, fail] = useState(false);
  useEffect(() => () => window.speechSynthesis?.cancel(), []);
  function toggle() {
    if (!window.speechSynthesis) {
      fail(true);
      return;
    }
    window.speechSynthesis.cancel();
    if (reading) {
      set(false);
      return;
    }
    const utterance = new SpeechSynthesisUtterance(text.replaceAll("$", ""));
    utterance.onend = () => set(false);
    utterance.onerror = () => set(false);
    set(true);
    window.speechSynthesis.speak(utterance);
  }
  return error ? (
    <small>Read-aloud unavailable</small>
  ) : (
    <Button size="sm" variant="ghost" onClick={toggle}>
      {reading ? <Square size={14} /> : <Volume2 size={15} />}
      {reading ? "Stop" : "Listen"}
    </Button>
  );
}
export function Dictate({
  value,
  change,
  available,
}: {
  value: string;
  change: (v: string) => void;
  available: boolean;
}) {
  const [active, set] = useState(false);
  const [error, fail] = useState(false);
  const cleanup = useRef<() => void>(() => {});
  useEffect(() => () => cleanup.current(), []);
  async function start() {
    if (active) {
      cleanup.current();
      set(false);
      return;
    }
    let stream: MediaStream | undefined,
      ctx: AudioContext | undefined,
      ws: WebSocket | undefined,
      timeout: number | undefined,
      stopped = false;
    cleanup.current = () => {
      stopped = true;
      clearTimeout(timeout);
      stream?.getTracks().forEach((t) => t.stop());
      void ctx?.close();
      if (ws?.readyState === WebSocket.OPEN)
        ws.send(JSON.stringify({ type: "Terminate" }));
      ws?.close();
    };
    const failed = () => {
      if (!stopped) {
        cleanup.current();
        set(false);
        fail(true);
      }
    };
    set(true);
    fail(false);
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (stopped) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      ctx = new AudioContext({ sampleRate: 16000 });
      await ctx.audioWorklet.addModule("/voice-input.js");
      const { token, model } = await post<{ token: string; model: string }>(
        "voice/token",
      );
      if (stopped) return;
      const query = new URLSearchParams({
        sample_rate: "16000",
        speech_model: model,
        token,
        encoding: "pcm_s16le",
      });
      ws = new WebSocket("wss://streaming.assemblyai.com/v3/ws?" + query);
      const input = ctx.createMediaStreamSource(stream);
      const node = new AudioWorkletNode(ctx, "voice-input");
      const turns = new Map<number, string>();
      ws.onopen = () => {
        input.connect(node);
        node.connect(ctx!.destination);
        void ctx?.resume();
      };
      node.port.onmessage = (e) => {
        if (ws?.readyState === WebSocket.OPEN) ws.send(e.data);
      };
      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);
        if (msg.type === "Turn" && msg.transcript && !stopped) {
          turns.set(msg.turn_order, msg.transcript);
          change([value, ...turns.values()].join(" ").trim());
        }
        if (msg.type === "Error") failed();
      };
      ws.onerror = ws.onclose = failed;
      timeout = window.setTimeout(() => {
        cleanup.current();
        set(false);
      }, 170000);
    } catch {
      failed();
    }
  }
  const label = active
    ? "Stop recording"
    : available
      ? "Dictate with AssemblyAI"
      : "Voice needs AssemblyAI. You can type instead.";
  return (
    <>
      <Tip label={label}>
        <span>
          <Button
            type="button"
            aria-label={label}
            variant={active ? "soft" : "ghost"}
            size="icon"
            disabled={!available}
            onClick={start}
          >
            {active ? <Square size={16} /> : <Mic size={18} />}
          </Button>
        </span>
      </Tip>
      {error && <small>Microphone unavailable. Please type.</small>}
    </>
  );
}
