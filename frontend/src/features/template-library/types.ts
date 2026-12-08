export interface SlideTemplate {
  id: string;
  kind: string;
  family: string;
  title: string;
  description: string;
}

export interface TemplatePage {
  items: SlideTemplate[];
  total: number;
}

export interface NewSlide {
  templateId: string;
  /** Id of the slide that the new slide follows, or null for the end of the deck. */
  afterId: string | null;
  baseRevision: number;
}

export interface SlideCreated {
  revision: number;
  slide_id: string;
}
