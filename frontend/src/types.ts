export type TypePoint = "decision" | "ouvert";
export type TypeDocument = "mail" | "compte-rendu" | "document" | "texte";

export interface Projet {
  id: string;
  nom: string;
  cree_le: string;
  nb_points: number;
  nb_documents: number;
  derniere_activite: string;
}

export interface Point {
  id: string;
  projet_id: string;
  document_id: string | null;
  document_titre: string | null;
  document_type: TypeDocument | null;
  type: TypePoint;
  texte: string;
  date: string;
  extrait: string;
  remplace: string | null;
  remplace_par: string | null;
  tranche: string | null;
  tranche_par: string | null;
  clos_raison: string | null;
  clos_le: string | null;
  cree_le: string;
}

export interface DocumentResume {
  id: string;
  titre: string;
  type: TypeDocument;
  date: string;
  nom_fichier: string;
}

export interface DocumentComplet extends DocumentResume {
  texte: string;
}

export interface Journal {
  projet: { id: string; nom: string };
  points: Point[];
  documents: DocumentResume[];
}

export interface Brouillon {
  titre: string;
  type: TypeDocument;
  date: string | null;
  texte: string;
  nom_fichier: string;
}

export interface LienPropose {
  type: "remplace" | "tranche";
  cible: string;
  texte: string;
  date: string;
}

export interface Proposition {
  type: TypePoint;
  texte: string;
  extrait: string;
  lien: LienPropose | null;
}

export interface Analyse {
  document: Brouillon;
  propositions: Proposition[];
  erreur_ia: string | null;
  tronque: boolean;
}

export interface EtatIA {
  configure: boolean;
  source?: "studiodock" | "env";
  connexion?: string;
  modele?: string;
}

/** Elément du journal encore en vigueur : décision non remplacée, point ni tranché ni clos. */
export const estOuvert = (p: Point): boolean => !p.remplace_par && !p.tranche_par && !p.clos_raison;
