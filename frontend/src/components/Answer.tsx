import type { Source } from '../lib/api';

/** Divide el texto dejando las marcas de cita como piezas propias. */
const CITATION = /(\[\d+\])/g;

interface Props {
  text: string;
  sources: Source[];
  streaming: boolean;
  activeSource: number | null;
  onHighlight: (index: number | null) => void;
}

/**
 * Muestra la respuesta convirtiendo cada "[n]" en un chip pinchable.
 *
 * La cita solo se vuelve interactiva si existe la fuente correspondiente: el
 * modelo podria inventarse un numero, y un chip que no lleva a ninguna parte
 * es peor que texto plano.
 */
export default function Answer({
  text,
  sources,
  streaming,
  activeSource,
  onHighlight,
}: Props) {
  if (!text && streaming) {
    return (
      <p className="answer" data-empty="true">
        Consultando el reglamento<span className="caret" aria-hidden="true" />
      </p>
    );
  }

  const known = new Set(sources.map((s) => s.index));

  return (
    <p className="answer">
      {text.split(CITATION).map((piece, position) => {
        const match = /^\[(\d+)\]$/.exec(piece);
        const number = match ? Number(match[1]) : null;

        if (number === null || !known.has(number)) {
          return <span key={position}>{piece}</span>;
        }
        return (
          <button
            key={position}
            type="button"
            className="cite"
            data-active={activeSource === number}
            onClick={() => onHighlight(activeSource === number ? null : number)}
            onMouseEnter={() => onHighlight(number)}
            onMouseLeave={() => onHighlight(null)}
            aria-label={`Ver la fuente ${number}`}
          >
            {number}
          </button>
        );
      })}
      {streaming && <span className="caret" aria-hidden="true" />}
    </p>
  );
}
