import React from "react";
import { api, type PointAEnregistrer } from "./api";
import { dateCourte, Erreur, IconeAlerte, IconeDocument, IconeEnvoi, IconeFermer, IconeIA, IconePlus, Sablier } from "./outils";
import type { Analyse, Brouillon, EtatIA, LienPropose, Projet, TypePoint } from "./types";

const NOUVEAU = "__nouveau";
const FORMATS = ".msg,.eml,.pdf,.docx,.md,.markdown,.txt";

interface Props {
  projets: Projet[];
  projetId: string;
  ia: EtatIA | null;
  onNouveauProjet: () => void;
  onFermer: () => void;
  onEnregistre: (projetId: string, message: string) => void;
}

interface Ligne {
  cle: number;
  garder: boolean;
  type: TypePoint;
  texte: string;
  extrait: string;
  lien: LienPropose | null;
  garderLien: boolean;
}

type Etape = { nom: "saisie" } | { nom: "analyse"; source: string } | { nom: "revue"; analyse: Analyse };

let compteur = 0;

export const Ajout: React.FC<Props> = ({ projets, projetId, ia, onNouveauProjet, onFermer, onEnregistre }) => {
  const [cible, setCible] = React.useState(projetId);
  const [etape, setEtape] = React.useState<Etape>({ nom: "saisie" });
  const [erreur, setErreur] = React.useState<string | null>(null);

  React.useEffect(() => { setCible(projetId); }, [projetId]);

  const analyser = async (source: { fichier?: File; texte?: string }) => {
    setErreur(null);
    setEtape({ nom: "analyse", source: source.fichier?.name ?? "Texte collé" });
    try {
      const analyse = await api.analyser(cible, source, ia?.configure ?? false);
      setEtape({ nom: "revue", analyse });
    } catch (e) {
      setErreur(e instanceof Error ? e.message : String(e));
      setEtape({ nom: "saisie" });
    }
  };

  return (
    <div className="flex flex-col gap-[18px]">
      <div className="flex items-center gap-2">
        <h2 className="m-0 flex-1 text-[20px] font-bold text-ink">Ajouter un document</h2>
        <button type="button" className="nn-icon-btn" aria-label="Fermer" onClick={onFermer}><IconeFermer /></button>
      </div>

      <label className="flex items-center gap-2.5 text-sm text-ink-muted">
        Ranger dans
        <select className="nn-input !w-auto min-h-[38px] max-w-[280px] font-medium" value={cible}
          disabled={etape.nom === "analyse"}
          onChange={(e) => (e.target.value === NOUVEAU ? onNouveauProjet() : setCible(e.target.value))}>
          {projets.map((p) => <option key={p.id} value={p.id}>{p.nom}</option>)}
          <option value={NOUVEAU}>+ Nouveau projet…</option>
        </select>
      </label>

      {erreur && <Erreur>{erreur}</Erreur>}

      {etape.nom === "saisie" && <Saisie ia={ia} onAnalyser={analyser} />}

      {etape.nom === "analyse" && (
        <div role="status" className="flex items-center gap-3 rounded-lg border border-line bg-surface-2 px-5 py-6 text-sm text-ink-body">
          <Sablier />
          <span>{ia?.configure ? "L'IA lit" : "Lecture de"} « {etape.source} »… {ia?.configure && "Cela peut prendre une minute."}</span>
        </div>
      )}

      {etape.nom === "revue" && (
        <Revue key={etape.analyse.document.texte.length} analyse={etape.analyse} cibleId={cible} ia={ia}
          onRecommencer={() => setEtape({ nom: "saisie" })} onAnnuler={onFermer}
          onEnregistre={(message) => onEnregistre(cible, message)} />
      )}
    </div>
  );
};

