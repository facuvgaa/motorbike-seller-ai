import { useState } from "react";

import { CloserBitacora } from "./components/CloserBitacora";
import { CloserLoginPage } from "./components/CloserLoginPage";
import { loadCloserSession, saveCloserSession } from "./services/closerApi";
import type { CloserSession } from "./types/closer";

export function App() {
  const [session, setSession] = useState<CloserSession | null>(() =>
    loadCloserSession()
  );

  const handleAuthenticated = (next: CloserSession) => {
    saveCloserSession(next);
    setSession(next);
  };

  const handleLogout = () => {
    saveCloserSession(null);
    setSession(null);
  };

  if (!session) {
    return <CloserLoginPage onAuthenticated={handleAuthenticated} />;
  }

  return <CloserBitacora session={session} onLogout={handleLogout} />;
}

export default App;
