import {
  ArrowUpRight,
  GitPullRequest,
  Kanban,
  Mail,
  ReceiptText,
  Search,
} from "lucide-react";
import { Inter } from "next/font/google";
import Image from "next/image";
import { LinkIcon } from "@/modules/company/LinkIcon";
import styles from "./cta.module.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-cta-inter" });
const GITHUB = "https://github.com/ronitrai27/Company_Of_AI#quick-start";

export default function CTA() {
  return (
    <section
      id="open-source"
      className={`${styles.section} ${inter.variable}`}
      aria-labelledby="open-source-title"
    >
      <div className={styles.layout}>
        <div className={styles.intro}>
          <div>
            <h2 id="open-source-title">One founder. A whole AI team.</h2>
            <p className={styles.subtitle}>
              Give each agent a role and a desk.
              <br />
              Set up your team in a 3D office.
            </p>
          </div>
          <p className={styles.note}>
            Aikya is open source and ready to try locally. The workflow preview
            shows what we&rsquo;re building toward.
          </p>
        </div>

        <div className={styles.panel}>
          <div className={styles.art}>
            <Image
              src="/landing/founder-cloud.webp"
              alt="A solo founder reclines on a cloud and works on a laptop."
              fill
              sizes="(max-width: 620px) 100vw, (max-width: 1160px) 70vw, 810px"
            />
          </div>
          <Image
            className={styles.logo}
            src="/brand/aikya-logo-dark.svg"
            width={118}
            height={30}
            alt="Aikya"
          />

          <ul className={styles.workflows} aria-label="Example synced workflows">
            <li>
              <span className={styles.workflowLabel}>
                <ReceiptText size={15} aria-hidden="true" />
                Invoices
              </span>
              <span className={styles.status}>Filed</span>
            </li>
            <li>
              <span className={styles.workflowLabel}>
                <Search size={15} aria-hidden="true" />
                Research
              </span>
              <span className={styles.status}>Ready</span>
            </li>
            <li>
              <div className={styles.workflowHeader}>
                <span className={styles.workflowLabel}>
                  <Kanban size={16} aria-hidden="true" />
                  Notion board
                </span>
                <span className={styles.synced}>All synced</span>
              </div>
              <div className={styles.workflowDetails}>
                <span className={styles.workflowLabel}>
                  <Mail size={14} aria-hidden="true" />
                  Emails
                </span>
                <span className={styles.workflowLabel}>
                  <GitPullRequest size={14} aria-hidden="true" />
                  Code alerts
                </span>
              </div>
            </li>
          </ul>

          <a
            className={styles.action}
            href={GITHUB}
            target="_blank"
            rel="noreferrer"
          >
            <LinkIcon link={GITHUB} />
            Clone from GitHub
            <ArrowUpRight size={16} aria-hidden="true" />
          </a>
        </div>
      </div>
    </section>
  );
}