const Saisie: React.FC<{ ia: EtatIA | null; onAnalyser: (s: { fichier?: File; texte?: string }) => void }> = ({ ia, onAnalyser }) => {
  const [survol, setSurvol] = React.useState(false);
  const [coller, setColler] = React.useState(false);
  const [texte, setTexte] = React.useState("");
  const champ = React.useRef<HTMLInputElement>(null);

  const deposer = (e: React.DragEvent) => {
    e.preventDefault();
    setSurvol(false);
    const fichier = e.dataTransfer.files[0];
    if (fichier) onAnalyser({ fichier });
  };

  return (
    <>
      {ia && !ia.configure && (
        <p className="m-0 flex items-start gap-2 rounded-md border border-warning-line bg-warning-soft px-4 py-3 text-sm text-warning-text">
          <IconeAlerte taille={16} className="mt-0.5" />
          <span>Aucun modèle d'IA n'est réglé : le document sera lu, et vous ajouterez les points à la main. Réglez un modèle
            dans Studio Dock, Réglages › Modèles d'IA.</span>
        </p>
      )}
      {!coller ? (
        <div onDragOver={(e) => { e.preventDefault(); setSurvol(true); }} onDragLeave={() => setSurvol(false)} onDrop={deposer}
          className={`flex flex-col items-center gap-3 rounded-lg border-2 border-dashed px-5 py-8 text-center ${survol ? "border-accent bg-accent-soft" : "border-line-dashed bg-surface-2"}`}>
          <IconeEnvoi taille={28} className="text-accent" />
          <span className="text-base font-medium text-ink">Déposez un mail, un compte rendu ou un document</span>
          <span className="text-[13px] text-ink-muted">.msg · .eml · .pdf · .docx · .md · .txt</span>
          <div className="flex flex-wrap justify-center gap-2">
            <button type="button" className="nn-btn nn-btn-secondary" onClick={() => champ.current?.click()}>Choisir un fichier</button>
            <button type="button" className="nn-btn nn-btn-secondary" onClick={() => setColler(true)}>Coller un texte</button>
          </div>
          <input ref={champ} type="file" accept={FORMATS} className="sr-only" tabIndex={-1} aria-hidden="true"
            onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) onAnalyser({ fichier: f }); }} />
        </div>
      ) : (
        <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); onAnalyser({ texte }); }}>
          <label className="flex flex-col gap-1.5 text-sm font-medium text-ink">
            Texte du mail ou du compte rendu
            <textarea className="nn-input min-h-[220px] py-2.5 font-normal" value={texte} onChange={(e) => setTexte(e.target.value)} autoFocus
              placeholder={"Objet : …\n\nCollez ici le contenu."} />
          </label>
          <div className="flex justify-end gap-2">
            <button type="button" className="nn-btn nn-btn-secondary" onClick={() => setColler(false)}>Retour</button>
            <button type="submit" className="nn-btn nn-btn-primary" disabled={!texte.trim()}>{ia?.configure ? "Analyser" : "Continuer"}</button>
          </div>
        </form>
      )}
    </>
  );
};

