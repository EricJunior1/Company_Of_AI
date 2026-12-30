// The whiteboard, opened large: every card with all its details. On the wall there is only the name and the progress.
import { CalendarClock, Check, ChevronDown, User, X } from "lucide-react";
import { useEffect, useRef } from "react";
import { inOrder, progressOf, STATUS } from "./progress";
import { useBoard } from "./store";
import type { Card } from "./types";

const TONE: Partial<Record<Card["status"], string>> = {
  in_progress: "bg-blue-50 text-blue-700",
  checking: "bg-blue-50 text-blue-700",
  delivering: "bg-blue-50 text-blue-700",
  done: "bg-emerald-50 text-emerald-700",
  needs_approval: "bg-amber-50 text-amber-800",
  blocked: "bg-red-50 text-red-700",
  failed: "bg-red-50 text-red-700",
};
const DAY = new Intl.DateTimeFormat("en-IN", {
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "numeric",
  minute: "2-digit",
});

export function BoardDialog({ onClose }: { onClose: () => void }) {
  const cards = inOrder(useBoard((s) => s.cards) ?? []);
  const done = cards.filter((c) => c.status === "done").length;

  // showModal gives us the dimmed page behind, Escape, and the focus staying inside
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => dialog.current?.showModal(), []);

  return (
    <dialog
      ref={dialog}
      aria-labelledby="board-title"
      onClose={onClose}
      onClick={(e) => e.target === e.currentTarget && onClose()}
      onKeyDown={(e) => e.key === "Escape" && e.stopPropagation()} // Escape also leaves full view
      className="m-auto max-h-[85vh] w-160 max-w-[calc(100%-2rem)] overflow-y-auto rounded-3xl bg-white p-0 text-neutral-900 shadow-[0_24px_70px_rgba(0,0,0,0.22)] transition duration-200 backdrop:bg-neutral-900/30 backdrop:backdrop-blur-[2px] motion-reduce:transition-none starting:translate-y-2 starting:scale-[0.97] starting:opacity-0"
    >
      <div className="p-6">
        <header className="flex items-start justify-between gap-4">
          <div>
            <h2
              id="board-title"
              className="text-lg font-semibold tracking-tight"
            >
              Whiteboard
            </h2>
            <p className="mt-0.5 text-sm text-neutral-600">
              {cards.length
                ? `${done} of ${cards.length} done`
                : "Tell the Manager what you need, and it goes up here."}
            </p>
          </div>
          <button
            type="button"
            aria-label="Close"
            title="Close"
            onClick={onClose}
            className="grid size-8 shrink-0 cursor-pointer place-items-center rounded-lg text-neutral-600 outline-none transition-colors hover:bg-neutral-100 hover:text-neutral-900 focus-visible:ring-2 focus-visible:ring-neutral-900"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </header>
        {cards.length > 0 && (
          <ul className="mt-5 space-y-3">
            {cards.map((card, i) => (
              <CardRow key={card.id} card={card} startOpen={i === 0} />
            ))}
          </ul>
        )}
      </div>
    </dialog>
  );
}

function CardRow({ card, startOpen }: { card: Card; startOpen: boolean }) {
  const { title, goal, status, reason, owner, forRole, deadline } = card;
  const percent = Math.round(progressOf(card) * 100);
  const late = deadline && status !== "done" && deadline < Date.now();
  return (
    <li>
      <details
        open={startOpen}
        className="group rounded-2xl border border-neutral-300"
      >
        <summary className="cursor-pointer list-none rounded-2xl p-4 outline-none focus-visible:ring-2 focus-visible:ring-neutral-900 [&::-webkit-details-marker]:hidden">
          <div className="flex items-start gap-3">
            <h3 className="min-w-0 flex-1 text-[15px] leading-6 font-medium wrap-anywhere">
              {title}
            </h3>
            <span
              className={`mt-0.5 shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium ${TONE[status] ?? "bg-neutral-100 text-neutral-700"}`}
            >
              {STATUS[status]}
            </span>
            <ChevronDown
              className="mt-1 size-4 shrink-0 text-neutral-600 transition-transform group-open:rotate-180 motion-reduce:transition-none"
              aria-hidden="true"
            />
          </div>
          <div className="mt-3 flex items-center gap-3">
            <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-neutral-200">
              <div
                className="h-full rounded-full bg-emerald-500 transition-[width] duration-500 motion-reduce:transition-none"
                style={{ width: `${percent}%` }}
              />
            </div>
            <span className="text-xs text-neutral-600 tabular-nums">
              {percent}%
            </span>
          </div>
          <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-neutral-600">
            <span className="flex items-center gap-1.5">
              <User className="size-3.5" aria-hidden="true" />
              {owner ??
                (forRole ? `Nobody yet, fits ${forRole}` : "Nobody yet")}
            </span>
            {deadline && (
              <span
                className={`flex items-center gap-1.5 ${late ? "text-red-700" : ""}`}
              >
                <CalendarClock className="size-3.5" aria-hidden="true" />
                Due {DAY.format(deadline)}
              </span>
            )}
          </div>
        </summary>
        <div className="space-y-4 border-t border-neutral-300 p-4 text-sm leading-relaxed">
          {reason && <p className="wrap-anywhere text-red-700">{reason}</p>}
          <section>
            <h4 className="text-xs font-medium text-neutral-600">Goal</h4>
            <p className="mt-1 wrap-anywhere whitespace-pre-line">{goal}</p>
          </section>
          <section>
            <h4 className="text-xs font-medium text-neutral-600">Done when</h4>
            <ul className="mt-1.5 space-y-1.5">
              {card.doneWhen.map(({ text, done }) => (
                <li key={text} className="flex items-start gap-2.5">
                  <span
                    className={`mt-0.5 grid size-4.5 shrink-0 place-items-center rounded-md border ${done ? "border-emerald-500 bg-emerald-500 text-white" : "border-neutral-300"}`}
                  >
                    {done && (
                      <Check className="size-3" role="img" aria-label="Done:" />
                    )}
                  </span>
                  <span className="wrap-anywhere">{text}</span>
                </li>
              ))}
            </ul>
          </section>
          <p className="text-xs text-neutral-600">
            Added{card.madeBy ? ` by ${card.madeBy}` : ""},{" "}
            {DAY.format(card.createdAt)}
          </p>
        </div>
      </details>
    </li>
  );
}
