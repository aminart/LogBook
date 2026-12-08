import React from "react";
import { api } from "./api";
import { Ajout } from "./Ajout";
import { Fiche } from "./Fiche";
import { JournalVue } from "./Journal";
import { Erreur, IconeInfo, IconeLune, IconePlus, IconeSoleil, Modale } from "./outils";
import type { EtatIA, Journal, Projet } from "./types";

/*
 * LogBook : un seul écran, le journal du projet. La fiche d'un point et l'ajout d'un document s'ouvrent en panneau
 * à droite. En-tête commun de la suite : identité, choix du projet (à la place des onglets), utilitaires.
 * Seule l'icône a sa couleur propre ; tout le reste suit Night Navy.
 */

const CLE_PROJET = "logbook.projet";
const NOUVEAU = "__nouveau";

type Panneau = { type: "aucun" } | { type: "fiche"; pointId: string } | { type: "ajout" };

const lireProjetMemorise = (): string | null => {
  try { return localStorage.getItem(CLE_PROJET); } catch { return null; }
};
const memoriserProjet = (id: string) => {
  try { localStorage.setItem(CLE_PROJET, id); } catch { /* stockage indisponible : sans conséquence */ }
};

export const App: React.FC = () => {
  const [projets, setProjets] = React.useState<Projet[] | null>(null);
  const [projetId, setProjetId] = React.useState<string | null>(null);
  const [journal, setJournal] = React.useState<Journal | null>(null);
  const [panneau, setPanneau] = React.useState<Panneau>({ type: "aucun" });
  const [message, setMessage] = React.useState<string | null>(null);
  const [erreur, setErreur] = React.useState<string | null>(null);
  const [creation, setCreation] = React.useState<null | { pourAjout: boolean }>(null);
  const [aPropos, setAPropos] = React.useState(false);
  const [ia, setIa] = React.useState<EtatIA | null>(null);

  React.useEffect(() => { document.title = "LogBook"; }, []);
  React.useEffect(() => { api.ia().then(setIa).catch(() => setIa({ configure: false })); }, []);

  const chargerProjets = React.useCallback(async (choisir?: string) => {
    try {
      const liste = await api.projets();
      setProjets(liste);
      setProjetId((actuel) => {
        const voulu = choisir ?? actuel ?? lireProjetMemorise();
        if (liste.some((p) => p.id === voulu)) return voulu;
        // Premier lancement : le projet le plus récemment utilisé
        const recent = [...liste].sort((a, b) => b.derniere_activite.localeCompare(a.derniere_activite) || b.nb_points - a.nb_points)[0];
        return recent?.id ?? null;
      });
    } catch (e) {
      setErreur(e instanceof Error ? e.message : String(e));
      setProjets([]);
    }
  }, []);

  React.useEffect(() => { chargerProjets(); }, [chargerProjets]);

  const chargerJournal = React.useCallback(async () => {
    if (!projetId) { setJournal(null); return; }
    try {
      setJournal(await api.journal(projetId));
      setErreur(null);
    } catch (e) {
      setErreur(e instanceof Error ? e.message : String(e));
    }
  }, [projetId]);

  React.useEffect(() => {
    if (projetId) memoriserProjet(projetId);
    setJournal(null);
    chargerJournal();
  }, [projetId, chargerJournal]);

  const changerProjet = (id: string) => {
    if (id === NOUVEAU) { setCreation({ pourAjout: false }); return; }
    setProjetId(id);
    setPanneau({ type: "aucun" });
    setMessage(null);
  };

  const apresModification = async (texte?: string, ouvrir?: string) => {
    await chargerJournal();
    chargerProjets();
    if (texte) setMessage(texte);
    if (ouvrir) setPanneau({ type: "fiche", pointId: ouvrir });
  };

  const projet = projets?.find((p) => p.id === projetId) ?? null;
  const pointOuvert = panneau.type === "fiche" ? journal?.points.find((p) => p.id === panneau.pointId) ?? null : null;

  return (
    <div className="min-h-screen bg-bg text-ink-body">
      <header className="nn-appbar sticky top-0 z-20">
        <a className="nn-appbar-brand" href="#/">
          <img className="nn-appbar-icon" src="/icone.svg" alt="" />
          LogBook
        </a>
        <div className="flex min-w-0 flex-1 items-center gap-2.5">
          {projets && projets.length > 0 && (
            <>
              <label htmlFor="projet" className="text-sm text-ink-muted">Projet</label>
              <select id="projet" className="nn-input !w-auto min-h-[38px] max-w-[320px] font-medium" value={projetId ?? ""}
                onChange={(e) => changerProjet(e.target.value)}>
                {projets.map((p) => <option key={p.id} value={p.id}>{p.nom}</option>)}
                <option value={NOUVEAU}>+ Nouveau projet…</option>
              </select>
            </>
          )}
        </div>
        <div className="nn-appbar-tools">
          <button type="button" className="nn-icon-btn" aria-label="À propos de LogBook" onClick={() => setAPropos(true)}>
            <IconeInfo taille={19} />
          </button>
          <BoutonTheme />
        </div>
      </header>

      {erreur && <div className="mx-auto max-w-[1080px] px-6 pt-6"><Erreur>{erreur}</Erreur></div>}

      {projets === null ? null : projets.length === 0 ? (
        <Bienvenue onCreer={() => setCreation({ pourAjout: false })} />
      ) : (
        <div className="flex flex-wrap items-stretch">
          <main className="min-w-0 flex-[999_1_560px] px-6 pb-14 pt-9 md:px-10">
            {projet && journal && (
              <JournalVue
                projet={projet}
                journal={journal}
                selection={panneau.type === "fiche" ? panneau.pointId : null}
                message={message}
                onFermerMessage={() => setMessage(null)}
                onOuvrir={(id) => setPanneau({ type: "fiche", pointId: id })}
                onAjouter={() => { setMessage(null); setPanneau({ type: "ajout" }); }}
              />
            )}
          </main>

          {pointOuvert && journal && (
            <Panneau label="Fiche">
              <Fiche
                key={pointOuvert.id}
                point={pointOuvert}
                journal={journal}
                onFermer={() => setPanneau({ type: "aucun" })}
                onOuvrir={(id) => setPanneau({ type: "fiche", pointId: id })}
                onModifie={apresModification}
              />
            </Panneau>
          )}

          {panneau.type === "ajout" && projet && (
            <Panneau label="Ajouter un document" large>
              <Ajout
                projets={projets}
                projetId={projet.id}
                ia={ia}
                onNouveauProjet={() => setCreation({ pourAjout: true })}
                onFermer={() => setPanneau({ type: "aucun" })}
                onEnregistre={async (cible, texte) => {
                  setPanneau({ type: "aucun" });
                  if (cible !== projetId) { setProjetId(cible); setMessage(texte); chargerProjets(cible); }
                  else await apresModification(texte);
                }}
              />
            </Panneau>
          )}
        </div>
      )}

      {creation && (
        <NouveauProjet
          onFermer={() => setCreation(null)}
          onCree={async (p) => {
            const pourAjout = creation.pourAjout;
            setCreation(null);
            await chargerProjets(p.id);
            setPanneau(pourAjout ? { type: "ajout" } : { type: "aucun" });
            setMessage(pourAjout ? null : `Projet « ${p.nom} » créé.`);
          }}
        />
      )}
      {aPropos && <APropos ia={ia} onFermer={() => setAPropos(false)} />}
    </div>
  );
};

