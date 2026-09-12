import type { Source } from '../lib/api';

interface Props {
  sources: Source[];
  activeSource: number | null;
}

function pageLabel(source: Source): string {
  return source.page_start === source.page_end
    ? `pág. ${source.page_start}`
    : `págs. ${source.page_start}-${source.page_end}`;
}

/** Fragmentos del reglamento en los que se apoya la respuesta. */
export default function SourceList({ sources, activeSource }: Props) {
  if (sources.length === 0) return null;

  return (
    <section aria-labelledby="fuentes-titulo">
      <h2 id="fuentes-titulo" className="visually-hidden">
        Fuentes citadas
      </h2>
      <ul className="sources">
        {sources.map((source) => (
          <li
            key={source.index}
            className="source"
            data-active={activeSource === source.index}
          >
            <span className="source__index" aria-hidden="true">
              [{source.index}]
            </span>
            <div>
              <div className="source__meta">
                <span>{source.game_title}</span>
                <span>{pageLabel(source)}</span>
                {source.section && <span>{source.section}</span>}
              </div>
              <p className="source__excerpt">{source.excerpt}</p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
