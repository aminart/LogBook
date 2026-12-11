import React from "react";
import { dateCourte, IconeCoche, IconeEnvoi, IconeFermer, IconePlus, IconeRecherche, jourSemaine, normaliser } from "./outils";
import { estOuvert, type Journal, type Point, type Projet } from "./types";

type Filtre = "tout" | "decision" | "ouvert";

interface Props {
  projet: Projet;
  journal: Journal;
  selection: string | null;
  message: string | null;
  onFermerMessage: () => void;
  onOuvrir: (id: string) => void;
  onAjouter: () => void;
}

/** Libellé et état d'un point, communs au journal et à la fiche. */
export const descriptionPoint = (p: Point, parId: Map<string, Point>) => {
  const decision = p.type === "decision";
  let note = "";
  if (p.remplace_par) note = `remplacée le ${dateCourte(parId.get(p.remplace_par)?.date ?? p.date)}`;
  else if (p.tranche_par) note = `tranché le ${dateCourte(parId.get(p.tranche_par)?.date ?? p.date)}`;
  else if (p.clos_raison) note = "clos sans décision";
  const genre = decision ? "Décision" : p.tranche_par ? "Point tranché" : p.clos_raison ? "Point clos" : "Point ouvert";
  return { decision, ouvert: estOuvert(p), note, genre };
};

export const JournalVue: React.FC<Props> = ({ projet, journal, selection, message, onFermerMessage, onOuvrir, onAjouter }) => {
  const [recherche, setRecherche] = React.useState("");
  const [filtre, setFiltre] = React.useState<Filtre>("tout");
  const [voirClos, setVoirClos] = React.useState(true);

  React.useEffect(() => { setRecherche(""); setFiltre("tout"); }, [projet.id]);

  const parId = React.useMemo(() => new Map(journal.points.map((p) => [p.id, p])), [journal.points]);
  const q = normaliser(recherche.trim());
  const visibles = journal.points.filter((p) => {
    if (filtre === "decision" && p.type !== "decision") return false;
    if (filtre === "ouvert" && (p.type !== "ouvert" || !estOuvert(p))) return false;
    if (!voirClos && !estOuvert(p)) return false;
    if (q && !normaliser(`${p.texte} ${p.document_titre ?? ""} ${p.extrait}`).includes(q)) return false;
    return true;
  });

  const jours: { date: string; points: Point[] }[] = [];
  for (const p of visibles) {
    const dernier = jours[jours.length - 1];
    if (dernier && dernier.date === p.date) dernier.points.push(p);
    else jours.push({ date: p.date, points: [p] });
  }

  const nbDecisions = journal.points.filter((p) => p.type === "decision" && !p.remplace_par).length;
  const nbOuverts = journal.points.filter((p) => p.type === "ouvert" && estOuvert(p)).length;
  const vide = journal.points.length === 0;

  return (
    <div className="flex flex-col gap-5">
      <div className="nn-page-head">
        <div>
          <h1 className="nn-page-title">Journal de {projet.nom}</h1>
          <p className="nn-page-subtitle">
            {vide ? "Aucun document pour l'instant." : `${nbDecisions} décision${nbDecisions > 1 ? "s" : ""} en vigueur · ${nbOuverts} point${nbOuverts > 1 ? "s" : ""} ouvert${nbOuverts > 1 ? "s" : ""} · ${journal.documents.length} document${journal.documents.length > 1 ? "s" : ""}`}
          </p>
        </div>
        <button type="button" className="nn-btn nn-btn-primary" onClick={onAjouter}><IconePlus /> Ajouter un document</button>
      </div>

      {message && (
        <p role="status" className="m-0 flex items-center gap-2 rounded-md bg-success-soft px-4 py-3 text-sm font-medium text-success-text">
          <IconeCoche taille={17} /> <span className="flex-1">{message}</span>
          <button type="button" className="nn-icon-btn !h-7 !w-7 !text-success-text" aria-label="Masquer le message" onClick={onFermerMessage}>
            <IconeFermer taille={15} />
          </button>
        </p>
      )}

      {vide ? (
        <section className="nn-card flex flex-col items-center gap-3.5 px-8 py-12 text-center">
          <span className="inline-flex h-14 w-14 items-center justify-center rounded-lg bg-accent-soft text-accent"><IconeEnvoi taille={26} /></span>
          <h2 className="m-0 text-[20px] font-bold text-ink">Aucun point dans {projet.nom} pour l'instant</h2>
          <p className="m-0 max-w-[460px] text-[15px] leading-normal text-ink-muted">
            Ajoutez un premier mail ou compte rendu : l'IA y repère les décisions et les points ouverts, vous validez, et le journal commence.
          </p>
          <button type="button" className="nn-btn nn-btn-primary" onClick={onAjouter}><IconeEnvoi /> Ajouter un premier document</button>
        </section>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex min-h-[46px] flex-[1_1_320px] items-center gap-2.5 rounded-md border border-line-strong bg-surface px-3.5 focus-within:border-focus focus-within:shadow-[0_0_0_3px_var(--nn-accent-soft)]">
              <IconeRecherche taille={19} className="text-ink-subtle" />
              <span className="sr-only">Filtrer le journal</span>
              <input type="search" value={recherche} onChange={(e) => setRecherche(e.target.value)}
                placeholder="Filtrer : un mot, un nom, un document…"
                className="min-w-0 flex-1 border-0 bg-transparent text-[15px] text-ink outline-none placeholder:text-ink-subtle" />
            </label>
            <div className="nn-segmented !h-10" role="group" aria-label="Type">
              {(["tout", "decision", "ouvert"] as Filtre[]).map((f) => (
                <button key={f} type="button" aria-pressed={filtre === f} onClick={() => setFiltre(f)}>
                  {f === "tout" ? "Tout" : f === "decision" ? "Décisions" : "Points ouverts"}
                </button>
              ))}
            </div>
            <label className="nn-check min-h-10 items-center">
              <input type="checkbox" checked={voirClos} onChange={() => setVoirClos(!voirClos)} /> <span>Éléments clos</span>
            </label>
          </div>

          {q && (
            <p className="m-0 text-sm text-ink-muted">
              {visibles.length} élément{visibles.length > 1 ? "s" : ""} trouvé{visibles.length > 1 ? "s" : ""} pour « {recherche.trim()} »
            </p>
          )}

          <div className="flex flex-col">
            {jours.map((jour) => (
              <section key={jour.date} className="flex gap-[18px]" aria-label={dateCourte(jour.date)}>
                <div className="flex flex-[0_0_84px] flex-col gap-0.5 pt-4 text-right">
                  <span className="text-[15px] font-bold text-ink">{dateCourte(jour.date)}</span>
                  <span className="text-xs text-ink-subtle">{jourSemaine(jour.date)}</span>
                </div>
                <div className="w-0.5 flex-none bg-line" />
                <ul className="m-0 flex min-w-0 flex-1 list-none flex-col gap-2 p-0 pb-3 pt-2">
                  {jour.points.map((p) => (
                    <li key={p.id}>
                      <LignePoint point={p} parId={parId} choisi={selection === p.id} onOuvrir={() => onOuvrir(p.id)} />
                    </li>
                  ))}
                </ul>
              </section>
            ))}
            {visibles.length === 0 && <p className="m-0 py-6 text-[15px] text-ink-muted">Aucun élément ne correspond à ce filtre.</p>}
          </div>
        </>
      )}
    </div>
  );
};