const Panneau: React.FC<{ label: string; large?: boolean; children: React.ReactNode }> = ({ label, large, children }) => (
  <aside aria-label={label}
    className={`min-w-0 flex-[1_1_380px] border-l border-line bg-surface ${large ? "max-w-[560px]" : "max-w-[480px]"}`}>
    <div className="sticky top-16 max-h-[calc(100vh-64px)] overflow-y-auto p-7">{children}</div>
  </aside>
);

const BoutonTheme: React.FC = () => {
  const [sombre, setSombre] = React.useState(() => window.NightNavy?.current() === "dark");
  React.useEffect(() => {
    const suivre = () => setSombre(window.NightNavy.current() === "dark");
    document.documentElement.addEventListener("nn-themechange", suivre);
    return () => document.documentElement.removeEventListener("nn-themechange", suivre);
  }, []);
  return (
    <button type="button" className="nn-icon-btn" onClick={() => window.NightNavy.toggle()}
      aria-label={sombre ? "Passer en thème clair" : "Passer en thème sombre"} title="Changer de thème">
      {sombre ? <IconeSoleil /> : <IconeLune />}
    </button>
  );
};

const Bienvenue: React.FC<{ onCreer: () => void }> = ({ onCreer }) => (
  <main className="mx-auto flex max-w-[640px] flex-col items-center gap-4 px-6 py-24 text-center">
    <img src="/icone.svg" alt="" width={72} height={72} className="rounded-[18px]" />
    <h1 className="m-0 text-[30px] font-bold text-ink">Bienvenue dans LogBook</h1>
    <p className="m-0 text-[15px] leading-relaxed text-ink-muted">
      LogBook tient le journal de vos projets : déposez vos mails et comptes rendus, l'IA y repère les décisions et les
      points ouverts, vous validez. Vous retrouvez ensuite ce qui a été décidé, quand et pourquoi.
    </p>
    <button type="button" className="nn-btn nn-btn-primary" onClick={onCreer}><IconePlus /> Créer un premier projet</button>
  </main>
);

