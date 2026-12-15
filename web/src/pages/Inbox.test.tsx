import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Inbox } from "./Inbox";

const empty = { itens: [], total: 0, contagem: { todos: 0, acao: 0, prontos: 0, lancados: 0, falhas: 0, descartados: 0 } };

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status });
}

test("mostra o recusado com o motivo da API", async () => {
  globalThis.fetch = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
    if (String(url).startsWith("/api/documents") && init?.method === "POST") {
      return json({ aceitos: [], recusados: [{ filename: "foto.png", motivo: "Não é PDF nem XML." }] });
    }
    return json(empty);
  }) as typeof fetch;
  render(<Inbox onOpen={() => {}} />);
  // o seletor do navegador filtra por tipo, mas arrastar ou renomear passa; quem decide é a API
  const file = new File(["x"], "foto.png", { type: "image/png" });
  await userEvent.setup({ applyAccept: false }).upload(screen.getByTestId("upload-input"), file);
  expect(await screen.findByText(/foto\.png: Não é PDF nem XML\./)).toBeInTheDocument();
});

test("avisa quando o arquivo já tinha sido recebido", async () => {
  globalThis.fetch = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === "POST") {
      return json({ aceitos: [{ id: "1", filename: "nota.xml", status: "LANCADO", duplicado: true }], recusados: [] });
    }
    return json(empty);
  }) as typeof fetch;
  render(<Inbox onOpen={() => {}} />);
  await userEvent.upload(screen.getByTestId("upload-input"), new File(["<a/>"], "nota.xml"));
  expect(await screen.findByText(/nota\.xml já tinha sido recebido/)).toBeInTheDocument();
});

test("linha da tabela com dados formatados", async () => {
  globalThis.fetch = vi.fn(async () =>
    json({
      ...empty,
      total: 1,
      contagem: { ...empty.contagem, todos: 1, acao: 1 },
      itens: [{
        id: "a", filename: "nota.xml", recebido_em: "2026-12-15T12:42:00+00:00", tipo: "nfe_xml",
        fornecedor: "Metalúrgica Vale Norte Ltda", fornecedor_cnpj: "09182736000100", numero: "118204",
        valor: "38920.50", vencimento: "2027-01-14", status: "EM_REVISAO",
        pendencia: "Fornecedor sem cadastro no ERP.",
      }],
    }),
  ) as typeof fetch;
  render(<Inbox onOpen={() => {}} />);
  expect(await screen.findByText("38.920,50")).toBeInTheDocument();
  expect(screen.getByText("09.182.736/0001-00")).toBeInTheDocument();
  expect(screen.getByText("Fornecedor sem cadastro no ERP.")).toBeInTheDocument();
  expect(screen.getByText("Em revisão")).toBeInTheDocument();
});