const LignePoint: React.FC<{ point: Point; parId: Map<string, Point>; choisi: boolean; onOuvrir: () => void }> = ({
  point, parId, choisi, onOuvrir,
}) => {
  const { decision, ouvert, note, genre } = descriptionPoint(point, parId);
  const pastille = !ouvert ? "border-line-strong" : decision ? "border-accent" : "border-warning";
  return (
    <button type="button" onClick={onOuvrir} aria-current={choisi ? "true" : undefined}
      className={`-ml-[27px] flex w-[calc(100%+27px)] items-start gap-3 rounded-md border px-4 py-[13px] text-left transition-colors hover:border-line-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus ${choisi ? "border-accent bg-accent-soft" : "border-line bg-surface"}`}>
      {!decision && !ouvert ? (
        <span className="mt-0.5 inline-flex h-4 w-4 flex-none items-center justify-center rounded-full bg-surface-3 text-success">
          <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12l5 5 9-10" /></svg>
        </span>
      ) : (
        <span className={`mt-[3px] h-3.5 w-3.5 flex-none rounded-full border-[3px] bg-surface ${pastille}`} />
      )}
      <span className="flex min-w-0 flex-1 flex-col gap-1">
        <span className={`text-[15px] font-medium leading-snug ${ouvert ? "text-ink" : "text-ink-subtle"} ${point.remplace_par ? "line-through" : ""}`}>
          {point.texte}
        </span>
        <span className="text-[13px] text-ink-muted">
          {genre} · {point.document_titre ?? "Note ajoutée à la main"}{note && ` · ${note}`}
        </span>
      </span>
    </button>
  );
};
