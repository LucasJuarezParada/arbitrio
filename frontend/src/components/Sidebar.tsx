import { useState, type FormEvent } from 'react';

import {
  ApiError,
  deleteGame,
  readAdminToken,
  storeAdminToken,
  uploadRulebook,
  type Game,
} from '../lib/api';

interface Props {
  games: Game[];
  selected: string | null;
  /** La instancia exige token de administrador para subir y borrar. */
  writesProtected: boolean;
  onSelect: (slug: string | null) => void;
  onCorpusChange: () => void;
}

interface Feedback {
  tone: 'ok' | 'error';
  message: string;
}

/** Lista de juegos del corpus y formulario de subida de reglamentos. */
export default function Sidebar({
  games,
  selected,
  writesProtected,
  onSelect,
  onCorpusChange,
}: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [publisher, setPublisher] = useState('');
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [token, setToken] = useState<string | null>(() => readAdminToken());
  const [tokenDraft, setTokenDraft] = useState('');

  // En la instancia publica el visitante consulta, no edita. La llave del
  // administrador desbloquea el formulario en la misma interfaz, sin un panel
  // aparte: el backend sigue siendo quien valida, esto solo evita ofrecer un
  // formulario que iba a acabar en 401.
  const canWrite = !writesProtected || token !== null;

  /** Un 401 significa que la llave guardada ya no vale: se descarta. */
  function handleWriteError(error: unknown, fallback: string) {
    const isApiError = error instanceof ApiError;
    if (isApiError && error.status === 401) {
      storeAdminToken(null);
      setToken(null);
    }
    setFeedback({ tone: 'error', message: isApiError ? error.message : fallback });
  }

  function saveToken(event: FormEvent) {
    event.preventDefault();
    const trimmed = tokenDraft.trim();
    if (!trimmed) return;
    storeAdminToken(trimmed);
    setToken(trimmed);
    setTokenDraft('');
    setFeedback(null);
  }

  function forgetToken() {
    storeAdminToken(null);
    setToken(null);
    setFeedback(null);
  }

  async function handleUpload(event: FormEvent) {
    event.preventDefault();
    if (!file || !title.trim() || busy) return;

    setBusy(true);
    setFeedback(null);
    try {
      const result = await uploadRulebook(file, title.trim(), publisher);
      setFeedback({
        tone: 'ok',
        message: result.already_ingested
          ? 'Ese reglamento ya estaba cargado, no se ha vuelto a procesar.'
          : `${result.filename}: ${result.pages} páginas, ${result.chunks} fragmentos.`,
      });
      setFile(null);
      setTitle('');
      setPublisher('');
      onCorpusChange();
    } catch (error) {
      handleWriteError(error, 'No se pudo subir el PDF.');
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(slug: string) {
    try {
      await deleteGame(slug);
      if (selected === slug) onSelect(null);
      onCorpusChange();
    } catch (error) {
      handleWriteError(error, 'No se pudo borrar el juego.');
    }
  }

  return (
    <aside className="sidebar">
      <section className="panel" aria-labelledby="corpus-titulo">
        <h2 id="corpus-titulo">Reglamentos</h2>

        {games.length === 0 ? (
          <p className="sidebar__empty">Todavía no hay ningún reglamento cargado.</p>
        ) : (
          <ul className="game-list">
            <li>
              <button
                type="button"
                className="game-item"
                aria-pressed={selected === null}
                onClick={() => onSelect(null)}
              >
                <span className="game-item__title">Todos los juegos</span>
                <span className="game-item__count">{games.length}</span>
              </button>
            </li>
            {games.map((game) => (
              <li key={game.id}>
                <button
                  type="button"
                  className="game-item"
                  aria-pressed={selected === game.slug}
                  onClick={() => onSelect(game.slug)}
                >
                  <span className="game-item__title">{game.title}</span>
                  <span className="game-item__count">{game.chunk_count}</span>
                  {canWrite && (
                    <span
                      className="game-item__remove"
                      role="button"
                      tabIndex={0}
                      aria-label={`Eliminar ${game.title}`}
                      onClick={(event) => {
                        event.stopPropagation();
                        void handleDelete(game.slug);
                      }}
                      onKeyDown={(event) => {
                        if (event.key !== 'Enter' && event.key !== ' ') return;
                        event.preventDefault();
                        event.stopPropagation();
                        void handleDelete(game.slug);
                      }}
                    >
                      ×
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="panel" aria-labelledby="subir-titulo">
        <h2 id="subir-titulo">{canWrite ? 'Añadir reglamento' : 'Corpus fijo'}</h2>

        {canWrite ? (
          <>
            <form onSubmit={handleUpload}>
              <label className="field">
                <span>Nombre del juego</span>
                <input
                  type="text"
                  value={title}
                  required
                  placeholder="Puerto Lunar"
                  onChange={(event) => setTitle(event.target.value)}
                />
              </label>
              <label className="field">
                <span>Editorial (opcional)</span>
                <input
                  type="text"
                  value={publisher}
                  placeholder="Ediciones Órbita"
                  onChange={(event) => setPublisher(event.target.value)}
                />
              </label>
              <label className="field">
                <span>PDF del reglamento</span>
                <input
                  type="file"
                  accept="application/pdf"
                  required
                  onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                />
              </label>
              <button type="submit" className="button" disabled={busy || !file || !title.trim()}>
                {busy ? 'Procesando…' : 'Subir y analizar'}
              </button>
            </form>

            {writesProtected && (
              <button type="button" className="admin-gate__exit" onClick={forgetToken}>
                Salir del modo administrador
              </button>
            )}
          </>
        ) : (
          <>
            <p className="sidebar__empty">
              Esta instancia es una demostración: se consulta el corpus ya cargado, pero no
              admite subir ni borrar reglamentos.
            </p>
            <details className="admin-gate">
              <summary>Tengo la llave de administrador</summary>
              <form onSubmit={saveToken}>
                <label className="field">
                  <span>Token</span>
                  <input
                    type="password"
                    value={tokenDraft}
                    autoComplete="off"
                    placeholder="••••••••"
                    onChange={(event) => setTokenDraft(event.target.value)}
                  />
                </label>
                <button type="submit" className="button" disabled={!tokenDraft.trim()}>
                  Desbloquear
                </button>
              </form>
            </details>
          </>
        )}

        {feedback && (
          <p className="notice" data-tone={feedback.tone === 'error' ? 'error' : undefined}>
            {feedback.message}
          </p>
        )}
      </section>
    </aside>
  );
}
