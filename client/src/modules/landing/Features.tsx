"use client";

// "What can it do for you?": the five points stay in place on the left while their pictures scroll up on the right.
// It is normal scrolling, so it works the same way back up. On narrow screens each point sits above its picture.
import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { FEATURES } from "./feature-list";
import styles from "./features.module.css";

const CLOUDS = ["cloud_a", "cloud_b", "cloud_c"];

export default function Features() {
  const [active, setActive] = useState(FEATURES[0].id);
  const scenes = useRef<HTMLDivElement>(null);

  // the active point is the one whose picture crosses the middle of the screen
  useEffect(() => {
    const watch = new IntersectionObserver(
      (entries) => {
        for (const entry of entries)
          if (entry.isIntersecting) setActive(entry.target.id);
      },
      { rootMargin: "-49% 0px -49% 0px" },
    );
    for (const el of scenes.current?.children ?? []) watch.observe(el);
    return () => watch.disconnect();
  }, []);

  return (
    <section className={styles.section} aria-labelledby="features-title">
      <h2 id="features-title">What can it do for you?</h2>

      <div className={styles.columns}>
        <ol className={styles.points}>
          {FEATURES.map(({ id, title, text }, i) => (
            <li key={id} data-active={active === id}>
              <a
                href={`#${id}`}
                aria-current={active === id ? "true" : undefined}
                onClick={(e) => {
                  e.preventDefault();
                  const still = matchMedia("(prefers-reduced-motion: reduce)");
                  document.getElementById(id)?.scrollIntoView({
                    behavior: still.matches ? "auto" : "smooth",
                    block: "center",
                  });
                }}
              >
                <span>{i + 1}</span>
                {title}
              </a>
              <div className={styles.more}>
                <p>{text}</p>
              </div>
            </li>
          ))}
        </ol>

        <div ref={scenes} className={styles.scenes}>
          {FEATURES.map(({ id, title, text, Scene }, i) => (
            <article key={id} id={id} aria-label={title}>
              <div className={styles.above}>
                <h3>{title}</h3>
                <p>{text}</p>
              </div>
              <div className={styles.stage} data-sky={id}>
                <Image
                  className={styles.cloud}
                  src={`/landing/${CLOUDS[i % 3]}.webp`}
                  width={1400}
                  height={480}
                  alt=""
                  unoptimized
                />
                <Scene />
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
