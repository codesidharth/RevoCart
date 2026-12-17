import { create } from "zustand";

/**
 * The 3D device reacts to what the user is doing. Any page can drive it:
 *
 *   import { useScene } from "@/components/three/sceneStore";
 *   useScene.getState().setMood("success");
 *
 * idle    - waiting (locked screen, slow turntable)
 * focus   - user is typing in a form
 * otp     - waiting for the 6-digit code
 * success - verified / logged in (device spins a full turn and shows a check)
 * error   - wrong password / wrong code (device shakes, red cross)
 * pending - KYC under review (spinner)
 */
export type Mood = "idle" | "focus" | "otp" | "success" | "error" | "pending";

interface SceneState {
  mood: Mood;
  /** Increments on every setMood call, so repeating the same mood (two wrong passwords) re-triggers the animation. */
  pulse: number;
  /** performance.now()/1000 when the mood last changed */
  changedAt: number;
  setMood: (mood: Mood) => void;
}

export const useScene = create<SceneState>((set) => ({
  mood: "idle",
  pulse: 0,
  changedAt: 0,
  setMood: (mood) => set((s) => ({ mood, pulse: s.pulse + 1, changedAt: performance.now() / 1000 })),
}));
