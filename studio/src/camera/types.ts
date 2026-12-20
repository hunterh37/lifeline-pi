import type { ObfuscationMode } from "./obfuscate";

export interface CameraInfo {
  width: number;
  height: number;
  mode: ObfuscationMode;
  grid_cols: number;
  pose_model: string;
  pose_delegate: string | null;
  /** "capture": frame time is the camera's capture time; "callback": time the frame reached the page. */
  time_source: "capture" | "callback";
}
