import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Login } from "./Login";

test("mostra o erro que a API devolve", async () => {
  globalThis.fetch = vi.fn().mockResolvedValue(
    new Response(JSON.stringify({ detail: "E-mail ou senha incorretos." }), { status: 401 }),
  );
  render(<Login onLogin={() => {}} />);
  await userEvent.type(screen.getByLabelText("E-mail"), "marina@lastro.dev");
  await userEvent.type(screen.getByLabelText("Senha"), "errada");
  await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
  expect(await screen.findByText("E-mail ou senha incorretos.")).toBeInTheDocument();
});

test("entra com a resposta da API", async () => {
  const user = { id: 1, name: "Marina Lopes", email: "marina@lastro.dev", role: "analista" };
  globalThis.fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify(user), { status: 200 }));
  const onLogin = vi.fn();
  render(<Login onLogin={onLogin} />);
  await userEvent.type(screen.getByLabelText("E-mail"), "marina@lastro.dev");
  await userEvent.type(screen.getByLabelText("Senha"), "demo1234");
  await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
  await vi.waitFor(() => expect(onLogin).toHaveBeenCalledWith(user));
});
