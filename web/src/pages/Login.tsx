import { useState, type FormEvent } from "react";
import { api, ApiError } from "../lib/api";
import type { User } from "../types";

export function Login({ onLogin }: { onLogin: (u: User) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onLogin(await api.login(email, password));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível falar com o servidor.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-full place-items-center bg-canvas p-6">
      <form onSubmit={submit} className="w-full max-w-[380px] rounded-sm border border-line bg-white">
        <div className="bg-navy px-6 py-5 text-white">
          <div className="text-[17px] font-semibold">Lastro</div>
          <div className="text-[12.5px] text-navy-text">Contas a pagar</div>
        </div>
        <div className="space-y-4 p-6">
          <label className="block text-[13px] font-medium text-ink-2">
            E-mail
            <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)}
              className="mt-1 block h-9 w-full rounded-sm border border-line px-3 text-[14px] text-ink" />
          </label>
          <label className="block text-[13px] font-medium text-ink-2">
            Senha
            <input type="password" autoComplete="current-password" required value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 block h-9 w-full rounded-sm border border-line px-3 text-[14px] text-ink" />
          </label>
          {error && <p role="alert" className="rounded-sm border border-bad/30 bg-bad-soft px-3 py-2 text-[13px] text-bad">{error}</p>}
          <button type="submit" disabled={busy}
            className="h-9 w-full rounded-sm bg-blue text-[14px] font-medium text-white disabled:opacity-60">
            Entrar
          </button>
          <p className="text-[12px] text-ink-3">Demonstração: marina@lastro.dev, senha demo1234</p>
        </div>
      </form>
    </div>
  );
}
