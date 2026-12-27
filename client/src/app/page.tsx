import { Funnel_Display } from "next/font/google";
import CTA from "@/modules/landing/CTA";
import Footer from "@/modules/landing/Footer";
import Hero from "@/modules/landing/Hero";

const display = Funnel_Display({
  variable: "--font-landing",
  subsets: ["latin"],
});

export default function Page() {
  return (
    <div className={display.variable}>
      <Hero />
      <CTA />
      <Footer />
    </div>
  );
}
