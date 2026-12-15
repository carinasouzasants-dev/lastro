import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { DocumentDetail } from "../types";
import { DocumentReview } from "./DocumentReview";

const doc: DocumentDetail = {
  id: "d1", filename: "nfse.pdf", recebido_em: "2026-12-15T12:42:00+00:00", tipo: "nfse",
  fornecedor: "CONTABILIDADE RIBEIRO & SÁ LTDA", fornecedor_cnpj: "27361584000187", numero: "4821", valor: null,
  vencimento: "2027-01-10", status: "EM_REVISAO", pendencia: "Não achei no documento: valor do serviço (R$ 4.810,00).",
  tamanho: 1000, origem: "upload", paginas: 1,
  campos: [
    { nome: "valor_servico", valor: "4810.00", origem: "modelo", tipo: "money", pagina: null, caixa: null, evidencia: null, obrigatorio: true },
    { nome: "emitente_cnpj", valor: "27361584000187", origem: "modelo", tipo: "cnpj", pagina: 0, caixa: { x0: 0.1, y0: 0.1, x1: 0.3, y1: 0.12 }, evidencia: "27.361.584/0001-87", obrigatorio: true },
  ],
  validacoes: [{ codigo: "evidencia", passou: false, bloqueia: true, mensagem: "Não achei no documento: valor do serviço (R$ 4.810,00).", campos: ["valor_servico"] }],
  historico: [],
};

function respond(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status });
}

test("clicar no campo seleciona a caixa", async () => {
  render(<DocumentReview doc={doc} onChange={() => {}} onBack={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: /^CNPJ do emitente/ }));
  expect(screen.getByTestId("box-emitente_cnpj").dataset.selected).toBe("true");
});

test("corrigir envia o valor e mostra o erro da API", async () => {
  const fetchMock = vi.fn().mockResolvedValue(respond(422, { detail: "Valor inválido para valor do serviço." }));
  globalThis.fetch = fetchMock as typeof fetch;
  render(<DocumentReview doc={doc} onChange={() => {}} onBack={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: /^Valor do serviço/ }));
  await userEvent.click(screen.getByRole("button", { name: "Corrigir campo" }));
  const input = screen.getByLabelText("Novo valor para Valor do serviço");
  await userEvent.clear(input);
  await userEvent.type(input, "abc{Enter}");
  expect(fetchMock).toHaveBeenCalledWith("/api/documents/d1/campos/valor_servico", expect.objectContaining({ method: "PATCH", body: JSON.stringify({ valor: "abc" }) }));
  expect(await screen.findByText("Valor inválido para valor do serviço.")).toBeInTheDocument();
});

test("aprovar pede confirmação antes de lançar", async () => {
  const fetchMock = vi.fn();
  globalThis.fetch = fetchMock as typeof fetch;
  render(<DocumentReview doc={doc} onChange={() => {}} onBack={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: "Aprovar e lançar" }));
  expect(fetchMock).not.toHaveBeenCalled();
  expect(screen.getByText(/Lançar no ERP a nota 4821 de CONTABILIDADE RIBEIRO & SÁ LTDA\?/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));
  expect(screen.queryByText(/Lançar no ERP/)).toBeNull();
});

test("a tecla A não aprova", async () => {
  const fetchMock = vi.fn();
  globalThis.fetch = fetchMock as typeof fetch;
  render(<DocumentReview doc={doc} onChange={() => {}} onBack={() => {}} />);
  await userEvent.keyboard("a");
  expect(fetchMock).not.toHaveBeenCalled();
});

test("não consta no documento limpa o campo", async () => {
  const fetchMock = vi.fn().mockResolvedValue(respond(200, doc));
  globalThis.fetch = fetchMock as typeof fetch;
  render(<DocumentReview doc={doc} onChange={() => {}} onBack={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: /^Valor do serviço/ }));
  await userEvent.click(screen.getByRole("button", { name: "Corrigir campo" }));
  await userEvent.click(screen.getByRole("button", { name: "Não consta no documento" }));
  expect(fetchMock).toHaveBeenCalledWith("/api/documents/d1/campos/valor_servico", expect.objectContaining({ body: JSON.stringify({ valor: "" }) }));
});

test("tipo que o sistema não lê não mostra aprovar", () => {
  render(<DocumentReview doc={{ ...doc, tipo: "boleto" }} onChange={() => {}} onBack={() => {}} />);
  expect(screen.queryByRole("button", { name: "Aprovar e lançar" })).toBeNull();
  expect(screen.getByRole("button", { name: "Reprocessar" })).toBeInTheDocument();
});

test("aprovar recusado mostra o motivo", async () => {
  globalThis.fetch = vi.fn().mockResolvedValue(respond(409, { detail: "Não dá para aprovar: A nota é para outra empresa (27.361.584/0001-87)." })) as typeof fetch;
  render(<DocumentReview doc={doc} onChange={() => {}} onBack={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: "Aprovar e lançar" }));
  await userEvent.click(screen.getByRole("button", { name: "Confirmar lançamento" }));
  expect(await screen.findByText(/Não dá para aprovar/)).toBeInTheDocument();
});
