import { type Match, type ModelKey, pct, pick } from "./data";

const SIDES = ["home", "draw", "away"] as const;

export function MatchRow({ match, model, teams }: { match: Match; model: ModelKey; teams: Record<string, string> }) {
  const probs = match.probs[model];
  const choice = pick(probs);
  const predicted = match.likely[choice];
  const names = [teams[match.home], "Empate", teams[match.away]];
  const outcome = (i: number) => (i === 1 ? "Empate" : `${names[i]} vence`);
  const hit = match.result === null ? null : choice === match.result;
  const bookChoice = match.book && pick(match.book);

  return (
    <li className="match">
      <Team id={match.home} name={names[0]} side="home" />
      <div className="score">
        {match.score ? (
          <>
            <strong aria-label={`Placar final ${match.score.join(" a ")}`}>{match.score.join("–")}</strong>
            <span>palpite {predicted.join("–")}</span>
          </>
        ) : (
          <>
            <strong className="guess">{predicted.join("–")}</strong>
            <span>palpite{match.time ? `, ${match.time}` : ""}</span>
          </>
        )}
      </div>
      <Team id={match.away} name={names[2]} side="away" />

      <div className="odds">
        <div className="nums">
          {probs.map((p, i) => (
            <span key={SIDES[i]} className={i === choice ? "top-pick" : undefined}>
              {pct(p)}
            </span>
          ))}
        </div>
        <div className="prob" role="img" aria-label={probs.map((p, i) => `${outcome(i)}: ${pct(p)}`).join(", ")}>
          {probs.map((p, i) => (
            <span key={SIDES[i]} className={SIDES[i]} style={{ flexGrow: p }} title={`${outcome(i)}: ${pct(p)}`} />
          ))}
        </div>
      </div>

      <div className="verdict">
        {hit !== null && <span className={hit ? "hit" : "miss"}>{hit ? "✓ Acertou" : "✕ Errou"}</span>}
        <span>{outcome(choice)}</span>
        {match.book && bookChoice !== null && (
          <span className="book">
            Bet365: {outcome(bookChoice)} ({pct(match.book[bookChoice])})
          </span>
        )}
      </div>
    </li>
  );
}

function Team({ id, name, side }: { id: string; name: string; side: "home" | "away" }) {
  return (
    <div className={`team ${side}`}>
      <span className="crest">
        <img src={`/badges/${id}.png`} alt="" width="40" height="40" />
      </span>
      <span className="name">{name}</span>
    </div>
  );
}
