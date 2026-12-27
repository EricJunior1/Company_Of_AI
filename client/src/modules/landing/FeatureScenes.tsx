"use client";

// The five pictures of the "What can it do for you?" section, in code. They show examples, not real data.
// Everything is sized in em, and scenes.module.css sets the font size from the width of the picture.
import {
  Brain,
  Check,
  Hand,
  MessageSquareText,
  Mic,
  PhoneOff,
  Plug,
  ScreenShare,
  Sparkles,
  Video,
  Wrench,
} from "lucide-react";
import Image from "next/image";
import { type ReactNode, useState } from "react";
import type { Name } from "./cast";
import { MODELS, TOOLS } from "./logos";
import styles from "./scenes.module.css";
import { TEAM } from "./team";

const roleOf = (id: Name) => TEAM.find((m) => m.id === id)?.role;

const Face = ({ id }: { id: Name }) => (
  <Image
    className={styles.face}
    src={`/agents/${id}.webp`}
    width={160}
    height={160}
    alt=""
    unoptimized
  />
);

/** The white app window, with an agent looking over its top edge. */
function Window(props: {
  title: string;
  side?: ReactNode;
  peek: Name;
  children: ReactNode;
}) {
  return (
    <>
      <Image
        className={styles.peek}
        src={`/landing/team/${props.peek}.webp`}
        width={960}
        height={840}
        alt=""
        unoptimized
      />
      <div className={styles.window}>
        <header>
          <b>{props.title}</b>
          {props.side}
        </header>
        {props.children}
      </div>
    </>
  );
}

// ---------- 1. everyone works on their own and waits for approval ----------
const JOBS: { id: Name; job: string; state: string; done: number }[] = [
  { id: "karan", job: "Comparing 9 competitors", state: "Working", done: 64 },
  {
    id: "simran",
    job: "Matching this month’s invoices",
    state: "Working",
    done: 82,
  },
  {
    id: "dev",
    job: "Watching last night’s release",
    state: "Working",
    done: 40,
  },
];

export function Work() {
  const [sent, setSent] = useState(false);
  return (
    <Window title="Working now" peek="sara" side={<small>4 agents</small>}>
      <div className={`${styles.card} ${styles.approval}`}>
        <div className={styles.row}>
          <Face id="sara" />
          <div>
            <b>GTM</b>
            <p>12 emails to design studios are ready to send.</p>
          </div>
          <span className={styles.tag} data-tone={sent ? "good" : "wait"}>
            {sent ? "Approved" : "Waiting for you"}
          </span>
        </div>
        <ul className={styles.own}>
          <li>
            <Brain aria-hidden="true" />
            <b>Memory</b> You like short emails
          </li>
          <li>
            <Wrench aria-hidden="true" />
            <b>Tools</b> Gmail, HubSpot
          </li>
          <li>
            <MessageSquareText aria-hidden="true" />
            <b>Persona</b> Warm and direct
          </li>
        </ul>
        <button
          type="button"
          className={styles.primary}
          onClick={() => setSent(!sent)}
        >
          {sent ? "Undo approval" : "Approve and send"}
        </button>
      </div>
      <ul className={styles.list}>
        {JOBS.map(({ id, job, state, done }) => (
          <li key={id} className={styles.row}>
            <Face id={id} />
            <div>
              <b>{roleOf(id)}</b>
              <p>{job}</p>
            </div>
            <span className={styles.bar}>
              <i style={{ width: `${done}%` }} />
            </span>
            <span className={styles.tag}>{state}</span>
          </li>
        ))}
      </ul>
    </Window>
  );
}

// ---------- 2. four requests and what comes back ----------
const Counted = ({ rows }: { rows: [string, number][] }) => (
  <ul className={styles.counted}>
    {rows.map(([what, n]) => (
      <li key={what}>
        <span>{what}</span>
        <span className={styles.bar}>
          <i style={{ width: `${(n / rows[0][1]) * 100}%` }} />
        </span>
        <b>{n}</b>
      </li>
    ))}
  </ul>
);

