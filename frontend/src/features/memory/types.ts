export interface KnowledgeItem {
  id: string;
  text: string;
  source: string;
}

/** The standing directives and the stored facts of a project. */
export interface Memory {
  directives: string[];
  knowledge: KnowledgeItem[];
}
