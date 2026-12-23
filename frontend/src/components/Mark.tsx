import { ICON, RISK, type Tone } from "../lib/words";
import type { Risk } from "../lib/types";

/** State is always a symbol and a word, never colour alone. */
export function Mark({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return (
    <span className={`mark ${tone}`}>
      <span className="mark-icon" aria-hidden="true">
        {ICON[tone]}
      </span>
      {children}
    </span>
  );
}

export function RiskMark({ risk }: { risk: Risk | null | undefined }) {
  return risk ? (
    <Mark tone={RISK[risk].tone}>{RISK[risk].word}</Mark>
  ) : (
    <Mark tone="quiet">Not known</Mark>
  );
}
