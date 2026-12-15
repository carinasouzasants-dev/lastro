import type { ReactNode } from "react";
import { formatCnpj } from "../lib/format";
import type { Company, User } from "../types";

type NavItem = { label: string; active?: boolean; count?: number; onClick?: () => void };

const SOON = "Chega numa próxima versão";

export function Shell({ user, company, counts, onInbox, onLogout, children }: {
  user: User; company: Company | null; counts?: { todos: number; acao: number };
  onInbox: () => void; onLogout: () => void; children: ReactNode;
}) {
  const groups: [string, NavItem[]][] = [
    ["Operação", [
      { label: "Caixa de entrada", active: true, count: counts?.todos, onClick: onInbox },
      { label: "Revisão" }, { label: "Aprovações" }, { label: "Exceções" },
    ]],
    ["Acompanhamento", [{ label: "Painel" }, { label: "Auditoria" }]],
    ["ERP", [{ label: "Fornecedores" }, { label: "Pedidos de compra" }, { label: "Lançamentos" }]],
    ["Administração", [{ label: "Alçadas e regras" }, { label: "Usuários" }]],
  ];
  return (
    <div className="grid h-full grid-cols-[232px_1fr] max-md:grid-cols-1">
      <aside className="flex flex-col bg-navy text-navy-text max-md:hidden">
        <div className="border-b border-navy-line px-5 pt-5 pb-4">
          <div className="text-[17px] font-semibold text-white">Lastro</div>
          <div className="text-[12px]">Contas a pagar</div>
        </div>
        {company && (
          <div className="mx-3 mt-3.5 rounded-sm border border-navy-line px-2.5 py-2 text-[12.5px] text-[#dde5f0]">
            {company.nome}
            <div className="text-[11.5px] text-navy-text">CNPJ {formatCnpj(company.cnpj)}</div>
          </div>
        )}
        <nav className="flex-1 py-2" aria-label="Principal">
          {groups.map(([title, items]) => (
            <div key={title}>
              <div className="px-5 pt-3.5 pb-1.5 text-[11.5px] font-medium text-[#7f93b3]">{title}</div>
              {items.map((it) => it.onClick ? (
                <button key={it.label} type="button" onClick={it.onClick} aria-current={it.active ? "page" : undefined}
                  className="flex w-full justify-between border-l-[3px] border-[#7fa6e6] bg-navy-2 px-5 py-[7px] text-left text-[13.5px] text-white">
                  {it.label}
                  {it.count != null && <span className="num text-[12px]">{it.count}</span>}
                </button>
              ) : (
                <span key={it.label} title={SOON} aria-disabled="true"
                  className="flex cursor-not-allowed justify-between border-l-[3px] border-transparent px-5 py-[7px] text-[13.5px] opacity-55">
                  {it.label}
                </span>
              ))}
            </div>
          ))}
        </nav>
        <div className="border-t border-navy-line px-5 py-3.5 text-[12.5px]">
          <div className="font-medium text-white">{user.name}</div>
          <div className="flex items-center justify-between">
            <span className="capitalize">{user.role}</span>
            <button type="button" onClick={onLogout} className="text-[12px] text-[#b9c6da] underline-offset-2 hover:underline">
              Sair
            </button>
          </div>
        </div>
      </aside>
      <main className="flex min-w-0 flex-col overflow-hidden">{children}</main>
    </div>
  );
}

export function TopBar({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-14 shrink-0 items-center gap-4 border-b border-line bg-white px-6">{children}</div>
  );
}
