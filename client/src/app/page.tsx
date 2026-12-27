import { Funnel_Display } from "next/font/google";
import CTA from "@/modules/landing/CTA";
import Features from "@/modules/landing/Features";
import Footer from "@/modules/landing/Footer";
import Hero from "@/modules/landing/Hero";
import Why from "@/modules/landing/Why";

const display = Funnel_Display({
  variable: "--font-landing",
  subsets: ["latin"],
});

export default function Page() {
  return (
    <div className={display.variable}>
      <Hero />
      <Why />
      <Features />
      <CTA />
      <Footer />
    </div>
  );
}
