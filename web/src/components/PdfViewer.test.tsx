import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { Field } from "../types";
import { PdfViewer } from "./PdfViewer";

const field = (over: Partial<Field>): Field => ({
  nome: "valor_servico", valor: "4180.00", origem: "modelo", tipo: "money", pagina: 0,
  caixa: { x0: 0.1, y0: 0.2, x1: 0.3, y1: 0.25 }, evidencia: "R$ 4.180,00", obrigatorio: true, ...over,
});

test("caixa posicionada pelas coordenadas da página", () => {
  render(<PdfViewer docId="d" pages={1} fields={[field({})]} selected={null} warn={new Set()} onSelect={() => {}} />);
  const box = screen.getByTestId("box-valor_servico");
  expect(box.style.left).toBe("10%");
  expect(box.style.top).toBe("20%");
  expect(box.style.width).toBe("20%");
  expect(box.style.height).toBe("5%");
});

test("clicar na caixa seleciona o campo e a selecionada mostra a etiqueta", async () => {
  const onSelect = vi.fn();
  const { rerender } = render(
    <PdfViewer docId="d" pages={1} fields={[field({})]} selected={null} warn={new Set()} onSelect={onSelect} />,
  );
  await userEvent.click(screen.getByTestId("box-valor_servico"));
  expect(onSelect).toHaveBeenCalledWith("valor_servico");
  rerender(<PdfViewer docId="d" pages={1} fields={[field({})]} selected="valor_servico" warn={new Set(["valor_servico"])} onSelect={onSelect} />);
  const box = screen.getByTestId("box-valor_servico");
  expect(box.dataset.selected).toBe("true");
  expect(box.dataset.warn).toBe("true");
  expect(screen.getByText("Valor do serviço")).toBeInTheDocument();
});

test("só mostra caixas da página aberta", () => {
  render(<PdfViewer docId="d" pages={2} fields={[field({ pagina: 1 })]} selected={null} warn={new Set()} onSelect={() => {}} />);
  expect(screen.queryByTestId("box-valor_servico")).toBeNull();
  expect(screen.getByText("Página 1 de 2")).toBeInTheDocument();
});
