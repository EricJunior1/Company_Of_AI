import { ArrowUpRight, Coffee, LifeBuoy } from "lucide-react";
import Image from "next/image";
import { LinkIcon } from "@/modules/company/LinkIcon";
import styles from "./footer.module.css";

const GITHUB = "https://github.com/ronitrai27/Company_Of_AI";
const SUPPORT = "https://imrox.site/";

const socials = [
  {
    label: "X",
    href: "https://x.com/roxrai0027",
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path
          fill="currentColor"
          d="M18.9 2.25h3.31l-7.23 8.26 8.5 11.24h-6.66l-5.21-6.82-5.96 6.82H2.34l7.73-8.84L1.92 2.25h6.83l4.71 6.23 5.44-6.23Zm-1.16 17.52h1.83L7.76 4.13H5.79l11.95 15.64Z"
        />
      </svg>
    ),
  },
  {
    label: "GitHub",
    href: GITHUB,
    icon: <LinkIcon link={GITHUB} />,
  },
  {
    label: "Instagram",
    href: "https://www.instagram.com/shipwithrox/",
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect
          x="3"
          y="3"
          width="18"
          height="18"
          rx="5"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        />
        <circle
          cx="12"
          cy="12"
          r="4"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        />
        <circle cx="17.5" cy="6.5" r="1.15" fill="currentColor" />
      </svg>
    ),
  },
  {
    label: "LinkedIn",
    href: "https://www.linkedin.com/in/rox-aa53a1300/",
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path
          fill="currentColor"
          d="M20.5 2H3.5A1.5 1.5 0 0 0 2 3.5v17A1.5 1.5 0 0 0 3.5 22h17a1.5 1.5 0 0 0 1.5-1.5v-17A1.5 1.5 0 0 0 20.5 2ZM8 19H5V9.5h3V19ZM6.5 8.2a1.7 1.7 0 1 1 0-3.4 1.7 1.7 0 0 1 0 3.4ZM19 19h-3v-4.7c0-1.1 0-2.5-1.5-2.5s-1.7 1.2-1.7 2.4V19h-3V9.5h2.9v1.3a3.1 3.1 0 0 1 2.8-1.5c3 0 3.5 2 3.5 4.5V19Z"
        />
      </svg>
    ),
  },
];

const supportLinks = [
  { label: "Support", Icon: LifeBuoy },
  { label: "Buy me a coffee", Icon: Coffee },
];

export default function Footer() {
  return (
    <footer className={styles.footer}>
      <div className={styles.info}>
        <div className={styles.content}>
          <div className={styles.brand}>
            <Image
              src="/brand/aikya-logo-dark.svg"
              width={142}
              height={36}
              alt="Aikya"
            />
            <p>
              Open source for developers, solo founders, startups, and builders.
            </p>
          </div>

          <nav className={styles.links} aria-label="Footer">
            <div>
              <h2>Connect with us here</h2>
              <ul className={styles.socials}>
                {socials.map(({ label, href, icon }) => (
                  <li key={label}>
                    <a
                      href={href}
                      target="_blank"
                      rel="noreferrer"
                      aria-label={label}
                      title={label}
                    >
                      {icon}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <h2>Support Aikya</h2>
              <ul className={styles.support}>
                {supportLinks.map(({ label, Icon }) => (
                  <li key={label}>
                    <a href={SUPPORT} target="_blank" rel="noreferrer">
                      <Icon size={17} aria-hidden="true" />
                      {label}
                      <ArrowUpRight size={14} aria-hidden="true" />
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          </nav>
        </div>
        <p className={styles.copyright}>
          &copy; {new Date().getFullYear()} Aikya
        </p>
      </div>

      <div className={styles.scene} aria-hidden="true">
        <Image
          className={styles.wordmark}
          src="/brand/aikya-wordmark-white.svg"
          width={432}
          height={100}
          alt=""
        />
        <Image
          className={styles.meadow}
          src="/landing/meadow.webp"
          width={2048}
          height={1152}
          alt=""
          unoptimized
        />
      </div>
    </footer>
  );
}
