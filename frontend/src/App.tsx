import { useEffect, useMemo, useState } from "react";
import { MatchRow } from "./MatchRow";
import { SeasonChart } from "./SeasonChart";
import { type Dataset, defaultRound, formatDate, MODELS, type ModelKey, pct, roundsOf, tally } from "./data";

// A seleção fica na URL (#2627/17/poisson), para poder compartilhar e recarregar.
function readHash() {
  const [season, round, model] = location.hash.slice(1).split("/");
  return { season, round: Number(round) || null, model: MODELS.find((m) => m.key === model)?.key ?? "ensemble" };
}

export function App() {
  const [data, setData] = useState<Dataset | null>(null);
  const [failed, setFailed] = useState(false);
  const [sel, setSel] = useState(readHash);

  useEffect(() => {
    fetch("/data/predictions.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then(setData)
      .catch(() => setFailed(true));
    const onHash = () => setSel(readHash());
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  if (failed)
    return (
      <main className="notice">
        <h1>Nenhuma previsão encontrada</h1>
        <p>
          Gere os dados na raiz do projeto com <code>fp export-frontend</code> e recarregue a página.
        </p>
      </main>
    );
  if (!data) return <main className="notice">Carregando previsões…</main>;
  return <Loaded data={data} sel={sel} />;
}

function Loaded({ data, sel }: { data: Dataset; sel: ReturnType<typeof readHash> }) {
  const season = data.seasons.find((s) => s.code === sel.season) ?? data.seasons[0];
  const rounds = useMemo(() => roundsOf(season), [season]);
  const round = sel.round && rounds.includes(sel.round) ? sel.round : defaultRound(season);
  const model = sel.model;

  const go = (next: { season?: string; round?: number; model?: ModelKey }) => {
    const code = next.season ?? season.code;
    const target = next.round ?? (next.season ? defaultRound(data.seasons.find((s) => s.code === code)!) : round);
    location.hash = `${code}/${target}/${next.model ?? model}`;
  };

  const matches = season.matches.filter((m) => m.round === round);
  const total = tally(season.matches, model);
  const here = tally(matches, model);
  const pos = rounds.indexOf(round);
  const days = [...new Set(matches.map((m) => m.date))].sort();

  return (
    <div className="page">
      <header className="top">
        <h1>Palpites da Premier League</h1>
        <div className="controls">
          <label>
            <span>Temporada</span>
            <select value={season.code} onChange={(e) => go({ season: e.target.value })}>
              {data.seasons.map((s) => (
                <option key={s.code} value={s.code}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
          <fieldset>
            <legend>Modelo</legend>
            {MODELS.map((m) => (
              <button key={m.key} aria-pressed={m.key === model} onClick={() => go({ model: m.key })}>
                {m.label}
              </button>
            ))}
          </fieldset>
        </div>
      </header>

      <section className="season" aria-label={`Temporada ${season.label}`}>
        <dl>
          <div>
            <dt>Acertos do modelo</dt>
            <dd>{total.played ? pct(total.model / total.played) : "–"}</dd>
            <dd className="sub">
              {total.model} de {total.played} jogos
            </dd>
          </div>
          <div>
            <dt>Acertos da Bet365</dt>
            <dd>{total.bookPlayed ? pct(total.book / total.bookPlayed) : "–"}</dd>
            <dd className="sub">
              {total.book} de {total.bookPlayed} jogos
            </dd>
          </div>
        </dl>
        <SeasonChart season={season} rounds={rounds} model={model} selected={round} onSelect={(r) => go({ round: r })} />
      </section>

      <main>
        <div className="round-head">
          <button aria-label="Rodada anterior" disabled={pos === 0} onClick={() => go({ round: rounds[pos - 1] })}>
            ‹
          </button>
          <h2>Rodada {round}</h2>
          <button
            aria-label="Próxima rodada"
            disabled={pos === rounds.length - 1}
            onClick={() => go({ round: rounds[pos + 1] })}
          >
            ›
          </button>
          <p aria-live="polite">
            {here.played > 0
              ? `Modelo acertou ${here.model} de ${here.played}. Bet365 acertou ${here.book} de ${here.bookPlayed}.`
              : "Jogos ainda não disputados."}
            {matches.length < 10 && ` ${matches.length} dos 10 jogos têm previsão.`}
          </p>
        </div>

        <div className="legend" aria-hidden="true">
          <span className="k home">Mandante vence</span>
          <span className="k draw">Empate</span>
          <span className="k away">Visitante vence</span>
        </div>

        {days.map((day) => (
          <section key={day} className="day">
            <h3>{formatDate(day, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}</h3>
            <ul>
              {matches
                .filter((m) => m.date === day)
                .map((m) => (
                  <MatchRow key={m.home + m.away} match={m} model={model} teams={data.teams} />
                ))}
            </ul>
          </section>
        ))}
      </main>

      <footer>
        <p>
          {season.trainedOn
            ? `Os jogos disputados de ${season.label} foram previstos por modelos treinados só com temporadas anteriores (${season.trainedOn.toLocaleString("pt-BR")} jogos). `
            : ""}
          O placar previsto é o mais provável para o resultado escolhido. Horários do Reino Unido.
        </p>
        <p>
          Resultados e odds: football-data.co.uk. Rodadas: openfootball. Os escudos são marcas dos respectivos clubes.
          Atualizado em {new Date(data.generatedAt).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}.
          Projeto de estudo, não é recomendação de aposta.
        </p>
      </footer>
    </div>
  );
}
