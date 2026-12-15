import { PROCESSING } from "../lib/format";

const LABELS: Record<string, string> = {
  EM_REVISAO: "Em revisão",
  AGUARDANDO_APROVACAO: "Aguardando aprovação",
  PRONTO: "Pronto para lançar",
  APROVADO: "Aprovado",
  LANCADO: "Lançado",
  FALHOU: "Falhou",
  DESCARTADO: "Descartado",
};

const TONE: Record<string, string> = {
  EM_REVISAO: "text-warn [--dot:var(--color-warn-dot)]",
  AGUARDANDO_APROVACAO: "text-blue [--dot:var(--color-blue)]",
  PRONTO: "text-ok [--dot:var(--color-ok)]",
  APROVADO: "text-ok [--dot:var(--color-ok)]",
  LANCADO: "text-ok [--dot:var(--color-ok)]",
  FALHOU: "text-bad [--dot:var(--color-bad)]",
  DESCARTADO: "text-ink-2 [--dot:#98a2b3]",
};

export function statusLabel(status: string): string {
  return PROCESSING.has(status) ? "Processando" : (LABELS[status] ?? status);
}

export function StatusBadge({ status }: { status: string }) {
  const tone = PROCESSING.has(status) ? "text-ink-2 [--dot:#98a2b3]" : (TONE[status] ?? "text-ink-2");
  return (
    <span className={`inline-flex items-center gap-1.5 text-[12.5px] font-medium whitespace-nowrap ${tone}`}>
      <i className={`inline-block size-[7px] rounded-full bg-(--dot) ${PROCESSING.has(status) ? "animate-pulse" : ""}`} />
      {statusLabel(status)}
    </span>
  );
}