const NouveauProjet: React.FC<{ onFermer: () => void; onCree: (p: Projet) => void }> = ({ onFermer, onCree }) => {
  const [nom, setNom] = React.useState("");
  const [erreur, setErreur] = React.useState<string | null>(null);
  const [occupe, setOccupe] = React.useState(false);
  const creer = async (e: React.FormEvent) => {
    e.preventDefault();
    setOccupe(true);
    try { onCree(await api.creerProjet(nom)); } catch (err) { setErreur(err instanceof Error ? err.message : String(err)); } finally { setOccupe(false); }
  };
  return (
    <Modale titre="Nouveau projet" onFermer={onFermer}>
      <form onSubmit={creer} className="flex flex-col gap-4">
        <label className="flex flex-col gap-1.5 text-sm font-medium text-ink">
          Nom du projet
          <input className="nn-input min-h-[44px]" value={nom} onChange={(e) => setNom(e.target.value)} maxLength={120}
            placeholder="Ex. : Refonte intranet" autoFocus />
        </label>
        <p className="m-0 text-[13px] text-ink-muted">C'est tout : vous ajouterez ensuite les documents du projet.</p>
        {erreur && <Erreur>{erreur}</Erreur>}
        <div className="flex justify-end gap-2">
          <button type="button" className="nn-btn nn-btn-secondary" onClick={onFermer}>Annuler</button>
          <button type="submit" className="nn-btn nn-btn-primary" disabled={occupe || !nom.trim()}>Créer le projet</button>
        </div>
      </form>
    </Modale>
  );
};

const APropos: React.FC<{ ia: EtatIA | null; onFermer: () => void }> = ({ ia, onFermer }) => {
  const [version, setVersion] = React.useState<string | null>(null);
  React.useEffect(() => { api.sante().then((s) => setVersion(s.version)).catch(() => undefined); }, []);
  return (
    <Modale titre="À propos de LogBook" onFermer={onFermer}>
      <dl className="m-0 grid gap-x-6 gap-y-3 text-sm" style={{ gridTemplateColumns: "140px minmax(0, 1fr)" }}>
        <dt className="text-ink-muted">Version</dt>
        <dd className="m-0 text-ink">{version ?? "…"}</dd>
        <dt className="text-ink-muted">Modèle d'IA</dt>
        <dd className="m-0">
          {!ia ? "…" : ia.configure ? (
            <span className="nn-chip nn-chip-ia">{ia.modele} · {ia.connexion}</span>
          ) : (
            <span className="text-ink-muted">Aucun : à régler dans Studio Dock, Réglages › Modèles d'IA.</span>
          )}
        </dd>
        <dt className="text-ink-muted">Données</dt>
        <dd className="m-0 text-ink-muted">Enregistrées sur ce poste uniquement, dans votre profil.</dd>
      </dl>
    </Modale>
  );
};
