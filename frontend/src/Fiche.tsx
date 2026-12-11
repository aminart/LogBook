import React from "react";
import { api } from "./api";
import { descriptionPoint } from "./Journal";
import {
  aujourdhui, dateCourte, dateLongue, Erreur, IconeCoche, IconeCrayon, IconeFermer, IconeOuvrir, IconePoubelle, Modale,
} from "./outils";
import type { DocumentComplet, Journal, Point } from "./types";

interface Props {
  point: Point;
  journal: Journal;
  onFermer: () => void;
  onOuvrir: (id: string) => void;
  onModifie: (message?: string, ouvrir?: string) => Promise<void>;
}

type Formulaire = null | "modifier" | "trancher" | "clore" | "supprimer";

export const Fiche: React.FC<Props> = ({ point, journal, onFermer, onOuvrir, onModifie }) => {
  const [formulaire, setFormulaire] = React.useState<Formulaire>(null);
  const [erreur, setErreur] = React.useState<string | null>(null);
  const [occupe, setOccupe] = React.useState(false);
  const [document, setDocument] = React.useState<DocumentComplet | null>(null);

  const parId = React.useMemo(() => new Map(journal.points.map((p) => [p.id, p])), [journal.points]);
  const { decision, ouvert } = descriptionPoint(point, parId);

  const executer = async <T,>(action: () => Promise<T>, message?: string, ouvrir?: (resultat: T) => string) => {
    setOccupe(true);
    setErreur(null);
    try {
      const resultat = await action();
      setFormulaire(null);
      await onModifie(message, ouvrir?.(resultat));
    } catch (e) {
      setErreur(e instanceof Error ? e.message : String(e));
    } finally {
      setOccupe(false);
    }
  };

  const ouvrirDocument = async () => {
    if (!point.document_id) return;
    try { setDocument(await api.document(point.document_id)); } catch (e) { setErreur(e instanceof Error ? e.message : String(e)); }
  };

  let statut: { texte: string; classe: string };
  if (decision) statut = point.remplace_par ? { texte: "Remplacée", classe: "" } : { texte: "En vigueur", classe: "nn-chip-success" };
  else if (point.tranche_par) statut = { texte: "Tranché", classe: "nn-chip-success" };
  else if (point.clos_raison) statut = { texte: "Clos sans décision", classe: "" };
  else statut = { texte: "À trancher", classe: "nn-chip-warning" };

  const relations: { label: string; id?: string; texte: string }[] = [];
  const lien = (label: string, id: string | null) => {
    const cible = id ? parId.get(id) : undefined;
    if (cible) relations.push({ label, id: cible.id, texte: `${cible.texte} (${dateCourte(cible.date)})` });
  };
  lien("Remplacée par", point.remplace_par);
  lien("Remplace", point.remplace);
  lien("Tranché par la décision", point.tranche_par);
  lien("Tranche le point", point.tranche);
  if (point.clos_raison) relations.push({ label: `Clos sans décision le ${dateCourte(point.clos_le ?? point.date)}`, texte: point.clos_raison });

  return (
    <div className="flex flex-col gap-[18px]">
      <div className="flex items-center gap-2">
        <span className={`nn-chip ${decision ? "!bg-accent-soft !text-accent-ink" : "nn-chip-warning"}`}>{decision ? "Décision" : "Point ouvert"}</span>
        <span className={`nn-chip ${statut.classe}`}>{statut.texte}</span>
        <span className="flex-1" />
        <button type="button" className="nn-icon-btn" aria-label="Modifier le texte" onClick={() => setFormulaire("modifier")}><IconeCrayon taille={17} /></button>
        <button type="button" className="nn-icon-btn" aria-label="Supprimer ce point" onClick={() => setFormulaire("supprimer")}><IconePoubelle taille={17} /></button>
        <button type="button" className="nn-icon-btn" aria-label="Fermer la fiche" onClick={onFermer}><IconeFermer /></button>
      </div>

      {formulaire === "modifier" ? (
        <Modification texteInitial={point.texte} occupe={occupe} onAnnuler={() => setFormulaire(null)}
          onValider={(t) => executer(() => api.modifierPoint(point.id, t))} />
      ) : (
        <h2 className={`m-0 text-[22px] font-bold leading-snug text-ink ${point.remplace_par ? "line-through" : ""}`}>{point.texte}</h2>
      )}
      <p className="m-0 text-sm text-ink-muted">
        {dateLongue(point.date)} · {point.document_titre ?? "Note ajoutée à la main"}
      </p>

      {relations.map((r) => (
        <div key={r.label} className="flex flex-col gap-1 rounded-md border border-line bg-surface-2 px-3.5 py-3 text-sm text-ink-body">
          <span className="text-xs font-medium uppercase tracking-[0.06em] text-ink-subtle">{r.label}</span>
          {r.id ? (
            <button type="button" className="text-left text-accent hover:underline" onClick={() => onOuvrir(r.id!)}>{r.texte}</button>
          ) : <span>{r.texte}</span>}
        </div>
      ))}

      {point.extrait && (
        <section className="flex flex-col gap-2.5">
          <span className="text-xs font-medium uppercase tracking-[0.06em] text-ink-subtle">{point.document_id ? "Dans le document" : "Contexte"}</span>
          <blockquote className="m-0 rounded-md border border-line bg-surface-2 px-[18px] py-4 text-sm leading-relaxed text-ink-body">
            <mark className="rounded-sm bg-ia-soft px-0.5 text-ink [box-decoration-break:clone]">{point.extrait}</mark>
          </blockquote>
        </section>
      )}

      {erreur && <Erreur>{erreur}</Erreur>}

      {formulaire === "supprimer" && (
        <div className="flex flex-col gap-3 rounded-lg border border-danger bg-danger-soft p-4">
          <p className="m-0 text-sm text-danger-text">
            Supprimer ce point du journal ? {point.remplace || point.tranche ? "Ce qu'il avait remplacé ou tranché redeviendra en vigueur." : ""}
          </p>
          <div className="flex justify-end gap-2">
            <button type="button" className="nn-btn nn-btn-secondary" onClick={() => setFormulaire(null)}>Annuler</button>
            <button type="button" className="nn-btn nn-btn-primary !bg-danger" disabled={occupe}
              onClick={() => executer(async () => { await api.supprimer(point.id); onFermer(); }, "Point supprimé.")}>
              Supprimer
            </button>
          </div>
        </div>
      )}

      {formulaire === null && (
        <div className="flex flex-wrap items-center gap-2">
          {point.document_id && (
            <button type="button" className="nn-btn nn-btn-soft" onClick={ouvrirDocument}><IconeOuvrir taille={16} /> Ouvrir le document</button>
          )}
          {!decision && ouvert && (
            <>
              <button type="button" className="nn-btn nn-btn-primary" onClick={() => setFormulaire("trancher")}><IconeCoche taille={16} /> Trancher ce point</button>
              <button type="button" className="px-1 py-2 text-sm text-accent hover:underline" onClick={() => setFormulaire("clore")}>Clore sans décision</button>
            </>
          )}
          {point.clos_raison && (
            <button type="button" className="nn-btn nn-btn-secondary" disabled={occupe}
              onClick={() => executer(() => api.rouvrir(point.id), "Point rouvert.")}>Rouvrir ce point</button>
          )}
        </div>
      )}

      {formulaire === "trancher" && (
        <Trancher journal={journal} occupe={occupe} onAnnuler={() => setFormulaire(null)}
          onValider={(demande) => executer(() => api.trancher(point.id, demande),
            "Point tranché : la décision est ajoutée au journal.", (r) => r.decision_id)} />
      )}

      {formulaire === "clore" && (
        <Clore occupe={occupe} onAnnuler={() => setFormulaire(null)}
          onValider={(raison) => executer(() => api.clore(point.id, raison), "Point clos sans décision.")} />
      )}

      {document && <VueDocument document={document} extrait={point.extrait} onFermer={() => setDocument(null)} />}
    </div>
  );
};