const Revue: React.FC<{
  analyse: Analyse; cibleId: string; ia: EtatIA | null;
  onRecommencer: () => void; onAnnuler: () => void; onEnregistre: (message: string) => void;
}> = ({ analyse, cibleId, ia, onRecommencer, onAnnuler, onEnregistre }) => {
  const [document, setDocument] = React.useState<Brouillon>({ ...analyse.document, date: analyse.document.date ?? new Date().toISOString().slice(0, 10) });
  const [lignes, setLignes] = React.useState<Ligne[]>(() => analyse.propositions.map((p) => ({
    cle: ++compteur, garder: true, type: p.type, texte: p.texte, extrait: p.extrait, lien: p.lien, garderLien: true,
  })));
  const [erreur, setErreur] = React.useState<string | null>(null);
  const [occupe, setOccupe] = React.useState(false);

  const changer = (cle: number, modif: Partial<Ligne>) => setLignes((ls) => ls.map((l) => (l.cle === cle ? { ...l, ...modif } : l)));
  const ajouterLigne = () => setLignes((ls) => [...ls, { cle: ++compteur, garder: true, type: "decision", texte: "", extrait: "", lien: null, garderLien: false }]);

  const gardees = lignes.filter((l) => l.garder && l.texte.trim());
  const enregistrer = async () => {
    setOccupe(true);
    setErreur(null);
    const points: PointAEnregistrer[] = gardees.map((l) => ({
      type: l.type, texte: l.texte, extrait: l.extrait,
      lien: l.lien && l.garderLien && l.type === "decision" ? { type: l.lien.type, cible: l.lien.cible } : null,
    }));
    try {
      const r = await api.enregistrer(cibleId, document, points);
      const n = r.points.length;
      onEnregistre(n === 0 ? `Document « ${document.titre} » ajouté, sans point.`
        : `${n} point${n > 1 ? "s ajoutés" : " ajouté"} au journal depuis « ${document.titre} »${r.liens ? `, dont ${r.liens} qui ${r.liens > 1 ? "clôturent" : "clôture"} un élément existant` : ""}.`);
    } catch (e) {
      setErreur(e instanceof Error ? e.message : String(e));
      setOccupe(false);
    }
  };

  return (
    <>
      <div className="flex flex-col gap-3 rounded-md border border-line bg-surface-2 p-3.5">
        <div className="flex items-center gap-3">
          <IconeDocument className="text-ink-muted" />
          <label className="min-w-0 flex-1">
            <span className="sr-only">Titre du document</span>
            <input className="nn-input !border-transparent !bg-transparent !px-1.5 font-medium hover:!border-line-strong focus:!border-focus focus:!bg-surface"
              value={document.titre} onChange={(e) => setDocument({ ...document, titre: e.target.value })} />
          </label>
          <button type="button" className="text-[13px] text-accent hover:underline" onClick={onRecommencer}>Changer</button>
        </div>
        <div className="flex flex-wrap items-center gap-3 pl-[30px] text-[13px] text-ink-muted">
          <label className="flex items-center gap-2">Date
            <input type="date" className="nn-input !w-auto !py-1 text-[13px]" value={document.date ?? ""}
              onChange={(e) => setDocument({ ...document, date: e.target.value })} />
          </label>
          <span>{document.type === "mail" ? "Mail" : document.type === "compte-rendu" ? "Compte rendu" : document.type === "texte" ? "Texte collé" : "Document"}</span>
        </div>
      </div>

      {analyse.erreur_ia && (
        <p className="m-0 flex items-start gap-2 rounded-md border border-warning-line bg-warning-soft px-4 py-3 text-sm text-warning-text">
          <IconeAlerte taille={16} className="mt-0.5" /><span>{analyse.erreur_ia} Ajoutez les points à la main.</span>
        </p>
      )}
      {analyse.tronque && (
        <p className="m-0 text-[13px] text-warning-text">Document très long : l'IA n'en a lu que le début.</p>
      )}
      {ia?.configure && !analyse.erreur_ia && (
        <p className="m-0 flex items-center gap-2 text-[13px] font-medium text-ia">
          <IconeIA taille={16} />
          {analyse.propositions.length === 0 ? "L'IA n'a repéré ni décision ni point ouvert dans ce document."
            : `L'IA a repéré ${analyse.propositions.length} point${analyse.propositions.length > 1 ? "s" : ""}. Décochez ce qui est faux, corrigez le texte si besoin.`}
        </p>
      )}

      <ul className="m-0 flex list-none flex-col gap-2.5 p-0">
        {lignes.map((l) => (
          <li key={l.cle} className={`flex flex-col gap-2.5 rounded-md border bg-surface p-3.5 ${l.garder ? "border-line-strong" : "border-line opacity-60"}`}>
            <div className="flex items-start gap-2.5">
              <input type="checkbox" className="mt-[9px]" checked={l.garder} aria-label="Garder ce point"
                onChange={() => changer(l.cle, { garder: !l.garder })} />
              <label className="min-w-0 flex-1">
                <span className="sr-only">Texte du point</span>
                <textarea rows={Math.max(2, Math.ceil(l.texte.length / 38))} style={{ fieldSizing: "content" } as React.CSSProperties} className="nn-input resize-none !border-transparent !bg-transparent !px-1.5 !py-1.5 text-[15px] font-medium leading-snug hover:!border-line-strong focus:!border-focus focus:!bg-surface"
                  value={l.texte} placeholder="Texte du point" onChange={(e) => changer(l.cle, { texte: e.target.value })} />
              </label>
            </div>
            {l.extrait && <p className="m-0 pl-7 text-[13px] italic leading-snug text-ink-muted">« {l.extrait} »</p>}
            <div className="pl-7">
              <div className="nn-segmented !h-[30px]" role="group" aria-label="Type du point">
                <button type="button" className="!text-xs" aria-pressed={l.type === "decision"} onClick={() => changer(l.cle, { type: "decision" })}>Décision</button>
                <button type="button" className="!text-xs" aria-pressed={l.type === "ouvert"} onClick={() => changer(l.cle, { type: "ouvert" })}>Point ouvert</button>
              </div>
            </div>
            {l.lien && l.type === "decision" && l.garder && (
              <label className={`nn-check ml-7 rounded border px-3 py-2.5 !text-[13px] !leading-snug ${l.lien.type === "remplace" ? "border-warning-line bg-warning-soft !text-warning-text" : "border-success bg-success-soft !text-success-text"}`}>
                <input type="checkbox" checked={l.garderLien} onChange={() => changer(l.cle, { garderLien: !l.garderLien })} />
                <span>
                  <strong>{l.lien.type === "remplace" ? "Remplace :" : "Tranche :"}</strong> « {l.lien.texte} » ({l.lien.type === "remplace" ? "décidée le" : "ouvert le"} {dateCourte(l.lien.date)}).{" "}
                  {l.lien.type === "remplace" ? "L'ancienne décision sera barrée dans le journal." : "Le point ouvert sera clos et relié à cette décision."}
                </span>
              </label>
            )}
          </li>
        ))}
      </ul>
      <button type="button" className="self-start text-sm text-accent hover:underline" onClick={ajouterLigne}>
        <span className="inline-flex items-center gap-1.5"><IconePlus taille={16} /> Ajouter un point à la main</span>
      </button>

      {erreur && <Erreur>{erreur}</Erreur>}

      <div className="flex flex-wrap justify-end gap-2 border-t border-line pt-3">
        <button type="button" className="nn-btn nn-btn-secondary" onClick={onAnnuler}>Annuler</button>
        <button type="button" className="nn-btn nn-btn-primary" disabled={occupe} onClick={enregistrer}>
          {occupe ? <Sablier /> : null}
          {gardees.length === 0 ? "Enregistrer le document seul" : `Ajouter ${gardees.length} point${gardees.length > 1 ? "s" : ""} au journal`}
        </button>
      </div>
    </>
  );
};
