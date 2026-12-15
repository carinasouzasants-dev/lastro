import { useCallback, useEffect, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { TopBar } from "../components/Shell";
import { DocumentReview } from "./DocumentReview";
import { api, ApiError } from "../lib/api";
import { formatCnpj, formatDate, formatDateTime, formatMoney, PROCESSING } from "../lib/format";
import type { DocumentDetail } from "../types";

const FIELD_LABELS: [string, string, (v: string) => string][] = [
  ["emitente_nome", "Emitente", (v) => v],
  ["emitente_cnpj", "CNPJ do emitente", formatCnpj],
  ["destinatario_cnpj", "CNPJ do destinatário", formatCnpj],
  ["numero", "Número", (v) => v],
  ["serie", "Série", (v) => v],
  ["emissao", "Emissão", formatDate],
  ["vencimento", "Vencimento", (v) => (v ? formatDate(v) : "—")],
  ["valor_produtos", "Valor dos produtos", (v) => `R$ ${formatMoney(v)}`],
  ["valor_total", "Valor total", (v) => `R$ ${formatMoney(v)}`],
  ["chave", "Chave de acesso", (v) => v.replace(/(\d{4})(?=\d)/g, "$1 ")],
];
const MONO = new Set(["emitente_cnpj", "destinatario_cnpj", "chave"]);
const SOURCE: Record<string, string> = { xml: "XML da NF-e", regra: "Regra", modelo: "Lido pelo modelo" };
const STEP: Record<string, string> = {
  RECEBIDO: "Enviado para reprocessar", LIDO: "Arquivo lido", CLASSIFICADO: "Tipo identificado",
  EXTRAIDO: "Campos extraídos", VALIDADO: "Validações feitas", CONFERIDO: "Conferência feita",
};
const EVENT: Record<string, string> = {
  recebido: "Recebido", duplicata_exata: "Mesmo arquivo enviado de novo", download: "Original baixado",
};

type Item = { descricao: string; quantidade: string; valor_unitario: string; valor_total: string };

export function DocumentPage({ id, onBack }: { id: string; onBack: () => void }) {
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [discarding, setDiscarding] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setDoc(await api.document(id));
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível abrir o documento.");
    }
  }, [id]);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    if (!doc || !(PROCESSING.has(doc.status) || doc.status === "PRONTO" || doc.status === "APROVADO")) return;
    const t = setInterval(() => void load(), 2000);
    return () => clearInterval(t);
  }, [doc, load]);

  async function act(fn: () => Promise<DocumentDetail>) {
    setBusy(true);
    try {
      setDoc(await fn());
      setDiscarding(false);
      setReason("");
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "A ação não foi concluída.");
    } finally {
      setBusy(false);
    }
  }

  if (doc && doc.paginas > 0 && !PROCESSING.has(doc.status)) {
    return <DocumentReview doc={doc} onChange={setDoc} onBack={onBack} />;
  }

  const fields = Object.fromEntries((doc?.campos ?? []).map((f) => [f.nome, f]));
  let items: Item[] = [];
  try { items = fields.itens ? JSON.parse(fields.itens.valor) : []; } catch { items = []; }
  const reasonTone = doc?.status === "FALHOU" ? "border-bad/30 bg-bad-soft text-bad"
    : doc?.status === "DESCARTADO" ? "border-line bg-[#f7f8fa] text-ink-2" : "border-[#e7c98e] bg-warn-soft text-[#5c3d00]";

  return (
    <>
      <TopBar>
        <nav className="text-[13px] text-ink-3" aria-label="Trilha">
          <button type="button" onClick={onBack} className="hover:text-ink">Caixa de entrada</button>
          <span className="mx-2">/</span>
          <span className="font-medium text-ink">{doc ? (doc.numero ? `Documento ${doc.numero}` : doc.filename) : "…"}</span>
        </nav>
        <div className="flex-1" />
        {doc && <a href={api.fileUrl(doc.id)} className="flex h-8 items-center rounded-sm border border-line bg-white px-3.5 text-[13px] font-medium">Baixar original</a>}
      </TopBar>
      <div className="flex-1 overflow-auto px-6 py-5">
        {error && <p role="alert" className="mb-3 rounded-sm border border-bad/30 bg-bad-soft px-3 py-2 text-[13px] text-bad">{error}</p>}
        {doc && (
          <div className="num mx-auto max-w-[1100px]">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h1 className="text-[20px] font-semibold">{doc.fornecedor ?? doc.filename}</h1>
                <p className="mt-0.5 text-[13px] text-ink-3">
                  {doc.tipo === "nfe_xml" ? "NF-e" : doc.tipo === "pdf" ? "PDF" : "Arquivo"} · {doc.filename} · recebido em {formatDateTime(doc.recebido_em)}
                </p>
              </div>
              <StatusBadge status={doc.status} />
            </div>

            {doc.pendencia || (doc.status === "DESCARTADO" && doc.historico.length) ? (
              <div className={`mt-4 rounded-sm border px-3.5 py-2.5 text-[13px] ${reasonTone}`}>
                <div className="font-semibold">{doc.status === "FALHOU" ? "Por que falhou" : doc.status === "DESCARTADO" ? "Descartado" : "O que precisa de atenção"}</div>
                {(doc.pendencia ?? String(doc.historico.at(-1)?.dados.motivo ?? "")).split("; ").map((r) => <div key={r}>{r}</div>)}
              </div>
            ) : null}

            <div className="mt-5 grid gap-5 lg:grid-cols-[1.2fr_1fr]">
              <section className="rounded-sm border border-line bg-white">
                <h2 className="border-b border-line px-4 py-3 text-[13.5px] font-semibold">Campos</h2>
                {doc.campos.length === 0 ? (
                  <p className="px-4 py-6 text-[13px] text-ink-3">{PROCESSING.has(doc.status) ? "Lendo o documento…" : "Nenhum campo extraído."}</p>
                ) : (
                  <dl className="divide-y divide-line-2">
                    {FIELD_LABELS.filter(([k]) => fields[k]).map(([k, label, fmt]) => (
                      <div key={k} className="grid grid-cols-[170px_1fr] gap-3 px-4 py-2">
                        <dt className="text-[12.5px] text-ink-3">{label}</dt>
                        <dd className={`font-medium break-all ${MONO.has(k) ? "font-mono text-[12.5px]" : ""}`}>
                          {fmt(fields[k].valor)}
                          <span className="block text-[11.5px] font-normal text-ink-3 font-sans">{SOURCE[fields[k].origem] ?? fields[k].origem}</span>
                        </dd>
                      </div>
                    ))}
                  </dl>
                )}
                {items.length > 0 && (
                  <table className="w-full border-t border-line text-[12.5px]">
                    <thead><tr className="bg-[#f7f8fa] text-left text-ink-3">
                      <th className="px-4 py-2 font-medium">Item</th><th className="px-3 py-2 text-right font-medium">Qtd.</th>
                      <th className="px-3 py-2 text-right font-medium">Unitário</th><th className="px-4 py-2 text-right font-medium">Total</th>
                    </tr></thead>
                    <tbody>{items.map((it, i) => (
                      <tr key={i} className="border-t border-line-2">
                        <td className="px-4 py-2">{it.descricao}</td>
                        <td className="px-3 py-2 text-right">{Number(it.quantidade).toLocaleString("pt-BR")}</td>
                        <td className="px-3 py-2 text-right">{Number(it.valor_unitario).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 4 })}</td>
                        <td className="px-4 py-2 text-right">{formatMoney(it.valor_total)}</td>
                      </tr>))}
                    </tbody>
                  </table>
                )}
              </section>

              <div className="space-y-5">
                <section className="rounded-sm border border-line bg-white">
                  <h2 className="border-b border-line px-4 py-3 text-[13.5px] font-semibold">Validações</h2>
                  {doc.validacoes.length === 0 ? <p className="px-4 py-6 text-[13px] text-ink-3">Ainda não validado.</p> : (
                    <ul className="divide-y divide-line-2">
                      {doc.validacoes.map((v) => (
                        <li key={v.codigo} className="flex gap-2.5 px-4 py-2 text-[13px]">
                          <span aria-hidden className={v.passou ? "text-ok" : v.bloqueia ? "text-bad" : "text-warn"}>{v.passou ? "✓" : v.bloqueia ? "✕" : "!"}</span>
                          <span className={v.passou ? "" : v.bloqueia ? "text-bad" : "text-warn"}>
                            {v.mensagem}
                            {!v.passou && <span className="sr-only">{v.bloqueia ? " (bloqueia)" : " (aviso)"}</span>}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>

                <section className="rounded-sm border border-line bg-white">
                  <h2 className="border-b border-line px-4 py-3 text-[13.5px] font-semibold">Histórico</h2>
                  <ol className="px-4 py-2">
                    {doc.historico.map((h, i) => (
                      <li key={i} className="grid grid-cols-[86px_1fr] gap-2 py-1.5 text-[12.5px]">
                        <span className="text-ink-3">{formatDateTime(h.em)}</span>
                        <span>
                          {h.evento === "transicao" && h.para
                            ? (STEP[h.para] ?? <StatusBadge status={h.para} />)
                            : EVENT[h.evento] ?? h.evento}
                          <span className="text-ink-3"> · {h.autor}</span>
                          {typeof h.dados.erp_id === "number" && <span className="text-ink-3"> · lançamento {h.dados.erp_id} no ERP</span>}
                        </span>
                      </li>
                    ))}
                  </ol>
                </section>

                {doc.status !== "LANCADO" && doc.status !== "DESCARTADO" && (
                  <section className="flex flex-wrap items-start gap-2">
                    {doc.status === "FALHOU" && (
                      <button type="button" disabled={busy} onClick={() => void act(() => api.reprocess(doc.id))}
                        className="h-8 rounded-sm bg-blue px-3.5 text-[13px] font-medium text-white disabled:opacity-60">Reprocessar</button>
                    )}
                    {!discarding ? (
                      <button type="button" onClick={() => setDiscarding(true)}
                        className="h-8 rounded-sm border border-line bg-white px-3.5 text-[13px] font-medium">Descartar</button>
                    ) : (
                      <form className="w-full space-y-2 rounded-sm border border-line bg-white p-3"
                        onSubmit={(e) => { e.preventDefault(); void act(() => api.discard(doc.id, reason)); }}>
                        <label className="block text-[13px] font-medium">
                          Por que descartar?
                          <textarea required value={reason} onChange={(e) => setReason(e.target.value)} rows={2}
                            className="mt-1 block w-full rounded-sm border border-line px-2.5 py-1.5 text-[13px] font-normal" />
                        </label>
                        <div className="flex gap-2">
                          <button type="submit" disabled={busy || !reason.trim()} className="h-8 rounded-sm bg-bad px-3.5 text-[13px] font-medium text-white disabled:opacity-60">Descartar documento</button>
                          <button type="button" onClick={() => setDiscarding(false)} className="h-8 px-3 text-[13px] text-ink-2">Cancelar</button>
                        </div>
                      </form>
                    )}
                  </section>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
