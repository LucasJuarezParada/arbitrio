/** Cliente tipado de la API de Arbitrio. */

export interface Game {
  id: string;
  slug: string;
  title: string;
  publisher: string | null;
  document_count: number;
  chunk_count: number;
}

export interface Source {
  index: number;
  game_title: string;
  filename: string;
  section: string | null;
  page_start: number;
  page_end: number;
  excerpt: string;
  score: number;
}

export interface IngestResult {
  game_slug: string;
  filename: string;
  pages: number;
  chunks: number;
  already_ingested: boolean;
}

export interface Config {
  /** Si la instancia exige token de administrador para subir y borrar. */
  writes_protected: boolean;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status = 0,
  ) {
    super(message);
  }
}

async function parseError(response: Response): Promise<never> {
  let detail = `Error ${response.status}`;
  try {
    const body = (await response.json()) as { detail?: string };
    if (body.detail) detail = body.detail;
  } catch {
    // Respuesta sin JSON (un 502 de un proxy, por ejemplo): vale el estado.
  }
  throw new ApiError(detail, response.status);
}

// ---------------------------------------------------------------------------
// Token de administrador
// ---------------------------------------------------------------------------
// Vive en localStorage y solo viaja en las peticiones de escritura. No es una
// sesion: la instancia publica es de solo lectura y esto es la llave que usa
// quien la administra para cargar el corpus desde la propia interfaz.

const TOKEN_KEY = 'arbitrio.adminToken';

export function readAdminToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    // Safari en navegacion privada lanza al tocar localStorage.
    return null;
  }
}

export function storeAdminToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    // Sin persistencia el token dura lo que la pestana; es aceptable.
  }
}

function adminHeaders(): Record<string, string> {
  const token = readAdminToken();
  return token ? { 'X-Admin-Token': token } : {};
}

export async function fetchConfig(): Promise<Config> {
  const response = await fetch('/api/config');
  if (!response.ok) return parseError(response);
  return (await response.json()) as Config;
}

export async function fetchGames(): Promise<Game[]> {
  const response = await fetch('/api/games');
  if (!response.ok) return parseError(response);
  return (await response.json()) as Game[];
}

export async function uploadRulebook(
  file: File,
  title: string,
  publisher: string,
): Promise<IngestResult> {
  const form = new FormData();
  form.append('file', file);
  form.append('title', title);
  if (publisher.trim()) form.append('publisher', publisher.trim());

  const response = await fetch('/api/games/documents', {
    method: 'POST',
    headers: adminHeaders(),
    body: form,
  });
  if (!response.ok) return parseError(response);
  return (await response.json()) as IngestResult;
}

export async function deleteGame(slug: string): Promise<void> {
  const response = await fetch(`/api/games/${slug}`, {
    method: 'DELETE',
    headers: adminHeaders(),
  });
  if (!response.ok) return parseError(response);
}

interface StreamHandlers {
  onSources: (sources: Source[]) => void;
  onToken: (text: string) => void;
  onError: (message: string) => void;
}

/**
 * Consume la respuesta SSE de /api/ask/stream.
 *
 * Se usa `fetch` y no `EventSource` porque este ultimo solo sabe hacer GET, y
 * la pregunta viaja en el cuerpo de un POST.
 */
export async function askStream(
  question: string,
  gameSlug: string | null,
  handlers: StreamHandlers,
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch('/api/ask/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, game_slug: gameSlug }),
    signal,
  });
  if (!response.ok) return parseError(response);
  if (!response.body) throw new ApiError('La respuesta no trae cuerpo.', response.status);

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // Los eventos SSE se separan por linea en blanco. El ultimo trozo puede
    // estar cortado a la mitad, asi que se queda en el buffer para la vuelta
    // siguiente en vez de intentar parsearlo ya.
    const chunks = buffer.split('\n\n');
    buffer = chunks.pop() ?? '';
    for (const chunk of chunks) dispatch(chunk, handlers);
  }
}

function dispatch(chunk: string, handlers: StreamHandlers): void {
  let event = 'message';
  let data = '';
  for (const line of chunk.split('\n')) {
    if (line.startsWith('event: ')) event = line.slice(7).trim();
    else if (line.startsWith('data: ')) data += line.slice(6);
  }
  if (!data) return;

  const payload = JSON.parse(data) as Record<string, unknown>;
  if (event === 'sources') handlers.onSources(payload.sources as Source[]);
  else if (event === 'token') handlers.onToken(payload.text as string);
  else if (event === 'error') handlers.onError(payload.message as string);
}