const Steps = ({ steps }: { steps: [string, string][] }) => (
  <ul className={styles.steps}>
    {steps.map(([what, detail]) => (
      <li key={what}>
        <Check aria-hidden="true" />
        <div>
          <b>{what}</b>
          <p>{detail}</p>
        </div>
      </li>
    ))}
  </ul>
);

const REQUESTS: { id: Name; ask: string; title: string; answer: ReactNode }[] =
  [
    {
      id: "simran",
      ask: "Write the weekly revenue report",
      title: "Revenue, this week",
      answer: (
        <dl className={styles.numbers}>
          {[
            ["MRR", "$18,420", "Up 6% on last week"],
            ["New subscriptions", "43", "31 monthly, 12 yearly"],
            ["Expenses", "$7,310", "Hosting is the largest"],
            ["Refunds", "$212", "4 customers"],
          ].map(([name, value, note]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>
                <b>{value}</b>
                {note}
              </dd>
            </div>
          ))}
        </dl>
      ),
    },
    {
      id: "riya",
      ask: "Find out why checkout is failing",
      title: "Checkout fails on Safari",
      answer: (
        <Steps
          steps={[
            ["Read the production error", "Started after Tuesday’s release"],
            ["Checked related issues", "3 open issues have the same cause"],
            ["Told the team", "Summary posted in #engineering"],
          ]}
        />
      ),
    },
    {
      id: "karan",
      ask: "Find techniques for our new search",
      title: "14 papers read, 3 ideas to use",
      answer: (
        <Steps
          steps={[
            ["Combine keyword and vector search", "Finds exact names as well"],
            ["Rerank the top 50 results", "Better order for a small delay"],
            ["Cache repeated questions", "Saves cost on common searches"],
          ]}
        />
      ),
    },
    {
      id: "maya",
      ask: "What do customers keep asking for?",
      title: "From 218 conversations",
      answer: (
        <Counted
          rows={[
            ["Export to CSV", 41],
            ["Invoices are hard to find", 33],
            ["Dark mode", 26],
            ["Slow on mobile", 17],
          ]}
        />
      ),
    },
  ];

export function Ask() {
  const [open, setOpen] = useState(0);
  const { id, title, answer } = REQUESTS[open];
  return (
    <Window title="Requests" peek={id}>
      <div className={styles.split}>
        <ul className={styles.asks}>
          {REQUESTS.map((r, i) => (
            <li key={r.id}>
              <button
                type="button"
                aria-pressed={open === i}
                onClick={() => setOpen(i)}
              >
                <Face id={r.id} />
                <span>
                  <b>{roleOf(r.id)}</b>
                  {r.ask}
                </span>
              </button>
            </li>
          ))}
        </ul>
        <div className={styles.answer} aria-live="polite">
          <h4>{title}</h4>
          {answer}
          <span className={styles.tag} data-tone="good">
            Finished by {roleOf(id)}
          </span>
        </div>
      </div>
    </Window>
  );
}

// ---------- 3. name, voice and model ----------
const VOICES = ["Friendly", "Calm", "Upbeat"];
const WAVE = [4, 9, 14, 7, 17, 11, 20, 13, 6, 16, 10, 18, 8, 12, 5];

