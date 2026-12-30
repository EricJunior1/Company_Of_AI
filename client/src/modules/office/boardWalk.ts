// The Manager's way to the whiteboard and back, and where he is at each moment of it.
// Only maths: Manager.tsx runs the clock, Agent.tsx draws. Must match infra/blender/build_office.py.
import { CatmullRomCurve3, Vector3 } from "three";
import type { Pose } from "./meeting.ts";

const SPEED = 2.2; // metres a second
const STEP = 0.42; // metres
const TURN = 0.3; // seconds to turn around
export const WRITING = 1.8; // seconds at the board

/** From his place, through the door in the glass, to the right end of the whiteboard, where he hides none of it. */
const WAY: [number, number][] = [
  [7.55, -1.9],
  [6.2, -1.78],
  [5.2, -1.86], // the door: posts at -1.44 and -2.28
  [3.9, -2.3],
  [2.2, -3.1],
  [1.25, -3.95],
];
const curve = new CatmullRomCurve3(
  WAY.map(([x, z]) => new Vector3(x, 0, z)),
  false,
  "centripetal",
);
const metres = curve.getLength();
const WALK = metres / SPEED;
const AT_BOARD = -Math.PI + 0.45; // his back to us, turned a little towards what he writes

/** When the card is on the wall: he has written most of it. */
export const WRITTEN = WALK + TURN + WRITING * 0.7;
export const LENGTH = 2 * WALK + WRITING + 3 * TURN;

const within = (t: number) => Math.min(1, Math.max(0, t));
const smooth = (t: number) => t * t * (3 - 2 * t);
/** From one direction to another, the short way round. */
const between = (a: number, b: number, k: number) =>
  a + Math.atan2(Math.sin(b - a), Math.cos(b - a)) * k;

const [spot, ahead] = [new Vector3(), new Vector3()];
const still = [
  { ahead: 0, up: 0 },
  { ahead: 0, up: 0 },
];

/** Where he is `t` seconds after he set off. `home`: how he stands at his place, facing you. */
export function boardPose(t: number, home: number): Pose {
  const back = t - (WALK + TURN + WRITING); // seconds since he turned away from the board
  const leaving = back > 0;
  const walked = leaving ? 1 - within((back - TURN) / WALK) : within(t / WALK);
  curve.getPointAt(walked, spot);
  curve.getTangentAt(walked, ahead);
  const way = leaving ? -1 : 1;
  const walking = Math.atan2(ahead.x * way, ahead.z * way);

  const moving = walked > 0 && walked < 1;
  let turn = walking;
  if (!leaving) {
    turn = between(home, turn, smooth(within(t / TURN)));
    turn = between(turn, AT_BOARD, smooth(within((t - WALK) / TURN)));
  } else {
    turn = between(AT_BOARD, turn, smooth(within(back / TURN)));
    turn = between(turn, home, smooth(within((back - TURN - WALK) / TURN)));
  }
  const step = ((walked * metres) / STEP) * Math.PI * way;
  const foot = (phase: number) => ({
    ahead: Math.sin(phase) * 0.15,
    up: Math.max(0, Math.cos(phase)) * 0.1,
  });
  const writing = t - WALK - TURN;
  const reach =
    smooth(within(writing / TURN)) * smooth(within((WRITING - writing) / TURN));
  return {
    x: spot.x,
    y: moving ? Math.abs(Math.sin(step)) * 0.04 : 0,
    z: spot.z,
    turn,
    sway: moving ? Math.sin(step) * 0.07 : 0,
    feet: moving ? [foot(step), foot(step + Math.PI)] : still,
    writing: reach && { reach, stroke: writing * 9 },
  };
}