const Modification: React.FC<{ texteInitial: string; occupe: boolean; onAnnuler: () => void; onValider: (t: string) => void }> = ({
  texteInitial, occupe, onAnnuler, onValider,
}) => {
  const [texte, setTexte] = React.useState(texteInitial);
  return (
    <form className="flex flex-col gap-2" onSubmit={(e) => { e.preventDefault(); onValider(texte); }}>
      <label className="sr-only" htmlFor="texte-point">Texte du point</label>
      <textarea id="texte-point" className="nn-input min-h-[88px] py-2.5 text-[16px] font-medium leading-snug" value={texte}
        onChange={(e) => setTexte(e.target.value)} autoFocus />
      <div className="flex justify-end gap-2">
        <button type="button" className="nn-btn nn-btn-secondary" onClick={onAnnuler}>Annuler</button>
        <button type="submit" className="nn-btn nn-btn-primary" disabled={occupe || !texte.trim()}>Enregistrer</button>
      </div>
    </form>
  );
};

const SANS_DOCUMENT = "";

const Trancher: React.FC<{
  journal: Journal; occupe: boolean; onAnnuler: () => void;
  onValider: (d: { texte: string; date: string; document_id: string | null; contexte: string }) => void;
}> = ({ journal, occupe, onAnnuler, onValider }) => {
  const [texte, setTexte] = React.useState("");
  const [source, setSource] = React.useState(SANS_DOCUMENT);
  const [contexte, setContexte] = React.useState("");
  const [date, setDate] = React.useState(aujourdhui());
  return (
    <form className="flex flex-col gap-3.5 rounded-lg border border-accent bg-accent-softer p-[18px]"
      onSubmit={(e) => { e.preventDefault(); onValider({ texte, date, document_id: source || null, contexte }); }}>
      <h3 className="m-0 text-base font-bold text-ink">Trancher ce point</h3>
      <label className="flex flex-col gap-1.5 text-sm font-medium text-ink">
        Qu'a-t-on décidé ?
        <textarea className="nn-input min-h-[84px] py-2.5" value={texte} onChange={(e) => setTexte(e.target.value)} autoFocus
          placeholder="La décision, en une phrase." />
      </label>
      <label className="flex flex-col gap-1.5 text-sm font-medium text-ink">
        Source
        <select className="nn-input min-h-10" value={source} onChange={(e) => setSource(e.target.value)}>
          <option value={SANS_DOCUMENT}>Sans document (décision à l'oral, note…)</option>
          {journal.documents.map((d) => <option key={d.id} value={d.id}>{d.titre} · {dateCourte(d.date)}</option>)}
        </select>
      </label>
      <label className="flex flex-col gap-1.5 text-sm font-medium text-ink">
        <span>{source ? "Passage du document" : "Contexte"} <span className="font-normal text-ink-subtle">(facultatif)</span></span>
        <input className="nn-input" value={contexte} onChange={(e) => setContexte(e.target.value)}
          placeholder={source ? "La phrase du document qui le dit" : "Ex. : décidé à l'oral avec la DSI"} />
      </label>
      <label className="flex max-w-[200px] flex-col gap-1.5 text-sm font-medium text-ink">
        Date
        <input className="nn-input" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
      </label>
      <div className="flex justify-end gap-2">
        <button type="button" className="nn-btn nn-btn-secondary" onClick={onAnnuler}>Annuler</button>
        <button type="submit" className="nn-btn nn-btn-primary" disabled={occupe || !texte.trim()}>Enregistrer la décision</button>
      </div>
    </form>
  );
};

const Clore: React.FC<{ occupe: boolean; onAnnuler: () => void; onValider: (raison: string) => void }> = ({ occupe, onAnnuler, onValider }) => {
  const [raison, setRaison] = React.useState("");
  return (
    <form className="flex flex-col gap-3.5 rounded-lg border border-line-strong bg-surface-2 p-[18px]"
      onSubmit={(e) => { e.preventDefault(); onValider(raison); }}>
      <h3 className="m-0 text-base font-bold text-ink">Clore sans décision</h3>
      <label className="flex flex-col gap-1.5 text-sm font-medium text-ink">
        Pourquoi ce point n'est plus d'actualité ?
        <input className="nn-input" value={raison} onChange={(e) => setRaison(e.target.value)} autoFocus />
      </label>
      <div className="flex justify-end gap-2">
        <button type="button" className="nn-btn nn-btn-secondary" onClick={onAnnuler}>Annuler</button>
        <button type="submit" className="nn-btn nn-btn-primary" disabled={occupe || !raison.trim()}>Clore le point</button>
      </div>
    </form>
  );
};

/** Texte complet du document, le passage du point surligné quand il s'y trouve mot pour mot. */
const VueDocument: React.FC<{ document: DocumentComplet; extrait: string; onFermer: () => void }> = ({ document, extrait, onFermer }) => {
  const repere = React.useRef<HTMLElement>(null);
  // Le passage a pu être recopié avec des espaces ou retours à la ligne différents : on le cherche mot à mot
  const trouve = React.useMemo(() => {
    const mots = extrait.trim().split(/\s+/).filter(Boolean).map((m) => m.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    if (!mots.length) return null;
    return new RegExp(mots.join("\\s+"), "i").exec(document.texte);
  }, [document.texte, extrait]);
  const position = trouve ? trouve.index : -1;
  const longueur = trouve ? trouve[0].length : 0;
  React.useEffect(() => { repere.current?.scrollIntoView({ block: "center" }); }, []);
  return (
    <Modale titre={document.titre} onFermer={onFermer} large>
      <p className="m-0 text-sm text-ink-muted">{dateLongue(document.date)}{document.nom_fichier && ` · ${document.nom_fichier}`}</p>
      <div className="max-h-[60vh] overflow-y-auto whitespace-pre-wrap rounded-md border border-line bg-surface-2 px-5 py-4 text-sm leading-relaxed text-ink-body">
        {position >= 0 ? (
          <>
            {document.texte.slice(0, position)}
            <mark ref={repere} className="rounded-sm bg-ia-soft px-0.5 text-ink [box-decoration-break:clone]">{document.texte.slice(position, position + longueur)}</mark>
            {document.texte.slice(position + longueur)}
          </>
        ) : document.texte}
      </div>
    </Modale>
  );
};
