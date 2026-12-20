/** Host clock used for every Studio-side timestamp: epoch milliseconds from the monotonic
 *  performance clock, so a wall-clock adjustment in the middle of a recording cannot bend it. */
export const hostNow = (): number => performance.timeOrigin + performance.now();
