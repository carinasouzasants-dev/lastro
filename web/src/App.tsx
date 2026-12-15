import { useCallback, useEffect, useState } from "react";
import { Shell } from "./components/Shell";
import { api } from "./lib/api";
import { DocumentPage } from "./pages/DocumentPage";
import { Inbox } from "./pages/Inbox";
import { Login } from "./pages/Login";
import type { Company, DocumentList, User } from "./types";

function usePath(): [string, (p: string) => void] {
  const [path, setPath] = useState(window.location.pathname);
  useEffect(() => {
    const on = () => setPath(window.location.pathname);
    window.addEventListener("popstate", on);
    return () => window.removeEventListener("popstate", on);
  }, []);
  const go = useCallback((p: string) => {
    window.history.pushState(null, "", p);
    setPath(p);
  }, []);
  return [path, go];
}

export default function App() {
  const [user, setUser] = useState<User | null | undefined>(undefined);
  const [company, setCompany] = useState<Company | null>(null);
  const [counts, setCounts] = useState<DocumentList["contagem"]>();
  const [path, go] = usePath();

  useEffect(() => {
    api.me().then(setUser, () => setUser(null));
    api.company().then(setCompany, () => setCompany(null));
  }, []);

  if (user === undefined) return null;
  if (user === null) return <Login onLogin={setUser} />;

  const docId = path.match(/^\/documentos\/([0-9a-f-]{36})$/)?.[1];
  return (
    <Shell user={user} company={company} counts={counts} onInbox={() => go("/")}
      onLogout={() => void api.logout().finally(() => setUser(null))}>
      {docId ? <DocumentPage key={docId} id={docId} onBack={() => go("/")} />
        : <Inbox onOpen={(id) => go(`/documentos/${id}`)} onCounts={setCounts} />}
    </Shell>
  );
}
