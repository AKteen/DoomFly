import { Info, LoaderCircle, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { BuzzMark } from "@/components/Logo";
import { Card } from "@/components/ui/card";
import { ChatInput, ChatInputSubmit, ChatInputTextArea } from "@/components/ui/chat-input";
import { api, type Citation } from "@/lib/api";
import { clock, cn } from "@/lib/utils";

interface Message {
  role: "user" | "assistant";
  text: string;
  citations?: Citation[];
  error?: boolean;
}

const SUGGESTIONS = ["What happened at the gate?", "Were there any alerts?", "Did any vehicles pass by?"];

export function ChatPanel({
  videoId,
  ready,
  onOpenFrame,
  onClose,
}: {
  videoId: string;
  ready: boolean;
  onOpenFrame: (id: number) => void;
  onClose: () => void;
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  async function ask(question: string) {
    const q = question.trim();
    if (!q || loading || !ready) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", text: q }]);
    setLoading(true);
    try {
      const reply = await api.chat(videoId, q);
      setMessages((m) => [...m, { role: "assistant", text: reply.answer, citations: reply.citations }]);
    } catch (err) {
      setMessages((m) => [...m, { role: "assistant", text: (err as Error).message, error: true }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card className="flex h-full flex-col border-0 bg-[var(--buzz-panel)] shadow-none">
      <div className="flex items-center justify-between gap-3 border-b border-border/80 px-4 py-3">
        <h2 className="flex items-center gap-2 text-sm font-semibold tracking-[0.06em]">
          <BuzzMark className="w-9" />
          BUZZ
        </h2>
        <div className="flex items-center gap-1">
          <span className="group relative">
            <button
              type="button"
              aria-label="About BUZZ"
              className="grid size-7 place-items-center rounded-[7px] text-fg-muted outline-none hover:bg-sunken hover:text-fg focus-visible:ring-2 focus-visible:ring-accent"
            >
              <Info className="size-4" aria-hidden />
            </button>
            <span
              role="tooltip"
              className="pointer-events-none absolute top-full right-0 z-10 mt-2 hidden w-64 rounded-[7px] border border-border bg-[var(--buzz-panel)] p-3 text-xs leading-relaxed text-fg group-hover:block group-focus-within:block"
            >
              BUZZ answers questions about the selected clip. Ask what was seen, when it happened, which zone it was in, and what to do about an alert. Answers come from the saved events and cite the frames they use.
            </span>
          </span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close BUZZ"
            className="grid size-7 place-items-center rounded-[7px] text-fg-muted outline-none hover:bg-sunken hover:text-fg focus-visible:ring-2 focus-visible:ring-accent"
          >
            <X className="size-4" aria-hidden />
          </button>
        </div>
      </div>
      <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
        {messages.length === 0 && (
          <div className="space-y-3">
            <p className="text-sm text-fg-muted">
              {ready ? "Ask BUZZ about anything seen in this clip." : "BUZZ is available once the analysis finishes."}
            </p>
            {ready && (
              <div className="flex flex-col items-start gap-1.5">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => ask(s)}
                    className="flex items-center gap-1.5 rounded-[7px] border border-border/80 bg-transparent px-2.5 py-1.5 text-left text-xs text-fg-muted transition-colors outline-none hover:bg-sunken hover:text-fg focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    <Sparkles className="size-3.5 text-accent" aria-hidden />
                    {s}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
            <div
              className={cn(
                "max-w-[90%] rounded-[7px] px-3 py-2 text-sm leading-relaxed whitespace-pre-wrap",
                m.role === "user" ? "bg-accent text-on-accent" : "bg-[var(--buzz-bubble)]",
                m.error && "bg-danger text-on-danger",
              )}
            >
              {m.text}
              {m.citations && m.citations.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {m.citations.map((c) => (
                    <button
                      key={c.frame_id}
                      onClick={() => onOpenFrame(c.frame_id)}
                      className="rounded-[7px] bg-accent px-1.5 py-0.5 text-2xs font-semibold text-on-accent tabular-nums outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      #{c.frame_id} · {clock(c.ts)}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <p className="flex items-center gap-2 text-xs text-fg-muted">
            <LoaderCircle className="size-3.5 animate-spin" aria-hidden /> Checking the records
          </p>
        )}
      </div>
      <div className="border-t border-border/80 p-3">
        <ChatInput value={input} onChange={(e) => setInput(e.target.value)} onSubmit={() => ask(input)} loading={loading} className="bg-[var(--buzz-panel)]">
          <ChatInputTextArea placeholder="Ask a question" aria-label="Question" maxLength={1000} disabled={!ready} />
          <ChatInputSubmit />
        </ChatInput>
      </div>
    </Card>
  );
}
