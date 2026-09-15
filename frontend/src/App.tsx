import { useCallback, useEffect, useRef, useState } from 'react';

import Answer from './components/Answer';
import Sidebar from './components/Sidebar';
import SourceList from './components/SourceList';
import {
  ApiError,
  askStream,
  fetchConfig,
  fetchGames,
  type Game,
  type Source,
} from './lib/api';

const SUGERENCIAS = [
  '¿Cuándo termina la partida?',
  '¿Puedo intercambiar recursos con otro jugador?',
  '¿Qué pasa si no puedo pagar el mantenimiento?',
];

interface Exchange {
  question: string;
  answer: string;
  sources: Source[];
  streaming: boolean;
  error: string | null;
}

export default function App() {
  const [games, setGames] = useState<Game[]>([]);
  // Se asume protegido hasta saberlo: mientras carga es preferible no ofrecer
  // un formulario de subida que quiza no este disponible.
  const [writesProtected, setWritesProtected] = useState(true);
  const [selected, setSelected] = useState<string | null>(null);
  const [question, setQuestion] = useState('');
  const [exchange, setExchange] = useState<Exchange | null>(null);
  const [activeSource, setActiveSource] = useState<number | null>(null);
  // Permite abortar una respuesta a medio streaming si se lanza otra pregunta.
  const abortRef = useRef<AbortController | null>(null);

  const refreshGames = useCallback(() => {
    void fetchGames()
      .then(setGames)
      .catch(() => setGames([]));
  }, []);

  useEffect(refreshGames, [refreshGames]);

  useEffect(() => {
    void fetchConfig()
      .then((config) => setWritesProtected(config.writes_protected))
      // Una instancia antigua sin /api/config se comporta como la de siempre.
      .catch(() => setWritesProtected(false));
  }, []);

  // Al desmontar, corta cualquier stream vivo para no dejar fetch huerfanos.
  useEffect(() => () => abortRef.current?.abort(), []);

  async function ask(text: string) {
    const trimmed = text.trim();
    if (trimmed.length < 3) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setQuestion('');
    setActiveSource(null);
    setExchange({
      question: trimmed,
      answer: '',
      sources: [],
      streaming: true,
      error: null,
    });

    try {
      await askStream(
        trimmed,
        selected,
        {
          onSources: (sources) =>
            setExchange((prev) => (prev ? { ...prev, sources } : prev)),
          onToken: (token) =>
            setExchange((prev) => (prev ? { ...prev, answer: prev.answer + token } : prev)),
          onError: (message) =>
            setExchange((prev) => (prev ? { ...prev, error: message } : prev)),
        },
        controller.signal,
      );
      setExchange((prev) => (prev ? { ...prev, streaming: false } : prev));
    } catch (error) {
      if (controller.signal.aborted) return;
      setExchange((prev) =>
        prev
          ? {
              ...prev,
              streaming: false,
              error: error instanceof ApiError ? error.message : 'No se pudo consultar.',
            }
          : prev,
      );
    }
  }

  const corpusEmpty = games.length === 0;

  return (
    <div className="shell">
      <header className="masthead">
        <h1>
          Arbitrio<em>.</em>
        </h1>
        <p>
          Sube el reglamento de un juego de mesa y pregunta dudas de reglas. Cada
          respuesta se apoya solo en el texto del PDF y cita la página exacta.
        </p>
      </header>

      <Sidebar
        games={games}
        selected={selected}
        writesProtected={writesProtected}
        onSelect={setSelected}
        onCorpusChange={refreshGames}
      />

      <main className="main">
        <form
          className="composer"
          onSubmit={(event) => {
            event.preventDefault();
            void ask(question);
          }}
        >
          <label className="visually-hidden" htmlFor="pregunta">
            Tu duda de reglas
          </label>
          <textarea
            id="pregunta"
            value={question}
            rows={1}
            placeholder={
              corpusEmpty
                ? 'Todavía no hay ningún reglamento que consultar…'
                : '¿Cuántas cartas robo al final del turno?'
            }
            disabled={corpusEmpty}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={(event) => {
              // Enter envía; Shift+Enter hace salto de línea.
              if (event.key !== 'Enter' || event.shiftKey) return;
              event.preventDefault();
              void ask(question);
            }}
          />
          <button
            type="submit"
            className="button"
            disabled={corpusEmpty || question.trim().length < 3}
          >
            Preguntar
          </button>
        </form>

        {exchange ? (
          <article className="exchange">
            <p className="question">{exchange.question}</p>
            <Answer
              text={exchange.answer}
              sources={exchange.sources}
              streaming={exchange.streaming}
              activeSource={activeSource}
              onHighlight={setActiveSource}
            />
            {exchange.error && (
              <p className="notice" data-tone="error">
                {exchange.error}
              </p>
            )}
            <SourceList sources={exchange.sources} activeSource={activeSource} />
          </article>
        ) : (
          <section className="empty">
            <h2>{corpusEmpty ? 'Empieza por un reglamento' : 'Pregunta lo que quieras'}</h2>
            <p>
              {!corpusEmpty
                ? 'Las respuestas salen únicamente del texto de los reglamentos cargados. Si algo no está en el PDF, se dice en lugar de inventarlo.'
                : writesProtected
                  ? 'Esta instancia todavía no tiene ningún reglamento indexado.'
                  : 'Sube el PDF de un reglamento en el panel de la izquierda. Se trocea, se indexa y queda listo para consultar en unos segundos.'}
            </p>
            {!corpusEmpty && (
              <div className="suggestions">
                {SUGERENCIAS.map((sugerencia) => (
                  <button
                    key={sugerencia}
                    type="button"
                    className="suggestion"
                    onClick={() => void ask(sugerencia)}
                  >
                    {sugerencia}
                  </button>
                ))}
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
