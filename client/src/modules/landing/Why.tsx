"use client";

// "Why AIKYA?": the reason we build this, and the seven agents as cards. All cards start closed, with the agent
// peeking out. One opens on hover, tap or keyboard focus, and the others make room.
import Image from "next/image";
import { useState } from "react";
import { TEAM } from "./team";
import styles from "./why.module.css";

export default function Why() {
  const [open, setOpen] = useState<string | null>(null);

  return (
    <section className={styles.section} aria-labelledby="why-title">
      <div className={styles.intro}>
        <h2 id="why-title">
          Why <s>AIKYA</s> AI Company?
        </h2>
        <p className={styles.question}>
          You started a company.
          <br />
          When did you become every department?
        </p>
        <div className={styles.answer}>
          <p>We&rsquo;re building AIKYA to give your idea its founder back.</p>
          <p>
            Each agent has its own profession, personality, responsibilities,
            memory and perspective.
          </p>
        </div>
      </div>

      <ul
        className={styles.team}
        onPointerLeave={(e) => e.pointerType === "mouse" && setOpen(null)}
      >
        {TEAM.map(({ id, role, slogan, gradient, peek, face }) => (
          <li
            key={id}
            className={styles.card}
            data-open={open === id}
            style={
              {
                "--gradient": gradient,
                "--peek": peek,
                "--face": face,
              } as React.CSSProperties
            }
          >
            <Image
              className={styles.agent}
              src={`/landing/team/${id}.webp`}
              width={960}
              height={840}
              alt=""
              unoptimized
            />
            <div className={styles.words} aria-hidden="true">
              <h3>{role}</h3>
              <p>{slogan}</p>
            </div>
            <button
              type="button"
              aria-expanded={open === id}
              aria-label={`${role}: ${slogan}`}
              onPointerEnter={(e) => e.pointerType === "mouse" && setOpen(id)}
              onFocus={(e) =>
                e.currentTarget.matches(":focus-visible") && setOpen(id)
              }
              onBlur={() => setOpen((now) => (now === id ? null : now))}
              onClick={(e) => {
                // a mouse has already opened it by hovering, so only taps and keys can close it
                const mouse =
                  (e.nativeEvent as PointerEvent).pointerType === "mouse";
                setOpen(open === id && !mouse ? null : id);
              }}
            />
          </li>
        ))}
      </ul>
    </section>
  );
}
