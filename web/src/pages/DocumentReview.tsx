import { useEffect, useMemo, useState } from "react";
import { PdfViewer } from "../components/PdfViewer";
import { StatusBadge } from "../components/StatusBadge";
import { TopBar } from "../components/Shell";
import { api, ApiError } from "../lib/api";
import { editable, GROUPS, label, MONO_KINDS, origin, show } from "../lib/fields";
import { formatDateTime } from "../lib/format";
import type { DocumentDetail } from "../types";

type Tab = "campos" | "validacoes" | "historico";
const TYPE: Record<string, string> = { nfse: "NFS-e", nfe_pdf: "NF-e (DANFE)" };
const STEP: Record<string, string> = {
  RECEBIDO: "Enviado para reprocessar", LIDO: "Arquivo lido", CLASSIFICADO: "Tipo identificado",
  EXTRAIDO: "Campos lidos pelo modelo", VALIDADO: "Validações feitas", CONFERIDO: "Conferência feita",
};
const EVENT: Record<string, string> = {
  recebido: "Recebido", duplicata_exata: "Mesmo arquivo enviado de novo", download: "Original baixado",
  campo_corrigido: "Campo corrigido",
};

function typing(e: KeyboardEvent) {
  const t = e.target as HTMLElement | null;
  return !!t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable);
}

