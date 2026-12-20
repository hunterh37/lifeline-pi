// Label set for recording sessions. Three groups:
//   activity     device worn, ordinary movement (includes fall look-alikes such as sitting down fast)
//   fall         device worn, the person falls
//   device_only  device NOT on a falling person: it is dropped, thrown or handled
// device_only is kept as its own group on purpose: a dropped pendant produces a free-fall and an
// impact just like a fall does, and the model has to learn the difference.

export type LabelGroup = "activity" | "fall" | "device_only";

export interface LabelDef {
  id: string;
  name: string;
  group: LabelGroup;
  /** Keyboard shortcut while recording. */
  key: string;
  /** Training target this label maps to for a binary fall detector. */
  target: "fall" | "not_fall";
  /** Is the device on the body during this label? */
  worn: boolean;
  hint: string;
}

export const LABEL_SET_VERSION = 1;

export const LABELS: LabelDef[] = [
  { id: "stand", name: "Stand", group: "activity", key: "1", target: "not_fall", worn: true, hint: "Standing still" },
  { id: "walk", name: "Walk", group: "activity", key: "2", target: "not_fall", worn: true, hint: "Walking on level ground" },
  { id: "stairs", name: "Stairs", group: "activity", key: "3", target: "not_fall", worn: true, hint: "Going up or down stairs" },
  { id: "sit_down", name: "Sit down", group: "activity", key: "4", target: "not_fall", worn: true, hint: "Sitting down, including dropping into a chair" },
  { id: "sit", name: "Sit", group: "activity", key: "5", target: "not_fall", worn: true, hint: "Seated" },
  { id: "lie_down", name: "Lie down", group: "activity", key: "6", target: "not_fall", worn: true, hint: "Lying down on purpose (bed, sofa, floor)" },
  { id: "lie", name: "Lie", group: "activity", key: "7", target: "not_fall", worn: true, hint: "Lying still" },
  { id: "bend", name: "Bend", group: "activity", key: "8", target: "not_fall", worn: true, hint: "Bending down or picking something up" },
  { id: "jump", name: "Jump", group: "activity", key: "9", target: "not_fall", worn: true, hint: "Jumping or hopping" },
  { id: "fall_forward", name: "Fall forward", group: "fall", key: "q", target: "fall", worn: true, hint: "Trip, landing on the front" },
  { id: "fall_backward", name: "Fall backward", group: "fall", key: "w", target: "fall", worn: true, hint: "Slip, landing on the back or seat" },
  { id: "fall_side", name: "Fall sideways", group: "fall", key: "e", target: "fall", worn: true, hint: "Landing on the left or right side" },
  { id: "fall_slump", name: "Slump", group: "fall", key: "r", target: "fall", worn: true, hint: "Slow collapse, e.g. sliding down a wall or off a chair" },
  { id: "device_drop", name: "Device dropped", group: "device_only", key: "a", target: "not_fall", worn: false, hint: "Device falls to the floor on its own" },
  { id: "device_throw", name: "Device thrown", group: "device_only", key: "s", target: "not_fall", worn: false, hint: "Device tossed onto a table, bed or floor" },
  { id: "device_handling", name: "Put on / take off", group: "device_only", key: "d", target: "not_fall", worn: false, hint: "Device handled: put on, taken off, pocketed" },
];

export const GROUP_NAME: Record<LabelGroup, string> = {
  activity: "Activities (device worn)",
  fall: "Falls (device worn)",
  device_only: "Device only (not a person falling)",
};

export const labelById = (id: string): LabelDef | undefined => LABELS.find((l) => l.id === id);
export const labelByKey = (key: string): LabelDef | undefined => LABELS.find((l) => l.key === key.toLowerCase());
