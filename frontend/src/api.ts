import type { Analyse, DocumentComplet, EtatIA, Journal, Projet, Proposition, TypePoint, Brouillon } from "./types";

async function appel<T>(adresse: string, options: RequestInit = {}): Promise<T> {
  let reponse: Response;
  try {
    reponse = await fetch(adresse, options);
  } catch {
    throw new Error("LogBook ne répond plus. Relancez l'app.");
  }
  const donnees = await reponse.json().catch(() => null);
  if (!reponse.ok) {
    const detail = donnees && typeof donnees.detail === "string" ? donnees.detail : null;
    throw new Error(detail ?? "L'opération a échoué.");
  }
  return donnees as T;
}

const json = (methode: string, corps: unknown): RequestInit => ({
  method: methode,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(corps),
});

export interface PointAEnregistrer {
  type: TypePoint;
  texte: string;
  extrait: string;
  lien: { type: "remplace" | "tranche"; cible: string } | null;
}

export const api = {
  sante: () => appel<{ name: string; version: string }>("/health"),
  ia: () => appel<EtatIA>("/api/ia"),
  projets: () => appel<Projet[]>("/api/projets"),
  creerProjet: (nom: string) => appel<Projet>("/api/projets", json("POST", { nom })),
  renommerProjet: (id: string, nom: string) => appel<Projet>(`/api/projets/${id}`, json("PATCH", { nom })),
  journal: (id: string) => appel<Journal>(`/api/projets/${id}/journal`),
  document: (id: string) => appel<DocumentComplet>(`/api/documents/${id}`),

  analyser: (projetId: string, source: { fichier?: File; texte?: string }, avecIa: boolean) => {
    const donnees = new FormData();
    if (source.fichier) donnees.append("fichier", source.fichier);
    if (source.texte) donnees.append("texte", source.texte);
    donnees.append("avec_ia", avecIa ? "true" : "false");
    return appel<Analyse>(`/api/projets/${projetId}/analyser`, { method: "POST", body: donnees });
  },
  enregistrer: (projetId: string, document: Brouillon, points: PointAEnregistrer[]) =>
    appel<{ document_id: string; points: string[]; liens: number }>(
      `/api/projets/${projetId}/documents`, json("POST", { ...document, points }),
    ),

  modifierPoint: (id: string, texte: string) => appel(`/api/points/${id}`, json("PATCH", { texte })),
  trancher: (id: string, demande: { texte: string; date: string; document_id: string | null; contexte: string }) =>
    appel<{ decision_id: string }>(`/api/points/${id}/trancher`, json("POST", demande)),
  clore: (id: string, raison: string) => appel(`/api/points/${id}/clore`, json("POST", { raison })),
  rouvrir: (id: string) => appel(`/api/points/${id}/rouvrir`, { method: "POST" }),
  supprimer: (id: string) => appel(`/api/points/${id}`, { method: "DELETE" }),
};

export type { Proposition };