export function DocumentReview({ doc, onChange, onBack }: {
  doc: DocumentDetail; onChange: (d: DocumentDetail) => void; onBack: () => void;
}) {
  const [tab, setTab] = useState<Tab>("campos");
  const [selected, setSelected] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [discarding, setDiscarding] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [reason, setReason] = useState("");

  const byName = useMemo(() => Object.fromEntries(doc.campos.map((f) => [f.nome, f])), [doc.campos]);
  const warn = useMemo(() => new Set(doc.validacoes.filter((v) => !v.passou && v.bloqueia).flatMap((v) => v.campos)), [doc.validacoes]);
  const canEdit = doc.status === "EM_REVISAO";
  const readable = doc.tipo === "nfse" || doc.tipo === "nfe_pdf";

  function startEdit(nome: string | null) {
    if (!nome || !canEdit || !byName[nome]) return;
    setSelected(nome);
    setEditing(nome);
    setDraft(editable(byName[nome]));
    setFieldError(null);
  }

  async function save(value: string = draft) {
    if (!editing) return;
    setBusy(true);
    try {
      onChange(await api.patchField(doc.id, editing, value));
      setEditing(null);
      setFieldError(null);
    } catch (e) {
      setFieldError(e instanceof ApiError ? e.message : "Não foi possível salvar.");
    } finally {
      setBusy(false);
    }
  }

  async function reprocess() {
    setBusy(true);
    setError(null);
    try {
      onChange(await api.reprocess(doc.id));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível reprocessar.");
    } finally {
      setBusy(false);
    }
  }

  async function approve() {
    setBusy(true);
    setError(null);
    setConfirming(false);
    try {
      onChange(await api.approve(doc.id));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "A aprovação não foi concluída.");
    } finally {
      setBusy(false);
    }
  }

  async function discard() {
    setBusy(true);
    setError(null);
    try {
      onChange(await api.discard(doc.id, reason));
      setDiscarding(false);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "O descarte não foi concluído.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      // Só "E" tem atalho. Lançar no ERP não tem volta, então aprovar é sempre botão com confirmação.
      if (typing(e) || e.repeat || e.ctrlKey || e.metaKey || e.altKey || editing || discarding || confirming) return;
      if (e.key === "e" || e.key === "E") { e.preventDefault(); startEdit(selected); }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const reasons = doc.pendencia?.split("; ") ?? [];
  return (
    <>
      <TopBar>
        <nav className="text-[13px] text-ink-3" aria-label="Trilha">
          <button type="button" onClick={onBack} className="hover:text-ink">Caixa de entrada</button>
          <span className="mx-2">/</span>
          <span className="font-medium text-ink">{TYPE[doc.tipo ?? ""] ?? "Documento"} {doc.numero ?? ""}</span>
        </nav>
        <div className="flex-1" />
        <a href={api.fileUrl(doc.id)} className="flex h-8 items-center rounded-sm border border-line bg-white px-3.5 text-[13px] font-medium">Baixar original</a>
      </TopBar>
      <div className="grid min-h-0 flex-1 grid-cols-[1fr_440px] max-lg:grid-cols-1">
        <div className="min-h-0 border-r border-line max-lg:h-[60vh]">
          <PdfViewer docId={doc.id} pages={doc.paginas} fields={doc.campos} selected={selected} warn={warn}
            onSelect={(n) => { setSelected(n); setTab("campos"); }} />
        </div>
        <aside className="num flex min-h-0 flex-col bg-white">
          <div className="border-b border-line px-5 pt-4">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h1 className="truncate text-[16px] font-semibold">{doc.fornecedor ?? doc.filename}</h1>
                <p className="text-[12.5px] text-ink-3">{doc.filename}, recebido em {formatDateTime(doc.recebido_em)}</p>
              </div>
              <StatusBadge status={doc.status} />
            </div>
            <div role="tablist" className="mt-3 flex">
              {([["campos", "Campos"], ["validacoes", "Validações"], ["historico", "Histórico"]] as [Tab, string][]).map(([k, l]) => (
                <button key={k} role="tab" type="button" aria-selected={tab === k} onClick={() => setTab(k)}
                  className={`-mb-px border-b-2 px-3 py-2 text-[13.5px] whitespace-nowrap ${tab === k ? "border-blue font-medium text-blue" : "border-transparent text-ink-2"}`}>
                  {l}{k === "validacoes" && <span className="ml-1.5 text-[12px] opacity-80">{doc.validacoes.filter((v) => v.passou).length} de {doc.validacoes.length}</span>}
                </button>
              ))}
            </div>
          </div>
          <div className="min-h-0 flex-1 overflow-auto px-5 py-4">
            {reasons.length > 0 && (
              <div className="mb-4 rounded-sm border border-[#e7c98e] bg-warn-soft px-3 py-2.5 text-[12.5px] text-[#5c3d00]" role="status">
                <div className="mb-0.5 font-semibold text-[#7a4e00]">{doc.status === "FALHOU" ? "Por que falhou" : "O que precisa de atenção"}</div>
                {reasons.map((r) => <div key={r}>{r}</div>)}
              </div>
            )}
            {error && <p role="alert" className="mb-3 rounded-sm border border-bad/30 bg-bad-soft px-3 py-2 text-[12.5px] text-bad">{error}</p>}

            {tab === "campos" && GROUPS.map(([group, names]) => {
              const present = names.filter((n) => byName[n]);
              if (!present.length) return null;
              return (
                <div key={group}>
                  <div className="mt-3 mb-1 text-[12px] font-semibold text-ink-2 first:mt-0">{group}</div>
                  {present.map((n) => {
                    const f = byName[n];
                    const isWarn = warn.has(n);
                    const isSel = selected === n;
                    return (
                      <div key={n} className={`rounded-[3px] ${isSel ? "bg-blue-soft shadow-[inset_3px_0_0_var(--color-blue)]" : isWarn ? "bg-warn-soft" : ""}`}>
                        <button type="button" onClick={() => setSelected(n)} onDoubleClick={() => startEdit(n)}
                          className="grid w-full grid-cols-[130px_1fr_18px] items-center gap-2 px-2 py-1.5 text-left">
                          <span className="text-[12.5px] text-ink-3">{label(n)}</span>
                          <span className={`font-medium break-all ${MONO_KINDS.has(f.tipo) ? "font-mono text-[12.5px]" : ""}`}>
                            {show(f)}
                            <span className="block font-sans text-[11.5px] font-normal text-ink-3">{origin(f)}</span>
                          </span>
                          <span aria-hidden className={isWarn ? "text-[#b7790a]" : "text-ok"}>{isWarn ? "!" : f.valor ? "✓" : ""}</span>
                        </button>
                        {editing === n && (
                          <form className="px-2 pb-2" onSubmit={(e) => { e.preventDefault(); void save(); }}>
                            <input autoFocus value={draft} onChange={(e) => setDraft(e.target.value)} aria-label={`Novo valor para ${label(n)}`}
                              onKeyDown={(e) => { if (e.key === "Escape") setEditing(null); }}
                              className="h-8 w-full rounded-sm border border-blue px-2 text-[13px]" />
                            {fieldError && <p role="alert" className="mt-1 text-[12px] text-bad">{fieldError}</p>}
                            <div className="mt-1 flex items-center justify-between">
                              <p className="text-[11.5px] text-ink-3">Enter salva, Esc cancela.</p>
                              <button type="button" onClick={() => void save("")} className="text-[12px] text-blue hover:underline">
                                Não consta no documento
                              </button>
                            </div>
                          </form>
                        )}
                      </div>
                    );
                  })}
                </div>
              );
            })}

            {tab === "validacoes" && (
              <ul className="divide-y divide-line-2">
                {doc.validacoes.map((v) => (
                  <li key={v.codigo} className="flex gap-2.5 py-2 text-[13px]">
                    <span aria-hidden className={v.passou ? "text-ok" : v.bloqueia ? "text-bad" : "text-warn"}>{v.passou ? "✓" : v.bloqueia ? "✕" : "!"}</span>
                    <span className={v.passou ? "" : v.bloqueia ? "text-bad" : "text-warn"}>{v.mensagem}</span>
                  </li>
                ))}
              </ul>
            )}

            {tab === "historico" && (
              <ol>
                {doc.historico.map((h, i) => (
                  <li key={i} className="grid grid-cols-[82px_1fr] gap-2 py-1.5 text-[12.5px]">
                    <span className="text-ink-3">{formatDateTime(h.em)}</span>
                    <span>
                      {h.evento === "transicao" && h.para ? (STEP[h.para] ?? <StatusBadge status={h.para} />) : EVENT[h.evento] ?? h.evento}
                      {h.evento === "campo_corrigido" && (
                        <span className="text-ink-3"> · {label(String(h.dados.campo))}: {h.dados.antes ? show({ valor: String(h.dados.antes), tipo: byName[String(h.dados.campo)]?.tipo ?? "text" }) : "vazio"} → {show({ valor: String(h.dados.depois), tipo: byName[String(h.dados.campo)]?.tipo ?? "text" })}</span>
                      )}
                      <span className="text-ink-3"> · {h.autor}</span>
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </div>
          {canEdit && discarding && (
            <form className="space-y-2 border-t border-line bg-[#fafbfc] px-5 py-3" onSubmit={(e) => { e.preventDefault(); void discard(); }}>
              <label className="block text-[13px] font-medium">
                Por que descartar?
                <textarea autoFocus required rows={2} value={reason} onChange={(e) => setReason(e.target.value)}
                  className="mt-1 block w-full rounded-sm border border-line px-2.5 py-1.5 text-[13px] font-normal" />
              </label>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setDiscarding(false)} className="h-8 px-3 text-[13px] text-ink-2">Cancelar</button>
                <button type="submit" disabled={busy || !reason.trim()} className="h-8 rounded-sm bg-bad px-3.5 text-[13px] font-medium text-white disabled:opacity-60">Descartar documento</button>
              </div>
            </form>
          )}
          {canEdit && confirming && (
            <div className="space-y-2 border-t border-line bg-[#fafbfc] px-5 py-3">
              <p className="text-[13px]">
                Lançar no ERP a nota {doc.numero} de {doc.fornecedor}? Depois de lançada, ela não pode ser descartada.
              </p>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setConfirming(false)} className="h-8 px-3 text-[13px] text-ink-2">Cancelar</button>
                <button type="button" autoFocus disabled={busy} onClick={() => void approve()}
                  className="h-8 rounded-sm bg-blue px-3.5 text-[13px] font-medium text-white disabled:opacity-60">Confirmar lançamento</button>
              </div>
            </div>
          )}
          {canEdit && !readable && !discarding && (
            <div className="flex justify-end gap-2 border-t border-line bg-[#fafbfc] px-5 py-3">
              <button type="button" onClick={() => setDiscarding(true)} className="mr-auto h-8 px-2 text-[13px] text-ink-2">Descartar</button>
              <button type="button" disabled={busy} onClick={() => void reprocess()}
                className="h-8 rounded-sm bg-blue px-3.5 text-[13px] font-medium text-white disabled:opacity-60">Reprocessar</button>
            </div>
          )}
          {canEdit && readable && !discarding && !confirming && (
            <div className="flex justify-end gap-2 border-t border-line bg-[#fafbfc] px-5 py-3">
              <button type="button" onClick={() => setDiscarding(true)} className="mr-auto h-8 px-2 text-[13px] text-ink-2">Descartar</button>
              <button type="button" disabled={!selected} onClick={() => startEdit(selected)} aria-label="Corrigir campo" aria-keyshortcuts="E"
                className="flex h-8 items-center gap-1.5 rounded-sm border border-line bg-white px-3.5 text-[13px] font-medium disabled:opacity-50">
                Corrigir campo <kbd className="rounded-[3px] border border-b-2 border-line px-1 font-mono text-[11px] text-ink-3">E</kbd>
              </button>
              <button type="button" disabled={busy} onClick={() => setConfirming(true)}
                className="flex h-8 items-center rounded-sm bg-blue px-3.5 text-[13px] font-medium text-white disabled:opacity-60">
                Aprovar e lançar
              </button>
            </div>
          )}
        </aside>
      </div>
    </>
  );
}
