"use client";

// Somebody wrote a card while you look at the office: the Manager walks to the whiteboard, writes it there and walks
// back. Frames are drawn only until he is home again.
import { useFrame } from "@react-three/fiber";
import { useEffect, useRef, useState } from "react";
import { useBoard } from "@/modules/board/store";
import { Agent, calm, facing } from "./Agent";
import type { AgentLook } from "./agents";
import { boardPose, LENGTH, WRITTEN } from "./boardWalk";
import type { Pose } from "./meeting";

export function Manager({
  look,
  called,
  waved,
  onGreet,
}: {
  look: AgentLook;
  called: number;
  waved: number;
  onGreet: () => boolean;
}) {
  const { unwritten, written } = useBoard();
  const [away, setAway] = useState(false);
  const clock = useRef({ t: 0, last: 0 });
  const pose = useRef<Pose | null>(null);

  useEffect(() => {
    if (away || !unwritten.length) return;
    if (calm()) return written(); // no walking for who asked for less motion
    clock.current = { t: 0, last: performance.now() };
    pose.current = boardPose(0, 0);
    setAway(true);
  }, [away, unwritten, written]);

  // leaving the office on his way there: the card must not stay away from the wall
  useEffect(() => () => written(), [written]);

  // before the agent, which reads the pose
  useFrame(({ camera, invalidate }) => {
    if (!away) return;
    const c = clock.current;
    const now = performance.now();
    // a slow moment in the browser must not make him jump
    c.t += Math.min(0.1, (now - c.last) / 1000);
    c.last = now;
    pose.current = boardPose(c.t, facing(camera));
    if (c.t >= WRITTEN && c.t < LENGTH) written();
    if (c.t >= LENGTH) setAway(false);
    invalidate();
  }, -1);

  return (
    <Agent
      look={look}
      called={called}
      waved={waved}
      onGreet={onGreet}
      pose={away ? () => pose.current : undefined}
    />
  );
}
