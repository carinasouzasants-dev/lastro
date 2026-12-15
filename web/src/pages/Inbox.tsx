import { useCallback, useEffect, useRef, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { TopBar } from "../components/Shell";
import { api, ApiError } from "../lib/api";
import { formatCnpj, formatDate, formatDateTime, formatMoney, PROCESSING } from "../lib/format";
import type { DocumentList, Tab } from "../types";

const TABS: [Tab, string][] = [
  ["todos", "Todos"], ["acao", "Precisam de ação"], ["prontos", "Prontos para lançar"],
  ["lancados", "Lançados"], ["falhas", "Falhas"], ["descartados", "Descartados"],
];
const TYPE: Record<string, string> = {
  nfe_xml: "NF-e", nfe_pdf: "NF-e", nfse: "NFS-e", boleto: "Boleto", fatura: "Fatura", pdf: "PDF", desconhecido: "?",
};

type Notice = { tone: "ok" | "warn" | "bad"; text: string };

export function Inbox({ onOpen, onCounts }: { onOpen: (id: string) => void; onCounts?: (c: DocumentList["contagem"]) => void }) {
  const [tab, setTab] = useState<Tab>("todos");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [data, setData] = useState<DocumentList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notices, setNotices] = useState<Notice[]>([]);
  const [uploading, setUploading] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      const d = await api.documents(tab, query);
      setData(d);
      onCounts?.(d.contagem);
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível carregar os documentos.");
    }
  }, [tab, query, onCounts]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const t = setTimeout(() => setQuery(q.trim()), 300);
    return () => clearTimeout(t);
  }, [q]);
  const processing = data?.itens.some((d) => PROCESSING.has(d.status) || d.status === "APROVADO" || d.status === "PRONTO") ?? false;
  useEffect(() => {
    if (!processing) return;
    const t = setInterval(() => void load(), 2000);
    return () => clearInterval(t);
  }, [processing, load]);

  async function upload(files: File[]) {
    if (!files.length) return;
    setUploading(true);
    try {
      const r = await api.upload(files);
      const next: Notice[] = [];
      const fresh = r.aceitos.filter((a) => !a.duplicado);
      if (fresh.length) next.push({ tone: "ok", text: `${fresh.length} documento(s) recebido(s). O processamento começou.` });
      r.aceitos.filter((a) => a.duplicado).forEach((a) =>
        next.push({ tone: "warn", text: `${a.filename} já tinha sido recebido. Nada foi criado de novo.` }));
      r.recusados.forEach((x) => next.push({ tone: "bad", text: `${x.filename}: ${x.motivo}` }));
      await load(); // a lista já aparece com os documentos novos quando o aviso surge
      setNotices(next);
    } catch (e) {
      setNotices([{ tone: "bad", text: e instanceof ApiError ? e.message : "Falha no envio." }]);
    } finally {
      setUploading(false);
      if (input.current) input.current.value = "";
    }
  }

  return (
    <>
      <TopBar>
        <span className="text-[13px] font-medium">Caixa de entrada</span>
        <div className="flex-1" />
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Buscar"
          placeholder="Buscar por fornecedor, CNPJ, número ou arquivo"
          className="h-8 w-[320px] rounded-sm border border-line px-2.5 text-[13px] max-lg:w-48" />
        <input ref={input} data-testid="upload-input" type="file" multiple accept=".pdf,.xml,application/pdf,application/xml,text/xml"
          className="hidden" onChange={(e) => void upload(Array.from(e.target.files ?? []))} />
        <button type="button" onClick={() => input.current?.click()} disabled={uploading}
          className="h-8 rounded-sm bg-blue px-3.5 text-[13px] font-medium text-white disabled:opacity-60">
          {uploading ? "Enviando…" : "Enviar documentos"}
        </button>
      </TopBar>
      <div className="flex-1 overflow-auto px-6 py-5">
        <h1 className="text-[20px] font-semibold">Caixa de entrada</h1>
        <p className="mt-0.5 text-[13px] text-ink-3">Notas fiscais e boletos enviados ao financeiro. XML de NF-e é lido automaticamente.</p>

        {notices.length > 0 && (
          <ul className="mt-3 space-y-1.5" aria-live="polite">
            {notices.map((n, i) => (
              <li key={i} className={`rounded-sm border px-3 py-2 text-[13px] ${
                n.tone === "ok" ? "border-ok/25 bg-ok-soft text-ok" : n.tone === "warn" ? "border-warn/25 bg-warn-soft text-warn" : "border-bad/25 bg-bad-soft text-bad"}`}>
                {n.text}
              </li>
            ))}
          </ul>
        )}

        <div role="tablist" className="mt-4 flex border-b border-line">
          {TABS.map(([key, label]) => (
            <button key={key} role="tab" aria-selected={tab === key} type="button" onClick={() => setTab(key)}
              className={`-mb-px border-b-2 px-3.5 py-2.5 text-[13.5px] whitespace-nowrap ${
                tab === key ? "border-blue font-medium text-blue" : "border-transparent text-ink-2"}`}>
              {label}<span className="num ml-1.5 text-[12.5px] opacity-80">{data?.contagem[key] ?? 0}</span>
            </button>
          ))}
        </div>

        {error && <p role="alert" className="mt-3 text-[13px] text-bad">{error}</p>}

        <div className="mt-3 overflow-x-auto rounded-sm border border-line bg-white">
          <table className="num w-full border-collapse text-[13px]">
            <thead>
              <tr className="bg-[#f7f8fa] text-left text-[12px] text-ink-3">
                {["Recebido", "Tipo", "Fornecedor", "Número", "Valor (R$)", "Vencimento", "Situação", "Pendência"].map((h) => (
                  <th key={h} className={`border-b border-line px-3 py-2.5 font-medium whitespace-nowrap ${h === "Valor (R$)" ? "text-right" : ""}`}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data?.itens.map((d) => (
                <tr key={d.id} onClick={() => onOpen(d.id)} className="cursor-pointer border-b border-line-2 last:border-0 hover:bg-blue-soft">
                  <td className="px-3 py-2.5 whitespace-nowrap">{formatDateTime(d.recebido_em)}</td>
                  <td className="px-3 py-2.5"><span className="rounded-[3px] border border-line px-1.5 py-px text-[12px] text-ink-2">{d.tipo ? TYPE[d.tipo] ?? d.tipo : "—"}</span></td>
                  <td className="px-3 py-2.5">
                    <button type="button" className="text-left font-medium" onClick={(e) => { e.stopPropagation(); onOpen(d.id); }}>
                      {d.fornecedor ?? d.filename}
                    </button>
                    <div className="font-mono text-[12px] text-ink-3">{d.fornecedor_cnpj ? formatCnpj(d.fornecedor_cnpj) : d.filename}</div>
                  </td>
                  <td className="px-3 py-2.5">{d.numero ?? "—"}</td>
                  <td className="px-3 py-2.5 text-right">{formatMoney(d.valor)}</td>
                  <td className="px-3 py-2.5">{formatDate(d.vencimento)}</td>
                  <td className="px-3 py-2.5"><StatusBadge status={d.status} /></td>
                  <td className="max-w-[280px] px-3 py-2.5 text-[12.5px] text-ink-2">{d.pendencia ?? ""}</td>
                </tr>
              ))}
              {data && data.itens.length === 0 && (
                <tr><td colSpan={8} className="px-3 py-10 text-center text-ink-3">
                  {query ? "Nada encontrado para essa busca." : tab === "todos"
                    ? "Nenhum documento ainda. Use “Enviar documentos” para começar."
                    : "Nada nesta aba."}
                </td></tr>
              )}
            </tbody>
          </table>
          {data && data.total > data.itens.length && (
            <div className="border-t border-line bg-[#fafbfc] px-3 py-2.5 text-[12.5px] text-ink-3">
              Mostrando {data.itens.length} de {data.total}
            </div>
          )}
        </div>
      </div>
    </>
  );
}
