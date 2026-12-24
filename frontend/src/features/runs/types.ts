/** What the writers of the deck do now. */
export interface Run {
  /** Writers that run or wait for their turn. 0: none. */
  running: number;
  /** One entry for each slide of the plan. `html` is null until the slide is written. */
  slides: { slide_id: string; html: string | null }[];
}