export function Personalise() {
  const [name, setName] = useState("Karan");
  const [voice, setVoice] = useState(0);
  const [model, setModel] = useState(0);
  return (
    <Window
      title={name.trim() ? `${name.trim()}’s settings` : "Settings"}
      peek="karan"
    >
      <div className={styles.settings}>
        <label>
          <b>Name</b>
          <input
            value={name}
            maxLength={18}
            onChange={(e) => setName(e.target.value)}
            autoComplete="off"
          />
        </label>
        <fieldset>
          <legend>Voice</legend>
          <div className={styles.choices}>
            {VOICES.map((v, i) => (
              <button
                key={v}
                type="button"
                aria-pressed={voice === i}
                onClick={() => setVoice(i)}
              >
                <svg viewBox="0 0 60 22" aria-hidden="true">
                  {WAVE.map((_, k) => {
                    const h = WAVE[(k * (i + 1) + i * 4) % WAVE.length];
                    return (
                      <rect
                        // biome-ignore lint/suspicious/noArrayIndexKey: the bars never move
                        key={k}
                        x={k * 4}
                        y={11 - h / 2}
                        width="2.4"
                        height={h}
                        rx="1.2"
                      />
                    );
                  })}
                </svg>
                {v}
              </button>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend>Model</legend>
          <div className={`${styles.choices} ${styles.models}`}>
            {MODELS.map((m, i) => (
              <button
                key={m.name}
                type="button"
                aria-pressed={model === i}
                onClick={() => setModel(i)}
              >
                {m.logo}
                {m.name}
              </button>
            ))}
          </div>
        </fieldset>
        <div className={`${styles.card} ${styles.goal}`}>
          <p>
            <b>Goal: a brief on every competitor</b>
            <span>7 of 9 done</span>
          </p>
          <span className={styles.bar}>
            <i style={{ width: "78%" }} />
          </span>
          <p>Keeps working until all 9 are finished.</p>
        </div>
      </div>
    </Window>
  );
}

// ---------- 4. a video call with the whole team ----------
export function Meet() {
  return (
    <div className={styles.call}>
      <ul>
        {TEAM.map(({ id, role, gradient }) => (
          <li
            key={id}
            style={{ background: `linear-gradient(${gradient})` }}
            data-speaking={id === "dev"}
          >
            <Image
              src={`/landing/team/${id}.webp`}
              width={960}
              height={840}
              alt=""
              unoptimized
            />
            <span>{role}</span>
          </li>
        ))}
        <li className={styles.you}>
          <b>You</b>
        </li>
      </ul>
      <div className={styles.captions}>
        <p>
          <b>You</b> Is it safe to launch on Friday?
        </p>
        <p>
          <b>SRE</b> Yes. The Safari fix is live and errors are back to normal.
        </p>
      </div>
      <div className={styles.controls} aria-hidden="true">
        <Mic />
        <Video />
        <ScreenShare />
        <Hand />
        <PhoneOff />
      </div>
    </div>
  );
}

// ---------- 5. what an agent has learned, its skills and its tools ----------
const LEARNED = [
  ["Week 1", "You prefer three short lines to a long reply."],
  ["Week 3", "Refund questions go faster with the order number."],
  ["Week 6", "A short setup video closes more tickets than an article."],
];

export function Learn() {
  const [skills, setSkills] = useState<Record<string, boolean>>({
    "Refund policy": true,
    "Product guide": true,
    "Reply in Hindi": false,
  });
  return (
    <Window title="Customer Success is learning" peek="maya">
      <div className={styles.split}>
        <div className={styles.learned}>
          <h4>
            <Sparkles aria-hidden="true" /> What it learned
          </h4>
          <ol>
            {LEARNED.map(([when, what]) => (
              <li key={when}>
                <b>{when}</b>
                <p>{what}</p>
              </li>
            ))}
          </ol>
        </div>
        <div className={styles.plugged}>
          <h4>
            <Brain aria-hidden="true" /> Skills
          </h4>
          <ul>
            {Object.entries(skills).map(([skill, on]) => (
              <li key={skill}>
                {skill}
                <button
                  type="button"
                  role="switch"
                  aria-checked={on}
                  aria-label={skill}
                  onClick={() => setSkills({ ...skills, [skill]: !on })}
                />
              </li>
            ))}
          </ul>
          <h4>
            <Plug aria-hidden="true" /> Connected tools
          </h4>
          <ul className={styles.tools}>
            {TOOLS.map((t) => (
              <li key={t.name}>
                {t.logo}
                {t.name}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Window>
  );
}
