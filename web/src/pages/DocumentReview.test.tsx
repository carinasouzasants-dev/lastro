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

test("aprovar recusado mostra o motivo", async () => {
  globalThis.fetch = vi.fn().mockResolvedValue(respond(409, { detail: "Não dá para aprovar: A nota é para outra empresa (27.361.584/0001-87)." })) as typeof fetch;
  render(<DocumentReview doc={doc} onChange={() => {}} onBack={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: /Aprovar e lançar/ }));
  expect(await screen.findByText(/Não dá para aprovar/)).toBeInTheDocument();
});
