import React from "react";

/* ---------- Dates : AAAA-MM-JJ → texte français ---------- */

const enDate = (iso: string): Date => {
  const [a, m, j] = iso.slice(0, 10).split("-").map(Number);
  return new Date(a, (m || 1) - 1, j || 1);
};

const anneeCourante = new Date().getFullYear();

/** « 12 nov. », avec l'année si ce n'est pas l'année en cours. */
export const dateCourte = (iso: string): string => {
  const d = enDate(iso);
  return d.toLocaleDateString("fr-FR", { day: "numeric", month: "short", ...(d.getFullYear() !== anneeCourante ? { year: "numeric" } : {}) });
};

export const jourSemaine = (iso: string): string => enDate(iso).toLocaleDateString("fr-FR", { weekday: "long" });

/** « jeudi 12 novembre 2026 » */
export const dateLongue = (iso: string): string =>
  enDate(iso).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

export const aujourdhui = (): string => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

/** Pour une recherche sans accents ni majuscules. */
export const normaliser = (t: string): string => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/* ---------- Icônes : traits de 2 px sur une grille de 24, couleur du texte ---------- */

type IconeProps = { taille?: number; className?: string };
const trait = (enfants: React.ReactNode) => ({ taille = 18, className }: IconeProps) => (
  <svg width={taille} height={taille} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className={`shrink-0 ${className ?? ""}`}>{enfants}</svg>
);

export const IconePlus = trait(<path d="M12 5v14M5 12h14" />);
export const IconeRecherche = trait(<><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></>);
export const IconeFermer = trait(<path d="M6 6l12 12M18 6L6 18" />);
export const IconeCoche = trait(<path d="M5 12l5 5 9-10" />);
export const IconeCrayon = trait(<path d="M4 20h4L19 9l-4-4L4 16z" />);
export const IconeEnvoi = trait(<><path d="M12 15V3M7 8l5-5 5 5" /><path d="M5 21h14" /></>);
export const IconeDocument = trait(<><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><path d="M14 3v5h5" /></>);
export const IconeIA = trait(<path d="M12 3l1.8 4.6 4.7 1.9-4.7 1.9L12 16l-1.8-4.6-4.7-1.9 4.7-1.9z" />);
export const IconeAlerte = trait(<><path d="M12 3l9.5 17h-19z" /><path d="M12 10v4M12 17h.01" /></>);
export const IconeOuvrir = trait(<><path d="M14 4h6v6" /><path d="M20 4l-9 9" /><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></>);
export const IconePoubelle = trait(<><path d="M4 7h16M10 11v6M14 11v6" /><path d="M6 7l1 13h10l1-13M9 7V4h6v3" /></>);
export const IconeInfo = trait(<><circle cx="12" cy="12" r="10" /><path d="M12 11v6M12 7.5h.01" /></>);
export const IconeLune = trait(<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />);
export const IconeSoleil = trait(<><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>);

export const Sablier: React.FC = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round"
    aria-hidden="true" className="shrink-0 animate-spin"><path d="M12 3a9 9 0 1 1-9 9" /></svg>
);

/* ---------- Fenêtre modale ---------- */

export const Modale: React.FC<{ titre: string; onFermer: () => void; large?: boolean; children: React.ReactNode }> = ({
  titre, onFermer, large, children,
}) => {
  const ref = React.useRef<HTMLDivElement>(null);
  React.useEffect(() => {
    const avant = document.activeElement as HTMLElement | null;
    const premier = ref.current?.querySelector<HTMLElement>("input, textarea, select, button:not([data-fermer])");
    (premier ?? ref.current)?.focus();
    const touche = (e: KeyboardEvent) => { if (e.key === "Escape") onFermer(); };
    window.addEventListener("keydown", touche);
    return () => { window.removeEventListener("keydown", touche); avant?.focus?.(); };
  }, [onFermer]);
  const id = React.useId();
  return (
    <div className="fixed inset-0 z-30 flex items-start justify-center overflow-y-auto bg-[rgba(10,12,22,0.45)] px-4 pb-8 pt-[12vh]"
      onMouseDown={(e) => { if (e.target === e.currentTarget) onFermer(); }}>
      <div ref={ref} role="dialog" aria-modal="true" aria-labelledby={id} tabIndex={-1}
        className={`nn-card flex w-full flex-col gap-4 p-7 shadow-[0_24px_48px_-16px_rgba(10,12,22,0.4)] ${large ? "max-w-[820px]" : "max-w-[460px]"}`}>
        <div className="flex items-center gap-2">
          <h2 id={id} className="m-0 flex-1 text-[20px] font-bold text-ink">{titre}</h2>
          <button type="button" className="nn-icon-btn" aria-label="Fermer" data-fermer onClick={onFermer}><IconeFermer /></button>
        </div>
        {children}
      </div>
    </div>
  );
};

export const Erreur: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <p role="alert" className="m-0 flex items-start gap-2 rounded-md border border-danger bg-danger-soft px-4 py-3 text-sm text-danger-text">
    <IconeAlerte taille={16} className="mt-0.5" /> <span>{children}</span>
  </p>
);
