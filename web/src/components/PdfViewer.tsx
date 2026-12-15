import { useState } from "react";
import { api } from "../lib/api";
import { label } from "../lib/fields";
import type { Field } from "../types";

const pct = (n: number) => `${Math.round(n * 10000) / 100}%`;

export function PdfViewer({ docId, pages, fields, selected, warn, onSelect }: {
  docId: string; pages: number; fields: Field[]; selected: string | null; warn: Set<string>;
  onSelect: (nome: string) => void;
}) {
  const sel = fields.find((f) => f.nome === selected);
  const [page, setPage] = useState(sel?.pagina ?? 0);
  const current = sel?.pagina != null && sel.pagina !== page ? sel.pagina : page;
  const boxes = fields.filter((f) => f.caixa && f.pagina === current);

  return (
    <div className="flex h-full min-w-0 flex-col bg-[#e4e8ee]">
      <div className="flex h-10 shrink-0 items-center gap-3 border-b border-line bg-white px-4 text-[12.5px] text-ink-2">
        <span>Página {current + 1} de {pages}</span>
        {pages > 1 && (
          <>
            <button type="button" disabled={current === 0} onClick={() => setPage(current - 1)} className="rounded-sm border border-line px-2 disabled:opacity-40">Anterior</button>
            <button type="button" disabled={current >= pages - 1} onClick={() => setPage(current + 1)} className="rounded-sm border border-line px-2 disabled:opacity-40">Próxima</button>
          </>
        )}
        <div className="flex-1" />
        <span>Clique numa caixa para ver o campo</span>
      </div>
      <div className="flex-1 overflow-auto p-6">
        <div className="relative mx-auto w-full max-w-[720px] bg-white shadow-[0_1px_2px_rgba(16,24,40,.12)]">
          <img src={api.pageUrl(docId, current)} alt={`Página ${current + 1} do documento`} className="block w-full select-none" draggable={false} />
          {boxes.map((f) => {
            const b = f.caixa!;
            const isSel = f.nome === selected;
            const isWarn = warn.has(f.nome);
            return (
              <button key={f.nome} type="button" data-testid={`box-${f.nome}`} data-selected={isSel} data-warn={isWarn}
                aria-label={`Campo ${label(f.nome)}`} onClick={() => onSelect(f.nome)}
                className={`absolute rounded-[2px] ${isSel ? "z-10" : ""}`}
                style={{
                  left: pct(b.x0), top: pct(b.y0), width: pct(b.x1 - b.x0), height: pct(b.y1 - b.y0),
                  outline: `${isSel ? 3 : 2}px solid ${isWarn ? "#d9921a" : "#1f4e9a"}`, outlineOffset: 2,
                  background: isWarn ? "rgba(217,146,26,.10)" : isSel ? "rgba(31,78,154,.12)" : "rgba(31,78,154,.05)",
                }}>
                {isSel && (
                  <span className={`absolute -top-[18px] -left-[2px] rounded-t-[2px] px-1.5 py-px text-[10.5px] whitespace-nowrap text-white ${isWarn ? "bg-[#b7790a]" : "bg-blue"}`}>
                    {label(f.nome)}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
