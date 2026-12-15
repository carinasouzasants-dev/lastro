import { render, screen } from "@testing-library/react";
import { StatusBadge, statusLabel } from "./StatusBadge";

test.each([
  ["RECEBIDO", "Processando"],
  ["CONFERIDO", "Processando"],
  ["EM_REVISAO", "Em revisão"],
  ["AGUARDANDO_APROVACAO", "Aguardando aprovação"],
  ["PRONTO", "Pronto para lançar"],
  ["APROVADO", "Aprovado"],
  ["LANCADO", "Lançado"],
  ["FALHOU", "Falhou"],
  ["DESCARTADO", "Descartado"],
])("%s aparece como %s", (status, label) => {
  expect(statusLabel(status)).toBe(label);
  render(<StatusBadge status={status} />);
  expect(screen.getByText(label)).toBeInTheDocument();
});
