import type { Field } from "../types";
import { formatCnpj, formatDate, formatMoney } from "./format";

export const LABELS: Record<string, string> = {
  emitente_nome: "Emitente", emitente_cnpj: "CNPJ do emitente", destinatario_cnpj: "CNPJ do destinatário",
  numero: "Número", serie: "Série", chave: "Chave de acesso", emissao: "Emissão", vencimento: "Vencimento",
  codigo_servico: "Código do serviço", valor_produtos: "Valor dos produtos", valor_total: "Valor total",
  valor_servico: "Valor do serviço", valor_liquido: "Valor líquido", iss_retido: "ISS retido", irrf: "IRRF",
  pis: "PIS", cofins: "COFINS", csll: "CSLL", inss: "INSS",
};

export const GROUPS: [string, string[]][] = [
  ["Emitente", ["emitente_nome", "emitente_cnpj"]],
  ["Documento", ["numero", "serie", "chave", "emissao", "vencimento", "codigo_servico", "destinatario_cnpj"]],
  ["Valores", ["valor_produtos", "valor_total", "valor_servico", "valor_liquido"]],
  ["Retenções", ["iss_retido", "irrf", "pis", "cofins", "csll", "inss"]],
];

export const MONO_KINDS = new Set(["cnpj", "key"]);

export function label(nome: string): string {
  return LABELS[nome] ?? nome;
}

export function show(f: Pick<Field, "valor" | "tipo">): string {
  if (!f.valor) return "—";
  switch (f.tipo) {
    case "money": return `R$ ${formatMoney(f.valor)}`;
    case "date": return formatDate(f.valor);
    case "cnpj": return formatCnpj(f.valor);
    case "key": return f.valor.replace(/(\d{4})(?=\d)/g, "$1 ");
    default: return f.valor;
  }
}

export function origin(f: Field): string {
  if (f.origem === "xml") return "XML da NF-e";
  if (f.origem === "pessoa") return "Corrigido na revisão";
  if (!f.valor) return "Não encontrado pelo modelo";
  if (f.pagina == null) return "Lido pelo modelo, mas não achado no documento";
  return `Lido pelo modelo, página ${f.pagina + 1}`;
}

/** Valor que a pessoa digita para corrigir: no formato que ela leria no papel. */
export function editable(f: Field): string {
  if (!f.valor) return "";
  if (f.tipo === "money") return formatMoney(f.valor);
  if (f.tipo === "date") return formatDate(f.valor);
  if (f.tipo === "cnpj") return formatCnpj(f.valor);
  return f.valor;
}
