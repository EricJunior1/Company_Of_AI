// The seven agents in the "Why AIKYA?" section. Their pictures come from infra/blender/agent_portraits.py.
import type { Name } from "./cast";

type Member = {
  id: Name;
  role: string;
  slogan: string;
  /** dark at the top, where the white words are, to light at the bottom, behind the agent */
  gradient: string;
  /** how far the picture sits below the edge while the card is closed, so that only the head and eyes show */
  peek: string;
  /** where the face is in the picture, from left to right: the middle of the closed card */
  face: string;
};

export const TEAM: Member[] = [
  {
    id: "rox",
    role: "Manager",
    slogan: "Turns your midnight thoughts into Monday morning priorities.",
    gradient: "#0d2a86, #3f78ee 42%, #c4dcff 88%",
    peek: "38%",
    face: "57%",
  },
  {
    id: "riya",
    role: "Product Manager",
    slogan: "Falls in love with the problem. Questions everything else.",
    gradient: "#40207f, #8f66dd 42%, #e9ddff 88%",
    peek: "20%",
    face: "54%",
  },
  {
    id: "karan",
    role: "Researcher",
    slogan: "Finds and researches competitors, and whatever else you need.",
    gradient: "#24500f, #71a838 42%, #e2f3c0 88%",
    peek: "20%",
    face: "45%",
  },
  {
    id: "sara",
    role: "GTM",
    slogan:
      "Finds the people who have been waiting for what you\u2019re building.",
    gradient: "#8c2a06, #ee7434 42%, #ffdcc0 88%",
    peek: "22%",
    face: "47%",
  },
  {
    id: "dev",
    role: "SRE",
    slogan:
      "Thinks about what could go wrong while everyone celebrates what went right.",
    gradient: "#7d4a00, #e3a21a 42%, #fff0b8 88%",
    peek: "26%",
    face: "44%",
  },
  {
    id: "maya",
    role: "Customer Success",
    slogan: "Hears the frustration behind the politely worded email.",
    gradient: "#87204d, #e8668f 42%, #ffdbe6 88%",
    peek: "32%",
    face: "50%",
  },
  {
    id: "simran",
    role: "Finance & RevOps",
    slogan: "Brings a calculator to every ambitious conversation.",
    gradient: "#074a4d, #2ea39d 42%, #c9f3ee 88%",
    peek: "36%",
    face: "51%",
  },
];
