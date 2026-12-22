import { type ModelKey, type Season, tally } from "./data";

interface Props {
  season: Season;
  rounds: number[];
  model: ModelKey;
  selected: number;
  onSelect: (round: number) => void;
}

/** Acertos por rodada. Cada coluna também navega para a rodada. */
export function SeasonChart({ season, rounds, model, selected, onSelect }: Props) {
  return (
    <figure className="chart">
      <figcaption>Acertos por rodada (clique para abrir)</figcaption>
      <div className="plot">
        <div className="axis" aria-hidden="true">
          <span>10</span>
          <span>5</span>
          <span>0</span>
        </div>
        <div className="bars">
          {rounds.map((r) => {
            const t = tally(
              season.matches.filter((m) => m.round === r),
              model,
            );
            const text = t.played ? `${t.model} de ${t.played} acertos` : "ainda não disputada";
            return (
              <button
                key={r}
                className="col"
                aria-label={`Rodada ${r}: ${text}`}
                aria-current={r === selected || undefined}
                onClick={() => onSelect(r)}
              >
                <span className="track">
                  <span className={t.played ? "bar" : "bar pending"} style={{ height: t.played ? `${t.model * 10}%` : "100%" }} />
                </span>
                <span className="tick">{r}</span>
                <span className="tip" aria-hidden="true">
                  <strong>{text}</strong>
                  Rodada {r}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </figure>
  );
}
