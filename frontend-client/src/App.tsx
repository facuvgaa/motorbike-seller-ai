import { useState } from "react";

import { ClientAuthPage } from "./components/ClientAuthPage";
import { ClientChat } from "./components/ClientChat";
import { loadStoredSession, saveStoredSession } from "./services/clientApi";
import type { ClientSession } from "./types/client";

export function App() {
  const [session, setSession] = useState<ClientSession | null>(() =>
    loadStoredSession()
  );

  const handleAuthenticated = (next: ClientSession) => {
    saveStoredSession(next);
    setSession(next);
  };

  const handleLogout = () => {
    saveStoredSession(null);
    setSession(null);
  };

  if (!session) {
    return <ClientAuthPage onAuthenticated={handleAuthenticated} />;
  }

  return <ClientChat session={session} onLogout={handleLogout} />;
}

export default App;
