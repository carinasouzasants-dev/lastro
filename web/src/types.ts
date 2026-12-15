export type User = { id: number; name: string; email: string; role: "analista" | "aprovador" | "admin" };
export type Company = { nome: string; cnpj: string; versao: string };

export type Tab = "todos" | "acao" | "prontos" | "lancados" | "falhas" | "descartados";

export type DocumentRow = {
  id: string;
  filename: string;
  recebido_em: string;
  tipo: string | null;
  fornecedor: string | null;
  fornecedor_cnpj: string | null;
  numero: string | null;
  valor: string | null;
  vencimento: string | null;
  status: string;
  pendencia: string | null;
};

export type DocumentList = { itens: DocumentRow[]; total: number; contagem: Record<Tab, number> };

export type DocumentDetail = DocumentRow & {
  tamanho: number;
  origem: string;
  paginas: number;
  campos: Field[];
  validacoes: { codigo: string; passou: boolean; bloqueia: boolean; mensagem: string; campos: string[] }[];
  historico: { evento: string; de: string | null; para: string | null; autor: string; em: string; dados: Record<string, unknown> }[];
};

export type UploadResult = {
  aceitos: { id: string; filename: string; status: string; duplicado: boolean }[];
  recusados: { filename: string; motivo: string }[];
};

export type Box = { x0: number; y0: number; x1: number; y1: number };
export type Field = {
  nome: string;
  valor: string;
  origem: string;
  tipo: string;
  pagina: number | null;
  caixa: Box | null;
  evidencia: string | null;
  obrigatorio: boolean;
};
